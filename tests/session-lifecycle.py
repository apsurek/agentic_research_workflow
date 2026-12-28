"""End-to-end session lifecycle checks. All mutations occur in disposable repositories."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parents[1] / "workflow_tools"
sys.path.insert(0, str(TOOLS))
from workspace import instructions, sections
SESSION = TOOLS / "check-baseline/scripts/session.py"


def run(*args, cwd=None, error=None):
    proc = subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if error:
        assert proc.returncode and error in proc.stdout, proc.stdout
    else:
        assert proc.returncode == 0, proc.stdout
    return proc.stdout.strip()


def git(repo, *args):
    return run("git", "-C", repo, *args)


def init(repo, branch):
    run("git", "init", "-qb", branch, repo)
    git(repo, "config", "user.email", "session@example.invalid")
    git(repo, "config", "user.name", "Session test")


def test(tmp):
    human, root = tmp / "human", tmp / "workspace"
    root.mkdir()
    repo, mem = root / "research", root / "memory"
    init(human, "main")
    git(human, "commit", "-qm", "start", "--allow-empty")
    run("git", "clone", "-q", human, repo)
    init(mem, "checkpoints")
    init(root / "wiki", "literature")
    for name in ("test_space", "tex-build", "workflow_tools"):
        (root / name).mkdir()
    (root / "PROJECT.json").write_bytes((TOOLS.parent / "PROJECT.template.json").read_bytes())
    for name in ("PROJECT.md", "WORKFLOW.md"):
        (root / name).write_text("fixture")
    log = mem / "checkpoint.md"
    baseline = run(sys.executable, TOOLS / "research_state.py", human) + "\n"
    log.write_text(baseline)
    startup = root / "AGENTS.md"
    startup.write_text(instructions(canonical="canonical", local="private rules",
                        startup=f"Canonical human checkout: {human}\n" + baseline))
    git(mem, "add", ".")
    git(mem, "commit", "-qm", "baseline")
    (mem / "other").write_text("keep staged")
    git(mem, "add", "other")
    def session(action, *args, error=None):
        return run(sys.executable, SESSION, action, "--human", human, *args, cwd=repo, error=error)
    def opening(name, *args, error=None):
        return session("open", name, "--objective", "review", "--criterion", "verified",
                       "--timezone", "America/New_York", *args, error=error)
    git(human, "commit", "--allow-empty", "-qm", "advance")
    base = git(human, "rev-parse", "HEAD")
    (human / "user-work").write_text("keep")
    opening("one", error="uncommitted work")
    (human / "user-work").unlink()
    (repo / "user-work").write_text("keep")
    opening("one", error="Preserve uncommitted work")
    assert (repo / "user-work").read_text() == "keep"
    (repo / "user-work").unlink()
    # Simulate process interruption after branch creation, before memory commit.
    hook = mem / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    opening("one", error="non-zero exit status")
    hook.unlink()
    intent = mem / "runtime/session-opening.json"
    assert intent.is_file() and not (repo / ".git/workflow-session-opening.json").exists()
    opening("other", error="interrupted opening")
    opening("one")
    assert not intent.exists()
    blocks = sections(startup.read_text())
    assert blocks["local"] == "private rules" and base in blocks["startup"]
    run(sys.executable, TOOLS / "research_state.py", human, "--workspace", root, cwd=tmp)
    run(sys.executable, SESSION, "resume", "--human", human, "--workspace", root, cwd=tmp)
    opening("one")
    assert git(repo, "rev-parse", "HEAD") == base
    assert log.read_text().count('"kind": "start"') == 1
    assert git(mem, "diff", "--cached", "--name-only") == "other"
    assert git(mem, "ls-tree", "--name-only", "HEAD") == "checkpoint.md"
    notes = tmp / "notes"
    notes.write_text("First step passed the draft check; next inspect the appendix.")
    session("checkpoint", "step", "--notes", notes)
    session("checkpoint", "step", "--notes", notes)
    assert log.read_text().count('"kind": "step"') == 1
    saved = log.read_bytes()
    memory_head = git(mem, "rev-parse", "HEAD")
    assert notes.read_text() in session("resume")
    assert notes.read_text() in session("checkpoint")
    (human / "user-work").write_text("pending")
    session("resume", error="uncommitted work")
    (human / "user-work").unlink()
    assert log.read_bytes() == saved and git(mem, "rev-parse", "HEAD") == memory_head
    # Historical timed entries are still readable on resume.
    lines = log.read_text().splitlines()
    old = json.loads(lines[-1].removeprefix("Session record: "))
    old.update(time="2020-01-01T00:00:00-05:00", kind="two-hour")
    with log.open("a") as stream:
        stream.write(f"\n### {old['time']} — two-hour\nLegacy notes\nSession record: {json.dumps(old)}\n")
    assert "Legacy notes" in session("resume")
    notes.write_text("Final appendix check passed; ready for review.")
    session("checkpoint", "end", "--notes", notes)
    session("checkpoint", "end", "--notes", notes)
    assert log.read_text().count(notes.read_text()) == 1
    assert "Session closed" in session("resume")
    assert log.read_text().count('"kind": "end"') == 1
    stale = repo / ".git/workflow-session-opening.json"
    stale.write_text("legacy")
    opening("two", error="legacy session-opening")
    assert stale.read_text() == "legacy"
    stale.unlink()
    opening("two", "--depends-on", "session/one")
    assert "retain session/one" in session("cleanup")
    session("checkpoint", "end", "--notes", notes)
    opening("three")
    preview = session("cleanup")
    assert "delete session/one" in preview and "retain session/three" in preview
    git(repo, "worktree", "add", "-q", tmp / "linked", "session/one")
    session("cleanup", "--delete", "session/one=" + base, error="worktree")
    git(repo, "worktree", "remove", tmp / "linked")
    git(repo, "branch", "-f", "session/one", "HEAD^")
    session("cleanup", "--delete", "session/one=" + base, error="tip changed")
    git(repo, "branch", "-f", "session/one", base)
    session("cleanup", "--delete", "session/one=" + base)
    assert "session/one" not in git(repo, "branch", "--list")
    # A closed proposal at a commit absent from main remains available for review.
    git(repo, "-c", "user.name=T", "-c", "user.email=t@example.invalid",
        "commit", "-qm", "pending", "--allow-empty")
    session("checkpoint", "end", "--notes", notes)
    opening("four")
    assert "closing head outside accepted main" in session("cleanup")
    git(repo, "branch", "session/legacy", base)
    with log.open("a") as stream:
        stream.write(f"\n2026-12-05 01:00 EST — Close. Branch session/legacy at {base[:12]} pending review.\n")
    git(mem, "commit", "-qm", "Historical checkpoint", "--only", "--", "checkpoint.md")
    assert "delete session/legacy" in session("cleanup")
    assert "retain session/legacy" in session("cleanup", "--keep", "session/legacy")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        test(Path(directory).resolve())
    print("PASS: clean advance, dirty checkouts, interrupted opening, staged isolation, step checkpoints, resume, final-step closure, protected cleanup")
