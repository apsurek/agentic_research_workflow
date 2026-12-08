"""Exercise the public fresh-install commands in isolated working directories."""
import argparse
import json
import os
from pathlib import Path
import re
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


def exercise(tmp, fixture):
    root, human = tmp / "workspace", tmp / "human"
    root.mkdir()
    if fixture:
        run("git", "clone", "-q", "--no-local", fixture, human)
        git(human, "switch", "-q", "-C", "main", "HEAD")
        for name in ("WORKFLOW.md", "AGENTS.md", "PROJECT.md", "PROJECT.json"):
            git(human, "rm", "--ignore-unmatch", "--", name)
    else:
        initialize(human, "main")
    (human / "AGENTS.md").write_text("Preserve project-specific instructions.\n")
    (human / "PROJECT.json").write_text('{"custom_setting": true}\n')
    (human / "PROJECT.md").write_text("# Existing decision\nUse the designated research series.\n")
    git(human, "add", ".")
    git(human, "commit", "-qm", "Prepare pre-install research")
    (human / "incoming").write_text("researcher's untracked input\n")
    target = {}
    if fixture:
        path = "drafts/draft_2/illu_control_draft2.tex"
        assert (human / path).is_file()
        target = {"manuscript": dict(source=path, pdf=path[:-4] + ".pdf")}
    fields = {k: "Synthetic researcher answer" for k in re.findall(r"{{(\w+)}}",
                                                                   (SOURCE / "PROJECT.template.md").read_text())}
    fields["tex_target_roles"] = "- manuscript: ICAB draft" if target else "None"
    choices = tmp / "choices.json"
    choices.write_text(json.dumps(dict(timezone="America/New_York", review="local", fields=fields, targets=target, registration_scope={key: [] for key in target})))
    artifact = tmp / "plan.json"
    # Use a real committed local main release, including in feature-branch CI.
    flow = tmp / "release"
    run("git", "clone", "-q", "--no-local", SOURCE, flow)
    git(flow, "switch", "-q", "-C", "main", "HEAD")
    def preview(path):
        return run(sys.executable, SCRIPT, "plan", root, path, "--human", human, "--workflow", flow,
                   "--choices", choices)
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
    if fixture:
        run("git", "clone", "-q", "--no-local", human, root / "research")
        initialize(root / "wiki", "literature")
        (root / "wiki/notes.md").write_text("Retain literature notes.")
        initialize(root / "memory", "checkpoints")
        (root / "memory/checkpoint.md").write_text("Retain earlier note.\n")
        git(root / "memory", "add", ".")
        git(root / "memory", "commit", "-qm", "Prior memory")
    preview_text = preview(artifact)
    (tmp / "preview.txt").write_text(preview_text)
    digest = preview_text.split()[-1]
    execute("apply", artifact, "wrong", error="approved SHA-256")
    # Interrupt during the memory commit, after the research proposal is committed.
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
    proposed = git(repo, "rev-parse", "HEAD")
    assert git(repo, "rev-parse", "HEAD^") == base
    execute("apply", artifact, digest)
    memory_head = git(root / "memory", "rev-parse", "HEAD")
    assert "Installed files written: 0" in execute("apply", artifact, digest)
    report = execute("verify", artifact, digest)
    (tmp / "verified.txt").write_text(report)
    assert "Objective: Install" in report and "git merge --ff-only" in report
    assert proposed == git(repo, "rev-parse", "HEAD")
    assert memory_head == git(root / "memory", "rev-parse", "HEAD")
    assert (root / "memory/checkpoint.md").read_text().count("Session record:") == 1
    assert "Preserve project-specific instructions." in (repo / "AGENTS.md").read_text()
    assert "Use the designated research series." in (repo / "PROJECT.md").read_text()
    config = json.loads((repo / "PROJECT.json").read_text())
    assert config["custom_setting"] and config["tex"]["targets"] == target
    if fixture:
        assert (root / "wiki/notes.md").read_text() == "Retain literature notes."
        assert (root / "memory/checkpoint.md").read_text().startswith("Retain earlier note.")
    assert not git(human, "status", "--porcelain") and git(human, "rev-parse", "HEAD") == base
    git(human, "fetch", str(repo), "session/workspace-install:refs/heads/review/workspace-install")
    git(human, "diff", "--check", base + "..review/workspace-install")
    git(human, "merge", "--ff-only", proposed)
    git(human, "branch", "-d", "review/workspace-install")
    print("PASS: stale input, reviewed setup, interrupted commit, single checkpoint, resume, repeat apply, local handoff")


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
