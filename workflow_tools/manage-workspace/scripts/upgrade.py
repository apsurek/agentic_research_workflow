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
import closeout
import migration
import workspace
import scientific_records as science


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


def merge(rel, previous, local, proposed):
    status = inspect.classify(previous, local, proposed)
    if status == "both changed":
        merged = inspect.merge_preview(previous, local, proposed)
        if merged.returncode == 0:
            return merged.stdout
    elif not status.startswith("conflict"):
        return proposed if local == previous else local
    raise ValueError(f"Resolve conflicting changes in {rel} before planning")


def research_digest(root):
    from install import fingerprint
    return fingerprint(root / "research")


def make_plan(args):
    root = workspace.absolute(args.workspace.absolute())
    workspace.check_layout(root)
    repo = args.workflow.resolve(strict=True)
    human = args.human.resolve(strict=True)
    if any(workspace.overlaps(root, src) or workspace.overlaps(args.plan.resolve(), src)
           for src in (repo, human)):
        raise ValueError("Separate canonical checkouts, workspace and draft")
    baseline = closeout.baseline(root, human)
    owner = inspect.profile_root(root, args.legacy)
    profile = workspace.below(owner, "PROJECT.md").read_text()
    pin = inspect.pin(profile)
    old = inspect.resolve(repo, pin) if pin else None
    new = inspect.resolve(repo, args.release)
    if not old or not new:
        raise ValueError("Resolve installed and proposed releases before planning")
    before, after = inspect.files(repo, old), inspect.files(repo, new)
    skill = inspect.installed_skill_dir(root, args.skills_dir)
    if not skill.parts or skill.is_absolute() or ".." in skill.parts or skill.parts[0] in {
            "research", "memory", "wiki", ".git", "tex-build", "test_space"}:
        raise ValueError("Expected dedicated private tools directory")
    original = json.loads(workspace.below(owner, "PROJECT.json").read_bytes(),
                          object_pairs_hook=workspace.unique)
    defaults = json.loads(after["PROJECT.template.json"], object_pairs_hook=workspace.unique)
    startup = workspace.below(root, "AGENTS.md").read_text()
    cfg = migration.convert(root, original, defaults, startup)
    records, _ = workspace.validate_config(root, cfg)
    required = science.layout(records) + [root / "test_space", root / "tex-build"]
    repairs = sorted(str(path.relative_to(root)) for path in required if not path.is_dir())
    selected = science.imports(root / "research", cfg, args.import_record)
    migrating = args.legacy or original["schema_version"] != 2 or bool(selected)
    inventory = migration.inventory(root / "research", before) if args.legacy else {}
    if args.legacy or selected:
        inventory["candidate_records"] = science.legacy_files(root / "research", cfg)
        inventory["historical_imports"] = selected
    choices = dict(item.split("=", 1) for item in args.classify)
    if inventory:
        print(json.dumps(inventory, indent=2))
    instructions, manual = migration.instructions(root, before, after, args.legacy, choices, merge)
    if args.legacy:
        parts = workspace.sections(instructions)
        parts["startup"] = migration.startup(parts["startup"], skill, human)
        instructions = workspace.instructions(**parts)
    updated = closeout.profile(profile, before["PROJECT.template.md"], after["PROJECT.template.md"], old, new, cfg.get("baseline_policy"))
    pending = [closeout.inventory_tex.revision(root / "research", ref) for ref in args.pending]
    closeout.validate(root, cfg, updated, defaults, baseline[0].split()[-1], pending)
    for directory in ("tex-build", "test_space", str(skill)):
        path = workspace.below(root, directory)
        if path.exists() and (not path.is_dir() or workspace.git(path, "--git-dir").returncode == 0):
            raise ValueError(f"Invalid private directory: {directory}")
    entries = {}

    def add(rel, result):
        local = state(checked_path(root, rel))
        entry = dict(before=inspect.digest(local), after=inspect.digest(result))
        if result != local:
            entry["content"] = result.decode() if result is not None else None
            entry["original"] = local.decode() if local is not None else None
            inspect.difference(local, result, rel, rel + " (planned)")
        entries[rel] = entry

    for src in sorted(before.keys() | after.keys()):
        if not src.startswith("workflow_tools/"):
            continue
        rel = str(inspect.destination(root, skill, src))
        local = state(checked_path(root, rel))
        previous = before.get(src)
        if src == "workflow_tools/research_state.py" and local is None and (root / "research_state.py").is_file():
            if state(checked_path(root, "research_state.py")) != previous:
                raise ValueError("Reconcile customized legacy baseline helper before relocation")
            previous = None
        result = merge(rel, previous, local, after.get(src))
        if src in after and result is None:
            raise ValueError(f"Resolve missing installed tool: {rel}")
        add(rel, result)
    current = state(checked_path(root, "WORKFLOW.md"))
    if manual is not None and current is not None and current != manual:
        raise ValueError("Reconcile existing private manual before migration")
    add("WORKFLOW.md", manual if manual is not None else merge(
        "WORKFLOW.md", before["WORKFLOW.md"], current, after["WORKFLOW.md"]))
    add("AGENTS.md", instructions.encode())
    add("PROJECT.json", (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode()
        if migrating else (root / "PROJECT.json").read_bytes())
    add("PROJECT.md", updated.encode())  # activate the release last
    proposals = {"upgrade": migration.render(repo, new, "upgrade", workspace=root, installed=old,
                 release=new, migration="required" if migrating else "none")}
    if migrating:
        mapping = {key: ("convert to 2" if key == "schema_version" else
                         "preserve" if key in original else "initialize") for key in cfg}
        inventory["configuration"] = mapping
        inventory["classifications"] = choices
        proposals["migration"] = migration.render(repo, new, "migration", workspace=root,
            source_schema=original["schema_version"], target_schema=2,
            inventory=json.dumps(inventory, indent=2, ensure_ascii=False))
    for proposal in proposals.values():
        print(proposal)
    guards = {name: inspect.digest(state(checked_path(root, name)))
              for name in ("memory/checkpoint.md", ".workflow-install")}
    plan = dict(version="upgrade-5", repairs=repairs, scientific_imports=selected, workspace=str(root), human=str(human), baseline=baseline,
                workflow=str(repo), installed=old, release=new, files=entries, guards=guards,
                research=research_digest(root), proposals=proposals, pending=pending, skill=str(skill),
                legacy={name: workspace.below(owner, name).read_text() for name in workspace.PROFILES
                        if args.legacy and (owner / name).is_file() and not (owner / name).is_symlink()})
    os.umask(0o077)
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
    digest = inspect.digest(data)
    if digest != args.sha256:
        raise ValueError("Plan differs from the approved SHA-256")
    plan = json.loads(data, object_pairs_hook=workspace.unique)
    root = workspace.absolute(args.workspace.absolute())
    if plan["version"] != "upgrade-5" or str(root) != plan["workspace"]:
        raise ValueError("Wrong workspace or obsolete plan, regenerate for schema 2")
    with workspace_lock(root):
        workspace.check_layout(root)
        memory = root / "memory"
        repo = Path(plan["workflow"])
        human = Path(plan["human"])
        if closeout.baseline(root, human) != plan["baseline"]:
            raise ValueError("Baseline mismatch")
        if research_digest(root) != plan["research"]:
            raise ValueError("Research state changed since planning")
        for rel, expected in plan["guards"].items():
            if inspect.digest(state(checked_path(root, rel))) != expected:
                raise ValueError(f"Project record changed since planning: {rel}")
        skill = Path(plan["skill"])
        if not skill.parts or skill.parts[0] in {"research", "memory", "wiki", ".git"}:
            raise ValueError("Unsafe tool root")
        before, after = (inspect.files(repo, plan[k]) for k in ("installed", "release"))
        allowed = set(workspace.PROFILES) | {str(inspect.destination(root, skill, src))
            for src in before.keys() | after.keys() if src.startswith("workflow_tools/")}
        if set(plan["files"]) != allowed:
            raise ValueError("Unexpected managed destinations")
        verify = args.action == "verify"
        archive = Path("plans/upgrades") / digest
        snapshot = Path("configuration/revisions") / digest
        paths = []
        def preserve(rel, content):
            path = checked_path(memory, rel)
            if not path.exists() and not verify:
                replace(path, content, 0o600)
            if state(path) != content:
                raise ValueError(f"Missing or changed private record: {rel}")
            paths.append(str(rel))

        cfg = json.loads(plan["files"]["PROJECT.json"].get("content") or
                         (root / "PROJECT.json").read_text(), object_pairs_hook=workspace.unique)
        records, _ = workspace.validate_config(root, cfg)
        directories = science.layout(records)
        selected = plan["scientific_imports"]
        if selected and science.imports(root / "research", cfg, selected) != selected:
            raise ValueError("Scientific record changed since planning")
        changes = []
        for rel, entry in plan["files"].items():
            path = checked_path(root, rel)
            current = state(path)
            if inspect.digest(current) == entry["after"]:
                continue
            if verify or inspect.digest(current) != entry["before"] or "content" not in entry:
                raise ValueError(f"Unexpected file state: {rel}")
            content = entry["content"]
            desired = content.encode() if content is not None else None
            if inspect.digest(desired) != entry["after"]:
                raise ValueError(f"Bad payload for {rel}")
            mode = stat.S_IMODE(path.stat().st_mode) if current is not None else 0o600
            changes.append((path, current, desired, mode))
        if args.action == "recovery":
            print(migration.render(repo, plan["release"], "recovery", workspace=root,
                  operation="upgrade", plan_hash=digest, snapshot=memory / snapshot))
            for path, current, desired, _ in changes:
                inspect.difference(current, desired, str(path), "remaining")
            return
        unchanged = all(item["before"] == item["after"] for item in plan["files"].values())
        required = directories + [root / "test_space", root / "tex-build"]
        missing = {str(path.relative_to(root)) for path in required if not path.is_dir()}
        if missing.difference(plan["repairs"]):
            raise ValueError("Unplanned directory repair, replan")
        if unchanged and not selected and not plan["repairs"]:
            current = workspace.Workspace.open(root)
            closeout.validate(root, current.config, current.profiles["PROJECT.md"].read_text(),
                              json.loads(after["PROJECT.template.json"]), plan["baseline"][0].split()[-1],
                              plan["pending"])
            print("Verified current schema 2 workspace. Files written: 0")
            return
        preserve(archive / "upgrade.json", data)
        for key, proposal in plan["proposals"].items():
            if key not in ("migration", "upgrade"):
                raise ValueError("Unknown proposal")
            preserve(Path("plans") / (key + "s") / digest / (key + ".md"), proposal.encode())
        for name in workspace.PROFILES:
            entry = plan["files"][name]
            prior = entry["original"] if "original" in entry else (root / name).read_text()
            if prior is not None:
                preserve(snapshot / name, prior.encode())
            if name in plan["legacy"]:
                preserve(snapshot / "legacy" / name, plan["legacy"][name].encode())
        if not verify:
            for name in ("test_space", "tex-build"):
                workspace.below(root, name).mkdir(exist_ok=True)
        for directory in directories:
            if not verify:
                directory.mkdir(parents=True, exist_ok=True)
            if not directory.is_dir():
                raise ValueError(f"Missing scientific record directory: {directory}")
        if selected:
            history = Path("scientific-history") / digest
            for name, item in selected.items():
                raw = workspace.below(root / "research", name).read_bytes()
                if inspect.digest(raw) != item["sha256"]:
                    raise ValueError(f"Scientific record drift: {name}")
                preserve(history / "originals" / name, raw)
            manifest = dict(version=1, accepted_main=plan["baseline"][0].split()[-1],
                            checkout=inspect.resolve(root / "research", "HEAD"),
                            checkout_digest=plan["research"], plan_sha256=digest, records=selected)
            preserve(history / "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
        apply_entries(root, plan, changes)
        ws = workspace.Workspace.open(root)
        closeout.validate(root, ws.config, ws.profiles["PROJECT.md"].read_text(),
                          json.loads(after["PROJECT.template.json"]), plan["baseline"][0].split()[-1],
                          plan["pending"])
        if inspect.pin(ws.profiles["PROJECT.md"].read_text()) != plan["release"]:
            raise ValueError("Release pin mismatch")
        if closeout.baseline(root, human) != plan["baseline"] or research_digest(root) != plan["research"]:
            raise ValueError("Research drift during upgrade")
        receipt = dict(plan_sha256=digest, release=plan["release"], schema_version=2,
                       research_digest=plan["research"], verified=True)
        preserve(archive / "verification.json", (json.dumps(receipt, indent=2) + "\n").encode())
        def git(*args):
            return inspect.git(memory, *args, check=True).stdout
        if not verify and git("status", "--porcelain", "--", *paths):
            git("add", "--", *paths)
            git("commit", "--only", "-m", "Archive reviewed private upgrade", "--", *paths)
        git("ls-files", "--error-unmatch", "--", *paths)
        if git("status", "--porcelain", "--", *paths):
            raise ValueError("Uncommitted private upgrade records")
    print(f"Verified schema 2 at {plan['release']}. Files written: {len(changes)}")


def apply_entries(root, plan, changes):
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
    except (OSError, ValueError):
        for path, original, mode in reversed(done):
            replace(path, original, mode)
        raise
    return len(done)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply", "verify", "recovery"])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--workflow", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--release", default="main")
    parser.add_argument("--skills-dir")
    parser.add_argument("--human", type=Path)
    parser.add_argument("--import-record", action="append", default=[], metavar="RESEARCH_PATH")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--pending", action="append", default=[])
    parser.add_argument("--classify", action="append", default=[],
                        choices=[f"{n}={role}" for n in ("AGENTS.md", "WORKFLOW.md")
                                 for role in ("research", "local")])
    parser.add_argument("--sha256", help="SHA-256 of the plan approved for this workspace")
    args = parser.parse_args()
    if args.action == "plan":
        if not args.human:
            parser.error("Supply --human for baseline verification")
        make_plan(args)
    else:
        execute(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, inspect.subprocess.CalledProcessError) as error:
        sys.exit(str(error))
