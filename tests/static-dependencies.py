"""Run against source or installed tools without executing fixture scripts."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

tools = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "workflow_tools"
sys.path.insert(0, str(tools.resolve()))
import static_dependencies as scan

for statement, expected in [
    ("import subprocess as sp; sp.run([])", True),
    ("from subprocess import run as launch; launch([])", True),
    ("import subprocess as sp; sp.call([])", True),
    ("model.run([])", False),
]:
    assert any(e[2] == "dynamic-code" for e in scan.python_events(statement.encode())) == expected

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    repo = root/"research"
    agent = root/"AGENTS.md"
    ws = SimpleNamespace(research=repo, profiles={"AGENTS.md":agent})
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()
    repo.mkdir()
    git("init", "-q")
    py = repo/"clean.py"
    r = repo/"model.R"
    book = repo/"paper.ipynb"
    py.write_text("""from pandas import read_csv as fetch
import helper
df = fetch(data_path('raw', mounts))
df.to_csv(data_path('panel', mounts, producer='clean'))
raise RuntimeError('must never be executed')
""")
    (repo/"helper.py").write_text("pass\n")
    (repo/"helpers.R").write_text('stop("never execute")\n')
    r.write_text("""x <- 1
source("helpers.R")
library(fixest)
df <- read.csv(data_path("panel"))
""")
    def notebook(body):
        book.write_text(json.dumps(dict(cells=[dict(id="a",cell_type="markdown",source="open('ignore')"),
            dict(id="b",cell_type="code",source=body)])))
    notebook("import csv\nopen(data_path('panel', mounts))")
    reg = repo/"data-register.json"
    reg.write_text(json.dumps(dict(version=1, datasets={
        "raw":dict(root="raw",path="raw.csv"),
        "panel":dict(root="research",path="panel.csv",producer="clean")},
        packages={"clean":["pandas"],"model":["fixest"]})))
    units = {"p":{"clean.py":["import:pandas","import:helper","binding:df","statement"]},
             "h":{"helper.py":["statement"]}, "r":{"model.R":["statement","statement#2","binding:df"]},
             "hr":{"helpers.R":["statement"]}, "n":{"paper.ipynb":["cell:b"]}}
    ops = {"clean":dict(components=dict(implementation=["p","h"],input=["raw:raw.csv"]),
                        outputs=["panel.csv"],depends_on=[]),
           "model":dict(components=dict(implementation=["r","hr","n"],input=["panel.csv"]),
                        outputs=[],depends_on=["clean"])}
    spec = dict(operations=ops,units=units)
    def audit():
        return scan.audit(ws,spec)
    agent.write_text("no baseline")
    result = audit()
    assert result["complete"] and len(result["findings"]) == 9, result
    original = py.read_text()
    raw = "data_path('raw', mounts)"
    for suffix in ("", ", '/tmp/hidden.csv'", ", 'extra.csv'", ", *segments"):
        py.write_text(original.replace(raw, f"Path({raw}{suffix})"))
        result = audit()
        assert result["complete"] == (not suffix), result
    py.write_text(original)
    ops["model"]["components"]["input"] = []
    assert sum(f["issue"]=="missing operation edge" for f in audit()["findings"]) == 2
    ops["model"]["components"]["input"] = ["panel.csv"]
    ops["clean"]["components"]["implementation"].remove("h")
    assert "unregistered local module" in {f["issue"] for f in audit()["findings"]}
    ops["clean"]["components"]["implementation"].append("h")
    py.write_text(py.read_text().replace("producer='clean'", "producer='other'"))
    assert any(f["issue"]=="wrong or missing producer" for f in audit()["findings"])
    py.write_text("open('old.csv')\n")
    git("add",".")
    git("-c","user.name=Fixture","-c","user.email=test@example.invalid","commit","-qm","baseline")
    agent.write_text("Research main: "+git("rev-parse","HEAD")+"\n")
    py.write_text("# moved\nopen('old.csv')\nopen('old.csv')\nopen(os.environ['ROOT'],'w')\n")
    r.write_text('source("absent.R")\nwrite.csv(df, file.path(root,"x"))\n')
    notebook("%conda install package\nopen('secret.csv')")
    result = audit()
    events = result["findings"]
    assert [e["origin"] for e in events if e["target"]=="old.csv"] == ["legacy","new"]
    assert sum(e["kind"]=="direct-write" for e in events)==2
    assert any(e["issue"]=="unregistered script" for e in events)
    assert any(e["kind"]=="environment-change" for e in events)
    assert all(e["issue"] for e in events)
    notebook("df.iloc[]")
    assert any(e["kind"]=="unparsed-cell" for e in audit()["findings"])
    print("PASS Python, R, notebooks, source and package binding, missing edges, producer, dynamic access and Git changes")

    py.write_text("""def transform(x):
    return x + 1
def load(reader, path):
    return reader(path)
fetch = pd.read_csv
getattr(pd, method)(path)
readers[format](path)
importlib.import_module(module)
def load_path(path):
    return pd.read_csv(path)
""")
    r.write_text('get(reader)(path)\nread_data <- read.csv\ndo.call(fun, args)\n')
    notebook("handlers[key](path)")
    (repo/"model.do").write_text('use "panel.dta"')
    result = audit()
    hits = result["findings"]
    assert not result["complete"] and not result["issues"], result
    assert not any(e["selector"] == "definition:transform" for e in hits)
    assert {"callback parameter", "computed callable", "reflective lookup",
            "reassigned dependency function", "computed R dispatch"} <= {
                e["target"] for e in hits if e["kind"] == "indirect-call"}
    assert any(e["selector"] == "definition:load_path" and "wrapper" in e["issue"] for e in hits)
    assert any(e["kind"] == "unsupported-source" and e["file"] == "model.do" for e in hits)
    assert any(e["kind"] == "dynamic-import" for e in hits)
    assert any(e["kind"] == "indirect-call" and e["selector"] == "cell:b" for e in hits)
    print("PASS indirect Python, notebook and R dispatch, wrappers and unsupported code")

    doc = repo/"notes.Rmd"
    doc.write_text("Prose\n```{r}\ndo.call(rbind, results)\n```\n```{r}\nget(reader)(path)\n```\n")
    units["r"]["notes.Rmd"] = ["chunk","chunk#2"]
    findings = [f for f in audit()["findings"] if f["file"] == "notes.Rmd"]
    assert any(f["kind"] == "fixed-dispatch" and not f["issue"] and f["line"] == 3 for f in findings)
    assert any(f["kind"] == "indirect-call" and f["issue"] and f["selector"] == "chunk#2" for f in findings)
    print("PASS fixed target visible without false blocker, computed R Markdown target flagged")

    def signatures(body):
        return list(map(scan.identity, scan.r_events(body)))
    assert signatures(b"f <- function(x) read.csv(x)") == signatures(b"f <- function(x,y) read.csv(x)")
    assert signatures(b"f <- function(x) read.csv(x)") != signatures(b"f <- function(x) read.csv(y)")
    print("PASS R call comparison ignores unrelated signature edits")
