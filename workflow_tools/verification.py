"""Evaluate reviewed operations, rerun changed dependencies, report provisional outputs."""
import argparse
from datetime import datetime, timezone
from graphlib import TopologicalSorter
import json
import subprocess
from pathlib import Path
import sys

import workspace
from operations import inventory, fingerprint, require, execution_bindings
from research_review import read, save, digest

MODES = ("draft", "work-in-progress", "working-paper", "fully-verified")


def capabilities():
    """Describe this release, never infer assurance from software on the host."""
    return dict(version=1, edition="base", execution="native", docker_required=False,
                scientific_verification="available", pro_available=False,
                optional={key: "not_enabled" for key in (
                    "container_execution", "operation_isolation", "network_isolation",
                    "runtime_observation", "runtime_reconciliation",
                    "transactional_publication", "independent_receipts")})


def history(ws):
    latest = {}
    folder = ws.record("validation", "approvals/operations")
    for path in sorted(folder.glob("*.json")):
        receipt = read(workspace.below(folder, path.name))
        token = path.stem
        packet = read(ws.record("validation", f"reviews/{token}.json"))
        approved = receipt["reply"] == "APPROVE " + token
        require(digest(packet) == token == receipt["review"] and
                packet["workspace"] == str(ws.root) and
                (approved or receipt["reply"] == "REJECT " + token) and
                (not approved or not packet["blockers"]) and
                set(packet["decision_items"]) == receipt["decisions"].keys(),
                f"Invalid review evidence {token}")
        stamp = datetime.fromisoformat(receipt["timestamp"])
        for key, decision in receipt["decisions"].items():
            require(decision["item_sha256"] == digest(packet["items"][key])
                    and decision["approved"] is approved, f"Inconsistent decision {key}")
            if key not in latest or stamp > latest[key][0]:
                latest[key] = stamp, approved, packet, token
    return latest


def members(entry):
    return {u for role, ids in entry["components"].items() if role != "input" for u in ids}


def evaluate(ws):
    spec = read(ws.record("inventory", "operations/register.json"))
    audit = inventory(ws, spec)
    ops = spec["operations"]
    latest = history(ws)
    graph = {k: v["depends_on"] for k, v in ops.items()}
    order = list(TopologicalSorter(graph).static_order())
    closure = {}
    for op in order:
        closure[op] = {op}.union(*(closure[parent] for parent in graph[op]))
    states, pending, reasons, changes, hashes = {}, {}, {}, {}, {}
    for uid, current in audit["units"].items():
        key = "unit:" + uid
        if current["declaration_auto_approved"]:
            states[uid] = "declaration only"
        elif key not in latest:
            states[uid] = "unreviewed"
        else:
            _, yes, packet, token = latest[key]
            prior = packet["items"][key]["unit"]
            if not yes:
                states[uid] = "rejected"
            elif (prior["sha256"] == current["sha256"] and
                  [p[:2] for p in prior["locations"]] == [p[:2] for p in current["locations"]]):
                states[uid] = "approved"
            else:
                states[uid] = "changed"
                consumers = {op for op in ops if any(uid in members(ops[x]) for x in closure[op])}
                roles = {role for x in current["operations"]
                         for role, ids in ops[x]["components"].items() if uid in ids}
                if consumers and roles == {"dependency"}:
                    pending[uid] = sorted(consumers)
    from runtime_evidence import snapshots, changes as environment_diff
    environments = snapshots(ws, ops)
    environment_states, environment_changes = {}, {}
    profile = fingerprint(ws.profiles["PROJECT.json"])
    for op in order:
        key = "operation:" + op
        reasons[op] = why = []
        if key not in latest or not latest[key][1]:
            why.append("rejected" if key in latest else "unreviewed")
            continue
        _, _, packet, token = latest[key]
        current = environments.get(op)
        previous_env = packet.get("environments", {}).get(op)
        if not current or "error" in current:
            environment_states[op] = (current or {}).get("error", "unregistered")
            if previous_env and "error" not in previous_env:
                why.append("environment unavailable")
        elif not previous_env or "error" in previous_env:
            environment_states[op] = "initial review required"
            why.append("review initial environment")
        elif current != previous_env:
            environment_states[op] = "retest required"
            environment_changes[op] = environment_diff(previous_env, current)
            pending["environment:" + op] = sorted(k for k in ops if op in closure[k])
        else:
            environment_states[op] = "reviewed"
        if packet["pipeline_sha256"] != audit["pipeline_sha256"] or packet["profile_sha256"] != profile:
            why.append("pipeline or profile changed")
        for parent in sorted(closure[op]):
            entry = ops[parent]
            previous = packet["items"].get("operation:" + parent, {}).get("operation")
            if previous != entry:
                why.append(f"operation changed: {parent}")
            for uid in members(entry):
                unit = audit["units"][uid]
                prior = packet["items"].get("unit:" + uid, {}).get("unit", {})
                if [p[:2] for p in prior.get("locations", [])] != [p[:2] for p in unit["locations"]]:
                    why.append(f"unit mapping changed: {uid}")
                if prior.get("sha256") != unit["sha256"] and uid not in pending:
                    why.append(f"changed unit: {uid}")
                if states[uid] not in ("approved", "declaration only") and uid not in pending:
                    why.append(f"{uid} {states[uid]}")
            for path in entry["components"].get("input", []) + entry["outputs"]:
                before, now = packet["files"].get(path), audit["sha256"].get(path)
                if not now or now != before:
                    changes.setdefault(op, {})[path] = dict(previous=before, current=now)
                    why.append(f"changed evidence: {path}")
        hashes[op] = token
        if set(ops[op]["outputs"]) & set(spec["final_outputs"]) and why:
            why.append("renew final output review")
    bindings = execution_bindings(spec, audit["units"], audit["pipeline_sha256"], profile)
    proof = dict(register=spec, environments=environments, reviews=hashes, files=audit["sha256"], execution=bindings,
                 pipeline=audit["pipeline_sha256"], profile=profile, dependencies=pending)
    comparison = ws.record("validation", f"comparisons/{digest(proof)}.json")
    renewed = False
    if pending and comparison.exists():
        record = read(comparison)
        renewed = record["proof"] == proof and record["identical"] is True
    for uid, consumers in pending.items():
        if renewed:
            if uid.startswith("environment:"):
                environment_states[uid.split(":", 1)[1]] = "renewed by identical rerun"
            else:
                states[uid] = "renewed by identical rerun"
        else:
            for op in consumers:
                reasons[op].append("retest required: " + uid)
    # Operation review is distinct from a current run. Keep the retest path
    # open while dependency comparison is pending, even for a first run.
    if proof["pipeline"] and (not pending or renewed) and audit["complete"]:
        runs = execution(ws, proof, spec["final_outputs"])
        for op, issue in runs["issues"].items():
            if op in reasons:
                reasons[op].append("execution: " + issue)
    for op in order:
        for parent in graph[op]:
            if reasons[parent]:
                reasons[op].append("blocked upstream: " + parent)
        reasons[op] = sorted(set(reasons[op]))
    output_states = {p: dict(producers=audit["producers"].get(p, []),
                     sha256=audit["sha256"].get(p),
                     needs_review=not audit["producers"].get(p) or any(
                         reasons[x] for x in audit["producers"].get(p, [])))
                     for p in spec["final_outputs"]}
    return dict(environment_states=environment_states, environment_changes=environment_changes,
                coverage=audit["issues"], units=states, operations=reasons, final_review=output_states,
                changes=changes, final_outputs={p: audit["producers"].get(p, []) for p in spec["final_outputs"]},
                verified=audit["complete"] and not any(reasons.values()),
                pending={} if renewed else pending, comparison=str(comparison) if pending else None), proof


def retest(ws, *, researcher=False):
    report, proof = evaluate(ws)
    affected = set().union(*report["pending"].values())
    require(affected, "No pending dependency comparison")
    require(not any(report["coverage"].values()), "Reconcile coverage before automatic renewal")
    for op in affected:
        require(not any(not reason.startswith(("retest required:", "blocked upstream:"))
                        for reason in report["operations"][op]), f"Other changes require review: {op}")
    sys.path.insert(0, str(Path(__file__).parent / "pipeline/scripts"))
    from pipeline import Pipeline, execute
    flow = Pipeline(ws.research)
    mounts = {alias: path for alias, (path, _) in ws.mounts.items()}
    selected = []
    for op in affected:
        entry = proof["register"]["operations"][op]
        require(op in flow.steps and entry["outputs"], f"No executable step for {op}")
        step = flow.steps[op]
        require(flow.output_names(step) == set(entry["outputs"])
                and any(step["script"] in proof["register"]["units"][u]
                        for u in entry["components"]["implementation"]), "Step and operation differ")
        selected.extend(flow.select(None, op, False))
    selected = sorted(set(selected), key=lambda k: flow.steps[k]["script"])
    for op in selected:
        require(op in report["operations"] and (op in affected or not report["operations"][op]),
                f"Unapproved prerequisite: {op}")
        step = flow.steps[op]
        entry = proof["register"]["operations"][op]
        inputs = {(a["mount"] + ":" if "mount" in a else "") + a["path"]
                  for a in (flow.art[i] for i in step["inputs"])}
        require(inputs == set(entry["components"].get("input", []))
                and flow.parents[op] <= set(entry["depends_on"]), f"Input mismatch: {op}")
    runs = ws.record("validation", "runs")
    try:
        execute(flow, selected, mounts, runs, researcher=researcher)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        failure = dict(proof=proof, identical=False, failure=str(exc),
                       timestamp=datetime.now(timezone.utc).isoformat())
        save(ws.record("validation", f"comparisons/{digest(failure)}.json"), failure)
        raise ValueError(f"Rerun failed, automatic renewal blocked: {exc}") from exc
    after, observed = evaluate(ws)
    checks = {k: read(workspace.below(runs, k + ".json")) for k in selected}
    identical = proof == observed and not any(after["coverage"].values()) and all(
        r["status"] == "ok" and r.get("execution_sha256") == proof["execution"][k]
        and r.get("environment") == proof["environments"].get(k)
        and all(proof["files"][workspace.artifact_name(flow.art[i])] == h for i, h in r["outputs"].items())
        for k, r in checks.items()
    )
    record = dict(proof=proof, observed=observed["files"], receipts=checks, identical=identical)
    name = digest(proof) if identical else digest(record)
    save(ws.record("validation", f"comparisons/{name}.json"), record)
    return identical


ERRORS = (ValueError, OSError, KeyError, TypeError, AttributeError, ImportError, IndexError)


def execution(ws, proof, outputs):
    """Check saved runs without executing research code."""
    operations = proof["register"]["operations"]
    steps, issues = {}, {}
    from build_profiles import output_keys
    pdfs = set(output_keys(ws.config).values()).intersection(outputs)
    if proof["pipeline"]:
        sys.path.insert(0, str(Path(__file__).parent / "pipeline/scripts"))
        from pipeline import Pipeline
        flow = Pipeline(ws.research)
        mounts = {k:v[0] for k,v in ws.mounts.items()}
        for name, step in flow.steps.items():
            try:
                op = operations[name]
                inputs = {(a["mount"] + ":" if "mount" in a else "") + a["path"]
                          for a in (flow.art[k] for k in step["inputs"])}
                require(inputs == set(op["components"].get("input", []))
                        and flow.parents[name] <= set(op["depends_on"])
                        and any(step["script"] in proof["register"]["units"][u]
                                for u in op["components"]["implementation"])
                        and set(op["outputs"]) == flow.output_names(step),
                        "Pipeline differs from reviewed operation")
                receipt = read(ws.record("validation", f"runs/{name}.json"))
                require(receipt.get("environment") == proof["environments"].get(name),
                        "Environment drift, rerun required")
                require(receipt.get("execution_sha256") == proof["execution"][name],
                        "Missing or stale implementation evidence, rerun the step")
                require(not flow.external_step(name) or receipt.get("researcher_production") is True,
                        "Missing researcher production record")
                require(receipt["step"] == name and receipt["status"] == "ok"
                        and receipt["command"] == flow.command(name)
                        and receipt["cwd"] == str(ws.source(step.get("cwd", ".")))
                        and receipt["script_sha256"] == fingerprint(ws.source(step["script"])),
                        "Changed or failed run")
                for field in ("inputs", "outputs"):
                    require(receipt[field] == {k:fingerprint(flow.path(k, mounts)) for k in step[field]},
                            f"Changed {field}")
                steps[name] = digest(receipt)
            except ERRORS as exc:
                issues[name] = str(exc)
    for name, op in operations.items():
        if name not in steps and not (op["outputs"] and set(op["outputs"]) <= pdfs):
            issues.setdefault(name, "No matching execution receipt")
    return dict(receipts=steps, issues=issues, complete=not issues)


def benchmarks(ws, target):
    """Require an explicit exhibit inventory and compare current keyed exports."""
    scope = read(ws.record("validation", "publication/benchmarks.json"))["targets"][target]
    candidates = scope["candidates"]
    require(isinstance(candidates, dict) and scope["review"].strip(), "Explain benchmark coverage")
    register = ws.record("provenance", "references/EXHIBIT_REFERENCES.json")
    registered = read(register).get(target, {}) if register.exists() else {}
    require(set(registered) == set(candidates), "Reconcile candidate labels with private register")
    checks = {}
    for label, name in candidates.items():
        path = ws.external(name) if ":" in name else ws.source(name)
        before = fingerprint(path)
        canonical, = [line.split(": ", 1)[1] for line in ws.profiles["AGENTS.md"].read_text().splitlines()
                      if line.startswith("Canonical human checkout: ")]
        proc = subprocess.run([sys.executable, "-B", Path(__file__).parent/"provenance/scripts/benchmark.py",
                               "--workspace", ws.root, "--canonical", canonical, "--target", target,
                               "--label", label, "--candidate", path], text=True, capture_output=True)
        require(proc.returncode == 0, proc.stderr.strip() or "Benchmark failed")
        packet = json.loads(proc.stdout)
        require(fingerprint(path) == before, "Benchmark candidate changed during comparison")
        checks[label] = dict(candidate=before, reference=packet["benchmark_sha256"],
                             revision=packet["revision"])
    return dict(scope=scope, comparisons=checks, complete=True)


def readiness(ws, report, proof, mode, decision):
    import datasets
    import code_use
    report["code_use"] = code_use.audit(ws)
    import static_dependencies
    report["static_dependencies"] = static_dependencies.audit(ws, proof.get("register"))
    report["datasets"] = datasets.audit(ws, proof.get("register"))
    checks = {"code_use": report["code_use"]["complete"],
              "static_dependencies": report["static_dependencies"]["complete"],
              "datasets": report["datasets"]["complete"],
              "operations": report["verified"], "outputs": bool(report["deliverables"])
              and not report.get("unregistered_deliverables")}
    try:
        runs = execution(ws, proof, report["deliverables"])
    except ERRORS as exc:
        runs = dict(complete=False, error=str(exc))
    report["environments"] = proof.get("environments", {})
    checks["environments"] = bool(runs.get("receipts")) and all(
        report.get("environment_states", {}).get(key) in ("reviewed", "renewed by identical rerun")
        for key in runs.get("receipts", {}))
    report["execution"] = runs
    checks["execution"] = runs["complete"]
    report["benchmarks"] = {}
    for target in report["numerical_claims"]:
        try:
            result = benchmarks(ws, target)
        except ERRORS as exc:
            result = dict(complete=False, error=str(exc))
        report["benchmarks"][target] = result
        checks[f"{target}/benchmarks"] = result["complete"]
        checks[f"{target}/dependencies"] = target not in report["dependency_issues"]
        for field in ("numerical_claims", "interpretations"):
            checks[f"{target}/{field}"] = report[field][target]["complete"]
    report["table_review_items"] = {
        target:{name:unit["review_sha256"] for name,unit in
                audit.get("table_review", {}).get("units", {}).items()}
        for target,audit in report["numerical_claims"].items()}
    report["prose_review_items"] = {
        target:{name:unit["review_sha256"] for name,unit in
                audit.get("prose_review", {}).get("units", {}).items()}
        for target,audit in report["numerical_claims"].items()}
    report["operation_evidence"] = digest(proof)
    report["checks"] = checks
    report["operations_verified"] = report.pop("verified")
    token = digest(report)
    packet = ws.record("validation", f"publication/reviews/{token}.json")
    blockers = [key for key, ok in checks.items() if not ok]
    path = ws.record("validation", f"publication/decisions/{token}.json")
    reply = "APPROVE SCIENCE " + token
    if decision is not None:
        require(not blockers and mode == "fully-verified", "Resolve verification blockers first")
        require(packet.exists() and read(packet) == report, "Inspect the current report first")
        require(decision["reply"] == reply and decision["reviewer"].strip()
                and decision["reference"].strip(), "Require exact scientific approval and attribution")
        save(path, dict(decision, review=token, date=datetime.now(timezone.utc).isoformat()))
    if not blockers:
        save(packet, report)
    approved = False
    if not blockers and path.exists():
        try:
            item = read(path)
            require(item["review"] == token and item["reply"] == reply
                    and item["reviewer"].strip() and item["reference"].strip(), "Invalid decision")
            approved = True
        except ERRORS:
            blockers.append("invalid scientific decision")
    status = "blocked" if blockers else "verified" if approved else "awaiting-researcher"
    report.update(verified=approved, publication_readiness=dict(status=status, blockers=blockers,
                  review_sha256=token, scientific_approval=approved, decision=str(path) if approved else None))


def diagnostics(report):
    """Count review items separately from the work needed to prepare them."""
    targets, questions, work, prose_work = {}, [], [], []
    for target, audit in report["numerical_claims"].items():
        summary = audit.get("table_review", {})
        items = summary.get("units", {})
        interpretation = report["interpretations"][target]
        linked, linked_prose = {}, {}
        prose = audit.get("prose_review", {}).get("units", {})
        open_prose = [k for k,v in prose.items() if not v["complete"]]
        prose_work.extend(f"{target}/{k}" for k in open_prose)
        if "path" in interpretation:
            for key, row in read(Path(interpretation["path"]))["claims"].items():
                if row["status"] in {"ambiguous","disputed","dubious","unattested"}:
                    questions.append(f"{target}/{key}")
                for link in row.get("snapshot", {}).get("numerical", {}).values():
                    for claim in (link.get("candidate") or {}).get("prose", {}):
                        linked_prose.setdefault(claim, {})[key] = row["status"]
                    for table in (link.get("candidate") or {}).get("tables", {}):
                        linked.setdefault(table, {})[key] = row["status"]
        pending = [k for k,v in items.items() if not v["complete"]]
        work.extend(f"{target}/{key}" for key in pending)
        targets[target] = dict(numerical_candidates=audit.get("candidates"),
            table_candidates=summary.get("table_candidates"), outside_tables=summary.get("outside_tables"),
            table_units=len(items) if summary else None, tables_needing_investigation=pending,
            prose_units=len(prose) if "prose_review" in audit else None,
            prose_needing_investigation=open_prose, prose_interpretations=linked_prose,
            related_interpretations=linked, uncovered_sources=interpretation.get("uncovered", []))
    ready = report["publication_readiness"]
    actions = {"code_use":"Review unused code and branch findings and retire approved obsolete code",
               "environments":"Register, review or retest the affected operation environments",
               "static_dependencies":"Inspect unresolved source dependencies by operation and selector",
               "datasets":"Resolve the dataset registration issues in this report",
               "operations":"Assign unclaimed code and resolve operation reviews",
               "outputs":"Register final producers and PDF targets",
               "execution":"Reconcile pipeline steps and rerun missing or stale receipts",
               "dependencies":"Resolve missing, ambiguous or changed build inputs",
               "benchmarks":"Reconcile exhibit labels and compare current exports",
               "numerical_claims":"Investigate table exceptions and remaining numerical candidates",
               "interpretations":"Review uncovered sources and reassess unresolved claims"}
    operations = [op for op, reasons in report.get("operations", {}).items()
                  if "unreviewed" in reasons or "renew final output review" in reasons]
    return dict(targets=targets, table_worklist=work, prose_worklist=prose_work, researcher_questions=questions,
                operations_needing_review=operations,
                scientific_decisions_due=int(ready["status"] == "awaiting-researcher"),
                next_actions={key:actions.get(key.split("/")[-1],"Inspect decision evidence")
                              for key in ready["blockers"]})


def report_for(ws, mode, paths, traces=None, decision=None, previous=None):
    proof = {}
    try:
        report, proof = evaluate(ws)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        report = dict(verified=False, error=str(exc), final_outputs={})
    outputs = {name: fingerprint(ws.external(name, write=True) if ":" in name else ws.source(name)) for name in paths}
    from build_profiles import output_keys
    keys = output_keys(ws.config)
    targets = set(keys.values())
    missing = [name for name in outputs if not report["final_outputs"].get(name)
               or (name.lower().endswith(".pdf") and name not in targets)]
    if missing:
        report["unregistered_deliverables"] = sorted(missing)
    import tex_dependencies
    report["dependency_traces"] = traces or {}
    report["dependency_issues"] = {}
    report["numerical_claims"] = {}
    report["interpretations"] = {}
    for target, definition in ws.config["tex"]["targets"].items():
        if keys[target] not in outputs:
            continue
        token = report["dependency_traces"].get(target, "")
        try:
            findings = tex_dependencies.verify(ws, token, target, outputs[keys[target]])
            from numerical_claims import audit
            numerical = audit(ws, target, token)
            report["numerical_claims"][target] = numerical
        except ERRORS as exc:
            findings = [str(exc)]
            report["numerical_claims"][target] = {"error":str(exc), "complete":False}
        try:
            from interpretations import review
            summary = review(ws, target, report["numerical_claims"][target])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            summary = {"error":str(exc), "complete":False}
        report["interpretations"][target] = summary
        if findings:
            report["dependency_issues"][target] = findings
    report["deliverables"] = outputs
    readiness(ws, report, proof, mode, decision)
    # Release metadata is separate from the evidence the researcher approved.
    report["capabilities"] = capabilities()
    report["diagnostics"] = diagnostics(report)
    if mode == "fully-verified" and not report["verified"]:
        mode = "verification-blocked"
    report.update(mode=mode, deliverables=outputs, circulation_authorized=False,
                  generated=datetime.now(timezone.utc).isoformat())
    # This view is derived only after all scientific checks and decisions.
    import integrated_review
    report["integrated_review"] = integrated_review.index(report)
    if previous is not None:
        report["integrated_review"]["summary"]["comparison"] = integrated_review.compare(previous, report)
    destination = ws.record("validation", f"deliverables/{digest(report)}.json")
    save(destination, report)
    print("Private verification report", destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--researcher-production", action="store_true")
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("action", choices=("status", "retest", "report", "capabilities"))
    parser.add_argument("--mode", choices=MODES, default="draft")
    parser.add_argument("--output", action="append")
    parser.add_argument("--trace", action="append", default=[], metavar="TARGET=SHA256")
    parser.add_argument("--summary", action="store_true", help="Print a compact review and retain full evidence")
    parser.add_argument("--since", metavar="REPORT_SHA256", help="Compare with a prior private deliverable report")
    parser.add_argument("--scientific-reply")
    parser.add_argument("--reviewer")
    parser.add_argument("--reference")
    args = parser.parse_args()
    require(args.action == "report" or not (args.summary or args.since is not None),
            "Use --summary and --since with report")
    decision = None
    if any(x is not None for x in (args.scientific_reply, args.reviewer, args.reference)):
        require(args.action == "report" and args.mode == "fully-verified" and args.reviewer
                and args.reference and args.scientific_reply, "Incomplete scientific decision")
        decision = dict(reply=args.scientific_reply, reviewer=args.reviewer, reference=args.reference)
    if args.action == "capabilities":
        print(json.dumps(capabilities(), sort_keys=True, indent=2))
        return 0
    ws = workspace.Workspace.open(args.workspace)
    if args.action == "retest":
        matched = retest(ws, researcher=args.researcher_production)
        print("Byte-identical rerun" if matched else "Results changed, review required")
        return int(not matched)
    if args.action == "report":
        require(args.output, "Specify --output")
        import integrated_review
        previous = integrated_review.load_previous(ws, args.since, args.output) if args.since is not None else None
        report = report_for(ws, args.mode, args.output, workspace.unique(t.split("=", 1) for t in args.trace),
                            decision, previous)
        if args.summary:
            report = dict(report["integrated_review"]["summary"], report_sha256=digest(report))
    else:
        report, _ = evaluate(ws)
        report["capabilities"] = capabilities()
    print(json.dumps(report, sort_keys=not args.summary, indent=2))
    return int(not report["verified"] and (args.action == "status" or args.mode == "fully-verified"))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"Verification blocked: {error}")
