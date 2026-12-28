"""Real two-step reruns and provisional output reports, using disposable evidence."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv) > 1 else source / "workflow_tools"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    ws = root / "project"
    repo = ws / "research"
    memory = ws / "memory"
    for name in ("memory", "wiki", "research"):
        subprocess.run(["git", "init", "-q", ws / name], check=True)
    for name in ("tex-build", "test_space", "workflow_tools"):
        (ws / name).mkdir()
    for name in ("PROJECT.md", "AGENTS.md", "WORKFLOW.md"):
        (ws / name).write_text("fixture")
    external = root / "external"
    external.mkdir()
    raw = external / "input.txt"
    raw.write_text("7")
    config = json.loads((source / "PROJECT.template.json").read_text())
    config["external"]["data"] = dict(path=str(external), access="input")
    write(ws / "PROJECT.json", config)
    dep = repo / "version.txt"
    dep.write_text("1")
    (repo / "mid.txt").write_text("7")
    (repo / "result.txt").write_text("7")
    artifacts = dict(raw=dict(role="raw", mount="data", path="input.txt"),
                     mid=dict(role="generated", path="mid.txt"),
                     result=dict(role="generated", path="result.txt"))
    ops, steps = {}, {}
    units = {"library": {"version.txt": ["file"]}}
    for op, stage, inp, out, expression in [
        ("clean", "10_process_raw", "raw", "mid",
         f"int(open({str(raw)!r}).read()) + int(int(open('version.txt').read()) > 2)"),
        ("table", "40_exhibits", "mid", "result", "int(open('mid.txt').read())")]:
        path = "code/" + stage + "/001_" + op + ".py"
        (repo / path).parent.mkdir(parents=True)
        (repo / path).write_text(f"open('{out}.txt','w').write(str({expression}))\n")
        units[op] = {path: ["statement"]}
        steps[op] = dict(script=path, inputs=[inp], outputs=[out], purpose=op,
                         command=[sys.executable, "-B", "{script}"], anchor="write")
        components = dict(input=["data:input.txt" if op == "clean" else "mid.txt"], implementation=[op])
        if op == "clean":
            components["dependency"] = ["library"]
        ops[op] = dict(description=op, components=components, outputs=[out+".txt"],
                       depends_on=[] if op == "clean" else ["clean"])
    write(memory/"inventory/PIPELINE.json", dict(schema_version=1, steps=steps,
          artifacts=artifacts, targets={"paper":["result"]}))
    write(memory/"inventory/operations/register.json", dict(version=2, units=units, operations=ops,
          outputs=["mid.txt","result.txt"], other={}, final_outputs=["result.txt"]))

    def run(tool, *args, expected=0):
        p = subprocess.run([sys.executable, "-B", tools/(tool+".py"), *args],
                           cwd=ws, text=True, capture_output=True)
        assert p.returncode == expected, (args, p.stderr, p.stdout[-900:])
        return p.stdout

    def status(expected):
        return json.loads(run("verification","status",expected=expected))

    assert not status(1)["verified"]
    group = ["--operation", "table"]
    template = json.loads(run("research_review","template",*group))
    notes = {k: dict.fromkeys(v,"Synthetic fixture") for k,v in template.items()}
    write(memory/"validation/reviews/test.json",notes)
    token = run("research_review","prepare",*group,"--notes","test.json").split("Review SHA-256 ")[1].strip()
    run("research_review","chat",token,"--reviewer","Fixture","--reply","APPROVE "+token,
        "--reference","synthetic")
    assert status(0)["verified"]
    script = repo / steps["clean"]["script"]
    initial = script.read_bytes()
    script.write_bytes(initial + b"# unassigned\n")
    assert status(1)["coverage"]["unclaimed_fragments"]
    script.write_bytes(initial.replace(b"write(", b"write( "))
    assert status(1)["final_review"]["result.txt"]["needs_review"]
    script.write_bytes(initial)
    dep.write_text("2")
    assert status(1)["pending"]["library"] == ["clean","table"]
    run("verification","retest")
    assert status(0)["units"]["library"] == "renewed by identical rerun"
    dep.write_text("bad")
    run("verification","retest",expected=1)
    assert (repo/"result.txt").read_text()=="7" and status(1)["pending"]
    dep.write_text("3")
    run("verification","retest",expected=1)
    assert (repo/"result.txt").read_text()=="8"
    assert "result.txt" in status(1)["changes"]["table"]
    dep.write_text("1")
    for name in ("mid.txt","result.txt"):
        (repo/name).write_text("7")
    raw.write_text("9")
    changed = status(1)
    assert "data:input.txt" in changed["changes"]["table"] and changed["units"]["clean"]=="approved"
    for mode in ("draft","work-in-progress","working-paper","fully-verified"):
        run("verification","report","--mode",mode,"--output","result.txt",expected=int(mode=="fully-verified"))
    reports = [json.loads(p.read_text()) for p in (memory/"validation/deliverables").glob("*.json")]
    assert len(reports)==4 and all(not r["verified"] and not r["circulation_authorized"] for r in reports)
    print("PASS dependency reruns, identical renewal, different bytes, external drift and provisional reports")
