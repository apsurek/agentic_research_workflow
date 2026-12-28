"""Inventory natural research operations independently of approval decisions."""
import argparse
from graphlib import TopologicalSorter
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import workspace
from scientific_records import Records

CODE = set(".py .r .rmd .qmd .ipynb .do .ado .mata .m .jl .sql .sh .bash .zsh .c .cpp .h .rs .sas .sps .java .js .ts .scala .f90 .stan .pl .rb".split())
ROLES = {"implementation", "helper", "invocation", "configuration", "dependency", "input"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def names(items):
    require(isinstance(items, list) and all(isinstance(x, str) and x.strip() for x in items)
            and len(items) == len(set(items)), "Expected distinct nonempty names")
    return set(items)


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def files(root):
    def fail(error):
        raise error
    for directory, dirs, leaves in os.walk(root, onerror=fail):
        if ".git" in dirs:
            require(Path(directory) == root, f"Nested Git repository at {directory}")
            dirs.remove(".git")
        for name in dirs + leaves:
            path = Path(directory) / name
            require(not path.is_symlink(), f"Unexpected link {path}")
        for name in leaves:
            path = Path(directory) / name
            require(path.is_file(), f"Unsupported file {path}")
            yield path


def inventory(ws, spec):
    require(set(spec) == {"version", "outputs", "operations", "other"} and spec["version"] == 1,
            "Expected operation register version 1 with outputs, operations and other")
    operations, other = spec["operations"], spec["other"]
    require(isinstance(operations, dict) and isinstance(other, dict)
            and all(isinstance(v, str) and v.strip() for v in other.values()), "Invalid register")
    def locate(name):
        require(isinstance(name, str) and name and not Path(name).is_absolute(), f"Invalid path {name}")
        relative = name.partition(":")[2] if ":" in name else name
        require(relative and str(Path(relative)) == relative, f"Noncanonical path {name}")
        return ws.external(name) if ":" in name else ws.source(name)

    discovered, code, required = set(), set(), set()
    cfg = ws.config.get("flow_inventory", {})
    for path in files(ws.research):
        name = str(path.relative_to(ws.research))
        discovered.add(name)
        with path.open("rb") as stream:
            if path.suffix.lower() in CODE or stream.read(2) == b"#!":
                code.add(name)
    for key, target in (("code_roots", code), ("output_roots", required)):
        for name in cfg.get(key, []):
            folder = locate(name)
            require(folder.is_dir(), f"Missing {key} directory {name}")
            for path in files(folder):
                item = name.rstrip("/") + "/" + str(path.relative_to(folder))
                target.add(item.removeprefix("./"))
    pipeline = Records(ws.research).path("pipeline", ws.config)
    if pipeline.exists():
        flow = json.loads(pipeline.read_bytes(), object_pairs_hook=workspace.unique)
        required.update(a["path"] for a in flow["artifacts"].values() if a["role"] == "generated")
        code.update(step["script"] for step in flow["steps"].values())
    declared = names(spec["outputs"])
    producers, owners, hashes, graph = {}, {}, {}, {}
    missing = set()

    def record(name):
        if name not in hashes:
            path = locate(name)
            if not path.is_file():
                missing.add(name)
            else:
                hashes[name] = fingerprint(path)

    for op, entry in operations.items():
        require(op.strip() and set(entry) == {"description", "components", "outputs", "depends_on"}
                and isinstance(entry["description"], str) and entry["description"].strip(),
                f"Invalid operation {op}")
        graph[op] = names(entry["depends_on"])
        require(graph[op] <= operations.keys(), f"Unknown dependency for {op}")
        components = entry["components"]
        require(isinstance(components, dict) and components.get("implementation")
                and components.keys() <= ROLES, f"Missing implementation or unknown role for {op}")
        for role, paths in components.items():
            for name in names(paths):
                record(name)
                if role != "input":
                    owners.setdefault(name, []).append(op)
        require(entry["outputs"], f"Missing outputs for {op}")
        for name in names(entry["outputs"]):
            if ":" in name:
                ws.external(name, write=True)
            record(name)
            producers.setdefault(name, []).append(op)
    list(TopologicalSorter(graph).static_order())
    for name in declared | required:
        record(name)
    for name in code:
        record(name)
    for name in other:
        require(name in discovered and name not in hashes,
                f"Invalid exclusion {name}")
    used = set(hashes) - set(other)
    issues = {
        "unassigned_code": sorted(code - owners.keys()),
        "unclassified": sorted(discovered - used - other.keys() - code),
        "missing_files": sorted(missing),
        "undeclared_outputs": sorted((producers.keys() | required) - declared),
        "unproduced_outputs": sorted((declared | required) - producers.keys()),
        "multiple_producers": sorted(k for k, v in producers.items() if len(v) > 1),
        "missing_edges": sorted([op, name, producer] for op, entry in operations.items()
            for name in entry["components"].get("input", []) for producer in producers.get(name, [])
            if producer not in graph[op]),
    }
    return dict(pipeline_sha256=fingerprint(pipeline) if pipeline.exists() else None,
                register=spec, sha256=hashes, code=sorted(code), producers=producers,
                owners=owners, issues=issues, complete=bool(operations) and not any(issues.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan", "snapshot", "check"])
    parser.add_argument("--workspace", type=Path)
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    register = ws.record("inventory", "operations/register.json")
    snapshot = ws.record("inventory", "operations/snapshot.json")
    if args.action == "scan" and not register.exists():
        spec = dict(version=1, operations={}, outputs=[], other={})
    else:
        spec = json.loads(register.read_bytes(), object_pairs_hook=workspace.unique)
    result = inventory(ws, spec)
    if register.exists():
        result["register_sha256"] = fingerprint(register)
    if args.action == "check":
        prior = json.loads(snapshot.read_bytes(), object_pairs_hook=workspace.unique)
        matched = prior == result
        old, new = prior["sha256"], result["sha256"]
        result["changed_files"] = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        result["matches_snapshot"] = matched
    if args.action == "snapshot" and result["complete"]:
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=snapshot.parent, delete=False) as tmp:
            json.dump(result, tmp, sort_keys=True, indent=2)
            tmp.write("\n")
        os.replace(tmp.name, snapshot)
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(not result["complete"] or not result.get("matches_snapshot", True))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        sys.exit(f"Operation inventory blocked: {exc}")
