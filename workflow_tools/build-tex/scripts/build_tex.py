"""Build registered TeX targets from the workspace root. See WORKFLOW.md."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workspace import Workspace
import tex_dependencies


UNRESOLVED = re.compile(
    r"(?:citation|reference).*?undefined|undefined (?:citations?|references?)"
    r"|entry could not be found|didn't find a database entry|unresolved (?:citation|reference)",
    re.IGNORECASE,
)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def target_paths(root, profile, *, inventory=False):
    config = json.loads(profile, object_pairs_hook=unique_fields)
    if not isinstance(config, dict) or type(config.get("schema_version")) is not int or config["schema_version"] != 2:
        raise ValueError("Expected workspace schema 2, migrate first")
    tex = config.get("tex")
    if not isinstance(tex, dict) or not isinstance(tex.get("targets"), dict):
        raise ValueError("tex.targets must be an object")
    from build_profiles import resolve
    return {name:(Path(item["source"]), Path(item["pdf"]))
            for name,item in resolve(root,config,inventory=inventory).items()}


def registry(root):
    ws = Workspace.open(root.parent, repo=root)
    targets = target_paths(root, json.dumps(ws.config))
    for name, (source, pdf) in targets.items():
        if not source.is_file() or pdf.is_dir():
            raise ValueError(f"Missing source or invalid PDF destination for {name}")
    return targets


LATEXMK = {"pdflatex":"-pdf", "xelatex":"-xelatex", "lualatex":"-lualatex"}


def script_copy(repo, mirror):
    # Prevent ordinary relative writes from touching existing research products.
    # This is not a sandbox for untrusted code.
    def skip(folder, files):
        return [n for n in files if n == ".git" or (Path(folder)/n).is_symlink()]
    shutil.copytree(repo, mirror, ignore=skip)


def check_recorder(recorder, cwd, entry, repo, mirror):
    """Reject a script that compiled a different document or edited its TeX inputs."""
    from operations import fingerprint
    observed = set()
    for line in recorder.read_text(errors="replace").splitlines():
        kind, _, value = line.partition(" ")
        if kind == "PWD":
            cwd = Path(value)
        elif kind == "INPUT":
            path = (cwd/value).resolve()
            if path.is_relative_to(repo.parent / "test_space"):
                raise ValueError(f"Temporary test_space input in production build: {path}")
            if path in observed:
                continue
            observed.add(path)
            if mirror and path.is_relative_to(mirror):
                original = repo/path.relative_to(mirror)
                if not original.is_file() or fingerprint(original) != fingerprint(path):
                    raise ValueError(f"Script changed or generated a research input: {path}")
    if entry.resolve() not in observed:
        raise ValueError(f"Recorder does not include the registered source: {entry}")


def compile_target(name, source, output, item, repo, mirror, peers):
    output.mkdir(parents=True)
    cwd = Path(item["cwd"])
    driver = item["driver"]
    transcript = output / "build-transcript.txt"
    print(f"{name}: {transcript}", flush=True)
    env = os.environ.copy()
    # LuaTeX needs a writable font cache even in a read-only home directory.
    env["TEXMFCACHE"] = str(output)
    if item["related"]:
        exchange = output/"peers"
        exchange.mkdir()
        for stem, content in peers.items():
            (exchange/(stem+".aux")).write_bytes(content)
        env["TEXINPUTS"] = str(exchange) + os.pathsep + env.get("TEXINPUTS", "")
    if item["bibliography"]:
        dirs = [str((repo/file).parent) for file in item["bibliography"]]
        env["BIBINPUTS"] = os.pathsep.join([*dirs, env.get("BIBINPUTS","")])
    if "script" in driver:
        script_copy(repo, mirror)
        cwd = mirror / cwd.relative_to(repo)
        entry = mirror / source.relative_to(repo)
        command = [str(mirror / driver["script"]), *driver.get("args", [])]
        env.update(TEX_SOURCE=str(entry), TEX_OUTPUT_DIR=str(output), TEX_TARGET=name)
    else:
        engine = driver["engine"]
        flags = ["-recorder", "-interaction=nonstopmode", "-halt-on-error"]
        entry = "./" + os.path.relpath(source, cwd)
        if engine in LATEXMK:
            command = ["latexmk", "-norc", LATEXMK[engine], *flags, f"-outdir={output}", entry]
        else:
            command = [engine, *flags, f"-output-directory={output}", entry]
    with transcript.open("w") as stream:
        result = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=stream, stderr=subprocess.STDOUT)
    pdf = output / source.with_suffix(".pdf").name
    log = output / source.with_suffix(".log").name
    recorder = output / source.with_suffix(".fls").name
    for path in (output, pdf, log, recorder, output/source.with_suffix(".fdb_latexmk").name):
        if path.is_symlink() or (path.is_file() and path.stat().st_nlink != 1):
            raise ValueError(f"{name}: linked build artifact {path}")
    if result.returncode or not all(p.is_file() for p in (pdf, log, recorder)):
        print(f"{name}: driver exit {result.returncode}, require fresh PDF, log and recorder. See {transcript}",
              file=sys.stderr)
        return 2, pdf
    print(f"{name}: intermediate PDF {pdf}")
    check_recorder(recorder, cwd, Path(cwd)/entry, repo, mirror)
    validate = subprocess.run(["pdfinfo", pdf], stdout=subprocess.DEVNULL)
    if validate.returncode:
        print(f"{name}: unreadable PDF")
        return 2, pdf
    warnings = [line.strip() for line in log.read_text(errors="replace").splitlines()
                if UNRESOLVED.search(line)]
    if warnings:
        print(f"{name}: WARNING: " + "\n".join(dict.fromkeys(warnings)))
        return 1, pdf
    print(f"{name}: compiled and validated")
    return 0, pdf


@contextmanager
def publish(candidates):
    # Prepare every copy before replacing the first destination.
    with ExitStack() as cleanup:
        replacements = []
        for candidate, destination in candidates:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
                temporary = Path(stream.name)
                cleanup.callback(temporary.unlink, missing_ok=True)
                with candidate.open("rb") as source:
                    shutil.copyfileobj(source, stream)
            shutil.copymode(candidate, temporary)
            replacements.append((temporary, destination))
        with ExitStack() as rollback:
            for temporary, destination in replacements:
                if destination.is_symlink():
                    raise ValueError(f"Linked destination {destination}")
                if destination.exists():
                    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
                        backup = Path(stream.name)
                    cleanup.callback(backup.unlink, missing_ok=True)
                    shutil.copy2(destination, backup)
                    restore = (os.replace, backup, destination)
                else:
                    restore = (destination.unlink,)
                os.replace(temporary, destination)
                rollback.callback(*restore)
            yield
            rollback.pop_all()
        for _, destination in replacements:
            print(f"Published {destination}", file=sys.stderr)


def render(pdf, folder):
    folder.mkdir()
    info = subprocess.check_output(["pdfinfo", pdf], text=True)
    pages = re.search(r"^Pages:\s+(\d+)", info, re.M)
    if not pages or not int(pages[1]):
        raise ValueError(f"No pages in {pdf}")
    subprocess.run(["pdftoppm", "-scale-to", "480", "-png", pdf, folder/"page"], check=True)
    images = sorted(folder.glob("page-*.png"), key=lambda f:int(f.stem.split("-")[-1]))
    if len(images) != int(pages[1]) or any(not f.stat().st_size for f in images):
        raise ValueError(f"Incomplete rendering of {pdf}")
    return [hashlib.sha256(f.read_bytes()).hexdigest() for f in images]


def compare(pdf, destination):
    from itertools import zip_longest
    pages = render(pdf, pdf.parent/"preview")
    result = dict(directory=str(pdf.parent/"preview"), pages=pages, changed=None)
    if destination.exists():
        try:
            prior = render(destination, pdf.parent/"previous")
        except (ValueError, subprocess.CalledProcessError):
            result["warning"] = "Previous PDF unreadable"
        else:
            result["changed"] = [i for i,(a,b) in enumerate(zip_longest(prior,pages),1) if a!=b]
    print(f"{pdf.name}: {len(pages)} rendered pages, changed pages {result['changed']}")
    return result


def coordinate(ws, items, targets, traces):
    grouped = any(item["related"] for item in items.values())
    runs = {root:Path(tempfile.mkdtemp(prefix="run-", dir=root))
            for root in {item["build_root"] for item in items.values()}}
    previous = {}
    for turn in range(1, 6):
        status, current, candidates = 0, {}, []
        with ExitStack() as stack:
            records = {}
            for name,item in items.items():
                source, destination = targets[name]
                run = runs[item["build_root"]]
                output = run/f"pass-{turn}"/name if grouped else run/name
                mirror = None
                if "script" in item["driver"]:
                    mirror = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=run))) / "research"
                peers = {}
                stems = {source.stem}
                for peer in item["related"]:
                    stem = targets[peer][0].stem
                    if stem in stems:
                        raise ValueError(f"Ambiguous auxiliary file {stem}.aux")
                    stems.add(stem)
                    if peer in previous:
                        peers[stem] = previous[peer]
                try:
                    code, pdf = compile_target(name, source, output, item, ws.research, mirror, peers)
                    if grouped and code != 2:
                        aux = pdf.with_suffix(".aux")
                        if aux.is_symlink():
                            raise ValueError("Linked auxiliary file")
                        current[name] = aux.read_bytes()
                    candidates.append((pdf, destination))
                except (OSError, ValueError) as error:
                    print(f"{name}: {error}", file=sys.stderr)
                    code, pdf = 2, None
                records[name] = (source, output, pdf, mirror, code)
                status = max(status, code)
            if grouped and status != 2 and current != previous:
                if turn < 5:
                    previous = current
                    continue
                print("Related auxiliary files did not converge in five passes", file=sys.stderr)
                status = 2
            for name,(source, output, pdf, mirror, code) in records.items():
                rendering = compare(pdf, targets[name][1]) if not status else None
                traces[name] = tex_dependencies.record(ws, name, source, output if code != 2 else None,
                    pdf if code != 2 else None, max(status,code), mirror=mirror, rendering=rendering)
            return status, candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets", nargs="*")
    parser.add_argument("--all", action="store_true")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--trace-only", action="store_true")
    action.add_argument("--plan", action="store_true", help="Print resolved profiles without building")
    parser.add_argument("--mode", choices=("draft", "work-in-progress", "working-paper"), default="draft")
    args = parser.parse_args()
    if args.all == bool(args.targets):
        parser.error("select one or more target IDs, or --all")
    root = Path.cwd() / "research"
    targets = registry(root.resolve())
    selected = list(targets) if args.all else args.targets
    if not selected or set(selected) - targets.keys() or len(set(selected)) != len(selected):
        raise ValueError(f"Select distinct registered targets. Available: {', '.join(targets)}")
    ws = Workspace.open(root.parent)
    from build_profiles import plan, require_supported, output_keys
    from file_roles import source_pdfs
    keys = output_keys(ws.config)
    protected = source_pdfs(ws)
    request = plan(ws.research, ws.config, selected)
    if args.plan:
        if protected:
            request["comparison_only"] = [n for n in request["targets"] if keys[n] in protected]
            del request["sha256"]
            request["sha256"] = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        print(json.dumps(request, indent=2))
        return 0
    selected = list(request["targets"])
    for name in selected:
        require_supported(ws.config, name)
    traces = {}
    if args.trace_only:
        for name in selected:
            tex_dependencies.record(ws, name, targets[name][0])
        return 0
    build = Path.cwd() / "tex-build"
    if build.is_symlink() or not build.is_dir():
        raise ValueError("Expected the installed tex-build/ workspace directory")
    with (build / ".build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        status, candidates = coordinate(ws, request["targets"], targets, traces)
        if not status:
            current = Workspace.open(root.parent)
            if plan(current.research, current.config, request["requested"]) != request:
                raise ValueError("Build configuration or declared input changed during compilation")
            from verification import report_for
            if source_pdfs(current) != protected:
                raise ValueError("Source PDF roles changed during compilation")
            publishable = []
            paths = []
            for name, pair in zip(selected, candidates):
                if keys[name] in protected:
                    print(f"{name}: preserved source PDF, private comparison only: {pair[0]}")
                else:
                    publishable.append(pair)
                    paths.append(keys[name])
            if paths:
                with publish(publishable):
                    report_for(current, args.mode, paths, traces)
        else:
            print("Publication withheld for this selection. See build transcripts.")
        return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Build error: {error}", file=sys.stderr)
        sys.exit(2)
