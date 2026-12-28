"""Discovery diagnostics and interactive, persistent unit approvals."""

import ast
import datetime
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scientific_records import Records

LEDGER = "FLOW_APPROVALS.json"
# Calls outside the literal-file parser and these routine operations need review.
KNOWN = set(
    "Path open all any len float int str list dict set next format print range sum min max round sorted enumerate zip mean".split()
)
METHODS = set(
    "strip split splitlines join replace write_text write_bytes write writerow writerows".split()
)
TEX_COMMANDS = set(
    "documentclass usepackage begin end input include includegraphics includepdf label caption centering section subsection ref cite textbf emph top rule toprule midrule bottomrule put".split()
)


# These commands format text, numbers or layout; they do not introduce file edges.
TEX_COMMANDS.update("""
    textit texttt textsc textnormal textcolor color small footnotesize scriptsize
    normalsize large Large bfseries itshape raggedright raggedleft smallskip medskip
    bigskip par noindent hfill vfill hspace vspace newline linebreak clearpage newpage
    multicolumn cmidrule addlinespace hline cline tabcolsep linewidth textwidth
    setlength arraystretch centering citep citet pageref eqref footnote item
    maketitle title author date abstract subsection subsubsection paragraph
    appendix tableofcontents times pm leq geq frac sqrt mathrm mathbf chi alpha
    beta gamma delta sigma mu sum left right quad qquad percent ampersand
""".split())


def pandas_operations(tree):
    """Recognize a narrow chain of in-memory pandas operations after a known read."""
    frames = set()
    mechanical = set()
    pandas_names = {
        alias.asname or "pandas"
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name == "pandas"
    }
    methods = {
        "copy",
        "drop",
        "rename",
        "notna",
        "isna",
        "isin",
        "astype",
        "replace",
        "sort_values",
        "dropna",
        "reset_index",
        "eq",
        "gt",
        "lt",
        "fillna",
    }

    def frame(node):
        if isinstance(node, ast.Name):
            return node.id in frames
        if isinstance(node, ast.Subscript):
            return frame(node.value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            recv = node.func.value
            if (
                isinstance(recv, ast.Name)
                and recv.id in pandas_names
                and node.func.attr == "read_csv"
            ):
                return True
            if node.func.attr in methods and frame(recv):
                mechanical.add(id(node))
                return True
        return False

    # Restrict inference to straight-line, single-scope statements. Unknown receivers
    # and callbacks are still inspected by the ordinary call walker.
    for block in [
        tree,
        *(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))),
    ]:
        frames.clear()
        for stmt in block.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(stmt, (ast.If, ast.For, ast.While, ast.Try, ast.With)):
                frames.clear()
                continue
            for node in ast.walk(stmt):
                if isinstance(node, ast.Call):
                    frame(node)
            if isinstance(stmt, ast.Assign):
                known = frame(stmt.value)
                for target in stmt.targets:
                    if isinstance(target, ast.Name):
                        if known:
                            frames.add(target.id)
                        else:
                            frames.discard(target.id)
    return mechanical


def script_limits(text, suffix, readers):
    if suffix == ".ipynb":
        for index, cell in enumerate(json.loads(text)["cells"]):
            if cell.get("cell_type") == "code":
                for line, reason in script_limits("".join(cell["source"]), ".py", readers):
                    yield line, f"notebook cell {index + 1}: {reason}"
        return
    if suffix != ".py":
        yield 1, f"inspect {suffix} code for custom readers, computed paths and unsupported operations"
        return
    try:
        tree = ast.parse(text)
    except SyntaxError:
        yield 1, "Python source cannot be statically parsed"
        return
    mechanical = pandas_operations(tree)
    local = {
        n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = (
                [node.module or "relative import"]
                if isinstance(node, ast.ImportFrom)
                else [a.name for a in node.names]
            )
            for module in modules:
                if module.split(".")[0] not in {"pathlib", "csv", "statistics", "pandas", "numpy"}:
                    yield node.lineno, f"inspect imported code {module}"
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        short = name.split(".")[-1]
        if (
            id(node) in mechanical
            or name in KNOWN | local
            or short in METHODS
            or short in readers
            or name == "csv.DictReader"
        ):
            continue
        yield node.lineno, f"inspect unverified call {name}"


def tex_limits(text):
    for line, body in enumerate(text.splitlines(), 1):
        body = re.sub(r"(?<!\\)%.*", "", body)
        for cmd in re.findall(r"\\([A-Za-z@]+)", body):
            if cmd not in TEX_COMMANDS:
                yield line, f"inspect unsupported TeX command \\{cmd}"
        for match in re.finditer(r"\\(?:input|include|includegraphics|includepdf)\b(.*)", body):
            if not re.match(r"\*?(?:\s*\[[^\]]*\])?\s*\{[^{}\\#$]+\}", match[1]):
                yield line, "inspect nonliteral or unparsed TeX include"


def key(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def file_hash(path):
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def decisions(root):
    path = Records(root).path("ledger")
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    if doc.get("version") != 1 or not isinstance(doc.get("approvals"), dict):
        raise ValueError(f"Invalid {LEDGER}")
    for token, r in doc["approvals"].items():
        if not re.fullmatch("[0-9a-f]{64}", token) or not all(
            isinstance(r.get(k), str) and r[k].strip()
            for k in ("reviewer", "reason", "time", "finding")
        ):
            raise ValueError(f"Incomplete decision in {LEDGER}")
    return doc["approvals"]


def approve(root, report, token, reviewer):
    item = next((i for i in report["manual_review"] if i["id"] == token), None)
    if not item or not reviewer.strip():
        raise ValueError("Select one current finding ID and identify the reviewer")
    if not sys.stdin.isatty():
        raise ValueError("User approval requires an interactive terminal")
    print(item["finding"])
    print("Evidence scope:", item["fingerprint_mode"])
    if item["changed_components"]:
        print("Changed:", ", ".join(item["changed_components"]))
    print(f"{len(item['evidence'])} evidence entries. Review the full list in FLOW_COVERAGE.json.")
    for site in item["evidence"][:12]:
        print("  ", site)
    if input(f"Type APPROVE {token[:12]} to accept this item: ").strip() != f"APPROVE {token[:12]}":
        raise ValueError("Approval not confirmed")
    reason = input("What did you inspect, and why do you approve this unit and its direct interface? ").strip()
    if not reason:
        raise ValueError("A review reason is required")
    import fcntl

    ledger = Records(root).path("ledger")
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with (ledger.parent / ".flow-approval.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        records = decisions(root)
        contracts = set(records.get(token, {}).get("contracts", []))
        if "contract" in item:
            contracts.add(item["contract"])
        records[token] = dict(contracts=sorted(contracts),
            finding=item["finding"],
            kind=item["kind"],
            subject=item["subject"],
            components=item["components"],
            reviewer=reviewer,
            reason=reason,
            time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        with tempfile.NamedTemporaryFile(mode="w", dir=ledger.parent, delete=False) as f:
            json.dump(dict(version=1, approvals=records), f, indent=2)
            f.write("\n")
        Path(f.name).replace(ledger)
