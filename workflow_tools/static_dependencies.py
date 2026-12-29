"""Discover potential dependencies without executing research code."""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import data_paths
import operations
import source_units
import workspace

ERRORS = (ValueError, TypeError, KeyError, SyntaxError, OSError, AttributeError,
          RecursionError, RuntimeError, subprocess.SubprocessError)
READ = set("read_csv read_table read_excel read_parquet read_feather read_stata read_sas read_spss read_pickle read_json read_html read_xml read_fwf read_sql read_sql_query read_dta read_sav read_tsv read_delim load loadtxt genfromtxt read_text read_bytes glob rglob iterdir listdir scandir".split())
WRITE = set("to_csv to_excel to_parquet to_feather to_stata to_pickle to_json write_csv write_tsv write_parquet write_text write_bytes save savez savetxt savefig".split())


def literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def func(node):
    return getattr(node, "id", getattr(node, "attr", ""))


def argument(call, index, *names):
    if len(call.args) > index:
        return call.args[index]
    return next((k.value for k in call.keywords if k.arg in names), None)


def python_events(raw):
    counts = Counter()
    aliases = {}
    tree = ast.parse(raw)
    subprocess_names = {"subprocess"}
    process_calls = set()
    for statement in ast.walk(tree):
        if isinstance(statement, ast.Import):
            subprocess_names.update(a.asname or a.name for a in statement.names
                                    if a.name == "subprocess")
        elif isinstance(statement, ast.ImportFrom) and statement.module == "subprocess":
            process_calls.update(a.asname or a.name for a in statement.names
                                 if a.name in {"run", "call", "Popen", "check_call", "check_output"})
    for node, (_, _, label) in zip(tree.body, source_units.python_ranges(raw)):
        counts[label] += 1
        unit = label if counts[label] == 1 else f"{label}#{counts[label]}"
        # Identify a callback invoked through a function parameter. A normal
        # helper taking data as an argument does not dispatch through it.
        callbacks = set()
        for owner in ast.walk(node):
            if isinstance(owner, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                args = owner.args
                params = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
                callbacks.update(c for c in ast.walk(owner) if isinstance(c, ast.Call)
                                 and isinstance(c.func, ast.Name) and c.func.id in params)
        for call in ast.walk(node):
            def event(kind, name=None, producer=None):
                return unit, call.lineno, kind, name, producer, ast.dump(call)
            if isinstance(call, ast.Import):
                for alias in call.names:
                    yield event("import", alias.name)
            elif isinstance(call, ast.ImportFrom):
                for alias in call.names:
                    aliases[alias.asname or alias.name] = alias.name
                    yield event("import", "." * call.level + (call.module or alias.name))
            elif isinstance(call, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
                value = call.value
                if aliases.get(func(value), func(value)) in READ | WRITE | {
                        "open", "data_path", "__import__", "import_module"}:
                    yield event("indirect-call", "reassigned dependency function")
            elif isinstance(call, ast.Call):
                if call in callbacks:
                    yield event("indirect-call", "callback parameter")
                elif isinstance(call.func, (ast.Subscript, ast.Call, ast.IfExp, ast.Lambda)):
                    yield event("indirect-call", "computed callable")
                fn = func(call.func)
                if isinstance(call.func, ast.Name):
                    fn = aliases.get(fn, fn)
                path = argument(call, 0, "file", "path", "filepath_or_buffer", "path_or_buf",
                                "fname", "filename", "io", "path_or_handle")
                if fn in ("getattr", "globals", "locals", "vars"):
                    if fn != "getattr" or literal(argument(call, 1)) is None or (
                            literal(argument(call, 1)) in READ | WRITE | {"open", "data_path"}):
                        yield event("indirect-call", "reflective lookup")
                if fn in ("import_module", "__import__"):
                    yield event("dynamic-import", fn)
                    yield event("import", literal(path))
                    continue
                if ((fn in {"run", "call"} and func(getattr(call.func, "value", None)) in subprocess_names)
                        or (isinstance(call.func, ast.Name) and call.func.id in process_calls)):
                    yield event("dynamic-code")
                    continue
                if fn in ("exec", "eval", "run_path", "system", "Popen", "check_call", "check_output"):
                    yield event("dynamic-code")
                    continue
                if fn == "open" and func(getattr(call.func, "value", None)) == "os":
                    yield event("dynamic-mode", literal(path))
                    continue
                if fn == "open":
                    method = isinstance(call.func, ast.Attribute) and func(call.func.value) not in {
                        "io", "builtins", "gzip", "bz2", "lzma", "codecs", "zipfile"}
                    mode = argument(call, 0 if method else 1, "mode")
                    if method:
                        path = call.func.value
                    if mode is not None and literal(mode) is None:
                        yield event("dynamic-mode")
                        continue
                    flags = literal(mode) or "r"
                    kinds = ["read", "write"] if "+" in flags else [
                        "write" if set(flags) & set("wax") else "read"]
                elif fn in READ | WRITE:
                    if fn in {"read_text", "read_bytes", "write_text", "write_bytes", "iterdir"}:
                        path = getattr(call.func, "value", None)
                    kinds = ["write" if fn in WRITE else "read"]
                else:
                    continue
                # Extra segments can replace the registered location entirely.
                if (isinstance(path, ast.Call) and func(path.func) == "Path"
                        and len(path.args) == 1 and not path.keywords):
                    path = argument(path, 0)
                for kind in kinds:
                    if isinstance(path, ast.Call) and func(path.func) == "data_path":
                        yield event(kind, literal(argument(path, 0, "key")),
                                    literal(argument(path, 2, "producer")))
                    else:
                        yield event("direct-" + kind, literal(path))


# Parse expressions in a vanilla R interpreter. Never source or evaluate them.
R_SCAN = r"""
x <- parse(text=readLines("stdin",warn=FALSE),keep.source=TRUE)
val <- function(a) if(is.character(a) && length(a)==1) a else ""
emit <- function(kind,name="",producer="") {
  hex <- function(s) paste(sprintf("%02x",as.integer(charToRaw(enc2utf8(s)))),collapse="")
  token <- if(kind=="boundary") "" else paste(deparse(parent.frame()$a), collapse=" ")
  cat(i,ref[1],hex(label),kind,hex(name),hex(producer),hex(token),sep="\t");cat("\n")
}
walk <- function(a) {
  if(!is.call(a)) return()
  h <- a[[1]]
  f <- if(is.symbol(h)) as.character(h) else ""
  if(is.call(h) && as.character(h[[1]])[1] %in% c("::",":::")) f <- as.character(h[[3]])[1]
  arg <- function(n,key) {
    if(key %in% names(a)) return(a[[key]])
    if(length(a)>n) return(a[[n+1]])
    NULL
  }
  if(f == "do.call" && length(a) > 1 && is.symbol(a[[2]]) &&
     as.character(a[[2]]) %in% c("rbind","cbind"))
    emit("fixed-dispatch",as.character(a[[2]]))
  else if(f %in% c("get","get0","match.fun","do.call","eval","evalq") ||
     (is.call(h) && as.character(h[[1]])[1] %in% c("[[","[","get","match.fun")))
    emit("indirect-call","computed R dispatch")
  if(f %in% c("<-","=") && is.symbol(a[[3]]) &&
     grepl("^(read[._]|write[._]|readRDS$|saveRDS$|source$|data_path$)",as.character(a[[3]])))
    emit("indirect-call","reassigned dependency function")
  if(f %in% c("::",":::","library","require","requireNamespace")) {
    p <- arg(1,"package")
    emit("package",if(is.symbol(p) && !("character.only" %in% names(a))) as.character(p) else val(p))
  } else if(f %in% c("source","sys.source")) emit("source",val(arg(1,"file")))
  else if(f %in% c("system","system2")) emit("dynamic-code")
  else if(grepl("^(read[._]|write[._]|save[._])",f) ||
          f %in% c("readRDS","readLines","load","fread","fwrite","save","saveRDS","writeLines","list.files","file","scan")) {
    w <- grepl("^(write|save|fwrite)",f)
    kind <- if(w) "write" else "read"
    p <- arg(if(w) 2 else 1,"file")
    if(is.call(p) && identical(p[[1]],as.name("data_path")) && length(p)>1)
      emit(kind,val(p[[2]]),val(p[["producer"]]))
    else emit(paste0("direct-",kind),val(p))
  }
  for(j in seq_along(a)) if(is.call(a[[j]])) walk(a[[j]])
}
for(i in seq_along(x)) {
 a <- x[[i]]; ref <- attr(x,"srcref")[[i]]
 label <- "statement"
 if(is.call(a) && as.character(a[[1]])[1] %in% c("<-","=") && is.symbol(a[[2]]))
   label <- paste0("binding:",as.character(a[[2]]))
 emit("boundary")
 walk(a)
}
"""


def r_events(raw):
    proc = subprocess.run(["Rscript", "--vanilla", "-e", R_SCAN], input=raw,
                          capture_output=True, timeout=30)
    if proc.returncode:
        raise ValueError("R parse failed")
    seen, counts = {}, Counter()
    for row in proc.stdout.decode().splitlines():
        index, line, label, kind, name, producer, token = row.split("\t")
        label, name, producer = (bytes.fromhex(s).decode() for s in (label, name, producer))
        if index not in seen:
            counts[label] += 1
            seen[index] = label if counts[label] == 1 else f"{label}#{counts[label]}"
        if kind != "boundary":
            yield seen[index], int(line), kind, name or None, producer or None, token


SUPPORTED = {".py", ".r", ".ipynb"}


def events(path, raw):
    if path.suffix.lower() in {".rmd", ".qmd"}:
        lines = raw.splitlines(keepends=True)
        # Preserve line coordinates while parsing R chunks in one process.
        code = [b"\n"] * len(lines)
        selectors, counts = {}, Counter()
        for first, last, label in source_units.chunks(lines):
            counts[label] += 1
            key = label if counts[label] == 1 else f"{label}#{counts[label]}"
            if not re.search(rb"\{[rR](?=[,}\s])", lines[first-1]):
                yield key, first, "unsupported-source", "chunk", None, tuple(lines[first-1:last])
                continue
            code[first:last-1] = lines[first:last-1]
            selectors.update(dict.fromkeys(range(first+1, last), key))
        if not selectors:
            yield "file", 1, "unsupported-source", "no R chunks", None, hashlib.sha256(raw).hexdigest()
        else:
            for _, line, kind, name, producer, token in r_events(b"".join(code)):
                yield selectors[line], line, kind, name, producer, token
        for i, line in enumerate(lines, 1):
            if i not in selectors and re.search(rb"(?<!`)`r\s+", line):
                yield "inline", i, "unsupported-source", "inline R", None, line
        return
    if path.suffix.lower() not in SUPPORTED:
        yield "file", 1, "unsupported-source", path.suffix.lower(), None, hashlib.sha256(raw).hexdigest()
        return
    if path.suffix.lower() != ".ipynb":
        yield from (r_events if path.suffix.lower() == ".r" else python_events)(raw)
        return
    book = json.loads(raw, object_pairs_hook=workspace.unique)
    lang = book.get("metadata", {}).get("kernelspec", {}).get("language", "python").lower()
    for i, cell in enumerate(book["cells"]):
        if cell["cell_type"] != "code":
            continue
        key = "cell:" + (cell.get("id") or f"#{i}")
        try:
            if lang not in ("python", "r"):
                raise ValueError("Unsupported kernel")
            scan = r_events if lang == "r" else python_events
            lines = "".join(cell["source"]).splitlines(keepends=True)
            if lang == "python":
                for j, text in enumerate(lines):
                    if re.match(r"^\s*[%!](conda|pip)\s+install\b", text):
                        yield key, j + 1, "environment-change", None, None, text
                        lines[j] = "\n"
            for _, line, kind, name, producer, token in scan("".join(lines).encode()):
                yield key, line, kind, name, producer, token
        except ERRORS:
            yield key, 1, "unparsed-cell", None, None, str(cell["source"])


def baseline(ws):
    text = ws.profiles["AGENTS.md"].read_text()
    if text.startswith("<!-- begin canonical -->"):
        text = workspace.sections(text)["startup"]
    pins = re.findall(r"^Research main: ([a-f0-9]{40,64})$", text, re.M)
    if pins and workspace.git(ws.research, "--verify", pins[-1] + "^{commit}").returncode == 0:
        return pins[-1]


def rows(path, raw):
    try:
        yield from events(path, raw)
    except ERRORS:
        yield "file", 1, "unparsed", None, None, hashlib.sha256(raw).hexdigest()


def identity(row):
    unit, _, kind, name, producer, token = row
    return (unit if unit.startswith("cell:") else "", kind, name, producer, token)


def previous(ws, pin, name, raw, current):
    if not pin:
        return None
    proc = subprocess.run(["git", "--no-optional-locks", "-C", ws.research,
                           "cat-file", "blob", pin + ":" + name], capture_output=True,
                          env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")})
    if proc.returncode:
        return Counter()
    old = current if proc.stdout == raw else rows(Path(name), proc.stdout)
    return Counter(map(identity, old))


def reconcile(ws, name, row, op, ops, files, register, sources):
    _, _, kind, target, producer, _ = row
    if kind == "unsupported-source":
        return "source language requires independent dependency review"
    if kind in ("indirect-call", "dynamic-import"):
        return "replace indirect dispatch with explicit imports or direct named calls"
    if kind.startswith("direct-") and target is None:
        return "trace wrapper or computed path and use a registered ID at the access site"
    if kind == "environment-change":
        return "package installation in research code"
    if not target:
        return "unresolved expression or source"
    if kind in {"dynamic-mode", "dynamic-code"}:
        return "unresolved expression or source"
    if not op:
        return "unassigned source"
    if kind == "fixed-dispatch":
        return None
    entry = ops[op]
    allowed = set(entry["outputs"] if kind.endswith("write") else
                  entry["components"].get("input", []))
    chain, queue = set(), [op]
    while queue:
        current = queue.pop()
        if current not in chain:
            chain.add(current)
            queue.extend(ops[current]["depends_on"])
    components = set().union(*(files[k] for k in chain))
    if kind in ("read", "write"):
        item = register.get("datasets", {}).get(target)
        if item is None:
            return "unknown dataset ID"
        if data_paths.location(target, item) not in allowed:
            return "missing operation edge"
        if kind == "write" and (producer != op or item.get("producer") != op):
            return "wrong or missing producer"
        return None
    if kind.startswith("direct-"):
        # Only exact non-dataset artifacts and registered configuration can use
        # literal paths. Never turn an arbitrary expression into an exemption.
        for key in allowed & register.get("non_data", {}).keys():
            if target == key or (":" in key and target == str(ws.external(key))):
                return None
        if kind == "direct-read" and target in components and target not in allowed and not any(
                data_paths.location(key, item) == target
                for key, item in register.get("datasets", {}).items()):
            return None
        return "bypasses dataset resolver"
    if kind == "source":
        return None if target in components and target in sources else "unregistered script"
    if kind == "import":
        module = target.lstrip(".").replace(".", "/")
        parent = Path(name).parent
        for _ in range(len(target) - len(target.lstrip(".")) - 1):
            parent = parent.parent
        for folder in [parent, Path(".")]:
            for suffix in (".py", "/__init__.py"):
                candidate = str(folder / (module + suffix))
                if candidate in sources:
                    return None if candidate in components else "unregistered local module"
        if target.startswith("."):
            return "unresolved relative import"
        target = target.split(".")[0]
        if target in getattr(sys, "stdlib_module_names", ()):
            return None
    packages = register.get("packages", {}).get(op, [])
    return None if isinstance(packages, list) and target in packages else "undeclared package"


def audit(ws, spec=None, *, packets=None):
    findings, issues, hashes = [], [], {}
    report = dict(complete=False, findings=findings, issues=issues, sources=hashes)
    try:
        pin = report["baseline"] = baseline(ws)
        if spec is None:
            path = ws.record("inventory", "operations/register.json")
            spec = json.loads(path.read_bytes(), object_pairs_hook=workspace.unique) if path.exists() else {}
        ops = spec.get("operations", {})
        if not spec:
            issues.append("Missing operation register")
        try:
            register = data_paths.load(ws.research)
        except ERRORS:
            register = {}
            issues.append("Missing or invalid dataset register")
        owners, files = defaultdict(set), defaultdict(set)
        for op, entry in ops.items():
            for role, ids in entry["components"].items():
                if role == "input":
                    continue
                for uid in ids:
                    for name, selectors in spec["units"][uid].items():
                        files[op].add(name)
                        for key in selectors:
                            owners[name, key].add(op)
        sources = {str(p.relative_to(ws.research)):p for p in operations.files(ws.research)
                   if p.suffix.lower() in operations.CODE}
        for name, path in sorted(sources.items()):
            raw = path.read_bytes()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            current = list(rows(path, raw))
            old = previous(ws, pin, name, raw, current)
            for row in current:
                key, line, kind, target, producer, _ = row
                origin = "unknown" if old is None else "new"
                if old is not None and old[identity(row)] > 0:
                    old[identity(row)] -= 1
                    origin = "legacy"
                for op in sorted(owners[name, key]) or [None]:
                    reason = reconcile(ws, name, row, op, ops, files, register, sources)
                    if target and "://" in target:
                        target_for_report = "[remote location]"
                    else:
                        target_for_report = target
                    findings.append(dict(file=name, selector=key, line=line, operation=op,
                                         kind=kind, target=target_for_report, producer=producer,
                                         origin=origin, issue=reason))
        import indirection_review
        indirection_review.apply(ws, report, spec, register, packets)
        report["unresolved_by_origin"] = dict(Counter(
            f["origin"] for f in findings if f["issue"]))
        report["unresolved"] = sum(bool(f["issue"]) for f in findings)
        report["complete"] = not issues and not report["unresolved"]
    except ERRORS as exc:
        issues.append(str(exc))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--strict", action="store_true")
    mode.add_argument("--check-new", action="store_true")
    args = parser.parse_args()
    report = audit(workspace.Workspace.open(args.workspace))
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.check_new:
        raise SystemExit(int(not report.get("baseline") or "unresolved" not in report or any(
            f["issue"] and f["origin"] != "legacy" for f in report["findings"])))
    raise SystemExit(int(args.strict and not report["complete"]))
