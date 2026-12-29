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

sys.dont_write_bytecode = True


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

    sys.path.append(str(Path(__file__).resolve().parents[2]))
    import private_reference as private
    prior = None
    installed = Path(__file__).resolve().parents[3] if len(Path(__file__).resolve().parents) > 3 else None
    if installed and (installed / "memory").is_dir() and (installed / "research").is_dir():
        args.workspace = installed
    if args.approve and args.candidate:
        raise ValueError("Compare candidates separately from approval")
    if args.workspace:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from workspace import Workspace
        ws = Workspace.open(args.workspace)
        if args.candidate and args.candidate.resolve().is_relative_to(ws.trials):
            raise ValueError("A test_space candidate cannot establish production evidence")
        args.private_root = ws.records["provenance"]
        if not args.history:
            args.document = ws.config["tex"]["targets"][args.target]["source"]
        for mount in args.mount:
            name, value = mount.split("=", 1)
            if ws.mounts[name][0] != Path(value):
                raise ValueError("Installed benchmarks use registered mounts")
        args.mount = [f"{alias}={path}" for alias, (path, _) in ws.mounts.items()]
        for line in (ws.root / "AGENTS.md").read_text().splitlines():
            if line.startswith("Canonical human checkout: ") and Path(line.split(": ", 1)[1]) != args.canonical:
                raise ValueError("Wrong canonical research checkout")
    if args.private_root:
        args.private_root = args.private_root.absolute()
        if args.private_root.resolve().is_relative_to(args.canonical.resolve()):
            raise ValueError("Keep private records outside research")
        if args.history:
            prior = private.archived(args.private_root, args.history, unique)
            main = prior["revision"]
            git("merge-base", "--is-ancestor", main, "refs/heads/main")
            args.document = prior["binding"]["document"]
        if not args.document:
            raise ValueError("Specify the registered document")
    elif any((args.inspect, args.approve, args.prepare, args.history)):
        raise ValueError("Private benchmarks require an installed workspace or private root")

    def tracked(path):
        if not path or Path(path).is_absolute() or ".." in Path(path).parts or ".git" in Path(path).parts:
            raise ValueError(f"Expected repository-relative path: {path}")
        if args.private_root and not git("ls-tree", main, "--", ":(literal)" + path).startswith(b"100"):
            raise ValueError(f"Expected tracked ordinary file at {main}: {path}")
        return git("show", f"{main}:{path}")

    if args.private_root:
        binding = private.document(tracked, args.document, args.label)
        if args.inspect:
            print(json.dumps(dict(revision=main, target=args.target, label=args.label, **binding)))
            return
        if prior:
            active, reference = prior["active_reference"], prior["reference"]
            exhibit = dict(source=prior["binding"]["source"])
        else:
            path = private.safe(args.private_root, "references/EXHIBIT_REFERENCES.json")
            if not path.is_file():
                raise ValueError("Export chain unresolved. No private exhibit register exists.")
            register = json.loads(path.read_bytes(), object_pairs_hook=unique)
            exhibit = register[args.target][args.label]
            active = exhibit["active_reference"]
            reference = exhibit["versions"][active]
        if binding["source"] != exhibit["source"]:
            raise ValueError("Registered source differs from included exhibit")
    else:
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
        if args.private_root and path.startswith(("confirmation:", "private:")):
            alias, relative = path.split(":", 1)
            folder = "export_confirmations" if alias == "confirmation" else "references/evidence"
            data = private.safe(args.private_root, folder + "/" + relative).read_bytes()
        elif ":" in path:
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
    if args.private_root:
        if not args.history and git("rev-parse", "refs/heads/main").decode().strip() != main:
            raise ValueError("Canonical main changed during review")
        private.finalize(args, main, binding, active, reference, len(expected), unique)
    else:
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
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--private-root", type=Path)
    parser.add_argument("--document")
    parser.add_argument("--reviewer")
    parser.add_argument("--message")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inspect", action="store_true")
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--approve")
    mode.add_argument("--history")
    parser.add_argument("--candidate", type=Path)
    try:
        resolve(parser.parse_args())
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Benchmark blocked: {exc}")
