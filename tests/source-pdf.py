"""Research-owned instructions can be compared without publishing over them."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

release = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv)>1 else release/"workflow_tools"
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp).resolve()
    for name in ("research","memory","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for name in ("test_space","tex-build","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    repo = root/"research"
    cfg = json.loads((release/"PROJECT.template.json").read_bytes())
    for key in ("paper","instructions"):
        cfg["tex"]["targets"][key] = dict(source=key+".tex",pdf=key+".pdf")
        (repo/(key+".tex")).write_text(r"\documentclass{article}\begin{document}"+key+r"\end{document}")
    (root/"PROJECT.json").write_text(json.dumps(cfg))

    def run(tool,*args,code=0):
        proc = subprocess.run([sys.executable,"-B",tools/tool,*args],cwd=root,
                              capture_output=True,text=True)
        assert proc.returncode==code,(args,proc.stderr,proc.stdout[-500:])
        return proc.stdout if not code else proc.stdout + proc.stderr

    def scan():
        return json.loads(run("operations.py","scan",code=1))

    build = "build-tex/scripts/build_tex.py"
    run(build,"instructions")
    pdf = repo/"instructions.pdf"
    prior = pdf.read_bytes()
    sha = hashlib.sha256(prior).hexdigest()
    assert scan()["issues"]["unproduced_outputs"] == ["instructions.pdf","paper.pdf"]
    cmd = ["file_roles.py","source-pdf","--path",pdf.name,"--investigation","Original instructions",
           "--reviewer","Synthetic","--reference","Fixture decision","--sha256"]
    assert "changed hash" in run(*cmd,"0"*64,code=1)
    run(*cmd,sha)
    result = scan()
    assert result["roles"][pdf.name]["role"]=="source-pdf"
    assert result["sha256"][pdf.name]==sha
    for field in ("undeclared_outputs","missing_final_outputs","unproduced_outputs","missing_files"):
        assert result["issues"][field]==["paper.pdf"]
    assert json.loads(run(build,"--plan","--all"))["comparison_only"]==["instructions"]
    (repo/"instructions.tex").write_text(r"\documentclass{article}\begin{document}Different\end{document}")
    out = run(build,"--all")
    report = json.loads(Path(out.split("Private verification report ")[-1].strip()).read_bytes())
    assert set(report["deliverables"])=={"paper.pdf"}
    assert "private comparison only" in out and pdf.read_bytes()==prior
    inv = root/"memory/inventory"
    (inv/"operations").mkdir(exist_ok=True)
    register = inv/"operations/register.json"
    register.write_text(json.dumps(dict(version=2,operations={},outputs=[pdf.name],
                                        final_outputs=[],units={},other={})))
    assert scan()["issues"]["source_pdf_conflicts"]==[pdf.name]
    assert "output registration" in run(*cmd,sha,code=1)
    register.unlink()
    script = repo/"code/40_exhibits/001_replace.py"
    script.parent.mkdir(parents=True)
    script.write_text("open('instructions.pdf','wb').write(b'replaced')")
    step = dict(script=str(script.relative_to(repo)),purpose="conflicting output",anchor="write",
                inputs=["raw"],outputs=["result"],command=[sys.executable,"{script}"])
    pipeline = inv/"PIPELINE.json"
    pipeline.write_text(json.dumps(dict(schema_version=1,steps={"replace":step},
        artifacts=dict(raw=dict(role="raw",path="paper.tex"),result=dict(role="generated",path=pdf.name)),
        targets={"paper":["result"]})))
    assert "overwrite a reviewed source PDF" in run("pipeline/scripts/pipeline.py","run",
        "--repo",repo,"--step","replace",code=1)
    assert pdf.read_bytes()==prior
    pipeline.unlink()
    pdf.write_bytes(prior+b"\n")
    assert pdf.name in scan()["issues"]["unclassified"]
    assert "private comparison only" in run(build,"instructions")
    assert pdf.read_bytes()==prior+b"\n"
    pdf.unlink()
    assert pdf.name in scan()["issues"]["missing_files"]
    print("PASS source PDF, unchanged original, separate deliverables, stale, conflicting and missing sources")
