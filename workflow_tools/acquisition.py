"""Prepare a private acquisition record. Only the researcher runs promote."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

from workspace import Workspace, below


def now():
    return datetime.now(timezone.utc).isoformat()


def transfer(path, output=None):
    digest = hashlib.sha256()
    size = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
        info = os.fstat(src.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Expected an independent regular file")
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
            if output:
                output.write(chunk)
    if not size:
        raise ValueError("Empty acquisition")
    return digest.hexdigest(), size


def save(directory, data):
    content = (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()
    key = hashlib.sha256(content).hexdigest()
    with (directory / (key + ".json")).open("xb") as stream:
        stream.write(content)
    print(content.decode(), key)
    return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare")
    for field in ("dataset", "filename", "publisher", "source", "retrieved", "method", "rights"):
        prepare.add_argument("--" + field, required=True)
    promote = commands.add_parser("promote")
    promote.add_argument("manifest")
    promote.add_argument("--raw", type=Path, required=True)
    promote.add_argument("--confirm-original", action="store_true", required=True)
    args = parser.parse_args()
    ws = Workspace.open(Path.cwd())
    raw, access = ws.mounts.get("raw", (None, None))
    if access != "input" or raw.name != "raw":
        raise ValueError("Register an external raw/ directory as input alias raw")
    staging = below(ws.trials, "acquisitions")
    if (staging / "report.md").exists():
        raise ValueError("Existing trial occupies acquisitions")
    records = below(ws.memory, "inventory/acquisitions")
    records.mkdir(parents=True, exist_ok=True)
    if args.action == "prepare":
        record = vars(args).copy()
        del record["action"]
        if not all(value.strip() for value in record.values()):
            raise ValueError("Missing acquisition details")
        if datetime.fromisoformat(args.retrieved.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Include retrieval time and timezone")
    else:
        if args.raw != raw or not re.fullmatch("[a-f0-9]{64}", args.manifest):
            raise ValueError("Confirm exact registered raw path and manifest hash")
        content = below(records, args.manifest + ".json").read_bytes()
        if hashlib.sha256(content).hexdigest() != args.manifest:
            raise ValueError("Changed manifest")
        record = json.loads(content)
        if record["raw"] != str(raw) or record["status"] != "awaiting researcher execution":
            raise ValueError("Wrong destination or record")
    dataset, name = record["dataset"], record["filename"]
    if not re.fullmatch("[a-z0-9][a-z0-9_-]*", dataset) or not re.fullmatch(
            r"[\w][\w .()+-]*", name):
        raise ValueError("Use a dataset slug and a single original filename")
    source = below(staging, dataset + "/" + name)
    if args.action == "prepare":
        digest, size = transfer(source)
        save(records, dict(record, sha256=digest, bytes=size, raw=str(raw),
                           status="awaiting researcher execution", prepared=now()))
        return

    # Copy into a private scratch inode on the destination filesystem. Publish
    # only verified bytes with atomic no-replace semantics, never link staging.
    with TemporaryDirectory(dir=raw) as tmp:
        candidate = Path(tmp) / "payload"
        with candidate.open("xb") as out:
            digest, size = transfer(source, out)
            out.flush()
            os.fsync(out.fileno())
        if (digest, size) != (record["sha256"], record["bytes"]):
            raise ValueError("Acquisition changed since review")
        candidate.chmod(0o444)
        destination = below(raw, f"{dataset}/{digest}/{name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(candidate, destination)
        except FileExistsError:
            pass
    if transfer(destination) != (digest, size):
        raise ValueError("Conflicting raw version, preserved existing bytes")
    save(records, dict(manifest=args.manifest, path=str(destination.relative_to(raw)),
                       sha256=digest, bytes=size, verified=now(), status="raw verified"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
