"""Plan or run numbered empirical steps from PIPELINE.json, in repository-relative coordinates."""

import argparse
from contextlib import contextmanager
import fcntl
from graphlib import TopologicalSorter
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workspace import artifact_name, check_production_text, installed_workspace, production_mounts, project_path
from scientific_records import Records
import tempfile
from datetime import datetime, timezone

from jsonschema import validate, ValidationError

STAGES = {
    "00_download_data": "raw",
    "10_process_raw": "processed",
    "20_combine_data": "combined",
    "30_estimate": "estimated",
    "40_exhibits": "exhibit",
}
SCRIPT = re.compile(r"^\d{3}_[a-z0-9_]+\.(py|r|rmd|qmd|do|ipynb|sh)$", re.I)


def unique(pairs):
    doc = {}
    for k, v in pairs:
        if k in doc:
            raise ValueError(f"Duplicate key {k}")
        doc[k] = v
    return doc


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def inside(root, name):
    path = (root / name).resolve()
    if (
        Path(name).is_absolute()
        or not path.is_relative_to(root)
        or ".git" in path.relative_to(root).parts
    ):
        raise ValueError(f"Expected a path inside {root}: {name}")
    return path


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


class Pipeline:
    def __init__(self, repo, *, inventory=False):
        self.root = repo.resolve()
        project = read(project_path(self.root))
        self.records = Records(self.root)
        self.manifest = self.records.path("pipeline", project)
        raw = self.manifest.read_bytes()
        self.pipeline_hash = hashlib.sha256(raw).hexdigest()
        self.doc = json.loads(raw, object_pairs_hook=unique)
        validate(self.doc, read(Path(__file__).resolve().parents[1] / "schema.json"))
        self.art = self.doc["artifacts"]
        self.steps = self.doc["steps"]
        self.targets = self.doc["targets"]
        self.owner = {}
        paths = set()
        scripts = set()
        slots = set()
        for key, a in self.art.items():
            if "mount" in a and self.records.ws:
                if not a["path"].strip() or a["path"] == "." or str(Path(a["path"])) != a["path"]:
                    raise ValueError("Noncanonical external artifact path")
                path = self.records.ws.external(artifact_name(a), write=a["role"] == "generated")
                if a["role"] == "generated" and a["mount"].lower() == "raw":
                    raise ValueError("Raw storage cannot receive generated outputs")
            else:
                path = inside(self.root, a["path"])
            loc = (a.get("mount"), path)
            if loc in paths or key in self.steps:
                raise ValueError(f"Duplicate artifact path or node ID: {key}")
            paths.add(loc)
        for key, s in self.steps.items():
            file = inside(self.root, s["script"])
            relative = file.relative_to(self.root)
            if (
                len(relative.parts) < 3
                or relative.parts[0] != "code"
                or relative.parts[1] not in STAGES
                or not SCRIPT.fullmatch(file.name)
                or not file.is_file()
            ):
                raise ValueError(f"{key}: expected a numbered script under a managed stage: {relative}")
            if "stage" in s and relative.parts[1] != "10_process_raw":
                raise ValueError(f"{key}: use the stage override only for cleaning or processing")
            slot = (file.parent, file.name[:3])
            if slot in slots:
                raise ValueError(f"{key}: duplicate script number in {file.parent}")
            if self.records.ws:
                check_production_text(file.read_text())
                check_production_text(json.dumps([s["command"], s.get("checks", [])]))
            if s["anchor"] not in file.read_text():
                raise ValueError(f"{key}: missing code anchor")
            slots.add(slot)
            scripts.add(file)
            if s["command"].count("{script}") != 1 or not inside(self.root, s.get("cwd", ".")).is_dir():
                raise ValueError(f"{key}: command requires one {{script}} and an existing cwd")
            for i in s["inputs"] + s["outputs"]:
                if i not in self.art:
                    raise ValueError(f"{key}: unknown artifact {i}")
            for i in s["outputs"]:
                if i in self.owner or self.art[i]["role"] != "generated" or (self.art[i].get("mount") and not self.records.ws):
                    raise ValueError(f"{key}: invalid or duplicate producer for {i}")
                self.owner[i] = key
        for key, a in self.art.items():
            if a["role"] == "generated" and key not in self.owner:
                raise ValueError(f"Missing producer for {key}")
        for folder in STAGES:
            managed = self.root / "code" / folder
            for file in managed.rglob("*"):
                if (
                    "shared" in file.relative_to(managed).parts
                    or "tests" in file.relative_to(managed).parts
                ):
                    continue
                if (
                    file.is_file()
                    and file.suffix.lower() in {".py", ".r", ".do", ".rmd", ".ipynb", ".qmd", ".sh"}
                    and file not in scripts
                    and not inventory
                ):
                    raise ValueError(f"Unregistered runnable file: {file.relative_to(self.root)}")
        self.parents = {
            k: {self.owner[i] for i in s["inputs"] if i in self.owner} for k, s in self.steps.items()
        }
        list(TopologicalSorter(self.parents).static_order())
        for k, parents in self.parents.items():
            for p in parents:
                if self.steps[p]["script"] >= self.steps[k]["script"]:
                    raise ValueError(f"Filesystem order contradicts dependency {p} -> {k}")
        for k, items in self.targets.items():
            if any(i not in self.owner for i in items):
                raise ValueError(f"{k}: targets require produced artifacts")

        if not inventory:
            self.check_literal_reads()

    def check_literal_reads(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "provenance/scripts"))
        import discover

        for key, step in self.steps.items():
            script = inside(self.root, step["script"])
            cwd = inside(self.root, step.get("cwd", "."))
            declared = {
                inside(self.root, self.art[i]["path"])
                for i in step["inputs"]
                if not self.art[i].get("mount")
            }
            for line, ref in discover.reads(script.read_text(), script.suffix.lower()):
                if ref and not Path(ref).is_absolute() and Path(ref).suffix.lower() in discover.DATA:
                    actual = (cwd / ref).resolve()
                    if actual.is_relative_to(self.root) and actual not in declared:
                        raise ValueError(f"{key}, {step['script']}:{line}: undeclared input {ref}")

    def binding(self, key):
        if digest(self.manifest) != self.pipeline_hash:
            raise ValueError("Pipeline changed after loading")
        if self.records.ws is None:
            return None
        from operations import run_binding
        return run_binding(self.records.ws, key, self.pipeline_hash)

    def environment(self, key):
        from runtime_evidence import snapshots
        return snapshots(self.records.ws, [key]).get(key)

    def select(self, target, step, only):
        if only and not step:
            raise ValueError("--only requires --step")
        wanted = {step} if step else {self.owner[i] for i in self.targets[target]}
        pending = list(wanted) if not only else []
        while pending:
            more = self.parents[pending.pop()] - wanted
            wanted.update(more)
            pending.extend(more)
        return sorted(wanted, key=lambda k: self.steps[k]["script"])

    def output_names(self, step):
        return {artifact_name(self.art[i]) for i in step["outputs"]}

    def external_step(self, key):
        return any("mount" in self.art[i] for i in self.steps[key]["outputs"])

    def check_production(self, selected, researcher):
        if not any(self.external_step(k) for k in selected):
            return
        if not researcher:
            raise ValueError("Awaiting researcher execution with --researcher-production")
        spec = read(self.records.ws.record("inventory", "operations/register.json"))
        for key in selected:
            step = self.steps[key]
            op = spec["operations"][key]
            inputs = {artifact_name(self.art[i]) for i in step["inputs"]}
            if (self.output_names(step) != set(op["outputs"])
                    or inputs != set(op["components"].get("input", []))
                    or not self.parents[key] <= set(op["depends_on"])
                    or not any(step["script"] in spec["units"][u]
                               for u in op["components"]["implementation"])):
                raise ValueError(f"{key}: production step differs from operation")
            for name in op["outputs"]:
                owners = [k for k, entry in spec["operations"].items() if name in entry["outputs"]]
                if owners != [key] or name not in spec["outputs"]:
                    raise ValueError(f"Missing or ambiguous producer for {name}")

    def path(self, i, mounts):
        a = self.art[i]
        if "mount" in a and self.records.ws:
            production_mounts(self.records.ws, {a["mount"]: mounts[a["mount"]]})
            return self.records.ws.external(artifact_name(a), write=a["role"] == "generated")
        base = mounts[a["mount"]] if "mount" in a else self.root
        return inside(base, a["path"])

    def command(self, k):
        s = self.steps[k]
        return [str(self.root / s["script"]) if a == "{script}" else a for a in s["command"]]


@contextmanager
def replace_outputs(paths):
    """Preserve existing outputs on failure and require fresh outputs on success."""
    backups = {}
    try:
        for p in paths:
            if p.exists() and not p.is_file():
                raise ValueError(f"Expected output file: {p}")
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.exists():
                fd, name = tempfile.mkstemp(dir=p.parent, prefix=".prior-")
                os.close(fd)
                os.replace(p, name)
                backups[p] = Path(name)
            else:
                backups[p] = None
        yield
        if not all(p.is_file() for p in paths):
            raise ValueError("Producer did not create every declared output")
    except BaseException:
        for p, old in backups.items():
            if old:
                os.replace(old, p)
            elif p.is_file() or p.is_symlink():
                p.unlink()
        raise
    else:
        for old in backups.values():
            if old:
                old.unlink()


def execute(flow, selected, mounts, run_dir, *, researcher=False):
    flow.check_production(selected, researcher)
    production_mounts(flow.records.ws, mounts)
    if flow.records.ws:
        for k in selected:
            for i in flow.steps[k]["inputs"] + flow.steps[k]["outputs"]:
                flow.path(i, mounts)
        from file_roles import source_pdfs
        protected = {flow.records.ws.source(name) for name in source_pdfs(flow.records.ws)}
        if any(flow.path(i, mounts) in protected for k in selected for i in flow.steps[k]["outputs"]):
            raise ValueError("Pipeline output would overwrite a reviewed source PDF")
    signatures = {}
    project = read(project_path(flow.root))
    if Records(flow.root).path("units", project).is_file():
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "provenance/scripts"))
        import approval_graph
        evidence = dict(discovery_review=[], worklist=[])
        approval_graph.evaluate(flow.root, project, mounts, evidence, set(), check_files=False)
        signatures = evidence["execution_signatures"]
    run_dir.mkdir(exist_ok=True, parents=True)
    with (run_dir / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for key in selected:
            step = flow.steps[key]
            cmd = flow.command(key)
            cwd = inside(flow.root, step.get("cwd", "."))
            entry = dict(
                step=key,
                approval_graph=signatures.get(key),
                command=cmd,
                cwd=str(cwd),
                started=datetime.now(timezone.utc).isoformat(),
                status="failed",
            )
            entry["script_sha256"] = digest(inside(flow.root, step["script"]))
            try:
                entry["execution_sha256"] = flow.binding(key)
                entry["environment"] = flow.environment(key)
                if flow.external_step(key):
                    entry["researcher_production"] = True
                inputs = {i: digest(flow.path(i, mounts)) for i in step["inputs"]}
                entry["inputs"] = inputs
                for i, h in inputs.items():
                    expected = flow.art[i].get("sha256")
                    if i in flow.owner:
                        receipt = read(run_dir / (flow.owner[i] + ".json"))
                        expected = (
                            receipt["outputs"][i] if receipt["status"] == "ok" else "failed producer"
                        )
                    if expected and h != expected:
                        raise ValueError(f"{i}: input checksum differs")
                outputs = [flow.path(i, mounts) for i in step["outputs"]]
                with replace_outputs(outputs):
                    subprocess.run(cmd, cwd=cwd, check=True)
                    for check in step.get("checks", []):
                        subprocess.run(check, cwd=cwd, check=True)
                    if (flow.environment(key) != entry["environment"]
                            or flow.binding(key) != entry["execution_sha256"]
                            or digest(inside(flow.root, step["script"])) != entry["script_sha256"]
                            or inputs != {i: digest(flow.path(i, mounts)) for i in step["inputs"]}):
                        raise ValueError(f"{key}: execution inputs changed during run")
                    entry["outputs"] = {i: digest(flow.path(i, mounts)) for i in step["outputs"]}
                entry["status"] = "ok"
            finally:
                temp = run_dir / (key + ".tmp")
                temp.write_text(json.dumps(entry, indent=2) + "\n")
                temp.replace(run_dir / (key + ".json"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["validate", "plan", "run", "verify", "inventory", "approve"])
    p.add_argument("--repo", type=Path, default=Path.cwd())
    g = p.add_mutually_exclusive_group()
    g.add_argument("--target")
    g.add_argument("--step")
    p.add_argument("--only", action="store_true")
    p.add_argument("--receipts", type=Path)
    p.add_argument("--researcher-production", action="store_true")
    p.add_argument("--mount", action="append", default=[])
    p.add_argument("--out", type=Path)
    p.add_argument("--values", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--finding")
    p.add_argument("--reviewer")
    args = p.parse_args()
    ws = installed_workspace(args.repo)
    mounts = production_mounts(ws, unique((k, Path(v).resolve(strict=True))
                                          for k, v in (s.split("=", 1) for s in args.mount)))
    records = Records(args.repo)
    args.out = records.path("coverage", override=args.out)
    args.receipts = records.path("runs", override=args.receipts)
    if args.action in {"inventory", "approve"}:
        tool = Path(__file__).resolve().parents[2] / "provenance/scripts/adopt.py"
        cmd = [sys.executable, tool, args.repo, "--out", args.out]
        if args.action == "approve":
            if not args.finding or not args.reviewer:
                p.error("approve requires --finding ID and --reviewer NAME")
            cmd.extend(["--approve", args.finding, "--reviewer", args.reviewer])
        for mount in args.mount:
            cmd.extend(["--mount", mount])
        cmd.extend(flag for flag, on in [("--strict", args.strict), ("--values", args.values)] if on)
        return subprocess.run(cmd).returncode
    f = Pipeline(args.repo)

    if args.action in {"validate", "verify"}:
        import adopt

        report = adopt.reconcile(f.root, mounts, True, receipt_dir=args.receipts)
        wanted = f.targets[args.target] if args.target else f.steps[args.step]["outputs"] if args.step else []
        blocked = report["acceptance"]["status"] == "blocked"
        if wanted and "approval_outputs" in report:
            blocked = bool(report["discovery_review"]) or any(
                not report["approval_outputs"].get(k, {}).get("trusted") for k in wanted)
        if blocked:
            location = args.out
            adopt.save(report, location)
            raise ValueError(f"Flow acceptance blocked; see {location/'FLOW_COVERAGE.md'}")
        if args.target:
            for artifact in f.targets[args.target]:
                producer = f.steps[f.owner[artifact]]
                if Path(producer["script"]).parts[1] != "40_exhibits":
                    continue
                matches = [r for r in report["publication"] if artifact in r["ids"]]
                if not matches:
                    raise ValueError(
                        f"{artifact}: target blocked; no registered published exhibit for {args.target}"
                    )
                for row in matches:
                    if row["gaps"] or row["value_errors"]:
                        raise ValueError(f"{artifact}: " + ", ".join(row["gaps"] + row["value_errors"]))
    if args.action == "validate":
        print("Approved dependencies and verified outputs" if wanted else report["acceptance"]["status"])
        return 0
    if not (args.step or args.target):
        p.error("select --target or --step")
    selected = f.select(args.target, args.step, args.only)
    receipts = args.receipts
    for k in selected:
        s = f.steps[k]
        print(
            f"{k}: {shlex.join(f.command(k))} [cwd={s.get('cwd','.')}] {s['inputs']} -> {s['outputs']}",
            flush=True,
        )
        if args.action == "verify":
            receipt = read(receipts / (k + ".json"))
            if (
                receipt["status"] != "ok"
                or (f.external_step(k) and receipt.get("researcher_production") is not True)
                or set(receipt["inputs"]) != set(s["inputs"])
                or set(receipt["outputs"]) != set(s["outputs"])
                or receipt.get("environment") != f.environment(k)
                or receipt.get("execution_sha256") != f.binding(k)
                or receipt["command"] != f.command(k)
                or receipt.get("script_sha256") != digest(inside(f.root, s["script"]))
                or any(
                    digest(f.path(i, mounts)) != h
                    for i, h in {**receipt["inputs"], **receipt["outputs"]}.items()
                )
            ):
                raise ValueError(f"{k}: missing or changed run evidence")
    if args.action == "run":
        execute(f, selected, mounts, receipts, researcher=args.researcher_production)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, ValueError, ValidationError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
