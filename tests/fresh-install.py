"""Exercise the public fresh-install commands in isolated working directories."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
SCRIPT = SOURCE / "workflow_tools/manage-workspace/scripts/install.py"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "Fixture", "GIT_COMMITTER_NAME": "Fixture",
       "GIT_AUTHOR_EMAIL": "test@example.invalid", "GIT_COMMITTER_EMAIL": "test@example.invalid"}


def run(*args, error=None):
    p = subprocess.run(args, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    if error:
        assert p.returncode and error in p.stdout, p.stdout[-4000:]
    else:
        assert not p.returncode, p.stdout[-4000:]
    return p.stdout


def git(repo, *args):
    return run("git", "-C", repo, *args).strip()


def initialize(folder, branch):
    run("git", "init", "-qb", branch, folder)


def snapshot(repo):
    files = {}
    for path in repo.rglob("*"):
        rel = path.relative_to(repo)
        if rel.parts[0] == ".git":
            continue
        files[str(rel)] = (path.lstat().st_mode, os.readlink(path) if path.is_symlink()
                           else path.read_bytes() if path.is_file() else None)
    return files, git(repo, "ls-files", "--stage"), git(repo, "branch", "--show-current")


def detach_and_reproduce(tmp, root, flow, original, base):
    """Retire only the disposable management layer and rerun the research README."""
    recipient = tmp / "recipient"
    (root / "research").rename(recipient)
    root.rename(tmp / "retired workspace")
    flow.rename(tmp / "retired release")
    assert not root.exists() and not flow.exists()
    assert snapshot(recipient) == original
    home = tmp / "empty home"
    home.mkdir()
    env = dict(HOME=str(home), LC_ALL="C", PATH=os.pathsep.join(dict.fromkeys(
        [str(Path(shutil.which(k)).parent) for k in ("python3", "latexmk", "pdflatex", "pdftotext")]
        + ["/usr/bin", "/bin"])))

    def independent(*args):
        return subprocess.check_output(args, cwd=recipient, env=env, stderr=subprocess.STDOUT)

    blocks = (recipient / "README.md").read_text().split("~~~sh\n")[1:]
    compile_cmd, regenerate = [shlex.split(block.split("~~~")[0]) for block in blocks]
    (recipient / "mean.tex").unlink()
    independent(*regenerate)
    independent(*compile_cmd)
    assert b"5.00" in independent("pdftotext", tmp / "paper-output/paper.pdf", "-")
    assert git(recipient, "rev-parse", "HEAD") == base and snapshot(recipient) == original
    print("PASS detached installed checkout, regenerated input, compiled PDF, unchanged research")


def exercise(tmp, fixture=None, prepared=False):
    root, human = tmp / "workspace", tmp / "human"
    root.mkdir()
    if fixture:
        run("git", "clone", "-q", "--no-local", fixture, human)
        git(human, "switch", "-q", "-C", "main", "HEAD")
        for name in ("WORKFLOW.md", "AGENTS.md", "PROJECT.md", "PROJECT.json"):
            git(human, "rm", "--ignore-unmatch", "--", name)
    else:
        initialize(human, "main")
    if prepared:
        (human / ".gitignore").write_text("ignored/\n")
        (human / "README.txt").write_text("Run the independent study.")
        (human / "WORKFLOW.md").write_text("Research methods")
        shutil.copytree(SOURCE / "examples/standalone", human, dirs_exist_ok=True)
    if prepared or fixture:
        (human / "AGENTS.md").write_text("Preserve project-specific instructions.\n")
        (human / "PROJECT.md").write_text("# Existing decision\nUse the designated research series.\n")
        (human / "PROJECT.json").write_text("unrelated research format")
    else:
        (human / "README.txt").write_text("Independent replication instructions.")
    git(human, "add", ".")
    git(human, "commit", "-qm", "Prepare pre-install research")
    (human / "incoming").write_text("researcher's untracked input\n")
    target = {"manuscript": dict(source="paper.tex", pdf="paper.pdf")} if prepared else {}
    if fixture:
        path = "drafts/manuscript/illu_control_manuscript.tex"
        assert (human / path).is_file()
        target = {"manuscript": dict(source=path, pdf=path[:-4] + ".pdf")}
    fields = {k: "Synthetic researcher answer" for k in re.findall(r"{{(\w+)}}",
                                                                   (SOURCE / "PROJECT.template.md").read_text())}
    fields["tex_target_roles"] = "- manuscript: ICAB draft" if target else "None"
    choices = tmp / "choices.json"
    choices.write_text(json.dumps(dict(timezone="America/New_York", review="local", fields=fields, targets=target, registration_scope={key: [] for key in target})))
    if prepared:
        delivery = tmp/"external-pdfs"
        delivery.mkdir()
        portable = dict(version=1,profiles={"unicode":dict(engine="xelatex")},
                        bindings={"manuscript":dict(profile="unicode",pdf_root="delivery")})
        setup = json.loads(choices.read_text())
        setup.update(portable=portable,outputs={"delivery":str(delivery)})
        choices.write_text(json.dumps(setup))
    if not prepared and not fixture:
        choices.write_text(json.dumps(dict(timezone="America/New_York", review="local",
                                           fields={"human_owner": "Synthetic reviewer"})))
    storage = tmp / "human plans"
    storage.mkdir()
    artifact = storage / "plan.json"
    # Use a real committed local main release, including in feature-branch CI.
    flow = tmp / "release"
    run("git", "clone", "-q", "--no-local", SOURCE, flow)
    git(flow, "switch", "-q", "-C", "main", "HEAD")
    def preview(path, error=None):
        return run(sys.executable, SCRIPT, "plan", root, path, "--human", human, "--workflow", flow,
                   "--choices", choices, error=error)
    def execute(action, path, digest, error=None):
        return run(sys.executable, SCRIPT, action, root, path, "--sha256", digest, error=error)
    stale = tmp / "stale.json"
    output = preview(stale)
    assert "?? incoming" in output and not list(root.iterdir())
    git(human, "add", "incoming")
    git(human, "commit", "-qm", "Accept existing research first")
    execute("apply", stale, output.split()[-1], error="Source baseline changed")
    assert not list(root.iterdir())
    base = git(human, "rev-parse", "HEAD")
    repo = root / "research"
    if fixture or prepared:
        run("git", "clone", "-q", "--no-local", human, root / "research")
        initialize(root / "wiki", "literature")
        (root / "wiki/notes.md").write_text("Retain literature notes.")
        initialize(root / "memory", "checkpoints")
        (root / "memory/checkpoint.md").write_text("Retain earlier note.\n")
        git(root / "memory", "add", ".")
        git(root / "memory", "commit", "-qm", "Prior memory")
    if prepared:
        (root / "AGENTS.md").write_text("Preserve my private rules.")
        (root / "PROJECT.json").write_text('{"existing":true}')
        (repo / "ignored").mkdir()
        (repo / "ignored/state").write_bytes(b"prior")
        readme = repo / "README.txt"
        content = readme.read_bytes()
        mode = readme.stat().st_mode
        git(repo, "update-index", "--assume-unchanged", "README.txt")
        readme.write_bytes(b"hidden edit")
        assert not git(repo, "status", "--porcelain")
        preview(artifact, error="Tracked bytes differ")
        readme.write_bytes(content)
        readme.chmod(mode ^ 0o100)
        preview(artifact, error="Tracked type or mode")
        readme.chmod(mode)
        git(repo, "update-index", "--no-assume-unchanged", "README.txt")
        print("PASS hidden tracked bytes and mode rejected before planning")
    refs = git(repo, "show-ref") if repo.exists() else None
    original = snapshot(repo if repo.exists() else human)
    if not repo.exists():
        # New clones are private regardless of the canonical checkout's umask.
        files, index, branch = original
        original = ({k: (mode & ~0o077, data) for k, (mode, data) in files.items()}, index, branch)
    preview_text = preview(artifact)
    proposal = json.loads(artifact.read_bytes())["proposal"]
    assert proposal in preview_text and "{{" not in proposal and base in proposal
    assert git(flow, "rev-parse", "HEAD") in proposal
    artifact.chmod(0o444)
    storage.chmod(0o555)
    assert not os.access(storage, os.W_OK)
    assert not any(k.startswith("research/") for k in json.loads(artifact.read_text())["files"])
    (tmp / "preview.txt").write_text(preview_text)
    digest = preview_text.split()[-1]
    execute("apply", artifact, "wrong", error="approved SHA-256")
    if prepared:
        (repo / "ignored/state").write_bytes(b"changed")
        execute("apply", artifact, digest, error="Research checkout changed")
        assert not (root / ".workflow-install").exists()
        (repo / "ignored/state").write_bytes(b"prior")
    # Interrupt the private checkpoint commit.
    hooks = tmp / "hooks"
    hooks.mkdir()
    hook = hooks / "pre-commit"
    hook.write_text('#!/bin/sh\ncase "$PWD" in */memory) exit 1;; esac\n')
    hook.chmod(0o755)
    ENV.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.hooksPath", GIT_CONFIG_VALUE_0=str(hooks))
    try:
        execute("apply", artifact, digest, error="non-zero exit status")
    finally:
        for key in ["GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0"]:
            ENV.pop(key)
    repo = root / "research"
    assert git(repo, "rev-parse", "HEAD") == base and snapshot(repo) == original
    execute("apply", artifact, digest)
    memory_head = git(root / "memory", "rev-parse", "HEAD")
    assert "Installed files written: 0" in execute("apply", artifact, digest)
    report = execute("verify", artifact, digest)
    assert "Verified unchanged research baseline" in report and "git merge" not in report
    assert memory_head == git(root / "memory", "rev-parse", "HEAD")
    assert (root / "memory/checkpoint.md").read_text().count("— installation") == 1
    assert snapshot(repo) == original and git(repo, "rev-parse", "HEAD") == base
    assert git(repo, "branch", "--format=%(refname:short)") == "main"
    assert not git(repo, "status", "--porcelain")
    if not prepared and not fixture:
        assert set(original[0]) == {"README.txt", "incoming"}
    assert not list((repo / ".git").glob("workflow*"))
    assert (root / "WORKFLOW.md").read_bytes() == (flow / "WORKFLOW.md").read_bytes()
    assert (flow / "AGENTS.md").read_text() in (root / "AGENTS.md").read_text()
    assert base in (root / "PROJECT.md").read_text()
    config = json.loads((root / "PROJECT.json").read_text())
    assert config["schema_version"] == 2 and config["tex"]["targets"] == target
    if prepared:
        assert config["tex"]["portable"] == portable and not list(delivery.iterdir())
    if prepared or fixture:
        assert (repo / "PROJECT.json").read_text() == "unrelated research format"
    if prepared:
        assert config["existing"] and "Preserve my private rules." in (root / "AGENTS.md").read_text()
    for name in git(flow, "ls-files", "workflow_tools").splitlines():
        assert (root / name).read_bytes() == (flow / name).read_bytes()
    files = json.loads(artifact.read_bytes())["files"]
    for name in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md", "PROJECT.json",
                 "workflow_tools/research_state.py"):
        # A missing file differs from both the initial and installed states
        # when the plan integrated an existing profile.
        missing = "Drift" if prepared and name in ("AGENTS.md", "PROJECT.json") else "Unexpected file state"
        path = root / name
        before = path.read_bytes()
        assert before == files[name]["content"].encode()
        path.unlink()
        execute("verify", artifact, digest, error=missing)
        assert not path.exists()
        path.write_bytes(b"drift")
        execute("verify", artifact, digest, error="Drift")
        assert path.read_bytes() == b"drift"
        path.write_bytes(before)
        path.chmod(0o600)
    if prepared:
        # No working file changes in either probe.
        assert git(repo, "show-ref") == refs
        git(repo, "add", "-f", "--", "ignored/state")
        execute("verify", artifact, digest, error="Research checkout changed")
        assert git(repo, "ls-files", "ignored/state") == "ignored/state"
        git(repo, "restore", "--staged", "--", "ignored/state")
        git(repo, "tag", "probe", base)
        execute("verify", artifact, digest, error="Research checkout changed")
        assert git(repo, "rev-parse", "refs/tags/probe") == base
        git(repo, "tag", "-d", "probe")
        assert git(repo, "show-ref") == refs
    extra = repo / ("ignored/extra" if prepared else "untracked")
    extra.write_text("unexpected")
    execute("verify", artifact, digest, error="Research checkout changed")
    extra.unlink()
    execute("verify", artifact, digest)
    assert snapshot(repo) == original
    archive = root / "memory/plans/installations" / digest
    assert (archive / "installation.md").read_text() == proposal
    assert (archive / "installation.json").read_bytes() == artifact.read_bytes()
    receipt = json.loads((archive / "verification.json").read_bytes())
    assert receipt["plan_sha256"] == digest and receipt["verified"]
    assert len(git(root / "memory", "ls-files", "plans").splitlines()) == 3
    verify = (sys.executable, SCRIPT, "verify", root, "--sha256", digest)
    run(*verify)
    (archive / "installation.md").write_text("drift")
    run(*verify, error="changed installation archive")
    (archive / "installation.md").write_text(proposal)
    assert list(storage.iterdir()) == [artifact]
    assert (root / ".workflow-install").read_text() == digest
    assert not (root / ".codex").exists()
    for folder in ("test_space", "tex-build", "memory/inventory",
                   "memory/validation", "memory/provenance"):
        assert (root / folder).is_dir()
    for name in ("research", "wiki", "memory"):
        assert Path(git(root / name, "rev-parse", "--show-toplevel")) == root / name
    storage.chmod(0o755)
    if fixture or prepared:
        assert (root / "wiki/notes.md").read_text() == "Retain literature notes."
        assert (root / "memory/checkpoint.md").read_text().startswith("Retain earlier note.")
    assert not git(human, "status", "--porcelain") and git(human, "rev-parse", "HEAD") == base
    if prepared:
        detach_and_reproduce(tmp, root, flow, original, base)
    print("PASS:", "prepared" if prepared else "fresh", "baseline, read-only plans, interruption, "
          "retry, private profiles, pinned tools, drift checks, unchanged checkout")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--icab", type=Path)
    parser.add_argument("--trial", type=Path)
    args = parser.parse_args()
    if args.trial:
        args.trial.mkdir()
        exercise(args.trial.resolve(), args.icab)
    else:
        with tempfile.TemporaryDirectory() as directory:
            exercise(Path(directory).resolve(), args.icab)
        if not args.icab:
            with tempfile.TemporaryDirectory() as directory:
                exercise(Path(directory).resolve(), prepared=True)
