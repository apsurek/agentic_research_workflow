"""Exercise both decision channels using synthetic evidence in an isolated workspace."""
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tool = Path(sys.argv[1]) if len(sys.argv) > 1 else source / "workflow_tools/research_review.py"
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for d in ("memory", "research", "wiki"):
        subprocess.run(["git", "init", "-q", root / d], check=True)
    for d in ("workflow_tools", "tex-build", "test_space"):
        (root / d).mkdir()
    for f in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md"):
        (root / f).write_text("fixture")
    shutil.copyfile(source / "PROJECT.template.json", root / "PROJECT.json")
    repo = root / "research"
    for f in ("clean.py", "draw.py", "shared.py", "panel.csv", "plot.pdf"):
        (repo / f).write_text(f)
    (repo / "draw.py").write_text("import math\ndraw.py\n")
    units = {k: {k + ".py": ["statement"]} for k in ("clean", "draw", "shared")}
    units["math"] = {"draw.py": ["import:math"]}
    ops = dict(clean=dict(description="Clean", components=dict(implementation=["clean"],
               helper=["shared"]), outputs=["panel.csv"], depends_on=[]),
               draw=dict(description="Draw", components=dict(implementation=["draw"],
               helper=["shared"], dependency=["math"], input=["panel.csv"]),
               outputs=["plot.pdf"], depends_on=["clean"]))
    spec = dict(version=2, units=units, final_outputs=["plot.pdf"], operations=ops,
                outputs=["panel.csv", "plot.pdf"], other={})
    folder = root / "memory/inventory/operations"
    folder.mkdir(parents=True)
    (folder / "register.json").write_text(json.dumps(spec))
    reviews = root / "memory/validation/reviews"
    reviews.mkdir(parents=True)
    decisions = reviews.parent / "approvals/operations"
    cmd = [sys.executable, "-B", tool, "--workspace", root]

    def run(*args, error=None):
        p = subprocess.run([*cmd, *args], capture_output=True, text=True)
        assert (p.returncode and error in p.stderr) if error else not p.returncode, p
        return p.stdout

    group = ["--operation", "draw"]
    template = json.loads(run("template", *group))
    assert set(template) == {"operation:draw", "operation:clean", *("unit:"+k for k in units)}
    notes = {k: dict.fromkeys(v, "Synthetic evidence") for k,v in template.items()}

    def prepare(error=None):
        (reviews / "notes.json").write_text(json.dumps(notes))
        run("prepare", *group, "--notes", "notes.json", error=error)
        return max(reviews.glob("?" * 64 + ".json"), key=lambda p: p.stat().st_mtime_ns).stem if not error else None

    def chat(token, answer, error=None):
        run("chat", token, "--reviewer", "Fixture", "--reply", answer,
            "--reference", "synthetic message", error=error)

    helper = notes.pop("unit:shared")
    prepare("exactly")
    notes["unit:shared"] = helper
    token = prepare()
    chat(token, "yes", "exact decision")
    (repo / "shared.py").write_text("shared.py ")
    chat(token, "APPROVE " + token, "stale")
    assert not decisions.exists()
    (repo / "shared.py").write_text("shared.py")
    chat(token, "APPROVE " + token)
    decision = json.loads((decisions / (token + ".json")).read_text())
    assert set(decision["decisions"]) == template.keys() - {"unit:math"}
    assert all(x["approved"] for x in decision["decisions"].values())
    chat(token, "REJECT " + token, "refusing overwrite")
    notes["operation:draw"]["limitations"] = "Synthetic CLI test"
    token = prepare()
    run("cli", token, "--reviewer", "Fixture", error="terminal")
    master, slave = pty.openpty()
    try:
        with subprocess.Popen([*cmd, "cli", token, "--reviewer", "Fixture"],
                              stdin=slave, stdout=slave, stderr=slave) as proc:
            os.write(master, ("APPROVE " + token + "\n").encode())
            import select
            while proc.poll() is None:
                if select.select([master], [], [], 0.2)[0]:
                    os.read(master, 8192)
            assert proc.returncode == 0
    finally:
        os.close(master)
        os.close(slave)
    assert json.loads((decisions / (token + ".json")).read_text())["channel"] == "cli"
    (repo / "shared.py").write_text("shared.py\nx = 1")
    token = prepare()
    chat(token, "APPROVE " + token, "Unresolved")
    chat(token, "REJECT " + token)
    assert not any(x["approved"] for x in json.loads((decisions / (token + ".json")).read_text())["decisions"].values())
    print("PASS synthetic chat, interactive CLI, dependency closure, missing evidence, stale and blocked reviews")
