"""Private workflow records. Research paths keep their original coordinate system."""
import hashlib
import os
import json
from pathlib import Path

import workspace


# Record name -> configured memory area, relative location, legacy location.
LOCATIONS = {
    "pipeline": ("inventory", "PIPELINE.json", "PIPELINE.json"),
    "coverage": ("inventory", "audit", "audit"),
    "units": ("validation", "APPROVAL_UNITS.json", "APPROVAL_UNITS.json"),
    "ledger": ("validation", "approvals/FLOW_APPROVALS.json", "FLOW_APPROVALS.json"),
    "runs": ("validation", "runs", ".pipeline-runs"),
    "graph": ("provenance", "PROVENANCE.json", "PROVENANCE.json"),
    "references": ("provenance", "references/EXHIBIT_REFERENCES.json", "EXHIBIT_REFERENCES.json"),
    "links": ("provenance", "proposals/EXHIBIT_LINKS.proposed.json", "EXHIBIT_LINKS.proposed.json"),
    "confirmations": ("provenance", "export_confirmations", "export_confirmations"),
}
DIRECTORIES = {"coverage", "runs", "confirmations"}
SETTINGS = {"pipeline": "pipeline", "units": "approval_units"}


def layout(records):
    result = {path for path in records.values()}
    for key, (kind, name, _) in LOCATIONS.items():
        path = workspace.below(records[kind], name)
        result.add(path if key in DIRECTORIES else path.parent)
    for kind, name in (("inventory", "operations"), ("validation", "comparisons"),
                       ("provenance", "inputs"), ("provenance", "outputs")):
        result.add(workspace.below(records[kind], name))
    for path in result:
        if path.exists() and not path.is_dir():
            raise ValueError(f"Invalid private record directory: {path}")
    return sorted(result)


class Records:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        self.ws = workspace.installed_workspace(self.repo)
        if not self.ws:
            for parent in (self.repo, *self.repo.parents):
                if all((parent / child).is_dir() for child in ("research", "memory", "wiki")):
                    raise ValueError("Specify the installed research root with --repo")

            # Only an explicit, path-scoped opt-in may use the practice layout.
            # Never infer permission from repository contents or PROJECT.json.
            if os.environ.get("WORKFLOW_EXAMPLE_ROOT") != str(self.repo):
                raise ValueError("Private records require an installed workspace")

    def path(self, key, project=None, override=None):
        kind, name, legacy = LOCATIONS[key]
        if key in SETTINGS:
            name = legacy = (project or {}).get(SETTINGS[key], name)
        if self.ws:
            base = self.ws.records[kind]
            if override is not None:
                name = workspace.absolute(Path(override).absolute()).relative_to(base)
            return workspace.below(base, name)
        # Uninstalled, self-contained analysis examples keep their original paths.
        return Path(override).resolve() if override is not None else workspace.below(self.repo, legacy)


def legacy_files(repo, cfg):
    """Enumerate candidate metadata only. Never traverse arbitrary dataset trees."""
    candidates = {}
    for key, (kind, _, legacy) in LOCATIONS.items():
        if key in SETTINGS:
            legacy = cfg.get(SETTINGS[key], legacy)
        path = workspace.below(repo, legacy)
        if key in SETTINGS and path.suffix != ".json":
            continue
        if key in DIRECTORIES:
            paths = (path / n for n in ("FLOW_COVERAGE.json", "FLOW_COVERAGE.md",
                     "APPROVAL_UNITS.proposed.json")) if key == "coverage" else path.glob("*.json")
        else:
            paths = [path]
        for candidate in paths:
            if candidate.is_file():
                candidates[str(candidate.relative_to(repo))] = key
    for name in ("FLOW_COVERAGE.json", "FLOW_COVERAGE.md", "APPROVAL_UNITS.proposed.json"):
        if (repo / name).is_file():
            candidates[name] = "coverage"
    return dict(sorted(candidates.items()))


def imports(repo, cfg, selected):
    candidates = legacy_files(repo, cfg)
    result = {}
    for name in selected:
        if name not in candidates:
            raise ValueError(f"Unknown scientific record: {name}")
        source = workspace.below(repo, name)
        raw = source.read_bytes()
        if source.suffix == ".json":
            json.loads(raw, object_pairs_hook=workspace.unique)
        result[name] = dict(kind=candidates[name], sha256=hashlib.sha256(raw).hexdigest(),
                            size=len(raw), status="historical-unverified")
    return result
