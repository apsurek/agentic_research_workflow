#!/bin/sh
# Exercise the installed entry point with a real TeX engine in a disposable workspace.
set -eu
release=$(cd "$(dirname "$0")/.." && pwd)
trial=$(mktemp -d)
trap 'rm -rf "$trial"' EXIT
cd "$trial"
git init -q -b main research
git init -q -b checkpoints memory
git init -q -b main wiki
mkdir test_space
cp "$release/AGENTS.md" "$release/WORKFLOW.md" .
cp "$release/PROJECT.template.md" PROJECT.md
mkdir -p workflow_tools tex-build research/manuscript research/appendix
cp "$release"/workflow_tools/*.py workflow_tools/
cp -R "$release/workflow_tools/build-tex" workflow_tools/
script=workflow_tools/build-tex/scripts/build_tex.py
python3 - "$release/PROJECT.template.json" <<'PY'
import json
from pathlib import Path
import sys
config = json.loads(Path(sys.argv[1]).read_text())
for target in ["manuscript", "appendix"]:
    config["tex"]["targets"][target] = {
        "source": f"{target}/draft.tex",
        "pdf": f"{target}/draft.pdf",
    }
Path("PROJECT.json").write_text(json.dumps(config))
PY

write_tex() {
    printf '%s\n' '\documentclass{article}' '\begin{document}' "$2" '\end{document}' > "research/$1/draft.tex"
}
expect_build() {
    expected=$1
    shift
    status=0
    python3 "$script" "$@" > transcript 2>&1 || status=$?
    if [ "$status" != "$expected" ]; then cat transcript; exit 1; fi
}
write_tex manuscript 'Original manuscript, section \ref{s}. \section{One}\label{s}'
write_tex appendix 'Original appendix'
expect_build 0 --all
cp research/manuscript/draft.pdf original.pdf
cp research/appendix/draft.pdf appendix.pdf
write_tex manuscript 'Replacement manuscript'
write_tex appendix 'Missing citation \cite{unknown} and reference \ref{absent}'
expect_build 1 manuscript appendix
grep -q 'WARNING' transcript
grep -q 'unknown' transcript
grep -q 'absent' transcript
candidate=$(sed -n 's/^appendix: intermediate PDF //p' transcript)
pdfinfo "$candidate" >/dev/null
cmp research/manuscript/draft.pdf original.pdf
cmp research/appendix/draft.pdf appendix.pdf

write_tex manuscript '\UndefinedTestMacro'
expect_build 2 --all
grep -q 'appendix: intermediate PDF' transcript
cmp research/manuscript/draft.pdf original.pdf
cmp research/appendix/draft.pdf appendix.pdf

printf '%s\n' 'Nested text.' > research/manuscript/nested.tex
printf '%s\n' '\input{nested}' > research/manuscript/child.tex
write_tex manuscript 'Replacement manuscript \newcommand{\loadfile}[1]{\input{#1}}\loadfile{child}'
expect_build 0 manuscript
python3 - <<'CHECK'
from pathlib import Path
import json
traces = [json.loads(p.read_text()) for p in Path('memory/provenance/dependencies').glob('*.json')]
trace = next(t for t in traces if 'manuscript/child.tex' in t['nodes'])
assert trace['recorder_sha256'] and trace['pdf_sha256']
assert trace['nodes']['manuscript/child.tex']['discovery'] == 'observed-only'
assert trace['nodes']['manuscript/nested.tex']['discovery'] == 'both'
CHECK
if cmp -s research/manuscript/draft.pdf original.pdf; then exit 1; fi
cmp research/appendix/draft.pdf appendix.pdf
expect_build 2 unknown
test -z "$(find research \( -name '*.aux' -o -name '*.log' -o -name '*.fls' \) -print)"
echo 'PASS: clean, warning, mixed failure, single-target recovery, invalid ID and auxiliary isolation'
