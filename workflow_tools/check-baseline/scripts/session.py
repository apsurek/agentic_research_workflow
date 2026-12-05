"""Manage local research sessions from the workspace root."""
import argparse
from collections import defaultdict
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

PREFIX = "Session record: "
HASH = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"


def git(repo, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", repo, *args],
                                   text=True).rstrip("\n")


def events(text):
    return [json.loads(line[len(PREFIX):]) for line in text.splitlines() if line.startswith(PREFIX)]


def atomic_write(path, text):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            if path.exists():
                tmp.chmod(path.stat().st_mode & 0o777)
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def commit_log(memory):
    if git(memory, "status", "--porcelain", "--", "checkpoint.md"):
        git(memory, "commit", "--only", "-m", "Record research session checkpoint", "--", "checkpoint.md")


def append(log, event, detail, baseline):
    entry = (f"\n### {event['time']} — {event['kind']}\n" + "\n".join(baseline) +
             f"\nBranch: {event['branch']}\nSession base: {event['base']}\nHead: {event['head']}\n"
             + detail.rstrip() + "\n" + PREFIX + json.dumps(event, sort_keys=True) + "\n")
    if any(line.startswith(PREFIX) or line.startswith("Research main:") for line in detail.splitlines()):
        raise ValueError("Checkpoint notes contain a reserved record marker")
    atomic_write(log, log.read_text() + entry)
    commit_log(log.parent)


def ancestor(repo, head, base):
    code = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", head, base]).returncode
    if code not in (0, 1):
        raise ValueError(f"Could not verify ancestry for {head}")
    return code == 0


def handoffs(repo, files):
    evidence = defaultdict(set)
    sources = {str(repo)}
    origin = subprocess.run(["git", "-C", repo, "remote", "get-url", "origin"], capture_output=True, text=True)
    if origin.returncode == 0:
        sources.add(str((repo / origin.stdout.strip()).resolve()))
    for file in files:
        match = re.search(r"are available in the Git repository at:\n\n  (.+) (session/\S+)\n\n"
                          r"for you to fetch changes up to (" + HASH + r"):", file.read_text())
        if not match or match[1] not in sources:
            raise ValueError(f"Unrecognized local handoff or source: {file}")
        evidence[match[2]].add(match[3])
    return evidence


def cleanup(repo, base, log, args):
    text = log.read_text()
    history = events(text)
    latest = {e["branch"]: e for e in history}
    protected = set(args.keep)
    for event in latest.values():
        if event["kind"] != "end" or not ancestor(repo, event["head"], base):
            protected.update(event["dependencies"])
    evidence = handoffs(repo, args.handoff)
    # Older private checkpoints sometimes pair a branch explicitly with its closing tip.
    for line in text.splitlines():
        if "— Close." in line:
            for branch, short in re.findall(r"\bBranch (session/[^\s]+) at ([0-9a-f]{7,64})\b", line):
                resolved = subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "--quiet",
                                           short + "^{commit}"], capture_output=True, text=True)
                if resolved.returncode == 0:
                    evidence[branch].add(resolved.stdout.strip())
    requested = set(getattr(args, "delete", []))
    listing = git(repo, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/session/")
    for line in listing.splitlines():
        branch, tip = line.split()
        ref = "refs/heads/" + branch
        record = latest.get(branch)
        closed = {record["head"]} if record and record["kind"] == "end" else evidence[branch]
        if "branch " + ref in git(repo, "worktree", "list", "--porcelain").splitlines():
            reason = "checked out in a worktree"
        elif branch in protected:
            reason = "needed by a session or pending review"
        elif record and record["kind"] != "end":
            reason = "session still open"
        elif closed != {tip}:
            reason = "closing evidence absent, ambiguous, or tip changed"
        elif not ancestor(repo, tip, base):
            reason = "closing head outside accepted main"
        else:
            reason = ""
        print(f"{'retain' if reason else 'delete'} {branch} {tip} — {reason or 'documented closing head accepted on main'}")
        token = branch + "=" + tip
        if token in requested:
            if reason:
                raise ValueError(f"Retained {branch}: {reason}")
            # Compare-and-delete prevents a moved tip from being removed.
            git(repo, "update-ref", "--no-deref", "-d", ref, tip)
            requested.remove(token)
            print(f"Deleted {branch}")
    if requested:
        raise ValueError("Branch absent or tip changed: " + ", ".join(sorted(requested)))


def open_session(repo, log, args, base, baseline, now, history):
    branch = "session/" + args.name
    git(repo, "check-ref-format", "refs/heads/" + branch)
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError(f"Preserve uncommitted work in {repo}; open in an independent clone")
    intent = Path(git(repo, "rev-parse", "--absolute-git-dir")) / "workflow-session-opening.json"
    data = dict(branch=branch, base=base, objective=args.objective, criterion=args.criterion,
                dependencies=sorted(set(args.depends_on)), zone=args.timezone)
    previous = [e for e in history if e["branch"] == branch]
    current = git(repo, "branch", "--show-current")
    if intent.exists() and json.loads(intent.read_text()) != data:
        raise ValueError("An interrupted opening needs reconciliation before starting another session")
    if previous:
        if previous[-1]["kind"] == "end" or current != branch or previous[0]["opening"] != data:
            raise ValueError("Session name already used; select a fresh name")
        commit_log(log.parent)
    else:
        refs = git(repo, "for-each-ref", "--format=%(refname)", "refs/heads/" + branch).splitlines()
        if "refs/heads/" + branch in refs:
            if not intent.exists() or current != branch or git(repo, "rev-parse", "HEAD") != base:
                raise ValueError("Branch name already in use")
        else:
            atomic_write(intent, json.dumps(data))
            git(repo, "switch", "-c", branch, base)
        event = dict(branch=branch, base=base, head=base, kind="start", time=now.isoformat(),
                     opening=data, dependencies=data["dependencies"])
        append(log, event, f"Objective and scope: {args.objective}\nAcceptance criterion: {args.criterion}", baseline)
    intent.unlink(missing_ok=True)
    print(f"Opened {branch} at {base}")
    cleanup(repo, base, log, args)


def checkpoint(repo, log, args, baseline, history):
    branch = git(repo, "branch", "--show-current")
    rows = [e for e in history if e["branch"] == branch]
    if not rows:
        raise ValueError("No opening checkpoint for the current branch")
    last = rows[-1]
    if args.action == "resume" or not args.kind:
        # Locate the entry by its closing record, even when other branches have
        # since appended checkpoints or the notes contain Markdown headings.
        text = log.read_text()
        for match in reversed(list(re.finditer(r"^Session record: (.+)$", text, re.M))):
            if json.loads(match[1]) == last:
                heading = f"### {last['time']} — {last['kind']}"
                start = text.rfind("\n" + heading + "\n", 0, match.start())
                if start < 0:
                    raise ValueError("Review checkpoint.md: entry heading and session record differ")
                print(text[start:match.start()].strip())
                break
        if last["kind"] == "end":
            print("Session closed; open a fresh branch for new work")
        return
    now = datetime.now(ZoneInfo(rows[0]["opening"]["zone"]))
    if not args.notes:
        raise ValueError("Supply --notes with work, checks, decisions and next action")
    detail = args.notes.read_text()
    if not detail.strip():
        raise ValueError("Checkpoint notes are empty")
    signature = hashlib.sha256(detail.encode()).hexdigest()
    head = git(repo, "rev-parse", "HEAD")
    if (last["kind"], last["head"], last.get("notes_hash")) == (args.kind, head, signature):
        commit_log(log.parent)
        print("Checkpoint already recorded")
        return
    if last["kind"] == "end":
        raise ValueError("Session closed; open a fresh session")
    event = dict(branch=branch, head=head, base=last["base"], kind=args.kind, time=now.isoformat(),
                 notes_hash=signature, dependencies=last["dependencies"])
    append(log, event, detail, baseline)


def run(args):
    root = Path.cwd().resolve()
    repo, memory = root / "research", root / "memory"
    log = memory / "checkpoint.md"
    human = args.human.resolve()
    if len({human, repo, memory}) != 3:
        raise ValueError("Expected separate human, research and memory checkouts")
    common_dirs = set()
    for path in (human, repo, memory):
        if Path(git(path, "rev-parse", "--show-toplevel")) != path or path.resolve() != path:
            raise ValueError(f"Expected checkout root: {path}")
        common_dirs.add((path / git(path, "rev-parse", "--git-common-dir")).resolve())
    if len(common_dirs) != 3:
        raise ValueError("Expected independent Git repositories")
    if git(memory, "branch", "--show-current") != "checkpoints":
        raise ValueError("Select the private checkpoints branch in memory/")
    git(memory, "ls-files", "--error-unmatch", "checkpoint.md")
    startup = root / "AGENTS.md"
    if any(p.resolve() != p for p in (log, startup)):
        raise ValueError("Expected ordinary workspace baseline records")
    helper = Path(__file__).resolve().parents[2] / "research_state.py"
    if not helper.exists():
        helper = root / "research_state.py"
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        cmd = [sys.executable, helper, human, "--check", startup, log]
        if args.action != "cleanup":
            cmd.append("--accept-clean-advance")
        outcome = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
        print(outcome.stdout, end="")
        outcome.check_returncode()
        if "Accepted clean canonical main advance." in outcome.stdout:
            commit_log(memory)
        # The helper has just verified these two adjacent baseline lines.
        baseline = re.findall(r"^Research main: ([0-9a-f]+)\nResearch workspace SHA-256: ([0-9a-f]+)$",
                              log.read_text(), re.M)[-1]
        base = baseline[0]
        lines = ["Research main: " + base, "Research workspace SHA-256: " + baseline[1]]
        history = events(log.read_text())
        if args.action in ("resume", "checkpoint"):
            checkpoint(repo, log, args, lines, history)
            return
        if args.action == "open":
            git(repo, "fetch", "--no-tags", str(human), "refs/heads/main")
            if git(repo, "rev-parse", "FETCH_HEAD") != base:
                raise ValueError("Canonical main moved during fetch; retry")
            open_session(repo, log, args, base, lines, datetime.now(ZoneInfo(args.timezone)), history)
        else:
            if git(memory, "status", "--porcelain", "--", "checkpoint.md"):
                raise ValueError("Commit the pending checkpoint before cleanup")
            cleanup(repo, base, log, args)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("open", "resume", "checkpoint", "cleanup"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--human", required=True, type=Path)
        if name in ("open", "cleanup"):
            cmd.add_argument("--handoff", action="append", default=[], type=Path)
            cmd.add_argument("--keep", action="append", default=[])
        if name == "open":
            cmd.add_argument("name", help="unique session name without session/ prefix; reuse for retry")
            cmd.add_argument("--objective", required=True)
            cmd.add_argument("--criterion", required=True)
            cmd.add_argument("--timezone", required=True)
            cmd.add_argument("--depends-on", action="append", default=[])
        elif name == "cleanup":
            cmd.add_argument("--delete", action="append", default=[], metavar="BRANCH=FULL_HEAD")
        elif name == "checkpoint":
            cmd.add_argument("kind", choices=["step", "end"], nargs="?")
            cmd.add_argument("--notes", type=Path)
    run(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ZoneInfoNotFoundError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
