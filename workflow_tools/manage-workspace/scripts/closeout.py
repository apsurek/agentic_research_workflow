"""Review project record edits after applying a release-managed upgrade."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
import upgrade

inspect = upgrade.inspect
TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "build-tex/scripts"))
import research_state
import inventory_tex
from build_tex import registry, unique_fields

PROFILE = "research/PROJECT.md"
STARTUP = "AGENTS.md"
RULE = "Local baseline update rule"
OLD_DRIFT = "On drift, report the changed state and obtain the researcher's baseline decision before dependent work."
NEW_DRIFT = "Automatically accept verified clean advances of canonical main. Confirm before adopting a changed checkout with uncommitted work."


def reviewed(path, digest, version, root):
    data = path.read_bytes()
    if inspect.digest(data) != digest:
        raise ValueError("Plan differs from the approved SHA-256")
    plan = json.loads(data)
    if plan["version"] != version or plan["workspace"] != str(root):
        raise ValueError("Incorrect plan type or workspace")
    return plan


def checks(root, human, pending):
    for folder in ("research", "memory", "wiki"):
        repo = root / folder
        observed = inspect.git(repo, "rev-parse", "--show-toplevel", check=True).stdout
        if Path(observed.decode().strip()) != repo:
            raise ValueError(f"Expected independent {folder} checkout")
    if not (root / "tex-build").is_dir():
        raise ValueError("Missing tex-build directory")
    if not inspect.trial_directory(root).is_dir():
        raise ValueError("Missing test_space directory")
    baseline = research_state.snapshot(human)
    for path in (root / STARTUP, root / "memory/checkpoint.md"):
        if research_state.recorded(path) != baseline:
            raise ValueError(f"Baseline mismatch in {path}; run the workspace baseline procedure")
    repo = root / "research"
    targets = registry(repo)
    roles, _, _ = inventory_tex.project_records(repo)
    for name in targets:
        if not re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", roles):
            raise ValueError(f"Missing PROJECT.md role for registered target {name}")
    inventory_tex.inventory(repo, baseline[0].split()[-1], pending)


def fields(markdown):
    result = {}
    for line in markdown.splitlines():
        cells = line.split("|")
        if line.startswith("|") and len(cells) == 5:
            result[cells[1].strip()] = line
    return result


def records(root, workflow, original):
    profile = (root / PROFILE).read_bytes().decode()
    startup = (root / STARTUP).read_bytes().decode()
    def template(rev):
        return fields(inspect.git(workflow, "show", rev + ":PROJECT.template.md", check=True).stdout.decode())
    old, new = template(original["installed"]), template(original["release"])
    spec = inspect.git(workflow, "show", original["release"] + ":PROJECT.template.json", check=True).stdout
    actual = json.loads((root / "research/PROJECT.json").read_bytes(), object_pairs_hook=unique_fields)
    issues = inspect.configuration_issues(json.loads(spec), actual)
    if issues:
        raise ValueError("; ".join(issues))
    local = fields(profile)
    for field in sorted(new.keys() - old.keys()):
        if field == RULE and field not in local:
            continue
        if field not in local or local[field].split("|")[2].strip().lower() in {"", "pending", "tbd", "unknown"}:
            raise ValueError(f"Required project field needs an answer: {field}")
    if re.search(r"{{[^}]+}}", profile):
        raise ValueError("Resolve outstanding project template placeholders")
    rows = [row for field, row in local.items() if field.lower().startswith("workflow source")]
    if len(rows) != 1:
        raise ValueError("Resolve the workflow pin row in PROJECT.md")
    row = rows[0]
    cells = row.split("|")
    pins = re.findall(r"`([0-9a-f]{7,64})`", cells[2])
    if len(pins) != 1 or not original["installed"].startswith(pins[0]):
        raise ValueError("Unexpected installed workflow pin")
    updated = row
    if original["installed"] != original["release"]:
        cells[2] = cells[2].replace("`" + pins[0] + "`", "`" + original["release"] + "`")
        cells[3] = " Verified managed-file upgrade plan "
        updated = "|".join(cells)
    if RULE in new:
        if RULE not in local:
            updated += "\n" + new[RULE]
        elif local[RULE].split("|")[2].strip() != new[RULE].split("|")[2].strip():
            raise ValueError("Review customized local baseline update rule")
        commands = list(re.finditer(r"(?m)^([ \t]*python3 [^\n]*research_state\.py [^\n]*--check AGENTS\.md memory/checkpoint\.md)( --accept-clean-advance)?[ \t]*$", startup))
        if len(commands) != 1:
            raise ValueError("Review the unrecognized startup baseline command")
        command = commands[0]
        words = shlex.split(command[1])
        if len(words) != 6 or words[-3:] != ["--check", "AGENTS.md", "memory/checkpoint.md"]:
            raise ValueError("Review the customized startup baseline command")
        helper = upgrade.checked_path(root, words[1])
        if str(helper.relative_to(root)) not in original["files"] or not helper.is_file():
            raise ValueError(f"Unverified startup helper: {words[1]}")
        if not command[2]:
            startup = startup[:command.end(1)] + " --accept-clean-advance" + startup[command.end(1):]
        startup = startup.replace(OLD_DRIFT, NEW_DRIFT)
    return {STARTUP: startup, PROFILE: profile.replace(row, updated, 1)}


def preview(args, root):
    original = reviewed(args.upgrade_plan, args.upgrade_sha256, 1, root)
    upgrade.apply_entries(root, original, verify_only=True)
    human = args.human.resolve(strict=True)
    pending = []
    for ref in args.pending:
        commit = inventory_tex.revision(root / "research", ref)
        print(f"Pending research ref {ref}: {commit}")
        pending.append(commit)
    checks(root, human, pending)
    proposed = records(root, args.workflow, original)
    # JSON preserves insertion order: write the workflow pin last.
    entries = {}
    for rel, contents in proposed.items():
        before = upgrade.checked_path(root, rel).read_bytes()
        after = contents.encode()
        entries[rel] = {"before": original["guards"][rel], "after": inspect.digest(after), "content": contents}
        if before != after:
            inspect.difference(before, after, rel, rel + " (closeout)")
    guards = {rel: entry["after"] for rel, entry in original["files"].items()}
    guards.update({rel: value for rel, value in original["guards"].items() if rel not in entries})
    plan = dict(version=2, workspace=str(root), checkout=original["checkout"], installed=original["installed"],
                release=original["release"], upgrade_sha256=args.upgrade_sha256, human=str(human),
                pending=pending, guards=guards, files=entries)
    upgrade.save_plan(root, args.plan, plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "apply", "verify"):
        cmd = sub.add_parser(name)
        cmd.add_argument("workspace", type=Path)
        cmd.add_argument("plan", type=Path)
        if name == "plan":
            cmd.add_argument("--upgrade-plan", type=Path, required=True)
            cmd.add_argument("--upgrade-sha256", required=True)
            cmd.add_argument("--human", type=Path, required=True)
            cmd.add_argument("--workflow", type=Path, default=TOOLS.parent)
            cmd.add_argument("--pending", action="append", default=[])
        else:
            cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()
    root = args.workspace.resolve(strict=True)
    with upgrade.workspace_lock(root):
        if args.action == "plan":
            preview(args, root)
        else:
            plan = reviewed(args.plan, args.sha256, 2, root)
            checks(root, Path(plan["human"]), plan["pending"])
            count = upgrade.apply_entries(root, plan, verify_only=args.action == "verify")
            print(f"Verified closeout {plan['installed']} -> {plan['release']}. Files written: {count}")
            print("Review project records:", ", ".join(plan["files"]))
            print("Record the checkpoint and hand off using the review method in research/PROJECT.md.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
