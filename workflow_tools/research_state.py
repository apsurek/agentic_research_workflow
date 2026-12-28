"""Read a local human main checkout and optionally compare two checkpoint records."""
import argparse
from datetime import datetime
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True


def snapshot(root):
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", "-C", root, *args])

    if git("rev-parse", "--show-prefix").strip() or git("symbolic-ref", "HEAD").strip() != b"refs/heads/main":
        raise ValueError("Select the root of the human checkout with main checked out.")

    main = git("rev-parse", "refs/heads/main").decode().strip()
    digest = hashlib.sha256()

    def field(value):
        digest.update(len(value).to_bytes(8, "big"))
        digest.update(value)

    index = git("ls-files", "--stage", "-z")
    field(index)
    names = set(git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0"))
    for name in sorted(names - {b""}):
        path = root / os.fsdecode(name)
        field(name)
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            field(b"missing")
            continue
        if stat.S_ISLNK(mode):
            field(b"symlink")
            field(os.fsencode(os.readlink(path)))
        elif stat.S_ISREG(mode):
            field(b"executable" if mode & stat.S_IXUSR else b"file")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(chunk)
            field(content.digest())
        else:
            raise ValueError(f"Unsupported entry (including nested repositories): {path}")
    if git("rev-parse", "HEAD").decode().strip() != main or git("ls-files", "--stage", "-z") != index:
        raise ValueError("Human checkout changed during the scan. Retry when idle.")
    return [f"Research main: {main}", f"Research workspace SHA-256: {digest.hexdigest()}"]


def recorded(path):
    text = path.read_text()
    if path.name == "AGENTS.md" and text.startswith("<!-- begin canonical -->"):
        from workspace import sections
        text = sections(text)["startup"]
    lines = text.splitlines()
    for i in reversed(range(len(lines) - 1)):
        if lines[i].startswith("Research main: ") and lines[i + 1].startswith("Research workspace SHA-256: "):
            return lines[i:i + 2]
    raise ValueError(f"No complete baseline in {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("human_checkout", type=Path)
    parser.add_argument("--workspace", type=Path, help="Check this workspace's private baseline records")
    parser.add_argument("--check", nargs=2, type=Path, metavar=("AGENTS", "CHECKPOINT"))
    parser.add_argument("--accept-clean-advance", action="store_true",
                        help="record a verified clean fast-forward in the two workspace records")
    args = parser.parse_args()
    if args.workspace is not None or args.check:
        from workspace import Workspace
        ws = Workspace.open(args.workspace, start=args.check[0].absolute().parent if args.check else None)
        pair = ws.baseline_records(args.human_checkout)
        if args.check and tuple(p.absolute() for p in args.check) != pair:
            parser.error("Expected the workspace AGENTS.md and memory/checkpoint.md")
        args.check = pair
    if args.accept_clean_advance and not args.check:
        parser.error("--accept-clean-advance requires --check")
    root = args.human_checkout.resolve()
    observed = snapshot(root)
    print(*observed, sep="\n")
    if not args.check:
        return 0
    priors = [recorded(path) for path in args.check]
    if all(prior == observed for prior in priors):
        return 0
    if not args.accept_clean_advance or ws.config.get("baseline_policy") == "confirm":
        print("PAUSE. Recorded baseline differs.")
        return 1

    git = ["git", "--no-optional-locks", "-C", root]
    status = subprocess.check_output(git + ["status", "--porcelain=v1", "-z",
                                            "--untracked-files=all", "--ignore-submodules=none"])
    if status:
        print("PAUSE. Canonical checkout has uncommitted work. Confirm before refreshing.")
        return 1
    current = observed[0].split()[-1]
    # A retry can finish an interrupted refresh if one record already matches.
    previous = [prior for prior in priors if prior != observed]
    if any(prior != previous[0] for prior in previous):
        raise ValueError("Conflicting baseline records. Reconcile the checkpoint history.")
    old = previous[0][0].split()[-1]
    if old == current or subprocess.run(git + ["merge-base", "--is-ancestor", old, current]).returncode:
        raise ValueError("No verifiable main advance. Inspect the recorded revision and history.")
    if snapshot(root) != observed:
        raise ValueError("Checkout changed during verification. Retry.")
    for path in args.check:
        if path.resolve() == root or root in path.resolve().parents:
            raise ValueError("Baseline records must be outside the canonical checkout.")
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    for path, prior in zip(args.check, priors):
        if prior != observed:
            entry = f"\n{stamp} — Accepted clean main advance from {old}.\n" + "\n".join(observed) + "\n"
            text = path.read_text()
            if path == args.check[0] and text.startswith("<!-- begin canonical -->"):
                from workspace import instructions, sections
                blocks = sections(text)
                blocks["startup"] += entry
                text = instructions(**blocks)
            else:
                text += entry
            with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
                temp = Path(stream.name)
                try:
                    stream.write(text)
                    stream.close()
                    temp.chmod(path.stat().st_mode & 0o777)
                    os.replace(temp, path)
                finally:
                    temp.unlink(missing_ok=True)
    print("Accepted clean canonical main advance. Commit the refreshed memory checkpoint.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"PAUSE. Research state unavailable: {error}")
