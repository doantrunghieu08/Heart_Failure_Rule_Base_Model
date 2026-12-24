"""Local JSON / XLSX command line interface. Outputs stay on this computer."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from .engine import evaluate_case
from .excel import import_excel
from .rules import RULES


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _save(path, data):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replacement prevents a failed batch/interrupt from leaving a truncated report.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
        os.replace(temporary, target)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description="HF rule-based research engine — 4 models, no automatic prescribing")
    commands = parser.add_subparsers(dest="command", required=True)
    single = commands.add_parser("evaluate", help="Evaluate a manual/canonical JSON case")
    single.add_argument("input")
    single.add_argument("--output", required=True)
    batch = commands.add_parser("import-excel", help="Import sample-style Excel and evaluate rows independently")
    batch.add_argument("input")
    batch.add_argument("--profile")
    batch.add_argument("--sheet")
    batch.add_argument("--group-by-patient", action="store_true", help="Merge visits sharing SoVaoVien")
    batch.add_argument("--output", required=True)
    catalogue = commands.add_parser("rules", help="Show all 23 research rules and unresolved gaps")
    catalogue.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "rules":
            from dataclasses import asdict
            result = {"research_only": True, "rules": [asdict(r) for r in RULES]}
        else:
            if Path(args.input).resolve() == Path(args.output).resolve():
                raise ValueError("Output must not overwrite the input file")
            if args.command == "evaluate":
                result = evaluate_case(_read(args.input))
            else:
                if args.profile and Path(args.profile).resolve() == Path(args.output).resolve():
                    raise ValueError("Output must not overwrite the profile")
                imported = import_excel(args.input, _read(args.profile) if args.profile else None, args.sheet,
                                        group_by_patient=args.group_by_patient)
                records = []
                for record in imported.pop("records"):
                    output = {k: v for k, v in record.items() if k != "case"}
                    if record["case"] is not None:
                        try:
                            output["result"] = evaluate_case(record["case"])
                        except (ValueError, TypeError) as error:
                            output["issues"].append({"code": "EVALUATION_ERROR", "reason": str(error)})
                    records.append(output)
                result = {"research_only": True, "import": imported, "rows": records,
                          "summary": {"total": len(records), "evaluated": sum("result" in r for r in records),
                                      "failed": sum("result" not in r for r in records)}}
        if args.output:
            _save(args.output, result)
            summary = result.get("summary", {"rules": len(result.get("rule_evaluations", result.get("rules", []))), "status": result.get("status", "RESEARCH_ONLY")})
            print(json.dumps(summary, ensure_ascii=False))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(f"Lỗi: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
