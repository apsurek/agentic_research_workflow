"""Print document provenance and evidence for removing tracked TeX products."""
import argparse
from collections import defaultdict
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
from build_tex import target_paths


PRODUCTS = (".aux", ".log", ".toc", ".out", ".nav", ".snm", ".synctex.gz",
            ".fls", ".fdb_latexmk", ".blg")
# A matching basename alone is insufficient, particularly for .log and .out.
SIGNATURES = {".aux": rb"^\\relax", ".log": rb"^This is (pdfTeX|Lua|XeTeX)",
              ".toc": rb"^\\(contentsline|beamer@)", ".out": rb"^\\BOOKMARK",
              ".nav": rb"^\\headcommand", ".snm": rb"^\\beamer@",
              ".fls": rb"^PWD [^\n]+\nINPUT ", ".fdb_latexmk": rb"^# Fdb version",
              ".blg": rb"^This is BibTeX"}


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", root, *args])


def revision(root, ref):
    return git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def tree(root, commit):
    entries = {}
    for row in git(root, "ls-tree", "-rlz", commit).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, _, oid, size = meta.split()
            if mode.startswith(b"100"):
                entries[os.fsdecode(path)] = (int(size), oid.decode())
    return entries


def project_records(root):
    path = root / "PROJECT.md"
    profile = path.read_text() if path.is_file() and not path.is_symlink() else ""
    section = re.search(r"^## TeX targets\s*$([\s\S]*?)(?=^## |\Z)", profile, re.M)
    roles = section.group(1).strip() if section else ""
    rows = [line for line in profile.splitlines()
            if line.lstrip().lower().startswith("| authoritative manuscript")]
    drafts = set()
    for row in rows:
        cell = row.strip().strip("|").split("|")[1].strip()
        drafts.update(re.findall(r"`([^`]+)`", cell) or [cell])
    # Optional table columns are target ID, role, and authoritative draft.
    by_target = defaultdict(set)
    for line in roles.splitlines():
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if len(cells) == 3 and re.fullmatch(r"[a-z0-9][a-z0-9-]*", cells[0]):
            by_target[cells[0]].add(cells[2])
    return roles, drafts, by_target


def inventory(root, accepted, pending, *, private_targets=None):
    if Path(os.fsdecode(git(root, "rev-parse", "--show-toplevel")).strip()) != root:
        raise ValueError("Pass the root of the research checkout")
    views = {}
    for kind, ref in [("accepted", accepted), ("checkout", "HEAD")] + [
            ("pending", ref) for ref in pending]:
        commit = revision(root, ref)
        views[f"{kind} {ref} {commit}"] = tree(root, commit)
    def names(*options):
        return {os.fsdecode(p) for p in git(root, "ls-files", "-z", *options).split(b"\0") if p}

    tracked = names("--cached")
    paths = tracked | names("--others", "--exclude-standard")
    if private_targets is not None:
        targets = private_targets
        roles, drafts, by_target = "", set(), {}
    else:
        registry = root / "PROJECT.json"
        if registry.is_symlink():
            raise ValueError("Review the symlinked PROJECT.json before inspection")
        targets = target_paths(root, registry.read_text()) if registry.exists() else {}
        print("Working-tree registry:", ("registered targets" if targets else "explicitly empty")
              if registry.exists() else "absent (legacy inventory)")
        roles, drafts, by_target = project_records(root)
    print("Working-tree PROJECT.md target roles:", roles or "unspecified", sep="\n")
    labels = defaultdict(list)
    stems = defaultdict(list)
    for name, (source, pdf) in sorted(targets.items()):
        labels[str(source.relative_to(root))].append(f"{name} TeX source")
        labels[str(pdf.relative_to(root))].append(f"{name} published PDF")
        stems[str(source.relative_to(root).with_suffix(""))].append(name)
        if not re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", roles):
            print(f"Review: {name} has no matching ID in PROJECT.md")
    for name, designated in sorted(by_target.items()):
        if name not in targets or len(designated) > 1:
            print(f"Review registration or competing authoritative designations for {name}")
        for draft in sorted(designated):
            labels[draft].append(f"{name} authoritative draft")
    for name in sorted(targets.keys() - by_target.keys()):
        print(f"{name} authoritative draft: consult PROJECT.md file map; no explicit per-target mapping")
    if by_target and drafts and "manuscript" in by_target and by_target["manuscript"] != drafts:
        print("Review: manuscript target and authoritative file-map paths differ")
    for draft in sorted(drafts):
        labels[draft].append("PROJECT.md authoritative manuscript")
    if len(drafts) > 1 or (targets and not drafts and not by_target):
        print("Review authoritative draft designation:", len(drafts), "file-map paths")
    for label in views:
        print(label)
    observed = paths.union(*views.values())
    candidates = set(labels) | {p for p in observed if p.lower().endswith((".tex", ".pdf", ".docx", ".doc"))}
    by_name = defaultdict(list)
    for path in sorted(candidates):
        by_name[Path(path).name].append(path)
        print(f"\n{path}  [{', '.join(labels[path]) or 'document candidate'}]")
        origins = [label for label, entries in views.items() if path in entries]
        if origins and all(label.startswith("pending ") for label in origins) and path not in paths:
            print("  REVIEW: pending-only candidate")
        if len({views[label][path][1] for label in origins}) > 1:
            print("  REVIEW: different contents across revisions")
        for label, entries in views.items():
            if path in entries:
                size, oid = entries[path]
                print(f"  {label}: tracked {size} bytes {oid}" + (" EMPTY" if not size else ""))
            else:
                print(f"  {label}: absent")
        local = root / path
        if path in paths and local.resolve() == local and local.is_file():
            size = local.stat().st_size
            print("  working tree:", "tracked" if path in tracked else "untracked",
                  size, "bytes", "EMPTY" if size == 0 else "")
        else:
            print("  working tree: missing or nonregular")
    for basename, matches in sorted(by_name.items()):
        if len(matches) > 1:
            print("Review repeated filename", basename, ":", ", ".join(matches))

    products = sorted(p for p in tracked if p.endswith(PRODUCTS))
    confirmed = []
    ambiguous = []
    print(f"\nTracked build-product candidates: {len(products)}")
    for path in products:
        suffix = next(ext for ext in PRODUCTS if path.endswith(ext))
        stem = path[:-len(suffix)]
        owners = stems.get(stem, [])
        file = root / path
        evidence = ""
        if owners and file.resolve() == file and file.is_file() and suffix in SIGNATURES:
            with file.open("rb") as stream:
                if re.match(SIGNATURES[suffix], stream.read(512)):
                    evidence = "matching registered source and TeX output signature"
        if evidence:
            confirmed.append(path)
            print("  supported", path, "[" + ", ".join(owners) + "]", evidence)
        else:
            ambiguous.append((path, owners))
    for path, owners in ambiguous:
        print("  ambiguous", path, "[" + ", ".join(owners) + "] requires review")
    print(f"Supported: {len(confirmed)}; ambiguous: {len(products) - len(confirmed)}")
    if confirmed:
        print("Proposed from research root after approval:")
        print("git --literal-pathspecs rm --cached -- " + " ".join(map(shlex.quote, confirmed)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path)
    parser.add_argument("--accepted", required=True, help="verified accepted research revision")
    parser.add_argument("--pending", action="append", default=[], help="pending ref to inspect (repeatable)")
    args = parser.parse_args()
    inventory(args.research.resolve(), args.accepted, args.pending)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
