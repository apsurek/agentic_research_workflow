"""Classify workspace evidence. Only the explicit cleanup action stages Git changes."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import workspace

ARTIFACTS = {"system", "compilation"}
CHOICES = {"documentation", "bibliography", "manuscript", "presentation",
           "input", "output", "retirement-candidate", "presentation-asset", "code"}
TEX = {".log": (b"This is pdfTeX", b"This is Lua", b"This is XeTeX"),
       ".aux": (b"\\relax", b"\\providecommand", b"\\@"),
       ".nav": (b"\\headcommand",), ".out": (b"\\BOOKMARK",),
       ".snm": (b"\\beamer@",), ".toc": (b"\\contentsline", b"\\beamer@"),
       ".fls": (b"PWD ",), ".fdb_latexmk": (b"# Fdb version",)}


def artifact(path):
    if path.name == ".DS_Store":
        return "system"
    base = path.name.removesuffix(".synctex.gz") if path.name.endswith(".synctex.gz") else path.stem
    if not path.with_name(base + ".tex").is_file():
        return None
    if path.name.endswith(".synctex.gz"):
        try:
            with gzip.open(path) as stream:
                if stream.read(16).startswith(b"SyncTeX Version:"):
                    return "compilation"
        except (EOFError, OSError):
            return None
    if path.suffix in TEX:
        with path.open("rb") as stream:
            start = stream.read(256).lstrip()
        if start.startswith(TEX[path.suffix]) or (not start and path.stat().st_size == 0
                                                 and path.suffix in {".toc", ".out", ".snm"}):
            return "compilation"
    return None


def infer(path, name, targets, texts):
    kind = artifact(path)
    if kind:
        return kind, "OS metadata or matching TeX source and build signature"
    if name in targets and targets[name] == "deliverable":
        return targets[name], "Registered TeX target"
    if name in targets and not re.search(r"\\documentclass[^\n]*\{beamer\}", texts.get(name, "")):
        return "manuscript", "Registered TeX source"
    ext = path.suffix.lower()
    if re.search(r"(^|/)(draft[_-]?\d+|superseded|obsolete|archive)(/|$)", name, re.I):
        return "retirement-candidate", "Historical path, preserve until disposition review"
    if path.name in (".gitignore", ".gitattributes", "PROJECT.json", "data-register.json", "environment.json"):
        return "configuration", "Repository configuration"
    if ext == ".bib":
        return "bibliography", "Bibliography register"
    if ext == ".qsf":
        return "input", "Survey instrument"
    if path.name.endswith(".nb.html") and path.with_name(path.name[:-8] + ".Rmd").is_file():
        with path.open("rb") as stream:
            if b'content="pandoc"' in stream.read(2048):
                return "deliverable", "Pandoc notebook rendering with same-stem R Markdown"
    if ext == ".pdf":
        notes = texts.get(str(Path(name).parent / "SOURCES.md"), "")
        if ("# Participant materials" in notes and
                any("\\packet{" + path.stem + "}" in body for body in texts.values())):
            return "input", "Participant materials documented and included by appendix packet"
    if path.name == "README" or (ext == ".md" and (
            path.stem.lower() in {"readme", "agents", "workflow", "project", "session_log", "sources"}
            or path.name.endswith(("_outline.md", "_review_report.md")))):
        return "documentation", "Markdown notes or instructions"
    if ext == ".tex":
        body = texts[name]
        if re.search(r"\\documentclass[^\n]*\{beamer\}", body):
            return "presentation", "Beamer document"
        if re.search(r"\\begin\{(?:table\*?|tabular\*?|longtable|figure\*?)\}", body) and not re.search(
                r"\\(?:documentclass|section|subsection)", body):
            return "output", "Standalone exhibit source, verify producer"
        if re.search(r"\\(?:documentclass|section|subsection)", body):
            return "manuscript", "Document or section commands"
    if ext == ".pdf" and re.search(r"\\documentclass", texts.get(str(Path(name).with_suffix(".tex")), "")):
        return "deliverable", "Matches TeX document stem"
    return "unresolved", "Inspect references, origin and producer before assigning a role"


def decisions(ws):
    path = ws.record("inventory", "file-roles.json")
    return json.loads(path.read_bytes(), object_pairs_hook=workspace.unique) if path.exists() else {}


def source_pdfs(ws, reviewed=None):
    """Protect even stale designations from overwrites until explicitly resolved."""
    if reviewed is None:
        reviewed = decisions(ws)
    result = set()
    for name, item in reviewed.items():
        if item.get("role") == "source-pdf":
            if (":" in name or str(Path(name)) != name or Path(name).suffix.lower() != ".pdf"):
                raise ValueError(f"Expected a research-relative PDF: {name}")
            ws.source(name)
            result.add(name)
    return result


def designate(ws, spec, args):
    from operations import fingerprint
    from scientific_records import Records
    name = args.path
    if not all(value and value.strip() for value in
               (name, args.sha256, args.investigation, args.reviewer, args.reference)):
        raise ValueError("Supply --path, --sha256, --investigation, --reviewer and --reference")
    reviewed = decisions(ws)
    decision = dict(role="source-pdf", sha256=args.sha256, investigation=args.investigation,
                    reviewer=args.reviewer, reference=args.reference)
    reviewed[name] = decision
    source_pdfs(ws, reviewed)
    path = ws.source(name)
    if not path.is_file() or fingerprint(path) != args.sha256:
        raise ValueError("Missing PDF or changed hash, review the current bytes")
    pipeline = Records(ws.research).path("pipeline", ws.config)
    if pipeline.exists():
        flow = json.loads(pipeline.read_bytes(), object_pairs_hook=workspace.unique)
        if any(a["role"] == "generated" and "mount" not in a and a["path"] == name for a in flow["artifacts"].values()):
            raise ValueError("Resolve the pipeline output registration first")
    if name in spec["outputs"] or any(name in op["outputs"] for op in spec["operations"].values()):
        raise ValueError("Resolve the scientific output registration first")
    target = ws.record("inventory", "file-roles.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as tmp:
        json.dump(reviewed, tmp, indent=2, sort_keys=True)
        tmp.write("\n")
    os.replace(tmp.name, target)
    print(f"Recorded source PDF {name} in {target}")


def classify(ws, discovered, code, outputs, components, reviewed, protected):
    from build_profiles import output_keys
    keys = output_keys(ws.config)
    targets = {(keys[n] if k=="pdf" else v[k]): role for n,v in ws.config["tex"]["targets"].items()
               for k, role in (("source", "manuscript"), ("pdf", "deliverable"))}
    texts = {n: ws.source(n).read_text(errors="replace") for n in discovered
             if Path(n).suffix.lower() in {".tex", ".md", ".py", ".r", ".rmd", ".sh"}}
    result = {}
    for name in sorted(discovered):
        path = ws.source(name)
        if name in protected and name not in code:
            from operations import fingerprint
            decision = reviewed[name]
            sha = fingerprint(path)
            valid = (decision.get("sha256") == sha and all(
                isinstance(decision.get(k), str) and decision[k].strip()
                for k in ("investigation", "reviewer", "reference")))
            result[name] = dict(role="source-pdf" if valid else "unresolved", sha256=sha,
                                evidence=decision["investigation"] if valid else "Stale or incomplete source PDF review",
                                review=decision)
            continue
        if name in code:
            role, why = "code", "Research code inventory"
        elif name in outputs:
            role, why = "output", "Output register or configured output root"
        elif name in components:
            role, why = "component", "Registered operation input or component"
        else:
            role, why = infer(path, name, targets, texts)
        item = dict(role=role, evidence=why)
        if role not in ("code", "component") and name not in outputs and role not in ARTIFACTS:
            if role in ("unresolved", "retirement-candidate", "output", "input") or name in reviewed:
                from operations import fingerprint
                item.update(sha256=fingerprint(path), references=sorted(
                    n for n, body in texts.items() if n != name and path.name in body))
            if name in reviewed:
                decision = reviewed[name]
                if (decision.get("sha256") == item["sha256"] and decision.get("role") in CHOICES
                        and all(isinstance(decision.get(k), str) and decision[k].strip()
                                for k in ("investigation", "reviewer", "reference"))):
                    item.update(role=decision["role"], review=decision)
                else:
                    item.update(role="unresolved", evidence="Stale or incomplete classification decision")
        result[name] = item
    return result


def git(repo, *args):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "--no-optional-locks", "--literal-pathspecs", "-C", repo, *args],
                          env=env, check=True, capture_output=True).stdout


def cleanup(ws, roles):
    repo = ws.research
    if not git(repo, "branch", "--show-current").strip().startswith(b"session/"):
        raise ValueError("Use a research session branch for artifact cleanup")
    selected = sorted(n for n, item in roles.items() if item["role"] in ARTIFACTS)
    if not selected:
        return []
    if any(any(c in name for c in "\r\n\\*?[]") for name in selected):
        raise ValueError("Review special characters in artifact names manually")
    ignore = ws.source(".gitignore")
    paths = [".gitignore", *selected]
    tracked = set(os.fsdecode(git(repo, "ls-files", "-z", "--", *selected)).split("\0"))
    if not tracked.intersection(selected) and ignore.exists() and all(
            (".DS_Store" if Path(n).name == ".DS_Store" else "/" + n).encode()
            in ignore.read_bytes().splitlines() for n in selected):
        return []
    if git(repo, "diff", "--cached", "--name-only", "--", *paths):
        raise ValueError("Preserve staged changes to cleanup paths")
    if git(repo, "diff", "--name-only", "--", ".gitignore"):
        raise ValueError("Reconcile existing .gitignore changes first")
    original = ignore.read_bytes() if ignore.exists() else b""
    patterns = sorted({".DS_Store" if Path(n).name == ".DS_Store" else "/" + n for n in selected})
    additions = [p.encode() for p in patterns if p.encode() not in original.splitlines()]
    if additions:
        ignore.write_bytes(original + (b"\n" if original and not original.endswith(b"\n") else b"")
                           + b"\n".join(additions) + b"\n")
        git(repo, "add", "--", ".gitignore")
    git(repo, "rm", "-q", "--cached", "--ignore-unmatch", "--", *selected)
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["report", "cleanup", "source-pdf"])
    for field in ("path", "sha256", "investigation", "reviewer", "reference"):
        parser.add_argument("--" + field)
    parser.add_argument("--workspace", type=Path)
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    from operations import inventory
    path = ws.record("inventory", "operations/register.json")
    spec = json.loads(path.read_bytes(), object_pairs_hook=workspace.unique) if path.exists() else dict(
        version=2, outputs=[], final_outputs=[], units={}, operations={}, other={})
    if args.action == "source-pdf":
        return designate(ws, spec, args)
    roles = inventory(ws, spec)["roles"]
    if args.action == "cleanup":
        print(json.dumps(cleanup(ws, roles), indent=2))
        return
    groups = {}
    for name, item in roles.items():
        if item["role"] == "unresolved":
            groups.setdefault(item["sha256"], []).append(name)
    report = dict(investigate=list(groups.values()),
                  retirement=sorted(k for k,v in roles.items() if v["role"] == "retirement-candidate"),
                  cleanup=sorted(k for k,v in roles.items() if v["role"] in ARTIFACTS),
                  counts=Counter(x["role"] for x in roles.values()), files=roles)
    from research_review import digest, save
    path = ws.record("inventory", f"classifications/{digest(report)}.json")
    save(path, report)
    print(path)
    print(json.dumps(report["counts"], sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Classification blocked: {exc}")
