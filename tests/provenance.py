"""Minimal raw-to-exhibit acceptance test, including independent stage queries."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "workflow_tools/provenance/scripts/provenance.py"
STAGES = ["raw","cleaned","processed","combined","estimated","exhibit"]


def exercise(repo):
    shutil.copytree(ROOT / "tests/fixtures/provenance", repo, dirs_exist_ok=True)
    subprocess.run(["git", "init", "-q", repo], check=True)
    raw = repo / "raw.csv"
    raw.write_text("id,answer\n1,yes\n2,yes\n3,yes\n4,no\n")
    (repo / "assignment.csv").write_text("id,arm\n1,A\n2,A\n3,B\n4,B\n")
    def build():
        subprocess.run([sys.executable, "pipeline.py"], cwd=repo, check=True)
    build()
    registry = repo / "PROVENANCE.json"
    original = json.loads(registry.read_text())
    def run(action,*args,error=None):
        p = subprocess.run([sys.executable, CLI, action, registry, *args], capture_output=True,text=True)
        if error:
            assert p.returncode and error in p.stderr + p.stdout, (p.stderr,p.stdout)
        else:
            assert p.returncode == 0, p.stderr
        return p.stdout
    def trace(*args):
        return json.loads(run("trace", *args))
    assert "0.5 -> 0.50" in run("validate","--values")
    assert {"responses","assignment","difference","table"} <= set(trace("--id","table-value","--direction","backward")["nodes"])
    assert {"table","figure"} <= set(trace("--id","responses")["nodes"])
    assert {"table","figure"} <= set(trace("--code","pipeline.py")["nodes"])
    # Independent expected node sets for the fork/join and each stage boundary.
    groups = [{k for k,v in original["nodes"].items() if v["stage"] == s} for s in STAGES]
    for i,stage in enumerate(STAGES):
        for direction in ["forward","backward"]:
            flag = "--from-" + stage
            expected = set.union(*(groups[i:] if direction == "forward" else groups[:i+1]))
            if direction == "backward" and i in [1,2]:
                expected.remove("assignment")
            result = trace(flag,"--direction",direction)
            assert set(result["nodes"]) == expected, (stage,direction)
            edges = set(map(tuple,result["edges"]))
            for k in expected:
                for p in original["nodes"][k]["inputs"]:
                    if p in expected:
                        assert ((p,k) if direction == "forward" else (k,p)) in edges
            dot = run("render",flag,"--direction",direction,"--only-stage")
            shown = {k for k in original["nodes"] if f'"{k}" [label=' in dot}
            assert shown == groups[i]
    run("render","--svg",repo/"full.svg")
    assert "<svg" in (repo/"full.svg").read_text()
    raw.write_text(raw.read_text().replace("2,yes","2,no"))
    build()
    assert run("validate","--values").count("0.0 -> 0.00") == 2
    def bad(mutator,error,values=False):
        data=copy.deepcopy(original)
        mutator(data["nodes"])
        registry.write_text(json.dumps(data))
        run("validate",*(["--values"] if values else []),error=error)
    raw.write_text(raw.read_text().replace("2,no","2,yes"))
    build()
    bad(lambda n:n["table"]["cells"][0].update(scale=100),"expected one displayed",True)
    bad(lambda n:n["scores"]["inputs"].append("clean"),"one producing step")
    bad(lambda n:n["process"].update(inputs=["absent"]),"unknown input")
    bad(lambda n:n["process"].update(inputs=["scores"]),"cycle")
    bad(lambda n:n["difference"].update(column="missing"),"result columns",True)
    bad(lambda n:n["assignment"].update(mount="external"),"Unverified external",True)
    bad(lambda n:n["table"]["cells"][0].update(key={"contrast":"absent"}),"missing result row",True)
    registry.write_text(json.dumps(original))
    result_file = repo / "results.csv"
    result_file.write_text(result_file.read_text() + "A-B,0.5\n")
    run("validate","--values",error="ambiguous result row")
    registry.write_text(json.dumps(original,indent=2)+"\n")
    registry.write_text(registry.read_text().replace('"schema_version": 1','"schema_version": 1, "schema_version": 1'))
    run("validate",error="Duplicate key")
    print("PASS: six stages in both directions; raw correction updated both exhibits; incorrect scale and invalid registers detected")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory))
