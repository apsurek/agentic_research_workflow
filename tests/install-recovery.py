"""Fresh installations only in disposable repositories with synthetic approvals."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
INSTALL = SOURCE / "workflow_tools/manage-workspace/scripts/install.py"
ENV = dict(os.environ, GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
           GIT_AUTHOR_EMAIL="fixture@example.org", GIT_COMMITTER_EMAIL="fixture@example.org")
# Deny access even if running as an owner with permission to create the directory.
DRIVER = """
import os, runpy, sys
from pathlib import Path
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).parent))
def deny(event, args):
    if event in ('open', 'os.mkdir', 'os.chmod', 'os.remove', 'os.rename', 'os.listdir'):
        if any('.codex' in Path(x).parts for x in args if isinstance(x, str)):
            raise PermissionError('protected .codex')
sys.addaudithook(deny)
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def run(*args, mask=0o022, error=None, env=ENV):
    p = subprocess.run(args, text=True, capture_output=True, umask=mask, env=env)
    output = p.stdout + p.stderr
    assert (p.returncode != 0 and error in output) if error else p.returncode == 0, output[-1200:]
    return output


def git(repo, *args):
    return run("git", "--no-optional-locks", "-C", repo, *args).strip()


def snapshot(root):
    return {str(f.relative_to(root)): (f.lstat().st_mode, hashlib.sha256(f.read_bytes()).hexdigest()
            if f.is_file() else None) for f in root.rglob("*")}


def refuse_without_writes(root, cmd, reason):
    before = snapshot(root)
    run(*cmd, error=reason)
    assert snapshot(root) == before


def unsafe_evidence(root, path, cmd):
    path.chmod(0o644)
    refuse_without_writes(root, cmd, "Unsafe private file")
    path.chmod(0o600)
    alias = root.parent / "second-name"
    os.link(path, alias)
    refuse_without_writes(root, cmd, "Unsafe private file")
    alias.unlink()


def exercise(base, stage):
    root, human, flow = (base / n for n in ("workspace", "human", "workflow"))
    root.mkdir()
    run("git", "init", "-qb", "main", human)
    (human / "file").write_text("original")
    (human / "bin").mkdir()
    (human / "bin/example").write_text("#!/bin/sh\n")
    (human / "bin/example").chmod(0o755)
    git(human, "add", ".")
    git(human, "commit", "-qm", "Research")
    run("git", "clone", "-q", "--no-local", SOURCE, flow)
    git(flow, "switch", "-qC", "main", "HEAD")
    choices = base / "choices"
    choices.write_text(json.dumps(dict(timezone="UTC", review="local", fields=dict(human_owner="Fixture"))))
    cmd = [sys.executable, "-B", "-c", DRIVER, INSTALL]
    options = ["--human", human, "--workflow", flow, "--choices", choices]
    first, second = base / "old.json", base / "replacement.json"
    marker = root / ".workflow-install"
    if stage == "commit":
        protected = root / ".codex"
        protected.mkdir()
        (protected / "preserve").write_text("user")
        protected.chmod(0o555)
        (root / "AGENTS.md").write_text("local rule")
    original = snapshot(human)
    token = run(*cmd, "plan", root, first, *options, mask=0o022).split()[-1]
    assert first.stat().st_mode & 0o777 == 0o600
    if stage == "legacy":
        # Model the old installer taking a 022 preview then cloning under 077.
        run("git", "clone", "-q", "--no-local", human, root / "research", mask=0o077)
        preview = base / "legacy-preview"
        run("git", "clone", "-q", "--no-local", human, preview, mask=0o022)
        sys.path.insert(0, str(INSTALL.parent))
        from install import fingerprint
        prior_plan = json.loads(first.read_bytes())
        prior_plan.update(version="fresh-3", research_digest=fingerprint(preview))
        assert prior_plan["research_digest"] != fingerprint(root / "research")
        first.write_text(json.dumps(prior_plan))
        token = hashlib.sha256(first.read_bytes()).hexdigest()
    first.chmod(0o400)
    raw = first.read_bytes()
    memory = root / "memory"
    archive = memory / "plans/installations" / token
    if stage != "commit":
        marker.write_text(token)
        marker.chmod(0o600)
    else:
        hooks = base / "hooks"
        hooks.mkdir()
        hook = hooks / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        env = dict(ENV, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.hooksPath",
                   GIT_CONFIG_VALUE_0=str(hooks))
        run(*cmd, "apply", root, first, "--sha256", token, mask=0o077,
            error="non-zero exit status", env=env)
        assert (archive / "verification.json").is_file()
        (root / "wiki/note").write_text("preserve")
        (memory / "local").write_text("unrelated staged work")
        git(memory, "add", "local")
        (memory / "local").write_text("also unstaged")
        research = snapshot(root / "research")
        wiki = snapshot(root / "wiki")
        prior = snapshot(archive)
    with (flow / "WORKFLOW.md").open("a") as stream:
        stream.write("\nNew release\n")
    git(flow, "commit", "-qam", "Advance main")
    run(*cmd, "apply", root, first, "--sha256", token, error="Source baseline changed")
    plan = [*cmd, "plan", root, second, *options, "--supersede", token]
    if stage != "commit":
        run(*plan, error="Missing or changed approved plan")
        plan += ["--previous-plan", first]
    else:
        unsafe_evidence(root, archive / "installation.json", plan)
        # Force stale Git stat metadata even on filesystems with coarse time.
        os.utime(archive / "installation.json", (1000000000, 1000000000))
        path = root / "AGENTS.md"
        old = path.read_bytes()
        path.write_text("user edit")
        run(*plan, error="reconcile local changes")
        assert path.read_text() == "user edit"
        path.write_bytes(old)
    before = snapshot(root)
    new = run(*plan, mask=0o077).split()[-1]
    assert new != token and new == hashlib.sha256(second.read_bytes()).hexdigest()
    assert token in json.loads(second.read_bytes())["proposal"]
    run(*cmd, "apply", root, second, "--sha256", token, error="approved SHA-256")
    run(*cmd, "verify", root, second, "--sha256", new, error="not started")
    assert snapshot(root) == before
    apply = [*cmd, "apply", root, second, "--sha256", new]
    if stage == "commit":
        path.write_text("later edit")
        run(*apply, error="Drift before installation")
        assert path.read_text() == "later edit" and marker.read_text() == token
        path.write_bytes(old)
        unsafe_evidence(root, marker, apply)
        unsafe_evidence(root, archive / "installation.md", apply)
        fault = apply.copy()
        stop = ("    if event == 'os.rename' and str(args[1]).endswith('/verification.json'): "
                "raise RuntimeError('fixture interrupted replacement')")
        fault[3] = DRIVER.replace("def deny(event, args):", "def deny(event, args):\n" + stop)
        run(*fault, error="fixture interrupted replacement")
        checkpoint = memory / "checkpoint.md"
        staged = json.loads(raw)["files"]["memory/checkpoint.md"]["content"].encode()
        working = json.loads(second.read_bytes())["files"]["memory/checkpoint.md"]["content"].encode()
        assert checkpoint.read_bytes() == working and marker.read_text() == new
        assert subprocess.check_output(["git", "-C", memory, "show", ":checkpoint.md"]) == staged
        unsafe_evidence(root, archive / "verification.json", apply)
        checkpoint.write_bytes(working + b"x")
        refuse_without_writes(root, apply, "Drift before installation")
        checkpoint.write_bytes(staged + b"x")
        git(memory, "add", "checkpoint.md")
        checkpoint.write_bytes(working)
        refuse_without_writes(root, apply, "Preserve staged private changes")
        checkpoint.write_bytes(staged)
        git(memory, "add", "checkpoint.md")
        checkpoint.write_bytes(working)
        run(*fault, error="fixture interrupted replacement")
        print("PASS repeated interruption, exact index and working checks, private archive guards")
    run(*apply, mask=0o022)
    verify = [*cmd, "verify", root, "--sha256", new]
    for mask in (0o022, 0o077):
        run(*verify, mask=mask)
    assert "Installed files written: 0" in run(*apply, mask=0o077)
    saved = memory / "plans/installations" / new
    assert (saved / "superseded.sha256").read_text() == token
    assert first.read_bytes() == raw and marker.read_text() == new
    assert snapshot(human) == original
    if stage == "commit":
        unsafe_evidence(root, archive / "installation.json", verify)
        assert git(memory, "show", ":local") == "unrelated staged work"
        assert (memory / "local").read_text() == "also unstaged"
        assert prior == snapshot(archive) and research == snapshot(root / "research")
        assert wiki == snapshot(root / "wiki") and (protected / "preserve").read_text() == "user"
        assert git(memory, "diff", "--cached", "--name-only") == "local"
        assert (root / "AGENTS.md").read_text().count("local rule") == 1
        protected.chmod(0o755)
    else:
        assert not (root / ".codex").exists()
    if stage != "commit":
        assert json.loads((saved / "installation.json").read_bytes())["recovery"]["original"].encode() == raw
    for file in (marker, *saved.iterdir()):
        assert file.stat().st_mode & 0o777 == 0o600
    receipt = saved / "verification.json"
    receipt.chmod(0o644)
    run(*verify, error="Unsafe private file")
    receipt.chmod(0o600)
    profile = root / "PROJECT.json"
    profile.chmod(0o644)
    run(*verify, error="Unsafe private file")
    profile.chmod(0o600)
    program = root / "research/bin/example"
    assert program.stat().st_mode & 0o777 == 0o700
    program.chmod(0o600)
    run(*verify, error="Research checkout changed")
    program.chmod(0o700)
    git(flow, "commit", "--allow-empty", "-qm", "Another advance")
    run(*cmd, "plan", root, base / "third", *options, "--supersede", new, error="use upgrade")
    print("PASS", stage, "protected .codex, mixed umasks, fresh approval, drift and preservation")


for stage in ("legacy", "early", "commit"):
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(folder).resolve(), stage)
