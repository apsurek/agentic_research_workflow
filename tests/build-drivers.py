"""Real builds with configured TeX engines and a standalone, literal-argv script."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv)>1 else source/"workflow_tools"
cli = tools/"build-tex/scripts/build_tex.py"
sys.path.insert(0,str(tools))
import workspace
from operations import fingerprint
from tex_dependencies import verify

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()/"test workspace"
    for name in ("research","memory","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for name in ("tex-build","test_space","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    cfg = json.loads((source/"PROJECT.template.json").read_text())
    repo = root/"research"
    (repo/"drafts").mkdir()
    entry = repo/"drafts/main.tex"
    entry.write_text(r"\documentclass{article}\begin{document}\input{words}\end{document}")
    (repo/"words.tex").write_text("Test manuscript.")
    pdf = repo/"drafts/main.pdf"
    script = repo/"build paper.sh"
    script.write_text("""#!/bin/sh
set -eu
test "$1" = 'two words'
test "$2" = '$(touch UNEXPECTED)'
test "$TEX_TARGET" = 'paper'
test -f words.tex
echo scratch > scratch.txt
exec pdflatex -halt-on-error -interaction=nonstopmode -recorder -output-directory="$TEX_OUTPUT_DIR" "$TEX_SOURCE"
""")
    script.chmod(0o755)
    driver = dict(script=script.name,args=["two words","$(touch UNEXPECTED)"])
    profiles = dict(own=driver)
    binding = dict(profile="own",cwd=".")
    cfg["tex"].update(targets=dict(paper=dict(source="drafts/main.tex",pdf="drafts/main.pdf")),
                      portable=dict(version=1,profiles=profiles,bindings=dict(paper=binding)))

    def invoke(expected=0):
        (root/"PROJECT.json").write_text(json.dumps(cfg))
        prior = pdf.read_bytes() if pdf.exists() else None
        p = subprocess.run([sys.executable,"-B",cli,"paper"],cwd=root,
                           capture_output=True,text=True,timeout=240)
        assert p.returncode==expected, (p.stdout,p.stderr,
            [f.read_text()[-500:] for f in (root/"tex-build").glob("*/paper/build-transcript.txt")])
        if expected:
            assert pdf.read_bytes()==prior
            return
        assert pdf.read_bytes().startswith(b"%PDF-")
        report = json.loads(Path(p.stdout.split("Private verification report ")[-1].strip()).read_bytes())
        token = report["dependency_traces"]["paper"]
        ws = workspace.Workspace.open(root)
        trace = json.loads(ws.record("provenance",f"dependencies/{token}.json").read_bytes())
        assert trace["pdf_sha256"]==fingerprint(pdf)
        assert trace["build_profile"]["profile"]==binding["profile"]
        assert trace["nodes"]["words.tex"]["discovery"]=="both",trace
        assert trace["nodes"]["drafts/main.tex"]["discovery"]=="both",trace
        return token

    for engine in ("pdflatex","xelatex","lualatex"):
        profiles[engine]=dict(engine=engine)
        binding["profile"]=engine
        invoke()
        print("PASS",engine,flush=True)
    latex = entry.read_text()
    entry.write_text(r"\input words.tex\relax\bye")
    profiles["plain"]=dict(engine="pdftex")
    binding["profile"]="plain"
    invoke()
    print("PASS direct pdftex",flush=True)
    entry.write_text(latex)
    profiles["absent"]=dict(engine="missing-engine-fixture")
    binding["profile"]="absent"
    invoke(2)
    binding["profile"]="own"
    token=invoke()
    assert not (repo/"scratch.txt").exists() and not (repo/"UNEXPECTED").exists()
    assert not list((root/"tex-build").rglob("scratch.txt"))
    ws = workspace.Workspace.open(root)
    original = script.read_text()
    original_args = driver["args"]
    driver["args"] = ["different"]
    (root/"PROJECT.json").write_text(json.dumps(cfg))
    assert verify(workspace.Workspace.open(root),token,"paper",fingerprint(pdf))
    driver["args"] = original_args
    (root/"PROJECT.json").write_text(json.dumps(cfg))
    script.write_text(original+"\n# changed\n")
    assert "Build trace missing, changed or incomplete" in verify(ws,token,"paper",fingerprint(pdf))
    for command in ["exit 7", "exit 0", 'echo changed > words.tex\n'+original]:
        script.write_text("#!/bin/sh\n"+command+"\n")
        invoke(2)
    assert (repo/"words.tex").read_text()=="Test manuscript."
    script.write_text(original)
    (repo/"words.tex").write_text(r"Warning \ref{missing}.")
    invoke(1)
    assert not list(repo.rglob("*.aux"))
    print("PASS literal script arguments, cwd, mirrored dependencies, changed input, driver failures and warnings")
