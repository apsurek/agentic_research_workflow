"""Propose private configuration from explicitly selected legacy records."""
import json
import re
from pathlib import Path

import inspect_workspace as inspect
import workspace


def render(repo, revision, template_name, **values):
    source = inspect.git(repo, "show", f"{revision}:{template_name.upper()}.template.md",
                         check=True).stdout.decode()
    return re.sub(r"{{(\w+)}}", lambda m: str(values[m[1]]), source)


def inventory(repo, old):
    names = (*workspace.PROFILES, "PIPELINE.json", "PROVENANCE.json", "EXHIBIT_REFERENCES.json",
             "FLOW_APPROVALS.json", "APPROVAL_UNITS.json", "APPROVAL_UNITS.proposed.json",
             "FLOW_COVERAGE.json", "FLOW_COVERAGE.md", "EXHIBIT_LINKS.proposed.json",
             "audit", "agent_memory", ".pipeline-runs", "export_confirmations")
    result = {}
    for name in names:
        path = repo / name
        if not path.exists() and not path.is_symlink():
            continue
        status = inspect.git(repo, "status", "--porcelain", "--ignored", "--", name,
                             check=True).stdout.decode().strip()
        category = "unclassified, preserve in place"
        if path.is_symlink() or not path.is_file():
            category = "link or directory, review separately"
        elif name in workspace.PROFILES:
            raw = path.read_bytes()
            if raw == old.get(name):
                category = "exact release match"
            elif name in old and old[name].strip() in raw:
                category = "mixed release and local content"
            elif name.startswith("PROJECT"):
                category = "profile selected by --legacy, verify ownership"
            else:
                category = "modified or unrelated, explicit classification required"
        result[name] = dict(status=status or "tracked clean", classification=category)
    return result


def convert(root, original, defaults, startup):
    cfg = dict(original)
    version = cfg.get("schema_version")
    if type(version) is not int or version not in (1, 2) or defaults.get("schema_version") != 2:
        raise ValueError("Unsupported schema, require reviewed schema 1 to 2 migration")
    if version == 1:
        cfg["schema_version"] = 2
        if "obtain the researcher's baseline decision" in startup:
            cfg.setdefault("baseline_policy", "confirm")
        for key, value in defaults.items():
            cfg.setdefault(key, value)
        for alias, location in re.findall(r"^Read-only input ([^:]+): (.+)$", startup, re.M):
            spec = dict(path=location, access="input")
            if cfg["external"].setdefault(alias, spec) != spec:
                raise ValueError(f"Conflicting input alias: {alias}")
    workspace.validate_config(root, cfg)
    return cfg


def instructions(root, old, new, legacy, choices, merge):
    text = workspace.below(root, "AGENTS.md").read_text()
    if not legacy and text.startswith("<!-- begin canonical -->"):
        parts = workspace.sections(text)
        parts["canonical"] = merge("AGENTS.md", old["AGENTS.md"], parts["canonical"].encode(),
                                   new["AGENTS.md"]).decode()
        return workspace.instructions(**parts), None
    if not legacy:
        raise ValueError("Reconcile unsectioned private instructions before upgrade")
    local = []
    manual = new["WORKFLOW.md"]
    for name in ("AGENTS.md", "WORKFLOW.md"):
        path = root / "research" / name
        if not path.exists() and not path.is_symlink():
            continue
        prior = old[name].decode().strip()
        if choices.get(name) == "research":
            continue
        raw = workspace.below(root / "research", name).read_text()
        if raw.strip() == prior:
            continue
        if prior and raw.count(prior) == 1:
            extra = raw.replace(prior, "", 1)
        elif choices.get(name) == "local":
            extra = raw
        else:
            raise ValueError(f"Classify {name} as research or local before extracting")
        if name == "AGENTS.md":
            local.append(extra)
        else:
            manual += b"\n" + extra.encode()
    startup = text.replace("Read research/AGENTS.md, research/PROJECT.md and memory/checkpoint.md.",
                           "Read workspace WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md.")
    return workspace.instructions(canonical=new["AGENTS.md"].decode(), startup=startup,
                                  local="\n".join(local)), manual


def startup(text, skill, human):
    """Keep legacy local guidance while moving management commands to private paths."""
    for name in workspace.PROFILES:
        text = text.replace("research/" + name, name)
    text = re.sub(r"(?m)^([ \t]*python3 )research_state\.py ", lambda m:
                  m[1] + str(skill / "research_state.py") + " ", text)
    for key, value in (("Workflow skills directory", skill), ("Canonical human checkout", human)):
        existing = re.findall(rf"^{key}: (.+)$", text, re.M)
        if existing and existing != [str(value)]:
            raise ValueError(f"Conflicting {key} in workspace startup")
        if not existing:
            text += f"\n{key}: {value}\n"
    return text
