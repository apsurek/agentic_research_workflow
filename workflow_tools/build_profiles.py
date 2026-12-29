"""Resolve private manuscript plans without starting tools or creating outputs."""
import hashlib
import json
from pathlib import Path
import re

from workspace import absolute, below

DEFAULT = "latexmk-pdf"
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
ENGINE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def relative(value):
    check(isinstance(value, str) and value and ":" not in value and "\0" not in value
          and str(Path(value)) == value and not Path(value).is_absolute()
          and not {"..", ".git"}.intersection(Path(value).parts), f"Invalid relative path: {value!r}")
    return value


def settings(config):
    tex = config["tex"]
    data = tex.get("portable", {"version":1, "profiles":{}, "bindings":{}})
    check(isinstance(data, dict) and set(data) == {"version","profiles","bindings"}
          and type(data["version"]) is int and data["version"] == 1
          and isinstance(data["profiles"],dict) and isinstance(data["bindings"],dict),
          "Expected tex.portable version 1 with profiles and bindings")
    profiles, bindings = data["profiles"], data["bindings"]
    for key, profile in profiles.items():
        check(ID.fullmatch(key) and key != DEFAULT and isinstance(profile,dict)
              and set(profile) in ({"engine"}, {"script"}, {"script","args"}),
              f"Expected one engine or research script for profile {key}")
        if "engine" in profile:
            check(isinstance(profile["engine"],str) and ENGINE.fullmatch(profile["engine"]),
                  f"Expected an engine executable name for {key}")
        else:
            check(relative(profile["script"]) != ".", "Missing build script")
            args = profile.get("args", [])
            check(isinstance(args,list) and all(isinstance(a,str) and "\0" not in a for a in args),
                  f"Expected literal script arguments for {key}")
    for name, spec in bindings.items():
        check(name in tex["targets"] and isinstance(spec,dict) and
              spec.keys() <= {"profile","cwd","build_root","pdf_root","related","bibliography"},
              f"Unknown target or build option: {name}")
        key = spec.get("profile", DEFAULT)
        check(isinstance(key,str) and (key == DEFAULT or key in profiles), f"Unknown build profile: {key}")
        if "cwd" in spec:
            relative(spec["cwd"])
        for field in ("related", "bibliography"):
            items = spec.get(field, [])
            check(isinstance(items,list) and all(isinstance(i,str) for i in items)
                  and len(items)==len(set(items)), f"Invalid {field} for {name}")
        check(set(spec.get("related",[])) <= tex["targets"].keys()-{name},
              f"Unknown or self-related target: {name}")
        for path in spec.get("bibliography", []):
            check(relative(path).endswith(".bib"), "Expected research-relative .bib")
        for field in ("build_root","pdf_root"):
            if field in spec:
                alias = spec[field]
                check(isinstance(alias,str) and config["external"].get(alias,{}).get("access")=="output",
                      f"{name}.{field} requires a registered output alias")
    return profiles, bindings


def resolve(repo, config, *, inventory=False):
    """Resolve all targets together so collisions cannot hide in a partial selection."""
    tex = config["tex"]
    check(tex.get("build_profile")==DEFAULT, "Expected shared tex.build_profile latexmk-pdf")
    profiles, bindings = settings(config)
    plans, destinations = {}, set()
    for name, target in tex["targets"].items():
        check(ID.fullmatch(name) and isinstance(target,dict) and set(target)=={"source","pdf"},
              f"Invalid target registration: {name}")
        spec = bindings.get(name,{})
        key = spec.get("profile",DEFAULT)
        driver = profiles.get(key,{"engine":"pdflatex"})
        source = below(repo,relative(target["source"]))
        cwd = below(repo,relative(spec["cwd"])) if "cwd" in spec else source.parent
        check(source.suffix==".tex" and (inventory or (source.is_file() and cwd.is_dir())),
              f"Missing TeX source or working directory for {name}")
        def root(field, default):
            if field not in spec:
                return default
            path = absolute(config["external"][spec[field]]["path"])
            check(path.is_dir() and repo not in path.parents and path != repo,
                  f"Invalid external output root for {name}")
            return path
        build = root("build_root", repo.parent/"tex-build")
        pdf = below(root("pdf_root",repo),relative(target["pdf"]))
        check(pdf.suffix==".pdf" and (not pdf.exists() or pdf.is_file())
              and all(not p.exists() or p.is_dir() for p in pdf.parents),
              f"Invalid PDF destination for {name}")
        check(pdf not in destinations, f"Duplicate PDF destination for {name}")
        destinations.add(pdf)
        files = [target["source"], *spec.get("bibliography",[])]
        if "script" in driver:
            files.append(driver["script"])
        hashes = {}
        for file in files:
            path = below(repo,file)
            if inventory:
                continue
            check(path.is_file(), f"Missing build input: {file}")
            hashes[file] = hashlib.sha256(path.read_bytes()).hexdigest()
        check(not any(pdf in other.parents or other in pdf.parents for other in destinations),
              f"Overlapping PDF destinations for {name}")
        plans[name] = dict(profile=key, driver=driver, source=str(source), cwd=str(cwd),
                           build_root=str(build), pdf=str(pdf), external_pdf="pdf_root" in spec,
                           related=spec.get("related",[]), bibliography=spec.get("bibliography",[]),
                           inputs=hashes, executable=supported(spec))
    return plans


def plan(repo, config, selected):
    plans = resolve(repo,config)
    names = list(selected)
    for name in names:
        for related in plans[name]["related"]:
            if related not in names:
                names.append(related)
    result = dict(version=1, requested=selected, targets={n:plans[n] for n in names})
    result["sha256"] = hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
    return result


def supported(spec):
    return not (spec.get("related") or "build_root" in spec or "pdf_root" in spec)


def require_supported(config, name):
    spec = settings(config)[1].get(name,{})
    check(supported(spec),
          f"{name}: related targets and external roots are planning-only. Use --plan.")


def trace_profile(ws, name):
    """Bind custom driver, arguments, working directory and declared inputs."""
    require_supported(ws.config, name)
    spec = settings(ws.config)[1].get(name,{})
    if not spec or spec == {"profile":DEFAULT}:
        return None  # Existing default traces already bind source and target.
    item = resolve(ws.research, ws.config)[name]
    return {k:item[k] for k in ("profile","driver","cwd","inputs","bibliography")}
