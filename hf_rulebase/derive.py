"""Derived facts, with lineage; no diagnosis is inferred from ICD alone."""

from functools import lru_cache
from importlib.resources import files
import json
import re

from .logic import Fact, evaluate
from .normalize import RISK_FACTORS, SYMTOMS, timestamp
from .rules import C, DIAGNOSTIC_HF, all_of, any_of, cond


def derive(facts, medications):
    facts = dict(facts)
    lineage = {}

    def formula(key, expr):
        trace = evaluate(expr, facts)
        lineage[key] = trace
        facts[key] = Fact(key, trace["result"] == "TRUE" if trace["result"] != "UNKNOWN" else None,
                          "KNOWN" if trace["result"] != "UNKNOWN" else "MISSING",
                          source_ref=f"derived:{key}")

    positive = any_of(cond("ext.current_hf_symptoms"), cond("ext.prior_hf_symptoms"),
                      *(cond(k) for k in SYMTOMS))
    formula("derived.symptoms", positive)
    complete = facts.get("ext.symptom_assessment_complete", Fact("ext.symptom_assessment_complete"))
    if facts["derived.symptoms"].value is False and not (complete.status == "KNOWN" and complete.value is True):
        facts["derived.symptoms"] = Fact("derived.symptoms", status="MISSING", reason="COMPLETE_ASSESSMENT_REQUIRED_FOR_NEGATIVE")
    # Explicitly assessed current/prior negatives can establish absence only with a complete assessment.
    if facts["derived.symptoms"].status != "KNOWN":
        absent = evaluate(all_of(cond("ext.symptom_assessment_complete"),
                         cond("ext.current_hf_symptoms", value=False), cond("ext.prior_hf_symptoms", value=False)), facts)
        if absent["result"] == "TRUE":
            facts["derived.symptoms"] = Fact("derived.symptoms", False, "KNOWN", source_ref="derived:complete_symptom_assessment")
            lineage["derived.symptoms"] = absent
    current = facts.get("ext.current_hf_symptoms", Fact("ext.current_hf_symptoms"))
    if current.status == "KNOWN" and current.value is False and any(
            facts.get(k, Fact(k)).status == "KNOWN" and facts[k].value is True for k in SYMTOMS):
        facts["derived.symptoms"] = Fact("derived.symptoms", status="CONFLICT", reason="CURRENT_SYMPTOM_SUMMARY_CONTRADICTS_SIGNS", source_ref="derived:symptom_consistency")
    formula("derived.risk", any_of(*(cond(k) for k in RISK_FACTORS)))
    formula("derived.peptide_outpatient", all_of(cond("ext.care_setting", value="OUTPATIENT"), any_of(
        cond("labs.bnp", "gte", 35, "pg/mL"), cond("labs.ntprobnp", "gte", 125, "pg/mL"))))
    formula("derived.peptide_acute", any_of(cond("labs.bnp", "gte", 100, "pg/mL"), cond("labs.ntprobnp", "gte", 300, "pg/mL")))
    formula("derived.stage_c_criteria", C)
    formula("derived.hfref", all_of(DIAGNOSTIC_HF, cond("echo.ef", "lte", 40, "%")))
    formula("derived.hfmref", all_of(DIAGNOSTIC_HF, cond("echo.ef", "gte", 41, "%"), cond("echo.ef", "lte", 49, "%")))
    formula("derived.hfpef", all_of(cond("derived.symptoms"), cond("echo.ef", "gte", 50, "%"), cond("ext.diastolic_evidence")))
    formula("derived.acute_hf", any_of(cond("ext.acute_hf_confirmed"), all_of(cond("ext.rapid_need_urgent"), cond("derived.peptide_acute"))))
    formula("derived.suspected", any_of(cond("ext.hf_suspected"), cond("derived.symptoms"), cond("derived.risk")))
    formula("derived.congestion", any_of(cond("ext.congestion"), cond("phu_ngoai_bien"), cond("phu_hai_chi_duoi"), cond("ran_am_phoi"), cond("tinh_mach_co_noi")))
    formula("derived.danger", any_of(cond("bp.systolic", "lt", 90, "mmHg"), cond("nhip_tho", "gt", 25, "/min"),
             cond("mach", "lt", 40, "/min"), cond("mach", "gt", 130, "/min"),
             all_of(cond("spo2", "lt", 90, "%"), cond("ext.on_oxygen")), cond("ext.respiratory_effort")))
    formula("derived.biochemical_alarm", any_of(
        cond("labs.potassium", "gt", 5.0, "mmol/L"),
        cond("labs.creatinine", "gt", 221, "umol/L"),
        cond("labs.egfr", "lt", 30, "mL/min/1.73m2"),
    ))
    h, w = facts.get("chieu_cao", Fact("chieu_cao")), facts.get("can_nang", Fact("can_nang"))
    if h.status == w.status == "KNOWN":
        computed = w.value / (h.value / 100) ** 2
        existing = facts.get("bmi")
        if existing and existing.status == "KNOWN" and abs(existing.value-computed) > 0.1:
            facts["bmi"] = Fact("bmi", status="CONFLICT", source_ref="derived:bmi", reason="INPUT_DIFFERS_FROM_COMPUTED_BMI")
        elif existing is None or existing.status == "MISSING":
            facts["bmi"] = Fact("bmi", computed, "KNOWN", "kg/m2", source_ref="derived:can_nang,chieu_cao")
    lying = facts.get("bp.supine_systolic", Fact("bp.supine_systolic"))
    standing = facts.get("bp.standing_systolic", Fact("bp.standing_systolic"))
    protocol = facts.get("ext.orthostatic_protocol_verified", Fact("ext.orthostatic_protocol_verified"))
    if lying.status == standing.status == protocol.status == "KNOWN" and protocol.value is True:
        facts["derived.orthostatic_drop"] = Fact("derived.orthostatic_drop", lying.value-standing.value, "KNOWN", "mmHg", source_ref="derived:paired_bp_verified_protocol")
        lineage["derived.orthostatic_drop"] = {"inputs": [lying.to_dict(), standing.to_dict(), protocol.to_dict()]}
    medication_facts(facts, medications, lineage)
    return facts, lineage


# Exact generic ingredients only (distilled from thuốc.xlsx + S1). Brand names remain unclassified.
# ponytail: static dict instead of runtime thuốc.xlsx parsing (968 rows collapse to 24 active ingredients,
# and Sheet1 TenThuoc is misaligned); add a loader only if the hospital formulary changes dynamically.
CLASSES = {
    "captopril": "ACEI", "enalapril": "ACEI", "enalaprin": "ACEI", "lisinopril": "ACEI",
    "perindopril": "ACEI", "perindoril": "ACEI", "ramipril": "ACEI",
    "candesartan": "ARB", "irbesartan": "ARB", "losartan": "ARB", "telmisartan": "ARB", "valsartan": "ARB",
    "atenolol": "BETA_BLOCKER", "bisoprolol": "BETA_BLOCKER", "carvedilol": "BETA_BLOCKER",
    "metoprolol": "BETA_BLOCKER", "nebivolol": "BETA_BLOCKER",
    "amlodipine": "CCB", "amlodipin": "CCB", "diltiazem": "CCB", "felodipine": "CCB", "felodipin": "CCB",
    "lercanidipine": "CCB", "nifedipine": "CCB", "nifedipin": "CCB",
    "furosemide": "DIURETIC", "furosemid": "DIURETIC", "indapamide": "DIURETIC", "indapamid": "DIURETIC",
    "hydrochlorothiazide": "DIURETIC", "hydrochlorothiazid": "DIURETIC", "hydroclorothiazide": "DIURETIC",
    "hydroclorothiazid": "DIURETIC", "hydrochlothiazid": "DIURETIC", "hydroclothiazide": "DIURETIC",
    "hypochlorothiazide": "DIURETIC", "hypoclorothiazide": "DIURETIC",
    "spironolactone": "MRA", "spironolacton": "MRA",
    "dapagliflozin": "SGLT2I", "empagliflozin": "SGLT2I",
    "pioglitazone": "TZD", "rosiglitazone": "TZD",
    "atorvastatin": "OTHER",
    # Sa sút trí tuệ / Alzheimer & BPSD drug classes
    "donepezil": "ACHEI", "rivastigmine": "ACHEI", "galantamine": "ACHEI",
    "memantine": "NMDA",
    "lecanemab": "DMT", "donanemab": "DMT",
    "quetiapine": "ANTIPSYCHOTIC", "risperidone": "ANTIPSYCHOTIC", "aripiprazole": "ANTIPSYCHOTIC",
    "olanzapine": "ANTIPSYCHOTIC", "haloperidol": "ANTIPSYCHOTIC",
    "sertraline": "SSRI", "escitalopram": "SSRI",
    "amitriptyline": "TCA", "imipramine": "TCA", "clomipramine": "TCA",
    "diazepam": "BENZODIAZEPINE", "zolpidem": "BENZODIAZEPINE", "lorazepam": "BENZODIAZEPINE", "alprazolam": "BENZODIAZEPINE",
    "melatonin": "OTHER", "trazodone": "OTHER",
}
THIAZIDE_TOKENS = {
    "indapamide", "indapamid", "hydrochlorothiazide", "hydrochlorothiazid",
    "hydroclorothiazide", "hydroclorothiazid", "hydrochlothiazid", "hydroclothiazide",
    "hypochlorothiazide", "hypoclorothiazide",
}
INGREDIENT_CATALOG = sorted({
    "amlodipine", "amitriptyline", "aripiprazole", "atenolol", "atorvastatin", "bisoprolol", "candesartan",
    "captopril", "carvedilol", "dapagliflozin", "diazepam", "diltiazem", "donanemab", "donepezil", "empagliflozin",
    "enalapril", "escitalopram", "felodipine", "furosemide", "galantamine", "hydrochlorothiazide", "indapamide",
    "irbesartan", "lecanemab", "lercanidipine", "lisinopril", "losartan", "melatonin", "memantine", "metoprolol",
    "nebivolol", "nifedipine", "perindopril", "pioglitazone", "quetiapine", "ramipril", "risperidone",
    "rivastigmine", "rosiglitazone", "sacubitril/valsartan", "sertraline", "spironolactone", "telmisartan",
    "trazodone", "valsartan", "zolpidem",
})
SUPPORTED_CLASSES = {
    "ACEI", "ARNI", "ARB", "BETA_BLOCKER", "CCB", "DIURETIC", "THIAZIDE", "MRA", "SGLT2I",
    "NSAID", "CORTICOID", "TZD", "CLASS_I_ANTIARRHYTHMIC",
    "ACHEI", "NMDA", "DMT", "ANTIPSYCHOTIC", "SSRI", "TCA", "BENZODIAZEPINE", "OTHER",
}
_DOSE_OR_SALT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mg|mcg|g|ml)\b|\b(?:fumarat[e]?|funmaralate|cilexetil|potassium|succinat[e]?|retard)\b"
)
_BRAND_PARENS = re.compile(r"\([^)]*\)")


@lru_cache(maxsize=1)
def _brand_formulary():
    return json.loads(files("hf_rulebase").joinpath("data/drug_formulary.json").read_text(encoding="utf-8"))


def lookup_brand(raw_name):
    """Exact TenBietDuoc lookup from thuốc.xlsx (strips schedule parentheses and leading dots/spaces)."""
    if not isinstance(raw_name, str):
        return None
    key = " ".join(_BRAND_PARENS.sub("", raw_name).lstrip(". ").split()).casefold()
    found = _brand_formulary().get(key)
    return list(found) if found else None


def _ingredient_groups(ingredients):
    tokens = []
    for raw in ingredients:
        for part in re.split(r"[+/]", raw):
            token = " ".join(_DOSE_OR_SALT.sub("", part.casefold()).split())
            if token:
                tokens.append(token)
    groups = set()
    if {"sacubitril", "valsartan"} <= set(tokens):
        groups.add("ARNI")
        tokens = [t for t in tokens if t not in ("sacubitril", "valsartan")]
    groups.update(CLASSES[t] for t in tokens if t in CLASSES)
    if any(t in THIAZIDE_TOKENS for t in tokens):
        groups.add("THIAZIDE")
    return groups


def medication_facts(facts, medications, lineage):
    if not isinstance(medications, list) or any(not isinstance(m, dict) for m in medications):
        raise ValueError("medications must be an array of objects")
    normalized = []
    for index, med in enumerate(medications):
        groups = set()
        ingredients = med.get("ingredients", [])
        scope = med.get("scope", "UNKNOWN")
        verified = med.get("mapping_status") == "VERIFIED" and scope in ("CURRENT", "PLANNED", "HISTORICAL")
        if not isinstance(ingredients, list) or any(not isinstance(i, str) for i in ingredients):
            verified = False
            ingredients = []
        if verified:
            classes = med.get("classes", [])
            if not isinstance(classes, list) or any(c not in SUPPORTED_CLASSES for c in classes):
                verified = False
            else:
                groups.update(classes)
                groups.update(_ingredient_groups(ingredients))
        normalized.append({"index": index, "scope": scope, "groups": sorted(groups), "verified": verified and bool(groups),
                           "last_dose_at": med.get("last_dose_at"), "first_dose_at": med.get("first_dose_at")})
    lineage["medications"] = normalized
    complete_fact = facts.get("ext.medications_complete", Fact("ext.medications_complete"))
    complete = complete_fact.status == "KNOWN" and complete_fact.value is True and all(m["verified"] for m in normalized)

    def group_fact(key, predicate):
        hit = any(m["verified"] and predicate(m) for m in normalized)
        facts[key] = Fact(key, hit if hit or complete else None, "KNOWN" if hit or complete else "MISSING", source_ref="derived:verified_medications")

    group_fact("derived.arni_present", lambda m: m["scope"] in ("CURRENT", "PLANNED") and "ARNI" in m["groups"])
    group_fact("derived.current_acei", lambda m: m["scope"] == "CURRENT" and "ACEI" in m["groups"])
    group_fact("derived.raas_or_mra", lambda m: m["scope"] in ("CURRENT", "PLANNED") and bool(set(m["groups"]) & {"ACEI", "ARB", "ARNI", "MRA"}))
    group_fact("derived.new_risky_drug", lambda m: m["scope"] == "PLANNED" and bool(set(m["groups"]) & {"NSAID", "CORTICOID", "TZD", "CLASS_I_ANTIARRHYTHMIC"}))
    aceis = [m for m in normalized if m["verified"] and "ACEI" in m["groups"] and m["scope"] in ("CURRENT", "HISTORICAL")]
    arnis = [m for m in normalized if m["verified"] and "ARNI" in m["groups"] and m["scope"] in ("CURRENT", "PLANNED")]
    if aceis and arnis:
        try:
            last = max(timestamp(m["last_dose_at"]) for m in aceis)
            first = min(timestamp(m["first_dose_at"]) for m in arnis)
            hours = (first-last).total_seconds()/3600
            facts["derived.washout_violation"] = Fact("derived.washout_violation", hours < 36, "KNOWN", source_ref="derived:medication_times")
            lineage["derived.washout_violation"] = {"last_acei": last.isoformat(), "first_arni": first.isoformat(), "elapsed_hours": hours}
        except (ValueError, TypeError):
            facts["derived.washout_violation"] = Fact("derived.washout_violation", status="MISSING", reason="VERIFIED_DOSE_TIMES_REQUIRED")
    elif complete:
        facts["derived.washout_violation"] = Fact("derived.washout_violation", False, "KNOWN", source_ref="derived:complete_medication_history")
