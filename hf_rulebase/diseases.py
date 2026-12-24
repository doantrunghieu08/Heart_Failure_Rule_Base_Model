"""Rule sets, derived facts, and alert triggers for THA (Hypertension) and Dementia/Alzheimer (DSM-5 + AA 2024)."""

from .logic import Fact, evaluate
from .rules import Rule, all_of, any_of, cond, not_


def _fmt(v):
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _known(facts, key):
    f = facts.get(key)
    return f if f and f.status == "KNOWN" else None


def _formula(facts, lineage, key, expr):
    trace = evaluate(expr, facts)
    lineage[key] = trace
    facts[key] = Fact(
        key,
        trace["result"] == "TRUE" if trace["result"] != "UNKNOWN" else None,
        "KNOWN" if trace["result"] != "UNKNOWN" else "MISSING",
        source_ref=f"derived:{key}",
    )


# =============================================================================
# TĂNG HUYẾT ÁP (THA) — Rules-based_ THA.docx + Phu_luc_Bo_sung_Chiso_AI_TangHuyetAp.pdf
# =============================================================================

HTN_RISK_FACTORS = ("htn.smoking", "htn.dyslipidemia", "beo_phi", "htn.metabolic_syndrome")

HTN_RULES = (
    # MODEL 1: Chẩn đoán & Phân độ
    Rule("THA-1.1", 1, "THA tại phòng khám",
         any_of(cond("bp.systolic", "gte", 140, "mmHg"), cond("bp.diastolic", "gte", 90, "mmHg")),
         {"chan_doan_tha": "Chẩn đoán xác định Tăng huyết áp tại phòng khám (HATT ≥ 140 và/hoặc HATTr ≥ 90 mmHg)."}),
    Rule("THA-1.2", 1, "THA ngoài phòng khám (ABPM / HBPM)",
         any_of(cond("bp.abpm_systolic", "gte", 130, "mmHg"), cond("bp.abpm_diastolic", "gte", 80, "mmHg"),
                cond("bp.hbpm_systolic", "gte", 135, "mmHg"), cond("bp.hbpm_diastolic", "gte", 85, "mmHg")),
         {"chan_doan_tha": "Chẩn đoán xác định Tăng huyết áp ngoài phòng khám (ABPM ≥ 130/80 hoặc HBPM ≥ 135/85 mmHg)."}),
    Rule("THA-1.3a", 1, "Tăng huyết áp độ 1",
         all_of(cond("derived.htn_office"),
                any_of(all_of(cond("bp.systolic", "gte", 140, "mmHg"), cond("bp.systolic", "lte", 159, "mmHg")),
                       all_of(cond("bp.diastolic", "gte", 90, "mmHg"), cond("bp.diastolic", "lte", 99, "mmHg")))),
         {"phan_do_tha": "Tăng huyết áp độ 1"}),
    Rule("THA-1.3b", 1, "Tăng huyết áp độ 2",
         all_of(cond("derived.htn_office"),
                any_of(all_of(cond("bp.systolic", "gte", 160, "mmHg"), cond("bp.systolic", "lte", 179, "mmHg")),
                       all_of(cond("bp.diastolic", "gte", 100, "mmHg"), cond("bp.diastolic", "lte", 109, "mmHg")))),
         {"phan_do_tha": "Tăng huyết áp độ 2"}),
    Rule("THA-1.3c", 1, "Tăng huyết áp độ 3",
         all_of(cond("derived.htn_office"),
                any_of(cond("bp.systolic", "gte", 180, "mmHg"), cond("bp.diastolic", "gte", 110, "mmHg"))),
         {"phan_do_tha": "Tăng huyết áp độ 3"}),
    Rule("THA-1.3d", 1, "Tăng huyết áp tâm thu đơn độc",
         all_of(cond("bp.systolic", "gte", 140, "mmHg"), cond("bp.diastolic", "lt", 90, "mmHg")),
         {"the_dac_biet_tha": "Tăng huyết áp tâm thu đơn độc (HATT ≥ 140 và HATTr < 90 mmHg)."}),
    Rule("THA-1.4", 1, "Cảnh báo Tăng huyết áp cấp cứu",
         all_of(cond("derived.htn_crisis_bp"), cond("htn.acute_target_organ_damage")),
         {"canh_bao_tha_cap_cuu": "CẢNH BÁO ĐỎ: Tăng huyết áp cấp cứu (HATT > 180 hoặc HATTr > 120 mmHg kèm tổn thương cơ quan đích cấp). Chỉ định hạ áp tĩnh mạch và chuyển hồi sức cấp cứu ngay."},
         "SEVERE"),
    Rule("THA-1.5", 1, "Nghi ngờ Tăng huyết áp thứ phát",
         all_of(cond("derived.htn_confirmed"),
                any_of(cond("htn.onset_age", "lte", 30), cond("htn.rapid_malignant"), cond("htn.resistant"))),
         {"nghi_ngo_thu_phat": "Nghi ngờ Tăng huyết áp thứ phát (khởi phát ≤ 30 tuổi, tiến triển nhanh/ác tính hoặc kháng trị). Gợi ý thăm dò chuyên sâu tìm nguyên nhân."},
         "IMPORTANT"),
    Rule("THA-1.6", 1, "Hạ huyết áp tư thế đứng",
         cond("derived.htn_orthostatic"),
         {"ha_huyet_ap_tu_the": "Phát hiện Hạ huyết áp tư thế đứng (HATT giảm ≥ 20 và/hoặc HATTr giảm ≥ 10 mmHg). Thận trọng khi chọn thuốc và tăng liều."},
         "IMPORTANT"),

    # MODEL 2: Gợi ý xét nghiệm & Phân tầng nguy cơ
    Rule("THA-2.1", 2, "Bộ xét nghiệm cơ bản cho THA",
         cond("derived.htn_confirmed"),
         {"goi_y_xn_tha": [
             "Đường máu khi đói", "Bilan lipid (Cholesterol, HDL-C, LDL-C, Triglycerid)",
             "Điện giải đồ (K, Na)", "Acid uric", "Creatinin máu & eGFR",
             "Công thức máu (Hb, Hct)", "Tổng phân tích nước tiểu (albumin niệu)", "ECG 12 chuyển đạo",
         ]}),
    Rule("THA-2.2", 2, "Phân tầng nguy cơ Rất Cao",
         any_of(cond("htn.cv_event"), cond("dai_thao_duong"), cond("htn.target_organ_damage"),
                cond("labs.egfr", "lt", 30, "mL/min/1.73m2")),
         {"phan_tang_nguy_co": "Nguy cơ rất cao"}),
    Rule("THA-2.3", 2, "Phân tầng nguy cơ Cao",
         any_of(cond("derived.htn_grade", value="Độ 3"),
                all_of(cond("derived.htn_risk_count", "gte", 3), cond("derived.htn_pre_or_above"))),
         {"phan_tang_nguy_co": "Nguy cơ cao"}),
    Rule("THA-2.4", 2, "Phân tầng nguy cơ Trung bình",
         any_of(all_of(cond("derived.htn_grade", value="Độ 2"), cond("derived.htn_risk_count", "gte", 1)),
                all_of(cond("derived.htn_grade", value="Độ 1"), cond("derived.htn_risk_count", "gte", 1))),
         {"phan_tang_nguy_co": "Nguy cơ trung bình"}),

    # MODEL 3: Điều trị & Đích huyết áp cá thể hóa
    Rule("THA-3.1", 3, "Huyết áp mục tiêu tiêu chuẩn",
         all_of(cond("derived.htn_confirmed"), cond("derived.htn_risk_tier", "in", ["Thấp", "Trung bình"])),
         {"dich_huyet_ap": "Mục tiêu tiêu chuẩn: < 140/90 mmHg (khuyến khích đưa về < 130/80 mmHg nếu dung nạp tốt)."}),
    Rule("THA-3.2", 3, "Huyết áp mục tiêu nghiêm ngặt (ĐTĐ / Thận mạn)",
         all_of(cond("derived.htn_confirmed"), any_of(cond("dai_thao_duong"), cond("benh_than_man"))),
         {"dich_huyet_ap": "Mục tiêu nghiêm ngặt (ĐTĐ/Thận mạn): < 130/80 mmHg (an toàn không hạ dưới 120/70 mmHg)."}),
    Rule("THA-3.3", 3, "Huyết áp mục tiêu người cao tuổi / suy yếu",
         all_of(cond("derived.htn_confirmed"),
                any_of(cond("tuoi", "gte", 65), cond("ext.frailty_confirmed"), cond("derived.htn_orthostatic"))),
         {"dich_huyet_ap": "Mục tiêu an toàn người cao tuổi (≥ 65 tuổi) / suy yếu / hạ HA tư thế: 130–139 / 70–79 mmHg, ưu tiên dung nạp và tránh té ngã."}),
    Rule("THA-3.4", 3, "Chiến lược THA độ 1 nguy cơ thấp",
         all_of(cond("derived.htn_grade", value="Độ 1"), cond("derived.htn_risk_tier", value="Thấp")),
         {"chien_luoc_thuoc": "Khởi trị bằng Thay đổi lối sống tích cực; nếu không đạt đích, đơn trị liệu bằng 1 nhóm (Thiazide liều thấp, CCB kéo dài, ACEI hoặc ARB)."}),
    Rule("THA-3.5", 3, "Chiến lược THA độ ≥ 2 hoặc nguy cơ Cao / Rất cao",
         any_of(cond("derived.htn_grade", "in", ["Độ 2", "Độ 3"]),
                all_of(cond("derived.htn_confirmed"), cond("derived.htn_risk_tier", "in", ["Cao", "Rất cao"]))),
         {"chien_luoc_thuoc": "Khởi trị thuốc ngay kết hợp thay đổi lối sống. Ưu tiên phối hợp song trị liệu (2 nhóm thuốc trong 1 viên phối hợp cố định SPC)."}),
    Rule("THA-3.6", 3, "Thuốc ưu tiên khi đồng mắc Suy tim / sau NMCT",
         all_of(cond("derived.htn_confirmed"), any_of(cond("ext.hf_confirmed"), cond("ext.prior_mi"))),
         {"thuoc_uu_tien_dong_mac": "Suy tim / sau NMCT: ưu tiên ACEI (hoặc ARB) phối hợp Chẹn beta giao cảm và MRA (nếu suy tim nặng)."}),
    Rule("THA-3.7", 3, "Thuốc ưu tiên khi đồng mắc ĐTĐ / Bệnh thận mạn",
         all_of(cond("derived.htn_confirmed"), any_of(cond("dai_thao_duong"), cond("benh_than_man"))),
         {"thuoc_uu_tien_dong_mac": "ĐTĐ / Bệnh thận mạn: ưu tiên ACEI hoặc ARB bảo vệ thận (suy thận nặng đổi Thiazide sang lợi tiểu quai Furosemide)."}),

    # MODEL 4: An toàn kê đơn & Tương tác thuốc THA
    Rule("THA-4.1", 4, "Chống chỉ định hệ RAA (ACEI / ARB)",
         all_of(cond("derived.htn_acei_or_arb"),
                any_of(cond("labs.potassium", "gt", 5.0, "mmol/L"), cond("htn.pregnant"), cond("htn.bilateral_ras"))),
         {"chong_chi_dinh_tha": "Chống chỉ định ACEI/ARB (K⁺ > 5,0 mmol/L, thai kỳ hoặc hẹp ĐM thận hai bên): nguy cơ tăng kali cấp, suy thận cấp hoặc dị tật thai nhi. Cần bác sĩ hủy/đổi thuốc."},
         "SEVERE"),
    Rule("THA-4.2", 4, "Chống chỉ định Chẹn beta giao cảm",
         all_of(cond("derived.htn_beta_blocker"), any_of(cond("htn.asthma_copd"), cond("htn.av_block_2_3"))),
         {"chong_chi_dinh_tha": "Chống chỉ định Chẹn beta (Hen/COPD hoặc Blốc nhĩ thất độ 2–3): nguy cơ co thắt phế quản cấp hoặc chậm nhịp tim nặng."},
         "SEVERE"),
    Rule("THA-4.3", 4, "Chống chỉ định Thiazide với bệnh Gout",
         all_of(cond("derived.htn_thiazide"), cond("htn.gout")),
         {"chong_chi_dinh_tha": "Chống chỉ định Lợi tiểu Thiazide (HCTZ, Indapamide) ở người bệnh Gout: dễ khởi phát cơn Gout cấp. Đề xuất thay bằng nhóm CCB."},
         "SEVERE"),
    Rule("THA-4.4", 4, "Phối hợp sai lầm ACEI + ARB",
         all_of(cond("derived.htn_has_acei"), cond("derived.htn_has_arb")),
         {"tuong_tac_tha": "Chống chỉ định phối hợp đồng thời ACEI và ARB: trùng cơ chế hệ RAA, tăng mạnh nguy cơ suy thận cấp và tăng kali máu. Chỉ giữ 1 trong 2 nhóm."},
         "SEVERE"),
    Rule("THA-4.5", 4, "Xử trí tác dụng phụ thuốc hạ áp",
         any_of(all_of(cond("derived.htn_has_acei"), cond("htn.acei_cough")),
                all_of(cond("derived.htn_has_ccb"), cond("htn.ccb_edema")),
                all_of(cond("derived.htn_beta_blocker"), cond("mach", "lt", 55, "/min"))),
         {"xu_tri_tac_dung_phu": "Phát hiện tác dụng phụ thuốc hạ áp (ho khan do ACEI → đổi ARB; phù mắt cá do CCB → giảm liều/phối hợp ACEI-ARB; nhịp chậm < 55 lần/phút do Chẹn beta → giảm liều/tạm ngưng)."},
         "IMPORTANT"),
    Rule("THA-4.6", 4, "Kế hoạch theo dõi cận lâm sàng (1–2 tuần)",
         all_of(any_of(cond("derived.htn_acei_or_arb"), cond("derived.htn_diuretic")),
                any_of(cond("derived.htn_new_raa_or_diuretic"), cond("htn.dose_titration"))),
         {"theo_doi_can_lam_sang": "Hẹn kiểm tra lại Creatinin, eGFR, Natri và Kali máu sau 1–2 tuần kể từ khi khởi trị hoặc tăng liều ACEI/ARB/Lợi tiểu."}),
)


def derive_htn(facts, medications, lineage):
    _formula(facts, lineage, "derived.htn_office",
             any_of(cond("bp.systolic", "gte", 140, "mmHg"), cond("bp.diastolic", "gte", 90, "mmHg")))
    _formula(facts, lineage, "derived.htn_out_of_office",
             any_of(cond("bp.abpm_systolic", "gte", 130, "mmHg"), cond("bp.abpm_diastolic", "gte", 80, "mmHg"),
                    cond("bp.hbpm_systolic", "gte", 135, "mmHg"), cond("bp.hbpm_diastolic", "gte", 85, "mmHg")))
    _formula(facts, lineage, "derived.htn_confirmed",
             any_of(cond("derived.htn_office"), cond("derived.htn_out_of_office")))
    _formula(facts, lineage, "derived.htn_crisis_bp",
             any_of(cond("bp.systolic", "gt", 180, "mmHg"), cond("bp.diastolic", "gt", 120, "mmHg")))
    _formula(facts, lineage, "derived.htn_pre_or_above",
             any_of(cond("bp.systolic", "gte", 120, "mmHg"), cond("bp.diastolic", "gte", 80, "mmHg"),
                    cond("derived.htn_confirmed")))

    # Orthostatic diastolic drop (systolic already computed in base derive)
    sup_d, std_d = _known(facts, "bp.supine_diastolic"), _known(facts, "bp.standing_diastolic")
    proto = _known(facts, "ext.orthostatic_protocol_verified")
    if sup_d and std_d and (proto is None or proto.value is True):
        facts["derived.orthostatic_dia_drop"] = Fact(
            "derived.orthostatic_dia_drop", sup_d.value - std_d.value, "KNOWN", "mmHg",
            source_ref="derived:paired_diastolic_bp",
        )
    # Also compute systolic drop without requiring strict protocol if both values are provided in THA form
    if "derived.orthostatic_drop" not in facts:
        sup_s, std_s = _known(facts, "bp.supine_systolic"), _known(facts, "bp.standing_systolic")
        if sup_s and std_s and (proto is None or proto.value is True):
            facts["derived.orthostatic_drop"] = Fact(
                "derived.orthostatic_drop", sup_s.value - std_s.value, "KNOWN", "mmHg",
                source_ref="derived:paired_systolic_bp",
            )
    _formula(facts, lineage, "derived.htn_orthostatic",
             any_of(cond("derived.orthostatic_drop", "gte", 20, "mmHg"),
                    cond("derived.orthostatic_dia_drop", "gte", 10, "mmHg")))

    # Highest grade from office BP (Độ 3 > Độ 2 > Độ 1)
    sys_f, dia_f = _known(facts, "bp.systolic"), _known(facts, "bp.diastolic")
    grade = None
    if (sys_f and sys_f.value >= 180) or (dia_f and dia_f.value >= 110):
        grade = "Độ 3"
    elif (sys_f and sys_f.value >= 160) or (dia_f and dia_f.value >= 100):
        grade = "Độ 2"
    elif (sys_f and sys_f.value >= 140) or (dia_f and dia_f.value >= 90):
        grade = "Độ 1"
    facts["derived.htn_grade"] = Fact("derived.htn_grade", grade, "KNOWN" if grade else "MISSING", source_ref="derived:htn_grade")

    # Risk factor count (smoking, dyslipidemia, obesity, metabolic syndrome, age >= 65)
    risk_known = [f for k in HTN_RISK_FACTORS if (f := _known(facts, k)) is not None]
    risk_count = sum(1 for f in risk_known if f.value is True)
    age_f = _known(facts, "tuoi")
    if age_f and age_f.value >= 65:
        risk_count += 1
    if risk_count > 0 or len(risk_known) == len(HTN_RISK_FACTORS):
        facts["derived.htn_risk_count"] = Fact("derived.htn_risk_count", risk_count, "KNOWN", source_ref="derived:htn_risk_factors")

    # Risk tier summary for Model 3 (Rất cao > Cao > Trung bình > Thấp)
    very_high = evaluate(HTN_RULES[10].condition, facts)["result"] == "TRUE"
    high = evaluate(HTN_RULES[11].condition, facts)["result"] == "TRUE"
    moderate = evaluate(HTN_RULES[12].condition, facts)["result"] == "TRUE"
    tier = "Rất cao" if very_high else "Cao" if high else "Trung bình" if moderate else (
        "Thấp" if grade == "Độ 1" and risk_count == 0 and len(risk_known) == len(HTN_RISK_FACTORS) else None
    )
    facts["derived.htn_risk_tier"] = Fact("derived.htn_risk_tier", tier, "KNOWN" if tier else "MISSING", source_ref="derived:htn_risk_tier")

    # Medication group flags from already-normalized lineage["medications"]
    meds_norm = lineage.get("medications", [])
    complete_f = _known(facts, "ext.medications_complete")
    complete = bool(complete_f and complete_f.value is True and all(m["verified"] for m in meds_norm))

    def mflag(key, pred):
        hit = any(m["verified"] and pred(m) for m in meds_norm)
        facts[key] = Fact(key, hit if hit or complete else None, "KNOWN" if hit or complete else "MISSING", source_ref="derived:verified_medications")

    active = ("CURRENT", "PLANNED")
    mflag("derived.htn_has_acei", lambda m: m["scope"] in active and "ACEI" in m["groups"])
    mflag("derived.htn_has_arb", lambda m: m["scope"] in active and "ARB" in m["groups"])
    mflag("derived.htn_acei_or_arb", lambda m: m["scope"] in active and bool(set(m["groups"]) & {"ACEI", "ARB"}))
    mflag("derived.htn_beta_blocker", lambda m: m["scope"] in active and "BETA_BLOCKER" in m["groups"])
    mflag("derived.htn_thiazide", lambda m: m["scope"] in active and "THIAZIDE" in m["groups"])
    mflag("derived.htn_diuretic", lambda m: m["scope"] in active and bool(set(m["groups"]) & {"DIURETIC", "THIAZIDE"}))
    mflag("derived.htn_has_ccb", lambda m: m["scope"] in active and "CCB" in m["groups"])
    mflag("derived.htn_new_raa_or_diuretic", lambda m: m["scope"] == "PLANNED" and bool(set(m["groups"]) & {"ACEI", "ARB", "DIURETIC", "THIAZIDE"}))


def htn_alert_triggers(rule_id, facts):
    triggers = []
    if rule_id in ("THA-1.4", "THA-1.4-context-incomplete"):
        s, d = _known(facts, "bp.systolic"), _known(facts, "bp.diastolic")
        if s and s.value > 180:
            triggers.append(f"Huyết áp tâm thu = {_fmt(s.value)} mmHg (> 180 mmHg)")
        if d and d.value > 120:
            triggers.append(f"Huyết áp tâm trương = {_fmt(d.value)} mmHg (> 120 mmHg)")
        if _known(facts, "htn.acute_target_organ_damage") and facts["htn.acute_target_organ_damage"].value is True:
            triggers.append("Có dấu hiệu tổn thương cơ quan đích cấp tính")
    elif rule_id == "THA-1.6":
        ds, dd = _known(facts, "derived.orthostatic_drop"), _known(facts, "derived.orthostatic_dia_drop")
        if ds and ds.value >= 20:
            triggers.append(f"HATT giảm {_fmt(ds.value)} mmHg khi đứng (≥ 20 mmHg)")
        if dd and dd.value >= 10:
            triggers.append(f"HATTr giảm {_fmt(dd.value)} mmHg khi đứng (≥ 10 mmHg)")
    elif rule_id == "THA-4.1":
        k = _known(facts, "labs.potassium")
        if k and k.value > 5.0:
            triggers.append(f"Kali máu (K⁺) = {_fmt(k.value)} mmol/L ({'> 5,5 — rất cao' if k.value > 5.5 else '> 5,0 mmol/L'})")
        if _known(facts, "htn.pregnant") and facts["htn.pregnant"].value is True:
            triggers.append("Phụ nữ có thai")
        if _known(facts, "htn.bilateral_ras") and facts["htn.bilateral_ras"].value is True:
            triggers.append("Hẹp động mạch thận hai bên")
    elif rule_id == "THA-4.5":
        hr = _known(facts, "mach")
        if hr and hr.value < 55:
            triggers.append(f"Tần số tim = {_fmt(hr.value)} lần/phút ({'< 50 — nghiêm trọng' if hr.value < 50 else '< 55 lần/phút'}) khi dùng Chẹn beta")
        if _known(facts, "htn.acei_cough") and facts["htn.acei_cough"].value is True:
            triggers.append("Ho khan dai dẳng khi dùng ACEI")
        if _known(facts, "htn.ccb_edema") and facts["htn.ccb_edema"].value is True:
            triggers.append("Phù ngoại biên khi dùng CCB")
    return triggers


# =============================================================================
# SA SÚT TRÍ TUỆ / ALZHEIMER (DSM-5 + AA 2024)
# =============================================================================

DEMENTIA_RULES = (
    # MODEL 1: Chẩn đoán hội chứng & phân biệt (Luật 1.1 – 1.13)
    Rule("AD-1.1", 1, "Hội chứng sa sút trí tuệ (Major NCD · DSM-5)",
         all_of(cond("dem.duration_months", "gte", 6, "tháng"), cond("dem.memory_decline"),
                cond("dem.other_domain_decline"), cond("dem.adl_iadl_impaired"), not_(cond("dem.delirium"))),
         {"chan_doan_sstt": "Phù hợp hội chứng Sa sút trí tuệ (Rối loạn nhận thức thần kinh nặng · Major NCD theo DSM-5). Tiếp tục đánh giá nguyên nhân và mức độ Alzheimer."}),
    Rule("AD-1.2", 1, "Chưa đủ thời gian xác định SSTT (< 6 tháng)",
         cond("dem.duration_months", "lt", 6, "tháng"),
         {"chan_doan_sstt": "Chưa đủ thời gian tồn tại triệu chứng (dưới 6 tháng). Theo dõi diễn biến và tìm nguyên nhân cấp tính (sảng, trầm cảm, thuốc, chuyển hóa)."}),
    Rule("AD-1.3", 1, "Có rối loạn ý thức hoặc nghi ngờ sảng",
         any_of(cond("dem.delirium"), cond("dem.acute_confusion"), cond("dem.fluctuating_course")),
         {"canh_bao_sang": "CẢNH BÁO: Cần loại trừ sảng hoặc bệnh lý cấp tính (nhiễm trùng, thiếu oxy, rối loạn chuyển hóa, mất nước, thuốc/nhiễm độc). Không ưu tiên chẩn đoán Alzheimer."},
         "SEVERE"),
    Rule("AD-1.4", 1, "Suy giảm nhận thức nhẹ (Mild NCD / MCI)",
         all_of(any_of(cond("dem.memory_decline"), cond("dem.other_domain_decline")),
                not_(cond("dem.adl_iadl_impaired")), not_(cond("dem.delirium"))),
         {"chan_doan_sstt": "Rối loạn nhận thức thần kinh nhẹ (Mild NCD / MCI · Clinical Stage 3): có suy giảm nhận thức nhưng còn sống độc lập IADL."}),
    Rule("AD-1.5", 1, "Bệnh cảnh phù hợp cao với bệnh Alzheimer",
         all_of(cond("derived.dem_syndrome"), cond("dem.insidious_onset"), cond("dem.progressive_decline"),
                cond("dem.memory_decline"), not_(cond("dem.other_cause_evident"))),
         {"phu_hop_alzheimer": "Bệnh cảnh có mức độ phù hợp cao với sa sút trí tuệ trong bệnh Alzheimer (khởi phát âm thầm, tiến triển liên tục, giảm trí nhớ sớm)."}),
    Rule("AD-1.6", 1, "Nghi ngờ Alzheimer nhưng thiếu thông tin tiến triển",
         all_of(cond("dem.memory_decline"), cond("dem.other_domain_decline"), cond("dem.adl_iadl_impaired"),
                cond("derived.dem_course_missing")),
         {"phu_hop_alzheimer": "Có biểu hiện nghi ngờ Alzheimer nhưng thiếu dữ liệu thời gian/kiểu tiến triển. Bổ sung bệnh sử từ người chăm sóc, làm MMSE, xét nghiệm và MRI/CT."}),
    Rule("AD-1.7", 1, "Bệnh cảnh không điển hình cho Alzheimer",
         any_of(cond("dem.sudden_onset"), cond("dem.stepwise_decline"), cond("dem.fluctuating_course"),
                cond("dem.focal_neuro_signs"), cond("dem.other_cause_evident")),
         {"chan_doan_phan_biet": "Giảm mức độ phù hợp Alzheimer — bệnh cảnh không điển hình, cần chẩn đoán phân biệt theo nguyên nhân tương ứng."}),
    Rule("AD-1.8", 1, "Gợi ý sa sút trí tuệ do mạch máu / hỗn hợp",
         any_of(cond("dem.sudden_onset"), cond("dem.stepwise_decline"), cond("dem.stroke_tia_history"),
                cond("dem.focal_neuro_signs"), cond("dem.imaging_vascular")),
         {"chan_doan_phan_biet": "Cần phân biệt sa sút trí tuệ do mạch máu (hoặc thể hỗn hợp Alzheimer – mạch máu nếu có giảm trí nhớ tiến triển từ từ)."}),
    Rule("AD-1.9", 1, "Suy giảm nhận thức liên quan trầm cảm",
         all_of(cond("dem.depression_mood"), not_(cond("dem.objective_decline_proportionate"))),
         {"chan_doan_phan_biet": "Gợi ý đánh giá trầm cảm bằng thang điểm GDS, HAM-D hoặc Beck trước khi kết luận Alzheimer."}),
    Rule("AD-1.10", 1, "Nguyên nhân chuyển hóa / nội tiết / dinh dưỡng",
         cond("dem.metabolic_lab_abnormal"),
         {"chan_doan_phan_biet": "Phát hiện bất thường chuyển hóa/nội tiết/dinh dưỡng (B12, folate, tuyến giáp, điện giải, đường huyết, gan/thận) có thể gây suy giảm nhận thức — xử trí nguyên nhân và đánh giá lại."}),
    Rule("AD-1.11", 1, "Suy giảm nhận thức liên quan thuốc / nhiễm độc",
         any_of(cond("dem.symptom_after_drug"), cond("dem.substance_alcohol"), cond("dem.sedative_polypharmacy")),
         {"chan_doan_phan_biet": "Cần đánh giá suy giảm nhận thức do thuốc hoặc nhiễm độc; chuyển Model 4 rà soát an toàn thuốc."},
         "IMPORTANT"),
    Rule("AD-1.12", 1, "Tiến triển nhanh hoặc dấu hiệu thần kinh bất thường",
         any_of(cond("dem.rapid_progression"), cond("dem.seizures_myoclonus"),
                cond("dem.early_motor_disorder"), cond("dem.focal_neuro_signs")),
         {"canh_bao_chuyen_khoa": "Cảnh báo bệnh cảnh không điển hình (tiến triển nhanh / co giật / rung giật cơ / dấu thần kinh khu trú) — chuyển khám chuyên khoa thần kinh/tâm thần."},
         "IMPORTANT"),
    Rule("AD-1.13", 1, "Alzheimer khởi phát sớm / yếu tố gia đình",
         all_of(cond("dem.onset_age", "lt", 65), cond("dem.family_history_dementia")),
         {"yeu_to_gia_dinh": "Nghi ngờ Alzheimer khởi phát sớm (< 65 tuổi) có yếu tố gia đình — gợi ý khám chuyên khoa và cân nhắc tư vấn di truyền / xét nghiệm gen."}),

    # MODEL 2: Trắc nghiệm, Xét nghiệm, Hình ảnh & AA 2024 Biomarkers (Luật 2.1 – 2.15)
    Rule("AD-2.1", 2, "Chưa có trắc nghiệm nhận thức",
         all_of(any_of(cond("dem.memory_decline"), cond("dem.other_domain_decline")), cond("derived.dem_mmse_missing")),
         {"goi_y_xn_sstt": "Thực hiện trắc nghiệm nhận thức chuẩn hóa (MMSE, Mini-Cog, GPCOG hoặc ADAS-Cog); không phân độ chỉ từ mô tả chủ quan."}),
    Rule("AD-2.2", 2, "MMSE cho thấy suy giảm nhận thức khách quan",
         all_of(cond("dem.mmse", "lt", 24, "điểm"), cond("dem.adl_iadl_impaired")),
         {"danh_gia_mmse": "Có bằng chứng suy giảm nhận thức khách quan (MMSE < 24) kèm ảnh hưởng sinh hoạt hằng ngày."}),
    Rule("AD-2.3", 2, "MMSE chưa bất thường nhưng bệnh sử vẫn nghi ngờ",
         all_of(cond("dem.mmse", "gte", 24, "điểm"),
                any_of(cond("dem.progressive_decline"), cond("dem.adl_iadl_impaired"))),
         {"danh_gia_mmse": "MMSE ≥ 24 nhưng lâm sàng còn nghi ngờ — không loại trừ Alzheimer; cân nhắc test chuyên sâu và theo dõi dọc theo thời gian."}),
    Rule("AD-2.4", 2, "Phân loại mức độ nhẹ (Clinical Stage 4)",
         all_of(cond("dem.mmse", "gte", 20, "điểm"), cond("dem.mmse", "lte", 23, "điểm"),
                cond("dem.adl_iadl_impaired"), not_(cond("dem.basic_adl_impaired"))),
         {"muc_do_sstt": "Sa sút trí tuệ mức độ nhẹ (Stage 4): cần hỗ trợ hoạt động phức tạp (IADL), còn tự làm phần lớn hoạt động cơ bản."}),
    Rule("AD-2.5", 2, "Phân loại mức độ vừa (Clinical Stage 5)",
         all_of(cond("dem.mmse", "gte", 10, "điểm"), cond("dem.mmse", "lte", 19, "điểm"),
                cond("dem.adl_iadl_impaired")),
         {"muc_do_sstt": "Sa sút trí tuệ mức độ vừa (Stage 5): cần trợ giúp thường xuyên IADL và bắt đầu cần hỗ trợ ADL cơ bản."}),
    Rule("AD-2.6", 2, "Phân loại mức độ nặng (Clinical Stage 6)",
         all_of(cond("dem.mmse", "lt", 10, "điểm"), cond("dem.basic_adl_impaired")),
         {"muc_do_sstt": "Sa sút trí tuệ mức độ nặng (Stage 6): phụ thuộc phần lớn hoạt động cơ bản (tắm rửa, ăn uống, đi lại, nuốt)."}),
    Rule("AD-2.7", 2, "MMSE không tương hợp với chức năng sinh hoạt",
         cond("dem.mmse_function_mismatch"),
         {"danh_gia_mmse": "Kết quả nhận thức và chức năng không tương hợp — không tự phân độ; kiểm tra lại bài test, học vấn, thị/thính lực, trầm cảm và bệnh đồng mắc."}),
    Rule("AD-2.8", 2, "Xét nghiệm cơ bản chưa đầy đủ",
         not_(cond("dem.basic_labs_complete")),
         {"goi_y_xn_sstt": [
             "Công thức máu", "Chức năng gan & thận", "Điện giải đồ (Na, K)",
             "Glucose / HbA1c", "Canxi & Phosphate", "Vitamin B12 & Folate",
             "Hormon tuyến giáp (TSH)", "Mỡ máu", "Tổng phân tích nước tiểu",
         ]}),
    Rule("AD-2.9", 2, "Có xét nghiệm cơ bản bất thường",
         cond("dem.metabolic_lab_abnormal"),
         {"danh_gia_xn_co_ban": "Có bất thường xét nghiệm cơ bản — đánh giá và xử trí nguyên nhân có thể điều trị trước khi khẳng định Alzheimer đơn thuần."}),
    Rule("AD-2.10a", 2, "Chỉ định MRI sọ não",
         all_of(cond("dem.mri_available"), not_(cond("dem.mri_contraindicated"))),
         {"goi_y_xn_sstt": "MRI sọ não (đánh giá teo hồi hải mã/vỏ não, mạch máu và loại trừ tổn thương cấu trúc)"}),
    Rule("AD-2.10b", 2, "Chỉ định CT sọ não (khi không làm được MRI)",
         any_of(not_(cond("dem.mri_available")), cond("dem.mri_contraindicated")),
         {"goi_y_xn_sstt": "CT sọ não (do cơ sở không có MRI hoặc người bệnh chống chỉ định MRI)"}),
    Rule("AD-2.11", 2, "Hình ảnh teo não phù hợp thoái hóa",
         all_of(cond("dem.imaging_atrophy"), cond("dem.insidious_onset"), cond("dem.progressive_decline")),
         {"ket_qua_hinh_anh": "Hình ảnh teo não phù hợp tiến trình thoái hóa — tăng mức độ phù hợp bệnh Alzheimer."}),
    Rule("AD-2.12", 2, "Phát hiện tổn thương mạch máu não",
         cond("dem.imaging_vascular"),
         {"ket_qua_hinh_anh": "Tổn thương mạch máu não trên MRI/CT — gợi ý SSTT mạch máu hoặc thể hỗn hợp; kiểm soát chặt THA, ĐTĐ, mỡ máu."}),
    Rule("AD-2.13", 2, "Tổn thương choán chỗ / cấu trúc nội sọ",
         cond("dem.imaging_mass_hydrocephalus"),
         {"canh_bao_hinh_anh": "CẢNH BÁO: Phát hiện u não, tụ máu dưới màng cứng hoặc não úng thủy — không kết luận Alzheimer đơn thuần, chuyển chuyên khoa xử trí ngay."},
         "SEVERE"),
    Rule("AD-2.14", 2, "Chỉ định xét nghiệm chuyên biệt",
         any_of(cond("dem.onset_age", "lt", 65), cond("dem.rapid_progression"), cond("dem.seizures_myoclonus")),
         {"goi_y_xn_sstt": ["HIV & huyết thanh giang mai", "Tự kháng thể tự miễn", "Xét nghiệm gen", "Amyloid-PET / Biomarker chuyên sâu"]}),
    Rule("AD-2.15", 2, "Sinh dấu Core 1 dương tính (Tiêu chuẩn AA 2024)",
         cond("dem.core1_positive"),
         {"biomarker_aa2024": "Core 1 Biomarker dương tính (Amyloid-PET / CSF Aβ42-Aβ40, p-tau181 / plasma p-tau217): ĐỦ bằng chứng sinh học xác định bệnh Alzheimer theo AA 2024."}),

    # MODEL 3: Điều trị theo DSM-5 + AA 2024 + BPSD & Chăm sóc (Luật 3.1 – 3.14)
    Rule("AD-3.1", 3, "Điều trị Alzheimer mức độ nhẹ đến vừa (AChEIs)",
         all_of(cond("derived.dem_ad_eligible"), cond("derived.dem_clinical_stage", "in", ["Stage 3", "Stage 4", "Stage 5"]),
                not_(cond("dem.drug_allergy_or_ci"))),
         {"dieu_tri_nhan_thuc": "Xem xét thuốc ức chế Acetylcholinesterase (AChEI: Donepezil, Rivastigmine ưu tiên dạng dán hoặc Galantamine) kết hợp phục hồi nhận thức, vận động 150 phút/tuần và kiểm soát yếu tố nguy cơ mạch máu."}),
    Rule("AD-3.1b", 3, "Cửa sổ vàng thuốc trúng đích DMT (AA 2024 · Stage 3–4)",
         all_of(cond("derived.dem_clinical_stage", "in", ["Stage 3", "Stage 4"]), cond("dem.core1_positive"),
                not_(cond("dem.drug_allergy_or_ci"))),
         {"dieu_tri_dmt": "Stage 3 (MCI) / Stage 4 (Nhẹ) có Core 1 Amyloid (+): bác sĩ đánh giá khả năng chỉ định Lecanemab hoặc Donanemab. Bắt buộc tầm soát gen APOE ε4 và chụp MRI theo dõi ARIA trước và trong điều trị."}),
    Rule("AD-3.2", 3, "Điều trị Alzheimer mức độ vừa đến nặng (Memantine / Phối hợp)",
         all_of(cond("derived.dem_clinical_stage", "in", ["Stage 5", "Stage 6"]), not_(cond("dem.drug_allergy_or_ci"))),
         {"dieu_tri_nhan_thuc": "Mức độ vừa–nặng (Stage 5–6): xem xét Memantine hoặc phối hợp AChEI + Memantine; KHÔNG chỉ định DMT (Lecanemab/Donanemab). Tập trung chăm sóc toàn diện, dinh dưỡng, phòng sặc, ngã và loét tỳ đè."}),
    Rule("AD-3.3", 3, "Chưa loại trừ nguyên nhân có thể điều trị",
         any_of(cond("dem.delirium"), cond("dem.metabolic_lab_abnormal"), cond("dem.imaging_mass_hydrocephalus")),
         {"luu_y_dieu_tri": "Chưa ưu tiên bắt đầu thuốc điều trị Alzheimer khi còn sảng, rối loạn chuyển hóa hoặc tổn thương cấu trúc — xử trí nguyên nhân nền trước."},
         "IMPORTANT"),
    Rule("AD-3.4", 3, "Xử trí hoang tưởng, ảo giác, kích động (BPSD)",
         cond("dem.bpsd_psychosis_agitation"),
         {"xu_tri_bpsd": "Tìm nguyên nhân thúc đẩy (đau, nhiễm trùng tiết niệu, táo bón, bí tiểu, thuốc) và ưu tiên liệu pháp không dùng thuốc. Nếu thất bại, bác sĩ cân nhắc Antipsychotic thế hệ mới liều thấp nhất (Quetiapine, Risperidone, Aripiprazole) trong thời gian ngắn nhất và đánh giá lại sau 4–12 tuần."}),
    Rule("AD-3.5", 3, "Nguy cơ gây hại bản thân hoặc người khác",
         cond("dem.harm_risk"),
         {"canh_bao_an_toan": "CẢNH BÁO ƯU TIÊN CAO: Nguy cơ tự hại hoặc gây hại người khác — đánh giá chuyên khoa khẩn cấp và thiết lập kế hoạch bảo đảm an toàn."},
         "SEVERE"),
    Rule("AD-3.6", 3, "Xử trí trầm cảm hoặc lo âu",
         any_of(cond("dem.depression_mood"), cond("dem.anxiety")),
         {"xu_tri_bpsd": "Đánh giá thang điểm trầm cảm/lo âu, ưu tiên tâm lý trị liệu và hỗ trợ gia đình; nếu cần thuốc ưu tiên SSRI (Sertraline, Escitalopram), tránh thuốc chống trầm cảm 3 vòng (TCA)."}),
    Rule("AD-3.7", 3, "Xử trí mất ngủ / Hội chứng hoàng hôn",
         cond("dem.sleep_sundowning"),
         {"xu_tri_bpsd": "Ưu tiên vệ sinh giấc ngủ, tăng ánh sáng ban ngày, giảm kích thích ban đêm; nếu cần thuốc cân nhắc Melatonin hoặc Trazodone, tránh Benzodiazepine."}),
    Rule("AD-3.8", 3, "Suy giảm vận động / đi lại",
         cond("dem.motor_impairment"),
         {"cham_soc_phcn": "Phối hợp Phục hồi chức năng (vật lý trị liệu, hoạt động trị liệu) để duy trì vận động và phòng biến chứng nằm lâu."}),
    Rule("AD-3.9", 3, "Suy giảm ngôn ngữ / giao tiếp",
         cond("dem.language_impairment"),
         {"cham_soc_phcn": "Ngôn ngữ trị liệu; hướng dẫn người chăm sóc dùng câu ngắn, rõ ràng, giao tiếp từng bước."}),
    Rule("AD-3.10", 3, "Phòng ngừa nguy cơ ngã",
         cond("dem.fall_risk"),
         {"cham_soc_phcn": "Đánh giá nguy cơ ngã, điều chỉnh ánh sáng/sàn nhà/dép/dụng cụ hỗ trợ và chuyển Model 4 rà soát thuốc gây ngã."}),
    Rule("AD-3.11", 3, "Khó nuốt hoặc suy dinh dưỡng",
         cond("dem.dysphagia_malnutrition"),
         {"cham_soc_phcn": "Cảnh báo nguy cơ hít sặc và viêm phổi hít — đánh giá phản xạ nuốt, điều chỉnh độ đặc thức ăn và tư vấn dinh dưỡng."},
         "IMPORTANT"),
    Rule("AD-3.12", 3, "Phụ thuộc hoạt động hằng ngày (ADL)",
         cond("dem.basic_adl_impaired"),
         {"cham_soc_phcn": "Xây dựng kế hoạch hỗ trợ cụ thể (tắm rửa, ăn uống, mặc quần áo, vệ sinh, dùng thuốc) và xác định người chăm sóc chính."}),
    Rule("AD-3.13", 3, "Người chăm sóc có dấu hiệu quá tải",
         cond("dem.caregiver_burden"),
         {"ho_tro_gia_dinh": "Hỗ trợ tâm lý, đào tạo kỹ năng chăm sóc và kết nối dịch vụ y tế/xã hội hỗ trợ giảm tải cho người chăm sóc."}),
    Rule("AD-3.14", 3, "Theo dõi tiến triển và đáp ứng điều trị",
         any_of(cond("dem.on_treatment_or_plan"), cond("dem.worsening_followup")),
         {"ke_hoach_theo_doi": "Theo dõi định kỳ nhận thức, IADL/ADL, BPSD, tác dụng phụ thuốc, dinh dưỡng, nuốt và nguy cơ ngã; nếu giảm sút rõ cần đánh giá lại mức độ, tuân thủ và nguyên nhân cấp."}),

    # MODEL 4: An toàn thuốc SSTT + AA 2024 ARIA/BPSD (Luật 4.1 – 4.13)
    Rule("AD-4.1", 4, "Danh mục thuốc chưa đầy đủ",
         not_(cond("ext.medications_complete")),
         {"an_toan_ke_don": "Chưa đủ thông tin danh mục thuốc (kê đơn, OTC, thực phẩm hỗ trợ) — chưa thể kết luận an toàn kê đơn hoàn chỉnh."}),
    Rule("AD-4.2", 4, "Tiền sử dị ứng hoặc chống chỉ định thuốc",
         cond("dem.drug_allergy_or_ci"),
         {"chong_chi_dinh_sstt": "Không sử dụng thuốc cho đến khi được bác sĩ đánh giá trực tiếp (có tiền sử dị ứng hoặc chống chỉ định)."},
         "SEVERE"),
    Rule("AD-4.3", 4, "Trùng lặp thuốc điều trị nhận thức (≥ 2 AChEI)",
         cond("derived.dem_duplicate_achei"),
         {"tuong_tac_sstt": "Cảnh báo trùng lặp ≥ 2 thuốc cùng nhóm AChEI (Donepezil/Rivastigmine/Galantamine) — bác sĩ rà soát lại phác đồ."},
         "IMPORTANT"),
    Rule("AD-4.4", 4, "Suy gan hoặc suy thận khi dùng thuốc",
         all_of(any_of(cond("dem.liver_renal_impaired"), cond("labs.egfr", "lt", 30, "mL/min/1.73m2")),
                any_of(cond("derived.dem_has_achei"), cond("derived.dem_has_nmda"), cond("derived.dem_has_bpsd_drug"))),
         {"an_toan_ke_don": "Suy giảm chức năng gan/thận — cần bác sĩ đánh giá hiệu chỉnh liều hoặc đổi thuốc phù hợp (không tự động tính liều)."},
         "IMPORTANT"),
    Rule("AD-4.5", 4, "ECG rối loạn nhịp/dẫn truyền + thuốc ảnh hưởng tim",
         all_of(cond("dem.ecg_arrhythmia"),
                any_of(cond("derived.dem_has_achei"), cond("derived.dem_has_antipsychotic"),
                       cond("derived.dem_has_ssri"), cond("derived.dem_has_tca"))),
         {"an_toan_ke_don": "ECG bất thường kết hợp AChEI/thuốc hướng thần — cảnh báo nguy cơ chậm nhịp tim hoặc kéo dài QT; theo dõi mạch, HA và ECG."},
         "IMPORTANT"),
    Rule("AD-4.6", 4, "Thuốc làm tăng nguy cơ ngã",
         all_of(cond("dem.fall_risk"),
                any_of(cond("derived.dem_has_benzo"), cond("derived.dem_has_antipsychotic"),
                       cond("derived.dem_has_tca"), cond("dem.sedative_polypharmacy"))),
         {"an_toan_ke_don": "Người bệnh có nguy cơ ngã đang dùng thuốc an thần/gây ngủ — rà soát giảm liều, thời điểm dùng và áp dụng biện pháp phòng ngã."},
         "IMPORTANT"),
    Rule("AD-4.7", 4, "Lú lẫn hoặc an thần tăng sau thuốc mới",
         cond("dem.symptom_after_drug"),
         {"an_toan_ke_don": "Nghi ngờ tác dụng không mong muốn hoặc tương tác thuốc gây lú lẫn/ngủ nhiều — rà soát thuốc mới bắt đầu hoặc vừa tăng liều."},
         "IMPORTANT"),
    Rule("AD-4.8", 4, "Rối loạn nuốt với thuốc dạng viên",
         all_of(cond("dem.dysphagia_malnutrition"), cond("dem.pill_swallow_issue")),
         {"an_toan_ke_don": "Nguy cơ sặc thuốc — bác sĩ/dược sĩ đánh giá dạng bào chế thay thế (miếng dán, dung dịch); KHÔNG tự ý nghiền thuốc."},
         "IMPORTANT"),
    Rule("AD-4.9", 4, "Không tự quản lý thuốc an toàn",
         cond("dem.cannot_self_manage_meds"),
         {"quan_ly_thuoc": "Không để người bệnh tự quản lý thuốc — giao người chăm sóc dùng hộp chia thuốc và bảng nhắc liều."}),
    Rule("AD-4.10", 4, "Đa thuốc ở người bệnh sa sút trí tuệ",
         any_of(cond("so_luong_thuoc_dong_thoi", "gte", 5), cond("dem.sedative_polypharmacy")),
         {"quan_ly_thuoc": "Đa thuốc (≥ 5 thuốc) — kích hoạt rà soát tương tác, trùng hoạt chất, gánh nặng kháng cholinergic, nguy cơ ngã và lú lẫn."},
         "IMPORTANT"),
    Rule("AD-4.11", 4, "An toàn thuốc BPSD (Antipsychotic / TCA / Benzodiazepine)",
         any_of(cond("derived.dem_has_antipsychotic"), cond("derived.dem_has_tca"), cond("derived.dem_has_benzo"),
                all_of(cond("derived.dem_has_bpsd_drug"), not_(cond("dem.nonpharm_tried")))),
         {"canh_bao_bpsd_thuoc": "Rà soát thuốc hướng thần: ưu tiên biện pháp không dùng thuốc trước; Antipsychotic tăng nguy cơ tử vong & đột quỵ (dùng liều thấp nhất, đánh giá lại sau 4–12 tuần); TRÁNH TCA (kháng cholinergic mạnh) và Benzodiazepine (nguy cơ ngã & lú lẫn cấp)."},
         "SEVERE"),
    Rule("AD-4.12", 4, "Chưa có kế hoạch theo dõi an toàn thuốc mới",
         all_of(cond("derived.dem_any_planned_med"), not_(cond("dem.monitoring_plan_set"))),
         {"ke_hoach_theo_doi_thuoc": "Bổ sung lịch theo dõi sau khởi trị/đổi liều: nhận thức, hành vi, mạch, huyết áp, ECG, nguy cơ ngã, ăn uống, giấc ngủ và chức năng gan/thận."}),
    Rule("AD-4.13", 4, "An toàn thuốc DMT (ARIA-E/ARIA-H & APOE ε4 · AA 2024)",
         cond("derived.dem_has_dmt"),
         {"canh_bao_aria_dmt": "Thuốc kháng thể chống Amyloid (Lecanemab/Donanemab): bắt buộc xét nghiệm APOE ε4 (đồng hợp tử nguy cơ ARIA rất cao) và chụp MRI theo dõi ARIA-E/ARIA-H đúng lịch; tạm ngưng/ngưng ngay nếu ARIA mức độ trung bình–nặng."},
         "SEVERE"),
)


def derive_dementia(facts, medications, lineage):
    _formula(facts, lineage, "derived.dem_syndrome",
             all_of(cond("dem.duration_months", "gte", 6, "tháng"), cond("dem.memory_decline"),
                    cond("dem.other_domain_decline"), cond("dem.adl_iadl_impaired"), not_(cond("dem.delirium"))))

    dur_missing = _known(facts, "dem.duration_months") is None
    course_missing = _known(facts, "dem.insidious_onset") is None or _known(facts, "dem.progressive_decline") is None
    facts["derived.dem_course_missing"] = Fact(
        "derived.dem_course_missing", dur_missing or course_missing, "KNOWN", source_ref="derived:dem_course_missing"
    )
    mmse = _known(facts, "dem.mmse")
    facts["derived.dem_mmse_missing"] = Fact("derived.dem_mmse_missing", mmse is None, "KNOWN", source_ref="derived:dem_mmse_missing")

    # Clinical Stage 1-6 (AA 2024 + DSM-5)
    adl_imp = _known(facts, "dem.adl_iadl_impaired")
    basic_imp = _known(facts, "dem.basic_adl_impaired")
    mem = _known(facts, "dem.memory_decline")
    other = _known(facts, "dem.other_domain_decline")
    stage = None
    if adl_imp and adl_imp.value is True:
        if (mmse and mmse.value < 10) or (basic_imp and basic_imp.value is True and mmse and mmse.value < 10):
            stage = "Stage 6"
        elif (mmse and 10 <= mmse.value <= 19) or (basic_imp and basic_imp.value is True):
            stage = "Stage 5"
        elif mmse and 20 <= mmse.value <= 23:
            stage = "Stage 4"
        elif basic_imp and basic_imp.value is False:
            stage = "Stage 4"
    elif adl_imp and adl_imp.value is False:
        if (mmse and mmse.value < 24) or (mem and mem.value is True) or (other and other.value is True):
            stage = "Stage 3"
        else:
            stage = "Stage 1"
    facts["derived.dem_clinical_stage"] = Fact("derived.dem_clinical_stage", stage, "KNOWN" if stage else "MISSING", source_ref="derived:aa2024_clinical_stage")

    # Biological Stage A-D (AA 2024)
    core1 = _known(facts, "dem.core1_positive")
    tau = _known(facts, "dem.core2_tau_stage")
    bio_map = {"NONE": "Stage A", "INTERMEDIATE": "Stage B", "WIDESPREAD": "Stage C", "SEVERE_ATYPICAL": "Stage D"}
    bio_stage = bio_map.get(tau.value) if (core1 and core1.value is True and tau) else ("Stage A" if (core1 and core1.value is True) else None)
    facts["derived.dem_bio_stage"] = Fact("derived.dem_bio_stage", bio_stage, "KNOWN" if bio_stage else "MISSING", source_ref="derived:aa2024_bio_stage")

    # Eligible for Alzheimer therapy (no delirium/mass/metabolic blocking)
    _formula(facts, lineage, "derived.dem_ad_eligible",
             all_of(any_of(cond("derived.dem_syndrome"), cond("dem.core1_positive"),
                           cond("derived.dem_clinical_stage", "in", ["Stage 3", "Stage 4", "Stage 5"])),
                    not_(cond("dem.delirium"))))

    meds_norm = lineage.get("medications", [])
    complete_f = _known(facts, "ext.medications_complete")
    complete = bool(complete_f and complete_f.value is True and all(m["verified"] for m in meds_norm))

    def mflag(key, pred):
        hit = any(m["verified"] and pred(m) for m in meds_norm)
        facts[key] = Fact(key, hit if hit or complete else None, "KNOWN" if hit or complete else "MISSING", source_ref="derived:verified_medications")

    active = ("CURRENT", "PLANNED")
    achei_count = sum(1 for m in meds_norm if m["verified"] and m["scope"] in active and "ACHEI" in m["groups"])
    facts["derived.dem_duplicate_achei"] = Fact(
        "derived.dem_duplicate_achei", True if achei_count >= 2 else (False if complete else None),
        "KNOWN" if (achei_count >= 2 or complete) else "MISSING", source_ref="derived:verified_medications",
    )
    mflag("derived.dem_has_achei", lambda m: m["scope"] in active and "ACHEI" in m["groups"])
    mflag("derived.dem_has_nmda", lambda m: m["scope"] in active and "NMDA" in m["groups"])
    mflag("derived.dem_has_dmt", lambda m: m["scope"] in active and "DMT" in m["groups"])
    mflag("derived.dem_has_antipsychotic", lambda m: m["scope"] in active and "ANTIPSYCHOTIC" in m["groups"])
    mflag("derived.dem_has_ssri", lambda m: m["scope"] in active and "SSRI" in m["groups"])
    mflag("derived.dem_has_tca", lambda m: m["scope"] in active and "TCA" in m["groups"])
    mflag("derived.dem_has_benzo", lambda m: m["scope"] in active and "BENZODIAZEPINE" in m["groups"])
    mflag("derived.dem_has_bpsd_drug", lambda m: m["scope"] in active and bool(set(m["groups"]) & {"ANTIPSYCHOTIC", "SSRI", "TCA", "BENZODIAZEPINE"}))
    mflag("derived.dem_any_planned_med", lambda m: m["scope"] == "PLANNED")


def dementia_alert_triggers(rule_id, facts):
    triggers = []
    if rule_id == "AD-4.11":
        if _known(facts, "derived.dem_has_antipsychotic") and facts["derived.dem_has_antipsychotic"].value is True:
            triggers.append("Thuốc chống loạn thần (Antipsychotic): tăng nguy cơ tử vong và đột quỵ — dùng liều thấp nhất, đánh giá lại sau 4–12 tuần")
        if _known(facts, "derived.dem_has_tca") and facts["derived.dem_has_tca"].value is True:
            triggers.append("Thuốc chống trầm cảm 3 vòng (TCA): tác dụng kháng cholinergic mạnh làm nặng sa sút trí tuệ")
        if _known(facts, "derived.dem_has_benzo") and facts["derived.dem_has_benzo"].value is True:
            triggers.append("Nhóm Benzodiazepine (Diazepam/Zolpidem…): tăng mạnh nguy cơ ngã và lú lẫn cấp")
        if _known(facts, "dem.nonpharm_tried") and facts["dem.nonpharm_tried"].value is False:
            triggers.append("Chưa áp dụng biện pháp không dùng thuốc trước khi kê thuốc BPSD")
    elif rule_id == "AD-4.13":
        triggers.append("Đang dùng / dự kiến DMT chống Amyloid (Lecanemab / Donanemab): yêu cầu MRI theo dõi ARIA-E/ARIA-H")
        if _known(facts, "dem.apoe4_homozygous") and facts["dem.apoe4_homozygous"].value is True:
            triggers.append("Mang đồng hợp tử APOE ε4: nguy cơ ARIA cao nhất")
        elif _known(facts, "dem.apoe4_carrier") and facts["dem.apoe4_carrier"].value is True:
            triggers.append("Mang gen APOE ε4: tăng nguy cơ biến chứng ARIA")
        if _known(facts, "dem.aria_moderate_severe") and facts["dem.aria_moderate_severe"].value is True:
            triggers.append("Đã xuất hiện ARIA-E/ARIA-H mức độ trung bình–nặng: bác sĩ cần tạm ngưng/ngưng DMT ngay")
    elif rule_id == "AD-4.4":
        egfr = _known(facts, "labs.egfr")
        if egfr and egfr.value < 30:
            triggers.append(f"eGFR = {_fmt(egfr.value)} mL/min/1.73m² (< 30)")
        if _known(facts, "dem.liver_renal_impaired") and facts["dem.liver_renal_impaired"].value is True:
            triggers.append("Ghi nhận suy giảm chức năng gan hoặc thận")
    return triggers


DISEASES = {
    "hf": {"id": "hf", "name": "Suy tim", "short": "Suy tim", "source": "Bộ quy tắc suy tim"},
    "htn": {"id": "htn", "name": "Tăng huyết áp", "short": "Tăng huyết áp", "source": "Bộ quy tắc THA (VNHA/ESC)", "rules": HTN_RULES},
    "dementia": {"id": "dementia", "name": "Sa sút trí tuệ (Alzheimer)", "short": "Sa sút trí tuệ", "source": "Bộ quy tắc SSTT (DSM-5 & AA 2024)", "rules": DEMENTIA_RULES},
}
