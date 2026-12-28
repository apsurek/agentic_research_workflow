"""Disposable operation coverage and exact byte drift checks."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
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
    for f in ("clean.R", "render.py", "helper.py", "panel.csv", "fig.pdf", "README"):
        (repo / f).write_text(f)
    folder = root / "memory/inventory/operations"
    folder.mkdir(parents=True)
    ops = dict(clean=dict(description="Clean", components=dict(implementation=["clean.R"],
               helper=["helper.py"]), outputs=["panel.csv"], depends_on=[]),
               draw=dict(description="Draw", components=dict(implementation=["render.py"],
               helper=["helper.py"], input=["panel.csv"]), outputs=["fig.pdf"], depends_on=["clean"]))
    spec = dict(version=1, operations=ops, outputs=["panel.csv", "fig.pdf"], other={"README":"notes"})

    def run(action, expected=0):
        (folder / "register.json").write_text(json.dumps(spec))
        p = subprocess.run([sys.executable, "-B", source / "workflow_tools/operations.py", action],
                           cwd=root, capture_output=True, text=True)
        assert p.returncode == expected, p
        return json.loads(p.stdout) if p.stdout else p.stderr

    assert sorted(run("snapshot")["owners"]["helper.py"]) == ["clean", "draw"]
    assert run("check")["matches_snapshot"]
    (repo / "helper.py").write_text("helper.py ")
    assert run("check", 1)["changed_files"] == ["helper.py"]
    (repo / "extra.do").touch()
    (repo / "unlisted").touch()
    ops["clean"]["outputs"].append("fig.pdf")
    ops["draw"]["depends_on"].clear()
    issues = run("snapshot", 1)["issues"]
    assert issues["unassigned_code"] == ["extra.do"] and issues["unclassified"] == ["unlisted"]
    assert issues["multiple_producers"] == ["fig.pdf"] and issues["missing_edges"]
    ops["draw"]["depends_on"].append("clean")
    ops["clean"]["depends_on"].append("draw")
    assert "cycle" in run("scan", 1)
    ops["clean"]["depends_on"].clear()
    ops["draw"]["outputs"] = ["../escape"]
    assert "Unsafe" in run("scan", 1)
    assert "extra.do" not in (folder / "snapshot.json").read_text()
    print("PASS shared components, byte drift, coverage, producer conflicts, dependencies, traversal")
