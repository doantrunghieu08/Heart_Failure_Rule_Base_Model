"""Normalize manual/canonical inputs without guessing clinical measurements."""

from datetime import datetime
import math
import unicodedata
from .logic import Fact

VALID_STATUSES = {"KNOWN", "MISSING", "NOT_ASSESSED", "INVALID", "AMBIGUOUS", "CONFLICT", "STALE"}
BOOLS = {
    "kho_tho_khi_gang_suc", "kho_tho_khi_nam", "kho_tho_kich_phat_ve_dem", "met_moi",
    "phu_hai_chi_duoi", "phu_ngoai_bien", "ran_am_phoi", "tinh_mach_co_noi",
    "dai_thao_duong", "beo_phi", "benh_than_man", "tang_huyet_ap_nguyen_nhan",
    "benh_mach_vanh_nhoi_mau_co_tim", "tien_su_hoa_tri_thuoc_doc_tim",
    "ext.hf_confirmed", "ext.current_hf_symptoms", "ext.prior_hf_symptoms",
    "ext.symptom_assessment_complete", "ext.structural_abnormality", "ext.diastolic_evidence",
    "ext.rapid_need_urgent", "ext.on_oxygen", "ext.respiratory_effort",
    "ext.refractory_optimal", "ext.clinically_stable", "ext.no_severe_contraindications",
    "ext.chronic_hf", "ext.acute_hf_confirmed", "ext.hf_suspected", "ext.congestion",
    "ext.older_patient", "ext.unexplained_lvh", "ext.anginal_pain", "ext.prior_mi",
    "ext.pathological_q", "ext.angina_despite_optimal", "ext.frailty_confirmed",
    "ext.cognitive_impairment", "ext.orthostatic_protocol_verified", "ext.medications_complete",
    # THA (Hypertension) booleans
    "htn.acute_target_organ_damage", "htn.rapid_malignant", "htn.resistant",
    "htn.cv_event", "htn.target_organ_damage", "htn.metabolic_syndrome",
    "htn.smoking", "htn.dyslipidemia", "htn.pregnant", "htn.bilateral_ras",
    "htn.asthma_copd", "htn.av_block_2_3", "htn.gout",
    "htn.acei_cough", "htn.ccb_edema", "htn.dose_titration",
    # Sa sút trí tuệ / Alzheimer (DSM-5 + AA 2024) booleans
    "dem.memory_decline", "dem.other_domain_decline", "dem.adl_iadl_impaired",
    "dem.basic_adl_impaired", "dem.delirium", "dem.acute_confusion", "dem.fluctuating_course",
    "dem.insidious_onset", "dem.progressive_decline", "dem.other_cause_evident",
    "dem.sudden_onset", "dem.stepwise_decline", "dem.stroke_tia_history", "dem.focal_neuro_signs",
    "dem.depression_mood", "dem.anxiety", "dem.objective_decline_proportionate",
    "dem.metabolic_lab_abnormal", "dem.basic_labs_complete",
    "dem.symptom_after_drug", "dem.substance_alcohol", "dem.sedative_polypharmacy",
    "dem.rapid_progression", "dem.seizures_myoclonus", "dem.early_motor_disorder",
    "dem.family_history_dementia", "dem.mri_available", "dem.mri_contraindicated",
    "dem.imaging_atrophy", "dem.imaging_vascular", "dem.imaging_mass_hydrocephalus",
    "dem.core1_positive", "dem.apoe4_carrier", "dem.apoe4_homozygous", "dem.aria_moderate_severe",
    "dem.bpsd_psychosis_agitation", "dem.harm_risk", "dem.sleep_sundowning",
    "dem.motor_impairment", "dem.language_impairment", "dem.fall_risk",
    "dem.dysphagia_malnutrition", "dem.caregiver_burden", "dem.on_treatment_or_plan",
    "dem.worsening_followup", "dem.drug_allergy_or_ci", "dem.liver_renal_impaired",
    "dem.ecg_arrhythmia", "dem.cannot_self_manage_meds", "dem.nonpharm_tried",
    "dem.monitoring_plan_set", "dem.pill_swallow_issue", "dem.mmse_function_mismatch",
}
NUMBERS = {
    "tuoi": (None, 0, 120), "chieu_cao": ("cm", 0.01, None),
    "can_nang": ("kg", 0.01, None), "bmi": ("kg/m2", 0.01, None),
    "echo.ef": ("%", 0, 100), "spo2": ("%", 0, 100),
    "mach": ("/min", 0, None), "nhip_tho": ("/min", 0, None),
    "bp.systolic": ("mmHg", 0, None), "bp.diastolic": ("mmHg", 0, None),
    "bp.supine_systolic": ("mmHg", 0, None), "bp.standing_systolic": ("mmHg", 0, None),
    "bp.supine_diastolic": ("mmHg", 0, None), "bp.standing_diastolic": ("mmHg", 0, None),
    "bp.abpm_systolic": ("mmHg", 0, None), "bp.abpm_diastolic": ("mmHg", 0, None),
    "bp.hbpm_systolic": ("mmHg", 0, None), "bp.hbpm_diastolic": ("mmHg", 0, None),
    "htn.onset_age": (None, 0, 120),
    "dem.duration_months": ("tháng", 0, None), "dem.onset_age": (None, 0, 120),
    "dem.mmse": ("điểm", 0, 30),
    "labs.bnp": ("pg/mL", 0, None), "labs.ntprobnp": ("pg/mL", 0, None),
    "labs.creatinine": ("umol/L", 0, None), "labs.egfr": ("mL/min/1.73m2", 0, None),
    "labs.potassium": ("mmol/L", 0, None), "labs.sodium": ("mmol/L", 0, None),
    "so_luong_thuoc_dong_thoi": (None, 0, None),
}
ALIASES = {
    "sieu_am_tim_ef.ef": "echo.ef", "ef_hien_tai.current.ef": "echo.ef",
    "bnp_ntprobnp.bnp": "labs.bnp", "bnp_ntprobnp.ntprobnp": "labs.ntprobnp",
    "creatinin_egfr.creatinin": "labs.creatinine", "creatinin_egfr.egfr": "labs.egfr",
    "dien_giai.k": "labs.potassium", "dien_giai.na": "labs.sodium",
    "ha_t_the_nam_ngoi.systolic": "bp.supine_systolic",
    "ha_t_the_dung.systolic": "bp.standing_systolic",
    "ha_treatment.systolic": "bp.systolic", "mach_treatment": "mach", "spo2_treatment": "spo2",
    "creatinin_egfr_treatment.creatinin": "labs.creatinine",
    "creatinin_egfr_medsafety.creatinin": "labs.creatinine",
    "creatinin_egfr_treatment.egfr": "labs.egfr", "creatinin_egfr_medsafety.egfr": "labs.egfr",
    "kali_natri_gan.k": "labs.potassium", "kali_natri_dien_giai_medsafety.k": "labs.potassium",
    "kali_natri_gan.na": "labs.sodium", "kali_natri_dien_giai_medsafety.na": "labs.sodium",
}
UNIT_ALIASES = {
    "µmol/L": "umol/L", "μmol/L": "umol/L", "umol/l": "umol/L", "Umol/l": "umol/L",
    "pg/ml": "pg/mL", "mmol/l": "mmol/L", "mg/l": "mg/L",
    "kg/m²": "kg/m2", "lần/phút": "/min", "bpm": "/min", "mL/min/1.73m²": "mL/min/1.73m2",
}
SYMTOMS = ("kho_tho_khi_gang_suc", "kho_tho_khi_nam", "kho_tho_kich_phat_ve_dem",
           "met_moi", "phu_hai_chi_duoi", "phu_ngoai_bien", "ran_am_phoi", "tinh_mach_co_noi")
RISK_FACTORS = ("tang_huyet_ap_nguyen_nhan", "dai_thao_duong", "beo_phi", "benh_than_man",
                "benh_mach_vanh_nhoi_mau_co_tim", "tien_su_hoa_tri_thuoc_doc_tim")


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be an ISO 8601 string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp requires timezone")
    return parsed


def boolean(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        token = unicodedata.normalize("NFC", value).strip().casefold()
        if token in ("có", "co", "true"):
            return True
        if token in ("không", "khong", "false"):
            return False
    raise ValueError("Expected Có/Không or boolean")


def _flatten(data, prefix=""):
    for key, value in data.items():
        if not isinstance(key, str):
            raise ValueError("Fact keys must be strings")
        name = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and not {"value", "status", "source_ref"}.intersection(value):
            yield from _flatten(value, name)
        else:
            yield name, value


def _fact(key, raw, default_source):
    meta = raw if isinstance(raw, dict) else {"value": raw}
    value = meta.get("value")
    status = meta.get("status", "KNOWN")
    source = str(meta.get("source_ref", default_source))
    unit = UNIT_ALIASES.get(meta.get("unit"), meta.get("unit"))
    observed = meta.get("observed_at")
    reason = None
    def bad(reason, state="INVALID"):
        return Fact(key, None, state, unit, observed, source, reason)
    if status not in VALID_STATUSES:
        return bad("INVALID_STATUS")
    if status != "KNOWN":
        return bad(meta.get("reason", status), status)
    if value is None or (isinstance(value, str) and value.strip().casefold() in ("", "null", "chưa đánh giá")):
        return bad("NO_VALUE", "MISSING")
    try:
        if observed is not None:
            timestamp(observed)
        if key in BOOLS:
            value = boolean(value)
        if key in NUMBERS:
            required_unit, low, high = NUMBERS[key]
            if isinstance(value, bool) or not isinstance(value, (str, int, float)):
                return bad("EXPECTED_NUMBER")
            # Reject ambiguous separators instead of guessing a locale.
            if isinstance(value, str):
                if "," in value or " " in value.strip():
                    return bad("AMBIGUOUS_NUMBER_FORMAT", "AMBIGUOUS")
                value = float(value)
            if not math.isfinite(value) or value < low or (high is not None and value > high):
                return bad("OUT_OF_RANGE")
            if key in ("tuoi", "so_luong_thuoc_dong_thoi", "htn.onset_age", "dem.onset_age") and value != int(value):
                return bad("EXPECTED_INTEGER")
            if required_unit and unit != required_unit:
                return bad("UNIT_MISSING_OR_UNSUPPORTED", "AMBIGUOUS")
            if key.startswith(("labs.", "echo.", "bp.")) or key in ("mach", "nhip_tho", "spo2"):
                if observed is None:
                    reason = "OBSERVATION_TIME_UNKNOWN"
            if key in ("tuoi", "so_luong_thuoc_dong_thoi", "htn.onset_age", "dem.onset_age"):
                value = int(value)
        if key.endswith("_at"):
            timestamp(value)
        if key == "nyha" and value not in ("I", "II", "III", "IV"):
            return bad("INVALID_NYHA")
        if key == "gioi_tinh" and value not in ("Nam", "Nữ"):
            return bad("INVALID_SEX_ENUM")
        if key == "stage_suy_tim" and value not in ("A", "B", "C", "D"):
            return bad("INVALID_STAGE_ENUM")
        if key == "ext.care_setting" and value not in ("OUTPATIENT", "EMERGENCY", "INPATIENT"):
            return bad("INVALID_CARE_SETTING")
        if key == "dem.core2_tau_stage" and value not in ("NONE", "INTERMEDIATE", "WIDESPREAD", "SEVERE_ATYPICAL"):
            return bad("INVALID_TAU_STAGE")
    except (ValueError, TypeError, OverflowError):
        return bad("INVALID_VALUE_OR_TIMESTAMP")
    return Fact(key, value, "KNOWN", unit, observed, source, reason)


def normalize_case(case):
    """Return canonical facts and issues. Accept flat input or schema-style facts list."""
    if not isinstance(case, dict):
        raise ValueError("Case must be a JSON object")
    if "facts" not in case and "inputs" not in case:
        raise ValueError("Case requires facts or inputs")
    data = case.get("facts", case.get("inputs", {}))
    if isinstance(data, dict):
        pairs = list(_flatten(data))
    elif isinstance(data, list):
        if any(not isinstance(item, dict) or not isinstance(item.get("key"), str) for item in data):
            raise ValueError("Each fact requires a string key")
        pairs = [(item["key"], item) for item in data]
    else:
        raise ValueError("facts must be an object or array")
    expanded = []
    composite_keys = {name.split(".", 1)[0] for name in ALIASES}
    for key, raw in pairs:
        if key in composite_keys and isinstance(raw, dict) and isinstance(raw.get("value"), dict):
            inherited = {k: v for k, v in raw.items() if k not in ("key", "value")}
            for child_key, child in _flatten(raw["value"], key):
                child_meta = child if isinstance(child, dict) else {"value": child}
                merged = {**inherited, **child_meta}
                # A parent explicitly marked invalid/stale cannot be rehabilitated by a child.
                if inherited.get("status", "KNOWN") != "KNOWN":
                    merged["status"] = inherited["status"]
                expanded.append((child_key, merged))
        else:
            expanded.append((key, raw))
    facts, issues = {}, []
    # Output registry keys are rejected by the orchestrator before entering this boundary.
    for original_key, raw in expanded:
        if original_key in {"ext.diagnosis_codes", "ChanDoanICD", "ICDChinh", "ICDPhu", "MaBenhKemTheo"}:
            continue
        key = ALIASES.get(original_key, original_key)
        fact = _fact(key, raw, f"manual:{original_key}")
        old = facts.get(key)
        if old is not None and (old.value, old.unit, old.status) != (fact.value, fact.unit, fact.status):
            fact = Fact(key, status="CONFLICT", source_ref=f"{old.source_ref};{fact.source_ref}", reason="CONFLICTING_ALIASES")
        facts[key] = fact
    for key, fact in facts.items():
        if fact.status not in ("KNOWN", "MISSING", "NOT_ASSESSED"):
            issues.append({"key": key, "status": fact.status, "reason": fact.reason})
        elif fact.reason == "OBSERVATION_TIME_UNKNOWN":
            issues.append({"key": key, "status": "KNOWN", "reason": fact.reason, "severity": "WARNING"})
    return facts, issues
