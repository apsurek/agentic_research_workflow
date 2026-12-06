"""Human decisions on individually identified limits of a flow-coverage review."""

import unit_evidence
import ast
from collections import defaultdict
from functools import lru_cache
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
    path = root / LEDGER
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


def review_units(root, report, limits):
    """Keep every unresolved site as evidence for one bounded human decision."""
    groups = defaultdict(set)
    scripts = report["scripts"]
    exhibits = {r["document"] + " " + r["site"]: r for r in report["publication"]}

    @lru_cache(None)
    def functions(path):
        try:
            tree = ast.parse((root / path).read_text())
        except SyntaxError:
            return []
        ranges = []

        def visit(node, prefix):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                prefix = (*prefix, node.name)
                if not isinstance(node, ast.ClassDef):
                    ranges.append(
                        (
                            node.end_lineno - node.lineno,
                            node.lineno,
                            node.end_lineno,
                            ".".join(prefix),
                        )
                    )
            for child in ast.iter_child_nodes(node):
                visit(child, prefix)

        visit(tree, ())
        return sorted(ranges)

    for message in sorted(limits | {SCOPE}):
        path, _, reason = message.partition(": ")
        site = re.fullmatch(r"(.+):(\d+)", path)
        if site:
            path, line = site[1], int(site[2])
        if message == SCOPE or "classify candidate outside discovered flow coverage" in reason:
            unit = ("scope", "project discovery")
        elif message.split(": ", 1)[0] in exhibits:
            row = exhibits[message.split(": ", 1)[0]]
            unit = ("exhibit", unit_evidence.exhibit_subject(row, report["publication"]))
        elif "prepared-input boundary" in reason:
            unit = ("dataset", path)
        elif scripts.get(path, {}).get("role") == "test":
            unit = ("diagnostic", path)
        elif scripts.get(path, {}).get("role") == "legacy":
            unit = ("archive", path)
        elif path in scripts:
            function = (
                next(
                    (name for _, start, end, name in functions(path) if start <= line <= end), None
                )
                if site and path.endswith(".py")
                else None
            )
            unit = ("function", path + "::" + function) if function else ("script", path)
        elif path.endswith(".tex"):
            unit = ("document", path)
        else:
            unit = ("file", path)
        groups[unit].add(message)
    return groups


def gate(root, report, project, mounts, files, limits, nodes):
    """Keep factual failures non-waivable; approval never increases verified coverage."""
    paths = set(files) | {
        "PROJECT.json",
        "PROVENANCE.json",
        project.get("pipeline", "PIPELINE.json"),
    }
    paths.update(i["path"] for i in report["inputs"])
    paths.update(f for r in report["publication"] for f in r["files"])
    paths.update(r["path"] for r in report["other_outputs"])
    paths.update(report["scripts"])
    for script in report["scripts"].values():
        paths.update(script.get("reference_inputs", []))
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
    approvals = decisions(root)
    review = []
    units = review_units(root, report, limits)
    import discover

    @lru_cache(None)
    def dependencies(script):
        return discover.referenced_scripts(root, report["scripts"], [script])

    for (kind, subject), details in sorted(units.items()):
        sites = sorted(details)
        if kind == "scope":
            bound = scope
        else:
            path = subject.split("::")[0]
            relevant = set(project.get("flow_inventory", {}).get("review_files", []))
            relevant.add(path)
            relevant.update(report["scripts"].get(path, {}).get("reference_inputs", []))
            seeds = {
                k
                for k, n in nodes.items()
                if any(ref["path"] == path for ref in n.get("code", []))
                or n.get("path") == path
                or (n.get("mount", "") + ":" + n.get("path", "")) == path
            }
            if kind == "exhibit":
                for row in report["publication"]:
                    if unit_evidence.exhibit_subject(row, report["publication"]) == subject:
                        seeds.update(row["ids"])
                        relevant.update(row["files"])
                        relevant.add(row["site"].rsplit(":", 1)[0])
            stack = list(seeds)
            ancestors = {}
            while stack:
                node_id = stack.pop()
                if node_id in ancestors:
                    continue
                node = nodes[node_id]
                ancestors[node_id] = node
                stack.extend(node.get("inputs", []))
                relevant.update(ref["path"] for ref in node.get("code", []))
                if "path" in node:
                    relevant.add((node["mount"] + ":" if "mount" in node else "") + node["path"])
            parts = (
                unit_evidence.python_function((root / path).read_text(), subject.split("::")[1])
                if kind == "function"
                else None
            )
            if (
                kind in {"function", "script", "diagnostic", "archive", "document", "exhibit"}
                and parts is None
            ):
                # Local helpers can be invoked indirectly from opaque scripts.
                relevant.update(
                    f for f, entry in report["scripts"].items() if entry["role"] == "shared"
                )
            for script in set(relevant) & report["scripts"].keys():
                relevant.update(dependencies(script))
            bound = [
                ancestors,
                sorted((f, evidence.get(f)) for f in relevant),
                report["scripts"].get(path),
                project.get("flow_inventory", {}).get("working_directories", {}).get(path),
            ]
        mode = "scope" if kind == "scope" else "conservative file evidence"
        reasons = sites
        components = (
            {"scope": key(scope)}
            if kind == "scope"
            else {
                "registered dependencies": key(ancestors),
                "configuration": key(bound[2:]),
                **{"file " + f: digest for f, digest in bound[1]},
            }
        )
        if kind == "function":
            code_file = subject.split("::")[0]
            if parts is not None:
                mode = "Python function and referenced definitions"
                components.pop("file " + code_file, None)
                components.update({"definition " + k: key(v) for k, v in parts.items()})
                reasons = sorted(re.sub(r"^.*?:\d+: ", "", site) for site in sites)
        elif kind == "exhibit":
            row = next(
                r
                for r in report["publication"]
                if unit_evidence.exhibit_subject(r, report["publication"]) == subject
            )
            main = report["document_targets"][row["document"]]["source"]
            main_text = (root / main).read_text()
            main_context = unit_evidence.tex_context(main_text)
            source = row["site"].rsplit(":", 1)[0]
            source_context = unit_evidence.tex_context((root / source).read_text())
            fragment = unit_evidence.tex_fragment(root, row) if main_context is not None else None
            components["document context"] = (
                key([main_context, source_context]) if fragment is not None else evidence.get(main)
            )
            if fragment is not None:
                source = row["site"].rsplit(":", 1)[0]
                mode = "literal exhibit and registered lineage"
                if source not in row["files"]:
                    components.pop("file " + source, None)
                components["exhibit content"] = key(fragment)
                components["included assets"] = key(row["files"])
                reasons = [site.split(": ", 1)[-1] for site in sites]
        elif kind == "dataset":
            mode = "dataset and registered source"
        if kind in {"function", "exhibit"} and mode != "conservative file evidence":
            # Pipeline invocations contain absolute checkout paths. A clone at a
            # different location executes the same registered relative command.
            portable = {k: dict(v) for k, v in ancestors.items()}
            for node in portable.values():
                if "invocation" in node:
                    node["invocation"] = node["invocation"].replace(str(root) + "/", "./")
            components["registered dependencies"] = key(portable)
        components["review question and evidence"] = key([mode, reasons])
        token = key(["flow-unit-v3", kind, subject, components])
        if kind not in {"function", "exhibit"} or (kind == "function" and parts is None):
            token = key(["substantive-flow-review-v2", kind, subject, sites, bound])
        finding = (
            {
                "scope": "Confirm discovery scope and the listed external candidates",
                "diagnostic": "Confirm the diagnostic inputs and their role outside the active flow",
                "archive": "Confirm the role and unresolved dependencies of archived code",
                "function": "Confirm the external dependencies of this function",
                "script": "Confirm the external dependencies of this script",
                "dataset": "Confirm this prepared-input boundary",
                "exhibit": "Confirm coverage of the intended exhibit values and graphical elements",
                "document": "Confirm unresolved manuscript commands and includes",
                "file": "Classify this file and confirm its role",
            }[kind]
            + " — "
            + subject
        )
        record = approvals.get(token)
        previous = max(
            (r for r in approvals.values() if r["finding"] == finding and "components" in r),
            key=lambda r: r["time"],
            default=None,
        )
        changed = (
            sorted(
                k
                for k in components.keys() | previous["components"].keys()
                if components.get(k) != previous["components"].get(k)
            )
            if previous and not record
            else []
        )
        review.append(
            dict(
                fingerprint_mode=mode,
                components=components,
                changed_components=changed,
                id=token,
                kind=kind,
                subject=subject,
                finding=finding,
                evidence=sites,
                approval=record if record and record["finding"] == finding else None,
            )
        )
    # Preserve the review history when a previously approved question vanishes.
    # Bind the disposition to the last actual approval, so it cannot grant a
    # future approval if the unit is reintroduced with different evidence.
    live = {(item["kind"], item["subject"]) for item in review}
    missing = {}
    for old_token, record in approvals.items():
        identity = (record.get("kind"), record.get("subject"))
        if not all(identity) or identity[0] == "removed" or identity in live:
            continue
        if identity not in missing or record["time"] > missing[identity][1]["time"]:
            missing[identity] = (old_token, record)
    for (old_kind, subject), (old_token, old_record) in sorted(missing.items()):
        token = key(["removed-review-unit", old_kind, subject, old_token])
        finding = f"Confirm retirement or replacement of {old_kind} — {subject}"
        review.append(
            dict(
                id=token,
                kind="removed",
                subject=subject,
                finding=finding,
                fingerprint_mode="previously approved unit disappeared",
                evidence=[old_record["finding"]],
                components={"previous approval": old_token},
                changed_components=["unit absent from current inventory"],
                approval=approvals.get(token),
            )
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
    print("Evidence scope:", item["fingerprint_mode"])
    if item["changed_components"]:
        print("Changed:", ", ".join(item["changed_components"]))
    print(f"{len(item['evidence'])} evidence entries. Review the full list in FLOW_COVERAGE.json.")
    for site in item["evidence"][:12]:
        print("  ", site)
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
            kind=item["kind"],
            subject=item["subject"],
            components=item["components"],
            reviewer=reviewer,
            reason=reason,
            time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        )
        with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as f:
            json.dump(dict(version=1, approvals=records), f, indent=2)
            f.write("\n")
        Path(f.name).replace(root / LEDGER)
