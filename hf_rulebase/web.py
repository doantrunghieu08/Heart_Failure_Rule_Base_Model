"""Loopback-only web workspace for the research engine; no persisted patient data."""

import argparse
import base64
import binascii
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
from pathlib import Path
import secrets
import tempfile
from urllib.parse import parse_qs, urlsplit

from .derive import INGREDIENT_CATALOG, SUPPORTED_CLASSES
from .diseases import DEMENTIA_RULES, DISEASES, HTN_RULES
from .engine import evaluate_case, registry
from .excel import import_excel
from .normalize import ALIASES, BOOLS, NUMBERS, normalize_case
from .rules import RULES

MAX_BODY = 25 * 1024 * 1024
MAX_FILE = 15 * 1024 * 1024
MAX_ROWS = 500
MAX_IMPORT_ROWS = 50000
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/fields.js": ("fields.js", "text/javascript"), "/styles.css": ("styles.css", "text/css")}


def import_preview(payload):
    filename = payload.get("filename", "")
    if not isinstance(filename, str) or not filename.lower().endswith(".xlsx"):
        raise ValueError("Vui lòng chọn tệp .xlsx.")
    content = payload.get("content_base64")
    if not isinstance(content, str):
        raise ValueError("Thiếu nội dung tệp Excel.")
    try:
        raw = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Nội dung tệp không hợp lệ.") from error
    if len(raw) > MAX_FILE:
        raise ValueError("Tệp vượt giới hạn 15 MB.")
    with tempfile.TemporaryDirectory(prefix="hf-web-") as folder:
        path = Path(folder) / "upload.xlsx"
        path.write_bytes(raw)
        imported = import_excel(path, payload.get("profile"), payload.get("sheet") or None,
                                group_by_patient=bool(payload.get("group_by_patient")))
    records = imported.pop("records")
    if len(records) > MAX_IMPORT_ROWS:
        raise ValueError("Giao diện hỗ trợ tối đa 50.000 dòng mỗi tệp.")
    for record in records:
        if record["case"] is not None:
            # ponytail: drop empty/NULL placeholders in web preview so 21k-row hospital sheets stay fast.
            record["case"]["facts"] = {
                k: v for k, v in record["case"]["facts"].items()
                if v.get("status") not in (None, "KNOWN") or v.get("value") not in (None, "", "NULL", "null")
            }
            facts, issues = normalize_case(record["case"])
            record["known_count"] = sum(f.status == "KNOWN" for f in facts.values())
            record["issues"].extend(issues)
    return {"import": imported, "rows": records,
            "summary": {"total": len(records), "valid": sum(r["case"] is not None for r in records),
                        "needs_review": sum(any(i.get("severity") != "WARNING" for i in r["issues"]) for r in records)}}


def evaluate_batch(payload):
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases or len(cases) > MAX_ROWS:
        raise ValueError("Lô phải có từ 1 đến 500 dòng.")
    rows = []
    for item in cases:
        if not isinstance(item, dict):
            rows.append({"row": None, "status": "FAILED", "error": "Dòng không hợp lệ."})
            continue
        try:
            result = evaluate_case(item.get("case"))
            patient_key = item.get("patient_key")
            if not isinstance(patient_key, str) or not patient_key.strip():
                patient_key = None
            encounter_date = item.get("encounter_date")
            if not isinstance(encounter_date, str) or len(encounter_date) != 10:
                encounter_date = None
            diagnosis = result["model_results"][0]["outputs"]
            rows.append({"row": item.get("row"), "status": result["status"],
                         "patient_key": patient_key, "encounter_date": encounter_date,
                         "stage": diagnosis["xac_suat_suy_tim"]["value"],
                         "phenotype": diagnosis["kieu_hinh_ef"]["value"],
                         "matched": sum(e["result"] == "TRUE" for e in result["rule_evaluations"]),
                         "alerts": len(result["alerts"]), "missing_count": len(result["missing_fields"]),
                         "assessment": result["assessment"],
                         "snapshot_hash": result["snapshot_hash"]})
        except (ValueError, TypeError) as error:
            rows.append({"row": item.get("row"), "status": "FAILED", "error": str(error)})
    return {"rows": rows, "summary": {"total": len(rows), "evaluated": sum(r["status"] != "FAILED" for r in rows),
                                       "failed": sum(r["status"] == "FAILED" for r in rows)}}


class WorkspaceServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, allowed_origins=()):
        super().__init__(address, WorkspaceHandler)
        self.token = secrets.token_urlsafe(32)
        port = self.server_address[1]
        self.allowed_origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        self.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        for origin in allowed_origins:
            parsed = urlsplit(origin.rstrip("/"))
            if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.path:
                raise ValueError(f"Invalid origin: {origin}")
            self.allowed_origins.add(f"{parsed.scheme}://{parsed.netloc}")
            self.allowed_hosts.add(parsed.netloc)


class WorkspaceHandler(BaseHTTPRequestHandler):
    server_version = "HFWorkspace"

    def log_message(self, *_args):
        pass  # Patient requests and filenames must not enter access logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def _respond(self, code, body, content_type="application/json"):
        raw = json.dumps(body, ensure_ascii=False, allow_nan=False).encode() if content_type == "application/json" else body
        self.send_response(code)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(raw)

    def _host_allowed(self):
        return self.headers.get("Host", "") in self.server.allowed_hosts

    def do_GET(self):
        if not self._host_allowed():
            self._respond(403, {"error": "Host không được phép."})
            return
        path = urlsplit(self.path).path
        if path in STATIC:
            filename, content_type = STATIC[path]
            self._respond(200, files("hf_rulebase").joinpath("web_static", filename).read_bytes(), content_type)
        elif path == "/api/session":
            self._respond(200, {"token": self.server.token})
        elif path == "/api/health":
            self._respond(200, {"status": "ok", "research_only": True, "engine_version": "0.1.0"})
        elif path == "/api/metadata":
            self._respond(200, {"fields": registry()["fields"], "booleans": sorted(BOOLS),
                                "numbers": NUMBERS, "aliases": ALIASES,
                                "ingredients": INGREDIENT_CATALOG, "drug_classes": sorted(SUPPORTED_CLASSES),
                                "diseases": [
                                    {"id": "hf", "name": "Suy tim", "rule_count": len(RULES)},
                                    {"id": "htn", "name": "Tăng huyết áp", "rule_count": len(HTN_RULES)},
                                    {"id": "dementia", "name": "Sa sút trí tuệ (Alzheimer)", "rule_count": len(DEMENTIA_RULES)},
                                ],
                                "limits": {"max_file_bytes": MAX_FILE, "max_rows": MAX_ROWS, "max_import_rows": MAX_IMPORT_ROWS}})
        elif path == "/api/rules":
            qs = parse_qs(urlsplit(self.path).query)
            disease = (qs.get("disease") or ["hf"])[0]
            if disease == "all":
                items = [asdict(r) for r in (*RULES, *HTN_RULES, *DEMENTIA_RULES)]
            elif disease == "htn":
                items = [asdict(r) for r in HTN_RULES]
            elif disease == "dementia":
                items = [asdict(r) for r in DEMENTIA_RULES]
            elif disease == "hf":
                items = [asdict(r) for r in RULES]
            else:
                self._respond(404, {"error": "Không có bộ quy tắc này."})
                return
            self._respond(200, {"disease": disease, "rules": items, "research_only": True})
        elif path.startswith("/api/examples/"):
            examples = json.loads(files("hf_rulebase").joinpath("data/web_examples.json").read_text(encoding="utf-8"))
            name = path.rsplit("/", 1)[-1]
            self._respond(200, examples[name]) if name in examples else self._respond(404, {"error": "Không có ca mẫu này."})
        else:
            self._respond(404, {"error": "Không tìm thấy tài nguyên."})

    def do_POST(self):
        origin = self.headers.get("Origin")
        token = self.headers.get("X-HF-Token", "")
        if (not self._host_allowed() or (origin is not None and origin not in self.server.allowed_origins)
                or not token.isascii() or not secrets.compare_digest(token, self.server.token)):
            self._respond(403, {"error": "Phiên làm việc không hợp lệ. Tải lại trang và thử lại."})
            return
        path = urlsplit(self.path).path
        if path not in ("/api/evaluate", "/api/import", "/api/batch"):
            self._respond(404, {"error": "Không tìm thấy API."})
            return
        if self.headers.get_content_type() != "application/json":
            self._respond(415, {"error": "API yêu cầu application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                self._respond(413, {"error": "Nội dung rỗng hoặc vượt giới hạn 25 MB."})
                return
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8-sig"), parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Số không hữu hạn không được hỗ trợ.")))
            if not isinstance(payload, dict):
                raise ValueError("Nội dung phải là một đối tượng JSON.")
            operation = {"/api/evaluate": evaluate_case, "/api/import": import_preview, "/api/batch": evaluate_batch}[path]
            self._respond(200, operation(payload))
        except (ValueError, TypeError, UnicodeDecodeError, RecursionError) as error:
            self._respond(422, {"error": str(error) if not isinstance(error, RecursionError) else "Cấu trúc JSON quá sâu."})
        except TimeoutError:
            self._respond(408, {"error": "Hết thời gian nhận dữ liệu."})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            self._respond(500, {"error": "Không xử lý được yêu cầu. Dữ liệu không được lưu trên máy chủ."})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local web workspace for the heart failure research engine")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--allow-origin", action="append", default=[],
                        help="Allowed reverse-proxy origin, e.g. http://202.191.56.11")
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535.")
    try:
        server = WorkspaceServer(("127.0.0.1", args.port), allowed_origins=args.allow_origin)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Cannot start server on port {args.port}: {error}\n")
    print(f"HF Clinical Workspace: http://127.0.0.1:{args.port}", flush=True)
    print("Local processing, no patient storage. Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
