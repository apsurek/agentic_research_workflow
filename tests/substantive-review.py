"""Regression checks for mechanically resolvable dependencies and substantive decisions."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workflow_tools/provenance/scripts"))
import discover
import manual_review

code = """import pandas as pd
from pathlib import Path

def transform():
    source = Path("data") / "raw.csv"
    frame = pd.read_csv(source)
    return frame.drop(columns=["old"]).copy()

def lookup(obj, name):
    obj.drop()
    return obj.read_csv(name)
"""
assert [ref for _, ref in discover.reads(code, ".py")] == ["data/raw.csv", None]
assert list(discover.reads('read.csv(file.path("data", "panel.csv"))', ".r")) == [
    (1, "data/panel.csv")
]
assert list(discover.reads('read.csv(file.path(root, "panel.csv"))', ".r")) == [(1, None)]
notes = list(manual_review.script_limits(code, ".py", discover.READERS))
assert notes == [(10, "inspect unverified call obj.drop")], notes
assert list(manual_review.tex_limits(r"\textit{Results}\smallskip")) == []
assert list(manual_review.tex_limits(r"\input{\unknown}"))
with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    (root / "analysis.py").write_text(code)
    (root / "paper.tex").write_text(r"\input{wrapper}")
    (root / "wrapper.tex").write_text(r"\begin{table}\label{tab:x}\input{rows}\end{table}")
    (root / "rows.tex").write_text("Recorded value")
    entries, errors = discover.manuscript(root, "paper.tex", {"wrapper.tex", "rows.tex"})
    assert not errors and len(entries) == 1
    assert entries[0]["label"] == "tab:x" and entries[0]["files"] == ["rows.tex"]
    report = dict(scripts={"analysis.py": {"role": "registered"}}, publication=[])
    (root / "rows.tex").write_text(r"\input{nested}")
    (root / "nested.tex").write_text("Numeric rows")
    entries, errors = discover.manuscript(root, "paper.tex", {"wrapper.tex", "rows.tex"})
    assert not errors and entries[0]["files"] == ["nested.tex"]
    (root / "entry.py").write_text("from archive.reader import ingest")
    (root / "archive").mkdir()
    (root / "archive/reader.py").write_text("def ingest(): pass")
    scripts = ["entry.py", "archive/reader.py", "analysis.py"]
    assert discover.referenced_scripts(root, scripts, ["entry.py"]) == set(scripts[:2])
    groups = manual_review.review_units(
        root, report, {"analysis.py:10: opaque method", "analysis.py:11: dynamic input"}
    )
    assert len(groups[("function", "analysis.py::lookup")]) == 2
print(
    "PASS: literal Python/R reads, typed in-memory operations, opaque receiver, nested TeX and one decision per function"
)
