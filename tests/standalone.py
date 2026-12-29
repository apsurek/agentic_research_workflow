"""Run the research README in isolation, then compare the managed build."""
from pathlib import Path
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

release = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv)>1 else release/"workflow_tools"


def snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mode, hashlib.sha256(p.read_bytes()).hexdigest()
            if p.is_file() else None) for p in root.rglob("*")}


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    repo = base/"independent checkout"
    shutil.copytree(release/"examples/standalone",repo)
    home = base/"home"
    home.mkdir()
    env = dict(HOME=str(home), PATH=os.pathsep.join(dict.fromkeys(
        [str(Path(shutil.which(k)).parent) for k in ("python3","latexmk","pdflatex","pdftotext")]
        + ["/usr/bin","/bin"])), LC_ALL="C")

    def run(*args, cwd=repo, success=True):
        r = subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert (r.returncode==0)==success,(args,r.stdout[-1400:])
        return r.stdout

    commands = (repo/"README.md").read_text().split("~~~sh\n")
    compile_cmd, estimate = [shlex.split(block.split("~~~")[0]) for block in commands[1:]]
    baseline = snapshot(repo)
    assert set(baseline)=={"README.md","compile.sh","paper.tex","estimate.py","mean.tex","observations.csv"}
    out = base/"paper-output"
    pdf = out/"paper.pdf"

    def pixels(path):
        return run("pdftoppm","-r","96","-singlefile",path)

    run(*compile_cmd)
    assert snapshot(repo)==baseline and b"5.00" in run("pdftotext",pdf,"-")
    reference = pixels(pdf)
    assert reference.startswith(b"P6")
    shutil.rmtree(out)
    (repo/"mean.tex").unlink()
    run(*compile_cmd,success=False)
    assert not pdf.exists()
    run(*estimate)
    assert snapshot(repo)==baseline
    run(*compile_cmd)
    assert pixels(pdf)==reference
    data = base/"external data.csv"
    data.write_text("value\n8\n10\n")
    run(*estimate[:-1],data)
    run(*compile_cmd)
    assert b"9.00" in run("pdftotext",pdf,"-") and pixels(pdf)!=reference
    run(*estimate)
    assert snapshot(repo)==baseline

    root = base/"managed"
    for name in ("research","memory","wiki"):
        run("git","init","-q",root/name)
    for name in ("tex-build","test_space","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    shutil.copytree(repo,root/"research",dirs_exist_ok=True)
    cfg = json.loads((release/"PROJECT.template.json").read_bytes())
    cfg["external"] = dict(delivery=dict(path=str(out),access="output"))
    cfg["tex"]["targets"] = dict(paper=dict(source="paper.tex",pdf="managed.pdf"))
    cfg["tex"]["portable"] = dict(version=1,profiles=dict(own=dict(script="compile.sh")),
        bindings=dict(paper=dict(profile="own",pdf_root="delivery")))
    (root/"PROJECT.json").write_text(json.dumps(cfg))
    before = snapshot(root/"research")
    trial = root / "test_space"
    (trial / "mean.tex").write_text("temporary exploratory result")
    build = [sys.executable,"-B",tools/"build-tex/scripts/build_tex.py","paper"]
    run(*build, cwd=root)
    assert pixels(out/"managed.pdf")==reference
    paper = root / "research/paper.tex"
    original = paper.read_text()
    paper.write_text(original.replace(r"\end{document}", r"\input{" + str(trial/"mean.tex") + r"}\end{document}"))
    run(*build, cwd=root, success=False)
    paper.write_text(original)
    (trial / "mean.tex").unlink()
    assert not list(trial.iterdir())
    (out / "managed.pdf").unlink()
    run(*build, cwd=root)
    assert pixels(out/"managed.pdf")==reference
    assert before==snapshot(root/"research")
    print("PASS README build, missing input, regeneration, external data, managed render and isolation")
