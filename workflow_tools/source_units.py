"""Select source boundaries without executing project code or reformatting bytes."""
import ast
import hashlib
import json
import re
import subprocess

import workspace

R_PARSE = r"""
x <- parse(file=commandArgs(TRUE)[1], keep.source=TRUE)
for(i in seq_along(x)) {
  a <- x[[i]]
  ref <- attr(x,"srcref")[[i]]
  label <- "statement"
  if(is.call(a) && as.character(a[[1]])[1] %in% c("<-", "=") && is.symbol(a[[2]]))
    label <- paste0("binding:", as.character(a[[2]]))
  cat(ref[1], ref[3], encodeString(label), sep="\t")
  cat("\n")
}
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def python_ranges(raw):
    for node in ast.parse(raw).body:
        label = "statement"
        start = node.lineno
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            label = "definition:" + node.name
            start = min([start] + [d.lineno for d in node.decorator_list])
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            label = "import:" + (getattr(node, "module", None) or node.names[0].name)
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            label = "binding:" + node.targets[0].id
        yield start, node.end_lineno, label


def r_ranges(path):
    proc = subprocess.run(["Rscript", "--vanilla", "-e", R_PARSE, str(path)],
                          capture_output=True, text=True, timeout=30)
    if proc.returncode:
        raise ValueError(proc.stderr[:300])
    for line in proc.stdout.splitlines():
        first, last, label = line.split("\t")
        yield int(first), int(last), label


def chunks(lines):
    start = None
    for n, line in enumerate(lines, 1):
        if start is None:
            match = re.fullmatch(rb"\s*`{3}\s*\{[\w.+-]+(?:\s+([\w.-]+))?[^}]*\}\s*", line)
            if match:
                start = n
                key = match[1].decode() if match[1] else ""
        elif line.strip() == b"```":
            yield start, n, "chunk:" + key if key else "chunk"
            start = None
    if start is not None:
        raise ValueError("Unclosed source chunk")


def extract(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError("Source changed during scan")
    pieces = {}

    def add(label, data, start):
        if label in pieces:
            raise ValueError(f"Ambiguous selector {label}")
        pieces[label] = dict(sha256=digest(data), start=start, size=len(data))

    ext = path.suffix.lower()
    if ext == ".ipynb":
        notebook = json.loads(raw, object_pairs_hook=workspace.unique)
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] != "code":
                continue
            key = cell.get("id")
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Code cell needs a unique stable ID")
            source = cell["source"]
            if not isinstance(source, (str, list)):
                raise ValueError("Invalid cell source")
            add("cell:" + key, "".join(source).encode(), index)
        if not pieces:
            raise ValueError("No identifiable code cells")
        return pieces

    lines = re.findall(rb"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", raw)
    if b"".join(lines) != raw:
        raise ValueError("Unknown line encoding")
    if ext == ".py":
        ranges = python_ranges(raw)
    elif ext in (".rmd", ".qmd"):
        ranges = chunks(lines)
    elif ext == ".r":
        ranges = r_ranges(path)
    else:
        # Explicit boundaries for otherwise opaque scripts and configuration.
        starts = [(n, m[1].decode()) for n, line in enumerate(lines, 1)
                  if (m := re.fullmatch(rb"\s*(?:#|//|\*|--) unit: ([\w.-]+)\s*", line))]
        if not starts:
            add("file", raw, 1)
            return pieces
        ranges = [(n, starts[i+1][0]-1 if i+1 < len(starts) else len(lines), "block:"+key)
                  for i, (n, key) in enumerate(starts)]
    cursor = 1
    counts = {}
    for first, last, label in ranges:
        if not cursor <= first <= last <= len(lines):
            raise ValueError("Overlapping statements or invalid boundaries")
        if first > cursor:
            add("before:" + label + ":" + str(counts.get(label, 0)),
                b"".join(lines[cursor-1:first-1]), cursor)
        counts[label] = counts.get(label, 0) + 1
        key = label if counts[label] == 1 else f"{label}#{counts[label]}"
        add(key, b"".join(lines[first-1:last]), first)
        cursor = last + 1
    if cursor <= len(lines) or not pieces:
        add("tail", b"".join(lines[cursor-1:]), cursor)
    if ext == ".r" and path.read_bytes() != raw:
        raise ValueError("Source changed during R parsing")
    return pieces


def reconcile(units, assigned, sources, issues):
    claimed, records = {}, {}
    for uid, mapping in units.items():
        if not uid.strip() or not isinstance(mapping, dict) or not mapping:
            raise ValueError("Expected a logical unit with named sources")
        values, positions, declarations = [], [], True
        for path, selectors in sorted(mapping.items()):
            if not isinstance(selectors, list) or not selectors:
                raise ValueError(f"Missing selectors for {uid}")
            for key in selectors:
                part = sources.get(path, {}).get(key)
                if part is None:
                    issues["missing_selectors"].append([uid, path, key])
                    declarations = False
                    continue
                if (path, key) in claimed:
                    raise ValueError(f"Share the logical unit instead of duplicating {path} {key}")
                claimed[path, key] = uid
                values.append(part["sha256"])
                positions.append([path, key, part["start"]])
                declarations &= key.startswith("import:")
        records[uid] = dict(sha256=digest(json.dumps(values).encode()), locations=positions,
                            operations=sorted(assigned.get(uid, set())),
                            declaration_auto_approved=bool(values) and declarations and uid in assigned)
    issues["unassigned_units"] = sorted(units.keys() - assigned.keys())
    issues["unclaimed_fragments"] = sorted([p, k] for p in sources for k in sources[p]
                                           if (p, k) not in claimed)
    return records


def changes(old, new):
    both = old.keys() & new.keys()
    return dict(added=sorted(new.keys()-old.keys()), removed=sorted(old.keys()-new.keys()),
                modified=sorted(k for k in both if old[k]["sha256"] != new[k]["sha256"]),
                moved=sorted(k for k in both if old[k]["locations"] != new[k]["locations"]))
