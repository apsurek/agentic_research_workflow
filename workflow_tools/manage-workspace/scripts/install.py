"""Plan, apply and verify a fresh local research workspace from a pinned release."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
import upgrade
from upgrade import checked_path, inspect, state

TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "build-tex/scripts"))
import research_state
import inventory_tex
from build_tex import registry, unique_fields

SHARED = ("AGENTS.md", "WORKFLOW.md", "PROJECT.md", "PROJECT.json")
BRANCH = "session/workspace-install"


def git(path, *args):
    return inspect.git(path, *args, check=True).stdout.decode().strip()


def head(path):
    return inspect.resolve(path, "HEAD")


def check_layout(root, human, workflow):
    for source in (human, workflow):
        if root == source or root in source.parents or source in root.parents:
            raise ValueError("Separate the workspace and source checkouts")
    if inspect.git(root, "rev-parse", "--git-dir", stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("Workspace must be outside Git working trees")
    for name in ("research", "memory", "wiki", "tex-build", "workflow_tools"):
        folder = root / name
        if folder.resolve() != folder or folder.exists() and not folder.is_dir():
            raise ValueError(f"Unexpected workspace path: {folder}")
    inspect.trial_directory(root)
    build = root / "tex-build"
    if build.exists() and inspect.git(build, "rev-parse", "--git-dir", stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("tex-build must be outside Git working trees")
    for folder in (root / name for name in ("research", "memory", "wiki")):
        if folder.exists() and any(folder.iterdir()):
            if (not (folder / ".git").is_dir() or (folder / ".git").is_symlink()
                    or Path(git(folder, "rev-parse", "--show-toplevel")) != folder
                    or (folder / git(folder, "rev-parse", "--git-common-dir")).resolve() != folder / ".git"):
                raise ValueError(f"Expected independent repository: {folder}")
    if Path(git(human, "rev-parse", "--show-toplevel")) != human:
        raise ValueError("Expected the canonical checkout root")


def repo_state(root):
    result = {}
    for name in ("research", "memory", "wiki"):
        folder = root / name
        result[name] = ({"branch": git(folder, "branch", "--show-current"), "head": head(folder)}
                        if (folder / ".git").exists() else None)
    return result


def content_at(repo, commit, path):
    if not git(repo, "ls-tree", commit, "--", path):
        return None
    return inspect.git(repo, "show", f"{commit}:{path}", check=True).stdout


def combine(existing, added):
    return existing.rstrip() + "\n\n" + added if existing.strip() else added


def verify_references(human, targets, scope, mounts, resolver):
    if not targets and not scope:
        return
    if not isinstance(scope, dict) or set(scope) != set(targets):
        raise ValueError("Installation blocked: declare registration_scope for each TeX target in choices. "
                         "List the exhibit labels to verify, or [] for a target outside this trial. "
                         "Follow the exhibit registration procedure in WORKFLOW.md.")
    missing = []
    for target, labels in scope.items():
        if not isinstance(labels, list) or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError(f"Expected a list of exhibit labels for {target}")
        for label in labels:
            command = [sys.executable, str(resolver), "--canonical", str(human),
                       "--target", target, "--label", label]
            for alias, location in mounts.items():
                command.extend(["--mount", f"{alias}={location}"])
            check = subprocess.run(command, capture_output=True, text=True)
            if check.returncode:
                matches = inspect.git(human, "grep", "-l", "-F", "-e", f"\\label{{{label}}}",
                                      "main", "--", "*.tex")
                sources = matches.stdout.decode().strip() or "(no literal label found)"
                missing.append(f"{target} / {label}: {check.stderr.strip()}\n"
                               f"Candidate exhibit sources on main (verify inclusion):\n{sources}")
    if missing:
        raise ValueError("Installation blocked pending exhibit registration:\n" + "\n".join(missing)
                         + "\nFollow the exhibit registration procedure in WORKFLOW.md. "
                           "If the export chain is unresolved, ask which estimate export or build command supplied the exhibit. "
                           "Keep replay findings attributed to that replay. After acceptance on canonical main, regenerate the installation plan.")


def plan(args, root):
    human, workflow = args.human.resolve(), args.workflow.resolve()
    check_layout(root, human, workflow)
    if any(source == args.plan.resolve() or source in args.plan.resolve().parents for source in (human, workflow)):
        raise ValueError("Save the plan outside the source checkouts")
    baseline = research_state.snapshot(human)
    base = baseline[0].split()[-1]
    release = git(workflow, "rev-parse", "--verify", "refs/heads/main^{commit}")
    print("Accepted research main:", base, "\nWorkflow main:", release)
    print("Canonical working changes excluded from the clone:\n" + (git(human, "status", "--short") or "(none)"))
    repos = repo_state(root)
    for name, info in repos.items():
        print(f"{'Use prepared' if info else 'Create'} {name}/", info or "")
    print("Create or use test_space/ and tex-build/ outside all repositories")
    repo = root / "research"
    if repos["research"]:
        if repos["research"]["head"] != base or git(repo, "status", "--porcelain"):
            raise ValueError("Prepared research checkout must be clean at the accepted commit")
        if inspect.resolve(repo, "refs/heads/" + BRANCH):
            raise ValueError("Installation branch already exists; inspect existing installation")
    if repos["memory"] and repos["memory"]["branch"] != "checkpoints":
        raise ValueError("Select checkpoints in the prepared memory repository")
    if repos["memory"] and git(root / "memory", "status", "--porcelain", "--", "checkpoint.md"):
        raise ValueError("Resolve pending edits to checkpoint.md before planning")

    setup = json.loads(args.choices.read_text(), object_pairs_hook=unique_fields)
    method = setup.get("review")
    if method not in ("local", "both"):
        raise ValueError("Select local or both for local handoff; use the hosted procedure for a hosted-only installation")
    zone = ZoneInfo(setup["timezone"])
    bundle = inspect.files(workflow, release)
    previous = {name: content_at(human, base, name) for name in SHARED}
    existing = {name: (data or b"").decode() for name, data in previous.items()}
    startup = checked_path(root, "AGENTS.md")
    if (checked_path(root, ".workflow-install").exists() or re.search(r"(?im)^\|\s*Workflow source[^|]*\|[^\n]*`[0-9a-f]{7,64}`", existing["PROJECT.md"])
            or startup.exists() and "Research workspace SHA-256:" in startup.read_text()):
        raise ValueError("Existing workflow installation detected; use the upgrade procedure")

    with tempfile.TemporaryDirectory() as tmp:
        view = Path(tmp).resolve() / "research"
        git(root, "clone", "--quiet", "--no-local", str(human), str(view))
        git(view, "checkout", "--quiet", "--detach", base)
        for name in SHARED:
            checked_path(view, name)
        # A pre-workflow JSON file can contain only project-specific settings.
        if existing["PROJECT.json"] and "tex" not in json.loads(existing["PROJECT.json"]):
            (view / "PROJECT.json").unlink()
        inventory_tex.inventory(view, base, [])
        if "targets" not in setup and "tex" not in json.loads(existing["PROJECT.json"] or "{}"):
            raise ValueError("Choose targets explicitly; use {} for a project with no TeX")
        config = json.loads(existing["PROJECT.json"] or "{}", object_pairs_hook=unique_fields)
        defaults = json.loads(bundle["PROJECT.template.json"])
        config.setdefault("schema_version", defaults["schema_version"])
        tex = config.setdefault("tex", defaults["tex"].copy())
        tex.setdefault("build_profile", defaults["tex"]["build_profile"])
        targets = tex.setdefault("targets", {})
        for name, target in setup.get("targets", {}).items():
            if name in targets and targets[name] != target:
                raise ValueError(f"Resolve competing target registration: {name}")
            targets[name] = target
        config_text = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
        checked_path(view, "PROJECT.json").write_text(config_text)
        registry(view)

    scope = setup.get("registration_scope")
    mounts = setup.get("inputs", {})
    with tempfile.TemporaryDirectory() as temp:
        resolver = Path(temp) / "benchmark.py"
        resolver.write_bytes(bundle["workflow_tools/provenance/scripts/benchmark.py"])
        verify_references(human, targets, scope, mounts, resolver)

    values = dict(setup.get("fields", {}))
    values.setdefault("project", human.name)
    values.setdefault("project_source", "Canonical repository directory")
    values.setdefault("review_methods", ("Local Git" if method == "local" else "Local Git and GitHub") +
                      ". Canonical local main is the installation review destination.")
    values.setdefault("review_methods_source", "Approved installation choices")
    values.setdefault("local_review_layout", "research/ to review/<session> in the canonical checkout")
    values.setdefault("layout_source", "Local Git installation layout")
    if method == "local":
        values.setdefault("push_and_pr_base", "Not applicable to local review")
        values.setdefault("remote_source", "Approved local review method")
    values.setdefault("log_source", "Approved installation timezone")
    values.update(workflow_commit=release, revision_source="Pinned workflow main at installation",
                  target_and_base=f"research/ from main at `{base}`", base_source="Canonical Git main",
                  timezone=zone.key)
    profile = existing["PROJECT.md"]
    if args.profile:
        profile = args.profile.read_text()
    else:
        profile = combine(profile, bundle["PROJECT.template.md"].decode())
    missing = sorted({k for k in re.findall(r"{{(\w+)}}", profile) if not str(values.get(k, "")).strip()})
    if missing:
        raise ValueError("Supply project fields with evidence: " + ", ".join(missing))
    profile = re.sub(r"{{(\w+)}}", lambda m: str(values[m[1]]), profile)
    pins = re.findall(r"(?im)^\|\s*Workflow source[^|]*\|[^|\n]*?`([0-9a-f]{7,64})`", profile)
    if pins != [release] or base not in profile or "{{" in profile:
        raise ValueError("Integrated profile must identify the unique workflow pin and research base")
    roles = re.search(r"^## TeX targets\s*$([\s\S]*?)(?=^## |\Z)", profile, re.M)
    for name in targets:
        if not roles or not re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", roles[1]):
            raise ValueError(f"Missing project role for {name}")

    stamp = datetime.now(zone).isoformat(timespec="seconds")
    objective = "Install the reviewed workflow and submit the research branch for local review."
    criterion = "Verify pinned tools, project records, independent repositories and the local handoff."
    event = dict(branch=BRANCH, base=base, head=base, kind="start", time=stamp, dependencies=[],
                 opening=dict(branch=BRANCH, base=base, objective=objective, criterion=criterion,
                              dependencies=[], zone=zone.key))
    lines = "\n".join(baseline)
    start = (f"Read research/AGENTS.md, research/PROJECT.md and memory/checkpoint.md.\n"
             f"Canonical human checkout: {human}\nRead-only workflow source: {workflow}\n"
             f"Review methods: {method}. Use local Git for installation.\n"
             "Workflow skills directory: workflow_tools\nRead the relevant SKILL.md in workflow_tools/.\n"
             f"    python3 workflow_tools/research_state.py {shlex.quote(str(human))} --check AGENTS.md memory/checkpoint.md --accept-clean-advance\n\n{lines}\n")
    entry = (f"### {stamp} — start\n{lines}\nBranch: {BRANCH}\nObjective: {objective}\n"
             f"Acceptance: {criterion}\nNext action: verify installation and hand off.\n"
             f"Session record: {json.dumps(event, sort_keys=True)}\n")
    for alias, location in setup.get("inputs", {}).items():
        if not alias.strip() or not Path(location).is_absolute():
            raise ValueError("External input mappings need an alias and an absolute local path")
        source = Path(location).resolve(strict=True)
        if source == root or root in source.parents or source in root.parents or not os.access(source, os.R_OK):
            raise ValueError(f"Check read-only input location for {alias}")
        start += f"Read-only input {alias}: {source}\n"
    desired = {k: v.decode() for k, v in bundle.items() if k.startswith("workflow_tools/")}
    desired.update({"research/" + k: combine(existing[k], bundle[k].decode()) for k in ("AGENTS.md", "WORKFLOW.md")})
    desired["research/PROJECT.md"] = profile
    desired["research/PROJECT.json"] = config_text
    for rel, addition in (("AGENTS.md", start), ("memory/checkpoint.md", entry)):
        prior = (state(checked_path(root, rel)) or b"").decode()
        if rel == "memory/checkpoint.md" and not prior.strip():
            prior = "# Workspace checkpoints"
        desired[rel] = combine(prior, addition)
    files = {}
    for rel, text in desired.items():
        local = checked_path(root, rel)
        before = previous[Path(rel).name] if rel.startswith("research/") else state(local)
        if rel.startswith("workflow_tools/") and before not in (None, text.encode()):
            raise ValueError(f"Existing tool requires integration: {rel}")
        files[rel] = dict(before=inspect.digest(before), content=text)
        inspect.difference(before, text.encode(), rel, rel + " (installed)")
    print("Private retry receipt: .workflow-install (approved plan SHA-256)")
    upgrade.save_plan(root, args.plan, dict(version="fresh-1", workspace=str(root), human=str(human),
                      workflow=str(workflow), release=release, baseline=baseline, repos=repos, files=files,
                      registration_scope=scope, input_mounts=mounts))


def execute(args, root):
    data = args.plan.read_bytes()
    if inspect.digest(data) != args.sha256:
        raise ValueError("Plan differs from approved SHA-256")
    p = json.loads(data)
    if p["version"] != "fresh-1" or p["workspace"] != str(root):
        raise ValueError("Incorrect plan or workspace")
    human, workflow = Path(p["human"]), Path(p["workflow"])
    check_layout(root, human, workflow)
    if research_state.snapshot(human) != p["baseline"] or git(workflow, "rev-parse", "refs/heads/main") != p["release"]:
        raise ValueError("Source baseline changed; replan")
    base = p["baseline"][0].split()[-1]
    verify = args.action == "verify"
    repo, memory = root / "research", root / "memory"
    with upgrade.workspace_lock(root):
        receipt = checked_path(root, ".workflow-install")
        started = state(receipt) == args.sha256.encode()
        if receipt.exists() and not started:
            raise ValueError("Another installation owns this workspace")
        current = repo_state(root)
        if not started and (verify or current != p["repos"]):
            raise ValueError("Workspace differs from plan or installation has not started")
        for rel, record in p["files"].items():
            if rel.startswith("research/") and not current["research"]:
                continue
            raw = state(checked_path(root, rel))
            if inspect.digest(raw) != record["before"] and not (started and raw == record["content"].encode()):
                raise ValueError(f"Drift before installation: {rel}")
        if current["research"]:
            current_branch = current["research"]["branch"]
            if current_branch != BRANCH:
                original = p["repos"]["research"]
                expected = original["branch"] if original else "main"
                if (verify or current_branch != expected or head(repo) != base
                        or git(repo, "status", "--porcelain") or inspect.resolve(repo, "refs/heads/" + BRANCH)):
                    raise ValueError("Research checkout changed; preserve edits and inspect")
            elif not started:
                raise ValueError("Installation branch already exists")
            elif head(repo) != base and git(repo, "rev-parse", "HEAD^") != base:
                raise ValueError("Installation branch has advanced")
        if current["research"] and current["research"]["branch"] == BRANCH:
            changed_paths = set()
            for flags in (["diff", "--name-only"], ["diff", "--cached", "--name-only"],
                          ["ls-files", "--others", "--exclude-standard"]):
                changed_paths.update(git(repo, *flags).splitlines())
            if changed_paths - set(SHARED) or (head(repo) != base and changed_paths):
                raise ValueError("Installation research checkout contains intervening edits")
        for name in ("memory", "wiki"):
            old, now = p["repos"][name], current[name]
            if old and (not now or old["branch"] != now["branch"]):
                raise ValueError(f"Prepared {name} checkout changed")
            if name == "memory" and now and now["branch"] != "checkpoints":
                raise ValueError("Expected private checkpoints branch")
        if not verify:
            if not started:
                with receipt.open("xb") as f:
                    f.write(args.sha256.encode())
            for name in ("research", "memory", "wiki"):
                if not current[name]:
                    if p["repos"][name]:
                        raise ValueError(f"Missing prepared {name} checkout")
                    with tempfile.TemporaryDirectory(dir=root) as staging:
                        staged = Path(staging) / name
                        if name == "research":
                            git(root, "clone", "--quiet", "--no-local", "--branch", "main", str(human), str(staged))
                        else:
                            git(root, "init", "-q", "-b", "checkpoints" if name == "memory" else "literature", str(staged))
                        os.replace(staged, root / name)
            if git(repo, "branch", "--show-current") != BRANCH:
                git(repo, "switch", "-c", BRANCH, base)
            inspect.trial_directory(root).mkdir(exist_ok=True)
            (root / "tex-build").mkdir(exist_ok=True)
        elif not all(current.values()) or not all((root / d).is_dir() for d in ("tex-build", "test_space")):
            raise ValueError("Incomplete workspace")
        changed = 0
        for rel, record in p["files"].items():
            path = checked_path(root, rel)
            content = record["content"].encode()
            raw = state(path)
            if raw != content:
                if verify or inspect.digest(raw) != record["before"]:
                    raise ValueError(f"Unexpected file state: {rel}")
                upgrade.replace(path, content, path.stat().st_mode & 0o777 if path.exists() else 0o644)
                changed += 1
        if not verify:
            for folder, paths in ((repo, SHARED), (memory, ("checkpoint.md",))):
                if git(folder, "status", "--porcelain", "--", *paths):
                    git(folder, "add", "--", *paths)
                    git(folder, "commit", "--only", "-m", "Install reviewed research workflow", "--", *paths)
        expected = {rel.split("/",1)[1] for rel, rec in p["files"].items() if rel.startswith("research/")
                    and rec["before"] != inspect.digest(rec["content"].encode())}
        if (set(git(repo, "diff", "--name-only", base, "HEAD").splitlines()) != expected
                or git(repo, "status", "--porcelain") or git(memory, "status", "--porcelain", "--", "checkpoint.md")):
            raise ValueError("Review installation commits and outstanding changes")
        check_layout(root, human, workflow)
        registry(repo)
        for rel, record in p["files"].items():
            if state(checked_path(root, rel)) != record["content"].encode():
                raise ValueError(f"Installed contents changed: {rel}")
    # The installed session command acquires the workspace lock itself.
    tools = root / "workflow_tools"
    subprocess.run([sys.executable, tools / "research_state.py", human, "--check",
                    root / "AGENTS.md", memory / "checkpoint.md"], check=True)
    targets = json.loads((repo / "PROJECT.json").read_text())["tex"]["targets"]
    verify_references(human, targets, p.get("registration_scope"), p.get("input_mounts", {}),
                      tools / "provenance/scripts/benchmark.py")
    for script, arguments in (("check-baseline/scripts/session.py", ["resume", "--human", human]),
                              ("prepare-local-review/scripts/handoff.py", [human])):
        subprocess.run([sys.executable, tools / script, *arguments], cwd=root, check=True)
    print(f"Verified release {p['release']}. Installed files written: {changed}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "apply", "verify"):
        cmd = sub.add_parser(name)
        cmd.add_argument("workspace", type=Path)
        cmd.add_argument("plan", type=Path)
        if name == "plan":
            cmd.add_argument("--human", type=Path, required=True)
            cmd.add_argument("--choices", type=Path, required=True)
            cmd.add_argument("--profile", type=Path, help="reviewed integrated Markdown profile")
            cmd.add_argument("--workflow", type=Path, default=TOOLS.parent)
        else:
            cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()
    root = args.workspace.resolve(strict=True)
    if args.action == "plan":
        plan(args, root)
    else:
        execute(args, root)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
