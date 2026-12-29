"""Fingerprint declared dependencies without importing project packages."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import sysconfig

import workspace
from operations import fingerprint, require
from research_review import digest, read, save
from scientific_records import Records

SETTINGS = ("LANG", "LC_ALL", "LC_NUMERIC", "TZ", "PYTHONHASHSEED", "OMP_NUM_THREADS",
            "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
            "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
NATIVE = re.compile(r"\.(?:so(?:\.\d+)*|dylib|dll|pyd)$", re.I)
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
          RuntimeError, subprocess.SubprocessError, metadata.PackageNotFoundError)

R_PROBE = r"""
cat("runtime", R.version.string, normalizePath(R.home()), sep="\t"); cat("\n")
for (dll in getLoadedDLLs()) {
 p <- dll[["path"]]
 if (file.exists(p)) cat("native",normalizePath(p),sep="\t",fill=FALSE) else next
 cat("\n")
}
a <- installed.packages(noCache=TRUE,fields=NULL)
for (i in which(!duplicated(a[,"Package"]))) {
 cat("package",a[i,"Package"],a[i,"Version"],file.path(a[i,"LibPath"],a[i,"Package"]),sep="\t")
 cat("\n")
}
"""


def package_files(paths):
    entries, native = {}, {}
    for name, path in paths:
        if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
            continue
        require(path.is_file(), f"Missing package file {name}")
        entries[name] = fingerprint(path)
        if NATIVE.search(name):
            native[name] = entries[name]
    require(entries, "No installed package files to hash")
    return dict(files=len(entries), sha256=digest(entries), native=native)


def python_probe(names, inventory):
    packages, versions = {}, {}
    if inventory:
        versions = {d.metadata["Name"]:d.version for d in metadata.distributions()
                    if d.metadata["Name"]}
    for name in names:
        dist = metadata.distribution(name)
        require(dist.files, f"No file inventory for {name}")
        paths = ((str(f), Path(dist.locate_file(f))) for f in dist.files
                 if not f.is_absolute() and ".." not in f.parts)
        packages[name] = dict(version=dist.version, **package_files(paths))
    prefix = Path(sys.base_prefix)
    lib = Path(sysconfig.get_config_var("LIBDIR") or prefix)
    native = [lib / sysconfig.get_config_var("LDLIBRARY")] if sysconfig.get_config_var("LDLIBRARY") else []
    # On macOS the configured build library may be a static archive.
    native += [lib / f"libpython{sys.version_info.major}.{sys.version_info.minor}.dylib"]
    import _hashlib
    if getattr(_hashlib, "__file__", None):
        native.append(Path(_hashlib.__file__))
    return sys.version, prefix, [p for p in native if p.is_file() and NATIVE.search(p.name)], packages, versions


def r_probe(exe, names, inventory):
    out = subprocess.run([exe, "--vanilla", "-e", R_PROBE], cwd="/", capture_output=True,
                         check=True, timeout=60, text=True)
    native, packages, versions = [], {}, {}
    version, prefix = None, None
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if parts[0] == "runtime":
            version, prefix = parts[1], Path(parts[2])
        elif parts[0] == "native":
            native.append(Path(parts[1]))
        elif parts[0] == "package":
            _, name, ver, folder = parts
            if inventory:
                versions[name] = ver
            if name in names:
                base = Path(folder)
                paths = ((str(p.relative_to(base)), p) for p in base.rglob("*") if p.is_file())
                packages[name] = dict(version=ver, **package_files(paths))
    require(version and prefix and set(packages) == set(names),
            f"Missing R runtime or packages: {sorted(set(names)-packages.keys())}")
    native += [prefix/"bin/exec/R", *sorted((prefix/"lib").glob("libR*"))]
    return version, prefix, [p for p in native if p.is_file()], packages, versions


def capture(spec, command=None, inventory=False):
    require(isinstance(spec, dict) and set(spec) <= {"runtime", "packages", "libraries"},
            "Invalid environment declaration")
    runtime, names = spec["runtime"], spec["packages"]
    libs = spec.get("libraries", [])
    require(runtime in ("python", "R") and isinstance(names, list) and
            all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", n) for n in names)
            and len(set(names)) == len(names) and isinstance(libs, list), "Invalid packages or runtime")
    exe = sys.executable if runtime == "python" else shutil.which("Rscript")
    require(exe and Path(exe).is_absolute(), f"Missing trusted {runtime} executable")
    if command is not None:
        actual = shutil.which(command[0])
        require(actual and Path(actual).is_absolute() and Path(actual).samefile(exe)
                and (runtime != "python" or Path(actual).parent.resolve() == Path(exe).parent.resolve()),
                "Pipeline executable differs from recorder runtime")
    if runtime == "python":
        version, prefix, native, packages, versions = python_probe(names, inventory)
    else:
        version, prefix, native, packages, versions = r_probe(exe, names, inventory)
    for name in libs:
        require(isinstance(name, str) and NATIVE.search(name) and not Path(name).is_absolute()
                and ".." not in Path(name).parts, "Expected runtime-relative library")
        path = (prefix/name).resolve(strict=True)
        require(prefix.resolve() in path.parents, "Library escapes runtime")
        native.append(path)
    evidence = dict(version=1, declaration=spec, runtime_version=version, executable=str(exe),
                    executable_sha256=fingerprint(Path(exe)), packages=packages,
                    native={str(p):fingerprint(p) for p in native},
                    system=[platform.system(), platform.release(), platform.machine()],
                    settings={k:os.getenv(k) for k in SETTINGS},
                    path_settings={k:hashlib.sha256(os.getenv(k, "").encode()).hexdigest()
                                   for k in ("PYTHONPATH", "R_LIBS", "R_LIBS_USER", "LD_LIBRARY_PATH",
                                             "DYLD_LIBRARY_PATH", "VIRTUAL_ENV", "CONDA_PREFIX")})
    if inventory:
        evidence["installed_versions"] = versions
    return evidence


def snapshots(ws, keys):
    if ws is None:
        return {}
    result, cache = {}, {}
    try:
        path = ws.source("environment.json")
        if not path.exists():
            return {}
        doc = read(path)
        require(doc["version"] == 1 and isinstance(doc["operations"], dict), "Invalid environment register")
        flow = read(Records(ws.research).path("pipeline", ws.config))
        data = ws.source("data-register.json")
        declared = read(data).get("packages", {}) if data.exists() else {}
        for key in sorted(set(keys) & doc["operations"].keys()):
            try:
                spec = doc["operations"][key]
                command = flow["steps"][key]["command"]
                require(set(declared.get(key, [])) <= set(spec["packages"]),
                        "Include all registered imports in the environment")
                token = digest([spec, command[0]])
                if token not in cache:
                    cache[token] = capture(spec, command)
                result[key] = cache[token]
            except ERRORS as exc:
                result[key] = {"error":str(exc)}
    except ERRORS as exc:
        return {key:{"error":str(exc)} for key in keys}
    return result


def changes(before, after):
    """Summarize drift without repeating every unchanged package or native path."""
    changed = {}
    for key in sorted(set(before) | set(after)):
        old, new = before.get(key), after.get(key)
        if old != new:
            if isinstance(old, dict) and isinstance(new, dict):
                changed[key] = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
            else:
                changed[key] = True
    return changed


def portable(data):
    return dict(version=1, runtime=data["declaration"]["runtime"],
                runtime_version=data["runtime_version"], system=data["system"],
                packages={k:v["version"] for k,v in data["packages"].items()},
                libraries=data["declaration"].get("libraries", []), settings=data["settings"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--runtime", choices=["python", "R"], required=True)
    parser.add_argument("--package", action="append", default=[])
    parser.add_argument("--library", action="append", default=[])
    parser.add_argument("--inventory", action="store_true")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--portable", action="store_true")
    parser.add_argument("--compare", metavar="PRIOR_SHA256")
    args = parser.parse_args()
    data = capture(dict(runtime=args.runtime, packages=args.package, libraries=args.library),
                   inventory=args.inventory)
    if args.record or args.compare:
        ws = workspace.Workspace.open(args.workspace)
    report = dict(sha256=digest(data), evidence=data)
    if args.compare:
        require(re.fullmatch("[0-9a-f]{64}", args.compare), "Expected prior SHA-256")
        prior = read(ws.record("validation", f"environments/{args.compare}.json"))
        require(digest(prior) == args.compare, "Changed environment record")
        report["changes"] = changes(prior, data)
    if args.record:
        save(ws.record("validation", f"environments/{digest(data)}.json"), data)
    print(json.dumps(portable(data) if args.portable else report, sort_keys=True, indent=2))


if __name__ == "__main__":
    try:
        main()
    except ERRORS as exc:
        sys.exit(f"Environment unavailable: {exc}")
