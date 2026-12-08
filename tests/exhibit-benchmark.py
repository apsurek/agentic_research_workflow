"""Check accepted-main resolution against branch drift, ambiguous evidence and changed values."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

tool = Path(__file__).resolve().parents[1] / 'workflow_tools/provenance/scripts/benchmark.py'
with TemporaryDirectory() as tmp:
    repo = Path(tmp)
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()

    git('init', '-q', '-b', 'main')
    git('config', 'user.name', 'Test')
    git('config', 'user.email', 'test@example.invalid')
    manuscript = repo / 'table.tex'
    manuscript.write_text('% workflow-reference tab:a current\n\\label{tab:a}\n')
    manifest = repo / 'inputs.json'
    manifest.write_text('{}')
    git('add', '.')
    git('commit', '-qm', 'Inputs')
    csv = repo / 'results.csv'
    csv.write_text('id,b\nx,0.5\n')
    def digest(file):
        return hashlib.sha256(file.read_bytes()).hexdigest()
    reference = dict(producer_commit=git('rev-parse', 'HEAD'), keys=['id'], fields={'b': 1e-8},
                     selector={}, estimates=dict(path='data:results.csv', sha256=digest(csv)),
                     input_manifest=dict(path=manifest.name, sha256=digest(manifest)))
    entry = dict(source=manuscript.name, active_reference='current', versions={'current': reference})
    register = repo / 'EXHIBIT_REFERENCES.json'
    register.write_text(json.dumps({'paper': {'tab:a': entry}}))
    git('add', register.name)
    git('commit', '-qm', 'Accept reference')
    def check(expected, *args):
        proc = subprocess.run([sys.executable, tool, '--canonical', repo, '--target', 'paper',
                               '--label', 'tab:a', '--mount', f'data={repo}', *args],
                              text=True, capture_output=True)
        assert proc.returncode == expected, (proc.stdout, proc.stderr)

    git('switch', '-qc', 'candidate')
    register.write_text('{}')
    check(0, '--candidate', csv)
    candidate = repo / 'candidate.csv'
    candidate.write_text('id,b\nx,0.55\n')
    check(1, '--candidate', candidate)
    csv.write_text(candidate.read_text())
    check(1)
    csv.write_text('id,b\nx,0.5\n')
    git('restore', register.name)
    git('switch', '-q', 'main')
    manuscript.write_text(manuscript.read_text().replace('current', 'older'))
    git('commit', '-qam', 'Conflicting manuscript reference')
    check(1)
print('Accepted-main benchmark checks passed')
