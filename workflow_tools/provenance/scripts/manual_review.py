"""Human decisions on individually identified limits of a flow-coverage review."""

import ast
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LEDGER = "FLOW_APPROVALS.json"
SCOPE = "Confirm the configured discovery roots and manuscript targets cover the intended research flow."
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
    local = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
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
        if name in KNOWN | local or short in METHODS or short in readers or name == "csv.DictReader":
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
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_hash(path):
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def decisions(root):
    path = root / LEDGER
    if not path.exists():
        return {}
    doc = json.loads(path.read_text())
    if doc.get("version") != 1 or not isinstance(doc.get("approvals"), dict):
        raise ValueError(f"Invalid {LEDGER}")
    for token, r in doc["approvals"].items():
        if not re.fullmatch("[0-9a-f]{64}", token) or not all(
            isinstance(r.get(k), str) and r[k].strip() for k in ("reviewer", "reason", "time", "finding")
        ):
            raise ValueError(f"Incomplete decision in {LEDGER}")
    return doc["approvals"]


def gate(root, report, project, mounts, files, limits):
    """Keep factual failures non-waivable; approval never increases verified coverage."""
    paths = set(files) | {"PROJECT.json", "PROVENANCE.json", project.get("pipeline", "PIPELINE.json")}
    paths.update(i["path"] for i in report["inputs"])
    paths.update(f for r in report["publication"] for f in r["files"])
    paths.update(r["path"] for r in report["other_outputs"])
    paths.update(report["scripts"])
    if (root / ".git").exists():
        # Include independently discoverable source outside the configured scope. Exclude
        # audit reports/receipts so writing a coverage report cannot invalidate its own IDs.
        listing = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"]
        )
        from discover import CODE, DATA

        suffixes = CODE | DATA | {".tex", ".pdf", ".png", ".svg", ".jpg"}
        for raw in listing.split(b"\0"):
            name = raw.decode("utf-8", "surrogateescape")
            path = Path(name)
            if (
                not name
                or path.suffix.lower() not in suffixes
                or name in paths
                or any(part.startswith(".") for part in path.parts)
                or path.name in {LEDGER, "FLOW_COVERAGE.json", "FLOW_COVERAGE.md"}
                or any(name == target.get("pdf") for target in report["document_targets"].values())
            ):
                continue
            limits.add(f"{name}: classify candidate outside discovered flow coverage")
            paths.add(name)
    evidence = {}
    for name in sorted(paths):
        alias, sep, rel = name.partition(":")
        base = mounts.get(alias) if sep else root
        evidence[name] = file_hash(base / (rel if sep else name)) if base is not None else None
    scope = [project.get("flow_inventory", {}), report["document_targets"], sorted(paths)]
    snapshot = key([scope, evidence])
    approvals = decisions(root)
    review = []
    for msg in sorted(set(limits) | {SCOPE}):
        token = key(["flow-review-v1", msg, key(scope) if msg == SCOPE else snapshot])
        record = approvals.get(token)
        review.append(
            dict(id=token, finding=msg, approval=record if record and record["finding"] == msg else None)
        )
    report["manual_review"] = review
    pending = sum(not r["approval"] for r in review)
    hard = sorted(set(report["worklist"] + report["discovery_review"]))
    report["acceptance"] = dict(
        status="blocked" if hard or pending else "passed with user approvals",
        pending=pending,
        approved=len(review) - pending,
        failures=hard,
    )


def approve(root, report, token, reviewer):
    item = next((i for i in report["manual_review"] if i["id"] == token), None)
    if not item or not reviewer.strip():
        raise ValueError("Select one current finding ID and identify the reviewer")
    if not sys.stdin.isatty():
        raise ValueError("User approval requires an interactive terminal")
    print(item["finding"])
    if input(f"Type APPROVE {token[:12]} to accept this item: ").strip() != f"APPROVE {token[:12]}":
        raise ValueError("Approval not confirmed")
    reason = input("What did you inspect, and why do you accept this limitation? ").strip()
    if not reason:
        raise ValueError("A review reason is required")
    import fcntl

    with (root / ".flow-approval.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        records = decisions(root)
        records[token] = dict(
            finding=item["finding"],
            reviewer=reviewer,
            reason=reason,
            time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as f:
            json.dump(dict(version=1, approvals=records), f, indent=2)
            f.write("\n")
        Path(f.name).replace(root / LEDGER)
