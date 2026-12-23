"""Plan, apply or verify an approved update of release-managed workspace files."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

sys.dont_write_bytecode = True
import inspect_workspace as inspect


def checked_path(root, rel):
    path = root / rel
    if (Path(rel).is_absolute() or ".." in Path(rel).parts or ".git" in Path(rel).parts
            or path.resolve() != path or root not in path.parents):
        raise ValueError(f"Unsafe destination: {rel}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a file: {rel}")
    return path


def state(path):
    return path.read_bytes() if path.exists() else None


def checkout(root):
    repo = root / "research"
    if Path(inspect.git(repo, "rev-parse", "--show-toplevel", check=True).stdout.decode().strip()) != repo:
        raise ValueError("Expected an independent research checkout")
    branch = inspect.git(repo, "branch", "--show-current", check=True).stdout.decode().strip()
    if not branch.startswith("session/"):
        raise ValueError("Open the intended upgrade session branch before planning")
    return [branch, inspect.resolve(repo, "HEAD")]


def make_plan(args):
    root = args.workspace.resolve(strict=True)
    repo = args.workflow.resolve(strict=True)
    skill = inspect.installed_skill_dir(root, args.skills_dir)
    if not skill.parts or skill.parts[0] in {"research", "memory", "wiki", ".git", "tex-build", "test_space"}:
        raise ValueError("Expected a dedicated workspace skill directory")
    profile = checked_path(root, "research/PROJECT.md").read_text()
    pins = re.findall(r"(?im)^\|\s*Workflow source[^|]*\|[^|\n]*?`([0-9a-f]{7,64})`", profile)
    old = inspect.resolve(repo, pins[0]) if len(pins) == 1 else None
    new = inspect.resolve(repo, args.release)
    if not old or not new:
        raise ValueError("Resolve the installed and proposed releases before planning")
    before, after = inspect.files(repo, old), inspect.files(repo, new)
    entries = {}
    for src in sorted(before.keys() | after.keys()):
        if src.startswith("PROJECT.template."):
            continue
        rel = str(inspect.destination(root, skill, src))
        path = checked_path(root, rel)
        previous, local, proposed = before.get(src), state(path), after.get(src)
        status = inspect.classify(previous, local, proposed)
        if status.startswith("conflict"):
            raise ValueError(f"Resolve {status} for {rel} before planning")
        if status == "both changed":
            merged = inspect.merge_preview(previous, local, proposed)
            if merged.returncode:
                raise ValueError(f"Resolve conflicting changes in {rel} before planning")
            result = merged.stdout
        else:
            result = proposed if local == previous else local
        entries[rel] = {"before": inspect.digest(local), "after": inspect.digest(result),
                        "status": status}
        if local != result:
            entries[rel]["content"] = None if result is None else result.decode()
            inspect.difference(local, result, rel, rel + " (planned)")
    guards = {p: inspect.digest(state(checked_path(root, p))) for p in
              ("AGENTS.md", "research/PROJECT.md", "research/PROJECT.json")}
    plan = {"version": 1, "workspace": str(root), "checkout": checkout(root),
            "installed": old, "release": new, "guards": guards, "files": entries}
    trial = inspect.trial_directory(root)
    print("Preserve test_space/" if trial.exists() else "Create test_space/")
    plan["trial_directory"] = True
    save_plan(root, args.plan, plan)


def save_plan(root, destination, plan):
    data = (json.dumps(plan, indent=2, ensure_ascii=False) + "\n").encode()
    dest = destination.resolve()
    if root in dest.parents:
        raise ValueError("Save the review plan outside the inspected workspace")
    with dest.open("xb") as stream:
        stream.write(data)
    print(f"Plan SHA-256: {inspect.digest(data)}")


def replace(path, data, mode):
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        temp.chmod(mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@contextmanager
def workspace_lock(root):
    # Lock the existing directory inode, without creating a lock file.
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def execute(args):
    data = args.plan.read_bytes()
    if inspect.digest(data) != args.sha256:
        raise ValueError("Plan differs from the approved SHA-256")
    plan = json.loads(data)
    root = args.workspace.resolve(strict=True)
    if plan["version"] != 1 or str(root) != plan["workspace"]:
        raise ValueError("Plan belongs to another workspace or version")
    with workspace_lock(root):
        count = apply_entries(root, plan, args.action == "verify")
    print(f"Verified managed files at {plan['release']}. Files written: {count}")


def apply_entries(root, plan, verify_only):
    if checkout(root) != plan["checkout"]:
        raise ValueError("Research branch or commit changed since planning")
    for rel, expected in plan["guards"].items():
        if inspect.digest(state(checked_path(root, rel))) != expected:
            raise ValueError(f"Project record changed since planning: {rel}")
    trial = inspect.trial_directory(root) if plan.get("trial_directory") else None
    if trial is not None and verify_only and not trial.is_dir():
        raise ValueError("Missing test_space directory")
    changes = []
    for rel, entry in plan["files"].items():
        path = checked_path(root, rel)
        current = state(path)
        if inspect.digest(current) == entry["after"]:
            continue
        if verify_only or inspect.digest(current) != entry["before"] or "content" not in entry:
            raise ValueError(f"Unexpected file state: {rel}")
        content = entry["content"]
        desired = content.encode() if content is not None else None
        if inspect.digest(desired) != entry["after"]:
            raise ValueError(f"Bad payload for {rel}")
        mode = stat.S_IMODE(path.stat().st_mode) if current is not None else 0o644
        changes.append((path, current, desired, mode))
    done = []
    try:
        for path, current, desired, mode in changes:
            if state(path) != current:
                raise ValueError(f"File changed during apply: {path}")
            replace(path, desired, mode)
            done.append((path, current, mode))
        for rel, entry in plan["files"].items():
            if inspect.digest(state(checked_path(root, rel))) != entry["after"]:
                raise ValueError(f"Verification failed for {rel}")
        if trial is not None and not verify_only:
            trial.mkdir(exist_ok=True)
    except (OSError, ValueError):
        for path, original, mode in reversed(done):
            replace(path, original, mode)
        raise
    return len(done)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply", "verify"])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--workflow", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--release", default="main")
    parser.add_argument("--skills-dir")
    parser.add_argument("--sha256", help="SHA-256 of the plan approved for this workspace")
    args = parser.parse_args()
    if args.action == "plan":
        make_plan(args)
    else:
        execute(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, inspect.subprocess.CalledProcessError) as error:
        sys.exit(str(error))
