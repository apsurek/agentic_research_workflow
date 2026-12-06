"""Independent approvals for logic and data. Trust is the closure of declared direct inputs."""

import ast
from graphlib import TopologicalSorter
import json
from pathlib import Path
import re
import subprocess
from functools import lru_cache

from manual_review import decisions, file_hash, key


def local(root, path):
    path = Path(path)
    resolved = (root / path).resolve()
    if path.is_absolute() or not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"Expected a relative path within {root}: {path}")
    return resolved


def read(path):
    def unique(pairs):
        result = {}
        for name, value in pairs:
            if name in result:
                raise ValueError(f"Duplicate JSON key: {name}")
            result[name] = value
        return result

    return json.loads(path.read_text(), object_pairs_hook=unique)


def python_parts(path):
    tree = ast.parse(path.read_text(), filename=str(path))
    parts = {"<entry>": []}
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if stmt.name in parts:
                raise ValueError(f"Ambiguous function {path}:{stmt.name}")
            parts[stmt.name] = [stmt]
        else:
            parts["<entry>"].append(stmt)
    return parts


def imports(statements):
    result = {}
    for statement in statements:
        for node in ast.walk(statement):
            if isinstance(node, ast.Import):
                result.update({a.asname or a.name.split(".")[0]: a.name for a in node.names})
            elif isinstance(node, ast.ImportFrom):
                if node.level or not node.module or any(a.name == "*" for a in node.names):
                    raise ValueError(
                        "Relative or wildcard import requires an explicit unambiguous import"
                    )
                result.update({a.asname or a.name: node.module for a in node.names})
    return result


@lru_cache(maxsize=32)
def r_parts(path, digest):
    run = subprocess.run(
        ["Rscript", "--vanilla", str(Path(__file__).with_name("r_units.R")), str(path)],
        text=True,
        capture_output=True,
    )
    if run.returncode:
        raise ValueError(f"Cannot parse R source {path}: {run.stderr.strip()}")
    parts = {"<entry>": []}
    args = {}
    for line in run.stdout.splitlines():
        name, code, parameters = (bytes.fromhex(v).decode() for v in line.split("\t"))
        if name in parts and name != "<entry>":
            raise ValueError(f"Ambiguous R definition {name} in {path}")
        parts.setdefault(name, []).append(code)
        args[name] = parameters.splitlines()
    return parts, args


def code_artifact(item):
    return (
        item["role"] != "generated"
        and "mount" not in item
        and Path(item["path"]).suffix.lower() in {".r", ".rmd", ".py"}
    )


CALLER_EXPRESSION = "caller:expression"


def caller_expression(expr):
    """Recognize inline selection and arithmetic; leave indirect execution unresolved."""
    allowed = (
        ast.Name,
        ast.Constant,
        ast.Subscript,
        ast.Slice,
        ast.Compare,
        ast.BinOp,
        ast.BoolOp,
        ast.UnaryOp,
        ast.ListComp,
        ast.Tuple,
        ast.List,
        ast.comprehension,
        ast.expr_context,
        ast.cmpop,
        ast.operator,
        ast.boolop,
        ast.unaryop,
    )
    return isinstance(
        expr, (ast.Subscript, ast.Compare, ast.BinOp, ast.ListComp, ast.BoolOp, ast.UnaryOp)
    ) and all(
        isinstance(node, allowed) and not getattr(node, "is_async", False)
        for node in ast.walk(expr)
    )


def inferred_arguments(parts, prefix, sites):
    """Only infer literal arguments and direct, unambiguous named producer calls."""
    seen = {}
    for caller, body in parts.items():
        # Follow a preceding single assignment in the same straight-line block.
        block = (
            body[0].body
            if len(body) == 1 and isinstance(body[0], (ast.FunctionDef, ast.AsyncFunctionDef))
            else body
        )
        assignments = {}
        for stmt in block:
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
            ):
                assignments[stmt.targets[0].id] = stmt
        writes = {}
        for stmt in block:
            for node in ast.walk(stmt):
                if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                    writes[node.id] = writes.get(node.id, 0) + 1
        # Source notes identify each call's local data path without creating
        # approval units for indexing, filtering or comparisons.
        local_defs = {}
        for stmt in block:
            for node in ast.walk(stmt):
                if (
                    isinstance(node, ast.Assign)
                    and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                ):
                    local_defs.setdefault(node.targets[0].id, []).append(node)
        locals_in_scope = set(writes)
        if caller != "<entry>":
            locals_in_scope.update(n.arg for n in ast.walk(body[0].args) if isinstance(n, ast.arg))

        def source_notes(expr):
            notes = {}

            def visit(value):
                for n in ast.walk(value):
                    if (
                        not isinstance(n, ast.Name)
                        or not isinstance(n.ctx, ast.Load)
                        or n.id in notes
                    ):
                        continue
                    candidates = local_defs.get(n.id, [])
                    if (
                        len(candidates) == 1
                        and candidates[0].lineno < n.lineno
                        and writes.get(n.id) == 1
                    ):
                        definition = candidates[0].value
                        notes[n.id] = ast.unparse(definition)
                        visit(definition)

            visit(expr)
            return notes

        for statement in block:
            nodes = list(ast.walk(statement))
            for call in (
                n
                for n in nodes
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id in parts
                and n.func.id != "<entry>"
            ):
                target = parts[call.func.id][0]
                params = [a.arg for a in (*target.args.posonlyargs, *target.args.args)]
                args = [
                    *zip(params, call.args),
                    *((kw.arg, kw.value) for kw in call.keywords if kw.arg),
                ]
                # An omitted Python default supplies a value at this call as well.
                supplied = {arg for arg, _ in args}
                defaults = list(
                    zip(params[len(params) - len(target.args.defaults) :], target.args.defaults)
                )
                defaults += [
                    (arg.arg, value)
                    for arg, value in zip(target.args.kwonlyargs, target.args.kw_defaults)
                    if value is not None
                ]
                args.extend((arg, value) for arg, value in defaults if arg not in supplied)
                if any(isinstance(arg, ast.Starred) for arg in call.args) or any(
                    kw.arg is None for kw in call.keywords
                ):
                    for arg in [*params, *(kw.arg for kw in target.args.kwonlyargs)]:
                        seen.setdefault((prefix + target.name, arg), set()).add(None)
                    continue
                for param, expr in args:
                    original = expr
                    val = None
                    if isinstance(expr, ast.Name) and writes.get(expr.id) == 1:
                        assignment = assignments.get(expr.id)
                        if assignment and assignment.end_lineno < call.lineno:
                            expr = assignment.value
                    if (
                        isinstance(expr, ast.Call)
                        and isinstance(expr.func, ast.Name)
                        and expr.func.id in parts
                    ):
                        val = prefix + expr.func.id + "/return"
                    elif isinstance(expr, ast.Constant):
                        try:
                            val = "literal:" + json.dumps(expr.value)
                        except TypeError:
                            pass
                    elif (
                        caller_expression(expr)
                        and caller != target.name
                        and all(
                            n.id in locals_in_scope
                            for n in ast.walk(expr)
                            if isinstance(n, ast.Name)
                        )
                    ):
                        val = CALLER_EXPRESSION
                        sites.append(
                            dict(
                                caller=prefix + caller,
                                callee=prefix + target.name,
                                line=call.lineno,
                                column=call.col_offset,
                                parameter=param,
                                expression=ast.unparse(expr),
                                argument=ast.unparse(original),
                                local_sources=source_notes(expr),
                            )
                        )
                    seen.setdefault((prefix + target.name, param), set()).add(val)
    return {k: sorted(values) for k, values in seen.items() if None not in values}


def scaffold(root, pipeline, sites=None):
    """Propose direct interfaces. A missing object binding remains visibly unresolved."""
    sites = [] if sites is None else sites
    units = {}
    sources = list(pipeline["steps"].values())
    sources.extend(
        dict(script=a["path"], inputs=[], outputs=[k])
        for k, a in pipeline["artifacts"].items()
        if code_artifact(a)
    )
    for spec in sources:
        path = spec["script"]
        prefix = path + "::"
        source = local(root, path)
        unit = {"inputs": list(spec["inputs"]), "imports": [], "outputs": list(spec["outputs"])}
        if source.suffix.lower() == ".py":
            parts = python_parts(source)
            names = imports([s for body in parts.values() for s in body])
            for name, body in parts.items():
                used = {n.id for stmt in body for n in ast.walk(stmt) if isinstance(n, ast.Name)}
                entry = name == "<entry>"
                args = (
                    []
                    if entry
                    else [
                        a.arg
                        for a in (
                            *body[0].args.posonlyargs,
                            *body[0].args.args,
                            *body[0].args.kwonlyargs,
                        )
                    ]
                )
                if not entry:
                    args += [a.arg for a in (body[0].args.vararg, body[0].args.kwarg) if a]
                units[prefix + name] = dict(
                    inputs=list(spec["inputs"]) if entry else [],
                    imports=sorted(
                        {names[k] for k in used if k in names} | set(imports(body).values())
                    ),
                    calls=sorted(prefix + k for k in used & parts.keys() if k != name),
                    objects={a: "?" for a in args},
                    outputs=list(spec["outputs"]) if entry else [prefix + name + "/return"],
                )
            # The driver accounts for all authored definitions used in this step.
            for (fn, arg), values in inferred_arguments(parts, prefix, sites).items():
                literal_paths = {
                    "literal:" + json.dumps(a["path"]): k
                    for k, a in pipeline["artifacts"].items()
                    if not a.get("mount")
                }
                values = [literal_paths.get(v, v) for v in values]
                units[fn]["objects"][arg] = values[0] if len(values) == 1 else values
        elif source.suffix.lower() in {".r", ".rmd"}:
            parts, args = r_parts(source, file_hash(source))
            for name, expressions in parts.items():
                code = "\n".join(expressions)
                packages = set(re.findall(r"\b([A-Za-z][.\w]*)::", code))
                packages.update(
                    re.findall(
                        r"""\b(?:library|require|requireNamespace)\s*\(\s*["']?([A-Za-z][.\w]*)""",
                        code,
                    )
                )
                called = [
                    prefix + fn
                    for fn in parts
                    if fn not in {name, "<entry>"}
                    and re.search(r"(?<![.\w])" + re.escape(fn) + r"\s*\(", code)
                ]
                units[prefix + name] = dict(
                    inputs=list(spec["inputs"]) if name == "<entry>" else [],
                    imports=sorted(packages),
                    calls=sorted(called),
                    objects={a: "?" for a in args.get(name, [])},
                    outputs=(
                        list(spec["outputs"]) if name == "<entry>" else [prefix + name + "/return"]
                    ),
                )
        else:
            unit.update(calls=[], objects={})
            units[prefix + "<entry>"] = unit
        if source.suffix.lower() in {".r", ".rmd"}:
            # Bare R calls may resolve through any package attached by this script.
            attached = units[prefix + "<entry>"]["imports"]
            for k, v in units.items():
                if k.startswith(prefix):
                    v["imports"] = sorted(set(v["imports"]) | set(attached))
        if any(code_artifact(a) and a["path"] == path for a in pipeline["artifacts"].values()):
            units[prefix + "<entry>"]["calls"] = sorted(
                set(units[prefix + "<entry>"]["calls"])
                | {k for k in units if k.startswith(prefix) and k != prefix + "<entry>"}
            )
    # An imported local implementation needs an edge to its registered source.
    # Importing a third-party module only needs the module name.
    local_modules = {}
    for file in (root / "code").rglob("*.py"):
        local_modules.setdefault(file.stem, []).append(file.relative_to(root).as_posix())
    for name, interface in units.items():
        for module in interface["imports"]:
            files = local_modules.get(module.split(".")[-1], [])
            for file in files:
                callee = file + "::<entry>"
                if not name.startswith(file + "::") and callee not in interface["calls"]:
                    interface["calls"].append(callee)
    return {"version": 1, "units": units}


def evaluate(root, project, mounts, report, limits, *, check_files=True, receipt_dir=None):
    pipeline_path = local(root, project.get("pipeline", "PIPELINE.json"))
    if not pipeline_path.is_file():
        raise ValueError("Register the execution pipeline before reviewing units")
    pipeline = read(pipeline_path)
    sites = []
    default = scaffold(root, pipeline, sites)
    config = local(root, project.get("approval_units", "APPROVAL_UNITS.json"))
    register = read(config) if config.exists() else default
    issues = []
    if not config.exists():
        issues.append("Save and reconcile the proposed interfaces in APPROVAL_UNITS.json")
    if register.get("version") != 1 or not isinstance(register.get("units"), dict):
        raise ValueError("Expected version 1 of the approval-unit register")
    specs = register["units"]
    if set(default["units"]) - specs.keys():
        raise ValueError(
            "Missing registered code: " + ", ".join(sorted(default["units"].keys() - specs.keys()))
        )
    artifacts = pipeline["artifacts"]
    steps = pipeline["steps"]
    entrypoints = {s["script"] + "::<entry>": k for k, s in steps.items()}
    graphs, units, owners = {}, {}, {}
    ledger = decisions(root)
    digest_of = lru_cache(None)(file_hash)

    def unit(name, kind, identity, evidence):
        if name in units:
            raise ValueError(f"Duplicate unit: {name}")
        token = key(["approval-unit-v1", kind, identity])
        units[name] = dict(
            kind=kind,
            subject=name,
            id=token,
            evidence=evidence,
            components={"own identity": identity},
            approval=ledger.get(token),
            finding=f"Approve {kind} {name}",
            changed_components=[],
            fingerprint_mode=kind,
        )
        graphs[name] = set()

    paths = {}
    for name, item in artifacts.items():
        base = mounts.get(item["mount"]) if "mount" in item else root
        path = local(base, item["path"]) if base is not None else None
        paths[name] = path
        if item["role"] != "generated" and not code_artifact(item):
            digest = digest_of(path) if path else None
            if not digest or item.get("sha256", digest) != digest:
                issues.append(f"{name}: missing dataset or pinned digest mismatch")
            unit(name, "dataset", [name, digest], [item["path"], digest or "missing"])
            owners[name] = name

    cache = {}
    for name, spec in specs.items():
        path, sep, symbol = name.rpartition("::")
        if not sep or not symbol:
            raise ValueError(f"Expected path::function or path::<entry>: {name}")
        source = local(root, path)
        if set(spec) != {"inputs", "imports", "calls", "objects", "outputs"}:
            raise ValueError(f"{name}: expected inputs, imports, calls, objects and outputs")
        for field in ("inputs", "imports", "calls", "outputs"):
            if not isinstance(spec[field], list) or not all(
                isinstance(s, str) and s for s in spec[field]
            ):
                raise ValueError(f"{name}: invalid {field}")
        if not isinstance(spec["objects"], dict) or not all(
            isinstance(v, str) or (isinstance(v, list) and v and all(isinstance(x, str) for x in v))
            for v in spec["objects"].values()
        ):
            raise ValueError(f"{name}: invalid object bindings")
        if source.suffix.lower() == ".py":
            if path not in cache:
                cache[path] = python_parts(source)
            body = cache[path].get(symbol)
            if body is None:
                raise ValueError(f"{name}: no matching definition")
            digest = key([ast.dump(s, include_attributes=False) for s in body])
        elif source.suffix.lower() in {".r", ".rmd"}:
            body = r_parts(source, file_hash(source))[0].get(symbol)
            if body is None:
                raise ValueError(f"{name}: no matching R definition")
            digest = key(body)
        elif symbol == "<entry>":
            digest = file_hash(source)
        else:
            raise ValueError(
                f"{name}: named-function extraction currently supports Python; use a dedicated source file"
            )
        step = entrypoints.get(name)
        exhibit = step and Path(path).parts[1] == "40_exhibits"
        identity = [name, digest]
        if step:
            # Wiring is the responsibility of the calling driver. Upstream code/data
            # digests are deliberately excluded from its own approval.
            identity += [
                steps[step]["command"],
                steps[step].get("cwd", "."),
                steps[step].get("checks", []),
                {k: v for k, v in specs.items() if k.startswith(path + "::")},
            ]
            if set(spec["outputs"]) != set(steps[step]["outputs"]) or not set(
                steps[step]["inputs"]
            ) <= set(spec["inputs"]):
                issues.append(f"{name}: reconcile pipeline inputs/outputs")
        unit(name, "exhibit generator" if exhibit else "function", identity, [name, digest])
        proposed = default["units"].get(name)
        if proposed:
            for field in ("calls", "imports"):
                missing = set(proposed[field]) - set(spec[field])
                if missing:
                    issues.append(f"{name}: undeclared {field}: {sorted(missing)}")
            if spec["objects"].keys() != proposed["objects"].keys():
                issues.append(f"{name}: bind all formal arguments")
            for arg, v in proposed["objects"].items():
                if v == "?" or arg not in spec["objects"]:
                    continue
                actual = spec["objects"][arg]
                if not set(v if isinstance(v, list) else [v]) <= set(
                    actual if isinstance(actual, list) else [actual]
                ):
                    issues.append(f"{name}: binding for {arg} omits an observed source {v}")
        for out in spec["outputs"]:
            if out in owners or out in units or out in specs:
                raise ValueError(f"Ambiguous output producer: {out}")
            owners[out] = name

    for name, spec in specs.items():
        for module in spec["imports"]:
            if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", module):
                raise ValueError(f"{name}: invalid module name {module}")
            mod = "module:" + module
            if mod not in units:
                unit(mod, "module", module, [module])
            graphs[name].add(mod)
        for called in spec["calls"]:
            if called not in specs:
                issues.append(f"{name}: unknown called function {called}")
            else:
                graphs[name].add(called)
        bindings = [
            x for v in spec["objects"].values() for x in (v if isinstance(v, list) else [v])
        ]
        for arg, binding in spec["objects"].items():
            if CALLER_EXPRESSION in (binding if isinstance(binding, list) else [binding]):
                inferred = default["units"].get(name, {}).get("objects", {}).get(arg)
                if CALLER_EXPRESSION not in (
                    inferred if isinstance(inferred, list) else [inferred]
                ):
                    issues.append(f"{name}: no complete caller-expression evidence for {arg}")
        for obj in [*spec["inputs"], *bindings]:
            if obj == CALLER_EXPRESSION and obj in bindings and obj not in spec["inputs"]:
                continue
            # Literal argument values are bound into the caller's interface.
            if obj.startswith("literal:") and obj in bindings:
                json.loads(obj[len("literal:") :])
                continue
            if obj not in owners:
                issues.append(f"{name}: bind input {obj!r} to a dataset or producer output")
            else:
                graphs[name].add(owners[obj])
    # A materialized caller depends on its callee in the usual direction. A
    # caller-built argument must never certify a context-free callee return.
    contextual = {s["callee"] for s in sites}
    for name, spec in specs.items():
        refs = [
            *spec["inputs"],
            *(x for b in spec["objects"].values() for x in (b if isinstance(b, list) else [b])),
        ]
        for ref in refs:
            producer = owners.get(ref)
            if producer in contextual:
                callers = {s["caller"] for s in sites if s["callee"] == producer}
                if name not in callers:
                    # The register names a generic return, so require all possible
                    # producing contexts. An ambiguous cycle will fail closed.
                    graphs[name].update(callers)
    for out, item in artifacts.items():
        if out not in owners:
            issues.append(f"{out}: no registered producer")
    for name, spec in specs.items():
        u = units[name]
        u["contract"] = key(spec)
        u["logic_approved"] = bool(u["approval"])
        if u["approval"] and u["contract"] not in u["approval"].get("contracts", []):
            u["approval"] = None
            u["changed_components"] = ["direct interface; existing logic approval retained"]
    for row in report.get("inputs", []):
        for source_id in row["ids"]:
            if source_id in owners:
                issues.extend(f"{owners[source_id]}: {gap}" for gap in row["gaps"])
    for row in report.get("publication", []):
        for output_id in row["ids"]:
            if output_id in owners:
                issues.extend(
                    f"{owners[output_id]}: {gap}" for gap in row["gaps"] + row["value_errors"]
                )
    order = list(TopologicalSorter(graphs).static_order())
    blockers = {}
    for name in order:
        blockers[name] = set().union(*(blockers[p] for p in graphs[name]))
        if not units[name]["approval"]:
            blockers[name].add(name)
    problems = {}
    for name in order:
        problems[name] = set().union(*(problems[p] for p in graphs[name]))
        problems[name].update(
            i
            for i in issues
            if i.startswith(name + ":") or not any(i.startswith(k + ":") for k in units)
        )
    output = {
        k: dict(
            producer=v,
            dependencies_approved=not problems[v] and not blockers[v],
            pending_units=sorted(blockers[v]),
            problems=sorted(problems[v]),
        )
        for k, v in owners.items()
    }
    identities = {}
    for name in order:
        identities[name] = key(
            [units[name]["id"], specs.get(name), sorted((p, identities[p]) for p in graphs[name])]
        )
    signatures = {step: identities[name] for name, step in entrypoints.items()}
    report["execution_signatures"] = signatures
    if check_files:
        receipts = receipt_dir or root / ".pipeline-runs"
        stale = {}
        for name in order:
            stale[name] = set().union(*(stale[p] for p in graphs[name]))
            step = entrypoints.get(name)
            if not step:
                continue
            spec = steps[step]
            receipt_path = receipts / (step + ".json")
            receipt = read(receipt_path) if receipt_path.exists() else {}
            if (
                receipt.get("status") != "ok"
                or receipt.get("approval_graph") != signatures[step]
                or any(
                    not paths[k]
                    or not paths[k].is_file()
                    or receipt.get(field, {}).get(k) != digest_of(paths[k])
                    for field in ("inputs", "outputs")
                    for k in spec[field]
                )
            ):
                stale[name].add(step)
        for out, state in output.items():
            state["requires_replay"] = sorted(stale[state["producer"]])
            state["trusted"] = state["dependencies_approved"] and not state["requires_replay"]
    for site in sites:
        # Caller closure already includes the reusable function and its imports.
        name = site["caller"]
        site["pending_units"] = sorted(blockers[name])
        site["problems"] = sorted(problems[name])
        site["dependencies_approved"] = not (blockers[name] or problems[name])
    report["caller_expressions"] = sites
    for state in output.values():
        if state["producer"] in contextual:
            callers = {s["caller"] for s in sites if s["callee"] == state["producer"]}
            state["pending_units"] = sorted(
                set(state["pending_units"]).union(*(blockers[n] for n in callers))
            )
            state["problems"] = sorted(
                set(state["problems"]).union(*(problems[n] for n in callers))
            )
            state["dependencies_approved"] = not (state["pending_units"] or state["problems"])
            if check_files:
                state["requires_replay"] = sorted(
                    set(state["requires_replay"]).union(*(stale[n] for n in callers))
                )
                state["trusted"] = state["dependencies_approved"] and not state["requires_replay"]
    for name, record in units.items():
        path = name.partition("::")[0]
        if name.endswith("::<entry>"):
            record["evidence"].extend(
                sorted(
                    site
                    for site in limits
                    if site.startswith(path + ":") and "dynamic input expression" in site
                )
            )
        if "::" in name:
            record["evidence"].append(
                "Argument bindings: " + json.dumps(specs[name]["objects"], sort_keys=True)
            )
            record["evidence"].append("Direct dependencies: " + ", ".join(sorted(graphs[name])))
            record["evidence"].append("Outputs: " + ", ".join(specs[name]["outputs"]))
    report["untrusted_materialized"] = sorted(
        k
        for k in artifacts
        if k in output and output[k].get("requires_replay") and output[k]["dependencies_approved"]
    )
    report["approval_outputs"] = output
    report["unit_dependencies"] = {k: sorted(v) for k, v in graphs.items()}
    report["unresolved_evidence"] = sorted(limits)
    report["manual_review"] = sorted(units.values(), key=lambda u: (u["kind"], u["subject"]))
    failures = sorted(
        set(
            issues
            + report["discovery_review"]
            + report["worklist"]
            + [
                f"{k}: rerun producer to verify current output"
                for k in report["untrusted_materialized"]
            ]
        )
    )
    pending = sum(not u["approval"] for u in units.values())
    report["acceptance"] = dict(
        status="blocked" if failures or pending else "passed with user approvals",
        pending=pending,
        approved=len(units) - pending,
        failures=failures,
    )
    return default
