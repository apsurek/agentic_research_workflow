"""Check cleanup, classification evidence and stale researcher corrections."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp).resolve()
    repo = root / "research"
    for name in ("research", "wiki", "memory"):
        subprocess.run(["git", "init", "-qb", "session/test", root/name], check=True)
    for name in ("test_space","tex-build","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    shutil.copyfile(source/"PROJECT.template.json",root/"PROJECT.json")
    assets = {"paper.tex":r"\documentclass{article}","paper.log":"This is pdfTeX, Version 3",
              ".DS_Store":"fixture","paper.out":"model output","raw.log":"record",
              "draft_1/a.docx":"old","table.tex":r"\begin{tabular}","survey.qsf":"instrument",
              "mystery.png":"unknown","code.py":"pass",".gitignore":"old-rule\n"}
    for name,content in assets.items():
        f = repo/name
        f.parent.mkdir(exist_ok=True)
        f.write_text(content)
    def git(*args):
        return subprocess.check_output(["git","-C",repo,*args],text=True)
    git("add","-f",".")
    git("-c","user.name=Test","-c","user.email=fixture@example.org","commit","-qm","fixture")
    def run(action):
        return subprocess.check_output([sys.executable,"-B",source/"workflow_tools/file_roles.py",action],cwd=root,text=True)
    def report():
        return json.loads(Path(run("report").splitlines()[0]).read_text())["files"]
    roles=report()
    assert roles["draft_1/a.docx"]["role"]=="retirement-candidate"
    assert roles["table.tex"]["role"]=="output" and roles["survey.qsf"]["role"]=="input"
    assert roles["paper.out"]["role"]==roles["raw.log"]["role"]=="unresolved"
    decision=dict(role="presentation-asset",investigation="Fixture screenshot",reviewer="Fixture",
                  reference="test",sha256=roles["mystery.png"]["sha256"])
    (root/"memory/inventory/file-roles.json").write_text(json.dumps({"mystery.png":decision}))
    assert report()["mystery.png"]["role"]=="presentation-asset"
    (repo/"mystery.png").write_text("changed")
    assert report()["mystery.png"]["role"]=="unresolved"
    assert json.loads(run("cleanup"))==[".DS_Store","paper.log"]
    assert json.loads(run("cleanup"))==[]
    assert git("diff","--cached","--diff-filter=D","--name-only").splitlines()==[".DS_Store","paper.log"]
    for name in (".DS_Store","paper.log"):
        assert (repo/name).read_text()==assets[name] and git("check-ignore",name)
    assert (repo/".gitignore").read_text().startswith("old-rule\n")
    print("PASS artifact-only untracking, idempotence, local preservation, retirement and stale roles")
