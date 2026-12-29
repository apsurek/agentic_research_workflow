"""A change to argument construction reopens only the exhibit's drawing function."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workflow_tools/provenance/scripts"))
from approval_graph import evaluate, scaffold

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.environ["WORKFLOW_EXAMPLE_ROOT"] = str(root.resolve())
    script = "code/40_exhibits/010_plot.py"
    path = root / script
    path.parent.mkdir(parents=True)
    path.write_text("""import statistics
def interval(values):
    return statistics.mean(values)
def draw(rows):
    first = interval([r > 1 for r in rows])
    second = interval([r < 3 for r in rows])
    return first, second
draw([1, 2, 3])
""")
    (root / "data.csv").write_text("1\n2\n3\n")
    pipe = {
        "steps": {
            "plot": {
                "command": ["python3", "{script}"],
                "script": script,
                "inputs": ["data"],
                "outputs": ["figure"],
            }
        },
        "artifacts": {
            "data": {"path": "data.csv", "role": "raw"},
            "figure": {"path": "figure.txt", "role": "generated"},
        },
    }
    (root / "PIPELINE.json").write_text(json.dumps(pipe))
    spec = scaffold(root, pipe)
    draw, helper = [script + "::" + n for n in ("draw", "interval")]
    spec["units"][draw]["objects"]["rows"] = "data"
    assert spec["units"][helper]["objects"]["values"] == "caller:expression"
    (root / "APPROVAL_UNITS.json").write_text(json.dumps(spec))

    def scan():
        r = {"worklist": [], "discovery_review": []}
        evaluate(root, {}, {}, r, set(), check_files=False)
        return r

    first = scan()
    approvals = {
        u["id"]: dict(
            finding=u["finding"],
            time="fixture",
            reason="test",
            reviewer="fixture",
            contracts=[u.get("contract")],
        )
        for u in first["manual_review"]
    }
    (root / "FLOW_APPROVALS.json").write_text(json.dumps({"version": 1, "approvals": approvals}))
    assert scan()["approval_outputs"]["figure"]["dependencies_approved"]
    path.write_text(path.read_text().replace("r > 1", "r >= 1"))
    after = scan()
    assert [u["subject"] for u in after["manual_review"] if not u["approval"]] == [draw]
    assert after["approval_outputs"]["figure"]["pending_units"] == [draw]
    assert after["approval_outputs"][helper + "/return"]["pending_units"] == [draw]
    assert len(after["caller_expressions"]) == 2
    assert all(s["pending_units"] == [draw] for s in after["caller_expressions"])
    path.write_text(
        path.read_text().replace("interval([r < 3 for r in rows])", "interval(unknown(rows))")
    )
    assert scaffold(root, pipe)["units"][helper]["objects"]["values"] == "?"
    assert not scan()["approval_outputs"]["figure"]["dependencies_approved"]
    path.write_text("def read_rows(raw=False): return raw\nread_rows(raw=True)\nread_rows()\n")
    assert scaffold(root, pipe)["units"][script + "::read_rows"]["objects"]["raw"] == [
        "literal:false", "literal:true"]
print("PASS: two caller-owned calls, one changed approval, unknown expression blocked")
