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
    (repo / "helper.py").write_bytes(b"import math\nRATE = 1\ndef one():\n    return RATE\ndef two():\n    return 2\n")
    units = {"helper.py": {"helper.py": ["definition:one", "binding:RATE"]},
             "imports": {"helper.py": ["import:math"]}, "second": {"helper.py": ["definition:two"]},
             "clean.R": {"clean.R": ["statement"]}, "render.py": {"render.py": ["statement"]}}
    ops["draw"]["components"]["helper"].extend(["imports", "second"])
    spec = dict(version=2, units=units, final_outputs=["fig.pdf"], operations=ops, outputs=["panel.csv", "fig.pdf"], other={"README":"notes"})

    def run(action, expected=0):
        (folder / "register.json").write_text(json.dumps(spec))
        p = subprocess.run([sys.executable, "-B", source / "workflow_tools/operations.py", action],
                           cwd=root, capture_output=True, text=True)
        assert p.returncode == expected, p
        return json.loads(p.stdout) if p.stdout else p.stderr

    assert sorted(run("snapshot")["owners"]["helper.py"]) == ["clean", "draw"]
    assert run("check")["matches_snapshot"]
    assert run("check")["units"]["imports"]["declaration_auto_approved"]
    spec["final_outputs"] = ["panel.csv"]
    assert run("scan", 1)["issues"]["unreachable_operations"] == ["draw"]
    spec["final_outputs"] = ["fig.pdf"]
    # A registered deliverable must have one producer and be a final output.
    profile = root/"PROJECT.json"
    original_profile = profile.read_bytes()
    config = json.loads(original_profile)
    config["tex"]["targets"]["paper"] = dict(source="paper.tex",pdf="paper.pdf")
    (repo/"paper.tex").write_text(r"\documentclass{article}\begin{document}Paper\end{document}")
    with tempfile.TemporaryDirectory() as output:
        delivery = Path(output).resolve()
        for name, destination in (("paper.pdf",repo),("delivery:paper.pdf",delivery)):
            if destination == delivery:
                config["external"]["delivery"] = dict(path=str(delivery),access="output")
                config["tex"]["portable"] = dict(version=1,profiles={},bindings={"paper":dict(pdf_root="delivery")})
            profile.write_text(json.dumps(config))
            issues = run("scan",1)["issues"]
            for field in ("missing_files","undeclared_outputs","unproduced_outputs","missing_final_outputs"):
                assert issues[field] == [name], (field,issues)
            pdf = destination/"paper.pdf"
            pdf.write_bytes(b"fixture")
            assert run("scan",1)["issues"]["unproduced_outputs"] == [name]
            spec["outputs"].append(name)
            ops["draw"]["outputs"].append(name)
            assert run("scan",1)["issues"]["missing_final_outputs"] == [name]
            spec["final_outputs"].append(name)
            assert run("scan")["complete"]
            ops["clean"]["outputs"].append(name)
            assert run("scan",1)["issues"]["multiple_producers"] == [name]
            ops["clean"]["outputs"].pop()
            ops["draw"]["outputs"].pop()
            spec["outputs"].pop()
            spec["final_outputs"].pop()
            pdf.unlink()
    (repo/"paper.tex").unlink()
    profile.write_bytes(original_profile)
    assert run("check")["matches_snapshot"]
    print("PASS registered local and external PDFs require one producer and final-output coverage")
    helper = repo / "helper.py"
    initial = helper.read_bytes()
    helper.write_bytes(initial.replace(b"return RATE", b"return RATE "))
    drift = run("check", 1)
    assert drift["changed_files"] == ["helper.py"]
    assert drift["unit_changes"]["modified"] == ["helper.py"]
    helper.write_bytes(initial.replace(b"return RATE", b"# note\n    return RATE"))
    shift = run("check", 1)["unit_changes"]
    assert shift["modified"] == ["helper.py"] and "second" in shift["moved"]
    helper.write_bytes(initial + b"extra = 2\n")
    assert run("scan", 1)["issues"]["unclaimed_fragments"] == [["helper.py", "binding:extra"]]
    helper.write_bytes(initial)
    units["new"] = units.pop("second")
    ops["draw"]["components"]["helper"][-1] = "new"
    diff = run("check", 1)["unit_changes"]
    assert diff["added"] == ["new"] and diff["removed"] == ["second"]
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
