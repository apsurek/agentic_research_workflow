"""Exercise managed upgrade and closeout through their public CLIs in a disposable workspace."""
from pathlib import Path
import subprocess
import json
import shutil
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
SCRIPTS = SOURCE / "workflow_tools/manage-workspace/scripts"


def run(*args, error=None):
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if error is None:
        assert result.returncode == 0, result.stdout
    else:
        assert result.returncode != 0 and error in result.stdout, result.stdout
    return result.stdout.strip()


def init(repo):
    run("git", "init", "-qb", "main", repo)
    for key, value in [("user.name", "test"), ("user.email", "test@example.invalid")]:
        run("git", "-C", repo, "config", key, value)


def commit(repo):
    run("git", "-C", repo, "add", ".")
    run("git", "-C", repo, "commit", "-qm", "fixture")
    return run("git", "-C", repo, "rev-parse", "HEAD")


def exercise(tmp):
    flow, human, root = (tmp / name for name in ("workflow", "human", "workspace"))
    init(flow)
    init(human)
    root.mkdir()
    for name in ("UPGRADE", "MIGRATION", "RECOVERY"):
        shutil.copy(SOURCE / f"{name}.template.md", flow)
    template = flow / "PROJECT.template.md"
    template.write_text("| Field | Value | Evidence |\n")
    (flow / "AGENTS.md").write_text("old rules\n")
    (flow / "WORKFLOW.md").write_text("old manual\n")
    (flow / "workflow_tools").mkdir()
    (flow / "workflow_tools/helper").write_text("old helper")
    legacy = dict(schema_version=1, tex=dict(build_profile="latexmk-pdf", targets={}),
                  custom={"decision": "retain"}, pipeline="custom.json")
    (flow / "PROJECT.template.json").write_text(json.dumps(legacy))
    old = commit(flow)
    shutil.copy(SOURCE / "PROJECT.template.json", flow)
    template.write_text(template.read_text() + "| Review destination | answer | evidence |\n")
    (flow / "AGENTS.md").write_text("new rules\n")
    (flow / "WORKFLOW.md").write_text("new manual\n")
    (flow / "workflow_tools/helper").write_text("new helper")
    new = commit(flow)
    (human / "paper").write_text("baseline")
    (human / ".gitignore").write_text("ignored\n")
    (human / "PROJECT.md").write_text(f"| Workflow source | at {chr(96)}{old}{chr(96)} | initial |\n")
    (human / "PROJECT.json").write_text(json.dumps(legacy))
    (human / "AGENTS.md").write_text("local rule\nold rules\n")
    (human / "WORKFLOW.md").write_text("old manual\n")
    commit(human)
    repo = root / "research"
    run("git", "clone", "-q", "--no-local", human, repo)
    run("git", "-C", repo, "branch", "pending")
    (repo / "paper").write_text("staged")
    run("git", "-C", repo, "add", "paper")
    (repo / "paper").write_text("unstaged")
    (repo / "ignored").write_text("keep")
    (repo / "nested").mkdir()
    (repo / "nested/untracked").write_text("preserve")
    (repo / "nested/ignored").write_text("preserve too")
    (repo / "new").write_text("untracked")
    for folder in ["memory", "wiki"]:
        init(root / folder)
    (root / "wiki/note").write_text("retain")
    (root / "workflow_tools").mkdir()
    (root / "workflow_tools/helper").write_text("old helper")
    (root / "workflow_tools/custom").write_text("local")
    baseline = run(sys.executable, SOURCE / "workflow_tools/research_state.py", human) + "\n"
    startup = root / "AGENTS.md"
    inputs = tmp / "inputs"
    inputs.mkdir()
    startup.write_text(f"Read-only input data: {inputs}\n" + baseline)
    (root / "memory/checkpoint.md").write_text(baseline)
    commit(root / "memory")
    plan = tmp / "review.json"
    cli = [sys.executable, "-B", SCRIPTS / "upgrade.py"]
    def propose(*flags, error=None):
        plan.unlink(missing_ok=True)
        return run(*cli, "plan", root, plan, "--workflow", flow, "--human", human,
                   "--pending", "pending", *flags, error=error)
    def execute(action="apply", error=None, digest=None):
        return run(*cli, action, root, plan, "--sha256", digest or sha, error=error)
    def snapshot():
        return ({str(p.relative_to(repo)): (p.lstat().st_mode, p.read_bytes() if p.is_file() else None)
                 for p in repo.rglob("*") if ".git" not in p.relative_to(repo).parts},
                (repo / ".git/index").read_bytes(), run("git", "-C", repo, "show-ref"),
                run("git", "-C", repo, "symbolic-ref", "HEAD"))

    propose(error="PROJECT.md")
    propose("--legacy", error="Review destination")
    assert not plan.exists()
    profile = repo / "PROJECT.md"
    profile.write_text(profile.read_text() + "| Review destination | local | researcher |\n")
    evidence = b'{"fixture": true}\n'
    (repo / "FLOW_APPROVALS.json").write_bytes(evidence)
    (repo / "EXHIBIT_REFERENCES.json").write_bytes(evidence)
    propose("--legacy", "--import-record", "ignored", error="Unknown scientific record")
    original = snapshot()
    report = propose("--legacy", "--import-record", "FLOW_APPROVALS.json")
    assert "# Upgrade plan" in report and "# Migration plan" in report
    assert "mixed release and local content" in report and "exact release match" in report
    sha = report.split()[-1]
    execute(error="approved SHA-256", digest="wrong")
    (repo / "ignored").write_text("drift")
    execute(error="Research state changed")
    (repo / "ignored").write_text("keep")
    (human / "paper").write_text("changed")
    execute(error="Baseline mismatch")
    (human / "paper").write_text("baseline")
    tool = root / "workflow_tools/helper"
    tool.write_text("unreviewed")
    execute(error="Unexpected file state")
    tool.write_text("old helper")
    assert not (root / "PROJECT.json").exists()
    # Simulate a crash after one reviewed replacement.
    tool.write_text("new helper")
    assert "# Recovery plan" in execute("recovery")
    execute()
    assert "Files written: 0" in execute()
    execute("verify")
    assert snapshot() == original
    history = root / "memory/scientific-history" / sha
    records = json.loads((history / "manifest.json").read_text())["records"]
    assert list(records) == ["FLOW_APPROVALS.json"]
    assert records["FLOW_APPROVALS.json"]["status"] == "historical-unverified"
    assert (history / "originals/FLOW_APPROVALS.json").read_bytes() == evidence
    assert not (root / "memory/validation/approvals/FLOW_APPROVALS.json").exists()
    assert (root / "wiki/note").read_text() == "retain"
    assert (root / "memory/checkpoint.md").read_text() == baseline
    assert (root / "workflow_tools/custom").read_text() == "local"
    assert startup.read_text().count("local rule") == startup.read_text().count("new rules") == 1
    assert new in (root / "PROJECT.md").read_text()
    registry = root / "PROJECT.json"
    config = json.loads(registry.read_text())
    assert config["schema_version"] == 2 and config["custom"] == legacy["custom"]
    assert config["pipeline"] == legacy["pipeline"] and config["external"]["data"]["path"] == str(inputs)
    memory = root / "memory"
    assert (memory / f"configuration/revisions/{sha}/legacy/PROJECT.json").read_bytes() == (repo / "PROJECT.json").read_bytes()
    assert (memory / f"plans/migrations/{sha}/migration.md").exists()
    assert (memory / f"plans/upgrades/{sha}/verification.json").exists()
    assert not run("git", "-C", memory, "status", "--porcelain")
    print("PASS legacy conversion, templates, archive, dirty research preservation, drift and retry")
    (repo / "PROJECT.json").write_text("unrelated")
    (repo / "AGENTS.md").write_text("research-only instructions")
    prior = snapshot()
    saved = registry.read_bytes()
    registry.unlink()
    propose(error="PROJECT.json")
    registry.write_text(json.dumps(dict(config, schema_version=3)))
    propose(error="Unsupported schema")
    registry.write_bytes(saved)
    propose("--legacy", error="Conflicting private")
    previous = run("git", "-C", memory, "rev-parse", "HEAD")
    repeat = propose()
    assert "# Migration plan" not in repeat
    sha = repeat.split()[-1]
    assert "Files written: 0" in execute()
    execute("verify")
    assert previous == run("git", "-C", memory, "rev-parse", "HEAD")
    assert snapshot() == prior and startup.read_text().count("local rule") == 1
    (root / "test_space").rmdir()
    execute(error="Unplanned directory repair")
    sha = propose().split()[-1]
    execute()
    execute("verify")
    receipt = memory / "plans/upgrades" / sha / "verification.json"
    saved_receipt = receipt.read_bytes()
    receipt.write_text("changed")
    execute("verify", error="changed private record")
    receipt.unlink()
    execute("verify", error="changed private record")
    receipt.write_bytes(saved_receipt)
    execute("verify")
    print("PASS same-release directory repair requires intact receipt")
    registry.write_text(json.dumps(legacy))
    conversion = propose()
    assert "# Migration plan" in conversion and "Source schema — 1" in conversion
    sha = conversion.split()[-1]
    execute()
    execute("verify")
    assert json.loads(registry.read_text()) == config
    archived = memory / f"configuration/revisions/{sha}/PROJECT.json"
    assert json.loads(archived.read_text()) == legacy
    archived.write_text("unexpected edit")
    execute("verify", error="changed private record")
    archived.write_text(json.dumps(legacy))
    execute("verify")
    assert snapshot() == prior
    print("PASS mandatory private schema 1 migration and snapshot drift rejection")
    print("PASS missing and future schema rejection, no fallback, repeat upgrade and local rule preservation")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory).resolve())
