"""Nested includes, observed-only evidence, closure, failure and drift."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(source/"workflow_tools"))
import tex_dependencies as trace
import workspace
from operations import fingerprint
from research_review import read

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name in ("memory", "research", "wiki"):
        subprocess.run(["git", "init", "-q", root/name], check=True)
    for name in ("tex-build", "test_space", "workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md"):
        (root/name).write_text("fixture")
    config = read(source/"PROJECT.template.json")
    config["tex"]["targets"] = {"paper":dict(source="paper.tex",pdf="paper.pdf")}
    (root/"PROJECT.json").write_text(json.dumps(config))
    ws = workspace.Workspace.open(root)
    repo = ws.research
    main = repo/"paper.tex"
    main.write_text(r"""
\newcommand{\folder}{parts}
\input{\folder/a}
\input{parts/a}
\import{parts/}{b}
\subfile{part}
\includegraphics{plot}
\includepdf{pages.pdf}
\bibliography{first,second}
\addbibresource{third.bib}
\lstinputlisting{code.py}
\inputminted{python}{code.py}
\input{\unknown}
\input{missing}
% \input{ignore}
""")
    (repo/"parts/sub").mkdir(parents=True)
    (repo/"parts/a.tex").write_text(r"\include{part}")
    (repo/"parts/b.tex").write_text(r"\subimport{sub/}{c}")
    (repo/"parts/sub/c.tex").write_text(r"\input{d}")
    (repo/"parts/sub/d.tex").write_text(r"\section{nested}")
    (repo/"part.tex").write_text(r"\input{paper}")
    (repo/"observed.tex").write_text(r"\input{extra}")
    for name in ("plot.pdf","pages.pdf","first.bib","second.bib","third.bib","code.py","extra.tex"):
        (repo/name).write_text("pass")
    build = ws.build
    (build/"paper.fls").write_text(f"PWD {repo}\nINPUT paper.tex\nINPUT observed.tex\nINPUT extra.tex\n")
    a = trace.trace(ws, main, build)
    assert len([e for e in a["edges"] if e.get("target")=="parts/a.tex"]) == 2
    assert "parts/sub/d.tex" in a["nodes"]
    assert a["nodes"]["observed.tex"]["discovery"] == "observed-only"
    assert a["nodes"]["extra.tex"]["discovery"] == "both"
    assert all(n in a["nodes"] for n in ("plot.pdf","pages.pdf","first.bib","second.bib","third.bib","code.py"))
    assert any("Circular" in x for x in a["unresolved"])
    assert any(e.get("issue")=="dynamic" for e in a["edges"])
    assert [e["request"] for e in a["edges"] if "request" in e] == ["missing"]
    main.write_text(r"\input{part}")
    (repo/"part.tex").write_text(r"\section{Stable}")
    (build/"paper.fls").write_text(f"PWD {repo}\nINPUT paper.tex\nINPUT part.tex\n")
    pdf = repo/"paper.pdf"
    pdf.write_bytes(b"fixture")
    token = trace.record(ws,"paper",main,build,pdf,0)
    assert not trace.verify(ws,token,"paper",fingerprint(pdf))
    (repo/"part.tex").write_text(r"\section{Changed}")
    assert "Changed dependency: part.tex" in trace.verify(ws,token,"paper",fingerprint(pdf))
    print("PASS recursive inputs, imports, repeats, dynamic recorder, cycles, missing files and stale trace")
