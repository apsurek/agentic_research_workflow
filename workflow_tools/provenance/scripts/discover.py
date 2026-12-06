"""Read-only discovery of data reads and TeX exhibits, independent of any register."""

import ast
import json
import re
from pathlib import Path

DATA = {
    ".csv",
    ".tsv",
    ".dta",
    ".xlsx",
    ".xls",
    ".json",
    ".parquet",
    ".feather",
    ".zip",
    ".rds",
    ".rdata",
    ".sav",
    ".shp",
    ".gpkg",
    ".geojson",
}
CODE = {".py", ".r", ".rmd", ".qmd", ".do", ".ipynb", ".sh"}
READERS = {
    "open",
    "read_csv",
    "read_excel",
    "read_stata",
    "read_parquet",
    "read_json",
    "read_feather",
    "read_table",
    "loadtxt",
    "genfromtxt",
    "read_text",
    "read_bytes",
}
TEX = re.compile(
    r"\\(input|include|includegraphics|includepdf|begin|end|label)\*?(?:\s*\[[^\]]*\])?\s*\{([^{}]*)\}"
)
FLOATS = {"table", "table*", "figure", "figure*", "longtable", "sidewaystable", "sidewaysfigure"}


def portable(path, root):
    return path.relative_to(root).as_posix()


def literal(expr):
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Name)
        and expr.func.id == "Path"
        and len(expr.args) == 1
    ):
        return literal(expr.args[0])
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
        left, right = literal(expr.left), literal(expr.right)
        if left is not None and right is not None:
            return str(Path(left) / right)
    return None


def literal_paths(tree):
    """Resolve simple, unique literal bindings inside their lexical block."""
    resolved = {}
    blocks = [
        tree,
        *(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))),
    ]
    for block in blocks:
        bindings = {}
        writes = {}
        for node in ast.walk(block):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                writes[node.id] = writes.get(node.id, 0) + 1

        def value(expr):
            if isinstance(expr, ast.Name):
                return bindings.get(expr.id)
            if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div):
                left, right = value(expr.left), value(expr.right)
                if left is not None and right is not None:
                    return str(Path(left) / right)
            return literal(expr)

        for stmt in block.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for node in ast.walk(stmt):
                if isinstance(node, ast.expr):
                    known = value(node)
                    if known is not None:
                        resolved[id(node)] = known
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
            ):
                name = stmt.targets[0].id
                if writes[name] == 1:
                    bindings[name] = value(stmt.value)
    return resolved


def reads(text, suffix):
    if suffix == ".ipynb":
        for cell in json.loads(text)["cells"]:
            if cell.get("cell_type") == "code":
                yield from reads("".join(cell["source"]), ".py")
        return
    if suffix == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            yield 1, None
            return
        paths = literal_paths(tree)
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call):
                continue
            fn = call.func
            name = getattr(fn, "attr", getattr(fn, "id", ""))
            if name not in READERS:
                continue
            arg = (
                call.args[0]
                if call.args
                else next(
                    (
                        k.value
                        for k in call.keywords
                        if k.arg in {"file", "filepath_or_buffer", "path", "io"}
                    ),
                    None,
                )
            )
            if name == "open":
                method = isinstance(fn, ast.Attribute) and not (
                    isinstance(fn.value, ast.Name)
                    and fn.value.id in {"io", "builtins", "gzip", "bz2", "lzma"}
                )
                pos = 0 if method else 1
                mode = (
                    call.args[pos]
                    if len(call.args) > pos
                    else next((k.value for k in call.keywords if k.arg == "mode"), None)
                )
                if mode and literal(mode) in {"w", "wb", "wt", "a", "ab", "at", "x", "xb", "xt"}:
                    continue
                if method:
                    arg = fn.value
            if name in {"read_text", "read_bytes"} and isinstance(fn, ast.Attribute):
                arg = fn.value
            yield call.lineno, paths.get(id(arg), literal(arg))
    else:
        pattern = (
            r"^\s*(?:use|import\s+(?:delimited|excel)|merge\s+.*?\busing)\s+(.+)"
            if suffix == ".do"
            else r"\b(?:read[._](?:csv|dta|excel|parquet|table)|readRDS|fread)\s*\(\s*(.+)"
        )
        for line, s in enumerate(text.splitlines(), 1):
            if s.lstrip().startswith(("#", "//", "*")):
                continue
            for match in re.finditer(pattern, s, re.I):
                token = re.match(r"""["']([^"']+)["']""", match[1])
                value = token[1] if token and not re.search(r"[`$]", token[1]) else None
                if value is None and suffix in {".r", ".rmd", ".qmd"}:
                    joined = re.match(
                        r"""file\.path\(\s*((?:["'][^"'\\]*["']\s*,\s*)*["'][^"'\\]*["'])\s*\)\s*[,)]""",
                        match[1],
                    )
                    if joined:
                        pieces = re.findall(r"""["']([^"'\\]*)["']""", joined[1])
                        value = str(Path(*pieces))
                yield line, value


def referenced_scripts(root, scripts, seeds):
    """Follow literal local script references and Python imports from active entry points."""
    from collections import defaultdict

    names = defaultdict(set)
    for path in scripts:
        names[Path(path).stem].add(path)
    visited = set()
    pending = list(seeds)
    while pending:
        path = pending.pop()
        if path in visited or path not in scripts:
            continue
        visited.add(path)
        file = root / path
        text = file.read_text()
        refs = set()
        if file.suffix.lower() == ".py":
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    refs.update(alias.name.split(".")[-1] for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    refs.add((node.module or "").split(".")[-1])
                    refs.update(alias.name for alias in node.names)
        # Conservative for R source(), Stata do, notebook launchers and shell calls.
        for name in re.findall(r"""["']([^"'\n]+\.(?:py|[rR]|do|sh|ipynb))["']""", text):
            refs.add(Path(name).stem)
        for name in refs:
            pending.extend(names[name] - visited)
    return visited


def mask_definitions(text):
    """Macro declarations are review evidence, not executed TeX includes."""
    pattern = re.compile(
        r"\\(?:(?:newcommand|renewcommand|providecommand)\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)(?:\s*\[[^\]]*\])*|(?:def|gdef|edef|xdef)\s*\\[A-Za-z@]+[^{}]*)\s*\{"
    )
    pos = 0
    chunks = []
    while match := pattern.search(text, pos):
        chunks.append(text[pos : match.start()])
        depth = 1
        end = match.end()
        while end < len(text) and depth:
            char = text[end]
            if char == "\\":
                end += 2
                continue
            depth += int(char == "{") - int(char == "}")
            end += 1
        chunks.append(re.sub(r"[^\n]", " ", text[match.start() : end]))
        pos = end
    return "".join(chunks) + text[pos:]


def manuscript(root, source, output_files, visited=None):
    """Walk literal includes in the main document's working directory. Preserve occurrences."""
    issues, exhibits = [], []
    main = root / source

    def walk(file, ancestors, enclosing=None):
        if file in ancestors or not file.is_file():
            issues.append(f"Missing or recursive TeX input: {file}")
            return
        if not file.is_relative_to(root):
            issues.append(f"External TeX input requires review: {file}")
            return
        if visited is not None:
            visited.add(portable(file, root))
        text = re.sub(r"(?<!\\)%[^\n]*", "", file.read_text())
        text = mask_definitions(text)
        current = enclosing
        for match in TEX.finditer(text):
            cmd, arg = match.groups()
            line = text.count("\n", 0, match.start()) + 1
            site = f"{portable(file, root)}:{line}"
            if cmd == "begin" and arg in FLOATS:
                current = dict(site=site, label="", files=[])
            elif cmd == "label" and current is not None:
                current["label"] = arg
            elif cmd == "end" and arg in FLOATS and current is not None:
                if not current["files"]:
                    current["files"].append(portable(file, root))
                exhibits.append(current)
                current = None
            elif cmd in {"input", "include", "includegraphics", "includepdf"}:
                if re.search(r"[\\#$]", arg):
                    issues.append(f"{site}: resolve {cmd} {{{arg}}}")
                    continue
                path = (main.parent / arg).resolve()
                suffixes = (
                    [".tex"] if cmd in {"input", "include"} else [".pdf", ".png", ".jpg", ".svg"]
                )
                if not path.suffix:
                    path = next(
                        (path.with_suffix(s) for s in suffixes if path.with_suffix(s).is_file()),
                        path.with_suffix(suffixes[0]),
                    )
                if not path.is_relative_to(root):
                    issues.append(f"{site}: inspect external include {arg}")
                    continue
                rel = portable(path, root)
                if not path.is_file():
                    issues.append(f"{site}: missing {rel}")
                if (
                    cmd in {"input", "include"}
                    and path.is_file()
                    and any(
                        m[1] in {"input", "include", "includegraphics", "includepdf"}
                        for m in TEX.finditer(
                            mask_definitions(re.sub(r"(?<!\\)%[^\n]*", "", path.read_text()))
                        )
                    )
                ):
                    walk(path, ancestors | {file}, current)
                elif current is not None:
                    current["files"].append(rel)
                elif (
                    rel in output_files
                    or cmd in {"includegraphics", "includepdf"}
                    or (
                        path.is_file()
                        and path.suffix == ".tex"
                        and re.search(r"\\begin\{(?:tabular|tabularx)\}", path.read_text())
                        and not re.search(
                            r"\\(?:begin\{(?:table|figure)|(?:sub)*section\b)", path.read_text()
                        )
                    )
                ):
                    exhibits.append(dict(site=site, label="", files=[rel]))
                else:
                    walk(path, ancestors | {file})
        if current is not None and current is not enclosing:
            issues.append(f"{current['site']}: unresolved float end")

    walk(main.resolve(), set())
    return exhibits, issues
