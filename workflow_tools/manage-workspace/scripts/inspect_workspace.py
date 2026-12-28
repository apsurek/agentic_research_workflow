"""Print a read-only workspace upgrade inspection. Paths are relative to the workspace."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import workspace


def git(repo, *args, **kwargs):
    return subprocess.run(["git", "--no-optional-locks", "-C", repo, *args],
                          stdout=subprocess.PIPE, **kwargs)


def resolve(repo, ref):
    result = git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}")
    return result.stdout.decode().strip() if result.returncode == 0 else None


def files(repo, rev):
    names = git(repo, "ls-tree", "-rz", "--name-only", rev, "--", "AGENTS.md",
                "WORKFLOW.md", "research_state.py", ".agents/skills", "workflow_tools", "PROJECT.template.md",
                "PROJECT.template.json", check=True).stdout
    # Compare the same logical tool across releases that packaged it differently.
    result = {}
    for path in names.decode().split("\0"):
        if path:
            key = path.replace(".agents/skills/", "workflow_tools/", 1)
            if key == "research_state.py":
                key = "workflow_tools/research_state.py"
            result[key] = git(repo, "show", f"{rev}:{path}", check=True).stdout
    return result


def digest(data):
    return "absent" if data is None else hashlib.sha256(data).hexdigest()


def difference(a, b, old_label, new_label):
    if a == b:
        return
    try:
        left, right = [(value or b"").decode().splitlines(keepends=True) for value in (a, b)]
        for line in difflib.unified_diff(left, right, old_label, new_label):
            print(line, end="" if line.endswith("\n") else "\n")
    except UnicodeDecodeError:
        print("Binary difference")


def classify(old, local, new):
    if local == new:
        return "current" if old == new else "already at proposed state"
    if old == new:
        return "local deletion" if local is None else "local customization only"
    if old == local:
        if old is None:
            return "upstream addition"
        return "upstream removal" if new is None else "upstream update"
    if None in (old, local, new):
        return "conflict (addition or deletion)"
    return "both changed"


def merge_preview(old, local, new):
    with tempfile.TemporaryDirectory() as temp:
        inputs = [Path(temp) / label for label in ("workspace", "installed", "proposed")]
        for dest, data in zip(inputs, (local, old, new)):
            dest.write_bytes(data)
        merged = subprocess.run(["git", "merge-file", "-p", *inputs], stdout=subprocess.PIPE)
    return merged


def inspect_file(path, old, local, new, known):
    status = classify(old, local, new) if known else "unknown provenance"
    print(f"\n{path} — {status}")
    if status == "current":
        return
    print(f"  workspace={digest(local)} proposed={digest(new)}")
    if not known:
        difference(local, new, "workspace", "proposed")
        return
    print(f"  installed={digest(old)}")
    difference(old, local, "installed", "workspace")
    difference(old, new, "installed", "proposed")
    if status == "both changed":
        merged = merge_preview(old, local, new)
        if merged.returncode == 0:
            print(f"Clean combined preview (pending approval), sha256={digest(merged.stdout)}")
            print(merged.stdout.decode("utf-8", errors="replace"))
        else:
            print("Manual reconciliation required; no clean preview.")


def field_names(markdown):
    return {line.split("|")[1].strip() for line in markdown.splitlines()
            if line.startswith("|") and len(line.split("|")) > 3}


def configuration_issues(expected, local):
    issues = []

    def check(expected, actual, location):
        if type(expected) != type(actual):
            issues.append(f"Incompatible type: {location}")
        elif isinstance(expected, dict):
            for key, val in expected.items():
                if key not in actual:
                    issues.append(f"Missing field: {location}.{key}")
                else:
                    check(val, actual[key], f"{location}.{key}")
        elif expected != actual and location in ("PROJECT.json.schema_version", "PROJECT.json.tex.build_profile"):
            issues.append(f"Unsupported setting: {location} = {actual!r}")
    check(expected, local, "PROJECT.json")
    return issues


def pin(text):
    pins = re.findall(r"(?im)^\|\s*Workflow source[^|]*\|[^|\n]*?`([0-9a-f]{7,64})`", text)
    return pins[0] if len(pins) == 1 else None


def profile_root(root, legacy):
    if legacy:
        if any((root / name).exists() for name in ("PROJECT.md", "PROJECT.json")):
            raise ValueError("Conflicting private profiles, reconcile before legacy extraction")
        return root / "research"
    return root


def inspect_profiles(root, old, new):
    print("\nProject records — preserve populated values")
    profile = workspace.below(root, "PROJECT.md")
    local_md = profile.read_text() if profile.is_file() else ""
    if not local_md:
        print("Missing or empty PROJECT.md")
    if old:
        added = field_names(new["PROJECT.template.md"].decode()) - field_names(old["PROJECT.template.md"].decode())
        for field in sorted(added - field_names(local_md)):
            print(f"Review new template field (check for locally renamed equivalent): {field}")
    if re.search(r"{{[^}]+}}", local_md):
        print("Unresolved template fields in PROJECT.md")
    config = workspace.below(root, "PROJECT.json")
    if "PROJECT.template.json" not in new:
        return
    if not config.is_file():
        print("Missing PROJECT.json; populate from proposed template")
        return
    try:
        local = json.loads(config.read_text())
        expected = json.loads(new["PROJECT.template.json"])
    except ValueError as error:
        print(f"Configuration requires review: {error}")
        return

    for issue in configuration_issues(expected, local):
        print(issue)
    if isinstance(local, dict) and isinstance(local.get("tex"), dict):
        targets = local["tex"].get("targets")
        if isinstance(targets, dict):
            for name, spec in targets.items():
                print(f"Registered target {name}: {json.dumps(spec, sort_keys=True)}")


def installed_skill_dir(root, override):
    if override:
        return Path(override)
    startup = root / "AGENTS.md"
    if startup.is_file():
        records = re.findall(r"^Workflow skills directory: (.+)$", startup.read_text(), re.M)
        if len(records) == 1:
            return Path(records[0].strip())
        if records:
            raise ValueError("Multiple skill directory records. Supply --skills-dir.")
    candidates = [folder for folder in (Path("workflow_tools"), Path(".agents/skills"), Path("workflow-tools"))
                  if any((root / folder).glob("*/SKILL.md"))]
    if len(candidates) > 1:
        raise ValueError("Multiple installed skill directories. Supply --skills-dir.")
    return candidates[0] if candidates else Path("workflow_tools")


def destination(root, skill_dir, source):
    path = Path(source)
    if source.startswith("workflow_tools/"):
        path = skill_dir / path.relative_to("workflow_tools")
        if source == "workflow_tools/research_state.py" and not (root / path).exists() and (root / "research_state.py").is_file():
            path = Path("research_state.py")
    return path


def trial_directory(root):
    path = root / "test_space"
    if path.resolve() != path or path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError("Expected an ordinary workspace test_space directory")
    probe = path if path.exists() else root
    if (path / ".git").exists() or git(probe, "rev-parse", "--git-dir", stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("test_space must be outside Git repositories")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--workflow", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--release", default="main")
    parser.add_argument("--installed")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--skills-dir", help="override the recorded or detected installed directory")
    args = parser.parse_args()
    root = args.workspace.resolve(strict=True)
    try:
        skill_dir = installed_skill_dir(root, args.skills_dir)
    except ValueError as error:
        parser.error(str(error))
    if skill_dir.is_absolute() or ".." in skill_dir.parts:
        parser.error("skills-dir must be workspace-relative")
    repo = args.workflow.resolve()
    new_rev = resolve(repo, args.release)
    if not new_rev:
        parser.error("proposed release is unavailable")
    owner = profile_root(root, args.legacy)
    profile = workspace.below(owner, "PROJECT.md")
    ref = args.installed or (pin(profile.read_text()) if profile.is_file() else None)
    old_rev = resolve(repo, ref) if ref else None
    print(f"Workspace: {root}\nInstalled: {old_rev or 'unknown'}\nProposed: {new_rev}\nSkill directory: {skill_dir}")
    for folder in ("research", "memory", "wiki"):
        directory = root / folder
        top = git(directory, "rev-parse", "--show-toplevel", stderr=subprocess.DEVNULL)
        if top.returncode or Path(top.stdout.decode().strip()).resolve() != directory:
            print(f"{folder}: missing independent Git root")
            continue
        print(folder, git(directory, "status", "--short", "--branch", check=True).stdout.decode().rstrip())
    print("test_space/:", "present" if trial_directory(root).exists() else "missing")
    print("tex-build/:", "present" if (root / "tex-build").is_dir() else "missing")
    old = files(repo, old_rev) if old_rev else {}
    new = files(repo, new_rev)
    for source in sorted(old.keys() | new.keys()):
        if source.startswith("PROJECT.template."):
            continue
        path = destination(root, skill_dir, source)
        dest = (owner if source in ("AGENTS.md", "WORKFLOW.md") else root) / path
        if dest.is_symlink() or root not in dest.resolve().parents or (dest.exists() and not dest.is_file()):
            print(f"{path} — unexpected file type or external path; review manually")
            continue
        data = dest.read_bytes() if dest.exists() else None
        if source == "AGENTS.md" and data and data.startswith(b"<!-- begin canonical -->"):
            data = workspace.sections(data.decode())["canonical"].encode()
        inspect_file(path, old.get(source), data,
                     new.get(source), bool(old_rev))
    inspect_profiles(owner, old, new)


if __name__ == "__main__":
    main()
