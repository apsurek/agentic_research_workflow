"""Review static code-use candidates and optional source-bound coverage evidence."""
import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

import data_paths
import operations
from operations import require
from research_review import digest, read, save
import source_units
import workspace

ROLES = {"used", "validation", "unit-test", "planned-use", "published-field",
         "conditional", "retire"}
ERRORS = (ValueError, OSError, KeyError, IndexError, TypeError, AttributeError,
          RuntimeError, SyntaxError, subprocess.SubprocessError)


def field(node):
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        if isinstance(node.slice.value, str):
            return node.slice.value
    if isinstance(node, ast.Attribute):
        return node.attr


def python_scan(source, emit, test_file=False, shared=None):
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    uses = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    fields = {field(n) for n in nodes if isinstance(getattr(n, "ctx", None), ast.Load)}
    if shared:
        uses.update(shared[0])
        fields.update(shared[1])
    for n in nodes:
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute)):
            emit(n.lineno, "call-site", n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        if isinstance(n, (ast.Import, ast.ImportFrom)) and getattr(n, "module", None) != "__future__":
            for item in n.names:
                name = item.asname or item.name.split(".")[0]
                if name not in uses and name != "*":
                    emit(n.lineno, "unused-import", name)
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            for target in n.targets if isinstance(n, ast.Assign) else [n.target]:
                if isinstance(target, ast.Name) and target.id not in uses and target.id != "_":
                    emit(n.lineno, "unused-binding", target.id)
                elif field(target) and field(target) not in fields:
                    emit(n.lineno, "unused-field", field(target))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.name.startswith("test_") or test_file:
                emit(n.lineno, "unit-test", n.name)
            elif n.name not in uses and n.name not in fields:
                emit(n.lineno, "unreferenced-function", n.name)
        if isinstance(n, ast.IfExp):
            emit(n.lineno, "branch", "conditional expression")
        if isinstance(n, ast.Assert):
            emit(n.lineno, "validation", "assert")
        if isinstance(n, (ast.If, ast.While, ast.For, ast.AsyncFor)):
            if isinstance(getattr(n, "test", None), ast.Constant):
                skip = n.orelse if n.test.value else n.body
                if skip:
                    emit(skip[0].lineno, "unreachable", "constant condition")
            if isinstance(n, ast.If) and any(isinstance(x, ast.Raise) for x in n.body):
                emit(n.lineno, "validation", "guard")
            else:
                emit(n.lineno, "branch", type(n).__name__)
        for _, body in ast.iter_fields(n):
            if isinstance(body, list):
                # A simple assignment overwritten before any intervening use.
                for prev, nxt in zip(body, body[1:]):
                    if (isinstance(prev, ast.Assign) and isinstance(nxt, ast.Assign)
                            and len(prev.targets) == len(nxt.targets) == 1
                            and isinstance(prev.targets[0], ast.Name)
                            and isinstance(nxt.targets[0], ast.Name)
                            and prev.targets[0].id == nxt.targets[0].id
                            and prev.targets[0].id in uses
                            and not any(isinstance(x,ast.Name) and x.id == prev.targets[0].id
                                        for x in ast.walk(nxt.value))):
                        emit(prev.lineno, "overwritten", prev.targets[0].id)
                for prev, nxt in zip(body, body[1:]):
                    if isinstance(prev, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                        emit(nxt.lineno, "unreachable", "after " + type(prev).__name__)
                        break


# Keep coordinates from R's own parser. Never source the analyzed file.
R = r"""
x <- parse(text=readLines("stdin",warn=FALSE),keep.source=TRUE)
p <- getParseData(x)
if (!is.null(p)) {
 t <- p[p$terminal & p$token!="COMMENT",]
 t <- t[order(t$line1,t$col1),]
 emit <- function(i,k,v) cat(t$line1[i],k,encodeString(v),sep="\t",fill=FALSE)
 symbols <- t$token %in% c("SYMBOL","SYMBOL_FUNCTION_CALL")
 lhs <- which(symbols & c(t$token[-1],"") %in% c("LEFT_ASSIGN","EQ_ASSIGN"))
 used <- t$text[setdiff(which(symbols),lhs)]
 for(i in seq_len(nrow(t))) {
  a <- t$text[i]
  if(i %in% lhs && !(a %in% used)) {
    k <- if(i>1 && t$text[i-1]=="$") "unused-field" else if(t$token[i+2]=="FUNCTION")
        "unreferenced-function" else "unused-binding"
    emit(i,k,a)
  } else if(t$token[i] %in% c("IF","WHILE","FOR")) {
    emit(i,if(isTRUE(t$text[i+2]=="FALSE")) "unreachable" else "branch",a)
  } else if(t$token[i]=="SYMBOL_FUNCTION_CALL" && a %in% c("stopifnot","stop","test_that"))
    emit(i,if(a=="test_that") "unit-test" else "validation",a)
  else if(t$token[i]=="SYMBOL_FUNCTION_CALL" && a %in% c("library","require"))
    emit(i,"package-use-review",t$text[i+2])
  else if(t$token[i]=="SYMBOL_FUNCTION_CALL") emit(i,"call-site",a)
  else next
  cat("\n")
 }
}
"""


def r_scan(raw, emit):
    proc = subprocess.run(["Rscript", "--vanilla", "-e", R], input=raw,
                          capture_output=True, timeout=30)
    require(proc.returncode == 0, "R parse failed")
    for row in proc.stdout.decode().splitlines():
        line, kind, label = row.split("\t")
        emit(int(line), kind, label)


def scan(path, raw, emit):
    ext = path.suffix.lower()
    if ext == ".ipynb":
        book = json.loads(raw, object_pairs_hook=workspace.unique)
        lang = book.get("metadata", {}).get("kernelspec", {}).get("language", "python").lower()
        shared = (set(), set())
        if lang == "python":
            for cell in book["cells"]:
                if cell["cell_type"] != "code":
                    continue
                try:
                    nodes = ast.walk(ast.parse("".join(cell["source"])))
                    for n in nodes:
                        if isinstance(getattr(n,"ctx",None), ast.Load):
                            if isinstance(n, ast.Name):
                                shared[0].add(n.id)
                            elif field(n):
                                shared[1].add(field(n))
                except SyntaxError:
                    continue  # The cell itself is reported below.
        for index, cell in enumerate(book["cells"]):
            if cell["cell_type"] != "code":
                continue
            name = cell.get("id") or f"#{index}"
            def local(line, kind, label):
                emit(line, kind, label, name)
            try:
                src = "".join(cell["source"])
                if lang == "r":
                    r_scan(src.encode(), local)
                elif lang == "python":
                    python_scan(src, local, shared=shared)
                else:
                    local(1, "unparsed", lang)
            except ERRORS:
                local(1, "unparsed", "cell")
    elif ext == ".py":
        python_scan(raw, emit, path.name.startswith("test_") or path.name.endswith("_test.py"))
    elif ext == ".r":
        r_scan(raw, emit)
    elif ext in {".rmd", ".qmd"}:
        lines = raw.splitlines(keepends=True)
        code = [b"\n"] * len(lines)
        for first, last, label in source_units.chunks(lines):
            if re.search(rb"\{[rR](?=[,}\s])", lines[first-1]):
                code[first:last-1] = lines[first:last-1]
            else:
                emit(first, "unparsed", label)
        r_scan(b"".join(code), emit)
    else:
        emit(1, "unparsed", ext)


def coverage(ws, name, sha):
    path = ws.record("validation", f"code-use/coverage/{sha}.json")
    if not path.exists():
        return None
    data = read(path)
    require(data["source_sha256"] == sha and data["file"] == name and
            data["scope"] in ("production", "test") and data["reference"].strip(),
            "Invalid coverage identity")
    for key in ("executed_lines", "missing_lines"):
        require(isinstance(data[key], list) and all(type(i) is int and i > 0 for i in data[key])
                and len(set(data[key])) == len(data[key]),
                "Invalid line coverage")
    require(not set(data["executed_lines"]).intersection(data["missing_lines"]),
            "Contradictory line coverage")
    for key in ("executed_branches", "missing_branches"):
        require(isinstance(data[key], list) and all(isinstance(pair, list) and len(pair) == 2
                and all(type(i) is int for i in pair) and pair[0] > 0 for pair in data[key]),
                "Invalid branch coverage")
    require(all(start in data["executed_lines"] and (end < 0 or end in data["executed_lines"])
                for start,end in data["executed_branches"]), "Unexecuted branch endpoint")
    require(not set(map(tuple,data["executed_branches"])).intersection(
            map(tuple,data["missing_branches"])), "Contradictory branch coverage")
    return data


def audit(ws):
    issues, groups, summaries = [], {}, {}
    accounted = []
    result = dict(complete=False, issues=issues, groups=groups, coverage=summaries,
                  accounted=accounted)
    try:
        register = ws.record("inventory", "operations/register.json")
        spec = read(register) if register.exists() else {}
        if not spec:
            issues.append("Missing operation register")
        data = data_paths.load(ws.research) if ws.source("data-register.json").exists() else {}
        owners = defaultdict(set)
        for op, entry in spec.get("operations", {}).items():
            for role, names in entry["components"].items():
                if role != "input":
                    for uid in names:
                        for name in spec["units"][uid]:
                            owners[name].add(op)
        sites, pending = defaultdict(list), []
        for path in sorted(operations.files(ws.research)):
            if path.suffix.lower() not in operations.CODE:
                continue
            name = str(path.relative_to(ws.research))
            raw = path.read_bytes()
            sha = source_units.digest(raw)
            trace = coverage(ws, name, sha)
            findings = []
            line_count = len(raw.splitlines())
            def emit(line, kind, label, cell=None):
                if kind == "call-site":
                    sites[label].append(dict(file=name, line=line, cell=cell, source_sha256=sha))
                    return
                item = dict(line=line, kind=kind, label=label, cell=cell)
                if kind == "unused-field":
                    for key, dataset in data.get("datasets", {}).items():
                        if dataset.get("producer") not in owners[name]:
                            continue
                        definition = dataset.get("fields", {}).get(label, {})
                        use = definition.get("use")
                        if use in ("planned_use","published_field","validation"):
                            item.setdefault("schema_context", {})[key] = definition
                if kind == "branch" and trace and trace["scope"] == "production":
                    taken = {to for start,to in trace["executed_branches"] if start == line}
                    if len(taken) >= 2 and all(start != line for start,_ in trace["missing_branches"]):
                        accounted.append(dict(file=name, basis="production branch evidence", **item))
                        return
                findings.append(item)
            try:
                scan(path, raw, emit)
            except ERRORS:
                emit(1, "unparsed", "source")
            if trace:
                require(path.suffix.lower() != ".ipynb", "Use cell review for notebooks")
                require(all(i <= line_count for i in trace["executed_lines"]+trace["missing_lines"])
                        and all(i <= line_count and j <= line_count for i,j in
                                trace["executed_branches"] + trace["missing_branches"]),
                        "Coverage line outside file")
                for i in trace["missing_lines"]:
                    emit(i, "unexecuted-line", trace["scope"])
                for line, target in trace["missing_branches"]:
                    emit(line, "unexecuted-branch", str(target))
                summaries[name] = dict(scope=trace["scope"], reference=trace["reference"],
                    executed=len(trace["executed_lines"]), missed=len(trace["missing_lines"]),
                    executed_branches=len(trace["executed_branches"]),
                    missed_branches=len(trace["missing_branches"]), sha256=digest(trace))
            else:
                summaries[name] = dict(scope="not measured")
            if not findings:
                continue
            group = dict(file=name, source_sha256=sha, operations=sorted(owners[name]),
                         findings=findings, coverage=summaries[name],
                         mappings={op:spec["operations"][op] for op in sorted(owners[name])},
                         units={k:v for k,v in spec.get("units",{}).items() if name in v})
            pending.append(group)
        for group in pending:
            for finding in group["findings"]:
                if finding["kind"] == "unreferenced-function":
                    callers = [site for site in sites[finding["label"]] if site["file"] != group["file"]]
                    if callers:
                        finding.update(kind="possible-external-use", callers=callers)
            key = digest(group)
            groups[key] = group
            decision = ws.record("validation", f"code-use/decisions/{key}.json")
            if decision.exists():
                record = read(decision)
                validate(group, key, record)
                group["decision"] = record
        result["counts"] = dict(Counter(f["kind"] for g in groups.values() for f in g["findings"]))
        result["unresolved"] = [key for key,g in groups.items() if "decision" not in g]
        result["retirement"] = {key:[i for i,d in enumerate(g["decision"]["items"])
            if d["role"]=="retire"] for key,g in groups.items() if "decision" in g
            and any(d["role"]=="retire" for d in g["decision"]["items"])}
        result["complete"] = not issues and not result["unresolved"] and not result["retirement"]
    except ERRORS as exc:
        issues.append(str(exc))
    return result


def validate(group, key, record):
    items = record["items"]
    require(isinstance(items, list) and len(items)==len(group["findings"]), "Review every item")
    for item, finding in zip(items, group["findings"]):
        require(item["finding"] == finding and item["role"] in ROLES and item["reason"].strip()
                and item["evidence"].strip(), "Explain each finding and cite its evidence")
        if item["role"] in ("validation","unit-test"):
            require(item["invariant"].strip(), "Identify the invariant under test")
        if item["role"] == "planned-use":
            require(item["consumer"].strip(), "Identify the intended consumer")
        if item["role"] == "published-field":
            require(item["dataset"].strip(), "Identify the dataset product")
    require(record["group"] == key and record["reviewer"].strip() and record["reference"].strip()
            and record["reply"] == "APPROVE USE " + digest(dict(group=key, items=items)),
            "Require an exact attributed decision")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--group")
    parser.add_argument("--notes", help="Filename under private validation/code-use/notes")
    parser.add_argument("--reviewer")
    parser.add_argument("--reference")
    channel = parser.add_mutually_exclusive_group()
    channel.add_argument("--reply")
    channel.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    ws = workspace.Workspace.open(args.workspace)
    report = audit(ws)
    if not args.group:
        require(not (args.notes or args.reply or args.interactive), "Choose a group")
        if args.summary:
            report = dict(complete=report["complete"], issues=report["issues"],
                          files=len(report["coverage"]), counts=report.get("counts", {}),
                          coverage_scopes=dict(Counter(x["scope"] for x in report["coverage"].values())),
                          accounted_branches=len(report["accounted"]),
                          outstanding={k:dict(file=g["file"], operations=g["operations"],
                              findings=len(g["findings"])) for k,g in report["groups"].items()
                              if "decision" not in g}, retirement=report.get("retirement", {}))
        print(json.dumps(report, indent=2, sort_keys=True))
        return int(args.strict and not report["complete"])
    key = args.group
    require(key in report["groups"] and "decision" not in report["groups"][key],
            "Select a current unresolved group")
    group = report["groups"][key]
    require(not report["issues"] and group["operations"], "Resolve inventory gaps and assign research code before review")
    if not args.notes:
        require(not (args.reply or args.interactive), "Provide review notes")
        print(json.dumps([dict(finding=f, role="", reason="", evidence="", consumer="",
                               dataset="", invariant="") for f in group["findings"]], indent=2))
        return 0
    items = read(workspace.below(ws.record("validation","code-use/notes"),args.notes))
    token = digest(dict(group=key, items=items))
    reply = "APPROVE USE " + token
    validate(group,key,dict(group=key,items=items,reviewer="preview",reference="preview",reply=reply))
    preview = ws.record("validation", f"code-use/reviews/{token}.json")
    packet = dict(source=group, items=items)
    print(json.dumps(packet,indent=2))
    print("Review SHA-256", token)
    if args.reply is None and not args.interactive:
        save(preview, packet)
        return 0
    if args.interactive:
        require(sys.stdin.isatty() and sys.stdout.isatty(), "Interactive terminal required")
        save(preview, packet)
        args.reference = "interactive terminal"
        args.reply = input("Type APPROVE USE followed by the digest or cancel: ")
    require(preview.exists() and read(preview)==packet and audit(ws)["groups"].get(key)==group,
            "Preview the current evidence first")
    record = dict(group=key, items=items, reviewer=args.reviewer, reference=args.reference,
                  reply=args.reply, timestamp=datetime.now(timezone.utc).isoformat())
    validate(group,key,record)
    save(ws.record("validation", f"code-use/decisions/{key}.json"),record)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ERRORS as exc:
        sys.exit(f"Code use review blocked: {exc}")
