"""Build registered TeX targets from the workspace root. See WORKFLOW.md."""
import argparse
from contextlib import ExitStack
import fcntl
import json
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


def compile_target(name, source, output):
    output.mkdir(parents=True)
    transcript = output / "build-transcript.txt"
    print(f"{name}: {transcript}", flush=True)
    with transcript.open("w") as stream:
        result = subprocess.run(
            ["latexmk", "-norc", "-pdf", "-recorder", "-interaction=nonstopmode", "-halt-on-error",
             f"-outdir={output}", "./" + source.name],
            cwd=source.parent, stdout=stream, stderr=subprocess.STDOUT,
        )
    pdf = output / source.with_suffix(".pdf").name
    log = output / source.with_suffix(".log").name
    if pdf.is_file():
        print(f"{name}: intermediate PDF {pdf}")
    if result.returncode or not log.is_file() or not pdf.is_file():
        print(f"{name}: compilation failed; any intermediate PDF may be incomplete.")
        return 2, pdf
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
        for temporary, destination in replacements:
            os.replace(temporary, destination)
            print(f"Published {destination}", flush=True)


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
    import tex_dependencies
    ws = Workspace.open(root.parent)
    from build_profiles import plan, require_supported
    if args.plan:
        print(json.dumps(plan(ws.research, ws.config, selected), indent=2))
        return 0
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
        run = Path(tempfile.mkdtemp(prefix="run-", dir=build))
        status = 0
        candidates = []
        for name in selected:
            source, destination = targets[name]
            try:
                code, pdf = compile_target(name, source, run / name)
                candidates.append((pdf, destination))
            except OSError as error:
                print(f"{name}: {error}", file=sys.stderr)
                code = 2
            traces[name] = tex_dependencies.record(ws, name, source, run / name,
                                                    pdf if code != 2 else None, code)
            status = max(status, code)
        if status == 0:
            publish(candidates)
            from verification import report_for
            report_for(Workspace.open(root.parent), args.mode,
                       [str(dest.relative_to(root)) for _, dest in candidates], traces)
        else:
            print(f"Publication withheld for this selection. Build files: {run}")
        return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        print(f"Build error: {error}", file=sys.stderr)
        sys.exit(2)
