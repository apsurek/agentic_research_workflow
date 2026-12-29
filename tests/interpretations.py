"""Exercise private interpretation decisions and stale records."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
sys.path.insert(0, sys.argv[1] if len(sys.argv)>1 else str(source/"workflow_tools"))
import workspace
from research_review import read
from operations import fingerprint
from tex_dependencies import record
from numerical_claims import audit, discover

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name in ("memory","research","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for name in ("tex-build","test_space","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    cfg = read(source/"PROJECT.template.json")
    cfg["tex"]["targets"] = {"paper":dict(source="paper.tex", pdf="paper.pdf")}
    (root/"PROJECT.json").write_text(json.dumps(cfg))
    ws = workspace.Workspace.open(root)
    paper = ws.source("paper.tex")
    from interpretations import review
    wording = "The groups differ in measured outcomes."
    paper.write_text(wording)
    table = ws.source("results.csv")
    table.write_text("group,value\nA,5\nB,3\n")
    token = record(ws, "paper", paper)
    numbers = audit(ws, "paper", token)
    claim = dict(source="paper.tex", wording=wording, evidence=["results.csv"], numerical=[])
    config = dict(claims={"Gap":claim}, coverage={})
    def register():
        ws.record("validation","claims/interpretations.json").write_text(
            json.dumps(dict(version=1, targets=dict(paper=config))))
    def check(*args):
        return review(ws,"paper",numbers,*args)
    def reject(*args):
        try:
            check(*args)
        except ValueError:
            return
        raise AssertionError("unexpected acceptance")
    register()
    assert not check()["complete"]
    config["coverage"]["paper.tex"] = dict(sha256=fingerprint(paper), claims=["Gap"],
        review="Reviewed the sole sentence against the two group means.")
    register()
    question = dict(status="ambiguous", analysis="The table records unequal group means.",
                    objection="The comparison could suggest a causal effect.",
                    alternative="The observed difference could reflect group selection.")
    assert not check("Gap",question,check("Gap")["digest"])["complete"]
    answer = dict(status="retained", reviewer="Fixture", reference="synthetic-1",
                  meaning="I mean only the raw difference between means.",
                  support="  Five exceeds three in the observed sample.\n",
                  response="I draw no causal conclusion about assignment.")
    ticket = check("Gap")["digest"]
    reject("Gap",dict(answer,response="yes"),ticket)
    reject("Gap",dict(status="supported",analysis=question["analysis"]),ticket)
    assert check("Gap",answer,ticket)["complete"]
    assert check("Gap")["history"][-1]["decision"] == answer
    reject("Gap",answer,ticket)
    table.write_text("group,value\nA,2\nB,3\n")
    assert check("Gap")["status"] == "stale" and not check()["complete"]
    reject("Gap",question,check("Gap")["digest"])
    config["claims"] = {"Other":claim}
    register()
    assert check("Other")["related"][-1]["decision"] == answer and check()["missing"] == ["Gap"]
    paper.write_text("Now the groups are similar.")
    token = record(ws, "paper", paper)
    numbers = audit(ws, "paper", token)
    assert check("Other")["status"] == "stale"
    next(ws.record("validation","claims/Gap").glob("event-*.json")).write_text("{}")
    try:
        check()
    except (ValueError, KeyError):
        print("PASS coverage, dispute, verbatim retrieval, stale digest, evidence, wording and tampering")
    else:
        raise AssertionError("Tampered history accepted")
