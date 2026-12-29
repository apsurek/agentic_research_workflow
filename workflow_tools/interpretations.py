"""Review traced claims against private evidence and prior written arguments."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

import workspace
from numerical_claims import audit
from operations import fingerprint, require
from research_review import digest, read, save

CONTESTED = {"ambiguous", "disputed", "dubious"}


def written(value):
    return (isinstance(value, str) and bool(re.search(r"\w", value))
            and value.strip().casefold().rstrip(".!") not in {"yes", "no", "approved", "ok"})


HUMAN = {"retained", "revision-required"}


def attestation(status, ticket):
    return (f"I attest that these are my own words and I judge the reasoning "
            f"sufficient for my decision {status} on review {ticket}.")


def validate_human(decision, ticket):
    require(decision["status"] in HUMAN, "Expected a researcher disposition")
    require(set(decision) == {"status", "reviewer", "reference", "meaning", "support",
                              "response", "attestation"}, "Incomplete researcher record")
    for field in ("reviewer", "reference", "meaning", "support", "response"):
        require(written(decision[field]), f"Missing written {field}")
    require(decision["attestation"] == attestation(decision["status"], ticket),
            "Expected the researcher's exact attestation for this review")


def histories(ws):
    records = {}
    for path in sorted(ws.record("validation", "claims").glob("*/event-*.json")):
        event = read(ws.record("validation", f"claims/{path.parent.name}/{path.name}"))
        key = event["id"]
        chain = records.setdefault(key, [])
        require(path.parent.name == key and path.name == filename(len(chain), event)
                and event["previous"] == (digest(chain[-1]) if chain else None),
                f"Broken claim history at {path}")
        chain.append(event)
    return records


def filename(index, event):
    return f"event-{index:08d}-{digest(event)}.json"


def locate(ws, name):
    return ws.external(name) if ":" in name else ws.source(name)


def snapshot(ws, target, sources, numbers, claim):
    name, wording = claim["source"], claim["wording"]
    require(name in sources and wording.strip(), "Expected traced source and exact wording")
    raw = locate(ws, name).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sources[name], "Source changed during review")
    text = raw.decode()
    require(text.count(wording) == 1, "Missing or ambiguous wording, quote more context")
    evidence = {}
    require(isinstance(claim["evidence"], list) and isinstance(claim["numerical"], list),
            "Expected evidence and numerical lists")
    for path in claim["evidence"]:
        try:
            evidence[path] = fingerprint(locate(ws, path))
        except FileNotFoundError:
            evidence[path] = None
    links = {cid:dict(candidate=numbers["candidates"].get(cid),
                      mapping=numbers["mappings"].get(cid)) for cid in claim["numerical"]}
    return dict(target=target, source=name, source_sha256=sources[name],
                line=text[:text.index(wording)].count("\n")+1, wording=wording,
                wording_sha256=hashlib.sha256(wording.encode()).hexdigest(),
                evidence=evidence, numerical=links)


def state(current, chain):
    if not chain:
        return "unresolved"
    if chain[-1]["snapshot"] != current:
        return "stale"
    event = chain[-1]
    if event["decision"]["status"] in HUMAN:
        if event.get("role") != "researcher":
            return "unattested"
        validate_human(event["decision"], event["review"])
    return event["decision"]["status"]


def blocked(current):
    return (not (current["evidence"] or current["numerical"])
            or None in current["evidence"].values()
            or any((link["candidate"] or {}).get("status") != "matched"
                   for link in current["numerical"].values()))


def record(ws, packet, decision, researcher=False):
    current, chain = packet["snapshot"], packet["history"]
    status = decision["status"]
    previous = state(current, chain)
    if researcher:
        require(previous in CONTESTED | {"unattested"}, "First record a current objection")
        validate_human(decision, digest(packet))
    else:
        require(previous not in HUMAN | {"unattested"},
                "Preserve the current researcher disposition")
        fields = {"status", "analysis"}
        if status in CONTESTED:
            fields.update({"objection", "alternative", "new_question"})
        require(set(decision) <= fields, "Agent assessments cannot carry researcher fields")
        require(status in CONTESTED | {"supported", "unresolved", "unsupported"},
                "Unknown assessment")
        require(written(decision["analysis"]), "Explain the evidence assessment")
        if status == "supported":
            require(not blocked(current), "Missing or unmatched evidence")
            require(not any(e["decision"]["status"] in CONTESTED for e in chain + packet["related"]
                            if e["id"] == packet["id"] or e["snapshot"]["wording"] == current["wording"]),
                    "Reassess prior objection with researcher")
        if status in CONTESTED:
            for field in ("objection", "alternative"):
                require(written(decision.get(field)), f"Explain {field}")
            if packet["related"] or chain:
                require(written(decision.get("new_question")), "Explain what remains open")
    event = dict(role="researcher" if researcher else "agent", id=packet["id"], snapshot=current, decision=decision,
                 previous=digest(chain[-1]) if chain else None, review=digest(packet),
                 date=datetime.now(timezone.utc).isoformat())
    save(ws.record("validation", f"claims/{packet['id']}/{filename(len(chain), event)}"), event)


def review(ws, target, numerical, selected=None, decision=None, expected=None, researcher=False):
    numbers = read(Path(numerical["path"]))
    sources = numerical["sources"]
    registry = ws.record("validation", "claims/interpretations.json")
    spec = read(registry) if registry.exists() else {"version":1, "targets":{}}
    require(spec["version"] == 1, "Expected interpretations register version 1")
    config = spec["targets"].get(target, {})
    claims = config.get("claims", {})
    history = histories(ws)
    rows = {}
    for key, claim in claims.items():
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,95}", key), "Invalid claim ID")
        chain = history.get(key, [])
        require(not chain or chain[-1]["snapshot"]["target"] == target, "ID reused across targets")
        try:
            current = snapshot(ws, target, sources, numbers, claim)
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
            rows[key] = dict(status="stale", error=str(exc), history=chain)
            if selected == key:
                return rows[key]
            continue
        if selected == key:
            related = [e for other, events in history.items() if other != key for e in events
                       if e["snapshot"]["wording"] == current["wording"]
                       or e["snapshot"]["evidence"].keys() & current["evidence"].keys()
                       or e["snapshot"]["numerical"].keys() & current["numerical"].keys()]
            packet = dict(id=key, snapshot=current, history=chain, related=related,
                          status=state(current, chain), blocked=blocked(current))
            if decision is not None:
                require(expected == digest(packet), "Review changed, inspect again")
                record(ws, packet, decision, researcher)
                return review(ws, target, numerical)
            ticket = digest(packet)
            options = {}
            if packet["status"] in CONTESTED | {"unattested"}:
                options = {k:attestation(k, ticket) for k in sorted(HUMAN)}
            return dict(packet, digest=ticket, researcher_attestations=options)
        rows[key] = dict(snapshot=current, role=chain[-1].get("role") if chain else None,
                         status=state(current, chain), blocked=blocked(current),
                         latest=digest(chain[-1]) if chain else None)
    require(selected is None, "Unknown claim")
    missing = sorted(k for k, events in history.items()
                     if events[-1]["snapshot"]["target"] == target and k not in claims)
    coverage = config.get("coverage", {})
    uncovered = []
    for name, sha in sources.items():
        item = coverage.get(name, {})
        ids = sorted(k for k, c in claims.items() if c["source"] == name)
        if (item.get("sha256") != sha or item.get("claims") != ids
                or not written(item.get("review"))):
            uncovered.append(name)
    counts = dict(Counter(r["status"] for r in rows.values()))
    complete = bool(sources) and not (missing or uncovered) and all(
        r["status"] in {"supported","retained"} and not r["blocked"] for r in rows.values())
    result = dict(target=target, trace=numbers["trace"], sources=sources, coverage=coverage,
                  claims=rows, scientific_approval_granted=False, missing=missing, uncovered=uncovered, counts=counts, complete=complete)
    path = ws.record("validation", f"claims/interpretations/{digest(result)}.json")
    save(path, result)
    return dict(path=str(path), counts=counts, missing=missing, uncovered=uncovered, complete=complete)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--target", required=True)
    parser.add_argument("--trace", required=True)
    parser.add_argument("--claim")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--decision", type=Path, help="Agent assessment only")
    actions.add_argument("--researcher-decision", type=Path, help="Explicit researcher attestation")
    parser.add_argument("--digest")
    args = parser.parse_args()
    try:
        ws = workspace.Workspace.open(args.workspace)
        path = args.decision or args.researcher_decision
        require(not path or args.claim, "Select a claim for decision")
        result = review(ws, args.target, audit(ws, args.target, args.trace), args.claim,
                        read(path) if path else None, args.digest, bool(args.researcher_decision))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if "error" in result:
            sys.exit(1)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        sys.exit(f"Interpretation review blocked: {exc}")
