"""Reciprocal xr, bibliography, external outputs and coordinated recovery."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv)>1 else source/"workflow_tools"
script = tools/"build-tex/scripts/build_tex.py"
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    root = base/"workspace"
    repo = root/"research"
    for name in ("research","memory","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for name in ("tex-build","test_space","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    for name in ("scratch","delivery","raw"):
        (base/name).mkdir()
    (repo/"paper").mkdir()
    import os
    from unittest.mock import patch
    sys.path.insert(0,str(script.parent))
    import build_tex
    cfg = json.loads((source/"PROJECT.template.json").read_text())
    cfg["external"] = {k:dict(path=str(base/k),access="output") for k in ("scratch","delivery")}
    cfg["tex"]["targets"] = {}
    bindings = {}
    for name, peer in (("paper","app"),("app","paper")):
        cfg["tex"]["targets"][name] = dict(source=name+".tex",pdf=name+".pdf")
        bindings[name] = dict(related=[peer],build_root="scratch",pdf_root="delivery",
                              bibliography=["refs.bib"])
        (repo/(name+".tex")).write_text(
            r"\documentclass{article}\usepackage{xr}\externaldocument{"+peer+"}\n"+
            r"\begin{document}\section{Hello}\label{"+name+r"}See \ref{"+peer+r"} \cite{one}."+
            r"\bibliographystyle{plain}\bibliography{refs}\end{document}")
    (repo/"refs.bib").write_text('@book{one,author={Some Author},title={Title},publisher={Press},year={2020}}\n')
    cfg["tex"]["portable"] = dict(version=1, profiles={}, bindings=bindings)
    def run(code=0):
        (root/"PROJECT.json").write_text(json.dumps(cfg))
        r = subprocess.run([sys.executable,"-B",script,"paper"],cwd=root,text=True,capture_output=True)
        assert r.returncode==code,(r.stdout[-1200:],r.stderr)
        if not code:
            rec = json.loads(Path(r.stdout.split("Private verification report ")[-1].strip()).read_bytes())
            assert set(rec["deliverables"])=={"delivery:paper.pdf","delivery:app.pdf"}
            return json.loads((root/"memory/provenance/dependencies"/
                               (rec["dependency_traces"]["paper"]+".json")).read_bytes())
        return r.stderr
    first = run()
    assert first["nodes"]["refs.bib"]["discovery"]=="both", first
    assert "peers/app.aux" in first["build_inputs"]
    assert run()["rendering"]["changed"]==[]
    source = repo/"paper.tex"
    source.write_text(source.read_text().replace("Hello","Revised"))
    assert run()["rendering"]["changed"]==[1]
    files = sorted((base/"delivery").glob("*.pdf"))
    prior = [p.read_bytes() for p in files]
    assert len(files)==2 and not list(repo.glob("*.pdf"))
    bindings["app"]["bibliography"]=["missing.bib"]
    assert "missing.bib" in run(2)
    bindings["app"]["bibliography"]=["refs.bib"]
    cfg["tex"]["portable"]["profiles"]["unstable"] = dict(script="unstable.sh")
    bindings["app"]["profile"]="unstable"
    driver = repo/"unstable.sh"
    driver.write_text('''#!/bin/sh
set -e
latexmk -norc -pdf -recorder -interaction=nonstopmode -outdir="$TEX_OUTPUT_DIR" "$TEX_SOURCE"
echo "% $TEX_OUTPUT_DIR" >> "$TEX_OUTPUT_DIR/app.aux"
''')
    driver.chmod(0o755)
    assert "did not converge" in run(2)
    real = os.replace
    def fail_second(src,dst):
        if dst==files[1] and files[0].read_bytes()!=prior[0]:
            raise OSError("injected")
        real(src,dst)
    with patch.object(os,"replace",fail_second):
        try:
            with build_tex.publish([(source,p) for p in files]):
                raise AssertionError("Expected replacement failure")
        except OSError as error:
            assert str(error)=="injected"
    assert [p.read_bytes() for p in files]==prior
    print("PASS xr, bibliography, external roots, page differences, bounded passes and rollback")
