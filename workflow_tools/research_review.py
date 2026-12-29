"""Prepare and record explicit operation reviews in private workspace memory."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import workspace
from operations import inventory, require, names

MEANING = ("For each listed decision item I find the implementation correct, the method "
           "appropriate given current knowledge, and the resulting outputs trustworthy.")
FIELDS = {"purpose", "implementation", "scientific_rationale", "checks_and_results", "limitations"}


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(obj):
    return sha256(encoded(obj)).hexdigest()


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=workspace.unique)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(encoded(value))
    try:
        os.link(stream.name, path)
    except FileExistsError:
        require(path.read_bytes() == encoded(value), "Existing record differs, refusing overwrite")
    finally:
        os.unlink(stream.name)


def packet(ws, requested, notes=None):
    register = ws.record("inventory", "operations/register.json")
    raw = register.read_bytes()
    spec = json.loads(raw, object_pairs_hook=workspace.unique)
    audit = inventory(ws, spec)
    ops = spec["operations"]
    selected = names(requested)
    require(selected and selected <= ops.keys(), "Select existing operations explicitly")
    pending = list(selected)
    while pending:
        deps = set(ops[pending.pop()]["depends_on"]) - selected
        pending.extend(deps)
        selected.update(deps)
    items = {}
    files = set()
    for op in sorted(selected):
        entry = ops[op]
        items["operation:" + op] = dict(operation=entry, decision="human")
        files.update(entry["outputs"])
        for role, members in entry["components"].items():
            if role == "input":
                files.update(members)
                continue
            for uid in members:
                unit = audit["units"][uid]
                fragments = {}
                for path, keys in spec["units"][uid].items():
                    files.add(path)
                    fragments[path] = {key: audit["fragments"].get(path, {}).get(key) for key in keys}
                auto = unit["declaration_auto_approved"]
                items["unit:" + uid] = dict(unit=unit, fragments=fragments,
                    decision="automatic declaration only" if auto else "human")
    if notes is None:
        return {key: dict.fromkeys(sorted(FIELDS), "") for key in items}
    require(isinstance(notes, dict) and notes.keys() == items.keys(),
            "Research review must cover exactly the presented items")
    for key, item in items.items():
        detail = notes[key]
        require(isinstance(detail, dict) and detail.keys() == FIELDS and
                all(isinstance(v, str) and v.strip() for v in detail.values()),
                f"Complete the research review for {key}")
        item["research_review"] = detail
    issues = audit["issues"]
    blockers = {}
    for kind in ("missing_files", "source_errors", "multiple_producers",
                 "undeclared_outputs", "unproduced_outputs", "source_pdf_conflicts", "unclassified"):
        affected = files.intersection(issues[kind])
        if affected:
            blockers[kind] = sorted(affected)
    for kind, scope in (("unclaimed_fragments", files), ("missing_edges", selected),
                        ("missing_selectors", {k[5:] for k in items if k.startswith("unit:")})):
        affected = [row for row in issues[kind] if row[0] in scope]
        if affected:
            blockers[kind] = sorted(affected)
    dead = selected.intersection(issues["unreachable_operations"])
    if dead:
        blockers["unreachable_operations"] = sorted(dead)
    from runtime_evidence import snapshots
    environments = snapshots(ws, selected)
    return dict(version=1, environments=environments, blockers=blockers, workspace=str(ws.root), requested=sorted(requested),
                register_sha256=sha256(raw).hexdigest(), pipeline_sha256=audit["pipeline_sha256"],
                profile_sha256=sha256(ws.profiles["PROJECT.json"].read_bytes()).hexdigest(),
                files={p: audit["sha256"].get(p) for p in sorted(files)}, items=items,
                decision_items=sorted(k for k, v in items.items() if v["decision"] == "human"),
                approval_meaning=MEANING, coverage_complete=audit["complete"],
                remaining_issues={k: len(v) for k, v in issues.items() if v})


def reviewed(ws, token):
    require(re.fullmatch("[0-9a-f]{64}", token), "Use the full review SHA-256")
    data = read(ws.record("validation", f"reviews/{token}.json"))
    require(digest(data) == token, "Review record changed")
    notes = {k: v["research_review"] for k, v in data["items"].items()}
    require(packet(ws, data["requested"], notes) == data, "Review stale, prepare and present again")
    return data


def display(data):
    print("Research review", data["workspace"])
    print("Requested operations", json.dumps(data["requested"]))
    for key, item in sorted(data["items"].items()):
        print("\n", json.dumps(key), "—", item["decision"])
        for field in ("purpose", "implementation", "scientific_rationale",
                      "checks_and_results", "limitations"):
            print(field.replace("_", " ").capitalize(), json.dumps(item["research_review"][field]))
        print(encoded({k:v for k,v in item.items() if k != "research_review"}).decode(), end="")
    print("Evidence and coverage")
    print(encoded({k:v for k,v in data.items() if k not in ("items", "approval_meaning")}).decode(), end="")
    print(data["approval_meaning"])
    print("Review SHA-256", digest(data))
    if not data["coverage_complete"]:
        print("Incomplete project coverage. This review covers only the listed items.")
    if data["blockers"]:
        print("Unresolved issues in this review block approval.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("template", "prepare", "show", "cli", "chat"):
        cmd = commands.add_parser(action)
        if action in ("template", "prepare"):
            cmd.add_argument("--operation", action="append", required=True)
            if action == "prepare":
                cmd.add_argument("--notes", required=True, help="filename under validation/reviews")
        else:
            cmd.add_argument("token")
        if action in ("cli", "chat"):
            cmd.add_argument("--reviewer", required=True)
        if action == "chat":
            cmd.add_argument("--reference", required=True)
            cmd.add_argument("--reply", required=True)
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    if args.action == "template":
        print(encoded(packet(ws, args.operation)).decode(), end="")
        return
    if args.action == "prepare":
        require(Path(args.notes).name == args.notes, "Specify a private review filename")
        data = packet(ws, args.operation, read(ws.record("validation", "reviews/" + args.notes)))
        save(ws.record("validation", f"reviews/{digest(data)}.json"), data)
        display(data)
        return
    data = reviewed(ws, args.token)
    display(data)
    if args.action == "show":
        return
    require(args.reviewer.strip(), "Reviewer required")
    if args.action == "cli":
        require(sys.stdin.isatty() and sys.stdout.isatty(), "Interactive terminal required")
        reply = input(f"Type APPROVE {args.token} or REJECT {args.token}, otherwise cancel: ")
        reference = "interactive terminal"
    else:
        reply = args.reply
        reference = args.reference.strip()
        require(reference, "Chat message reference required")
    require(reply in ("APPROVE " + args.token, "REJECT " + args.token),
            "No exact decision for this review")
    approved = reply.startswith("APPROVE ")
    require(not approved or not data["blockers"], "Unresolved issues block approval")
    reviewed(ws, args.token)
    record = dict(version=1, review=args.token, channel=args.action, reviewer=args.reviewer,
                  reply=reply, reference=reference, timestamp=datetime.now(timezone.utc).isoformat(),
                  decisions={key: dict(approved=approved, item_sha256=digest(data["items"][key]))
                             for key in data["decision_items"]})
    path = ws.record("validation", f"approvals/operations/{args.token}.json")
    save(path, record)
    print("Recorded", path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError) as exc:
        sys.exit(f"Review blocked: {exc}")
