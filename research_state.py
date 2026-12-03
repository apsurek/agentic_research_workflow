"""Read a local human main checkout and optionally compare two checkpoint records."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys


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
    lines = path.read_text().splitlines()
    for i in reversed(range(len(lines) - 1)):
        if lines[i].startswith("Research main: ") and lines[i + 1].startswith("Research workspace SHA-256: "):
            return lines[i:i + 2]
    raise ValueError(f"No complete baseline in {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("human_checkout", type=Path)
    parser.add_argument("--check", nargs=2, type=Path, metavar=("AGENTS", "CHECKPOINT"))
    args = parser.parse_args()
    observed = snapshot(args.human_checkout.resolve())
    print(*observed, sep="\n")
    if args.check and any(recorded(path) != observed for path in args.check):
        print("PAUSE. Research state or baseline records differ. Ask the human before refreshing.")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"PAUSE. Research state unavailable: {error}")
