"""Discover TeX numerical candidates and check explicit private CSV mappings."""
import argparse
import ast
from collections import Counter
import csv
from decimal import Decimal, localcontext
import hashlib
import json
import operator
from pathlib import Path
import re
import sys

import workspace
from operations import fingerprint, require
from research_review import read, digest, save

NUMBER = re.compile(
    r"(?:(?P<relation><=|>=|<|>|≤|≥|\\leq?|\\geq?)|(?<![\w.]))[ \t]*"
    r"(?P<number>[+−-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
    r"(?:[eE][+-]?\d+)?)(?!\w)(?P<percent>\\%)?")
SKIP = re.compile(
    r"\\(?:label|(?:auto|eq|page|[cC])?ref|cite\w*|input|include|includegraphics|"
    r"includepdf|bibliography|addbibresource|url|documentclass|usepackage)"
    r"\*?(?:\[[^\]]*\])*\{[^{}]*\}|\\(?:multicolumn|multirow)\{\d+\}|"
    r"\\(?:cmidrule|cline)(?:\([^)]*\))?\{[\d-]+\}")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv}
RELATIONS = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge,
             "≤": operator.le, "≥": operator.ge, r"\le": operator.le, r"\ge": operator.ge,
             r"\leq": operator.le, r"\geq": operator.ge}


def discover(target, name, raw):
    occurrences = Counter()
    for line, original in enumerate(raw.splitlines(keepends=True), 1):
        text = original.decode("utf-8")
        visible = SKIP.sub(lambda m: " " * len(m[0]), re.split(r"(?<!\\)%", text, 1)[0])
        anchor = hashlib.sha256(original).hexdigest()
        occurrences[anchor] += 1
        for index, match in enumerate(NUMBER.finditer(visible)):
            token = match["number"]
            # TeX -- separates the endpoints of a range.
            if token.startswith("-") and visible[:match.start("number")].endswith("-"):
                token = token[1:]
            identity = [target, name, anchor, occurrences[anchor], index]
            yield digest(identity), dict(source=name, line=line, column=match.start("number")+1,
                wording_sha256=anchor, context=text.strip(), number=token, relation=match["relation"],
                percent=bool(match["percent"]), status="unresolved")


def calculate(expression, values):
    """Restricted arithmetic over named CSV operands. No calls or code evaluation."""
    used = set()
    def visit(node):
        if isinstance(node, ast.Name):
            used.add(node.id)
            return values[node.id]
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(ast.get_source_segment(expression, node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError("Unsupported formula")
    with localcontext() as ctx:
        ctx.prec = 50
        result = visit(ast.parse(expression, mode="eval").body)
        require(used and used == values.keys() and result.is_finite(), "Invalid operands or result")
        return result


def compare(claim, rule, lookup):
    require(set(rule) == {"operands", "formula", "units"} and isinstance(rule["units"], str)
            and rule["units"].strip(), "Declare formula, operands and displayed units")
    require(not claim["percent"] or rule["units"] == "percent", "Expected percent units")
    raw = {key: lookup(source) for key, source in rule["operands"].items()}
    value = calculate(rule["formula"], raw)
    shown = Decimal(claim["number"].replace(",", "").replace("−", "-"))
    if claim["relation"]:
        matched = RELATIONS[claim["relation"]](value, shown)
    elif shown.as_tuple().exponent == 0:
        matched = value == shown
    else:
        with localcontext() as ctx:
            ctx.prec = 60
            matched = value.quantize(shown) == shown
    return dict(status="matched" if matched else "discrepancy", calculated=str(value),
                method="direct" if rule["formula"] in raw else "derived")


def audit(ws, target, token):
    from build_profiles import require_supported, trace_profile
    require_supported(ws.config, target)
    require(re.fullmatch("[0-9a-f]{64}", token), "Invalid trace digest")
    trace = read(ws.record("provenance", f"dependencies/{token}.json"))
    require(digest(trace) == token and trace["target"] == target and
            trace.get("build_profile") == trace_profile(ws, target) and
            trace["configuration"] == ws.config["tex"]["targets"][target], "Stale or wrong trace")
    require(trace.get("entry") in trace["nodes"], "Missing source trace")
    registry = ws.record("validation", "claims/numerical.json")
    spec = read(registry) if registry.exists() else {"version":1, "targets":{}}
    require(spec["version"] == 1, "Expected numerical claim register version 1")
    rules = spec["targets"].get(target, {})
    require(isinstance(rules, dict), "Expected a mapping keyed by candidate ID")
    claims, results, cache = {}, {}, {}
    included = {edge.get("target") for edge in trace.get("edges", [])
                if edge["command"] in {"input","include","import","subimport","subfile",
                                       "inputfrom","subinputfrom","includefrom","subincludefrom"}}
    def locate(name):
        return ws.external(name) if ":" in name else ws.source(name)
    sources, content = {}, {}
    for name, item in trace["nodes"].items():
        if (Path(name).suffix.lower() not in (".tex", ".ltx", ".sty", ".cls")
                and name != trace["entry"] and name not in included):
            continue
        raw = locate(name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == item["sha256"], f"Rebuild changed source: {name}")
        content[name] = raw
        sources[name] = item["sha256"]
        claims.update(discover(target, name, raw))

    def lookup(source):
        require(set(source) == {"path","sha256","key","column"}, "Expected a hash-bound keyed operand")
        name, key = source["path"], source["key"]
        require(isinstance(key, dict) and key and all(isinstance(v,str) and v for v in key.values()),
                "Expected nonempty string row keys")
        path = locate(name)
        if name not in results:
            results[name] = fingerprint(path)
        require(results[name] == source["sha256"], f"Changed evidence: {name}")
        columns = tuple(sorted(key))
        index = name, columns
        if index not in cache:
            table = {}
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                headers = reader.fieldnames
                require(headers and len(headers)==len(set(headers)) and set(columns)<=set(headers),
                        "Missing or duplicate headers")
                for row in reader:
                    rowkey = tuple(row[k] for k in columns)
                    require(None not in row and None not in row.values() and all(rowkey)
                            and rowkey not in table, "Malformed or ambiguous result row")
                    table[rowkey] = row
            require(fingerprint(path)==results[name], "Evidence changed while reading")
            cache[index] = table
        value = Decimal(cache[index][tuple(key[c] for c in columns)][source["column"]])
        require(value.is_finite(), "Nonfinite operand")
        return value

    lineage = {}
    for op, entry in trace.get("lineage", {}).items():
        for path in entry["files"]:
            lineage.setdefault(path, []).append(op)
    for name, node in trace["nodes"].items():
        if node.get("producers"):
            lineage.setdefault(name, []).extend(node["producers"])
    for cid in rules.keys() & claims.keys():
        row = claims[cid]
        rule = rules[cid]
        try:
            if set(rule) == {"nonclaim"}:
                require(isinstance(rule["nonclaim"], str) and rule["nonclaim"].strip(),
                        "Explain nonclaim classification")
                row.update(status="nonclaim", reason=rule["nonclaim"])
            else:
                row.update(compare(row, rule, lookup))
                row["related_operations"] = sorted({op for path in [row["source"]] +
                    [r["path"] for r in rule["operands"].values()] for op in lineage.get(path, [])})
        except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError, SyntaxError,
                csv.Error, OSError, RecursionError) as exc:
            row.update(status="blocked", reason=str(exc))
    stale = sorted(rules.keys() - claims.keys())
    counts = Counter(x["status"] for x in claims.values())
    result = dict(version=1, target=target, trace=token, mappings=rules, evidence=results,
                  candidates=claims, stale=stale, counts=dict(counts), register_sha256=digest(spec),
                  complete=bool(claims) and not stale and set(counts) <= {"matched","nonclaim"})
    from table_reviews import aggregate
    tables = aggregate(trace, content, result)
    from prose_reviews import aggregate as group_prose
    prose = group_prose(content, result, spec.get("prose", {}).get(target, {}))
    if tables["issues"] or prose["issues"]:
        result["complete"] = False
    location = ws.record("validation", f"claims/numerical/{digest(result)}.json")
    save(location, result)
    return dict(path=str(location), table_review=tables, prose_review=prose, sources=sources, complete=result["complete"], counts=result["counts"],
                stale=len(stale), candidates=len(claims))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["scan","check"])
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--previous", help="Earlier numerical audit SHA-256 for table comparison")
    parser.add_argument("--target", required=True)
    parser.add_argument("--trace", required=True)
    args = parser.parse_args()
    try:
        ws = workspace.Workspace.open(args.workspace)
        summary = audit(ws, args.target, args.trace)
        if args.previous:
            from table_reviews import changes
            require(re.fullmatch("[0-9a-f]{64}", args.previous), "Invalid prior audit digest")
            prior = read(ws.record("validation", f"claims/numerical/{args.previous}.json"))
            require(digest(prior) == args.previous and prior["target"] == args.target
                    and "tables" in prior, "Expected a table audit of this target")
            from prose_reviews import changes as prose_changes
            current = read(Path(summary["path"]))
            summary["table_changes"] = changes(prior, current)
            summary["prose_changes"] = (prose_changes(prior, current) if "prose" in prior
                                        else {"unavailable":"Prior audit predates prose grouping"})
        print(json.dumps(summary, indent=2))
        sys.exit(int(args.action == "check" and not summary["complete"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"Numerical audit blocked: {error}")
