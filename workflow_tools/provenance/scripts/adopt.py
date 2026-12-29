"""Inventory inputs and published outputs independently, then reconcile their provenance."""

import argparse
import contextlib
import hashlib
from collections import defaultdict
import io
import json
from pathlib import Path
import sys
import subprocess

from jsonschema.exceptions import ValidationError

import manual_review
import discover
import provenance as prov


def inventory(root, project, mounts):
    cfg = project.get("flow_inventory", {})
    issues, inputs, outputs, scripts = [], set(), set(), {}

    limits, evidence_files = set(), set()

    def scan(roots):
        found = set()
        for name in roots:
            alias, sep, rel = name.partition(":")
            if sep and alias not in mounts:
                issues.append(f"Supply --mount {alias}=DIRECTORY to inventory {name}")
                continue
            base = mounts[alias] if sep else root
            folder = (base / (rel if sep else name)).resolve()
            if not folder.is_relative_to(base) or not folder.is_dir():
                issues.append(f"Review missing or external inventory directory {name}")
                continue
            for f in folder.rglob("*"):
                if (
                    f.is_file()
                    and f.name
                    not in {manual_review.LEDGER, "FLOW_COVERAGE.md", "FLOW_COVERAGE.json"}
                    and f.resolve().is_relative_to(base)
                    and not any(
                        part.startswith(".") or part == "__pycache__"
                        for part in f.relative_to(folder).parts
                    )
                ):
                    found.add((alias + ":" if sep else "") + discover.portable(f, base))
        return found

    for key, target in [("input_roots", inputs), ("output_roots", outputs)]:
        if key not in cfg:
            issues.append(f"Configure {key} in PROJECT.json flow_inventory")
        target.update(scan(cfg.get(key, [])))
    physical_inputs = inputs.copy()
    for script in sorted(scan(cfg.get("code_roots", ["code"]))):
        suffix = Path(script).suffix.lower()
        if suffix in {".md", ".txt"} and Path(script).stem.upper() == "README":
            continue
        if suffix not in discover.CODE:
            limits.add(f"{script}: unsupported file in code roots")
            evidence_files.add(script)
            continue
        scripts[script] = []
        text = (root / script).read_text()
        for line, reason in manual_review.script_limits(text, suffix, discover.READERS):
            limits.add(f"{script}:{line}: {reason}")
        for line, path in discover.reads(text, suffix):
            if path is None:
                scripts[script].append((line, None))
                continue
            if Path(path).suffix.lower() not in discover.DATA:
                limits.add(f"{script}:{line}: inspect input of unsupported type {path}")
                continue
            cwd = cfg.get("working_directories", {}).get(script, ".")
            resolved = (root / cwd / path).resolve()
            if resolved.is_relative_to(root):
                name = discover.portable(resolved, root)
            else:
                name = next(
                    (
                        k + ":" + discover.portable(resolved, v)
                        for k, v in mounts.items()
                        if resolved.is_relative_to(v)
                    ),
                    str(resolved),
                )
            scripts[script].append((line, name))
            inputs.add(name)
    documents = {}
    visited = set()
    for k, doc in project.get("tex", {}).get("targets", {}).items():
        documents[k], problems = discover.manuscript(root, doc["source"], outputs, visited)
        for msg in problems:
            if ": resolve " in msg or ": inspect external include " in msg:
                limits.add(msg)
            else:
                issues.append(msg)
    if not documents:
        issues.append("No manuscript targets configured; publication coverage cannot be assessed")
    for rows in documents.values():
        visited.update(f for row in rows for f in row["files"] if f.endswith(".tex"))
    for name in visited:
        f = root / name
        if f.is_file():
            for line, reason in manual_review.tex_limits(f.read_text()):
                limits.add(f"{name}:{line}: {reason}")
    return (
        inputs,
        outputs,
        scripts,
        documents,
        issues,
        limits,
        evidence_files | visited,
        physical_inputs,
        visited,
    )


def reconcile(root, mounts, verify, receipt_dir=None):
    from workspace import production_mounts
    production_mounts(prov.Records(root).ws, mounts)
    project = json.loads(prov.project_path(root).read_text(), object_pairs_hook=prov.unique)
    cfg = project.get("flow_inventory", {})
    inputs, outputs, scripts, docs, issues, limits, evidence_files, physical_inputs, visited = (
        inventory(root, project, mounts)
    )
    nodes, parents, children, cells = {}, {}, {}, {}
    storage = prov.Records(root)
    register = storage.path("graph")
    roles = dict(cfg.get("source_roles", {}))
    execution = storage.path("pipeline", project)
    if not register.exists():
        issues.append("Create PROVENANCE.json to register published exhibit traces")
    if register.exists() or execution.is_file():
        try:
            overlay = (
                json.loads(register.read_text(), object_pairs_hook=prov.unique)
                if register.exists()
                else {"schema_version": 2, "estimates": {}, "exhibits": {}}
            )
            nodes, parents, children, cells = prov.load(register, research=root, inventory=True, manifest=overlay)
            if overlay.get("schema_version") == 2:
                pipeline = json.loads(execution.read_text(), object_pairs_hook=prov.unique)
                roles.update(
                    {
                        k: v["role"]
                        for k, v in pipeline["artifacts"].items()
                        if v["role"] != "generated"
                    }
                )
        except (ValueError, KeyError, OSError, ValidationError) as exc:
            issues.append(f"Repair invalid register: {exc}")
    bypath, bycode = defaultdict(set), defaultdict(set)
    for k, n in nodes.items():
        if "path" in n:
            name = n.get("mount", "")
            bypath[(name + ":" if name else "") + n["path"]].add(k)
        for ref in n.get("code", []):
            bycode[ref["path"]].add(k)
    classes = cfg.get("script_roles", {})
    reference_inputs = {}
    active_paths = {f for f in scripts if bycode[f] or classes.get(f) not in {"legacy", "test"}}
    active_paths.update(p for p in bypath if p in scripts)
    active_paths = discover.referenced_scripts(root, scripts, active_paths)
    for file, refs in scripts.items():
        if file in active_paths or classes.get(file) not in {"legacy", "test"}:
            continue
        # An explicitly classified diagnostic or historical entry point is outside
        # the execution graph. Keep its reads in the scope decision for that file.
        for line, path in refs:
            limits.add(
                f"{file}:{line}: confirm {classes[file]} read outside active flow: {path or 'computed input'}"
            )
        reference_inputs[file] = sorted({path for _, path in refs if path})
        scripts[file] = []
    active_reads = {path for refs in scripts.values() for _, path in refs}
    inputs &= physical_inputs | active_reads
    step_gaps = defaultdict(set)
    gaps = set()
    input_rows = []
    for name in sorted(
        inputs
        | {
            k
            for k, v in bypath.items()
            if any(nodes[i]["kind"] == "artifact" and (children[i] or not parents[i]) for i in v)
        }
    ):
        ids = bypath[name]
        observed = [
            (file, line) for file, refs in scripts.items() for line, path in refs if path == name
        ]
        evidence = [f"{file}:{line}" for file, line in observed]
        downstream = set()
        for key in ids:
            downstream.update(prov.reach(children, [key]))
        direct = {child for key in ids for child in children[key]}
        problems = []
        if not ids:
            problems.append("Register input and identify its source or producer")
        edge_problems = []
        for file, line in observed:
            if not (bycode[file] & direct):
                problem = f"{file}:{line}: register the consuming step or input edge for {name}"
                edge_problems.append(problem)
                for step in bycode[file]:
                    step_gaps[step].add(problem)
        if not direct and ids:
            problems.append("Identify consumer or document unused input")
        alias, sep, path = name.partition(":")
        location = mounts.get(alias) if sep else root
        if location is None or not (location / (path if sep else name)).is_file():
            problems.append("Locate input or supply its external mount")
        elif verify:
            for key in ids:
                pinned = nodes[key].get("sha256")
                if pinned:
                    with (location / (path if sep else name)).open("rb") as stream:
                        h = hashlib.sha256()
                        for chunk in iter(lambda: stream.read(1048576), b""):
                            h.update(chunk)
                    if h.hexdigest() != pinned:
                        problems.append(f"Checksum differs from pinned {key}")
        for key in ids:
            if not parents[key] and key not in roles:
                problems.append(f"Classify root {key} as raw or prepared")
        for key in ids:
            step_gaps[key].update(problems)
        problems.extend(edge_problems)
        gaps.update(f"{name}: {msg}" for msg in problems)
        input_rows.append(
            dict(
                path=name,
                ids=sorted(ids),
                roles=sorted(
                    {roles.get(k, "unclassified") if not parents[k] else "generated" for k in ids}
                ),
                read_sites=evidence,
                consumers=sorted(direct),
                downstream_exhibits=sorted(k for k in downstream if nodes[k]["kind"] == "exhibit"),
                gaps=problems,
            )
        )
    classes = cfg.get("script_roles", {})
    for file, refs in scripts.items():
        if not bycode[file] and classes.get(file) not in {"legacy", "shared", "test"}:
            issues.append(
                f"{file}: unregistered script; classify as legacy, helper, test, or adopt"
            )
        for line, path in refs:
            if path is None:
                problem = f"{file}:{line}: review dynamic input expression"
                limits.add(problem)

    for r in input_rows:
        if "prepared" in r["roles"]:
            limits.add(
                f"{r['path']}: accept prepared-input boundary; upstream construction unverified"
            )

    def output_row(doc, record):
        paths = record["files"]
        ids = set()
        problems = set()
        for path in paths:
            if not (root / path).is_file():
                problems.add(f"Locate published file {path}")
            candidates = {k for k in bypath[path] if nodes[k]["kind"] == "exhibit"}
            # Several floats can live in one TeX file. Require explicit label/site mapping there.
            same_file = sum(path in other["files"] for other in docs.get(doc, []))
            override = cfg.get("exhibit_ids", {}).get(record["label"] or record["site"])
            if override is not None:
                candidates &= {override}
            if len(candidates) != 1 or (same_file > 1 and not override):
                problems.add(f"Identify exhibit and producing step for {path}")
            else:
                ids.update(candidates)
        ancestors = prov.reach(parents, ids)
        problems.update(msg for k in ancestors for msg in step_gaps[k])
        roots = sorted(k for k in ancestors if not parents[k])
        boundaries = [k for k in roots if roles.get(k) == "prepared"]
        for k in roots:
            if roles.get(k) not in {"raw", "prepared"}:
                problems.add(f"Classify root {k} as raw or prepared")
        for k in ancestors:
            for ref in nodes[k].get("code", []):
                code = prov.local(root, ref["path"])
                if not code.is_file() or ref["anchor"] not in code.read_text():
                    problems.add(f"Restore code anchor in {ref['path']}")
        matched = []
        mapped = {cid: entry for cid, entry in cells.items() if entry[0] in ids}
        if ids and mapped:
            limits.add(
                f"{doc} {record['site']}: confirm all intended values and graphical elements are covered for {record['label'] or paths}"
            )
        if ids and not mapped:
            limits.add(
                f"{doc} {record['site']}: no numerical mappings for {record['label'] or paths}"
            )
        failures = []
        if verify:
            for cid, (exhibit, cell) in mapped.items():
                eid = cell["estimate"]
                subset = {k: nodes[k] for k in (exhibit, eid, *parents[eid])}
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        result = prov.checked_values(subset, {cid: (exhibit, cell)}, root, mounts)
                    if result:
                        failures.append(cid + ": unavailable mount")
                    else:
                        matched.append(cid)
                except (ValueError, OSError, ArithmeticError) as exc:
                    failures.append(str(exc))
        gaps.update(f"{doc} {record['site']}: {msg}" for msg in problems | set(failures))
        return dict(
            document=doc,
            **record,
            ids=sorted(ids),
            roots=roots,
            prepared_boundaries=boundaries,
            trace=(
                "incomplete"
                if problems or not roots
                else "prepared boundary" if boundaries else "raw"
            ),
            mapped_cells=sorted(mapped),
            matched_cells=matched,
            value_errors=failures,
            gaps=sorted(problems),
        )

    publication = [output_row(doc, r) for doc, records in docs.items() for r in records]
    # Installed research clones use the accepted human checkout recorded by the installer.
    if storage.ws:
        startup = (root.parent / "AGENTS.md").read_text().splitlines()
        canonical = [line.removeprefix("Canonical human checkout: ") for line in startup
                     if line.startswith("Canonical human checkout: ")]
        for row in publication:
            if len(canonical) != 1 or not row["label"]:
                problem = "Identify the canonical checkout and stable exhibit label for export registration"
            else:
                cmd = [sys.executable, Path(__file__).with_name("benchmark.py"), "--canonical",
                       canonical[0], "--workspace", storage.ws.root, "--target", row["document"], "--label", row["label"]]
                for alias, location in mounts.items():
                    cmd.extend(["--mount", f"{alias}={location}"])
                check = subprocess.run(cmd, capture_output=True, text=True)
                if check.returncode == 0:
                    continue
                problem = check.stderr.strip()
            row["gaps"].append(problem)
            row["trace"] = "incomplete"
            gaps.add(f"{row['document']} / {row['label'] or row['site']}: {problem}")
    published = {f for row in publication for f in row["files"]}
    other = []
    for name in sorted(outputs - published - visited):
        if Path(name).suffix.lower() == ".md" and Path(name).stem.upper() in {"README", "SOURCES"}:
            limits.add(f"{name}: confirm documentation in output inventory")
            continue
        ids = bypath[name]
        downstream = prov.reach(children, ids)
        linked = sorted(k for k in downstream if nodes[k]["kind"] == "exhibit")
        next_action = (
            "" if ids and linked else "Identify producer and consumer, or classify as unused"
        )
        if next_action:
            gaps.add(f"{name}: {next_action}")
        other.append(
            dict(path=name, ids=sorted(ids), downstream_exhibits=linked, next_action=next_action)
        )
    counts = dict(
        inputs=len(input_rows),
        registered_inputs=sum(bool(r["ids"]) for r in input_rows),
        published_exhibits=len(publication),
        linked_exhibits=sum(
            bool(r["ids"]) and not any(m.startswith("Identify exhibit") for m in r["gaps"])
            for r in publication
        ),
        traced_to_raw=sum(r["trace"] == "raw" for r in publication),
        verified_mappings=sum(len(r["matched_cells"]) for r in publication),
        total_mappings=sum(len(r["mapped_cells"]) for r in publication),
        exhibits_with_verified_value=sum(bool(r["matched_cells"]) for r in publication),
    )
    report = dict(
        scan_scope={k: cfg.get(k, []) for k in ("code_roots", "input_roots", "output_roots")},
        document_targets=project.get("tex", {}).get("targets", {}),
        counts=counts,
        inputs=input_rows,
        publication=publication,
        other_outputs=other,
        scripts={
            f: dict(
                steps=sorted(bycode[f]),
                role="registered" if bycode[f] else classes.get(f, "unresolved"),
                reference_inputs=reference_inputs.get(f, []),
            )
            for f in scripts
        },
        discovery_review=sorted(set(issues)),
        worklist=sorted(gaps),
    )

    evidence_files.update(cfg.get("review_files", []))
    import approval_graph

    try:
        report["proposed_approval_units"] = approval_graph.evaluate(
            root, project, mounts, report, limits, receipt_dir=receipt_dir
        )
    except (ValueError, KeyError, SyntaxError, OSError, TypeError) as exc:
        report["manual_review"] = []
        report["acceptance"] = dict(
            status="blocked",
            pending=0,
            approved=0,
            failures=sorted(set(report["worklist"] + report["discovery_review"] + [str(exc)])),
        )
    return report


def save(report, folder):
    folder = folder.absolute()
    for name in ("FLOW_COVERAGE.json", "FLOW_COVERAGE.md", "APPROVAL_UNITS.proposed.json"):
        prov.below(folder, name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "FLOW_COVERAGE.json").write_text(json.dumps(report, indent=2) + "\n")
    c = report["counts"]
    lines = [
        "# Flow coverage",
        "",
        f"Registered inputs: {c['registered_inputs']}/{c['inputs']}. "
        f"Published exhibits with producers: {c['linked_exhibits']}/{c['published_exhibits']}. "
        f"Traced to raw: {c['traced_to_raw']}/{c['published_exhibits']}. "
        f"Exhibits with a verified value: {c['exhibits_with_verified_value']}/{c['published_exhibits']}. "
        f"Verified displayed mappings: {c['verified_mappings']}/{c['total_mappings']}.",
        "",
        "Counts use distinct input paths and published exhibit occurrences in the scanned targets. Cell counts cover registered mappings only.",
        "",
        "## Inputs and consuming steps",
        "",
    ]
    for r in report["inputs"]:
        lines.append(
            f"- `{r['path']}` — registered: {', '.join(r['ids']) or 'no'}; "
            f"consumers: {', '.join(r['consumers']) or 'unknown'}; read sites: {', '.join(r['read_sites']) or 'none discovered'}; reached exhibits: "
            f"{', '.join(r['downstream_exhibits']) or 'none'}"
        )
    lines.extend(["", "## Published outputs", ""])
    for r in report["publication"]:
        lines.append(
            f"- {r['document']} / {r['label'] or r['site']} — {', '.join(r['files'])}; "
            f"trace: {r['trace']}; roots: {', '.join(r['roots']) or 'unknown'}; "
            f"prepared: {', '.join(r['prepared_boundaries']) or 'none'}; "
            f"verified mappings: {len(r['matched_cells'])}/{len(r['mapped_cells'])}"
        )
    lines.extend(["", "## Other output files", ""])
    lines.extend(
        f"- {r['path']} — {r['next_action'] or ', '.join(r['downstream_exhibits'])}"
        for r in report["other_outputs"]
    )
    for label, key in [
        ("Discovery requiring review", "discovery_review"),
        ("Registration and verification worklist", "worklist"),
    ]:
        lines.extend(["", "## " + label, ""])
        lines.extend(["- " + s for s in report[key]] or ["- None"])
    lines.extend(["", "## Acceptance", "", report["acceptance"]["status"], ""])
    for failure in report["acceptance"]["failures"]:
        lines.append("- " + failure)
    lines.extend(["", "## Unit approvals", ""])
    for item in report["manual_review"]:
        decision = item["approval"]
        state = (
            f"Approved by {decision['reviewer']} ({decision['reason']})"
            if decision
            else "User approval required"
        )
        lines.append(
            f"- {state} — {item['finding']} ({len(item['evidence'])} evidence entries) — `{item['id']}`"
        )
        lines.append(f"  Evidence scope: {item['fingerprint_mode']}.")
        if item["changed_components"]:
            lines.append(
                "  Reopened because these changed: " + ", ".join(item["changed_components"])
            )
    if report.get("caller_expressions"):
        lines.extend(["", "## Arguments constructed by the caller", ""])
        for site in report["caller_expressions"]:
            lines.append(f"- `{site['caller']}` (line {site['line']}) → `{site['callee']}` "
                         f"argument `{site['parameter']}` = `{site['expression']}`")
    lines.extend(["", "## Output dependencies", ""])
    for out, state in report.get("approval_outputs", {}).items():
        lines.append(
            f"- {out} — {state['producer']} — "
            + (
                "trusted"
                if state["trusted"]
                else (
                    "rerun: " + ", ".join(state["requires_replay"])
                    if state["dependencies_approved"]
                    else "blocked: " + ", ".join(state["pending_units"] + state["problems"])
                )
            )
        )
    if "proposed_approval_units" in report:
        (folder / "APPROVAL_UNITS.proposed.json").write_text(
            json.dumps(report["proposed_approval_units"], indent=2) + "\n"
        )
    (folder / "FLOW_COVERAGE.md").write_text("\n".join(lines) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--mount", action="append", default=[], metavar="ALIAS=DIR")
    p.add_argument("--values", action="store_true")
    p.add_argument(
        "--strict", action="store_true", help="compatibility flag; acceptance checks always apply"
    )
    p.add_argument("--approve", metavar="FINDING_ID")
    p.add_argument("--reviewer")
    args = p.parse_args()
    mounts = {k: Path(v).resolve(strict=True) for k, v in (m.split("=", 1) for m in args.mount)}
    root = args.repo.resolve(strict=True)
    args.out = prov.Records(root).path("coverage", override=args.out)
    report = reconcile(root, mounts, True)
    if args.approve:
        manual_review.approve(root, report, args.approve, args.reviewer or "")
        report = reconcile(root, mounts, True)
    save(report, args.out)
    print(json.dumps(report["counts"]))
    print(report["acceptance"]["status"], "—", args.out / "FLOW_COVERAGE.md")
    return int(report["acceptance"]["status"] == "blocked")


if __name__ == "__main__":
    sys.exit(main())
