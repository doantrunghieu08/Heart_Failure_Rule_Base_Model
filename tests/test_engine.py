from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest

from hf_rulebase import evaluate_case, normalize_case
from hf_rulebase.engine import registry
from hf_rulebase.logic import Fact, Truth, combine, evaluate
from hf_rulebase.rules import RULES, cond

AT = "2026-11-22T08:00:00+07:00"


def measurement(value, unit):
    return {"value": value, "unit": unit, "observed_at": AT}


def result(case, rule):
    return next(r for r in evaluate_case(case)["rule_evaluations"] if r["rule_id"] == rule)


def base_case():
    return {"facts": {"ext.hf_confirmed": True, "ext.current_hf_symptoms": True,
                      "ext.prior_hf_symptoms": False, "ext.symptom_assessment_complete": True,
                      "ext.structural_abnormality": True, "echo.ef": measurement(35, "%"),
                      "ext.chronic_hf": True, "ext.clinically_stable": True,
                      "ext.no_severe_contraindications": True, "nyha": "II"}}


class LogicTests(unittest.TestCase):
    def test_truth_tables(self):
        for a in Truth:
            for b in Truth:
                with self.subTest(a=a, b=b):
                    expected_and = Truth.FALSE if Truth.FALSE in (a, b) else Truth.UNKNOWN if Truth.UNKNOWN in (a, b) else Truth.TRUE
                    expected_or = Truth.TRUE if Truth.TRUE in (a, b) else Truth.UNKNOWN if Truth.UNKNOWN in (a, b) else Truth.FALSE
                    self.assertEqual(combine("all", [a, b]), expected_and)
                    self.assertEqual(combine("any", [a, b]), expected_or)

    def test_not_unknown(self):
        self.assertEqual(evaluate({"not": cond("x")}, {})["result"], "UNKNOWN")

    def test_numeric_bool_rejected(self):
        self.assertEqual(evaluate(cond("x", "lt", 40), {"x": Fact("x", True, "KNOWN")})["result"], "UNKNOWN")

    def test_bad_operator(self):
        with self.assertRaises(ValueError):
            evaluate(cond("x", "run_code", True), {"x": Fact("x", True, "KNOWN")})


class NormalizationTests(unittest.TestCase):
    def test_null_vs_false(self):
        f, _ = normalize_case({"facts": {"met_moi": "Không", "beo_phi": "NULL", "tuoi": 0}})
        self.assertIs(f["met_moi"].value, False)
        self.assertEqual(f["beo_phi"].status, "MISSING")
        self.assertEqual(f["tuoi"].value, 0)

    def test_units_required(self):
        f, _ = normalize_case({"facts": {"labs.ntprobnp": {"value": 500, "observed_at": AT}}})
        self.assertEqual(f["labs.ntprobnp"].status, "AMBIGUOUS")

    def test_observation_time_not_encounter_date(self):
        f, _ = normalize_case({"encounter_date": "2026-11-22", "facts": {"labs.ntprobnp": {"value": 500, "unit": "pg/mL"}}})
        self.assertEqual(f["labs.ntprobnp"].status, "KNOWN")
        self.assertIsNone(f["labs.ntprobnp"].observed_at)
        self.assertEqual(f["labs.ntprobnp"].reason, "OBSERVATION_TIME_UNKNOWN")

    def test_naive_timestamp_invalid(self):
        f, _ = normalize_case({"facts": {"echo.ef": {"value": 35, "unit": "%", "observed_at": "2026-11-22T08:00:00"}}})
        self.assertEqual(f["echo.ef"].status, "INVALID")

    def test_alias_conflict(self):
        f, _ = normalize_case({"facts": {"echo.ef": measurement(35, "%"), "sieu_am_tim_ef": {"ef": measurement(55, "%")}}})
        self.assertEqual(f["echo.ef"].status, "CONFLICT")

    def test_canonical_composite(self):
        f, _ = normalize_case({"facts": [{"key": "sieu_am_tim_ef", "value": {"ef": 35}, "unit": "%", "observed_at": AT, "source_ref": "manual:echo"}]})
        self.assertEqual(f["echo.ef"].value, 35)
        self.assertEqual(f["echo.ef"].source_ref, "manual:echo")

    def test_composite_parent_stale(self):
        f, _ = normalize_case({"facts": [{"key": "sieu_am_tim_ef", "status": "STALE", "value": {"ef": {"value": 35, "status": "KNOWN", "unit": "%", "observed_at": AT}}}]})
        self.assertEqual(f["echo.ef"].status, "STALE")

    def test_invalid_ranges_and_formats(self):
        for key, value in (("tuoi", 121), ("tuoi", 2.5), ("tuoi", True), ("chieu_cao", {"value": 0, "unit": "cm"}),
                           ("echo.ef", measurement(-1, "%")), ("echo.ef", measurement(101, "%")),
                           ("labs.potassium", measurement("5,2", "mmol/L")), ("gioi_tinh", "Unknown")):
            with self.subTest(key=key, value=value):
                f, _ = normalize_case({"facts": {key: value}})
                self.assertNotEqual(f[key].status, "KNOWN")

    def test_nonfinite(self):
        f, _ = normalize_case({"facts": {"echo.ef": measurement(float("nan"), "%")}})
        self.assertEqual(f["echo.ef"].status, "INVALID")

    def test_bad_envelope(self):
        for case in ([], {}, {"facts": 12}, {"facts": ["bad"]}):
            with self.subTest(case=case), self.assertRaises(ValueError):
                evaluate_case(case)

    def test_outputs_and_derived_inputs_rejected(self):
        for key in ("kieu_hinh_ef", "derived.stage", "du_bao_tu_vong"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate_case({"facts": {key: "HFrEF"}})

    def test_bmi(self):
        r = evaluate_case({"facts": {"chieu_cao": {"value": 200, "unit": "cm"}, "can_nang": {"value": 80, "unit": "kg"}}})
        bmi = next(f for f in r["normalization"]["facts"] if f["key"] == "bmi")
        self.assertEqual(bmi["value"], 20)


class ModelTests(unittest.TestCase):
    def test_sequential_steps_defer_tests_and_medication_rules_until_requested(self):
        case = base_case()
        case['medications'] = [
            {'scope':'CURRENT','mapping_status':'VERIFIED','ingredients':['enalapril']},
            {'scope':'PLANNED','mapping_status':'VERIFIED','ingredients':['sacubitril/valsartan']},
        ]
        snapshots=[]
        for step, active in ((1,[1]), (2,[1,2]), (3,[1,2,3]), (4,[1,2,3,4])):
            r=evaluate_case(case, workflow_step=step)
            self.assertEqual(r['workflow']['evaluated_model_ids'], active)
            snapshots.append(r['snapshot_hash'])
            for row in r['rule_evaluations']:
                if row['model_id'] not in active:
                    self.assertEqual(row['result'],'DEFERRED')
            self.assertTrue(all(item['model_id'] in active for item in r['recommendations']))
            if step<4:
                self.assertFalse(any(a['model_id']==4 for a in r['alerts']))
                self.assertTrue(all(o['status']=='DEFERRED' for o in r['model_results'][3]['outputs'].values()))
            else:
                self.assertTrue(any(a['rule_id']=='4.1' for a in r['alerts']))
        self.assertEqual(len(set(snapshots)),4)

    def test_medication_safety_consumes_diagnostic_output_without_reentering_hf(self):
        case = {'facts':{'kho_tho_khi_gang_suc':True, 'ext.structural_abnormality':True},
                'medications':[{'scope':'PLANNED','mapping_status':'VERIFIED','ingredients':['pioglitazone']}]}
        r=evaluate_case(case)
        self.assertEqual(r['model_results'][0]['outputs']['xac_suat_suy_tim']['value'],'Stage C')
        self.assertEqual(next(e for e in r['rule_evaluations'] if e['rule_id']=='4.3')['result'],'TRUE')
        context=next(f for f in r['normalization']['facts'] if f['key']=='derived.hf_context')
        self.assertEqual(context['source_ref'],'derived:model1-clinical-evidence')
        self.assertEqual(r['derived_lineage']['derived.hf_context']['result'],'TRUE')

    def test_early_steps_do_not_validate_future_medication_inputs(self):
        case={'facts':{'kho_tho_khi_gang_suc':True},'medications':'not yet reconciled'}
        self.assertEqual(evaluate_case(case, workflow_step=1)['workflow']['current_step'],1)
        self.assertEqual(evaluate_case(case, workflow_step=3)['workflow']['current_step'],3)
        with self.assertRaises(ValueError):evaluate_case(case, workflow_step=4)
        for step in (0,5,True,'2',1.5):
            with self.subTest(step=step),self.assertRaises(ValueError):evaluate_case({'facts':{}},workflow_step=step)

    def test_clinician_confirmation_does_not_substitute_for_diagnostic_evidence(self):
        r = evaluate_case({"facts": {"ext.hf_confirmed": True}})
        self.assertEqual(r["assessment"]["hf_status"], "INSUFFICIENT_DATA")
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "2.2")["result"], "TRUE")
        self.assertIsNone(r["assessment"]["disease_probability_percent"])
        self.assertIsNone(r["model_results"][0]["outputs"]["xac_suat_suy_tim"]["value"])
        self.assertIsNone(r["model_results"][0]["outputs"]["kieu_hinh_ef"]["value"])

    def test_clinical_evidence_and_ef_classify_without_diagnosis_labels(self):
        r = evaluate_case({"facts": {"kho_tho_khi_gang_suc": True, "ext.structural_abnormality": True,
                                    "echo.ef": {"value": 35, "unit": "%"}}})
        self.assertEqual(r["model_results"][0]["outputs"]["kieu_hinh_ef"]["value"], "HFrEF")
        self.assertIn("echo.ef", r["assessment"]["measurement_times_unknown"])
        self.assertTrue(any(i["reason"] == "OBSERVATION_TIME_UNKNOWN" for i in r["normalization"]["issues"]))
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "3.1")["result"], "UNKNOWN")
        self.assertEqual(r["assessment"]["hf_status"], "RULE_SUPPORTED")

    def test_diagnostic_results_are_independent_of_existing_diagnosis(self):
        clinical = {"kho_tho_khi_gang_suc": True, "ext.structural_abnormality": True,
                    "echo.ef": {"value": 35, "unit": "%"}}
        baseline = evaluate_case({"facts": clinical})["model_results"][0]
        for confirmation in (True, False):
            result = evaluate_case({"facts": {**clinical, "ext.hf_confirmed": confirmation}})
            self.assertEqual(result["model_results"][0], baseline)
        labels = evaluate_case({"facts": {"ICDChinh": "I50", "ext.diagnosis_codes": ["I50"]}})
        self.assertEqual(labels["assessment"]["hf_status"], "INSUFFICIENT_DATA")
        self.assertNotIn("ICDChinh", {f["key"] for f in labels["normalization"]["facts"]})
        self.assertNotIn("ext.diagnosis_codes", {f["key"] for f in labels["normalization"]["facts"]})

    def test_rule_coverage_counts_true_and_false_and_excludes_disabled(self):
        for case in ({"facts": {}}, base_case(), {"facts": {"ext.hf_confirmed": False}}):
            r = evaluate_case(case)
            c = r["assessment"]["rule_coverage"]
            self.assertEqual(c["assessed"], sum(e["result"] in ("TRUE", "FALSE") for e in r["rule_evaluations"]))
            self.assertEqual(c["executable"], 22)
            self.assertEqual(c["percent"], round(100*c["assessed"]/22, 1))
            self.assertEqual(c["assessed"]+c["unknown"]+c["disabled"], 23)

    def test_catalogue_and_coverage(self):
        r = evaluate_case({"facts": {}})
        self.assertEqual(len(RULES), 23)
        self.assertEqual(len({x.id for x in RULES}), 23)
        self.assertEqual(len(registry()["fields"]), 206)
        self.assertEqual(sum(len(m["outputs"]) for m in r["model_results"]), 65)
        self.assertEqual(sum(len(m) for m in r["normalization"]["model_inputs"].values()), 141)
        self.assertEqual(r["coverage"]["disabled_rule_ids"], ["3.6"])

    def test_ef_boundaries(self):
        for ef, label in ((40, "HFrEF"), (40.5, None), (41, "HFmrEF"), (49, "HFmrEF"), (49.5, None), (50, "HFpEF")):
            case = base_case()
            case["facts"].update({"echo.ef": measurement(ef, "%"), "ext.diastolic_evidence": True})
            with self.subTest(ef=ef):
                value = evaluate_case(case)["model_results"][0]["outputs"]["kieu_hinh_ef"]
                self.assertEqual(value["value"], label)
                if label is None:
                    self.assertEqual(value["status"], "AMBIGUOUS")

    def test_hfpef_needs_evidence(self):
        case = base_case()
        case["facts"]["echo.ef"] = measurement(55, "%")
        self.assertEqual(result(case, "1.7")["result"], "UNKNOWN")

    def test_stage_a_requires_complete_negatives(self):
        case = {"facts": {"ext.current_hf_symptoms": False, "ext.prior_hf_symptoms": False,
                          "ext.structural_abnormality": False, "dai_thao_duong": True}}
        self.assertEqual(result(case, "1.1")["result"], "UNKNOWN")
        case["facts"]["ext.symptom_assessment_complete"] = True
        self.assertEqual(result(case, "1.1")["result"], "TRUE")

    def test_symptom_history_prevents_a(self):
        case = {"facts": {"ext.current_hf_symptoms": False, "ext.prior_hf_symptoms": True,
                          "ext.symptom_assessment_complete": True, "ext.structural_abnormality": False,
                          "dai_thao_duong": True}}
        self.assertEqual(result(case, "1.1")["result"], "FALSE")

    def test_d_wins_c(self):
        case = base_case()
        case["facts"].update(nyha="IV", **{"ext.refractory_optimal": True})
        r = evaluate_case(case)
        self.assertEqual(r["model_results"][0]["outputs"]["xac_suat_suy_tim"]["value"], "Stage D")
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "3.1")["result"], "FALSE")

    def test_s1_peptide_boundaries(self):
        for key, cutoff in (("labs.bnp", 35), ("labs.ntprobnp", 125)):
            for value in (cutoff-1, cutoff):
                case = {"facts": {key: measurement(value, "pg/mL"), "ext.care_setting": "OUTPATIENT",
                                  "ext.current_hf_symptoms": False, "ext.prior_hf_symptoms": False,
                                  "ext.symptom_assessment_complete": True, "ext.structural_abnormality": False}}
                with self.subTest(key=key, value=value):
                    self.assertEqual(result(case, "1.2")["result"], "TRUE" if value == cutoff else "UNKNOWN")
                    # Other peptide was not assessed: below one threshold does not establish both negatives.

    def test_icu_boundaries(self):
        baseline = {"ext.acute_hf_confirmed": True, "bp.systolic": measurement(100, "mmHg"),
                    "nhip_tho": measurement(20, "/min"), "mach": measurement(70, "/min"),
                    "spo2": measurement(98, "%"), "ext.on_oxygen": True, "ext.respiratory_effort": False}
        for key, value, unit, hit in (("bp.systolic", 89, "mmHg", True), ("bp.systolic", 90, "mmHg", False),
                ("nhip_tho", 25, "/min", False), ("nhip_tho", 26, "/min", True),
                ("mach", 39, "/min", True), ("mach", 40, "/min", False),
                ("mach", 130, "/min", False), ("mach", 131, "/min", True)):
            case = {"facts": {**baseline, key: measurement(value, unit)}}
            with self.subTest(key=key, value=value):
                self.assertEqual(result(case, "1.9")["result"], "TRUE" if hit else "FALSE")

    def test_danger_without_hf_context_still_visible(self):
        r = evaluate_case({"facts": {"bp.systolic": measurement(80, "mmHg")}})
        alert = next(a for a in r["alerts"] if a["rule_id"] == "1.9-context-incomplete")
        self.assertTrue(any("80 mmHg" in t for t in alert["triggers"]))
        self.assertIn("80 mmHg", alert["message"])

    def test_low_spo2_needs_oxygen_context(self):
        self.assertEqual(result({"facts": {"ext.acute_hf_confirmed": True, "spo2": measurement(89, "%")}}, "1.9")["result"], "UNKNOWN")

    def test_lab_does_not_wait_for_ef(self):
        case = {"facts": {"ext.hf_suspected": True, "labs.ntprobnp": measurement(650, "pg/mL"),
                          "labs.potassium": measurement(5.2, "mmol/L"), "labs.sodium": measurement(138, "mmol/L")}}
        r = evaluate_case(case, workflow_step=2)
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "2.1")["result"], "TRUE")
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "2.2")["result"], "TRUE")
        ls = r["model_results"][1]["lab_summary"]
        self.assertIn("BNP hoặc NT-proBNP", ls["already_done"])
        self.assertIn("Na, K", ls["already_done"])
        self.assertNotIn("BNP hoặc NT-proBNP", ls["needed"])
        self.assertIn("Siêu âm tim qua thành ngực", ls["needed"])
        by_key = {item["key"]: item for item in ls["interpreted"]}
        self.assertEqual(by_key["labs.ntprobnp"]["status"], "abnormal")
        self.assertEqual(by_key["labs.potassium"]["status"], "warn")

    def test_no_automatic_age_threshold(self):
        case = base_case()
        case["facts"].update(tuoi=95, **{"echo.ef": measurement(55, "%"), "ext.diastolic_evidence": True, "ext.unexplained_lvh": True})
        self.assertEqual(result(case, "2.4")["result"], "UNKNOWN")

    def test_treatment_gating(self):
        case = base_case()
        self.assertEqual(result(case, "3.1")["result"], "TRUE")
        del case["facts"]["ext.no_severe_contraindications"]
        self.assertEqual(result(case, "3.1")["result"], "UNKNOWN")

    def test_hfpef_treatment_needs_confirmed_hf(self):
        case = base_case()
        case["facts"].update({"echo.ef": measurement(55, "%"), "ext.diastolic_evidence": True, "ext.hf_confirmed": False})
        self.assertEqual(result(case, "3.4")["result"], "FALSE")

    def test_contradictory_symptoms(self):
        case = base_case()
        case["facts"].update({"ext.current_hf_symptoms": False, "met_moi": True})
        self.assertEqual(result(case, "1.3")["result"], "UNKNOWN")

    def test_m3_input_view_receives_stage(self):
        r = evaluate_case(base_case())
        self.assertEqual(r["normalization"]["model_inputs"]["3"]["stage_suy_tim"]["value"], "C")

    def test_disabled_rules(self):
        row = result({"facts": {"ext.diuretic_poor_response": True}}, "3.6")
        self.assertEqual(row["result"], "DISABLED")
        self.assertIsNone(row["trace"])

    def test_preliminary_peptide_signal_preserves_unknown_stage(self):
        r = evaluate_case({"facts": {"ext.care_setting": "OUTPATIENT", "labs.ntprobnp": measurement(419, "pg/mL")}})
        self.assertEqual(r["assessment"]["hf_status"], "INSUFFICIENT_DATA")
        self.assertIsNone(r["model_results"][0]["outputs"]["xac_suat_suy_tim"]["value"])
        self.assertEqual(r["assessment"]["preliminary_signal"]["code"], "OBJECTIVE_EVIDENCE_NEEDS_SYMPTOMS")
        # Once symptoms are entered, Stage C fires and preliminary_signal clears.
        r2 = evaluate_case({"facts": {"ext.care_setting": "OUTPATIENT", "labs.ntprobnp": measurement(419, "pg/mL"), "ext.current_hf_symptoms": True}})
        self.assertEqual(r2["model_results"][0]["outputs"]["xac_suat_suy_tim"]["value"], "Stage C")
        self.assertIsNone(r2["assessment"]["preliminary_signal"])

    def test_rule_4_2_biochemical_boundaries_and_unverified_guard(self):
        raas = [{"ingredients": ["perindopril"], "scope": "CURRENT", "mapping_status": "VERIFIED"}]
        for labs, expected_res, expected_sev in (
            ({"labs.potassium": measurement(5.0, "mmol/L"), "labs.creatinine": measurement(221, "umol/L"), "labs.egfr": measurement(30, "mL/min/1.73m2")}, "FALSE", None),
            ({"labs.potassium": measurement(5.1, "mmol/L")}, "TRUE", "IMPORTANT"),
            ({"labs.potassium": measurement(5.6, "mmol/L")}, "TRUE", "SEVERE"),
            ({"labs.creatinine": measurement(222, "umol/L")}, "TRUE", "IMPORTANT"),
            ({"labs.egfr": measurement(29.9, "mL/min/1.73m2")}, "TRUE", "IMPORTANT"),
        ):
            with self.subTest(labs=labs):
                r = evaluate_case({"facts": labs, "medications": raas})
                row = next(e for e in r["rule_evaluations"] if e["rule_id"] == "4.2")
                self.assertEqual(row["result"], expected_res)
                if expected_sev:
                    alert = next(a for a in r["alerts"] if a["rule_id"] == "4.2")
                    self.assertEqual(alert["severity"], expected_sev)
        # Without verified medications, biochemical alarm still surfaces as 4.2-meds-unverified.
        r_unverified = evaluate_case({"facts": {"labs.potassium": measurement(5.7, "mmol/L")}})
        self.assertEqual(next(e for e in r_unverified["rule_evaluations"] if e["rule_id"] == "4.2")["result"], "UNKNOWN")
        guard = next(a for a in r_unverified["alerts"] if a["rule_id"] == "4.2-meds-unverified")
        self.assertEqual(guard["severity"], "SEVERE")

    def test_no_forecast_invented(self):
        value = evaluate_case(base_case())["model_results"][0]["outputs"]["du_bao_tu_vong"]
        self.assertIsNone(value["value"])
        self.assertEqual(value["status"], "NOT_IMPLEMENTED")

    def test_reproducible(self):
        case = base_case()
        first, second = evaluate_case(case), evaluate_case(deepcopy(case))
        self.assertEqual(first, second)
        case["facts"]["echo.ef"]["value"] = 30
        self.assertNotEqual(first["snapshot_hash"], evaluate_case(case)["snapshot_hash"])

    def test_canonical_input_matches_flat_input(self):
        case = base_case()
        facts, _ = normalize_case(case)
        canonical = {"facts": [f.to_dict() for f in facts.values()]}
        self.assertEqual(evaluate_case(case)["model_results"], evaluate_case(canonical)["model_results"])

    def test_unassessed_is_not_safe(self):
        r = evaluate_case({"facts": {}})
        self.assertEqual(result({"facts": {}}, "4.1")["result"], "UNKNOWN")
        self.assertNotEqual(r["status"], "SAFE")


class MedicationTests(unittest.TestCase):
    def meds(self, elapsed):
        start = datetime(2026, 11, 22, tzinfo=timezone.utc)
        return {"facts": {"ext.medications_complete": True}, "medications": [
            {"ingredients": ["enalapril"], "scope": "HISTORICAL", "mapping_status": "VERIFIED", "last_dose_at": start.isoformat()},
            {"ingredients": ["sacubitril/valsartan"], "scope": "PLANNED", "mapping_status": "VERIFIED", "first_dose_at": (start+timedelta(hours=elapsed)).isoformat()}]}

    def test_36h_boundary(self):
        for hours, expected in ((35+59/60, "TRUE"), (36, "FALSE"), (37, "FALSE")):
            with self.subTest(hours=hours):
                self.assertEqual(result(self.meds(hours), "4.1")["result"], expected)

    def test_concurrent_even_without_times(self):
        case = self.meds(40)
        case["medications"][0]["scope"] = "CURRENT"
        case["medications"][0].pop("last_dose_at")
        self.assertEqual(result(case, "4.1")["result"], "TRUE")

    def test_missing_timing(self):
        case = self.meds(40)
        case["medications"][0].pop("last_dose_at")
        self.assertEqual(result(case, "4.1")["result"], "UNKNOWN")

    def test_unknown_brand_not_classified(self):
        case = {"facts": {"ext.medications_complete": True}, "medications": [{"raw_name": "UnknownBrand", "scope": "CURRENT", "mapping_status": "UNMAPPED"}]}
        self.assertEqual(result(case, "4.1")["result"], "UNKNOWN")

    def test_formulary_active_ingredients_and_combos(self):
        case = {
            "facts": {"ext.medications_complete": True},
            "medications": [
                {"ingredients": ["Perindoril 10mg + Amlodipin 5mg"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["Sacubitril+ Valsartan"], "scope": "PLANNED", "mapping_status": "VERIFIED"},
                {"ingredients": ["Bisoprolol funmaralate 5mg"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["Furosemid + Spironolactone"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
            ],
        }
        r = evaluate_case(case)
        self.assertEqual(next(e for e in r["rule_evaluations"] if e["rule_id"] == "4.1")["result"], "TRUE")
        groups = [m["groups"] for m in r["derived_lineage"]["medications"]]
        self.assertEqual(groups, [["ACEI", "CCB"], ["ARNI"], ["BETA_BLOCKER"], ["DIURETIC", "MRA"]])

    def test_non_interacting_formulary_drugs_allow_complete_negative(self):
        case = {
            "facts": {"ext.medications_complete": True},
            "medications": [
                {"ingredients": ["Ramipril"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["Spironolacton 25mg"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["Furosemide 40mg"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
            ],
        }
        self.assertEqual(result(case, "4.1")["result"], "FALSE")

    def test_new_risky_drug(self):
        case = {"facts": {"ext.hf_confirmed": True}, "medications": [{"scope": "PLANNED", "mapping_status": "VERIFIED", "ingredients": ["pioglitazone"]}]}
        self.assertEqual(result(case, "4.3")["result"], "TRUE")

    def test_medication_alias(self):
        case = self.meds(10)
        meds = case.pop("medications")
        case["facts"]["danh_sach_thuoc"] = meds
        self.assertEqual(result(case, "4.1")["result"], "TRUE")

    def test_bad_medication_structure(self):
        with self.assertRaises(ValueError):
            evaluate_case({"facts": {}, "medications": "Enalapril"})

    def test_orthostatic_boundaries(self):
        for count, drop, expected in ((4, 20, "FALSE"), (5, 19, "FALSE"), (5, 20, "TRUE")):
            case = {"facts": {"so_luong_thuoc_dong_thoi": count, "ext.frailty_confirmed": True,
                              "ext.orthostatic_protocol_verified": True,
                              "bp.supine_systolic": measurement(120, "mmHg"),
                              "bp.standing_systolic": measurement(120-drop, "mmHg")}}
            with self.subTest(count=count, drop=drop):
                self.assertEqual(result(case, "4.4")["result"], expected)

    def test_examples(self):
        for file in Path("examples").glob("case_*.json"):
            with self.subTest(file=file):
                self.assertEqual(len(evaluate_case(json.loads(file.read_text(encoding="utf-8")))["rule_evaluations"]), 23)


class MultiDiseaseTests(unittest.TestCase):
    def test_htn_full_four_model_evaluation_and_alerts(self):
        case = {
            "disease": "htn",
            "facts": {
                "tuoi": 68, "bp.systolic": measurement(185, "mmHg"), "bp.diastolic": measurement(112, "mmHg"),
                "mach": measurement(48, "/min"), "htn.acute_target_organ_damage": True,
                "dai_thao_duong": True, "htn.gout": True, "labs.potassium": measurement(5.6, "mmol/L"),
                "ext.medications_complete": True,
            },
            "medications": [
                {"ingredients": ["perindopril", "indapamide"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["losartan"], "scope": "PLANNED", "mapping_status": "VERIFIED"},
                {"ingredients": ["bisoprolol"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
            ],
        }
        r = evaluate_case(case, workflow_step=4)
        self.assertEqual(r["disease"], "htn")
        self.assertEqual(r["model_results"][0]["outputs"]["phan_do_tha"]["value"], "Tăng huyết áp độ 3")
        self.assertEqual(r["model_results"][1]["outputs"]["phan_tang_nguy_co"]["value"], "Nguy cơ rất cao")
        alert_ids = {a["rule_id"] for a in r["alerts"]}
        self.assertTrue({"THA-1.4", "THA-4.1", "THA-4.3", "THA-4.4", "THA-4.5"}.issubset(alert_ids))
        hr_alert = next(a for a in r["alerts"] if a["rule_id"] == "THA-4.5")
        self.assertEqual(hr_alert["severity"], "SEVERE")
        # Sequential deferral works for THA too
        r1 = evaluate_case(case, workflow_step=1)
        self.assertEqual(r1["workflow"]["evaluated_model_ids"], [1])
        self.assertTrue(all(e["result"] == "DEFERRED" for e in r1["rule_evaluations"] if e["model_id"] > 1))

    def test_dementia_dsm5_and_aa2024_four_model_evaluation(self):
        case = {
            "disease": "dementia",
            "facts": {
                "tuoi": 74, "dem.duration_months": measurement(12, "tháng"),
                "dem.memory_decline": True, "dem.other_domain_decline": True,
                "dem.adl_iadl_impaired": True, "dem.basic_adl_impaired": False, "dem.delirium": False,
                "dem.insidious_onset": True, "dem.progressive_decline": True, "dem.other_cause_evident": False,
                "dem.mmse": measurement(21, "điểm"), "dem.core1_positive": True,
                "dem.core2_tau_stage": "INTERMEDIATE", "dem.apoe4_homozygous": True,
                "dem.aria_moderate_severe": True, "dem.bpsd_psychosis_agitation": True,
                "dem.nonpharm_tried": False, "dem.drug_allergy_or_ci": False,
                "ext.medications_complete": True,
            },
            "medications": [
                {"ingredients": ["donepezil"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"ingredients": ["lecanemab"], "scope": "PLANNED", "mapping_status": "VERIFIED"},
                {"ingredients": ["quetiapine"], "scope": "PLANNED", "mapping_status": "VERIFIED"},
            ],
        }
        r = evaluate_case(case, workflow_step=4)
        self.assertEqual(r["disease"], "dementia")
        self.assertEqual(r["assessment"]["kpis"], [["Giai đoạn lâm sàng", "Stage 4"], ["Sinh học (AA 2024)", "Stage B"]])
        matched = {e["rule_id"] for e in r["rule_evaluations"] if e["result"] == "TRUE"}
        self.assertTrue({"AD-1.1", "AD-1.5", "AD-2.4", "AD-2.15", "AD-3.1", "AD-3.1b", "AD-4.11", "AD-4.13"}.issubset(matched))
        aria = next(a for a in r["alerts"] if a["rule_id"] == "AD-4.13")
        self.assertEqual(aria["severity"], "SEVERE")
        self.assertTrue(any("APOE" in t for t in aria["triggers"]))

    def test_smart_model_3_treatment_summaries(self):
        # HF: 4-pillar audit with SGLT2i + RAAS + BB + MRA and K>5 caution
        hf = evaluate_case({
            "facts": {"echo.ef": measurement(35, "%"), "labs.potassium": measurement(5.2, "mmol/L")},
            "medications": [
                {"raw_name": "Telorssa", "ingredients": ["losartan", "amlodipine"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"raw_name": "Betaloc Zok", "ingredients": ["metoprolol"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
                {"raw_name": "Forxiga", "ingredients": ["dapagliflozin"], "scope": "CURRENT", "mapping_status": "VERIFIED"},
            ],
        }, workflow_step=3)
        ts_hf = hf["model_results"][2]["treatment_summary"]
        self.assertIn("3/4", ts_hf["headline"])
        self.assertEqual(ts_hf["items"][0]["status"], "warn")  # RAAS with K>5.0 caution
        self.assertEqual(ts_hf["items"][2]["status"], "warn")  # MRA missing + K>5.0 caution
        self.assertEqual(ts_hf["items"][3]["status"], "ok")    # SGLT2i present
        # HTN: BP target gap calculation
        htn = evaluate_case({
            "disease": "htn",
            "facts": {"tuoi": 55, "dai_thao_duong": True, "bp.systolic": measurement(150, "mmHg"), "bp.diastolic": measurement(92, "mmHg")},
            "medications": [{"raw_name": "Perindopril", "ingredients": ["perindopril"], "scope": "CURRENT", "mapping_status": "VERIFIED"}],
        }, workflow_step=3)
        ts_htn = htn["model_results"][2]["treatment_summary"]
        self.assertIn("< 130/80", ts_htn["headline"])
        self.assertEqual(ts_htn["items"][0]["status"], "abnormal")
        self.assertIn("+20/+12", ts_htn["items"][0]["note"])
