"""Trace TeX inputs and reconcile one observed build configuration."""
from pathlib import Path
import re

IMPORTS = {"import", "subimport", "inputfrom", "subinputfrom", "includefrom", "subincludefrom"}
INCLUDES = IMPORTS | {"input", "include", "subfile"}
COMMAND = re.compile(r"\\(" + "|".join(sorted(INCLUDES)) +
                     r"|includegraphics|includepdf|bibliography|addbibresource|inputminted|lstinputlisting)\b\*?")
GROUP = re.compile(r"\s*\{([^{}]*)\}")
CONSTANT = re.compile(r"\\(?:newcommand|renewcommand|providecommand)\*?\s*\{(\\\w+)\}\s*\{([^{}#]*)\}")


def clean(text):
    return re.sub(r"(?<!\\)%[^\n]*", "", text).split(r"\end{document}", 1)[0]


def references(text, constants):
    constants.update(CONSTANT.findall(text))
    for match in COMMAND.finditer(text):
        cmd = match[1]
        line = 1 + text.count("\n", 0, match.start())
        pos = match.end()
        pos += re.match(r"(?:\s*\[[^\]]*\])*", text[pos:]).end()
        args = []
        count = 2 if cmd in IMPORTS or cmd == "inputminted" else 1
        for _ in range(count):
            arg = GROUP.match(text, pos)
            if not arg:
                break
            args.append(re.sub(r"\\\w+", lambda m: constants.get(m[0], m[0]), arg[1].strip()))
            pos = arg.end()
        if not args and cmd == "input":
            simple = re.match(r"\s*([\w./-]+)", text[pos:])
            if simple:
                args.append(simple[1])
        if len(args) != count or not args[-1] or re.search(r"[#\\{}$]", "".join(args)):
            yield cmd, line, None, None
            continue
        for value in (args[-1].split(",") if cmd == "bibliography" else [args[-1]]):
            yield cmd, line, args[0] if cmd in IMPORTS else "", value.strip()


def trace(ws, source, build=None, pdf=None, *, cwd=None, mirror=None):
    from operations import fingerprint, inventory
    from research_review import read
    root = ws.research
    cwd = cwd or source.parent
    edges, problems, visited, constants = [], [], set(), {}
    observed, static, environment, generated = set(), {source}, set(), set()

    def original(path):
        if mirror is not None and path.is_relative_to(mirror):
            return root / path.relative_to(mirror)
        return path

    def identify(p):
        if p.is_relative_to(root):
            return str(p.relative_to(root))
        for alias, (directory, _) in ws.mounts.items():
            if p.is_relative_to(directory):
                return alias + ":" + str(p.relative_to(directory))
        return None

    def walk(path, directory, stack):
        if path in stack:
            problems.append("Circular inclusion: " + " -> ".join(map(str, (*stack, path))))
            return
        if (path, directory) in visited:
            return
        visited.add((path, directory))
        for cmd, line, prefix, value in references(clean(path.read_text(errors="replace")), constants):
            edge = dict(source=identify(path), line=line, command=cmd)
            edges.append(edge)
            if value is None:
                edge["issue"] = "dynamic"
                continue
            base = directory / prefix
            file = base / value
            variants = [file]
            if not file.suffix:
                suffixes = ([".tex"] if cmd in INCLUDES else
                            [".bib"] if cmd in ("bibliography", "addbibresource") else
                            [".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg"])
                variants += [file.with_suffix(ext) for ext in suffixes]
            candidates = [p.resolve() for p in variants if identify(p.resolve()) and p.is_file()]
            if len(candidates) != 1:
                edge.update(request=value, issue="ambiguous" if candidates else "missing or external")
                continue
            child = candidates[0]
            edge["target"] = identify(child)
            static.add(child)
            if cmd in INCLUDES:
                walk(child, base if cmd in IMPORTS else directory, (*stack, path))

    walk(source, cwd, ())
    recorder = database = None
    if build:
        fls = build / source.with_suffix(".fls").name
        if fls.is_file():
            recorder = fingerprint(fls)
            directory = cwd
            for row in fls.read_text(errors="replace").splitlines():
                kind, _, name = row.partition(" ")
                if kind == "PWD":
                    directory = original(Path(name))
                if kind != "INPUT" or not name:
                    continue
                file = original((directory / name).resolve())
                if file.is_relative_to(build):
                    generated.add(str(file.relative_to(build)))
                elif identify(file) and file.is_file():
                    observed.add(file)
                elif file.is_relative_to(ws.root):
                    problems.append("Unexpected workspace input: " + str(file))
                elif any(file.is_relative_to(Path(prefix)) for prefix in
                         ("/usr/local/texlive", "/usr/share/texlive", "/usr/share/texmf",
                          "/var/lib/texmf", "/Library/TeX", "/System/Library/Fonts", "/usr/share/fonts")):
                    environment.add(str(file))
                else:
                    problems.append("Unregistered recorder input: " + str(file))
            # BibTeX runs separately. Only accept files recorded as dependencies of a bibliography rule.
            fdb = build / source.with_suffix(".fdb_latexmk").name
            if fdb.is_file():
                database = fingerprint(fdb)
                bibliography = False
                for row in fdb.read_text(errors="replace").splitlines():
                    if row.startswith("["):
                        bibliography = row.startswith(('["bibtex ', '["biber '))
                    match = re.match(r'^\s+"([^"]+\.bib)"', row)
                    if bibliography and match:
                        file = original((cwd / match[1]).resolve())
                        choices = [file] if file.is_file() else [
                            p for p in static if p.name == file.name and p.suffix == ".bib"]
                        if len(choices) == 1 and identify(choices[0]):
                            observed.add(choices[0])
                        else:
                            problems.append("Ambiguous bibliography path: " + match[1])
            for file in sorted(observed - static):
                if file.suffix.lower() in (".tex", ".sty", ".cls"):
                    walk(file, cwd, ())
        else:
            problems.append("Missing TeX recorder output")
    else:
        problems.append("Static inspection only")
    for edge in edges:
        if "issue" in edge:
            problems.append(f'{edge["source"]}:{edge["line"]} {edge["command"]}: {edge["issue"]}')
    register = ws.record("inventory", "operations/register.json")
    spec = read(register) if register.exists() else dict(version=2, outputs=[], final_outputs=[],
                                                        units={}, operations={}, other={})
    audit = inventory(ws, spec)
    lineage = {}
    def upstream(op):
        if op in lineage:
            return
        entry = spec["operations"][op]
        units = {u for k, ids in entry["components"].items() if k != "input" for u in ids}
        paths = {p for u in units for p in spec["units"][u]} | set(entry["components"].get("input", []))
        lineage[op] = dict(parents=entry["depends_on"], units=sorted(units),
                           files={p:audit["sha256"].get(p) for p in paths})
        if any(not h for h in lineage[op]["files"].values()):
            problems.append("Missing upstream evidence: " + op)
        for parent in entry["depends_on"]:
            upstream(parent)
    # Include producer units even when a helper is absent from the TeX recorder.
    from build_profiles import output_keys
    for target, name in output_keys(ws.config).items():
        if ws.config["tex"]["targets"][target]["source"] == identify(source):
            for producer in audit["producers"].get(name, []):
                upstream(producer)
    nodes = {}
    for path in sorted(static | observed):
        name = identify(path)
        role = audit["roles"].get(name, {}).get("role", "external")
        producers = audit["producers"].get(name, [])
        owners = audit["owners"].get(name, [])
        state = ("both" if path in static and path in observed else
                 "observed-only" if path in observed else "static-only")
        if state != "both":
            problems.append(f"{name}: {state}")
        if role in ("unresolved", "external", "input", "retirement-candidate") or (
                role == "output" and len(producers) != 1) or (role == "code" and not owners):
            problems.append(f"{name}: check origin ({role})")
        consumers = sorted(k for k, v in spec["operations"].items()
                           if name in v["components"].get("input", []))
        for op in producers + owners + consumers:
            upstream(op)
        nodes[name] = dict(consumers=consumers, role=role, sha256=fingerprint(path), discovery=state,
                           producers=producers, owners=owners)
    return dict(entry=identify(source), nodes=nodes, edges=edges, recorder_sha256=recorder,
                database_sha256=database, lineage=lineage,
                register_sha256=fingerprint(register) if register.exists() else None,
                pdf_sha256=fingerprint(pdf) if pdf and pdf.is_file() else None,
                environment=sorted(environment), build_inputs=sorted(generated),
                unresolved=sorted(set(problems)))


def record(ws, target, source, build=None, pdf=None, status=None, *, mirror=None, rendering=None):
    from research_review import save, digest
    try:
        from build_profiles import trace_profile
        profile = trace_profile(ws, target)
        result = trace(ws, source, build, pdf, cwd=Path(profile["cwd"]) if profile else None,
                       mirror=mirror)
        if profile:
            result["build_profile"] = profile
    except (ValueError, TypeError, KeyError, OSError, RecursionError) as error:
        result = dict(nodes={}, unresolved=[f"Trace failed: {error}"])
    if rendering:
        result["rendering"] = rendering
    result.update(target=target, status=status, configuration=ws.config["tex"]["targets"][target])
    token = digest(result)
    path = ws.record("provenance", f"dependencies/{token}.json")
    save(path, result)
    print(f"{target}: {len(result['nodes'])} dependencies, {len(result['unresolved'])} open findings: {path}")
    return token


def verify(ws, token, target, pdf_hash):
    from build_profiles import require_supported, trace_profile
    require_supported(ws.config, target)
    from research_review import read, digest
    from operations import fingerprint
    if not re.fullmatch("[0-9a-f]{64}", token):
        return ["Missing or invalid trace identifier"]
    data = read(ws.record("provenance", f"dependencies/{token}.json"))
    if (digest(data) != token or data["target"] != target or data["status"] != 0
            or data.get("build_profile") != trace_profile(ws, target)
            or data["configuration"] != ws.config["tex"]["targets"][target]
            or data.get("pdf_sha256") != pdf_hash or not data.get("recorder_sha256")):
        return ["Build trace missing, changed or incomplete"]
    issues = data["unresolved"].copy()
    register = ws.record("inventory", "operations/register.json")
    if (fingerprint(register) if register.exists() else None) != data["register_sha256"]:
        issues.append("Operation register changed")
    for op, entry in data["lineage"].items():
        for name, expected in entry["files"].items():
            path = ws.external(name) if ":" in name else ws.source(name)
            if not path.is_file() or fingerprint(path) != expected:
                issues.append(f"Changed upstream evidence for {op}: {name}")
    for name, item in data["nodes"].items():
        path = ws.external(name) if ":" in name else ws.source(name)
        if not path.is_file() or fingerprint(path) != item["sha256"]:
            issues.append("Changed dependency: " + name)
    return issues
