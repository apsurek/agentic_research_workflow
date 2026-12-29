"""Plan profiles with no engine, script, build or publication side effects."""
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
    for path in ("paper/main.tex","app.tex","refs.bib","run.sh"):
        (repo/path).write_text("touch SHOULD_NOT_RUN\n")
    (repo/"run.sh").chmod(0o755)
    cfg = json.loads((source/"PROJECT.template.json").read_text())
    cfg["external"] = {k:dict(path=str(base/k),access="input" if k=="raw" else "output")
                       for k in ("raw","scratch","delivery")}
    tex = cfg["tex"]
    tex["targets"] = dict(paper=dict(source="paper/main.tex",pdf="drafts/main.pdf"),
                          app=dict(source="app.tex",pdf="app.pdf"))
    def invoke(*args, expected=0):
        (root/"PROJECT.json").write_text(json.dumps(cfg))
        p = subprocess.run([sys.executable,"-B",script,*args],cwd=root,capture_output=True,text=True)
        assert p.returncode==expected and "Traceback" not in p.stderr, (args,p.returncode,p.stderr,p.stdout)
        return p.stderr if expected else json.loads(p.stdout)
    initial = invoke("--plan","paper")
    assert initial["targets"]["paper"]["cwd"] == str(repo/"paper")
    assert initial["targets"]["paper"]["executable"]
    profiles = dict(unicode=dict(engine="xelatex"),custom=dict(engine="lualatex"),
                    own=dict(script="run.sh",args=["--draft","literal value"]))
    item = dict(profile="own",cwd=".",pdf_root="delivery",build_root="scratch",
                related=["app"],bibliography=["refs.bib"])
    bindings = dict(paper=item,app=dict(profile="unicode",related=["paper"]))
    tex["portable"] = dict(version=1,profiles=profiles,bindings=bindings)
    def plan():
        return invoke("--plan","paper")
    first = plan()
    assert first == plan() and list(first["targets"]) == ["paper","app"]
    paper = first["targets"]["paper"]
    assert paper["cwd"]==str(repo) and paper["pdf"]==str(base/"delivery/drafts/main.pdf")
    assert paper["build_root"]==str(base/"scratch") and not paper["executable"]
    assert set(paper["inputs"])=={"refs.bib","run.sh","paper/main.tex"}
    assert first["targets"]["app"]["driver"] == {"engine":"xelatex"}
    for path in ("refs.bib","run.sh","app.tex"):
        f = repo/path
        prior = f.read_bytes()
        f.write_bytes(prior+b"changed")
        assert first["sha256"] != plan()["sha256"]
        f.write_bytes(prior)
    assert "planning-only" in invoke("--all",expected=2)
    assert "planning-only" in invoke("--trace-only","paper",expected=2)
    item["profile"]="custom"
    assert plan()["targets"]["paper"]["driver"]["engine"]=="lualatex"
    item["profile"]="own"
    (repo/"escape").symlink_to(base/"raw")
    for obj,k,value in [(item,"cwd","escape"),(item,"cwd","../memory"),
                        (item,"profile","unknown"),(item,"related",["missing"]),
                        (item,"related",["paper"]),(item,"pdf_root","raw"),
                        (item,"build_root","unknown"),(item,"bibliography",["none.bib"]),
                        (profiles["own"],"script","missing.sh"),(profiles["own"],"args","sh"),
                        (profiles["unicode"],"engine","xelatex -shell-escape"),
                        (tex["targets"]["app"],"pdf","../file.pdf"),
                        (tex["portable"],"version",2)]:
        old = obj[k]
        obj[k]=value
        invoke("--plan","paper",expected=2)
        obj[k]=old
    bindings["app"]["pdf_root"]="delivery"
    tex["targets"]["app"]["pdf"]="drafts/main.pdf"
    assert "Duplicate PDF" in invoke("--plan","paper",expected=2)
    assert not list(base.rglob("SHOULD_NOT_RUN"))
    assert all(not list(p.iterdir()) for p in (base/"scratch",base/"delivery",root/"tex-build"))
    print("PASS legacy, scripts, engines, related targets, fingerprints, output isolation and invalid profiles")
