"""Check lossless grouping and comparison without workspace mutation."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"workflow_tools"))
import integrated_review as view
from research_review import digest

gates = ["operations","outputs","datasets","code_use","static_dependencies",
         "environments","execution","paper/benchmarks","paper/numerical_claims",
         "paper/interpretations","paper/dependencies","future_check"]
finding = dict(file="model.py",operation="fit",issue="unknown",origin="new")
report = dict(mode="working-paper",verified=False,circulation_authorized=False,
    publication_readiness=dict(status="blocked",blockers=gates,review_sha256="first"),
    diagnostics=dict(next_actions={},researcher_questions=["paper/claim","paper/claim"],
        table_worklist=["a"],prose_worklist=[],operations_needing_review=["fit"]),
    code_use=dict(groups={"g":dict(file="model.py",operations=["fit"])},issues=[],
        retirement={},coverage={},counts={"branch":1}),
    static_dependencies=dict(sources={"model.py":"hash"},issues=[],findings=[
        finding,dict(finding,origin="legacy"),dict(finding,issue=None)]),
    datasets=dict(registered={},issues=[]),execution={},environments={},
    numerical_claims={"paper":{"counts":{"discrepancy":2}}},
    capabilities=dict(edition="base"),deliverables={"paper.pdf":"hash"},
    changes={"fit":{"raw":{}},"render":{"raw":{}}},pending={"dep":["fit","render"]})
before = deepcopy(report)
idx = view.index(report)
assert before == report
summary = idx["summary"]
assert sorted(k for group in summary["agent_tasks"] for k in group["blockers"]) == sorted(gates)
assert summary["researcher"] == dict(interpretations=["paper/claim"],scientific_approval_due=False)
assert summary["investigate_first"]["changed_evidence"] == {"raw":["fit","render"]}
assert summary["investigate_first"]["numerical_discrepancies"] == {"paper":2}
assert summary["investigate_first"]["new_dependency_files"] == ["model.py"]
assert summary["preparation"]["source_files"] == 1
assert idx["sources"]["model.py"]["dependencies"] == [0,1]
assert idx["sources"]["model.py"]["code_groups"] == ["g"]
report["integrated_review"] = idx
current = deepcopy(report)
current["publication_readiness"]["blockers"] = ["datasets","new"]
current["deliverables"]["paper.pdf"]="changed"
current["static_dependencies"]["findings"][0]["issue"]="different"
diff = view.compare(report,current)
assert diff["opened"] == ["new"] and diff["continuing"] == ["datasets"]
assert set(diff["cleared"]) == set(gates)-{"datasets"}
assert diff["changed_deliverables"] == ["paper.pdf"] and diff["changed_source_groups"] == ["model.py"]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/"prior.json"
    ws = SimpleNamespace(record=lambda *args:path)
    path.write_text(json.dumps(report))
    token = digest(report)
    assert view.load_previous(ws,token,["paper.pdf"]) == report
    for key,outputs in [("../foreign",["paper.pdf"]),(token,["other.pdf"]),(token,["paper.pdf"])]:
        if key==token and outputs==["paper.pdf"]:
            path.write_text(json.dumps(current))
        try:
            view.load_previous(ws,key,outputs)
        except ValueError:
            continue
        raise AssertionError("Invalid comparison accepted")
print("PASS complete blocker mapping, evidence links, deduplication, drift and invalid comparisons")
