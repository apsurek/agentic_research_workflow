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
    answer["attestation"] = check("Gap")["researcher_attestations"]["retained"]
    reject("Gap",answer,ticket)
    reject("Gap",dict(answer,response="yes"),ticket,True)
    reject("Gap",dict(answer,attestation="approved"),ticket,True)
    reject("Gap",dict(answer,status="revision-required"),ticket,True)
    reject("Gap",dict(question,reviewer="Fixture"),ticket)
    answer["meaning"] = "Raw difference."
    reject("Gap",dict(status="supported",analysis=question["analysis"]),ticket)
    submission = root/"memory"/"synthetic.json"
    submission.write_text(json.dumps(answer))
    cli = [sys.executable, "-B", Path(sys.path[0])/"interpretations.py",
           "--workspace", root, "--target", "paper", "--trace", token,
           "--claim", "Gap", "--digest", ticket]
    refused = subprocess.run(cli+["--decision", submission], capture_output=True, text=True)
    assert refused.returncode and "cannot carry researcher fields" in refused.stderr
    result = json.loads(subprocess.check_output(cli+["--researcher-decision", submission]))
    assert result["complete"] and not read(Path(result["path"]))["scientific_approval_granted"]
    assert check("Gap")["history"][-1]["role"] == "researcher"
    for status in ("supported","unsupported","unresolved","ambiguous"):
        reject("Gap",dict(question,status=status) if status == "ambiguous" else
               dict(status=status,analysis=question["analysis"]),check("Gap")["digest"])
    assert check("Gap")["history"][-1]["decision"] == answer
    reject("Gap",answer,ticket,True)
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
        print("PASS CLI role separation, attestation, override protection, coverage, dispute, verbatim retrieval, stale digest, evidence, wording and tampering")
    else:
        raise AssertionError("Tampered history accepted")
