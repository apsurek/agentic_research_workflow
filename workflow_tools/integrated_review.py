"""Derive a review queue from existing checks without making approval decisions."""
from collections import Counter, defaultdict
import re

from operations import require
from research_review import digest, read


def source_groups(report):
    """Link each open occurrence to its original detail, once per source."""
    files = defaultdict(lambda: dict(dependencies=[], code_groups=[], retirements=[],
                                     new_dependencies=0, operations=set()))
    static = report["static_dependencies"]
    for index, finding in enumerate(static["findings"]):
        if finding["issue"]:
            row = files[finding["file"]]
            row["dependencies"].append(index)
            row["new_dependencies"] += int(finding["origin"] == "new")
            if finding["operation"]:
                row["operations"].add(finding["operation"])
    code = report["code_use"]
    for key, group in code["groups"].items():
        if "decision" not in group or key in code.get("retirement", {}):
            row = files[group["file"]]
            row["operations"].update(group["operations"])
            row["code_groups"].append(key)
            if key in code.get("retirement", {}):
                row["retirements"].append(key)
    for name, row in files.items():
        row["operations"] = sorted(row["operations"])
        row["source_sha256"] = static["sources"].get(name)
    return dict(sorted(files.items()))


def workstreams(blockers, diagnostics):
    """Each gate belongs to one task, even if later stages depend on it."""
    actions = {
        "registration": "Register operations, dataset schemas and output producers",
        "sources": "Investigate source files, preserve justified uses and review retirement",
        "execution": "Check environments and receipts before authorized reruns",
        "decision": "Inspect the scientific approval record",
    }
    assigned = {"operations":"registration", "outputs":"registration", "datasets":"registration",
                "static_dependencies":"sources", "code_use":"sources",
                "execution":"execution", "environments":"execution",
                "invalid scientific decision":"decision"}
    groups = defaultdict(list)
    for gate in blockers:
        key = assigned.get(gate)
        if key is None:
            target, sep, field = gate.rpartition("/")
            if sep and field in {"dependencies","benchmarks","numerical_claims","interpretations"}:
                key = "deliverable/" + target
                actions[key] = f"Reconcile {target} build inputs, benchmarks, numbers and claims"
            else:
                key = "other/" + gate
                actions[key] = diagnostics["next_actions"].get(gate, "Inspect the original check")
        groups[key].append(gate)
    return [dict(id=k, action=action, blockers=sorted(groups[k]))
            for k, action in actions.items() if k in groups]


def index(report):
    diag = report["diagnostics"]
    ready = report["publication_readiness"]
    files = source_groups(report)
    code = report["code_use"]
    static = report["static_dependencies"]
    affected = defaultdict(list)
    for operation, changes in report.get("changes", {}).items():
        for path in changes:
            affected[path].append(operation)
    discrepancies = {k:v["counts"]["discrepancy"] for k,v in report["numerical_claims"].items()
                     if v.get("counts", {}).get("discrepancy")}
    pending = report.get("pending", {})
    retest = sorted({op for consumers in pending.values() for op in consumers})
    questions = sorted(set(diag["researcher_questions"]))
    rejected = sorted(k for k,v in report.get("operations", {}).items() if "rejected" in v)
    attention = dict(changed_evidence={k:sorted(v) for k,v in affected.items()},
                     numerical_discrepancies=discrepancies, rejected_operations=rejected,
                     new_dependency_files=[n for n,v in files.items() if v["new_dependencies"]],
                     retest_candidates=retest)
    human = dict(interpretations=questions, scientific_approval_due=ready["status"]=="awaiting-researcher")
    if human["scientific_approval_due"]:
        human["review_sha256"] = ready["review_sha256"]
    tasks = workstreams(ready["blockers"], diag)
    if any(attention.values()):
        first = "Investigate changed evidence, discrepancies and affected operations before review."
    elif questions:
        first = "Present the disputed interpretations with prior arguments and evidence."
    elif tasks:
        first = tasks[0]["action"]
    elif human["scientific_approval_due"]:
        first = "Present the complete scientific approval packet for the listed digest."
    else:
        first = "Scientific approval recorded. Circulation requires separate authorization."
    summary = dict(mode=report["mode"], publication_status=ready["status"], verified=report["verified"],
                   deliverables=sorted(report["deliverables"]), first_action=first,
                   circulation_authorized=report["circulation_authorized"],
                   researcher=human, investigate_first=attention, agent_tasks=tasks,
                   preparation=dict(operation_reviews=sorted(set(diag["operations_needing_review"])),
                       source_files=len(files), retirement_groups=len(code.get("retirement", {})),
                       table_groups=len(diag["table_worklist"]), prose_groups=len(diag["prose_worklist"]),
                       schema_reviews=report["datasets"].get("schema_review", [])),
                   evidence=dict(code_observations=sum(code.get("counts",{}).values()),
                       coverage_scopes=dict(Counter(v["scope"] for v in code["coverage"].values())),
                       dependency_occurrences=len(static["findings"]),
                       unresolved_by_origin=static.get("unresolved_by_origin",{}),
                       missing_datasets=report["datasets"].get("missing", []),
                       registration_issues=sorted(set(static["issues"]+code["issues"]+report["datasets"]["issues"])),
                       registered_datasets=len(report["datasets"]["registered"]),
                       environment_changes=report.get("environment_changes", {}),
                       execution_receipts=len(report["execution"].get("receipts", {})),
                       edition=report["capabilities"]["edition"]))
    return dict(version=1, summary=summary, sources=files)


def load_previous(ws, token, outputs):
    require(re.fullmatch("[0-9a-f]{64}", token), "Expected a private report SHA-256")
    previous = read(ws.record("validation", f"deliverables/{token}.json"))
    require(digest(previous) == token, "Prior report contents changed")
    require(set(previous["deliverables"]) == set(outputs), "Compare the same deliverable set")
    require(previous.get("integrated_review", {}).get("version") == 1,
            "Select a report with an integrated review")
    return previous


def compare(previous, current):
    def delta(a,b):
        return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
    def files(r):
        result = {}
        for name, item in r["integrated_review"]["sources"].items():
            details = [r["static_dependencies"]["findings"][i] for i in item["dependencies"]]
            result[name] = digest(dict(source=item["source_sha256"], details=details,
                                       groups=item["code_groups"], retirements=item["retirements"]))
        return result
    a, b = (set(r["publication_readiness"]["blockers"]) for r in (previous,current))
    return dict(prior_report=digest(previous), opened=sorted(b-a), cleared=sorted(a-b),
                continuing=sorted(a & b), changed_source_groups=delta(files(previous),files(current)),
                changed_deliverables=delta(previous["deliverables"],current["deliverables"]),
                changed_environments=delta(previous["environments"],current["environments"]),
                changed_evidence=previous["publication_readiness"]["review_sha256"] !=
                                 current["publication_readiness"]["review_sha256"])
