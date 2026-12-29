"""Independent approvals for a new function, its imported module and its object's producer."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workflow_tools/provenance/scripts"))
from approval_graph import evaluate, scaffold


def save(path, value):
    path.write_text(json.dumps(value))


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.environ["WORKFLOW_EXAMPLE_ROOT"] = str(root.resolve())
    source = "code/30_estimate/010_example.py"
    path = root / source
    path.parent.mkdir(parents=True)
    path.write_text(
        "import statistics\ndef make_object(data):\n    with open(data) as stream:\n        return [int(x) for x in stream]\n"
    )
    (root / "data.csv").write_text("1\n2\n")
    pipeline = dict(
        artifacts={
            "dataA": dict(path="data.csv", role="raw"),
            "answer": dict(path="answer.txt", role="generated"),
        },
        steps={
            "fit": dict(
                script=source, inputs=["dataA"], outputs=["answer"], command=["python3", "{script}"]
            )
        },
    )
    save(root / "PIPELINE.json", pipeline)
    producer, consumer = (source + "::" + f for f in ("make_object", "functionA"))
    ledger = {"version": 1, "approvals": {}}

    def register():
        spec = scaffold(root, pipeline)
        spec["units"][producer]["objects"]["data"] = "dataA"
        save(root / "APPROVAL_UNITS.json", spec)
        return spec

    def scan():
        result = dict(discovery_review=[], worklist=[])
        evaluate(root, {}, {}, result, set())
        return result

    def approve(report, subjects):
        for row in report["manual_review"]:
            if row["subject"] in subjects:
                ledger["approvals"][row["id"]] = dict(
                    finding=row["finding"],
                    time="fixture",
                    reviewer="synthetic reviewer",
                    reason="fixture",
                    contracts=[row.get("contract")],
                )
        save(root / "FLOW_APPROVALS.json", ledger)

    register()
    approve(scan(), {"dataA", "module:statistics", producer})
    path.write_text(
        path.read_text()
        + "def functionA(obj):\n    return statistics.mean(obj)\n"
        + "obj = make_object('data.csv')\nanswer = functionA(obj)\n"
    )
    spec = register()
    assert spec["units"][consumer]["objects"]["obj"] == producer + "/return"
    before = scan()
    assert before["approval_outputs"][consumer + "/return"]["pending_units"] == [consumer]
    approve(before, {consumer})
    assert scan()["approval_outputs"][consumer + "/return"]["trusted"]
    # Independently approve the consumer first in a second synthetic ledger.
    saved = ledger["approvals"].copy()
    ledger["approvals"].clear()
    approve(before, {consumer})
    out = scan()["approval_outputs"][consumer + "/return"]
    assert set(out["pending_units"]) == {"dataA", "module:statistics", producer}
    ledger["approvals"] = saved
    save(root / "FLOW_APPROVALS.json", ledger)
    (root / "data.csv").write_text("3\n")
    after = scan()
    assert after["approval_outputs"][consumer + "/return"]["pending_units"] == ["dataA"]
    assert not after["approval_outputs"][consumer + "/return"]["trusted"]
    assert next(i for i in after["manual_review"] if i["subject"] == consumer)["approval"]
    print(
        "PASS: new consumer alone needs approval; object inherits producer trust; changed data blocks output only"
    )
