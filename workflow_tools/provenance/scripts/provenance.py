"""Validate, trace and visualize registered research dependencies."""
import argparse
import csv
from decimal import Decimal
from graphlib import TopologicalSorter, CycleError
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workspace import project_path, Workspace, below, production_mounts
from scientific_records import Records

from jsonschema import Draft202012Validator

STAGES = ("raw", "cleaned", "processed", "combined", "estimated", "exhibit")
SCHEMA = Path(__file__).resolve().parents[1] / "schema.json"


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key: {key}")
        result[key] = value
    return result


def reach(graph, seeds):
    seen = set()
    todo = list(seeds)
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            todo.extend(graph[node])
    return seen


def local(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or root not in path.parents or ".git" in path.relative_to(root).parts:
        raise ValueError(f"Expected relative path within registered root: {name}")
    return path


def pipeline_nodes(research, overlay, inventory):
    """Expand an execution register and cell annotations into the existing trace graph."""
    pipeline_dir = str(Path(__file__).resolve().parents[2] / "pipeline/scripts")
    if pipeline_dir not in sys.path:
        sys.path.insert(0, pipeline_dir)
    from pipeline import Pipeline, STAGES as FOLDERS
    flow = Pipeline(research, inventory=inventory)
    if set(overlay) != {"schema_version", "estimates", "exhibits"}:
        raise ValueError("Expected estimates and exhibits in provenance version 2")
    nodes = {}
    for key, step in flow.steps.items():
        stage = step.get("stage", FOLDERS[Path(step["script"]).parts[1]])
        nodes[key] = dict(kind="step", stage=stage, label=step["purpose"], inputs=list(step["inputs"]),
                          invocation=shlex.join(flow.command(key)),
                          code=[dict(path=step["script"], anchor=step["anchor"])])
    for key, art in flow.art.items():
        producer = flow.owner.get(key)
        nodes[key] = dict(kind="artifact", label=key, stage=nodes[producer]["stage"] if producer else "raw",
                          inputs=[producer] if producer else [], path=art["path"])
        for field in ("mount", "sha256"):
            if field in art:
                nodes[key][field] = art[field]
    for key, est in overlay["estimates"].items():
        if key in nodes:
            raise ValueError(f"Duplicate node {key}")
        source = est["artifact"]
        nodes[key] = {k:v for k,v in est.items() if k!="artifact"}
        nodes[key].update(kind="estimate", stage="estimated", inputs=[source])
    for key, cells in overlay["exhibits"].items():
        producer = flow.owner[key]
        nodes[key].update(kind="exhibit", cells=cells)
        for cell in cells:
            eid = cell["estimate"]
            if overlay["estimates"][eid]["artifact"] not in flow.steps[producer]["inputs"]:
                raise ValueError(f"{key}: mapped estimate is not a declared rendering input")
            if eid not in nodes[producer]["inputs"]:
                nodes[producer]["inputs"].append(eid)
    return {"schema_version":1, "nodes":nodes}


def load(register, *, inventory=False, manifest=None, research=None):
    if manifest is None:
        manifest = json.loads(register.read_text(), object_pairs_hook=unique)
    uses_pipeline = manifest.get("schema_version") == 2
    if uses_pipeline:
        manifest = pipeline_nodes(research or register.parent, manifest, inventory)
    schema = json.loads(SCHEMA.read_text())
    error = next(Draft202012Validator(schema).iter_errors(manifest), None)
    if error:
        raise ValueError(f"Schema error at {list(error.path)}: {error.message}")
    nodes = manifest["nodes"]
    parents = {k: n["inputs"] for k, n in nodes.items()}
    children = {k: [] for k in nodes}
    cells = {}
    for k, n in nodes.items():
        for parent in parents[k]:
            if parent not in nodes:
                raise ValueError(f"{k}: unknown input {parent}")
            children[parent].append(k)
        root = not parents[k]
        raw_artifact = n["kind"] == "artifact" and n["stage"] == "raw"
        if (root and not raw_artifact) or (not uses_pipeline and raw_artifact and not root):
            raise ValueError(f"{k}: every lineage must begin at a raw artifact")
        if n["kind"] in ("artifact", "exhibit") and not root:
            if len(parents[k]) != 1 or nodes[parents[k][0]]["kind"] != "step":
                raise ValueError(f"{k}: expected one producing step")
        if n["kind"] == "estimate":
            if len(parents[k]) != 1 or nodes[parents[k][0]]["kind"] != "artifact":
                raise ValueError(f"{k}: expected one keyed result artifact")
        for cell in n.get("cells", []):
            cid = cell["id"]
            if cid in cells or cid in nodes:
                raise ValueError(f"Duplicate cell ID: {cid}")
            cells[cid] = (k, cell)
    list(TopologicalSorter(parents).static_order())
    for cid, (k, cell) in cells.items():
        est = nodes.get(cell["estimate"], {})
        if (est.get("kind") != "estimate" or cell["estimate"] not in reach(parents, [k])
                or set(cell["key"]) != set(est["keys"])):
            raise ValueError(f"{cid}: estimate/key does not match the exhibit lineage")
        if "value" not in re.compile(cell["locator"]).groupindex:
            raise ValueError(f"{cid}: exhibit locator requires a named value group")
    return nodes, parents, children, cells


def available(n, root, mounts):
    if "mount" in n and n["mount"] not in mounts:
        return None
    return local(mounts.get(n.get("mount"), root), n["path"])


def checked_values(nodes, cells, root, mounts):
    missing = set()
    tables = {}
    for k, n in nodes.items():
        if n["kind"] == "step":
            for ref in n.get("code", []):
                if ref["anchor"] not in local(root, ref["path"]).read_text():
                    raise ValueError(f"{k}: missing code anchor {ref}")
        if "path" in n:
            path = available(n, root, mounts)
            if path is None:
                missing.add(n["mount"])
            elif not path.is_file():
                raise ValueError(f"{k}: missing {n['path']}")
            elif "sha256" in n and hashlib.sha256(path.read_bytes()).hexdigest() != n["sha256"]:
                raise ValueError(f"{k}: checksum differs")
        if n["kind"] != "estimate":
            continue
        source = available(nodes[n["inputs"][0]], root, mounts)
        if source is None:
            continue
        rows = {}
        with source.open(newline="") as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            if len(set(fields)) != len(fields) or not set(n["keys"] + [n["column"]]) <= set(fields):
                raise ValueError(f"{k}: missing or duplicate result columns")
            for row in reader:
                key = tuple(row[x] for x in n["keys"])
                if key in rows:
                    raise ValueError(f"{k}: ambiguous result row {key}")
                rows[key] = row[n["column"]]
        tables[k] = rows
    for cid, (exhibit, cell) in cells.items():
        eid = cell["estimate"]
        path = available(nodes[exhibit], root, mounts)
        if eid not in tables or path is None:
            continue
        key = tuple(cell["key"][x] for x in nodes[eid]["keys"])
        if key not in tables[eid]:
            raise ValueError(f"{cid}: missing result row {key}")
        raw = Decimal(tables[eid][key])
        scaled = raw * Decimal(str(cell["scale"]))
        if not scaled.is_finite():
            raise ValueError(f"{cid}: nonfinite result")
        expected = format(scaled, f".{cell['digits']}f")
        if "below" in cell and scaled < Decimal(str(cell["below"])):
            expected = "<" + str(cell["below"])
        found = list(re.finditer(cell["locator"], path.read_text(), flags=re.M))
        displayed = found[0]["value"] if len(found) == 1 else None
        zero = format(Decimal(0), f".{cell['digits']}f")
        zero_forms = {zero, "-" + zero}
        if displayed != expected and not (displayed in zero_forms and expected in zero_forms):
            raise ValueError(f"{cid}: expected one displayed {expected!r}; check locator, scale and output")
        print(f"{cid}: {raw} -> {displayed} (matched)")
    for alias in sorted(missing):
        print(f"Unverified external input: {alias} (supply --mount ALIAS=DIR)")
    return 1 if missing else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("validate", "trace", "render"):
        cmd = sub.add_parser(action)
        cmd.add_argument("register", type=Path)
        if action == "validate":
            cmd.add_argument("--values", action="store_true")
            cmd.add_argument("--mount", action="append", default=[], metavar="ALIAS=DIR")
        else:
            start = cmd.add_mutually_exclusive_group()
            start.add_argument("--id", help="node or exhibit cell ID")
            start.add_argument("--code", help="all steps using this repository-relative code path")
            for stage in STAGES:
                start.add_argument("--from-" + stage, action="store_const", const=stage, dest="stage")
            cmd.add_argument("--direction", choices=["forward", "backward"], default="forward")
            cmd.add_argument("--only-stage", action="store_true", help="show only nodes assigned to the selected stage")
            if action == "render":
                cmd.add_argument("--svg", type=Path, help="write an SVG with Graphviz; default prints DOT")
    args = parser.parse_args()
    register = args.register.resolve()
    research = register.parent
    ws = None
    for parent in register.parents:
        if (parent / "memory").is_dir() and (parent / "research").is_dir() and (parent / "wiki").is_dir():
            ws = Workspace.open(parent)
            if register != ws.record("provenance", "PROVENANCE.json"):
                raise ValueError("Use the installed private provenance register")
            research = ws.research
            if getattr(args, "svg", None):
                args.svg = below(ws.records["provenance"], args.svg.absolute().relative_to(ws.records["provenance"]))
            break
    nodes, parents, children, cells = load(register, research=research)
    if args.action == "validate":
        print(f"Valid graph: {len(nodes)} nodes, {len(cells)} exhibit mappings")
        mounts = {}
        for spec in args.mount:
            alias, path = spec.split("=", 1)
            mounts[alias] = Path(path).resolve(strict=True)
        production_mounts(ws, mounts)
        project = project_path(research)
        if (project.exists() and ("flow_inventory" in json.loads(project.read_text())
                                  or json.loads(register.read_text()).get("schema_version") == 2)):
            import adopt
            report = adopt.reconcile(research, mounts, True)
            print("Flow acceptance:", report["acceptance"]["status"])
            if report["acceptance"]["status"] == "blocked":
                return 1
        return checked_values(nodes, cells, research, mounts) if args.values else 0
    graph = children if args.direction == "forward" else parents
    if args.only_stage and not args.stage:
        parser.error("--only-stage requires a stage selector")
    cell = cells.get(args.id)
    if cell:
        # Restrict an individual cell to its mapped estimate and rendering path.
        exhibit, mapping = cell
        seeds = [exhibit]
        if args.direction == "backward":
            eid = mapping["estimate"]
            selected = reach(parents, [eid]) | (reach(children, [eid]) & reach(parents, [exhibit]))
        else:
            selected = reach(children, seeds)
    else:
        if args.id:
            seeds = [args.id] if args.id in nodes else []
        elif args.code:
            seeds = [k for k,n in nodes.items() if any(r["path"] == args.code for r in n.get("code", []))]
        elif args.stage:
            seeds = [k for k,n in nodes.items() if n["stage"] == args.stage]
        else:
            seeds = list(nodes)
        if not seeds and not args.stage:
            raise ValueError("Unknown starting node or code path")
        selected = set(seeds) if args.only_stage else reach(graph, seeds)
    edges = sorted((a,b) for a in selected for b in graph[a] if b in selected)
    if args.action == "trace":
        print(json.dumps({"direction": args.direction, "cell": cell[1] if cell else None,
                          "nodes": {k:nodes[k] for k in sorted(selected)}, "edges": edges}, indent=2))
        return 0
    title = f"Lineage ({args.direction})"
    if cell:
        title += "\n" + args.id + ": " + ", ".join(f"{k}={v}" for k, v in cell[1]["key"].items())
    elif args.stage:
        title += " — " + ("only " if args.only_stage else "from ") + args.stage
    lines = ["digraph provenance {", '  rankdir=TB;', '  node [fontname="Helvetica"];',
             f'  label={json.dumps(title, ensure_ascii=False)};']
    for k in sorted(selected):
        n = nodes[k]
        label = f"{n['label']}\n[{n['stage']}]"
        shape = {"artifact":"box", "step":"ellipse", "estimate":"diamond", "exhibit":"note"}[n["kind"]]
        lines.append(f"  {json.dumps(k)} [label={json.dumps(label, ensure_ascii=False)}, shape={shape}];")
    for a,b in edges:
        lines.append(f"  {json.dumps(a)} -> {json.dumps(b)};")
    dot = "\n".join(lines + ["}"]) + "\n"
    if args.svg:
        output = subprocess.check_output(["dot", "-Tsvg"], input=dot.encode())
        args.svg.write_bytes(output)
    else:
        print(dot, end="")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, ArithmeticError, re.error, CycleError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Invalid provenance: {exc}")
