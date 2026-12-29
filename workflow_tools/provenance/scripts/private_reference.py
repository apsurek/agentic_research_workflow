"""Revision-bound, append-only exhibit review records in private provenance storage."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from datetime import datetime, timezone


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(base, name):
    path = base / name
    if (not name or Path(name).is_absolute() or ".." in Path(name).parts or
            ".git" in Path(name).parts or path.resolve() != path or
            (path.exists() and (not path.is_file() or path.stat().st_nlink != 1))):
        raise ValueError(f"Unsafe private reference path: {name}")
    return path


def preserve(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(encode(value))
    try:
        os.link(f.name, path)
    finally:
        os.unlink(f.name)


def document(tracked, entry, label):
    """Walk literal TeX inputs in the document's compilation directory."""
    from tex_dependencies import clean, references, INCLUDES, IMPORTS
    sources, found, constants = {}, [], {}
    def walk(name, directory, stack):
        if name in stack:
            raise ValueError(f"Circular TeX inclusion: {name}")
        raw = tracked(name)
        sources[name] = sha(raw)
        text = clean(raw.decode())
        found.extend([name] * re.findall(r"\\label\s*\{([^}]+)\}", text).count(label))
        for cmd, line, prefix, value in references(text, constants):
            if cmd not in INCLUDES:
                continue
            if value is None:
                raise ValueError(f"Resolve nonliteral inclusion in {name}:{line}")
            base = directory / prefix
            child = base / value
            walk(str(child if child.suffix else child.with_suffix(".tex")),
                 base if cmd in IMPORTS else directory, (*stack, name))
    walk(entry, Path(entry).parent, ())
    if len(found) != 1:
        raise ValueError(f"Expected exactly one included label {label}, found {len(found)}")
    return dict(document=entry, source=found[0], sources=sources)


def archived(base, token, unique):
    if not re.fullmatch("[0-9a-f]{64}", token):
        raise ValueError("Expected full historical benchmark digest")
    path = safe(base, f"references/accepted/{token}.json")
    if not path.is_file():
        raise ValueError("No current approval for this revision and evidence. Prepare a new review.")
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if data.pop("receipt_sha256") != sha(encode(data)):
        raise ValueError("Decision receipt changed")
    if (sha(encode(data["packet"])) != token or data["reply"] != "APPROVE " + token
            or not data["reviewer"].strip() or not data["message"].strip()):
        raise ValueError("Historical benchmark or decision changed")
    return data["packet"]


def finalize(args, revision, binding, active, reference, rows, unique):
    base = args.private_root
    edition = reference.get("edition", "published")
    if edition not in ("draft", "work-in-progress", "working-paper", "published"):
        raise ValueError("Unknown historical edition")
    packet = dict(version=1, revision=revision, target=args.target, label=args.label,
                  binding=binding, active_reference=active, reference=reference,
                  edition=edition, rows=rows)
    token = sha(encode(packet))
    if args.prepare:
        print(encode(packet).decode(), end="")
        print("Benchmark SHA-256", token)
        return
    if args.approve:
        if args.approve != "APPROVE " + token or not all(
                x and x.strip() for x in (args.reviewer, args.message)):
            raise ValueError("Require exact review reply, reviewer and message reference")
        path = safe(base, f"references/accepted/{token}.json")
        decision = dict(packet=packet, reply=args.approve, reviewer=args.reviewer,
                        message=args.message, timestamp=datetime.now(timezone.utc).isoformat())
        preserve(path, dict(decision, receipt_sha256=sha(encode(decision))))
    if args.history and args.history != token:
        raise ValueError("Historical binding changed")
    if archived(base, token, unique) != packet:
        raise ValueError("No matching private decision")
    print(json.dumps(dict(benchmark_sha256=token, **packet)))
