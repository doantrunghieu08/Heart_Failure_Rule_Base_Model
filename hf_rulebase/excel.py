"""Read source-style .xlsx with stdlib OOXML parsing; never run formulas/links."""

from datetime import date, timedelta
from pathlib import PurePosixPath
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .derive import lookup_brand
from .normalize import RISK_FACTORS, SYMTOMS

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
SAMPLE_HEADERS = (
    "SoVaoVien", "SoTiepNhan", "Tuoi", "GioiTinh", "NgayKham", "Kham", "ChanDoanICD", "ICDChinh", "ICDPhu",
    "MaBenhKemTheo", "Thuoc", "HuyetApCao", "HuyetApThap", "NhipTho", "ChieuCao", "CanNang", "NTProBNp",
    "HbA1c", "HDl", "LDL", "Cholesterol", "Triglycerid", "CreatininMau", "CreatininNieu", "AlbuminNieu",
    "Na", "K", "Cl", "TongLuotKham")
DIRECT = {"Tuoi": "tuoi", "GioiTinh": "gioi_tinh", "HuyetApTamThu": "bp.systolic",
          "HuyetApTamTruong": "bp.diastolic", "Mach": "mach", "NhipTho": "nhip_tho",
          "ChieuCao": "chieu_cao", "CanNang": "can_nang", "MDRD": "labs.egfr",
          "NTProBNp": "labs.ntprobnp", "CreatininMau": "labs.creatinine",
          "Na": "labs.sodium", "K": "labs.potassium", "Cl": "labs.chloride", "HbA1c": "labs.hba1c",
          "HDl": "labs.hdl", "LDL": "labs.ldl", "Cholesterol": "labs.total_cholesterol",
          "Triglycerid": "labs.triglycerides", "CreatininNieu": "labs.urine_creatinine", "AlbuminNieu": "labs.urine_albumin"}
# Unambiguous hospital export columns with fixed standard units (excludes legacy HuyetApCao/HuyetApThap).
IMPLIED_UNITS = {"HuyetApTamThu": "mmHg", "HuyetApTamTruong": "mmHg", "Mach": "/min", "MDRD": "mL/min/1.73m2"}
INLINE_UNIT = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(pg/ml|umol/l|µmol/l|μmol/l|mmol/l|mg/l|%)\s*$", re.IGNORECASE)
INLINE_UNIT_MAP = {"pg/ml": "pg/mL", "umol/l": "umol/L", "µmol/l": "umol/L", "μmol/l": "umol/L",
                   "mmol/l": "mmol/L", "mg/l": "mg/L", "%": "%"}

CLINICAL = {key: key for key in (*DIRECT.values(), *SYMTOMS, *RISK_FACTORS, "nyha", "echo.ef", "labs.bnp",
    "ext.care_setting", "ext.current_hf_symptoms", "ext.prior_hf_symptoms",
    "ext.symptom_assessment_complete", "ext.structural_abnormality", "ext.diastolic_evidence",
    "ext.rapid_need_urgent", "ext.on_oxygen", "ext.respiratory_effort", "ext.refractory_optimal")}
CLINICAL.update({"EF": "echo.ef", "NYHA": "nyha"})


def _xml(archive, name):
    raw = archive.read(name)
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("DOCTYPE/entities are not allowed in OOXML")
    return ET.fromstring(raw)


def _excel_date(value, date1904):
    try:
        serial = float(value)
        if not 0 <= serial <= 2958465 or not serial.is_integer():
            raise ValueError("Expected whole-day Excel serial")
        if not date1904 and serial == 60:
            raise ValueError("Excel serial 60 is the nonexistent 1900-02-29")
        base = date(1904, 1, 1) if date1904 else date(1899, 12, 31)
        return (base + timedelta(days=int(serial) - (1 if not date1904 and serial > 60 else 0))).isoformat()
    except (ValueError, OverflowError) as error:
        raise ValueError("Invalid Excel date") from error


def _is_filled(meta):
    if not isinstance(meta, dict):
        return False
    if meta.get("status") not in (None, "KNOWN"):
        return False
    val = meta.get("value")
    if val in (None, "", "NULL", "null"):
        return False
    return True


def merge_by_patient(records):
    """Merge multi-visit records sharing SoVaoVien (latest non-empty value per fact, latest prescription)."""
    grouped, order, passthrough = {}, [], []
    for rec in records:
        pid = rec.get("patient_key")
        if not pid or rec.get("case") is None:
            passthrough.append(rec)
            continue
        if pid not in grouped:
            grouped[pid] = []
            order.append(pid)
        grouped[pid].append(rec)

    merged = []
    for pid in order:
        visits = sorted(grouped[pid], key=lambda r: (r.get("encounter_date") or "", r.get("row", 0)))
        facts, meds, issues = {}, [], []
        dates = [v["encounter_date"] for v in visits if v.get("encounter_date")]
        for v in visits:
            vdate = v.get("encounter_date")
            for key, meta in v["case"]["facts"].items():
                if _is_filled(meta):
                    copy = dict(meta)
                    if vdate and copy.get("source_ref"):
                        copy["source_ref"] = f"{copy['source_ref']}@{vdate}"
                    facts[key] = copy
                elif key not in facts:
                    facts[key] = dict(meta)
            if v["case"].get("medications"):
                meds = list(v["case"]["medications"])
        # Preserve only non-redundant import errors from the latest visit
        issues = list(visits[-1].get("issues", []))
        merged.append({
            "row": visits[-1]["row"],
            "source_rows": [v["row"] for v in visits],
            "visit_count": len(visits),
            "patient_key": pid,
            "encounter_date": dates[-1] if dates else None,
            "first_encounter_date": dates[0] if dates else None,
            "case": {"facts": facts, "medications": meds},
            "issues": issues,
        })
    return merged + passthrough


def import_excel(path, profile=None, sheet=None, group_by_patient=False):
    """Return records + file metadata; profile is explicit local configuration, not approval evidence."""
    profile = profile or {}
    if not isinstance(profile, dict):
        raise ValueError("Profile must be an object")
    if not str(path).lower().endswith(".xlsx"):
        raise ValueError("Only .xlsx is supported")
    units = profile.get("units", {})
    if not isinstance(units, dict):
        raise ValueError("Profile units must be an object")
    bp = profile.get("blood_pressure_mapping")
    if bp is not None and (not isinstance(bp, dict) or set(bp) != {"systolic", "diastolic"} or
                           set(bp.values()) != {"HuyetApCao", "HuyetApThap"}):
        raise ValueError("blood_pressure_mapping must assign both source columns once")
    try:
        archive = ZipFile(path)
    except BadZipFile as error:
        raise ValueError("Invalid XLSX/ZIP") from error
    with archive:
        infos = archive.infolist()
        if len(infos) > 2000 or sum(i.file_size for i in infos) > 50_000_000:
            raise ValueError("Workbook exceeds decompression limits")
        if len({i.filename for i in infos}) != len(infos):
            raise ValueError("Duplicate ZIP entries")
        if any("vbaproject" in i.filename.casefold() or i.filename.startswith("xl/externalLinks/") for i in infos):
            raise ValueError("Macros or external workbook links are not supported")
        try:
            workbook = _xml(archive, "xl/workbook.xml")
            props = workbook.find("s:workbookPr", NS)
            date1904 = props is not None and props.get("date1904", "false").lower() in ("true", "1")
            sheets = workbook.findall("s:sheets/s:sheet", NS)
            chosen = next((s for s in sheets if s.get("name") == sheet), None) if sheet else sheets[0] if sheets else None
            if chosen is None:
                raise ValueError("Requested sheet not found")
            relations = _xml(archive, "xl/_rels/workbook.xml.rels")
            relation = next((r for r in relations if r.get("Id") == chosen.get("{"+NS["r"]+"}id")), None)
            if relation is None or relation.get("TargetMode") == "External":
                raise ValueError("Invalid worksheet relationship")
            target = relation.get("Target", "")
            part = target.lstrip("/") if target.startswith("/") else "xl/" + target
            if ".." in PurePosixPath(part).parts or "\\" in part or not part.startswith("xl/"):
                raise ValueError("Invalid worksheet part")
            strings = []
            if "xl/sharedStrings.xml" in archive.namelist():
                strings = ["".join(si.itertext()) for si in _xml(archive, "xl/sharedStrings.xml").findall("s:si", NS)]
            rows = _xml(archive, part).findall("s:sheetData/s:row", NS)
        except (KeyError, ET.ParseError, IndexError) as error:
            raise ValueError("Malformed XLSX structure") from error
        if len(rows) > 50001:
            raise ValueError("Maximum 50,000 data rows")

        def cells(row):
            values, formula_columns = {}, set()
            for cell in row.findall("s:c", NS):
                ref = cell.get("r", "")
                if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]*", ref):
                    raise ValueError("Invalid cell reference")
                col = re.match(r"[A-Z]+", ref)[0]
                if col in values:
                    raise ValueError("Duplicate cell reference")
                text = cell.findtext("s:v", default="", namespaces=NS)
                if cell.find("s:f", NS) is not None:
                    # Cached formulas may be stale: require a values-only export for clinical use.
                    formula_columns.add(col)
                    text = None
                elif cell.get("t") == "s":
                    try:
                        index = int(text)
                        if index < 0:
                            raise ValueError("Negative shared-string index")
                        text = strings[index]
                    except (ValueError, IndexError) as error:
                        raise ValueError("Invalid shared-string index") from error
                elif cell.get("t") == "inlineStr":
                    text = "".join(cell.find("s:is", NS).itertext())
                elif cell.get("t") == "e":
                    text = None
                    formula_columns.add(col)
                values[col] = text
            return values, formula_columns

        if not rows:
            raise ValueError("Workbook has no rows")
        header, formulas = cells(rows[0])
        if formulas:
            raise ValueError("Formula headers are not supported")
        names = list(header.values())
        if len(set(names)) != len(names):
            raise ValueError("Duplicate headers")
        if not set(names).intersection({*DIRECT, *CLINICAL, "HuyetApCao", "HuyetApThap"}):
            raise ValueError("No supported clinical data headers")
        if bp and not set(bp.values()).issubset(names):
            raise ValueError("Configured blood pressure columns are missing")
        name_cols = {v: k for k, v in header.items()}
        records = []
        seen_rows = set()
        for row in rows[1:]:
            row_no = int(row.get("r", "0"))
            if row_no < 2 or row_no in seen_rows:
                raise ValueError("Invalid or duplicate data row number")
            seen_rows.add(row_no)
            errors, facts = [], {}
            try:
                values, formula_cols = cells(row)
                if all(v in (None, "") for v in values.values()) and not formula_cols:
                    continue
                for source, key in {**DIRECT, **CLINICAL}.items():
                    if source not in name_cols:
                        continue
                    col = name_cols[source]
                    raw_val = values.get(col)
                    unit = units.get(source, IMPLIED_UNITS.get(source))
                    if isinstance(raw_val, str):
                        matched = INLINE_UNIT.match(raw_val)
                        if matched:
                            raw_val = matched.group(1)
                            unit = unit or INLINE_UNIT_MAP[matched.group(2).casefold()]
                    # MDRD=0.00 and ChieuCao=0.00 in hospital export are placeholders when not measured.
                    if source in ("MDRD", "ChieuCao") and raw_val not in (None, "", "NULL"):
                        try:
                            if float(raw_val) == 0.0:
                                raw_val = None
                        except ValueError:
                            pass
                    meta = {"value": raw_val, "unit": unit, "observed_at": None,
                            "source_ref": f"xlsx:{chosen.get('name')}!{col}{row_no}"}
                    if col in formula_cols:
                        meta.update(value=None, status="INVALID", reason="FORMULA_OR_EXCEL_ERROR_REQUIRES_VALUES_ONLY")
                    if key in facts:
                        raise ValueError("Duplicate clinical columns for " + key)
                    facts[key] = meta
                for role, source in (bp or {}).items():
                    col = name_cols[source]
                    facts["bp."+role] = {"value": values.get(col), "unit": units.get(source),
                                         "observed_at": None, "source_ref": f"xlsx:{chosen.get('name')}!{col}{row_no}"}
                if bp is None and {"HuyetApCao", "HuyetApThap"}.intersection(name_cols):
                    errors.append({"code": "BP_MAPPING_UNCONFIRMED", "fields": ["HuyetApCao", "HuyetApThap"]})
                # Infer care setting only from explicit hospital encounter labels (never guess blank cells).
                if "ext.care_setting" not in facts and "Kham" in name_cols:
                    kham_col = name_cols["Kham"]
                    kham_val = (values.get(kham_col) or "").strip()
                    if kham_val and kham_val.upper() != "NULL" and kham_col not in formula_cols:
                        low = kham_val.casefold()
                        setting = (
                            "EMERGENCY" if any(w in low for w in ("cấp cứu", "cap cuu")) else
                            "INPATIENT" if any(w in low for w in ("nội trú", "noi tru", "hồi sức", "icu")) else
                            "OUTPATIENT" if low.startswith(("khám", "kham")) else None
                        )
                        if setting:
                            facts["ext.care_setting"] = {"value": setting, "observed_at": None,
                                                         "source_ref": f"xlsx:{chosen.get('name')}!{kham_col}{row_no}"}
                raw_date = values.get(name_cols.get("NgayKham"))
                if raw_date and raw_date != "NULL":
                    encounter_date = _excel_date(raw_date, date1904)
                else:
                    encounter_date = None
                raw_meds = values.get(name_cols.get("Thuoc")) or ""
                meds = []
                for item in raw_meds.split(";"):
                    name = item.strip()
                    if not name or name.upper() == "NULL":
                        continue
                    ingredients = lookup_brand(name)
                    if ingredients:
                        meds.append({"raw_name": name, "ingredients": ingredients,
                                     "scope": "CURRENT", "mapping_status": "VERIFIED"})
                    else:
                        meds.append({"raw_name": name, "scope": "UNKNOWN", "mapping_status": "UNMAPPED"})
                identity_col = name_cols.get("SoVaoVien")
                patient_key = str(values.get(identity_col) or "").strip()
                if identity_col in formula_cols or patient_key.upper() == "NULL":
                    patient_key = ""
                records.append({"row": row_no, "patient_key": patient_key or None,
                                "case": {"facts": facts, "medications": meds},
                                "encounter_date": encounter_date, "issues": errors})
            except (ValueError, TypeError, AttributeError) as error:
                records.append({"row": row_no, "case": None, "issues": [{"code": "ROW_ERROR", "reason": str(error)}]})
        if group_by_patient:
            records = merge_by_patient(records)
        return {"sheet": chosen.get("name"), "date1904": date1904, "records": records,
                "grouped_by_patient": bool(group_by_patient),
                "profile_version": profile.get("version", "unconfirmed"),
                "note": "ICD and diagnosis-label columns are ignored, not retained as facts or used to infer comorbidities. Only clinical data are imported. No measurement times inferred from encounter_date."}
