"""Exercise managed upgrade and closeout through their public CLIs in a disposable workspace."""
from pathlib import Path
import subprocess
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
    flow = tmp / "flow"
    init(flow)
    template = flow / "PROJECT.template.md"
    template.write_text("| Field | Value | Evidence |\n")
    config = (SOURCE / "PROJECT.template.json").read_text()
    (flow / "PROJECT.template.json").write_text(config)
    (flow / "WORKFLOW.md").write_text("old")
    old = commit(flow)
    template.write_text(template.read_text() + "| Review destination | {{value}} | Evidence |\n")
    (flow / "WORKFLOW.md").write_text("updated")
    new = commit(flow)

    root = tmp / "workspace"
    root.mkdir()
    human = tmp / "human"
    init(human)
    (human / "paper").write_text("baseline")
    commit(human)
    repo = root / "research"
    run("git", "clone", "-q", human, repo)
    run("git", "-C", repo, "switch", "-qc", "session/upgrade")
    for folder in ["memory", "wiki"]:
        init(root / folder)
    (root / "tex-build").mkdir()
    baseline = run(sys.executable, SOURCE / "workflow_tools/research_state.py", human) + "\n"
    startup = root / "AGENTS.md"
    startup.write_text(baseline)
    (root / "memory/checkpoint.md").write_text(baseline)
    profile = repo / "PROJECT.md"
    registry = repo / "PROJECT.json"
    registry.write_text(config)
    profile.write_text(f"| Workflow source | at `{old}` | initial |\n")
    managed = repo / "WORKFLOW.md"
    managed.write_text("old")
    plan, closeout = tmp / "managed.json", tmp / "closeout.json"
    base_args = [sys.executable, SCRIPTS / "upgrade.py"]
    end_args = [sys.executable, SCRIPTS / "closeout.py"]

    def prepare():
        if plan.exists():
            plan.unlink()
        h = run(*base_args, "plan", root, plan, "--workflow", flow, "--release", new).split()[-1]
        run(*base_args, "apply", root, plan, "--sha256", h)
        return ["--human", human, "--workflow", flow, "--upgrade-plan", plan, "--upgrade-sha256", h]

    opts = prepare()
    run(*end_args, "plan", root, closeout, *opts, error="Review destination")
    assert old in profile.read_text() and not closeout.exists()
    profile.write_text(profile.read_text() + "| Review destination | local | researcher |\n")
    opts = prepare()
    managed.write_text("drift")
    run(*end_args, "plan", root, closeout, *opts, error="Unexpected file state")
    assert old in profile.read_text() and not closeout.exists()
    managed.write_text("updated")
    sha = run(*end_args, "plan", root, closeout, *opts).split()[-1]
    def apply(error=None):
        return run(*end_args, "apply", root, closeout, "--sha256", sha, error=error)
    startup.write_text(baseline + "local edit")
    apply("Unexpected file state")
    assert old in profile.read_text()
    startup.write_text(baseline)
    managed.write_text("another edit")
    apply("changed since planning")
    assert old in profile.read_text()
    managed.write_text("updated")
    (human / "paper").write_text("uncommitted")
    apply("Baseline mismatch")
    assert old in profile.read_text()
    (human / "paper").write_text("baseline")
    run(*end_args, "apply", root, closeout, "--sha256", "wrong", error="approved SHA-256")
    assert old in profile.read_text()
    assert "Files written: 1" in apply() and new in profile.read_text()
    assert "Files written: 0" in apply()
    run(*end_args, "verify", root, closeout, "--sha256", sha)
    closeout.unlink()
    opts = prepare()
    sha = run(*end_args, "plan", root, closeout, *opts).split()[-1]
    assert "Files written: 0" in apply()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory).resolve())
    print("PASS: closeout, required field, managed and record drift, baseline, wrong hash, retry, current workspace")
