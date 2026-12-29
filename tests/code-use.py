"""Check scoped code-use review with only disposable sources and private records."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tools = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"workflow_tools"
sys.path.insert(0, str(tools.resolve()))
from code_use import scan
from operations import fingerprint

def kinds(name, source):
    records = []
    scan(Path(name),source.encode(),lambda line,kind,label,*cell: records.append((kind,label)))
    return [r for r in records if r[0]!="call-site"]

book = json.dumps(dict(cells=[dict(cell_type="code",id="a",source="import math\nx = 2"),
                              dict(cell_type="code",id="b",source="print(math.sqrt(x))")]))
assert not kinds("analysis.ipynb",book)
assert ("unused-binding","obsolete") in kinds("example.R","obsolete <- 1\n")
assert ("unused-field","inc_sq") in kinds("example.Rmd","```{r}\ndf$inc_sq <- 2\n```")
assert ("unit-test","test_age") in kinds("test_data.py","def test_age():\n    assert ok")
assert ("unreachable","after Return") in kinds("f.py","def f():\n    return 1\n    print(2)")
assert ("overwritten","x") in kinds("f.py","x=1\nx=2\nprint(x)")
assert ("unused-import","math") in kinds("f.py","import math")
print("PASS Python, R, R Markdown, tests, overwrites and cross-cell use")

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name in ("research","memory","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for d in ("workflow_tools","test_space","tex-build"):
        (root/d).mkdir()
    for f in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/f).write_text("fixture")
    shutil.copyfile(Path(__file__).resolve().parents[1]/"PROJECT.template.json",root/"PROJECT.json")
    repo = root/"research"
    code = repo/"clean.py"
    code.write_text("df['income_sq'] = x*x\nif bad:\n    raise ValueError()\nif good:\n    save()\nelse:\n    skip()\n")
    schema = dict(producer="clean",fields={"income_sq":dict(use="planned_use",consumer="model")})
    (repo/"data-register.json").write_text(json.dumps(dict(version=1,datasets={"panel":schema})))
    memory = root/"memory"
    reg = memory/"inventory/operations/register.json"
    reg.parent.mkdir(parents=True)
    reg.write_text(json.dumps(dict(operations={"clean":{"components":{"implementation":["core"]}}},
                                   units={"core":{"clean.py":["statement"]}})))
    base = memory/"validation/code-use"
    def run(*args,rc=0):
        p = subprocess.run([sys.executable,tools/"code_use.py","--workspace",root,*args],
                           text=True,capture_output=True)
        assert p.returncode==rc,(p.stderr,p.stdout[-400:])
        return p.stdout
    def audit():
        return json.loads(run())
    def decide(retire=False):
        key,group = next(iter(audit()["groups"].items()))
        args = ["--group",key]
        items = json.loads(run(*args))
        for item in items:
            kind = item["finding"]["kind"]
            if kind=="unused-field":
                assert item["finding"]["schema_context"]["panel"]["consumer"]=="model"
                item.update(role="planned-use",consumer="model")
            elif kind=="validation":
                item.update(role="validation",invariant="guard against invalid data")
            else:
                item.update(role="retire" if retire else "conditional")
            item.update(reason="Exercised during review",evidence="synthetic case 1")
        notes = base/"notes/review.json"
        notes.parent.mkdir(parents=True,exist_ok=True)
        notes.write_text(json.dumps(items))
        args += ["--notes","review.json"]
        token = run(*args).split()[-1]
        args += ["--reviewer","Fixture","--reference","synthetic","--reply"]
        run(*args,"APPROVE",rc=1)
        run(*args,"APPROVE USE "+token)
    assert audit()["counts"] == {"unused-field":1,"validation":1,"branch":1}
    assert len(json.loads(run("--summary"))["outstanding"]) == 1
    run("--strict",rc=1)
    decide()
    assert json.loads(run("--strict"))["complete"]
    sha = fingerprint(code)
    trace = base/"coverage"/(sha+".json")
    trace.parent.mkdir(parents=True)
    data = dict(scope="production",source_sha256=sha,file="clean.py",reference="test run",
                executed_lines=[1,2,4,5,7],missing_lines=[3],
                executed_branches=[[4,5],[4,7]],missing_branches=[[2,3]])
    trace.write_text(json.dumps(data))
    r = audit()
    assert len(r["accounted"])==1 and r["counts"]["unexecuted-line"]==1
    assert r["counts"]["unexecuted-branch"]==1 and not r["complete"]
    trace.write_text(json.dumps(dict(data,missing_lines=[1])))
    assert audit()["issues"]
    trace.write_text(json.dumps(dict(data,scope="test")))
    assert not audit()["accounted"]
    decide(True)
    assert audit()["retirement"] and not audit()["complete"] and fingerprint(code)==sha
    code.write_text(code.read_text()+"# changed\n")
    assert audit()["unresolved"] and not audit()["retirement"]
    assert len(list((base/"decisions").glob("*.json"))) == 2
    (repo/"helper.R").write_text("helper <- function(x) x")
    (repo/"driver.R").write_text("# helper(x)\nhelper(2)")
    findings = [f for g in audit()["groups"].values() for f in g["findings"]
                if f["kind"] == "possible-external-use"]
    assert len(findings) == 1 and len(findings[0]["callers"]) == 1
    assert findings[0]["callers"][0]["line"] == 2
    print("PASS cross-file call sites ignore comments")
    print("PASS schema context, evidence invalidation, defensive review, retirement and no deletion")
