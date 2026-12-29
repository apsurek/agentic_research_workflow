"""Plan, apply and verify a fresh local research workspace from a pinned release."""
import argparse
from datetime import datetime
import hashlib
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
from build_tex import target_paths, unique_fields
import workspace
import scientific_records

DIRECTORIES = ("test_space", "tex-build", "memory/inventory",
               "memory/validation", "memory/provenance")


def certify(repo, accepted, base):
    """Compare index and actual tracked bytes with the independent main tree."""
    tree = inspect.git(accepted, "ls-tree", "-rz", base, check=True).stdout
    index = inspect.git(repo, "ls-files", "--stage", "-z", check=True).stdout
    expected = {}
    for entry in tree.split(b"\0")[:-1]:
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.split()
        if kind != b"blob" or mode not in (b"100644", b"100755", b"120000"):
            raise ValueError("Unsupported tracked entry in accepted main")
        expected[name] = (mode, oid, b"0")
    actual = {}
    for entry in index.split(b"\0")[:-1]:
        header, name = entry.split(b"\t", 1)
        actual[name] = tuple(header.split())
    if actual != expected:
        raise ValueError("Research index differs from accepted main")
    for name, (mode, oid, _) in expected.items():
        path = repo / os.fsdecode(name)
        if path.parent.resolve() != path.parent:
            raise ValueError(f"Unexpected tracked parent link: {path}")
        if mode == b"120000" and path.is_symlink():
            data = os.fsencode(os.readlink(path))
            digest = hashlib.new("sha1" if len(oid) == 40 else "sha256",
                                 b"blob %d\0" % len(data) + data)
        elif (mode != b"120000" and not path.is_symlink() and path.is_file()
              and bool(path.stat().st_mode & 0o100) == (mode == b"100755")):
            digest = hashlib.new("sha1" if len(oid) == 40 else "sha256",
                                 b"blob %d\0" % path.stat().st_size)
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1048576), b""):
                    digest.update(chunk)
        else:
            raise ValueError(f"Tracked type or mode differs from accepted main: {path}")
        if digest.hexdigest().encode() != oid:
            raise ValueError(f"Tracked bytes differ from accepted main: {path}")


def fingerprint(repo, *, legacy_mask=None):
    """Include ignored files, empty directories, symlink targets, index and refs."""
    digest = hashlib.sha256()
    def add(data):
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    for args in (("ls-files", "--stage", "-z"), ("for-each-ref", "--format=%(refname) %(objectname)"),
                 ("symbolic-ref", "HEAD"), ("rev-parse", "HEAD")):
        add(inspect.git(repo, *args, check=True).stdout)
    legacy_masks = {0o022, 0o077}
    def walk(folder):
        for path in sorted(folder.iterdir()):
            if path == repo / ".git":
                continue
            add(os.fsencode(path.relative_to(repo)))
            mode = path.lstat().st_mode
            # Only for authenticating pre-fresh-4 preview clones during recovery.
            if legacy_mask is not None and not path.is_symlink():
                permissions = mode & 0o7777
                default = 0o777 if path.is_dir() or permissions & 0o100 else 0o666
                legacy_masks.intersection_update(m for m in (0o022, 0o077) if permissions == default & ~m)
                if not legacy_masks:
                    raise ValueError(f"Unexpected or mixed legacy checkout permissions: {path}")
                mode = (mode & ~0o7777) | (default & ~legacy_mask)
            add(str(mode).encode())
            if path.is_symlink():
                add(os.fsencode(os.readlink(path)))
            elif path.is_dir():
                walk(path)
            elif path.is_file():
                content = hashlib.sha256()
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        content.update(chunk)
                add(content.digest())
            else:
                raise ValueError(f"Unsupported research entry: {path}")
    walk(repo)
    return digest.hexdigest()


def registrations(repo, config):
    paths = target_paths(repo, json.dumps(config))
    for name, (source, pdf) in paths.items():
        if not source.is_file() or pdf.is_dir():
            raise ValueError(f"Missing source or invalid PDF destination for {name}")
    return paths


def git(path, *args):
    return inspect.git(path, *args, check=True).stdout.decode().strip()


def head(path):
    return inspect.resolve(path, "HEAD")


def check_layout(root, human, workflow):
    for source in (human, workflow):
        if root == source or root in source.parents or source in root.parents:
            raise ValueError("Separate the workspace and source checkouts")
    if os.path.lexists(root / ".git") or inspect.git(root, "rev-parse", "--git-dir", stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("Workspace must be outside Git working trees")
    for name in ("research", "memory", "wiki", "workflow_tools", *DIRECTORIES):
        folder = root / name
        if folder.resolve() != folder or folder.exists() and not folder.is_dir():
            raise ValueError(f"Unexpected workspace path: {folder}")
    inspect.trial_directory(root)
    build = root / "tex-build"
    if build.exists() and inspect.git(build, "rev-parse", "--git-dir", stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("tex-build must be outside Git working trees")
    for folder in (root / name for name in ("research", "memory", "wiki")):
        if folder.exists() and any(folder.iterdir()):
            if (not (folder / ".git").is_dir() or (folder / ".git").is_symlink() or (folder / ".git/objects/info/alternates").exists()
                    or Path(git(folder, "rev-parse", "--show-toplevel")) != folder
                    or (folder / git(folder, "rev-parse", "--git-common-dir")).resolve() != folder / ".git"):
                raise ValueError(f"Expected independent repository: {folder}")
    if Path(git(workflow, "rev-parse", "--show-toplevel")) != workflow:
        raise ValueError("Expected the workflow checkout root")
    if Path(git(human, "rev-parse", "--show-toplevel")) != human:
        raise ValueError("Expected the canonical checkout root")


def repo_state(root):
    result = {}
    for name in ("research", "memory", "wiki"):
        folder = root / name
        result[name] = ({"branch": git(folder, "branch", "--show-current"), "head": head(folder)}
                        if (folder / ".git").exists() else None)
    return result


def combine(existing, added):
    return existing.rstrip() + "\n\n" + added if existing.strip() else added


def verify_references(human, targets, scope, mounts, resolver, provenance):
    pins = {}
    if not targets and not scope:
        return pins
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
                       "--target", target, "--label", label, "--private-root", str(provenance),
                       "--document", targets[target]["source"]]
            for alias, location in mounts.items():
                command.extend(["--mount", f"{alias}={location}"])
            check = subprocess.run(command, capture_output=True, text=True)
            if not check.returncode:
                pins.setdefault(target, {})[label] = json.loads(check.stdout)["benchmark_sha256"]
            else:
                matches = inspect.git(human, "grep", "-l", "-F", "-e", f"\\label{{{label}}}",
                                      "main", "--", "*.tex")
                sources = matches.stdout.decode().strip() or "(no literal label found)"
                missing.append(f"{target} / {label}: {check.stderr.strip()}\n"
                               f"Candidate exhibit sources on main (verify inclusion):\n{sources}")
    if missing:
        raise ValueError("Installation blocked pending exhibit registration:\n" + "\n".join(missing)
                         + "\nFollow the exhibit registration procedure in WORKFLOW.md. "
                           "If the export chain is unresolved, ask which estimate export or build command supplied the exhibit. "
                           "Keep replay findings attributed to that replay. After private benchmark approval, regenerate the installation plan.")
    return pins


def prior_installation(args, root, human, workflow, baseline, release, repos):
    marker = state(checked_path(root, ".workflow-install"))
    token = args.supersede
    if not token:
        if marker is not None or args.previous_plan:
            raise ValueError("Existing installation, use upgrade, retry or --supersede OLD_SHA256")
        return None, {}
    if not re.fullmatch("[a-f0-9]{64}", token) or marker != token.encode():
        raise ValueError("Previous SHA-256 must match the active installation receipt")
    memory = root / "memory"
    archive = Path("plans/installations") / token
    saved = state(checked_path(memory, archive / "installation.json"))
    raw = args.previous_plan.read_bytes() if args.previous_plan else saved
    if not raw or inspect.digest(raw) != token or saved not in (None, raw):
        raise ValueError("Missing or changed approved plan, supply the original with --previous-plan")
    old = json.loads(raw, object_pairs_hook=unique_fields)
    if (old["version"] not in ("fresh-3", "fresh-4") or old["workspace"] != str(root)
            or old["human"] != str(human) or old["workflow"] != str(workflow)
            or old["baseline"] != list(baseline) or old["release"] == release
            or inspect.git(workflow, "merge-base", "--is-ancestor", old["release"], release).returncode):
        raise ValueError("Recovery requires the same sources and research baseline and an advanced workflow main")
    check_private(root / ".workflow-install")
    check_history(memory, old.get("recovery"))
    if repos["memory"] and repos["memory"]["head"] and inspect.git(
            memory, "cat-file", "-e", f"HEAD:{archive}/verification.json",
            stderr=subprocess.DEVNULL).returncode == 0:
        raise ValueError("Installation completed, use upgrade")
    for name, initial in old["repos"].items():
        if initial and repos[name] != initial:
            raise ValueError(f"Prepared {name} repository changed")
    if repos["research"]:
        repo = root / "research"
        if fingerprint(repo) != old["research_digest"]:
            if (old["version"] != "fresh-3" or old["repos"]["research"]
                    or not any(fingerprint(repo, legacy_mask=m) == old["research_digest"]
                               for m in (0o077, 0o022))):
                raise ValueError("Research checkout changed since interruption")
    guards = {}
    evidence = {"installation.json": raw, "installation.md": old["proposal"].encode(),
                "verification.json": verification_bytes(old, token)}
    if old.get("recovery"):
        evidence["superseded.sha256"] = old["recovery"]["sha256"].encode()
    for name, expected in evidence.items():
        path = checked_path(memory, archive / name)
        value = state(path)
        if value is not None:
            check_private(path)
            if value != expected:
                raise ValueError(f"Changed prior installation archive: {name}")
            guards[name] = inspect.digest(value)
    if repos["memory"]:
        check_staging(memory, ["checkpoint.md", str(archive)])
    for name, item in old["files"].items():
        value = state(checked_path(root, name))
        if value != item["content"].encode() and inspect.digest(value) != item["before"]:
            raise ValueError(f"Preserve and reconcile local changes before recovery: {name}")
    recovery = dict(sha256=token, release=old["release"], records=guards)
    if saved is None:
        recovery["original"] = raw.decode()
    return recovery, {name: item["content"] for name, item in old["files"].items()}


def verification_bytes(plan, token):
    result = dict(plan_sha256=token, research_commit=plan["baseline"][0].split()[-1],
                  release=plan["release"], research_digest=plan["research_digest"], verified=True,
                  files={k: inspect.digest(v["content"].encode()) for k, v in plan["files"].items()})
    return (json.dumps(result, indent=2) + "\n").encode()


def check_history(memory, recovery):
    """Follow only digest-bound plans, including interrupted predecessors."""
    seen = set()
    prior = None
    while recovery:
        token = recovery["sha256"]
        if not re.fullmatch("[a-f0-9]{64}", token) or token in seen:
            raise ValueError("Invalid recovery history")
        seen.add(token)
        archive = Path("plans/installations") / token
        original = recovery.get("original")
        raw = original.encode() if original is not None else None
        for name, expected in recovery["records"].items():
            if name not in ("installation.json", "installation.md", "verification.json", "superseded.sha256"):
                raise ValueError("Unknown prior record")
            path = checked_path(memory, archive / name)
            check_private(path)
            data = path.read_bytes()
            if inspect.digest(data) != expected:
                raise ValueError(f"Previous installation archive drift: {name}")
            if name == "installation.json":
                raw = data
        if not raw or inspect.digest(raw) != token:
            raise ValueError("Incorrect original plan")
        plan = json.loads(raw, object_pairs_hook=unique_fields)
        if prior is None:
            prior = plan
        recovery = plan.get("recovery")
    return prior


def check_staging(memory, paths, transition=None):
    # git diff --quiet can refresh the real index even with --no-optional-locks.
    # Inspect staged blobs directly, without relying on cached worktree stats.
    staged = inspect.git(memory, "diff", "--cached", "--no-renames", "--name-only",
                         "-z", "--", *paths, check=True).stdout
    for raw in staged.split(b"\0")[:-1]:
        name = os.fsdecode(raw)
        path = checked_path(memory, name)
        entries = inspect.git(memory, "ls-files", "--stage", "-z", "--", name,
                              check=True).stdout.split(b"\0")[:-1]
        if len(entries) == 1 and path.is_file():
            header, filename = entries[0].split(b"\t", 1)
            mode, oid, stage = header.split()
            if (filename == raw and mode == b"100644" and stage == b"0"
                    and not path.stat().st_mode & 0o111):
                indexed = inspect.git(memory, "cat-file", "blob", oid.decode(), check=True).stdout
                working = path.read_bytes()
                if indexed == working:
                    continue
                if name == "checkpoint.md" and transition:
                    prior, replacement = transition
                    key = "memory/checkpoint.md"
                    before = prior["files"][key]["content"].encode()
                    after = replacement["files"][key]
                    check_private(path)
                    if (indexed == before and inspect.digest(before) == after["before"]
                            and working == after["content"].encode()):
                        continue
        raise ValueError(f"Preserve staged private changes before recovery: {name}")


def plan(args, root):
    human, workflow = args.human.resolve(), args.workflow.resolve()
    check_layout(root, human, workflow)
    if args.plan and any(source == args.plan.resolve() or source in args.plan.resolve().parents for source in (human, workflow)):
        raise ValueError("Save the plan outside the source checkouts")
    baseline = research_state.snapshot(human)
    base = baseline[0].split()[-1]
    release = git(workflow, "rev-parse", "--verify", "refs/heads/main^{commit}")
    print("Accepted research main:", base, "\nWorkflow main:", release)
    print("Canonical working changes excluded from the clone:\n" + (git(human, "status", "--short") or "(none)"))
    repos = repo_state(root)
    for name, info in repos.items():
        print(f"{'Use prepared' if info else 'Create'} {name}/", info or "")
    print("Create or preserve private directories:", ", ".join(DIRECTORIES))
    repo = root / "research"
    if repos["research"]:
        if repos["research"]["head"] != base or git(repo, "status", "--porcelain"):
            raise ValueError("Prepared research checkout must be clean at the accepted commit")
    if repos["memory"] and repos["memory"]["branch"] != "checkpoints":
        raise ValueError("Select checkpoints in the prepared memory repository")
    recovery, previous = prior_installation(args, root, human, workflow, baseline, release, repos)
    if not recovery and repos["memory"] and git(root / "memory", "status", "--porcelain", "--", "checkpoint.md"):
        raise ValueError("Resolve pending edits to checkpoint.md before planning")

    setup = json.loads(args.choices.read_text(), object_pairs_hook=unique_fields)
    method = setup.get("review")
    if method not in ("local", "both"):
        raise ValueError("Select local or both for local handoff; use the hosted procedure for a hosted-only installation")
    zone = ZoneInfo(setup["timezone"])
    bundle = inspect.files(workflow, release)
    existing = {name: (state(checked_path(root, name)) or b"").decode()
                for name in workspace.PROFILES}
    if recovery:
        if existing["AGENTS.md"] == previous["AGENTS.md"]:
            existing["AGENTS.md"] = workspace.sections(existing["AGENTS.md"])["local"]
        if existing["WORKFLOW.md"] == previous["WORKFLOW.md"]:
            existing["WORKFLOW.md"] = ""
        if existing["PROJECT.md"] == previous["PROJECT.md"]:
            existing["PROJECT.md"] = existing["PROJECT.md"].replace(
                "`" + recovery["release"] + "`", "`" + release + "`", 1)
        obsolete = set(previous) - set(bundle) - set(workspace.PROFILES) - {"memory/checkpoint.md"}
        if any(checked_path(root, name).exists() for name in obsolete):
            raise ValueError("Reconcile retired workflow tools before recovery")
    if "Research workspace SHA-256:" in existing["AGENTS.md"]:
        raise ValueError("Existing startup baseline, use migration")
    defaults = json.loads(bundle.get("PROJECT.template.json", b"{}"))
    if defaults.get("schema_version") != 2:
        raise ValueError("Select a release supporting private workspace installation")
    config = json.loads(existing["PROJECT.json"] or "{}", object_pairs_hook=unique_fields)
    if not isinstance(config, dict):
        raise ValueError("Expected a private configuration object")
    for key, value in defaults.items():
        config.setdefault(key, value)
    tex = config["tex"]
    if not isinstance(tex, dict):
        raise ValueError("Expected private TeX settings")
    tex.setdefault("build_profile", defaults["tex"]["build_profile"])
    targets = tex.setdefault("targets", {})
    for name, target in setup.get("targets", {}).items():
        if name in targets and targets[name] != target:
            raise ValueError(f"Resolve competing target registration: {name}")
        targets[name] = target
    if "portable" in setup and tex.setdefault("portable", setup["portable"]) != setup["portable"]:
        raise ValueError("Conflicting portable build configuration")
    for alias, location in setup.get("outputs", {}).items():
        spec = dict(path=location, access="output")
        if config["external"].setdefault(alias, spec) != spec:
            raise ValueError(f"Conflicting output: {alias}")
    for alias, location in setup.get("inputs", {}).items():
        spec = dict(path=location, access="input")
        if config["external"].setdefault(alias, spec) != spec:
            raise ValueError(f"Conflicting input: {alias}")
    workspace.validate_config(root, config)
    config_text = json.dumps(config, indent=2, ensure_ascii=False) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        view = Path(tmp).resolve() / "research"
        git(root, "clone", "--quiet", "--no-local", "--branch", "main", str(human), str(view))
        if head(view) != base:
            raise ValueError("Source baseline changed")
        inventory_tex.inventory(view, base, [], private_targets=registrations(view, config))
        for item in (*workspace.PROFILES, "README", "README.md", "README.txt"):
            if os.path.lexists(view / item):
                print("Preserve research-owned file:", item)
        certify(repo if repos["research"] else view, view, base)
        expected = fingerprint(repo if repos["research"] else view)

    scope = setup.get("registration_scope")
    mounts = {k: v["path"] for k, v in config["external"].items() if v["access"] == "input"}
    with tempfile.TemporaryDirectory() as temp:
        resolver = Path(temp) / "benchmark.py"
        resolver.write_bytes(bundle["workflow_tools/provenance/scripts/benchmark.py"])
        (resolver.parent / "tex_dependencies.py").write_bytes(bundle["workflow_tools/tex_dependencies.py"])
        (resolver.parent / "private_reference.py").write_bytes(
            bundle["workflow_tools/provenance/scripts/private_reference.py"])
        pins = verify_references(human, targets, scope, mounts, resolver,
                                 root / "memory" / config["records"]["provenance"])

    values = dict(setup.get("fields", {}))
    values.setdefault("project", human.name)
    values.setdefault("project_source", "Canonical repository directory")
    values.setdefault("review_methods", ("Local Git" if method == "local" else "Local Git and GitHub") +
                      ". Canonical local main is the research review destination.")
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
    if not str(values.get("human_owner", "")).strip():
        raise ValueError("Supply fields.human_owner for chat review")
    values.setdefault("owner_source", "Installation choices")
    values.setdefault("tex_target_roles", "Pending onboarding" if not targets else "")
    profile = existing["PROJECT.md"]
    if args.profile:
        merged = args.profile.read_text()
        if profile.strip() and profile.strip() not in merged:
            raise ValueError("Preserve existing private PROJECT.md decisions in the supplied profile")
        profile = merged
    elif not (recovery and profile and release in profile):
        profile = combine(profile, bundle["PROJECT.template.md"].decode())
    missing = sorted({k for k in re.findall(r"{{(\w+)}}", profile) if not str(values.get(k, "")).strip()})
    for key in missing:
        values[key] = "Pending onboarding (dependent work blocked)"
    profile = re.sub(r"{{(\w+)}}", lambda m: str(values[m[1]]), profile)
    release_pins = re.findall(r"(?im)^\|\s*Workflow source[^|]*\|[^|\n]*?`([0-9a-f]{7,64})`", profile)
    if release_pins != [release] or base not in profile or "{{" in profile:
        raise ValueError("Integrated profile must identify the unique workflow pin and research base")
    roles = re.search(r"^## TeX targets\s*$([\s\S]*?)(?=^## |\Z)", profile, re.M)
    for name in targets:
        if not roles or not re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", roles[1]):
            raise ValueError(f"Missing project role for {name}")

    stamp = datetime.now(zone).isoformat(timespec="seconds")
    lines = "\n".join(baseline)
    start = (f"Read workspace WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md.\n"
             f"Canonical human checkout: {human}\nRead-only workflow source: {workflow}\n"
             f"Review methods: {method}. Human reviewer and merger: {values['human_owner']}\n"
             "Workflow skills directory: workflow_tools\nRead the relevant SKILL.md in workflow_tools/.\n"
             f"    python3 workflow_tools/research_state.py {shlex.quote(str(human))} --check AGENTS.md memory/checkpoint.md --accept-clean-advance\n\n{lines}\n")
    entry = (f"### {stamp} — installation\n{lines}\nWorkflow release: {release}\n"
             "Next action: verify workspace and await research authorization.\n")
    for alias, location in mounts.items():
        if not alias.strip() or not Path(location).is_absolute():
            raise ValueError("External input mappings need an alias and an absolute local path")
        source = Path(location).resolve(strict=True)
        if source == root or root in source.parents or source in root.parents or not os.access(source, os.R_OK):
            raise ValueError(f"Check read-only input location for {alias}")
        start += f"Read-only input {alias}: {source}\n"
    desired = {k: v.decode() for k, v in bundle.items() if k.startswith("workflow_tools/")}
    manual = bundle["WORKFLOW.md"].decode()
    if existing["WORKFLOW.md"] and existing["WORKFLOW.md"] != manual:
        raise ValueError("Reconcile existing workspace WORKFLOW.md before installation")
    desired["WORKFLOW.md"] = manual
    desired["AGENTS.md"] = workspace.instructions(canonical=bundle["AGENTS.md"].decode(),
                                                  startup=start, local=existing["AGENTS.md"])
    desired["PROJECT.md"] = profile
    desired["PROJECT.json"] = config_text
    prior = state(checked_path(root, "memory/checkpoint.md"))
    desired["memory/checkpoint.md"] = combine((prior or b"# Workspace checkpoints").decode(), entry)
    files = {}
    for rel, text in desired.items():
        local = checked_path(root, rel)
        before = state(local)
        prior_tool = previous[rel].encode() if rel in previous else None
        if rel.startswith("workflow_tools/") and before not in (None, text.encode(), prior_tool):
            raise ValueError(f"Existing tool requires integration: {rel}")
        files[rel] = dict(before=inspect.digest(before), content=text)
        inspect.difference(before, text.encode(), rel, rel + " (installed)")
    template = git(workflow, "show", release + ":INSTALLATION.template.md")
    settings = dict(project=values["project"], human=human, workspace=root, base=base,
                    release=release, review=method, reviewer=values["human_owner"],
                    timezone=zone.key, external=json.dumps(config["external"], ensure_ascii=False))
    def fill(match):
        value = str(settings[match[1]])
        if len(value.splitlines()) != 1 or "\n" in value or "\r" in value:
            raise ValueError("Expected single-line installation fields")
        return value.replace("|", r"\|")
    proposal = re.sub(r"{{(\w+)}}", fill, template) + "\n"
    if recovery:
        proposal += (f"\nSupersedes interrupted installation {recovery['sha256']} "
                     f"at {recovery['release']}. Preserve previous plan and receipt. "
                     "Obtain fresh chat approval for this replacement and its SHA-256.\n")
    print(proposal)
    print("Private retry receipt: .workflow-install (approved plan SHA-256)")
    if args.plan is None:
        args.plan = Path(tempfile.mkdtemp(prefix="installation-")) / "installation.json"
        print("Private draft:", args.plan)
    draft = dict(version="fresh-4", recovery=recovery, proposal=proposal, research_digest=expected,
                 workspace=str(root), human=str(human), workflow=str(workflow), release=release,
                 baseline=baseline, repos=repos, files=files, registration_scope=scope,
                 benchmark_pins=pins, input_mounts=mounts)
    upgrade.save_plan(root, args.plan, draft)


def check_private(path):
    if path.stat().st_nlink != 1 or path.stat().st_mode & 0o7777 not in (0o400, 0o600):
        raise ValueError(f"Unsafe private file permissions or links: {path}")


def execute(args, root):
    archive = Path("plans/installations") / args.sha256
    if not re.fullmatch("[a-f0-9]{64}", args.sha256):
        raise ValueError("Expected approved SHA-256")
    if args.plan is None:
        args.plan = checked_path(root, Path("memory") / archive / "installation.json")
    data = args.plan.read_bytes()
    if inspect.digest(data) != args.sha256:
        raise ValueError("Plan differs from approved SHA-256")
    p = json.loads(data, object_pairs_hook=unique_fields)
    if p["version"] not in ("fresh-3", "fresh-4") or p["workspace"] != str(root):
        raise ValueError("Incorrect plan or workspace")
    human, workflow = Path(p["human"]), Path(p["workflow"])
    if any(workspace.overlaps(folder, args.plan.resolve()) for folder in (human, workflow)):
        raise ValueError("Plan must be outside canonical checkouts")
    check_layout(root, human, workflow)
    if research_state.snapshot(human) != p["baseline"] or git(workflow, "rev-parse", "refs/heads/main") != p["release"]:
        raise ValueError("Source baseline changed; replan")
    base = p["baseline"][0].split()[-1]
    verify = args.action == "verify"
    repo, memory = root / "research", root / "memory"
    with upgrade.workspace_lock(root):
        receipt = checked_path(root, ".workflow-install")
        started = state(receipt) == args.sha256.encode()
        recovery = p.get("recovery")
        previous_paths = []
        transition = None
        if recovery:
            old = recovery["sha256"]
            if not started and state(receipt) != old.encode():
                raise ValueError("Recovery receipt changed")
            prior = check_history(memory, recovery)
            previous = Path("plans/installations") / old
            previous_paths.extend(str(previous / name) for name in recovery["records"])
            previous_paths.append(str(archive / "superseded.sha256"))
            if started:
                transition = (prior, p)
        if receipt.exists() and not started and not recovery:
            raise ValueError("Another installation owns this workspace")
        if recovery or (started and p["version"] == "fresh-4"):
            check_private(receipt)
        current = repo_state(root)
        # Recovery archives the replacement before changing ownership. A crash
        # between those actions may leave a newly initialized private repo.
        expected_repos = p["repos"].copy()
        if (recovery and not expected_repos["memory"] and
                current["memory"] == {"branch": "checkpoints", "head": None}):
            expected_repos["memory"] = current["memory"]
        if not started and (verify or current != expected_repos):
            raise ValueError("Workspace differs from plan or installation has not started")
        tools = {k: v for k, v in inspect.files(workflow, p["release"]).items()
                 if k.startswith("workflow_tools/")}
        if set(p["files"]) != set(tools) | set(workspace.PROFILES) | {"memory/checkpoint.md"}:
            raise ValueError("Unexpected installation destinations")
        config = json.loads(p["files"]["PROJECT.json"]["content"], object_pairs_hook=unique_fields)
        records, _ = workspace.validate_config(root, config)
        directories = [root / name for name in DIRECTORIES] + scientific_records.layout(records)
        if not verify and not os.access(root, os.W_OK | os.X_OK):
            raise ValueError("Workspace needs write access")
        for rel, record in p["files"].items():
            if rel in tools and record["content"].encode() != tools[rel]:
                raise ValueError(f"Tool differs from release: {rel}")
            raw = state(checked_path(root, rel))
            if inspect.digest(raw) != record["before"] and not (started and raw == record["content"].encode()):
                raise ValueError(f"Drift before installation: {rel}")
        if current["research"]:
            if fingerprint(repo) != p["research_digest"]:
                raise ValueError("Research checkout changed")
        elif p["repos"]["research"]:
            raise ValueError("Missing prepared research checkout")
        for name in ("memory", "wiki"):
            old, now = p["repos"][name], current[name]
            if old and (not now or old["branch"] != now["branch"]):
                raise ValueError(f"Prepared {name} checkout changed")
            if name == "memory" and now and now["branch"] != "checkpoints":
                raise ValueError("Expected private checkpoints branch")
        if not verify and current["memory"]:
            check_staging(memory, ["checkpoint.md", *previous_paths, str(archive)], transition)
        if recovery and not started and state(receipt) != recovery["sha256"].encode():
            raise ValueError("Prior receipt changed during preflight")
        if not verify and not started and not recovery:
            upgrade.replace(receipt, args.sha256.encode(), 0o600)
        def preserve(name, content):
            path = checked_path(memory, archive / name)
            if not path.exists() and not verify:
                upgrade.replace(path, content, 0o600)
            if state(path) != content:
                raise ValueError(f"Missing or changed installation archive: {name}")
            if p["version"] == "fresh-4":
                check_private(path)

        for name in ("memory", "research", "wiki"):
            if not current[name] and not verify:
                if p["repos"][name]:
                    raise ValueError(f"Missing prepared {name} checkout")
                with tempfile.TemporaryDirectory(dir=root) as staging:
                    staged = Path(staging) / name
                    if name == "research":
                        git(root, "clone", "--quiet", "--no-local", "--branch", "main", str(human), str(staged))
                    else:
                        git(root, "init", "-q", "-b", "checkpoints" if name == "memory" else "literature", str(staged))
                    os.replace(staged, root / name)
            if name == "memory":
                preserve("installation.json", data)
                preserve("installation.md", p["proposal"].encode())
                if recovery:
                    preserve("superseded.sha256", recovery["sha256"].encode())
                    if not started and not verify:
                        if state(receipt) != recovery["sha256"].encode():
                            raise ValueError("Refusing to replace changed receipt")
                        check_private(receipt)
                        check_history(memory, recovery)
                        upgrade.replace(receipt, args.sha256.encode(), 0o600)
        if not verify:
            for directory in directories:
                directory.mkdir(parents=True, exist_ok=True)
        if not all(d.is_dir() for d in directories) or not repo.is_dir():
            raise ValueError("Incomplete workspace")
        if fingerprint(repo) != p["research_digest"]:
            raise ValueError("Research checkout changed")
        changed = 0
        for rel, record in p["files"].items():
            path = checked_path(root, rel)
            content = record["content"].encode()
            raw = state(path)
            private = p["version"] == "fresh-4" and not rel.startswith("workflow_tools/")
            if raw != content:
                if verify or inspect.digest(raw) != record["before"]:
                    raise ValueError(f"Unexpected file state: {rel}")
                mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
                if private:
                    mode &= 0o600
                upgrade.replace(path, content, mode)
                changed += 1
            if private:
                check_private(path)
        installed = workspace.Workspace.open(root)
        registrations(repo, installed.config)
        for rel, record in p["files"].items():
            if state(checked_path(root, rel)) != record["content"].encode():
                raise ValueError(f"Installed contents changed: {rel}")
        subprocess.run([sys.executable, "-B", installed.tools / "research_state.py", human,
                        "--check", root / "AGENTS.md", memory / "checkpoint.md"], check=True)
        pins = verify_references(human, installed.config["tex"]["targets"], p["registration_scope"],
                                 p["input_mounts"], installed.tools / "provenance/scripts/benchmark.py",
                                 installed.records["provenance"])
        if pins != p.get("benchmark_pins", {}):
            raise ValueError("Private benchmarks changed since installation planning")
        certify(repo, human, base)
        if head(repo) != base or fingerprint(repo) != p["research_digest"]:
            raise ValueError("Research checkout changed")
        if git(workflow, "rev-parse", "refs/heads/main") != p["release"]:
            raise ValueError("Workflow main advanced during installation, replan with --supersede")
        if recovery:
            check_history(memory, recovery)
            check_private(receipt)
        preserve("verification.json", verification_bytes(p, args.sha256))
        paths = ["checkpoint.md", *previous_paths, *(str(archive / f) for f in
                 ("installation.md", "installation.json", "verification.json"))]
        if not verify and git(memory, "status", "--porcelain", "--", *paths):
            git(memory, "add", "--", *paths)
            git(memory, "commit", "--only", "-m", "Record verified private installation", "--", *paths)
        git(memory, "ls-files", "--error-unmatch", *paths)
        if git(memory, "status", "--porcelain", "--", *paths):
            raise ValueError("Uncommitted installation records")
        print("Private installation archive:", memory / archive)
    print(f"Verified unchanged research baseline {base}")
    print(f"Verified release {p['release']}. Installed files written: {changed}")


def main():
    # Use the same restrictive creation policy for the preview clone, the
    # installed clone and all private records. Never chmod a research tree.
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "apply", "verify"):
        cmd = sub.add_parser(name)
        cmd.add_argument("workspace", type=Path)
        cmd.add_argument("plan", type=Path, nargs="?")
        if name == "plan":
            cmd.add_argument("--human", type=Path, required=True)
            cmd.add_argument("--supersede", help="SHA-256 of an interrupted installation after main advanced")
            cmd.add_argument("--previous-plan", type=Path, help="Original approved draft if not archived")
            cmd.add_argument("--choices", type=Path, required=True)
            cmd.add_argument("--profile", type=Path, help="reviewed integrated Markdown profile")
            cmd.add_argument("--workflow", type=Path, default=TOOLS.parent)
        else:
            cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()

    root = workspace.absolute(args.workspace.absolute())
    if args.plan and root in args.plan.resolve().parents:
        raise ValueError("Use an external plan")
    if args.action == "plan":
        with upgrade.workspace_lock(root):
            plan(args, root)
    else:
        execute(args, root)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
