from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from xml.sax.saxutils import escape
from zipfile import ZipFile

from hf_rulebase.cli import main
from hf_rulebase.engine import evaluate_case
from hf_rulebase.excel import SAMPLE_HEADERS, _excel_date, import_excel


def col(index):
    value = ""
    while index:
        index, rest = divmod(index-1, 26)
        value = chr(65+rest)+value
    return value


def workbook(path, rows=None, headers=SAMPLE_HEADERS, date1904=False, formula=False, external=False):
    rows = rows if rows is not None else [{"Tuoi": 70, "GioiTinh": "Nam", "NgayKham": 46300,
        "HuyetApCao": 80, "HuyetApThap": 120, "CanNang": 60, "NTProBNp": "NULL", "Thuoc": "BrandA; BrandB"}]
    xmlrows = []
    for row_no, values in enumerate([dict(zip(headers, headers)), *rows], start=1):
        cells = []
        for index, name in enumerate(headers, start=1):
            value = values.get(name, "")
            ref = f"{col(index)}{row_no}"
            if formula and row_no == 2 and name == "Tuoi":
                cells.append(f'<c r="{ref}"><f>1+2</f><v>3</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>')
        xmlrows.append(f'<row r="{row_no}">{"".join(cells)}</row>')
    with ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><workbookPr date1904="{int(date1904)}"/><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{"".join(xmlrows)}</sheetData></worksheet>')
        if external:
            archive.writestr("xl/externalLinks/externalLink1.xml", "<externalLink/>")


class ExcelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"sample.xlsx"

    def tearDown(self):
        self.tmp.cleanup()

    def test_import_without_guesses(self):
        workbook(self.path)
        imported = import_excel(self.path)
        self.assertEqual(len(imported["records"]), 1)
        row = imported["records"][0]
        self.assertNotIn("bp.systolic", row["case"]["facts"])
        self.assertEqual(row["issues"][0]["code"], "BP_MAPPING_UNCONFIRMED")
        self.assertEqual(row["case"]["medications"][0]["mapping_status"], "UNMAPPED")
        result = evaluate_case(row["case"])
        nt = next(f for f in result["normalization"]["facts"] if f["key"] == "labs.ntprobnp")
        self.assertEqual(nt["status"], "MISSING")

    def test_explicit_bp_profile_still_needs_measurement_time(self):
        workbook(self.path)
        profile = {"blood_pressure_mapping": {"systolic": "HuyetApThap", "diastolic": "HuyetApCao"},
                   "units": {"HuyetApCao": "mmHg", "HuyetApThap": "mmHg"}}
        record = import_excel(self.path, profile)["records"][0]
        facts = record["case"]["facts"]
        self.assertEqual(facts["bp.systolic"]["value"], "120")
        normalized = evaluate_case(record["case"])["normalization"]["facts"]
        systolic = next(f for f in normalized if f["key"] == "bp.systolic")
        self.assertEqual(systolic["status"], "KNOWN")
        self.assertEqual(systolic["reason"], "OBSERVATION_TIME_UNKNOWN")
        self.assertIsNone(systolic["observed_at"])

    def test_icd_labels_do_not_supply_diagnosis_or_comorbidities(self):
        workbook(self.path, rows=[{"SoVaoVien": "000123", "NgayKham": 46300, "ICDChinh": "I20", "ICDPhu": "I50.9",
                                   "MaBenhKemTheo": "I10+E11+N18.3+I50.9"}])
        record = import_excel(self.path)["records"][0]
        self.assertEqual(record["patient_key"], "000123")
        facts = record["case"]["facts"]
        for key in ("ext.hf_confirmed", "ext.diagnosis_codes", "dai_thao_duong", "benh_than_man",
                    "tang_huyet_ap_nguyen_nhan", "benh_mach_vanh_nhoi_mau_co_tim"):
            self.assertNotIn(key, facts)
        evaluated = evaluate_case(record["case"])
        self.assertEqual(evaluated["assessment"]["hf_status"], "INSUFFICIENT_DATA")
        self.assertEqual(next(r for r in evaluated["rule_evaluations"] if r["rule_id"] == "2.2")["result"], "UNKNOWN")
        self.assertIsNone(evaluated["model_results"][0]["outputs"]["kieu_hinh_ef"]["value"])
        workbook(self.path, rows=[{"SoVaoVien": "000123", "NgayKham": 46300, "ICDChinh": "I10",
                                   "ICDPhu": "N18", "MaBenhKemTheo": "E11"}])
        changed = evaluate_case(import_excel(self.path)["records"][0]["case"])
        self.assertEqual(evaluated["snapshot_hash"], changed["snapshot_hash"])
        self.assertEqual(evaluated["model_results"], changed["model_results"])

    def test_clinical_data_alone_are_sufficient_without_icd_columns(self):
        workbook(self.path, headers=("kho_tho_khi_gang_suc", "ext.structural_abnormality", "EF"),
                 rows=[{"kho_tho_khi_gang_suc": "Có", "ext.structural_abnormality": "Có", "EF": 35}])
        record = import_excel(self.path, {"units": {"EF": "%"}})["records"][0]
        result = evaluate_case(record["case"])
        self.assertEqual(result["model_results"][0]["outputs"]["xac_suat_suy_tim"]["value"], "Stage C")
        self.assertEqual(result["model_results"][0]["outputs"]["kieu_hinh_ef"]["value"], "HFrEF")
        self.assertEqual(result["assessment"]["hf_status"], "RULE_SUPPORTED")
        self.assertEqual(record["issues"], [])

    def test_clinical_subset_can_contain_only_blood_pressure(self):
        workbook(self.path, headers=("HuyetApCao", "HuyetApThap"),
                 rows=[{"HuyetApCao": 80, "HuyetApThap": 50}])
        profile = {"units": {"HuyetApCao": "mmHg", "HuyetApThap": "mmHg"},
                   "blood_pressure_mapping": {"systolic": "HuyetApCao", "diastolic": "HuyetApThap"}}
        result = evaluate_case(import_excel(self.path, profile)["records"][0]["case"])
        self.assertTrue(result["alerts"])
        self.assertEqual(result["assessment"]["hf_status"], "INSUFFICIENT_DATA")

    def test_absent_or_non_code_text_does_not_create_diagnosis(self):
        workbook(self.path, rows=[{"NgayKham": 46300, "ICDChinh": "XI50", "ICDPhu": "I50000",
                                   "ChanDoanICD": "Suy tim? I50"}])
        facts = import_excel(self.path)["records"][0]["case"]["facts"]
        self.assertNotIn("ext.hf_confirmed", facts)
        self.assertNotIn("dai_thao_duong", facts)

    def test_invalid_bp_profile(self):
        workbook(self.path)
        with self.assertRaises(ValueError):
            import_excel(self.path, {"blood_pressure_mapping": {"systolic": "HuyetApCao", "diastolic": "HuyetApCao"}})

    def test_formula_not_used(self):
        workbook(self.path, formula=True)
        record = import_excel(self.path)["records"][0]
        self.assertEqual(record["case"]["facts"]["tuoi"]["status"], "INVALID")

    def test_unneeded_headers_are_optional(self):
        workbook(self.path, headers=SAMPLE_HEADERS[:-1])
        self.assertEqual(len(import_excel(self.path)["records"]), 1)

    def test_no_clinical_headers_rejected(self):
        workbook(self.path, headers=("ICDChinh",), rows=[{"ICDChinh": "I50"}])
        with self.assertRaisesRegex(ValueError, "No supported clinical"):
            import_excel(self.path)

    def test_duplicate_header_rejected(self):
        workbook(self.path, headers=(*SAMPLE_HEADERS, "Tuoi"))
        with self.assertRaisesRegex(ValueError, "Duplicate headers"):
            import_excel(self.path)

    def test_wrong_sheet(self):
        workbook(self.path)
        with self.assertRaises(ValueError):
            import_excel(self.path, sheet="Unknown")

    def test_invalid_file(self):
        self.path.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(ValueError):
            import_excel(self.path)

    def test_external_links_rejected(self):
        workbook(self.path, external=True)
        with self.assertRaises(ValueError):
            import_excel(self.path)

    def test_bad_row_does_not_drop_good_rows(self):
        workbook(self.path, rows=[{"Tuoi": 70, "NgayKham": 46300}, {"NgayKham": "invalid"}, {"Tuoi": 71, "NgayKham": 46301}])
        records = import_excel(self.path)["records"]
        self.assertEqual(len(records), 3)
        self.assertIsNotNone(records[0]["case"])
        self.assertIsNone(records[1]["case"])
        self.assertIsNotNone(records[2]["case"])

    def test_date_systems(self):
        self.assertEqual(_excel_date(1, False), "1900-01-01")
        self.assertEqual(_excel_date(59, False), "1900-02-28")
        self.assertEqual(_excel_date(61, False), "1900-03-01")
        self.assertEqual(_excel_date(0, True), "1904-01-01")
        with self.assertRaises(ValueError):
            _excel_date(60, False)
        workbook(self.path, rows=[{"NgayKham": 0, "Tuoi": 65}], date1904=True)
        self.assertEqual(import_excel(self.path)["records"][0]["encounter_date"], "1904-01-01")

    def test_hospital_export_columns_and_inline_units(self):
        headers = ("SoVaoVien", "NgayKham", "Kham", "Tuoi", "GioiTinh", "HuyetApTamThu", "HuyetApTamTruong",
                   "Mach", "MDRD", "NTProBNp", "CreatininMau", "Na", "K")
        rows = [
            {"SoVaoVien": "08000876", "NgayKham": 46356, "Kham": "Khám Nội [Tim Mạch]", "Tuoi": 87, "GioiTinh": "Nam",
             "HuyetApTamThu": 130, "HuyetApTamTruong": 70, "Mach": 70, "MDRD": "59.05",
             "NTProBNp": "419 pg/ml", "CreatininMau": "108.0 Umol/l", "Na": "143 mmol/l", "K": "3.62 mmol/l"},
            {"SoVaoVien": "08002244", "NgayKham": 46356, "Kham": "", "Tuoi": 86, "GioiTinh": "Nam",
             "HuyetApTamThu": 85, "HuyetApTamTruong": 55, "Mach": 70, "MDRD": "0.00",
             "NTProBNp": "NULL", "CreatininMau": "NULL", "Na": "NULL", "K": "NULL"},
        ]
        workbook(self.path, rows=rows, headers=headers)
        records = import_excel(self.path)["records"]
        ev0 = evaluate_case(records[0]["case"])
        by_key = {f["key"]: f for f in ev0["normalization"]["facts"]}
        self.assertEqual(by_key["ext.care_setting"]["value"], "OUTPATIENT")
        self.assertEqual(ev0["assessment"]["preliminary_signal"]["code"], "OBJECTIVE_EVIDENCE_NEEDS_SYMPTOMS")
        self.assertEqual((by_key["bp.systolic"]["value"], by_key["bp.systolic"]["unit"]), (130.0, "mmHg"))
        self.assertEqual((by_key["mach"]["value"], by_key["mach"]["unit"]), (70.0, "/min"))
        self.assertEqual((by_key["labs.egfr"]["value"], by_key["labs.egfr"]["unit"]), (59.05, "mL/min/1.73m2"))
        self.assertEqual((by_key["labs.ntprobnp"]["value"], by_key["labs.ntprobnp"]["unit"]), (419.0, "pg/mL"))
        self.assertEqual((by_key["labs.creatinine"]["value"], by_key["labs.creatinine"]["unit"]), (108.0, "umol/L"))
        self.assertEqual((by_key["labs.potassium"]["value"], by_key["labs.potassium"]["unit"]), (3.62, "mmol/L"))
        self.assertEqual(records[0]["issues"], [])
        ev1 = evaluate_case(records[1]["case"])
        by_key1 = {f["key"]: f for f in ev1["normalization"]["facts"]}
        self.assertEqual(by_key1["labs.egfr"]["status"], "MISSING")
        self.assertTrue(any(a["rule_id"] == "1.9-context-incomplete" for a in ev1["alerts"]))

    def test_formulary_brands_mapped_on_excel_import(self):
        headers = ("SoVaoVien", "NgayKham", "Thuoc", "K")
        rows = [
            {"SoVaoVien": "001", "NgayKham": 46356, "K": "5.6 mmol/l",
             "Thuoc": "Betaloc Zok 25mg (S:1.0 Viên); Telorssa 100mg/5mg film coated tablets (S:1.0 Viên); Forxiga (S:1.0 Viên); UnknownBrandX (S:1.0 Viên)"},
            {"SoVaoVien": "002", "NgayKham": 46356, "K": "4.1 mmol/l",
             "Thuoc": "Uperio 100mg (S:1.0 Viên); Coversyl (S:1.0 Viên)"},
        ]
        workbook(self.path, rows=rows, headers=headers)
        records = import_excel(self.path)["records"]
        meds0 = records[0]["case"]["medications"]
        self.assertEqual(meds0[0]["ingredients"], ["metoprolol"])
        self.assertEqual(meds0[0]["mapping_status"], "VERIFIED")
        self.assertEqual(meds0[1]["ingredients"], ["amlodipine", "losartan"])
        self.assertEqual(meds0[2]["ingredients"], ["dapagliflozin"])
        self.assertEqual(meds0[3]["mapping_status"], "UNMAPPED")
        # Row 0: verified ARB (Telorssa) + K=5.6 mmol/L -> Rule 4.2 SEVERE!
        ev0 = evaluate_case(records[0]["case"])
        self.assertEqual(next(e for e in ev0["rule_evaluations"] if e["rule_id"] == "4.2")["result"], "TRUE")
        self.assertEqual(next(a for a in ev0["alerts"] if a["rule_id"] == "4.2")["severity"], "SEVERE")
        # Row 1: verified ARNI (Uperio) + ACEI (Coversyl) -> Rule 4.1 SEVERE!
        ev1 = evaluate_case(records[1]["case"])
        self.assertEqual(next(e for e in ev1["rule_evaluations"] if e["rule_id"] == "4.1")["result"], "TRUE")

    def test_group_by_patient_merges_latest_values_and_preserves_earlier_labs(self):
        headers = ("SoVaoVien", "NgayKham", "Kham", "Tuoi", "HuyetApTamThu", "NTProBNp", "K", "Thuoc")
        rows = [
            {"SoVaoVien": "08000876", "NgayKham": 46350, "Kham": "Khám Nội", "Tuoi": 87,
             "HuyetApTamThu": "NULL", "NTProBNp": "419 pg/ml", "K": "NULL", "Thuoc": "Coversyl (S:1.0 Viên)"},
            {"SoVaoVien": "08000876", "NgayKham": 46356, "Kham": "Khám Nội [Tim Mạch]", "Tuoi": 87,
             "HuyetApTamThu": 150, "NTProBNp": "NULL", "K": "5.4 mmol/l", "Thuoc": "Uperio 100mg (S:1.0 Viên)"},
            {"SoVaoVien": "08002244", "NgayKham": 46356, "Kham": "Khám Nội", "Tuoi": 70,
             "HuyetApTamThu": 120, "NTProBNp": "NULL", "K": "4.0 mmol/l", "Thuoc": "NULL"},
        ]
        workbook(self.path, rows=rows, headers=headers)
        imp = import_excel(self.path, group_by_patient=True)
        self.assertTrue(imp["grouped_by_patient"])
        self.assertEqual(len(imp["records"]), 2)
        p1 = imp["records"][0]
        self.assertEqual(p1["patient_key"], "08000876")
        self.assertEqual(p1["visit_count"], 2)
        # Retains NT-proBNP from earlier visit while taking BP, K and latest prescription (no false ACEI+ARNI)
        self.assertEqual(p1["case"]["facts"]["labs.ntprobnp"]["value"], "419")
        self.assertEqual(p1["case"]["facts"]["bp.systolic"]["value"], "150")
        self.assertEqual(p1["case"]["facts"]["labs.potassium"]["value"], "5.4")
        self.assertEqual([m["ingredients"] for m in p1["case"]["medications"]], [["sacubitril/valsartan"]])

    def test_entity_declaration_rejected(self):
        workbook(self.path)
        with ZipFile(self.path, "a") as archive:
            archive.writestr("xl/sharedStrings.xml", '<!DOCTYPE a [<!ENTITY x "test">]><sst/>')
        with self.assertRaises(ValueError):
            import_excel(self.path)


class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, arguments):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            code = main(arguments)
        return code, output.getvalue()

    def test_evaluate_and_rules(self):
        source, target = self.base/"case.json", self.base/"result.json"
        source.write_text('{"facts": {"ext.hf_suspected": true}}', encoding="utf-8")
        self.assertEqual(self.run_cli(["evaluate", str(source), "--output", str(target)])[0], 0)
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertTrue(data["research_only"])
        self.assertEqual(len(data["rule_evaluations"]), 23)
        rules_file = self.base/"rules.json"
        self.assertEqual(self.run_cli(["rules", "--output", str(rules_file)])[0], 0)
        self.assertEqual(len(json.loads(rules_file.read_text(encoding="utf-8"))["rules"]), 23)

    def test_input_not_overwritten(self):
        source = self.base/"case.json"
        before = '{"facts": {}}'
        source.write_text(before, encoding="utf-8")
        self.assertEqual(self.run_cli(["evaluate", str(source), "--output", str(source)])[0], 2)
        self.assertEqual(source.read_text(encoding="utf-8"), before)

    def test_invalid_json_preserves_existing_report(self):
        source, target = self.base/"case.json", self.base/"result.json"
        source.write_text("bad json", encoding="utf-8")
        target.write_text("old report", encoding="utf-8")
        self.assertEqual(self.run_cli(["evaluate", str(source), "--output", str(target)])[0], 2)
        self.assertEqual(target.read_text(encoding="utf-8"), "old report")

    def test_excel_batch(self):
        source, target = self.base/"source.xlsx", self.base/"result.json"
        workbook(source, rows=[{"NgayKham": 46300, "Tuoi": 70}, {"NgayKham": "bad"}])
        code, _ = self.run_cli(["import-excel", str(source), "--output", str(target)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["summary"], {"total": 2, "evaluated": 1, "failed": 1})
