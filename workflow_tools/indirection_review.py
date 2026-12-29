"""Review exact indirect calls privately, independently of scientific approval."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import operations
from research_review import digest, read, save
from operations import require
import workspace


def eligible(f):
    return bool(f["operation"] and f["issue"] and (
        f["kind"] in {"indirect-call", "dynamic-import"}
        or (f["target"] is None and f["kind"] in {
            "direct-read", "direct-write", "import", "source", "read", "write"})))


def evidence(ws, spec, register, op, findings, inventory):
    selected, pending = {}, [op]
    units, inputs = {}, {}
    while pending:
        key = pending.pop()
        if key in selected:
            continue
        entry = selected[key] = spec["operations"][key]
        pending.extend(entry["depends_on"])
        for role, names in entry["components"].items():
            for name in names:
                if role == "input":
                    inputs[name] = inventory["sha256"][name]
                    require(inputs[name], "Missing input " + name)
                else:
                    selectors = spec["units"][name]
                    for path, keys in selectors.items():
                        require(all(k in inventory["fragments"].get(path, {}) for k in keys),
                                "Resolve missing source for " + name)
                    units[name] = dict(selectors=selectors, sha256=inventory["units"][name]["sha256"])
    calls = [{k:f[k] for k in ("file", "selector", "kind", "target", "producer", "issue")}
             for f in findings]
    return dict(version=1, workspace=str(ws.root), operation=op, calls=calls, operations=selected,
                units=units, inputs=inputs, register_sha256=digest(register),
                pipeline_sha256=inventory["pipeline_sha256"],
                profile_sha256=operations.fingerprint(ws.profiles["PROJECT.json"]))


def validate(record, packet):
    require(record["evidence"] == packet, "Different review evidence")
    for field in ("targets", "rationale", "reviewer", "reference", "timestamp"):
        require(isinstance(record[field], str) and record[field].strip(), "Missing " + field)
    token = digest(dict(evidence=packet, targets=record["targets"], rationale=record["rationale"]))
    require(record["reply"] == "APPROVE INDIRECT " + token, "Require exact review token")


def apply(ws, report, spec, register, packets):
    groups = {}
    for f in report["findings"]:
        if eligible(f):
            groups.setdefault(f["operation"], []).append(f)
    if not groups or not register or spec.get("version") != 2:
        return
    inventory = operations.inventory(ws, spec)
    for op, findings in groups.items():
        try:
            packet = evidence(ws, spec, register, op, findings, inventory)
        except (ValueError, KeyError) as exc:
            report["issues"].append(f"{op}: {exc}")
            continue
        key = digest(packet)
        if packets is not None:
            packets[op] = packet
        path = ws.record("validation", f"indirection/decisions/{key}.json")
        for f in findings:
            f["review_sha256"] = key
        if not path.exists():
            continue
        record = read(path)
        validate(record, packet)
        report.setdefault("indirection_decisions", {})[op] = record
        for f in findings:
            f["reviewed_issue"] = f["issue"]
            f["issue"] = None


def main():
    import static_dependencies
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    for field in ("operation", "targets", "rationale"):
        parser.add_argument("--" + field, required=True)
    parser.add_argument("--reviewer")
    parser.add_argument("--reference")
    channel = parser.add_mutually_exclusive_group()
    channel.add_argument("--reply")
    channel.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    packets = {}
    static_dependencies.audit(ws, packets=packets)
    require(args.operation in packets, "No eligible findings with registered evidence")
    require(args.targets.strip() and args.rationale.strip(), "Describe actual targets and rationale")
    packet = packets[args.operation]
    proposal = dict(evidence=packet, targets=args.targets, rationale=args.rationale)
    token = digest(proposal)
    preview = ws.record("validation", f"indirection/reviews/{token}.json")
    print(json.dumps(proposal, sort_keys=True, indent=2))
    print("Review SHA-256", token)
    if args.reply is None and not args.interactive:
        save(preview, proposal)
        return
    if args.interactive:
        require(sys.stdin.isatty() and sys.stdout.isatty(), "Interactive terminal required")
        save(preview, proposal)
        args.reference = "interactive terminal"
        args.reply = input("Type APPROVE INDIRECT followed by the digest or cancel: ")
    require(preview.exists() and read(preview) == proposal, "Preview the current evidence first")
    current = {}
    static_dependencies.audit(ws, packets=current)
    require(current.get(args.operation) == packet, "Review evidence changed")
    record = dict(**proposal, reply=args.reply, reviewer=args.reviewer, reference=args.reference,
                  timestamp=datetime.now(timezone.utc).isoformat())
    validate(record, packet)
    save(ws.record("validation", f"indirection/decisions/{digest(packet)}.json"), record)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
