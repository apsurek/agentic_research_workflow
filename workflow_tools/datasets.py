"""Read-only registration audit. Never import or execute the research checkout."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import data_paths
import workspace

USES = {"active", "published_field", "planned_use", "validation", "intermediate"}
TYPES = {"integer", "number", "string", "boolean", "date", "category"}
DATA = {".csv", ".tsv", ".dta", ".sav", ".xlsx", ".xls", ".rds", ".rdata",
        ".parquet", ".feather", ".sas7bdat", ".sqlite", ".arrow", ".jsonl"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def schema(item):
    fields = item["fields"]
    check(isinstance(fields, dict) and fields, "Missing field definitions")
    keys = item["primary_key"]
    check(isinstance(keys, list) and len(set(keys)) == len(keys)
          and set(keys) <= fields.keys(), "Invalid primary key")
    for name, field in fields.items():
        check(text(name) and field["type"] in TYPES and field["use"] in USES
              and text(field["description"]) and text(field["units"])
              and isinstance(field["nullable"], bool), f"Invalid field {name}")
        if field["use"] == "planned_use":
            check(text(field.get("consumer")), f"Identify planned consumer of {name}")
    return fields, keys


def validate_table(path, fields, keys):
    from datetime import date
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, delimiter="," if path.suffix.lower() == ".csv" else "\t",
                          strict=True)
        header = next(rows, [])
        check(len(header) == len(fields) and set(header) == fields.keys(), "Schema header mismatch")
        for i, row in enumerate(rows, 2):
            check(len(row) == len(header), f"Wrong column count at row {i}")
            values = dict(zip(header, row))
            if keys:
                key = tuple(values[k] for k in keys)
                check(all(key) and key not in seen, f"Missing or duplicate key at row {i}")
                seen.add(key)
            for name, field in fields.items():
                value, kind = values[name], field["type"]
                if not value and field["nullable"]:
                    continue
                try:
                    valid = bool(value)
                    if kind == "integer":
                        int(value)
                    elif kind == "number":
                        valid = math.isfinite(float(value))
                    elif kind == "date":
                        date.fromisoformat(value)
                    elif kind == "boolean":
                        valid = value.lower() in {"true", "false", "1", "0"}
                except (ValueError, OverflowError):
                    valid = False
                check(valid, f"Invalid {name} at row {i}")


def audit(ws, spec=None):
    issues, registered, planned, manual = [], {}, {}, []
    result = dict(complete=False, issues=issues, registered=registered,
                  planned_use=planned, schema_review=manual)
    errors = (OSError, ValueError, TypeError, AttributeError, KeyError, RuntimeError, csv.Error)
    try:
        register = data_paths.load(ws.research)
        result["sha256"] = hashlib.sha256(ws.source("data-register.json").read_bytes()).hexdigest()
        if spec is None:
            spec = json.loads(ws.record("inventory", "operations/register.json").read_bytes(),
                              object_pairs_hook=workspace.unique)
        ops = spec["operations"]
        inputs = {n for op in ops.values() for n in op["components"].get("input", [])}
        outputs = {n for op in ops.values() for n in op["outputs"]}
        expected = inputs | outputs
        nondata = register.get("non_data", {})
        check(isinstance(nondata, dict) and all(
            n in expected and Path(n).suffix.lower() not in DATA and text(reason)
            for n, reason in nondata.items()), "Invalid non-data classification")
        required = expected - nondata.keys()
        for key, item in register["datasets"].items():
            try:
                name = data_paths.location(key, item)
                check(name not in registered, "Duplicate dataset location")
                check(name in required, "Non-data conflict or no registered operation consumes or produces this dataset")
                producer = item.get("producer")
                if name in outputs:
                    check(producer in ops and name in ops[producer]["outputs"], "Wrong producer")
                else:
                    check(producer is None, "Unexpected producer for input")
                path = data_paths.resolve(key, item, ws.research, ws.mounts, producer)
                check(path.is_file(), "Missing dataset")
                fields, keys = schema(item)
                if path.suffix.lower() in {".csv", ".tsv"}:
                    validate_table(path, fields, keys)
                else:
                    manual.append(key)
                registered[name] = key
                planned[key] = {k: v["consumer"] for k, v in fields.items()
                                if v["use"] == "planned_use"}
            except errors as exc:
                issues.append(f"{key}: {exc}")
        result["missing"] = sorted(required - registered.keys())
        if result["missing"]:
            issues.append("Register missing datasets")
        result["complete"] = not issues
    except errors as exc:
        issues.append(str(exc))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    report = audit(workspace.Workspace.open(args.workspace))
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(int(args.strict and not report["complete"]))
