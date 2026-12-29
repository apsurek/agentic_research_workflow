"""Private workspace paths. Never infer a project from a research profile.

Use Workspace.open(explicit_root) from arbitrary directories, or open() from
the workspace and its descendants. Paths are checked on resolution. Callers
must recheck destinations under their operation lock before writing.
"""
import json
import os
from pathlib import Path
import re
import subprocess

PROFILES = ("AGENTS.md", "WORKFLOW.md", "PROJECT.md", "PROJECT.json")
RECORDS = ("inventory", "validation", "provenance")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate configuration key: {key}")
        result[key] = value
    return result


def absolute(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or path.resolve() != path:
        raise ValueError(f"Expected a canonical absolute path: {path}")
    return path


def below(root, name):
    """Resolve a relative name, including prospective files, without symlinks."""
    path = Path(name)
    if (not str(name) or path.is_absolute() or ".." in path.parts
            or any(part.casefold() == ".git" for part in path.parts)):
        raise ValueError(f"Unsafe relative path: {name}")
    result = absolute(root / path)
    if result.is_symlink() or (result.is_file() and result.stat().st_nlink > 1):
        raise ValueError(f"Unexpected link: {result}")
    return result


def overlaps(a, b):
    return a == b or a in b.parents or b in a.parents


def git(directory, *args):
    # Ambient Git overrides must not redirect identity checks.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "--no-optional-locks", "-C", directory,
                           "rev-parse", *args], env=env, capture_output=True, text=True)


def check_layout(root):
    absolute(root)
    if (not root.is_dir() or os.path.lexists(root / ".git")
            or git(root, "--git-dir").returncode == 0):
        raise ValueError("Workspace must be an ordinary directory outside Git")
    for name in ("research", "memory", "wiki"):
        repo = below(root, name)
        metadata = repo / ".git"
        if not metadata.is_dir() or metadata.is_symlink():
            raise ValueError(f"Expected independent Git metadata in {repo}")
        info = git(repo, "--show-toplevel", "--absolute-git-dir", "--git-common-dir")
        lines = info.stdout.splitlines()
        if (info.returncode or len(lines) != 3 or Path(lines[0]) != repo
                or Path(lines[1]) != metadata or (repo / lines[2]).resolve() != metadata
                or (metadata / "objects/info/alternates").exists()):
            raise ValueError(f"Expected independent checkout: {repo}")


def discover(start):
    candidates = []
    for parent in (start, *start.parents):
        if all((parent / child).is_dir() for child in ("research", "memory", "wiki")):
            candidates.append(parent)
    if len(candidates) != 1:
        raise ValueError("Missing or ambiguous workspace, specify --workspace")
    return candidates[0]


def validate_config(root, cfg):
    """Validate private destinations before installation and on every open."""
    memory = root / "memory"

    if (not isinstance(cfg, dict) or type(cfg.get("schema_version")) is not int
            or cfg["schema_version"] != 2 or not isinstance(cfg.get("research"), dict)
            or cfg["research"].get("path") != "research"):
        raise ValueError("Expected workspace schema 2 and independent research/ checkout")
    tex = cfg.get("tex")
    if not isinstance(tex, dict) or not isinstance(tex.get("targets"), dict):
        raise ValueError("Expected TeX target mapping")
    records = cfg.get("records")
    if not isinstance(records, dict) or set(records) != set(RECORDS):
        raise ValueError("Expected inventory, validation and provenance record paths")
    records_out = {}
    for key, location in records.items():
        if not isinstance(location, str):
            raise ValueError(f"Invalid record location: {key}")
        path = below(memory, location)
        if (path == memory or path.relative_to(memory).parts[0] in
                {"checkpoint.md", "configuration", "runtime"} or (path.exists() and not path.is_dir())
                or any(overlaps(path, prior) for prior in records_out.values())):
            raise ValueError(f"Conflicting record location: {path}")
        records_out[key] = path
    mounts = {}
    if not isinstance(cfg.get("external"), dict):
        raise ValueError("Expected external alias mapping")
    for alias, spec in cfg["external"].items():
        if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", alias)
                or not isinstance(spec, dict) or not isinstance(spec.get("path"), str)
                or spec.get("access") not in ("input", "output")):
            raise ValueError(f"Invalid external mapping: {alias}")
        path = absolute(spec["path"])
        if (overlaps(root, path) or ".git" in path.parts or not path.is_dir()
                or any(overlaps(path, prior) for prior, _ in mounts.values())):
            raise ValueError(f"Missing or overlapping external directory: {path}")
        mounts[alias] = (path, spec["access"])
    if "portable" in tex:
        from build_profiles import settings
        settings(cfg)
    return records_out, mounts


class Workspace:
    @classmethod
    def open(cls, workspace=None, *, start=None, repo=None):
        root = (absolute(Path(workspace).absolute()) if workspace is not None
                else discover(absolute(Path(start or Path.cwd()).absolute())))
        if repo is not None and absolute(Path(repo).absolute()) != root / "research":
            raise ValueError("Research checkout conflicts with workspace")
        return cls(root)

    def __init__(self, root):
        check_layout(root)
        self.root = root
        self.research = root / "research"
        self.memory = root / "memory"
        self.wiki = root / "wiki"
        agent = below(root, "AGENTS.md")
        text = agent.read_text() if agent.is_file() else ""
        names = re.findall(r"^Workflow skills directory: (.+)$", text, re.M)
        if len(names) > 1:
            raise ValueError("Conflicting installed tool directories")
        self.tools = below(root, names[0].strip() if names else "workflow_tools")
        if self.tools == root or any(overlaps(self.tools, d) for d in (self.research, self.memory, self.wiki)):
            raise ValueError("Invalid installed tool directory")
        self.build = below(root, "tex-build")
        self.trials = below(root, "test_space")
        for directory in (self.tools, self.build, self.trials):
            if not directory.is_dir() or git(directory, "--git-dir").returncode == 0:
                raise ValueError(f"Expected ordinary workspace directory: {directory}")
        self.profiles = {name: below(root, name) for name in PROFILES}
        for path in self.profiles.values():
            if not path.is_file() or not path.read_bytes().strip():
                raise ValueError(f"Missing or empty workspace profile: {path}")
        self.config = json.loads(self.profiles["PROJECT.json"].read_text(),
                                 object_pairs_hook=unique)
        self.records, self.mounts = validate_config(root, self.config)

    def baseline_records(self, human):
        if overlaps(self.root, human.resolve()):
            raise ValueError("Keep the authoritative checkout outside the workspace")
        startup = self.profiles["AGENTS.md"]
        text = startup.read_text()
        if text.startswith("<!-- begin canonical -->"):
            text = sections(text)["startup"]
        recorded = re.findall(r"^Canonical human checkout: (.+)$", text, re.M)
        if recorded and recorded != [str(human.resolve())]:
            raise ValueError("Canonical checkout conflicts with workspace startup")
        checkpoint = below(self.memory, "checkpoint.md")
        if not checkpoint.is_file():
            raise ValueError("Missing private checkpoint")
        return startup, checkpoint

    def source(self, name):
        return below(self.research, name)

    def record(self, kind, name="."):
        if kind not in self.records:
            raise ValueError(f"Unknown record category: {kind}")
        return below(self.records[kind], name)

    def external(self, name, *, write=False):
        """Absolute paths require the same approved directory as alias paths."""
        if Path(name).is_absolute():
            path = absolute(name)
            for alias, (root, _) in self.mounts.items():
                if root == path or root in path.parents:
                    return self.external(f"{alias}:{path.relative_to(root)}", write=write)
            raise ValueError(f"Unregistered external path: {name}")
        alias, sep, relative = str(name).partition(":")
        if not sep or alias not in self.mounts:
            raise ValueError(f"Unknown external alias: {alias}")
        root, access = self.mounts[alias]
        if write and access != "output":
            raise ValueError(f"Read-only input: {alias}")
        return below(root, relative)


SECTIONS = ("canonical", "startup", "local")


def instructions(*, canonical, startup, local):
    """Frame each block with one extra newline so even trailing blanks survive."""
    parts = []
    for name, text in zip(SECTIONS, (canonical, startup, local)):
        if re.search(r"^<!-- (begin|end) (canonical|startup|local) -->$", text, re.M):
            raise ValueError(f"Reserved instruction delimiter inside {name}")
        parts.append(f"<!-- begin {name} -->\n{text}\n<!-- end {name} -->\n")
    return "\n".join(parts)


def sections(text):
    """Never discard unclassified local edits outside the managed sections."""
    # Earlier helpers appended clean advances after the last managed block.
    marker = "<!-- end local -->\n"
    prefix, boundary, suffix = text.partition(marker)
    if boundary and suffix and re.fullmatch(
            r"(?:\n[^\n]+ — Accepted clean main advance from [0-9a-f]+\.\n"
            r"Research main: [0-9a-f]+\nResearch workspace SHA-256: [0-9a-f]{64}\n)+", suffix):
        blocks = sections(prefix + boundary)
        blocks["startup"] += suffix
        return blocks
    result = {}
    remaining = text
    for name in SECTIONS:
        prefix = f"<!-- begin {name} -->\n"
        if not remaining.startswith(prefix):
            raise ValueError(f"Reconcile workspace instructions before updating {name}")
        body, end, remaining = remaining[len(prefix):].partition(f"\n<!-- end {name} -->\n")
        if not end:
            raise ValueError(f"Missing end of {name}")
        result[name] = body
        remaining = remaining.removeprefix("\n")
    if instructions(**result) != text:
        raise ValueError("Unclassified workspace instructions")
    return result


def check_production_text(text):
    # Conservative literal check. Computed paths still require review and replay.
    if re.search(r"(?<![\w.-])test_space(?:[/\\]|[\x22\x27]|$)", text, re.I):
        raise ValueError("Production code cannot reference test_space")


def artifact_name(item):
    return (item["mount"] + ":" if "mount" in item else "") + item["path"]


def production_mounts(ws, mounts):
    if ws:
        for alias, path in mounts.items():
            if overlaps(ws.trials, path):
                raise ValueError("Production mounts must exclude test_space")
            if alias not in ws.mounts or ws.mounts[alias][0] != path:
                raise ValueError(f"Unregistered production mount: {alias}")
    return mounts


def installed_workspace(repo):
    repo = Path(repo).resolve()
    root = repo.parent
    if repo.name == "research" and any((root / item).exists() for item in
            (".workflow-install", "memory", "wiki", "workflow_tools", "PROJECT.json")):
        return Workspace.open(root, repo=repo)
    return None


def project_path(repo):
    """Require private configuration in installations, allow standalone analysis inputs."""
    repo = Path(repo).resolve()
    ws = installed_workspace(repo)
    if ws:
        return ws.profiles["PROJECT.json"]
    path = repo / "PROJECT.json"
    if path.exists() and json.loads(path.read_text(), object_pairs_hook=unique).get("schema_version") == 1:
        raise ValueError("Legacy schema 1 requires explicit migration")
    return path
