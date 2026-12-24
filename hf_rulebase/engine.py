"""Orchestrate the four models and preserve all 65 output contracts."""

from functools import lru_cache
import hashlib
from importlib.resources import files
import json

from .derive import SUPPORTED_CLASSES, _ingredient_groups, derive
from .diseases import DEMENTIA_RULES, DISEASES, HTN_RULES, dementia_alert_triggers, derive_dementia, derive_htn, htn_alert_triggers
from .logic import Fact, evaluate, missing_fields
from .normalize import normalize_case
from .rules import RULES

ENGINE_VERSION = "0.3.0"
RULESET_VERSION = "s1-four-step-v4"


@lru_cache(maxsize=1)
def registry():
    return json.loads(files("hf_rulebase").joinpath("data/registry.json").read_text(encoding="utf-8"))


def _leaf_missing(keys, lineage):
    result = set()
    for key in keys:
        trace = lineage.get(key)
        children = missing_fields(trace) if isinstance(trace, dict) and "result" in trace else []
        if children:
            result.update(_leaf_missing(children, lineage))
        else:
            result.add(key)
    return sorted(result)


def _fmt_num(value):
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _alert_triggers(rule_id, facts, lineage):
    triggers = []
    def known(key):
        f = facts.get(key)
        return f if f and f.status == "KNOWN" else None

    if rule_id in ("1.9", "1.9-context-incomplete"):
        bp = known("bp.systolic")
        if bp and bp.unit == "mmHg" and bp.value < 90:
            triggers.append(f"Huyết áp tâm thu = {_fmt_num(bp.value)} mmHg (< 90 mmHg)")
        rr = known("nhip_tho")
        if rr and rr.unit == "/min" and rr.value > 25:
            triggers.append(f"Nhịp thở = {_fmt_num(rr.value)} lần/phút (> 25 lần/phút)")
        hr = known("mach")
        if hr and hr.unit == "/min" and (hr.value < 40 or hr.value > 130):
            triggers.append(f"Mạch = {_fmt_num(hr.value)} lần/phút (ngưỡng an toàn 40–130)")
        spo2, oxy = known("spo2"), known("ext.on_oxygen")
        if spo2 and spo2.unit == "%" and spo2.value < 90 and oxy and oxy.value is True:
            triggers.append(f"SpO₂ = {_fmt_num(spo2.value)}% khi đang thở oxy (< 90%)")
        effort = known("ext.respiratory_effort")
        if effort and effort.value is True:
            triggers.append("Có co kéo cơ hô hấp")
    elif rule_id in ("4.2", "4.2-meds-unverified"):
        k = known("labs.potassium")
        if k and k.unit == "mmol/L" and k.value > 5.0:
            limit = "> 5,5 mmol/L — mức nghiêm trọng" if k.value > 5.5 else "> 5,0 mmol/L"
            triggers.append(f"Kali máu (K⁺) = {_fmt_num(k.value)} mmol/L ({limit})")
        cr = known("labs.creatinine")
        if cr and cr.unit == "umol/L" and cr.value > 221:
            triggers.append(f"Creatinin máu = {_fmt_num(cr.value)} µmol/L (> 221 µmol/L)")
        egfr = known("labs.egfr")
        if egfr and egfr.unit == "mL/min/1.73m2" and egfr.value < 30:
            triggers.append(f"eGFR = {_fmt_num(egfr.value)} mL/min/1.73m² (< 30)")
    elif rule_id == "4.1":
        if known("derived.current_acei") and known("derived.current_acei").value is True:
            triggers.append("Đang dùng đồng thời ACE-I và ARNI")
        wash = lineage.get("derived.washout_violation")
        if isinstance(wash, dict) and isinstance(wash.get("elapsed_hours"), (int, float)) and wash["elapsed_hours"] < 36:
            triggers.append(f"Khoảng cách ngừng ACE-I → bắt đầu ARNI = {wash['elapsed_hours']:.1f} giờ (< 36 giờ)")
    elif rule_id == "4.4":
        cnt = known("so_luong_thuoc_dong_thoi")
        if cnt:
            triggers.append(f"Số thuốc đồng thời = {cnt.value} (≥ 5)")
        drop = known("derived.orthostatic_drop")
        if drop:
            triggers.append(f"Giảm HA tâm thu khi đứng = {_fmt_num(drop.value)} mmHg (≥ 20 mmHg)")
    return triggers


def _lab_summary(facts, model2_outputs):
    """Interpret already-available lab/echo results and split suggested tests into still-needed vs done."""
    def known(key):
        f = facts.get(key)
        return f if f and f.status == "KNOWN" else None

    interpreted = []
    def add_lab(key, label, unit, status, note):
        f = known(key)
        if f is None:
            return
        interpreted.append({"key": key, "label": label, "value": f.value, "unit": f.unit or unit,
                            "status": status, "note": note})

    if (f := known("echo.ef")):
        st, note = ("abnormal", "EF giảm (≤ 40% · HFrEF)") if f.value <= 40 else (
            ("warn", "EF giảm nhẹ (41–49% · HFmrEF)") if f.value <= 49 else ("normal", "EF bảo tồn (≥ 50%)"))
        add_lab("echo.ef", "EF siêu âm tim", "%", st, note)
    if (f := known("labs.ntprobnp")):
        st, note = ("abnormal", "Vượt ngưỡng cấp (≥ 300)") if f.value >= 300 else (
            ("warn", "Vượt ngưỡng ngoại trú (≥ 125)") if f.value >= 125 else ("normal", "Dưới ngưỡng ngoại trú"))
        add_lab("labs.ntprobnp", "NT-proBNP", "pg/mL", st, note)
    if (f := known("labs.bnp")):
        st, note = ("abnormal", "Vượt ngưỡng cấp (≥ 100)") if f.value >= 100 else (
            ("warn", "Vượt ngưỡng ngoại trú (≥ 35)") if f.value >= 35 else ("normal", "Dưới ngưỡng ngoại trú"))
        add_lab("labs.bnp", "BNP", "pg/mL", st, note)
    if (f := known("labs.potassium")):
        st, note = ("abnormal", "Tăng kali nặng (> 5,5)") if f.value > 5.5 else (
            ("warn", "Tăng kali (> 5,0)") if f.value > 5.0 else (
                ("warn", "Hạ kali (< 3,5)") if f.value < 3.5 else ("normal", "Bình thường (3,5–5,0)")))
        add_lab("labs.potassium", "Kali máu (K⁺)", "mmol/L", st, note)
    if (f := known("labs.sodium")):
        st, note = ("warn", "Hạ natri (< 135)") if f.value < 135 else (
            ("warn", "Tăng natri (> 145)") if f.value > 145 else ("normal", "Bình thường (135–145)"))
        add_lab("labs.sodium", "Natri máu (Na⁺)", "mmol/L", st, note)
    if (f := known("labs.creatinine")):
        st, note = ("abnormal", "Vượt ngưỡng báo động (> 221)") if f.value > 221 else (
            ("warn", "Tăng nhẹ (> 115)") if f.value > 115 else ("normal", "Trong giới hạn"))
        add_lab("labs.creatinine", "Creatinin máu", "umol/L", st, note)
    if (f := known("labs.egfr")):
        st, note = ("abnormal", "Suy thận nặng (< 30)") if f.value < 30 else (
            ("warn", "Giảm mức lọc (< 60)") if f.value < 60 else ("normal", "Bảo tồn (≥ 60)"))
        add_lab("labs.egfr", "eGFR", "mL/min/1.73m2", st, note)
    if (f := known("labs.hba1c")):
        try:
            v = float(f.value)
            st, note = ("warn", "Ngưỡng ĐTĐ (≥ 6,5%)") if v >= 6.5 else (
                ("warn", "Tiền ĐTĐ (5,7–6,4%)") if v >= 5.7 else ("normal", "Bình thường (< 5,7%)"))
            add_lab("labs.hba1c", "HbA1c", "%", st, note)
        except (TypeError, ValueError):
            pass
    if (f := known("labs.ldl")):
        try:
            v = float(f.value)
            st, note = ("warn", "LDL tăng (≥ 3,4)") if v >= 3.4 else ("normal", "Trong giới hạn")
            add_lab("labs.ldl", "LDL-C", "mmol/L", st, note)
        except (TypeError, ValueError):
            pass
    if (f := known("dem.mmse")):
        st, note = ("abnormal", "Suy giảm nặng (< 10)") if f.value < 10 else (
            ("abnormal", "Suy giảm vừa (10–19)") if f.value <= 19 else (
                ("warn", "Suy giảm nhẹ (20–23)") if f.value <= 23 else ("normal", "Chưa giảm rõ (≥ 24)")))
        add_lab("dem.mmse", "Điểm MMSE", "điểm", st, note)

    # Split Model 2 suggested tests into still-needed vs already-present in patient record.
    suggested = []
    for k, out in model2_outputs.items():
        if out.get("status") == "CANDIDATE" and out.get("value") is not None and k.startswith("goi_y_"):
            vals = out["value"] if isinstance(out["value"], list) else [out["value"]]
            for item in vals:
                if item not in suggested:
                    suggested.append(item)

    def _is_done(text):
        low = text.casefold()
        if "bnp" in low:
            return bool(known("labs.bnp") or known("labs.ntprobnp"))
        if "siêu âm tim" in low:
            return bool(known("echo.ef"))
        if "creatinin" in low or "egfr" in low:
            return bool(known("labs.creatinine") and known("labs.egfr"))
        if "na, k" in low or "điện giải" in low:
            return bool(known("labs.sodium") and known("labs.potassium"))
        if "hba1c" in low or "đường huyết" in low or "đường máu" in low:
            return bool(known("labs.hba1c"))
        if "lipid" in low or "mỡ máu" in low:
            return bool(known("labs.ldl") or known("labs.total_cholesterol"))
        if "ecg" in low:
            return bool(known("ext.pathological_q") or known("dem.ecg_arrhythmia"))
        if "trắc nghiệm nhận thức" in low or "mmse" in low:
            return bool(known("dem.mmse"))
        return False

    needed = [t for t in suggested if not _is_done(t)]
    already_done = [t for t in suggested if _is_done(t)]
    return {"interpreted": interpreted, "needed": needed, "already_done": already_done}


def _active_med_classes(medications):
    """Safely extract active verified drug classes and sample drug names without strict M4 validation."""
    by_class = {}
    if not isinstance(medications, list):
        return by_class
    for med in medications:
        if not isinstance(med, dict):
            continue
        if med.get("mapping_status") != "VERIFIED" or med.get("scope") not in ("CURRENT", "PLANNED"):
            continue
        groups = set()
        classes = med.get("classes", [])
        if isinstance(classes, list):
            groups.update(c for c in classes if c in SUPPORTED_CLASSES)
        ingredients = med.get("ingredients", [])
        if isinstance(ingredients, list) and all(isinstance(i, str) for i in ingredients):
            groups.update(_ingredient_groups(ingredients))
        name = med.get("raw_name") or " + ".join(ingredients) or "Thuốc đã xác minh"
        for g in groups:
            by_class.setdefault(g, []).append(name)
    return by_class


def _treatment_summary(disease_id, facts, medications):
    """Compare current patient regimen, vitals, and labs against guideline treatment pillars/targets."""
    def known(key):
        f = facts.get(key)
        return f if f and f.status == "KNOWN" else None

    by_class = _active_med_classes(medications)
    items = []
    notes = []

    if disease_id == "hf":
        k = known("labs.potassium")
        egfr = known("labs.egfr")
        bp = known("bp.systolic")
        hr = known("mach")
        k_high = bool(k and k.value > 5.0)
        egfr_low = bool(egfr and egfr.value < 30)
        bp_low = bool(bp and bp.value < 90)
        hr_low = bool(hr and hr.value < 55)

        raas_drugs = by_class.get("ARNI", []) + by_class.get("ACEI", []) + by_class.get("ARB", [])
        raas_caution = [c for c, hit in (("K⁺ > 5,0", k_high), ("eGFR < 30", egfr_low), ("HATT < 90", bp_low)) if hit]
        bb_drugs = by_class.get("BETA_BLOCKER", [])
        bb_caution = [c for c, hit in (("Mạch < 55", hr_low), ("HATT < 90", bp_low)) if hit]
        mra_drugs = by_class.get("MRA", [])
        mra_caution = [c for c, hit in (("K⁺ > 5,0", k_high), ("eGFR < 30", egfr_low)) if hit]
        sglt2_drugs = by_class.get("SGLT2I", [])
        sglt2_caution = ["eGFR < 20"] if (egfr and egfr.value < 20) else []

        pillars = (
            ("Trụ cột 1 · RAAS (ARNI/ACEI/ARB)", raas_drugs, raas_caution),
            ("Trụ cột 2 · Chẹn beta", bb_drugs, bb_caution),
            ("Trụ cột 3 · MRA", mra_drugs, mra_caution),
            ("Trụ cột 4 · SGLT2i", sglt2_drugs, sglt2_caution),
        )
        present_count = 0
        for label, drugs, cautions in pillars:
            if drugs:
                present_count += 1
                st = "warn" if cautions else "ok"
                note = f"Đang dùng ({drugs[0].split(' (')[0]})" + (f" · Thận trọng: {', '.join(cautions)}" if cautions else "")
            else:
                st = "warn" if cautions else "missing"
                note = f"Chưa ghi nhận · Lưu ý: {', '.join(cautions)}" if cautions else "Chưa ghi nhận trong đơn"
            items.append({"label": label, "status": st, "note": note})

        diuretics = by_class.get("DIURETIC", []) + by_class.get("THIAZIDE", [])
        if diuretics:
            items.append({"label": "Lợi tiểu (kiểm soát sung huyết)", "status": "ok", "note": f"Đang dùng ({diuretics[0].split(' (')[0]})"})

        ef = known("echo.ef")
        if not ef:
            notes.append("Chưa có EF siêu âm tim — bổ sung EF ở Tab 2 để chốt phác đồ theo HFrEF / HFmrEF / HFpEF.")
        elif ef.value <= 40:
            notes.append(f"Kiểu hình HFrEF (EF {_fmt_num(ef.value)}%): ưu tiên tối ưu đủ 4 trụ cột khi lâm sàng ổn định.")
        elif ef.value >= 50:
            notes.append(f"Kiểu hình HFpEF (EF {_fmt_num(ef.value)}%): ưu tiên SGLT2i, lợi tiểu nếu sung huyết và kiểm soát bệnh đồng mắc.")
        return {"headline": f"Đối chiếu 4 trụ cột suy tim: đã có {present_count}/4 nhóm", "items": items, "notes": notes}

    if disease_id == "htn":
        age = known("tuoi")
        frailty = known("ext.frailty_confirmed")
        ortho = known("derived.htn_orthostatic")
        dm = known("dai_thao_duong")
        ckd = known("benh_than_man")
        if (age and age.value >= 65) or (frailty and frailty.value is True) or (ortho and ortho.value is True):
            t_sys, t_dia, target_label = 139, 79, "130–139 / 70–79 mmHg (người cao tuổi / suy yếu)"
        elif (dm and dm.value is True) or (ckd and ckd.value is True):
            t_sys, t_dia, target_label = 130, 80, "< 130/80 mmHg (ĐTĐ / Thận mạn · giữ ≥ 120/70)"
        else:
            t_sys, t_dia, target_label = 140, 90, "< 140/90 mmHg (tiêu chuẩn)"

        s, d = known("bp.systolic"), known("bp.diastolic")
        if s and d:
            above_s, above_d = s.value - t_sys, d.value - t_dia
            if above_s > 0 or above_d > 0:
                gap = "/".join([f"+{_fmt_num(max(0, above_s))}", f"+{_fmt_num(max(0, above_d))}"])
                items.append({"label": f"HA hiện tại {_fmt_num(s.value)}/{_fmt_num(d.value)} mmHg", "status": "abnormal",
                              "note": f"Chưa đạt đích ({gap} mmHg so với {target_label})"})
            elif s.value < 120 or d.value < 70:
                items.append({"label": f"HA hiện tại {_fmt_num(s.value)}/{_fmt_num(d.value)} mmHg", "status": "warn",
                              "note": f"Dưới 120/70 — theo dõi nguy cơ tụt HA (đích {target_label})"})
            else:
                items.append({"label": f"HA hiện tại {_fmt_num(s.value)}/{_fmt_num(d.value)} mmHg", "status": "ok",
                              "note": f"Đạt đích {target_label}"})
        else:
            items.append({"label": "Đích huyết áp khuyến nghị", "status": "missing", "note": target_label})

        htn_classes = [g for g in ("ACEI", "ARB", "CCB", "THIAZIDE", "BETA_BLOCKER", "MRA") if g in by_class]
        if htn_classes:
            items.append({"label": f"Phác đồ hạ áp đang dùng ({len(htn_classes)} nhóm)", "status": "ok",
                          "note": ", ".join(htn_classes)})
        else:
            items.append({"label": "Phác đồ hạ áp đang dùng", "status": "missing", "note": "Chưa ghi nhận thuốc hạ áp đã xác minh"})

        grade = known("derived.htn_grade")
        if grade and grade.value in ("Độ 2", "Độ 3") and len(htn_classes) < 2:
            notes.append(f"THA {grade.value}: khuyến nghị khởi trị/tối ưu phối hợp song trị 2 nhóm trong 1 viên cố định (SPC).")
        return {"headline": f"Đích huyết áp: {target_label}", "items": items, "notes": notes}

    # Dementia / Alzheimer
    stage = known("derived.dem_clinical_stage")
    core1 = known("dem.core1_positive")
    stage_val = stage.value if stage else None
    achei = by_class.get("ACHEI", [])
    nmda = by_class.get("NMDA", [])
    dmt = by_class.get("DMT", [])
    items.append({"label": "Nhóm AChEI (Donepezil/Rivastigmine/Galantamine)",
                  "status": "ok" if achei else "missing",
                  "note": f"Đang dùng ({achei[0].split(' (')[0]})" if achei else "Chưa ghi nhận"})
    items.append({"label": "Memantine (NMDA · mức vừa–nặng)",
                  "status": "ok" if nmda else ("missing" if stage_val in ("Stage 5", "Stage 6") else "ok"),
                  "note": f"Đang dùng ({nmda[0].split(' (')[0]})" if nmda else ("Cân nhắc ở Stage 5–6" if stage_val in ("Stage 5", "Stage 6") else "Chưa cần ở giai đoạn sớm")})
    if stage_val in ("Stage 3", "Stage 4") and core1 and core1.value is True:
        items.append({"label": "Thuốc trúng đích DMT (Lecanemab/Donanemab)", "status": "ok" if dmt else "warn",
                      "note": f"Đang cân nhắc/dùng ({dmt[0]}) — bắt buộc APOE ε4 & MRI ARIA" if dmt else "Đủ điều kiện cửa sổ vàng (Stage 3–4 + Core 1 dương tính)"})
    elif stage_val in ("Stage 5", "Stage 6"):
        items.append({"label": "Thuốc trúng đích DMT (AA 2024)", "status": "abnormal" if dmt else "ok",
                      "note": "KHÔNG khuyến nghị DMT ở Stage 5–6 — rà soát ngừng thuốc" if dmt else "Không chỉ định ở Stage 5–6 (tập trung triệu chứng & chăm sóc)"})
    return {"headline": f"Đối chiếu phác đồ theo giai đoạn ({stage_val or 'Chưa phân đoạn'})", "items": items, "notes": notes}


def evaluate_case(case, workflow_step=None, disease=None):
    """Evaluate research candidates only; never produces an approved prescription."""
    if not isinstance(case, dict):
        raise ValueError("Case must be a JSON object")
    chosen_disease = disease or case.get("disease") or "hf"
    if chosen_disease not in DISEASES:
        raise ValueError(f"Bệnh chưa được hỗ trợ: {chosen_disease}")
    if workflow_step is None:
        workflow_step = case.get("workflow_step", 4)
    if type(workflow_step) is not int or workflow_step not in (1, 2, 3, 4):
        raise ValueError("workflow_step phải là 1, 2, 3 hoặc 4")
    if chosen_disease != "hf":
        return _evaluate_disease(case, chosen_disease, workflow_step)
    active_models = tuple(range(1, workflow_step + 1))
    fields = registry()["fields"]
    output_names = {f["key"] for f in fields if f["direction"] == "output"}
    facts, issues = normalize_case(case)
    forbidden = sorted(key for key in facts if key in output_names or key.startswith("derived."))
    if forbidden:
        raise ValueError("Output/derived facts cannot be supplied as inputs: " + ", ".join(forbidden))
    meds = case.get("medications")
    for alias in ("danh_sach_thuoc", "don_thuoc_moi"):
        entry = facts.get(alias)
        if entry and entry.status == "KNOWN":
            if meds is not None and meds != entry.value:
                raise ValueError("Conflicting medication aliases; provide one reconciled medications list")
            meds = entry.value
    meds = meds if meds is not None else []
    base_facts = dict(facts)
    facts, lineage = derive(facts, meds if workflow_step == 4 else [])
    for key, fact in facts.items():
        if fact.status in ("CONFLICT", "INVALID", "AMBIGUOUS", "STALE") and not any(i["key"] == key for i in issues):
            issues.append({"key": key, "status": fact.status, "reason": fact.reason})
    evaluations = []
    model_results = []
    alerts = []
    recommendations = []
    selected_stage = None
    for model_id in (1, 2, 3, 4):
        model_rules = [rule for rule in RULES if rule.model == model_id]
        current = []
        for rule in model_rules:
            if model_id not in active_models:
                trace = None
                result, missing = "DEFERRED", []
            elif rule.disabled_reason:
                trace = None
                result, missing = "DISABLED", []
            else:
                trace = evaluate(rule.condition, facts)
                result = trace["result"]
                missing = _leaf_missing(missing_fields(trace), lineage)
            row = {"rule_id": rule.id, "model_id": model_id, "title": rule.title,
                   "rule_version": RULESET_VERSION, "source_ref": f"Bộ quy tắc suy tim / Model {model_id} / Luật {rule.id}",
                   "result": result, "missing_fields": missing, "trace": trace,
                   "disabled_reason": rule.disabled_reason, "interpretation": rule.interpretation}
            current.append(row)
            if result == "TRUE":
                severity = rule.severity
                if rule.id == "4.2":
                    k_fact = facts.get("labs.potassium", Fact("labs.potassium"))
                    if k_fact.status == "KNOWN" and k_fact.unit == "mmol/L" and k_fact.value > 5.5:
                        severity = "SEVERE"
                item = {"rule_id": rule.id, "model_id": model_id, "outputs": rule.outputs,
                        "severity": severity, "review_state": "PENDING", "research_only": True,
                        "source_ref": row["source_ref"]}
                recommendations.append(item)
                if severity != "NONE":
                    triggers = _alert_triggers(rule.id, facts, lineage)
                    alerts.append({**item, **({"triggers": triggers} if triggers else {})})
        evaluations.extend(current)
        outputs = {}
        for field in (f for f in fields if f["model"] == model_id and f["direction"] == "output"):
            key = field["key"]
            related = [r for r in model_rules if key in r.outputs]
            matches = [r for r in related if any(e["rule_id"] == r.id and e["result"] == "TRUE" for e in current)]
            states = [e["result"] for e in current if any(r.id == e["rule_id"] for r in related)]
            if matches:
                values = [r.outputs[key] for r in matches]
                value = values
                if key == "xac_suat_suy_tim":
                    value = max(values, key=lambda s: ("Stage A", "Stage B", "Stage C", "Stage D").index(s))
                    selected_stage = value[-1]
                elif key == "kieu_hinh_ef":
                    value = values[0] if len(set(values)) == 1 else None
                status = "CANDIDATE" if value is not None else "CONFLICT"
                outputs[key] = {"value": value, "status": status, "rule_ids": [r.id for r in matches],
                                "coverage": "S1_RULES_ONLY", "research_only": True}
            else:
                status = "DEFERRED" if model_id not in active_models else "NOT_IMPLEMENTED" if not related else (
                    "DISABLED" if all(s == "DISABLED" for s in states) else (
                        "INSUFFICIENT_DATA" if "UNKNOWN" in states else "NO_MATCH"))
                outputs[key] = {"value": None, "status": status,
                                "reason": "Chưa đến bước đánh giá này." if status == "DEFERRED" else "Chưa có luật thực thi cho đầu ra này." if not related else (
                                    "Chưa đủ dữ kiện cho kết luận này. Xem điều kiện còn thiếu trong từng quy tắc." if status == "INSUFFICIENT_DATA" else (
                                        "Quy tắc này đang chờ làm rõ đặc tả thực thi." if status == "DISABLED" else
                                        "Các điều kiện hiện có không khớp quy tắc; không đồng nghĩa âm tính hoặc an toàn."))}
        if model_id == 1:
            facts["derived.stage"] = Fact("derived.stage", selected_stage, "KNOWN" if selected_stage else "MISSING", source_ref="derived:model1-stage-candidate")
            entered_stage = facts.get("stage_suy_tim")
            if entered_stage and entered_stage.status == "KNOWN":
                if selected_stage and selected_stage != entered_stage.value:
                    facts["derived.stage"] = Fact("derived.stage", status="CONFLICT", source_ref="manual:stage_suy_tim;derived:model1", reason="CLINICIAN_AND_RULE_STAGE_CONFLICT")
                    issues.append({"key": "derived.stage", "status": "CONFLICT", "reason": "CLINICIAN_AND_RULE_STAGE_CONFLICT"})
                else:
                    facts["derived.stage"] = Fact("derived.stage", entered_stage.value, "KNOWN", source_ref=entered_stage.source_ref)
            # Preserve condition lineage so M3 reports source facts rather than just a missing stage.
            stage_c = next(e for e in current if e["rule_id"] == "1.3")
            lineage["derived.stage"] = stage_c["trace"]
            ef = facts.get("echo.ef", Fact("echo.ef"))
            if ef.status == "KNOWN" and ((40 < ef.value < 41) or (49 < ef.value < 50)):
                outputs["kieu_hinh_ef"] = {"value": None, "status": "AMBIGUOUS", "reason": "Khoảng EF số thực (40–41 hoặc 49–50) chưa được định nghĩa trong bộ quy tắc; không làm tròn."}
            phenotype = outputs["kieu_hinh_ef"]
            facts["derived.phenotype"] = Fact("derived.phenotype", phenotype["value"], "KNOWN" if phenotype["status"] == "CANDIDATE" else "MISSING", source_ref="derived:model1-phenotype")
            # Later models consume the diagnostic evidence produced by M1.
            clinical_trace = evaluate({"any": [r.condition for r in model_rules if r.id in ("1.3", "1.7", "1.8")]}, facts)
            confirmation = facts.get("ext.hf_confirmed", Fact("ext.hf_confirmed"))
            if confirmation.status == "KNOWN":
                facts["derived.hf_context"] = Fact("derived.hf_context", confirmation.value, "KNOWN", source_ref=confirmation.source_ref)
                lineage["derived.hf_context"] = evaluate({"fact": "ext.hf_confirmed", "op": "eq", "value": True}, facts)
            else:
                supported = clinical_trace["result"] == "TRUE"
                facts["derived.hf_context"] = Fact("derived.hf_context", True if supported else None,
                    "KNOWN" if supported else "MISSING", source_ref="derived:model1-clinical-evidence")
                lineage["derived.hf_context"] = clinical_trace
        if model_id == 4 and model_id in active_models:
            bio_alarm = facts.get("derived.biochemical_alarm", Fact("derived.biochemical_alarm"))
            if bio_alarm.status == "KNOWN" and bio_alarm.value is True and not any(a["rule_id"] == "4.2" for a in alerts):
                k_fact = facts.get("labs.potassium", Fact("labs.potassium"))
                sev = "SEVERE" if (k_fact.status == "KNOWN" and k_fact.unit == "mmol/L" and k_fact.value > 5.5) else "IMPORTANT"
                triggers = _alert_triggers("4.2-meds-unverified", facts, lineage)
                detail = "; ".join(triggers)
                alerts.append({"rule_id": "4.2-meds-unverified", "model_id": 4, "severity": sev,
                               "research_only": True, "review_state": "PENDING", "triggers": triggers,
                               "message": f"Sinh hóa vượt ngưỡng báo động: {detail}. Chưa đối chiếu đủ thuốc RAAS/MRA — cần bác sĩ rà soát.",
                               "source_ref": "Bộ quy tắc suy tim / Luật 4.2 (thông báo dữ kiện sinh hóa, chưa xác minh thuốc)"})
            severe = [a["severity"] for a in alerts if a["model_id"] == 4]
            outputs["phan_tang_canh_bao"] = {"value": "SEVERE" if "SEVERE" in severe else "IMPORTANT" if severe else None,
                                               "status": "CANDIDATE" if severe else "INSUFFICIENT_DATA"}
            outputs["xac_nhan_bac_si"] = {"value": None, "status": "PENDING_HUMAN_REVIEW"}
        evaluated = [e for e in current if e["result"] in ("TRUE", "FALSE")]
        entry = {"model_id": model_id,
                 "status": "DEFERRED" if model_id not in active_models else "PARTIAL" if len(evaluated) < len(current) else "EVALUATED_RESEARCH",
                 "outputs": outputs, "evaluated_rules": len(evaluated), "total_rules": len(current)}
        if model_id == 2 and model_id in active_models:
            entry["lab_summary"] = _lab_summary(facts, outputs)
        if model_id == 3 and model_id in active_models:
            entry["treatment_summary"] = _treatment_summary("hf", facts, meds)
        model_results.append(entry)
    danger = facts.get("derived.danger", Fact("derived.danger"))
    if danger.status == "KNOWN" and danger.value is True and not any(a["rule_id"] == "1.9" for a in alerts):
        triggers = _alert_triggers("1.9-context-incomplete", facts, lineage)
        detail = "; ".join(triggers)
        alerts.append({"rule_id": "1.9-context-incomplete", "model_id": 1, "severity": "SEVERE",
                       "research_only": True, "review_state": "PENDING", "triggers": triggers,
                       "message": f"Chỉ số sinh tồn vượt ngưỡng nguy hiểm: {detail}. Chưa đủ bối cảnh suy tim cấp — cần bác sĩ rà soát ngay.",
                       "source_ref": "Bộ quy tắc suy tim / Luật 1.9 (thông báo sinh tồn vượt ngưỡng)"})
    payload = {"facts": [base_facts[k].to_dict() for k in sorted(base_facts)], "medications": meds,
               "engine_version": ENGINE_VERSION, "ruleset_version": RULESET_VERSION, "workflow_step": workflow_step}
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()).hexdigest()
    model_inputs = _model_inputs(fields, facts, meds)
    counts = {state: sum(e["result"] == state for e in evaluations)
              for state in ("TRUE", "FALSE", "UNKNOWN", "DISABLED", "DEFERRED")}
    executable = len(evaluations) - counts["DISABLED"] - counts["DEFERRED"]
    assessed = counts["TRUE"] + counts["FALSE"]
    diagnostic_matches = [e for e in evaluations if e["model_id"] == 1 and e["result"] == "TRUE"]
    hf_matches = [e for e in diagnostic_matches if e["rule_id"] in ("1.3", "1.4", "1.5", "1.6", "1.7", "1.8")]
    hf_status = "RULE_SUPPORTED" if hf_matches else "INSUFFICIENT_DATA" if any(
        e["model_id"] == 1 and e["result"] == "UNKNOWN" for e in evaluations) else "NO_MATCH"
    preliminary_signal = None
    if hf_status != "RULE_SUPPORTED":
        symptoms_fact = facts.get("derived.symptoms", Fact("derived.symptoms"))
        pep_out = facts.get("derived.peptide_outpatient", Fact("derived.peptide_outpatient"))
        pep_acute = facts.get("derived.peptide_acute", Fact("derived.peptide_acute"))
        struct_fact = facts.get("ext.structural_abnormality", Fact("ext.structural_abnormality"))
        bnp = facts.get("labs.bnp", Fact("labs.bnp"))
        nt = facts.get("labs.ntprobnp", Fact("labs.ntprobnp"))
        has_evidence = (pep_out.status == "KNOWN" and pep_out.value is True) or (struct_fact.status == "KNOWN" and struct_fact.value is True)
        peptide_elevated = (bnp.status == "KNOWN" and bnp.unit == "pg/mL" and bnp.value >= 35) or (nt.status == "KNOWN" and nt.unit == "pg/mL" and nt.value >= 125)
        if has_evidence and symptoms_fact.status != "KNOWN":
            preliminary_signal = {
                "code": "OBJECTIVE_EVIDENCE_NEEDS_SYMPTOMS",
                "label": "Có bằng chứng cận lâm sàng (nghi ngờ Stage B/C)",
                "detail": "Đã đạt ngưỡng peptide bài niệu hoặc bất thường cấu trúc tim; chỉ cần xác nhận Có/Không triệu chứng để phân Stage B hay Stage C.",
                "next_action": "ext.current_hf_symptoms",
            }
        elif pep_acute.status == "KNOWN" and pep_acute.value is True:
            preliminary_signal = {
                "code": "ACUTE_PEPTIDE_NEEDS_CLINICAL_CONTEXT",
                "label": "Peptide bài niệu đạt ngưỡng cấp (≥100/300 pg/mL)",
                "detail": "Cần xác nhận diễn tiến cấp (Luật 1.8), bối cảnh khám và triệu chứng để kết luận.",
                "next_action": "ext.current_hf_symptoms",
            }
        elif peptide_elevated and facts.get("ext.care_setting", Fact("ext.care_setting")).status != "KNOWN":
            preliminary_signal = {
                "code": "PEPTIDE_NEEDS_CARE_SETTING",
                "label": "Peptide bài niệu vượt ngưỡng ngoại trú (≥35/125 pg/mL)",
                "detail": "Cần chọn Bối cảnh khám (Ngoại trú/Cấp cứu) và xác nhận triệu chứng để phân giai đoạn.",
                "next_action": "ext.care_setting",
            }
    assessment = {
        "hf_status": hf_status,
        "hf_label": "Khớp tiêu chí suy tim theo bộ luật" if hf_status == "RULE_SUPPORTED" else (
            "Chưa đủ dữ kiện chẩn đoán suy tim" if hf_status == "INSUFFICIENT_DATA" else "Chưa khớp tiêu chí suy tim"),
        "preliminary_signal": preliminary_signal,
        "source_ref": ";".join(e["source_ref"] for e in hf_matches) or "Bộ quy tắc suy tim / Model 1",
        "supporting_rule_ids": [e["rule_id"] for e in hf_matches],
        "disease_probability_percent": None,
        "probability_reason": "Bộ 23 luật không định nghĩa công thức xác suất. Kết luận dựa trên dữ kiện lâm sàng, không dùng ICD.",
        "rule_coverage": {"assessed": assessed, "executable": executable, "matched": counts["TRUE"],
                          "unknown": counts["UNKNOWN"], "disabled": counts["DISABLED"],
                          "deferred": counts["DEFERRED"],
                          "percent": round(100 * assessed / executable, 1) if executable else None,
                          "label": "Tỷ lệ luật đánh giá được",
                          "definition": "100 × số luật có kết quả TRUE hoặc FALSE / số luật không bị khóa; không phải xác suất mắc bệnh."},
        "measurement_times_unknown": sorted(f.key for f in base_facts.values() if f.reason == "OBSERVATION_TIME_UNKNOWN"),
    }
    return {"research_only": True, "clinical_validation": "NOT_VALIDATED", "review_state": "PENDING",
            "workflow": {"current_step": workflow_step, "evaluated_model_ids": list(active_models),
                         "steps": [{"step": step, "title": title, "model_ids": models,
                                    "status": "EVALUATED" if step <= workflow_step else "DEFERRED"}
                                   for step, title, models in (
                                       (1, "Chẩn đoán", [1]),
                                       (2, "Gợi ý xét nghiệm", [2]),
                                       (3, "Hỗ trợ điều trị", [3]),
                                       (4, "An toàn thuốc", [4]))]},
            "engine_version": ENGINE_VERSION, "ruleset_version": RULESET_VERSION, "snapshot_hash": digest,
            "status": "PARTIAL" if any(m["status"] == "PARTIAL" for m in model_results) else "EVALUATED_RESEARCH",
            "normalization": {"facts": [facts[k].to_dict() for k in sorted(facts)], "issues": issues,
                              "model_inputs": model_inputs},
            "assessment": assessment,
            "model_results": model_results, "rule_evaluations": evaluations, "derived_lineage": lineage,
            "recommendations": recommendations, "alerts": alerts,
            "missing_fields": sorted({key for e in evaluations if e["result"] == "UNKNOWN" for key in e["missing_fields"]}),
            "coverage": {"source_rules": 23, "executable_research_rules": sum(not r.disabled_reason for r in RULES),
                         "disabled_rule_ids": [r.id for r in RULES if r.disabled_reason],
                         "dictionary_fields": 206, "input_fields": 141, "output_fields": 65,
                         "medication_scope": "S1 rules only; no comprehensive interaction/dose database",
                         "note": "No-match/empty alerts do not establish safety. No automatic prescribing or dose selection."}}


def _model_inputs(fields, facts, medications):
    groups = {str(i): {} for i in (1, 2, 3, 4)}
    from .normalize import ALIASES
    views = {"giai_doan_suy_tim_ai": "derived.stage", "stage_suy_tim": "derived.stage",
             "kieu_hinh_nghi_ngo_ai": "derived.phenotype", "ef_treatment": "derived.phenotype"}
    medication_views = {"danh_sach_thuoc", "don_thuoc_moi", "thuoc_dang_su_dung_lab", "thuoc_lieu_tuan_thu"}
    for field in fields:
        if field["direction"] != "input":
            continue
        key = field["key"]
        fact = facts.get(views.get(key, ALIASES.get(key, key)))
        if key in medication_views:
            value = {"key": key, "value": medications, "status": "PARTIAL" if medications else "MISSING",
                     "reason": "Medication verification/completeness reported in derived_lineage.medications."}
        elif fact:
            value = fact.to_dict()
        else:
            components = {alias.split(".", 1)[1]: facts[target].to_dict()
                          for alias, target in ALIASES.items() if alias.startswith(key+".") and target in facts}
            value = {"key": key, "value": components or None, "status": "PARTIAL" if components else "MISSING"}
        groups[str(field["model"])][key] = value
    return groups


def _evaluate_disease(case, disease_id, workflow_step):
    """Shared 4-model 3-valued evaluator for THA and Dementia/Alzheimer."""
    meta = DISEASES[disease_id]
    disease_rules = meta["rules"]
    active_models = tuple(range(1, workflow_step + 1))
    facts, issues = normalize_case(case)
    forbidden = sorted(key for key in facts if key.startswith("derived."))
    if forbidden:
        raise ValueError("Derived facts cannot be supplied as inputs: " + ", ".join(forbidden))
    meds = case.get("medications") or []
    base_facts = dict(facts)
    facts, lineage = derive(facts, meds if workflow_step == 4 else [])
    if disease_id == "htn":
        derive_htn(facts, meds if workflow_step == 4 else [], lineage)
    else:
        derive_dementia(facts, meds if workflow_step == 4 else [], lineage)
    for key, fact in facts.items():
        if fact.status in ("CONFLICT", "INVALID", "AMBIGUOUS", "STALE") and not any(i["key"] == key for i in issues):
            issues.append({"key": key, "status": fact.status, "reason": fact.reason})

    evaluations, model_results, alerts, recommendations = [], [], [], []
    for model_id in (1, 2, 3, 4):
        model_rules = [r for r in disease_rules if r.model == model_id]
        current = []
        for rule in model_rules:
            if model_id not in active_models:
                trace, result, missing = None, "DEFERRED", []
            elif rule.disabled_reason:
                trace, result, missing = None, "DISABLED", []
            else:
                trace = evaluate(rule.condition, facts)
                result = trace["result"]
                missing = _leaf_missing(missing_fields(trace), lineage)
            row = {"rule_id": rule.id, "model_id": model_id, "title": rule.title,
                   "rule_version": f"{disease_id}-v1", "source_ref": f"{meta['source']} / Model {model_id} / {rule.id}",
                   "result": result, "missing_fields": missing, "trace": trace,
                   "disabled_reason": rule.disabled_reason, "interpretation": rule.interpretation}
            current.append(row)
            if result == "TRUE":
                severity = rule.severity
                if rule.id == "THA-4.5":
                    hr = facts.get("mach", Fact("mach"))
                    if hr.status == "KNOWN" and hr.value < 50:
                        severity = "SEVERE"
                item = {"rule_id": rule.id, "model_id": model_id, "outputs": rule.outputs,
                        "severity": severity, "review_state": "PENDING", "research_only": True,
                        "source_ref": row["source_ref"]}
                recommendations.append(item)
                if severity != "NONE":
                    triggers = htn_alert_triggers(rule.id, facts) if disease_id == "htn" else dementia_alert_triggers(rule.id, facts)
                    alerts.append({**item, **({"triggers": triggers} if triggers else {})})
        evaluations.extend(current)

        output_keys = list(dict.fromkeys(k for r in model_rules for k in r.outputs))
        outputs = {}
        for key in output_keys:
            related = [r for r in model_rules if key in r.outputs]
            matches = [r for r in related if any(e["rule_id"] == r.id and e["result"] == "TRUE" for e in current)]
            states = [e["result"] for e in current if any(r.id == e["rule_id"] for r in related)]
            if matches:
                raw_vals = []
                for r in matches:
                    v = r.outputs[key]
                    if isinstance(v, list):
                        raw_vals.extend(v)
                    elif v is not None:
                        raw_vals.append(v)
                value = list(dict.fromkeys(raw_vals))
                if key == "phan_do_tha":
                    order = ("Tăng huyết áp độ 1", "Tăng huyết áp độ 2", "Tăng huyết áp độ 3")
                    value = max(value, key=lambda s: order.index(s) if s in order else -1)
                elif key == "phan_tang_nguy_co":
                    order = ("Nguy cơ trung bình", "Nguy cơ cao", "Nguy cơ rất cao")
                    value = max(value, key=lambda s: order.index(s) if s in order else -1)
                elif len(value) == 1:
                    value = value[0]
                outputs[key] = {"value": value, "status": "CANDIDATE", "rule_ids": [r.id for r in matches],
                                "coverage": f"{disease_id.upper()}_RULES", "research_only": True}
            else:
                status = "DEFERRED" if model_id not in active_models else (
                    "DISABLED" if all(s == "DISABLED" for s in states) else (
                        "INSUFFICIENT_DATA" if "UNKNOWN" in states else "NO_MATCH"))
                outputs[key] = {"value": None, "status": status, "reason": "Chưa đủ dữ kiện hoặc chưa khớp quy tắc."}

        evaluated = [e for e in current if e["result"] in ("TRUE", "FALSE")]
        entry = {"model_id": model_id,
                 "status": "DEFERRED" if model_id not in active_models else "PARTIAL" if len(evaluated) < len(current) else "EVALUATED_RESEARCH",
                 "outputs": outputs, "evaluated_rules": len(evaluated), "total_rules": len(current)}
        if model_id == 2 and model_id in active_models:
            entry["lab_summary"] = _lab_summary(facts, outputs)
        if model_id == 3 and model_id in active_models:
            entry["treatment_summary"] = _treatment_summary(disease_id, facts, meds)
        model_results.append(entry)

    # THA crisis BP guard (mirrors HF 1.9-context-incomplete)
    if disease_id == "htn":
        crisis = facts.get("derived.htn_crisis_bp", Fact("derived.htn_crisis_bp"))
        if crisis.status == "KNOWN" and crisis.value is True and not any(a["rule_id"] == "THA-1.4" for a in alerts):
            triggers = htn_alert_triggers("THA-1.4-context-incomplete", facts)
            alerts.append({"rule_id": "THA-1.4-context-incomplete", "model_id": 1, "severity": "SEVERE",
                           "research_only": True, "review_state": "PENDING", "triggers": triggers,
                           "message": f"Huyết áp ở ngưỡng cấp cứu: {'; '.join(triggers)}. Cần kiểm tra ngay tổn thương cơ quan đích cấp tính (Luật THA-1.4).",
                           "source_ref": "Bộ quy tắc THA / Luật THA-1.4"})

    payload = {"disease": disease_id, "facts": [base_facts[k].to_dict() for k in sorted(base_facts)],
               "medications": meds, "engine_version": ENGINE_VERSION, "workflow_step": workflow_step}
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()).hexdigest()
    counts = {state: sum(e["result"] == state for e in evaluations)
              for state in ("TRUE", "FALSE", "UNKNOWN", "DISABLED", "DEFERRED")}
    executable = len(evaluations) - counts["DISABLED"] - counts["DEFERRED"]
    assessed = counts["TRUE"] + counts["FALSE"]
    m1_matches = [e for e in evaluations if e["model_id"] == 1 and e["result"] == "TRUE"]

    if disease_id == "htn":
        grade = facts.get("derived.htn_grade", Fact("derived.htn_grade")).value
        risk = facts.get("derived.htn_risk_tier", Fact("derived.htn_risk_tier")).value
        confirmed = facts.get("derived.htn_confirmed", Fact("derived.htn_confirmed")).value is True
        office_f = facts.get("derived.htn_office", Fact("derived.htn_office"))
        status_code = "RULE_SUPPORTED" if confirmed else ("INSUFFICIENT_DATA" if any(e["model_id"] == 1 and e["result"] == "UNKNOWN" for e in evaluations) else "NO_MATCH")
        if confirmed:
            label_txt = f"Xác định Tăng huyết áp{f' · {grade}' if grade else ''}"
        elif office_f.status == "KNOWN" and office_f.value is False:
            label_txt = "HA phòng khám chưa đạt ngưỡng THA (< 140/90) · Chưa có ABPM/HBPM"
        else:
            label_txt = "Chưa đủ dữ kiện chẩn đoán THA" if status_code == "INSUFFICIENT_DATA" else "Chưa khớp tiêu chí THA"
        kpis = [["Phân độ THA", grade or ("Xác định" if confirmed else "Chưa rõ")], ["Nguy cơ tim mạch", risk or "Chưa phân tầng"]]
    else:
        c_stage = facts.get("derived.dem_clinical_stage", Fact("derived.dem_clinical_stage")).value
        b_stage = facts.get("derived.dem_bio_stage", Fact("derived.dem_bio_stage")).value
        syn = facts.get("derived.dem_syndrome", Fact("derived.dem_syndrome")).value is True
        mci = any(e["rule_id"] == "AD-1.4" for e in m1_matches)
        status_code = "RULE_SUPPORTED" if (syn or mci) else ("INSUFFICIENT_DATA" if any(e["model_id"] == 1 and e["result"] == "UNKNOWN" for e in evaluations) else "NO_MATCH")
        label_txt = "Phù hợp hội chứng Sa sút trí tuệ (Major NCD)" if syn else ("Suy giảm nhận thức nhẹ (Mild NCD / MCI)" if mci else ("Chưa đủ dữ kiện chẩn đoán SSTT" if status_code == "INSUFFICIENT_DATA" else "Chưa khớp tiêu chí SSTT"))
        kpis = [["Giai đoạn lâm sàng", c_stage or "Chưa phân đoạn"], ["Sinh học (AA 2024)", b_stage or "Chưa có Biomarker"]]

    assessment = {
        "disease": disease_id, "disease_name": meta["name"],
        "hf_status": status_code, "hf_label": label_txt,
        "kpis": kpis, "preliminary_signal": None,
        "source_ref": ";".join(e["source_ref"] for e in m1_matches) or f"{meta['source']} / Model 1",
        "supporting_rule_ids": [e["rule_id"] for e in m1_matches],
        "rule_coverage": {"assessed": assessed, "executable": executable, "matched": counts["TRUE"],
                          "unknown": counts["UNKNOWN"], "disabled": counts["DISABLED"], "deferred": counts["DEFERRED"],
                          "percent": round(100 * assessed / executable, 1) if executable else None,
                          "label": "Tỷ lệ luật đánh giá được"},
        "measurement_times_unknown": sorted(f.key for f in base_facts.values() if f.reason == "OBSERVATION_TIME_UNKNOWN"),
    }
    return {"disease": disease_id, "research_only": True, "clinical_validation": "NOT_VALIDATED", "review_state": "PENDING",
            "workflow": {"current_step": workflow_step, "evaluated_model_ids": list(active_models),
                         "steps": [{"step": step, "title": title, "model_ids": [step],
                                    "status": "EVALUATED" if step <= workflow_step else "DEFERRED"}
                                   for step, title in ((1, "Chẩn đoán"), (2, "Cận lâm sàng"), (3, "Điều trị"), (4, "An toàn thuốc"))]},
            "engine_version": ENGINE_VERSION, "ruleset_version": f"{disease_id}-v1", "snapshot_hash": digest,
            "status": "PARTIAL" if any(m["status"] == "PARTIAL" for m in model_results) else "EVALUATED_RESEARCH",
            "normalization": {"facts": [facts[k].to_dict() for k in sorted(facts)], "issues": issues},
            "assessment": assessment,
            "model_results": model_results, "rule_evaluations": evaluations, "derived_lineage": lineage,
            "recommendations": recommendations, "alerts": alerts,
            "missing_fields": sorted({key for e in evaluations if e["result"] == "UNKNOWN" for key in e["missing_fields"]}),
            "coverage": {"source_rules": len(disease_rules), "executable_research_rules": sum(not r.disabled_reason for r in disease_rules),
                         "disabled_rule_ids": [r.id for r in disease_rules if r.disabled_reason]}}
