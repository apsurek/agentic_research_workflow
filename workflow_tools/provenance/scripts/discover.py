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
                method = (
                    isinstance(fn, ast.Attribute)
                    and isinstance(fn.value, ast.Call)
                    and literal(fn.value) is not None
                )
                pos = 0 if method else 1
                mode = (
                    call.args[pos]
                    if len(call.args) > pos
                    else next((k.value for k in call.keywords if k.arg == "mode"), None)
                )
                if mode and literal(mode) and any(c in literal(mode) for c in "wax"):
                    continue
                if method:
                    arg = fn.value
            if name in {"read_text", "read_bytes"} and isinstance(fn, ast.Attribute):
                arg = fn.value
            yield call.lineno, literal(arg)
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
                yield line, value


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

    def walk(file, ancestors):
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
        current = None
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
                suffixes = [".tex"] if cmd in {"input", "include"} else [".pdf", ".png", ".jpg", ".svg"]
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
                if current is not None:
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
        if current is not None:
            issues.append(f"{current['site']}: unresolved float end")

    walk(main.resolve(), set())
    return exhibits, issues
