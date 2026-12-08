"""Resolve an exhibit's accepted reference and compare keyed CSV results."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys


def unique(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError(f"Duplicate field: {key}")
        values[key] = value
    return values


def verify_chain(reference, exhibit, content):
    """Walk backward from the included exhibit to the estimates and prepared input manifest."""
    stage = exhibit["source"]
    expected = None
    seen = set()
    estimates = reference["estimates"]
    found_estimates = False
    links = reference.get("export_chain", [])
    if not isinstance(links, list):
        raise ValueError("Expected an ordered export_chain list")
    for link in links:
        if stage in seen:
            raise ValueError(f"Repeated export stage: {stage}")
        seen.add(stage)
        if link.get("output", {}).get("path") != stage or (expected and link["output"] != expected):
            break
        content(link["output"])
        upstream = link.get("input")
        if not isinstance(upstream, dict):
            break
        evidence = link.get("evidence", {})
        kind = evidence.get("kind")
        if kind not in {"receipt", "researcher_confirmation"} or not evidence.get("record"):
            break
        proof = json.loads(content(evidence["record"]), object_pairs_hook=unique)
        if (proof.get("input") != upstream or proof.get("output") != link["output"]
                or not isinstance(proof.get("operation"), str) or not proof["operation"].strip()):
            raise ValueError(f"Evidence does not identify the export operation and its exact endpoints: {stage}")
        extra = link.get("additional_inputs", [])
        if not isinstance(extra, list) or proof.get("additional_inputs", []) != extra:
            raise ValueError(f"Evidence differs for additional inputs: {stage}")
        for artifact in extra:
            content(artifact)
        if kind == "researcher_confirmation":
            if not all(isinstance(proof.get(k), str) and proof[k].strip()
                       for k in ("researcher", "confirmation")):
                raise ValueError(f"Missing researcher identification or confirmation for {stage}")
        elif not isinstance(proof.get("command"), list) or not proof["command"]:
            raise ValueError(f"Missing recorded producer command for {stage}")
        content(upstream)
        found_estimates |= upstream == estimates
        stage = upstream["path"]
        expected = upstream
        if expected == reference["input_manifest"] and found_estimates and len(seen) == len(links):
            return
    raise ValueError(f"Export chain unresolved at {stage}. Ask the researcher which input export "
                     "and writer or promotion step supplied this file. Record the answer before retrying. "
                     "Attribute any discrepancy to the replay until the canonical chain is established.")


def resolve(args):
    def git(*argv):
        return subprocess.check_output(["git", "-C", args.canonical, *argv])

    main = git("rev-parse", "refs/heads/main^{commit}").decode().strip()

    def tracked(path):
        if not path or Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError(f"Expected repository-relative path: {path}")
        return git("show", f"{main}:{path}")

    if subprocess.run(["git", "-C", args.canonical, "cat-file", "-e",
                       f"{main}:EXHIBIT_REFERENCES.json"], stderr=subprocess.DEVNULL).returncode:
        raise ValueError(f"Export chain unresolved for {args.target} / {args.label}. "
                         "Which export and writer supplied the included exhibit? No accepted register exists.")
    register = json.loads(tracked("EXHIBIT_REFERENCES.json"), object_pairs_hook=unique)
    exhibit = register.get(args.target, {}).get(args.label)
    if exhibit is None:
        raise ValueError(f"Export chain unresolved for {args.target} / {args.label}. "
                         "Which export and writer supplied the included exhibit? No accepted entry exists.")
    active = exhibit["active_reference"]
    reference = exhibit["versions"][active]
    source = tracked(exhibit["source"]).decode()
    markers = re.findall(r"^% workflow-reference (\S+) (\S+)\s*$", source, re.M)
    if [version for label, version in markers if label == args.label] != [active]:
        raise ValueError("Manuscript reference marker missing, duplicated or conflicting")
    labels = re.findall(r"\\label\{([^}]+)\}", re.sub(r"(?<!\\)%[^\n]*", "", source))
    if labels.count(args.label) != 1:
        raise ValueError("Expected one exhibit label in the registered source")
    producer = reference["producer_commit"]
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", producer):
        raise ValueError("Pin the full producing commit")
    git("cat-file", "-e", f"{producer}^{{commit}}")
    mounts = unique(item.split("=", 1) for item in args.mount)

    def content(record):
        path = record["path"]
        if ":" in path:
            alias, relative = path.split(":", 1)
            root = Path(mounts[alias]).resolve(strict=True)
            file = (root / relative).resolve(strict=True)
            file.relative_to(root)
            data = file.read_bytes()
        else:
            data = tracked(path)
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Reference checksum mismatch: {path}")
        return data

    verify_chain(reference, exhibit, content)
    content(reference["input_manifest"])
    archived = content(reference["estimates"]).decode("utf-8-sig")
    keys, fields = reference["keys"], reference["fields"]
    selector = reference["selector"]
    if not keys or len(set(keys)) != len(keys) or not fields or not isinstance(selector, dict):
        raise ValueError("Declare unique row keys, numeric comparison fields and a selector")
    for tolerance in fields.values():
        if not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("Invalid absolute tolerance")

    def rows(stream):
        reader = csv.DictReader(stream)
        required = set(keys) | set(fields) | set(selector)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames) or not required.issubset(reader.fieldnames):
            raise ValueError("Missing or duplicate CSV columns")
        result = {}
        for row in reader:
            if any(row[k] != v for k, v in selector.items()):
                continue
            key = tuple(row[k] for k in keys)
            if key in result or not all(key):
                raise ValueError(f"Duplicate or empty result key: {key}")
            result[key] = {k: float(row[k]) for k in fields}
            if not all(map(math.isfinite, result[key].values())):
                raise ValueError(f"Nonfinite value at {key}")
        if not result:
            raise ValueError("Selector matched no rows")
        return result

    expected = rows(io.StringIO(archived))
    print(json.dumps(dict(main=main, target=args.target, label=args.label,
                          active_reference=active, rows=len(expected), reference=reference)))
    if args.candidate:
        with args.candidate.open(encoding="utf-8-sig", newline="") as stream:
            actual = rows(stream)
        changed = False
        for key in sorted(actual.keys() | expected.keys()):
            if key not in actual or key not in expected:
                print(key, "added" if key in actual else "missing")
                changed = True
                continue
            for field, tolerance in fields.items():
                before, after = expected[key][field], actual[key][field]
                if abs(after - before) > tolerance:
                    print(key, field, before, "->", after)
                    changed = True
        if changed:
            raise ValueError("Candidate differs from the accepted reference")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--canonical", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--mount", action="append", default=[])
    parser.add_argument("--candidate", type=Path)
    try:
        resolve(parser.parse_args())
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Benchmark blocked: {exc}")
