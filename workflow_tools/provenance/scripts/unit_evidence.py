"""Extract reviewable source units without executing project code."""

import ast
import builtins
import re


def python_function(text, name):
    """Bind a top-level function and the same-module definitions it references."""
    tree = ast.parse(text)
    definitions = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.FunctionDef) and not stmt.decorator_list:
            defaults = stmt.args.defaults + [v for v in stmt.args.kw_defaults if v is not None]
            if any(not isinstance(v, ast.Constant) for v in defaults):
                return None
            symbol = stmt.name
        elif (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            try:
                ast.literal_eval(stmt.value)
            except (ValueError, TypeError):
                return None
            symbol = stmt.targets[0].id
        elif isinstance(stmt, ast.Import) or (isinstance(stmt, ast.ImportFrom) and stmt.level == 0):
            for alias in stmt.names:
                symbol = alias.asname or alias.name.split(".")[0]
                if symbol in definitions or alias.name == "*":
                    return None
                definitions[symbol] = stmt
            continue
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant):
            continue
        elif isinstance(stmt, ast.If) and ast.unparse(stmt.test) == "__name__ == '__main__'":
            # CLI arguments may select a different dataset.
            definitions["<entry point>"] = stmt
            continue
        else:
            return None
        if symbol in definitions:
            return None
        definitions[symbol] = stmt
    if not isinstance(definitions.get(name), ast.FunctionDef):
        return None
    found = {}
    todo = [name]
    while todo:
        symbol = todo.pop()
        if symbol in found:
            continue
        stmt = definitions[symbol]
        found[symbol] = ast.dump(stmt, include_attributes=False)
        for node in ast.walk(stmt):
            if isinstance(node, (ast.Global, ast.Nonlocal, ast.Lambda, ast.ClassDef)):
                return None
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    callee = node.func.id
                    if callee in {
                        "eval",
                        "exec",
                        "getattr",
                        "globals",
                        "locals",
                        "vars",
                        "__import__",
                        "setattr",
                    }:
                        return None
                    if callee not in definitions and callee not in vars(builtins):
                        return None
                elif not (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr
                    in {
                        "read",
                        "read_text",
                        "read_bytes",
                        "open",
                        "read_csv",
                        "strip",
                        "split",
                        "DictReader",
                        "DictWriter",
                        "writerow",
                        "writerows",
                    }
                ):
                    return None
            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.id in definitions
            ):
                todo.append(node.id)
    if "<entry point>" in definitions:
        found["<entry point>"] = ast.dump(definitions["<entry point>"], include_attributes=False)
    return found


def exhibit_subject(row, publication):
    identity = row["label"] or ", ".join(row["ids"])
    if (
        identity
        and sum(
            r["document"] == row["document"] and (r["label"] or ", ".join(r["ids"])) == identity
            for r in publication
        )
        == 1
    ):
        return row["document"] + " / " + identity
    return row["document"] + " / " + row["site"]


NUMBERING = re.compile(
    r"(?m)^\s*\\renewcommand\{\\the(?:section|table|figure)\}\{[A-Za-z]*\\arabic\{(?:section|table|figure)\}\}\s*$"
)
DYNAMIC = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand|def|edef|gdef|xdef|let|catcode|csname|global|if[a-zA-Z]*|directlua|write|special)\b"
)


def tex_context(text):
    clean = re.sub(r"(?<!\\)%[^\n]*", "", text)
    preamble, marker, body = clean.partition(r"\begin{document}")
    if not marker:
        preamble, body = "", clean
    if DYNAMIC.search(NUMBERING.sub("", body)):
        return None
    return [preamble, NUMBERING.findall(body)]


def tex_fragment(root, row):
    """Isolate a literal float or standalone include; decline ambiguous syntax."""
    source, line = row["site"].rsplit(":", 1)
    text = (root / source).read_text()
    lines = re.sub(r"(?<!\\)%[^\n]*", "", text).splitlines()
    tail = "\n".join(lines[int(line) - 1 :])
    # Definitions, conditionals or external expansion can alter a float outside its
    # literal source range. Leave such documents under explicit file-level review.
    if tex_context(text) is None:
        return None
    start = re.match(r"\s*\\begin\{(table\*?|figure\*?|longtable)\}", tail)
    if start:
        ending = r"\end{" + start[1] + "}"
        end = tail.find(ending, start.end())
        if end < 0 or r"\begin{" + start[1] + "}" in tail[start.end() : end]:
            return None
        return tail[: end + len(ending)].strip()
    include = re.fullmatch(
        r"\s*\\(?:input|include|includegraphics|includepdf)(?:\[[^\]]*\])?\{[^{}\\#$]+\}\s*",
        lines[int(line) - 1],
    )
    return include[0].strip() if include else None
