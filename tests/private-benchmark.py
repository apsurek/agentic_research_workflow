"""End-to-end synthetic exhibit with no workflow files or markers in research."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
env = dict(os.environ, GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="test@example.invalid",
           GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="test@example.invalid")


def run(*args, error=None):
    p = subprocess.run(args, env=env, text=True, capture_output=True)
    if error:
        assert p.returncode and error in p.stderr + p.stdout, p
    else:
        assert not p.returncode, p
    return p.stdout.strip()


def git(repo, *args):
    return run("git", "-C", repo, *args)


def commit(repo):
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "Fixture")


def artifact(path, name):
    return dict(path=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    root, human, flow = base/"workspace", base/"human", base/"flow"
    memory = root/"memory"
    run("git", "init", "-qb", "main", human)
    run("git", "init", "-qb", "checkpoints", memory)
    provenance = memory/"provenance"
    refs = provenance/"references"
    evidence = refs/"evidence"
    evidence.mkdir(parents=True)
    doc = human/"paper.tex"
    doc.write_text("\\documentclass{article}\n\\begin{document}\nThe observed share was 0.5.\n\\input{table}\n\\end{document}\n")
    table = human/"table.tex"
    table.write_text("\\begin{table}\\label{tab:a} 0.5\\end{table}\n")
    data = human/"results.csv"
    data.write_text("id,b\nx,0.5\n")
    commit(human)
    revision = git(human, "rev-parse", "HEAD")
    manifest = evidence/"inputs.json"
    manifest.write_text('{"source":"fixture"}')
    inputs = artifact(manifest, "private:inputs.json")
    estimates = artifact(data, data.name)
    chain = []
    for name, before, after in [("render", estimates, artifact(table, table.name)),
                                ("estimate", inputs, estimates)]:
        receipt = evidence/(name+".json")
        receipt.write_text(json.dumps(dict(operation=name, command=[name], input=before, output=after)))
        chain.append(dict(input=before, output=after, evidence=dict(kind="receipt",
                          record=artifact(receipt, "private:"+receipt.name))))
    ref = dict(edition="working-paper", producer_commit=revision, input_manifest=inputs,
               estimates=estimates, keys=["id"], fields={"b":1e-8}, selector={}, export_chain=chain)
    entry = dict(source=table.name, active_reference="v1", versions={"v1":ref})
    register = refs/"EXHIBIT_REFERENCES.json"
    register.write_text(json.dumps({"paper":{"tab:a":entry}}))
    scope = ["--canonical", human, "--target", "paper", "--label", "tab:a"]
    tool = "provenance/scripts/benchmark.py"
    command = [sys.executable, "-B", source/"workflow_tools"/tool, *scope,
               "--private-root", provenance, "--document", doc.name]
    token = run(*command, "--prepare").split()[-1]
    run(*command, error="Benchmark blocked")
    approve = ["--approve", "APPROVE "+token, "--reviewer", "Synthetic", "--message", "fixture"]
    run(*command, *approve)
    run(*command, *approve, error="Benchmark blocked")
    assert json.loads(run(*command, "--candidate", data))["benchmark_sha256"] == token
    changed = base/"candidate.csv"
    changed.write_text("id,b\nx,0.6\n")
    run(*command, "--candidate", changed, error="Candidate differs")
    commit(memory)
    if "--unit-only" not in sys.argv:
        run("git", "clone", "-q", "--no-local", source, flow)
        git(flow,"switch","-qC","main","HEAD")
        choices = base/"choices.json"
        choices.write_text(json.dumps(dict(timezone="America/New_York",review="local",
            fields=dict(human_owner="Fixture",tex_target_roles="paper"),
            targets={"paper":dict(source=doc.name,pdf="paper.pdf")},registration_scope={"paper":["tab:a"]})))
        plan = base/"plan.json"
        cli = [sys.executable,"-B",flow/"workflow_tools/manage-workspace/scripts/install.py"]
        fingerprint = run(*cli,"plan",root,plan,"--human",human,"--choices",choices).split()[-1]
        assert json.loads(plan.read_bytes())["benchmark_pins"]["paper"]["tab:a"] == token
        for action in ("apply","verify"):
            run(*cli,action,root,plan,"--sha256",fingerprint)
        command = [sys.executable,"-B",root/"workflow_tools"/tool,*scope]
        run(*command, "--candidate", data)
        trial = root / "test_space/results.csv"
        trial.write_bytes(data.read_bytes())
        run(*command, "--candidate", trial, error="test_space")
        trial.unlink()
        sys.path.insert(0, str(root/"workflow_tools"))
        from verification import benchmarks
        from workspace import Workspace
        ws = Workspace.open(root)
        coverage = ws.record("validation","publication/benchmarks.json")
        coverage.parent.mkdir(parents=True, exist_ok=True)
        coverage.write_text(json.dumps({"targets":{"paper":{"review":"One included exhibit",
            "candidates":{"tab:a":"results.csv"}}}}))
        assert benchmarks(ws,"paper")["comparisons"]["tab:a"]["reference"] == token
        sys.path.insert(0, str(source/"tests/fixtures"))
        from scientific_cycle import exercise
        exercise(root, token)
        (root/"research/results.csv").write_bytes(changed.read_bytes())
        try:
            benchmarks(ws,"paper")
        except ValueError as exc:
            assert "Candidate differs" in str(exc), exc
        else:
            raise AssertionError("Changed benchmark candidate accepted")
        assert not (root/"research/EXHIBIT_REFERENCES.json").exists()
    assert not git(human,"status","--porcelain")
    doc.write_text("New text\n"+doc.read_text())
    commit(human)
    run(*command, error="Benchmark blocked")
    register.write_text("{}")
    result = json.loads(run(*command,"--history",token,"--candidate",data))
    assert result["revision"] == revision and result["edition"] == "working-paper"
    doc.write_text("\\input{table}\n\\label{tab:a}\n")
    commit(human)
    run(*command,"--inspect",error="exactly one included label")
    manifest.write_text("{}")
    run(*command,"--history",token,error="checksum mismatch")
    print("PASS private approval, candidate comparison, stale main, historical replay, duplicate label, evidence drift")
