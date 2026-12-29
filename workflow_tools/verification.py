"""Evaluate reviewed operations, rerun changed dependencies, report provisional outputs."""
import argparse
from datetime import datetime, timezone
from graphlib import TopologicalSorter
import json
import subprocess
from pathlib import Path
import sys

import workspace
from operations import inventory, fingerprint, require
from research_review import read, save, digest

MODES = ("draft", "work-in-progress", "working-paper", "fully-verified")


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
    profile = fingerprint(ws.profiles["PROJECT.json"])
    for op in order:
        key = "operation:" + op
        reasons[op] = why = []
        if key not in latest or not latest[key][1]:
            why.append("rejected" if key in latest else "unreviewed")
            continue
        _, _, packet, token = latest[key]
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
    proof = dict(register=spec, reviews=hashes, files=audit["sha256"],
                 pipeline=audit["pipeline_sha256"], profile=profile, dependencies=pending)
    comparison = ws.record("validation", f"comparisons/{digest(proof)}.json")
    renewed = False
    if pending and comparison.exists():
        record = read(comparison)
        renewed = record["proof"] == proof and record["identical"] is True
    for uid, consumers in pending.items():
        if renewed:
            states[uid] = "renewed by identical rerun"
        else:
            for op in consumers:
                reasons[op].append("retest required: " + uid)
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
    return dict(coverage=audit["issues"], units=states, operations=reasons, final_review=output_states,
                changes=changes, final_outputs={p: audit["producers"].get(p, []) for p in spec["final_outputs"]},
                verified=audit["complete"] and not any(reasons.values()),
                pending={} if renewed else pending, comparison=str(comparison) if pending else None), proof


def retest(ws):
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
        require({flow.art[i]["path"] for i in step["outputs"]} == set(entry["outputs"])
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
        execute(flow, selected, mounts, runs)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        failure = dict(proof=proof, identical=False, failure=str(exc),
                       timestamp=datetime.now(timezone.utc).isoformat())
        save(ws.record("validation", f"comparisons/{digest(failure)}.json"), failure)
        raise ValueError(f"Rerun failed, automatic renewal blocked: {exc}") from exc
    after, observed = evaluate(ws)
    checks = {k: read(workspace.below(runs, k + ".json")) for k in selected}
    identical = (proof == observed and not any(after["coverage"].values())
                 and all(r["status"] == "ok" and all(
                     proof["files"][flow.art[i]["path"]] == h for i, h in r["outputs"].items())
                         for r in checks.values()))
    record = dict(proof=proof, observed=observed["files"], receipts=checks, identical=identical)
    name = digest(proof) if identical else digest(record)
    save(ws.record("validation", f"comparisons/{name}.json"), record)
    return identical


def report_for(ws, mode, paths, traces=None):
    try:
        report, _ = evaluate(ws)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        report = dict(verified=False, error=str(exc), final_outputs={})
    outputs = {name: fingerprint(ws.source(name)) for name in paths}
    if any(not report["final_outputs"].get(name) for name in outputs):
        report["verified"] = False
        report["unregistered_deliverables"] = sorted(set(outputs) - report["final_outputs"].keys())
    import tex_dependencies
    report["dependency_traces"] = traces or {}
    report["dependency_issues"] = {}
    report["numerical_claims"] = {}
    report["interpretations"] = {}
    for target, definition in ws.config["tex"]["targets"].items():
        if definition["pdf"] not in outputs:
            continue
        token = report["dependency_traces"].get(target, "")
        try:
            findings = tex_dependencies.verify(ws, token, target, outputs[definition["pdf"]])
            from numerical_claims import audit
            numerical = audit(ws, target, token)
            report["numerical_claims"][target] = numerical
            if not numerical["complete"]:
                report["verified"] = False
        except (OSError, ValueError, KeyError, TypeError) as exc:
            findings = [str(exc)]
            report["numerical_claims"][target] = {"error":str(exc), "complete":False}
        try:
            from interpretations import review
            summary = review(ws, target, report["numerical_claims"][target])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            summary = {"error":str(exc), "complete":False}
        report["interpretations"][target] = summary
        if not summary["complete"]:
            report["verified"] = False
        if findings:
            report["dependency_issues"][target] = findings
            report["verified"] = False
    if mode == "fully-verified" and not report["verified"]:
        mode = "verification-blocked"
    report.update(mode=mode, deliverables=outputs, circulation_authorized=False,
                  generated=datetime.now(timezone.utc).isoformat())
    destination = ws.record("validation", f"deliverables/{digest(report)}.json")
    save(destination, report)
    print("Private verification report", destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("action", choices=("status", "retest", "report"))
    parser.add_argument("--mode", choices=MODES, default="draft")
    parser.add_argument("--output", action="append")
    parser.add_argument("--trace", action="append", default=[], metavar="TARGET=SHA256")
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    if args.action == "retest":
        matched = retest(ws)
        print("Byte-identical rerun" if matched else "Results changed, review required")
        return int(not matched)
    if args.action == "report":
        require(args.output, "Specify --output")
        report = report_for(ws, args.mode, args.output, workspace.unique(t.split("=", 1) for t in args.trace))
    else:
        report, _ = evaluate(ws)
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(not report["verified"] and (args.action == "status" or args.mode == "fully-verified"))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"Verification blocked: {error}")
