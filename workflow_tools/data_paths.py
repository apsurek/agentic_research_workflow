"""Portable dataset resolver. Copy beside data-register.json in the research root."""
import json
import re
from pathlib import Path


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = value
    return result


def load(root):
    path = root / "data-register.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe data-register.json")
    register = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if (not isinstance(register, dict) or register.get("version") != 1
            or not isinstance(register.get("datasets"), dict)):
        raise ValueError("Expected dataset register version 1")
    return register


def location(key, item):
    alias, name = item["root"], item["path"]
    for token in (key, alias):
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", token):
            raise ValueError(f"Invalid dataset ID or root for {key}")
    if (not name or name == "." or Path(name).is_absolute() or ".." in Path(name).parts
            or str(Path(name)) != name or ":" in name or "\\" in name
            or any(part.casefold() == ".git" for part in Path(name).parts) or "\x00" in name):
        raise ValueError(f"Unsafe dataset location for {key}")
    return name if alias == "research" else f"{alias}:{name}"


def resolve(key, item, root, mounts, producer=None):
    """Mounts map external aliases to (absolute directory, input/output)."""
    location(key, item)
    alias = item["root"]
    if alias == "research":
        folder, access = root, "output"
    else:
        if alias not in mounts:
            raise ValueError(f"Unknown root {alias}")
        folder, access = mounts[alias]
    folder = Path(folder)
    if (not folder.is_absolute() or not folder.is_dir() or folder.resolve() != folder
            or access not in ("input", "output")):
        raise ValueError(f"Invalid root {alias}")
    if producer is not None and (access != "output" or not producer
                                 or item.get("producer") != producer):
        raise ValueError(f"Unauthorized output {key}")
    path = folder / item["path"]
    if path.resolve() != path or path.is_symlink() or (
            path.exists() and (not path.is_file() or path.stat().st_nlink > 1)):
        raise ValueError(f"Unsafe dataset location for {key}")
    return path


def data_path(key, mounts, *, producer=None):
    root = Path(__file__).resolve().parent
    datasets = load(root)["datasets"]
    if key not in datasets:
        raise ValueError(f"Unknown dataset {key}")
    return resolve(key, datasets[key], root, mounts, producer)
