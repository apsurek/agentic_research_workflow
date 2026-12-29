"""Assign export links in a review draft and explore registered processing dependencies."""

from contextlib import contextmanager
import argparse
import fcntl
import hashlib
from html import escape
import json
import os
from pathlib import Path
import secrets
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workspace import project_path, below, production_mounts
from scientific_records import Records
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from benchmark import unique, verify_chain

DRAFT = "EXHIBIT_LINKS.proposed.json"


def read(path, default=None):
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(), object_pairs_hook=unique)


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
    os.replace(tmp.name, path)


class Map:
    def __init__(self, repo, mounts):
        self.repo = repo.resolve(strict=True)
        self.storage = Records(self.repo)
        self.mounts = production_mounts(self.storage.ws, mounts)
        self.draft = self.storage.path("links")

    def path(self, name):
        if self.storage.ws and name.startswith("private:"):
            return below(self.storage.ws.record("provenance", "references/evidence"), name.split(":", 1)[1])
        if self.storage.ws and name.startswith("confirmation:"):
            return below(self.storage.path("confirmations"), name.split(":", 1)[1])
        alias, sep, rel = name.partition(":")
        base = self.mounts[alias] if sep else self.repo
        part = Path(rel if sep else name)
        if part.is_absolute() or ".." in part.parts or ".git" in part.parts:
            raise ValueError("Choose a repository-relative or mounted input path")
        result = (base / part).resolve(strict=True)
        result.relative_to(base)
        if not result.is_file():
            raise ValueError(f"Expected a file: {name}")
        return result

    def artifact(self, name):
        h = hashlib.sha256()
        with self.path(name).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(block)
        return dict(path=name, sha256=h.hexdigest())

    def state(self):
        return read(self.draft, {})

    def entries(self):
        graph = self.storage.path("graph")
        nodes = {}
        if graph.exists():
            try:
                from provenance import load
            except ModuleNotFoundError as error:
                raise ValueError(f"Reading PROVENANCE.json requires {error.name} in this Python environment") from error

            nodes = load(graph, research=self.repo)[0]
        from discover import manuscript

        targets = read(project_path(self.repo), {}).get("tex", {}).get("targets", {})
        labels = {}
        exhibit_files = {}
        for target, config in targets.items():
            rows, _ = manuscript(self.repo, config["source"], set())
            labels[target] = sorted({row["label"] for row in rows if row["label"]})
            exhibit_files[target] = {
                label: sorted({f for row in rows if row["label"] == label for f in row["files"]})
                for label in labels[target]
            }
        return dict(
            exhibit_files=exhibit_files,
            draft=self.state(),
            nodes=nodes,
            labels=labels,
            references=read(self.storage.path("references"), {}),
        )

    def browse(self, prefix):
        if prefix == "":
            return [{"name": "Research checkout", "prefix": "./"}] + [
                {"name": name, "prefix": name + ":"} for name in self.mounts
            ]
        alias, sep, rel = prefix.partition(":")
        base = self.mounts[alias] if sep else self.repo
        part = Path(rel if sep else prefix)
        if part.is_absolute() or ".." in part.parts or ".git" in part.parts:
            raise ValueError("Choose a folder within the checkout or a mount")
        directory = (base / part).resolve(strict=True)
        directory.relative_to(base)
        rows = []
        for child in sorted(
            directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold())
        ):
            if child.name.startswith(".") or child.is_symlink():
                continue
            name = (alias + ":" if sep else "") + str(child.relative_to(base))
            rows.append(
                {"name": child.name, "prefix" if child.is_dir() else "file": name}
            )
        return rows

    def assign(self, values):
        target, label, src, dest = [
            values[k].strip() for k in ("target", "label", "input", "output")
        ]
        if not all((target, label, src, dest)) or src == dest:
            raise ValueError("Choose an exhibit and two distinct files")
        source, output = self.artifact(src), self.artifact(dest)
        item = dict(input=source, output=output)
        extra = values.get("additional_inputs", [])
        if not isinstance(extra, list) or len(set([src, dest, *extra])) != len(extra) + 2:
            raise ValueError("Choose distinct additional input files")
        if extra:
            item["additional_inputs"] = [self.artifact(path) for path in sorted(extra)]
        mode = values.get("kind", "lead")
        self.draft.parent.mkdir(parents=True, exist_ok=True)
        with directory_lock(self.draft.parent):
            draft = self.state()
            links = draft.setdefault(target, {}).setdefault(label, {})
            if dest in links and not values.get("replace"):
                raise ValueError(
                    "This output already has a draft link. Select Replace to change it."
                )
            pending = [src, *extra]
            visited = set()
            while pending:
                parent = pending.pop()
                if parent == dest:
                    raise ValueError("The link would create a cycle")
                if parent in links and parent not in visited:
                    visited.add(parent)
                    link = links[parent]
                    pending.extend(f["path"] for f in [link["input"], *link.get("additional_inputs", [])])
            if mode == "receipt" or (mode == "researcher_confirmation" and values.get("receipt")):
                record = self.artifact(values["receipt"])
                proof = read(self.path(record["path"]))
                if (
                    proof.get("input") != source
                    or proof.get("output") != output
                    or not proof.get("operation")
                    or proof.get("additional_inputs", []) != item.get("additional_inputs", [])
                    or (mode == "receipt" and not proof.get("command"))
                    or (mode == "researcher_confirmation" and not all(
                        isinstance(proof.get(k), str) and proof[k].strip()
                        for k in ("researcher", "confirmation")
                    ))
                ):
                    raise ValueError(
                        "Receipt must identify the operation, command and exact file pair"
                    )
                item["evidence"] = dict(kind=mode, record=record)
            elif mode == "researcher_confirmation":
                proof = {
                    k: values[k].strip()
                    for k in ("researcher", "confirmation", "operation")
                }
                if not all(proof.values()):
                    raise ValueError(
                        "Supply the researcher's name, confirmation and operation"
                    )
                proof.update(item)
                data = (json.dumps(proof, indent=2, ensure_ascii=False) + "\n").encode()
                digest = hashlib.sha256(data).hexdigest()
                folder = self.storage.path("confirmations")
                if folder.is_symlink():
                    raise ValueError("Unexpected confirmation directory symlink")
                folder.mkdir(parents=True, exist_ok=True)
                path = folder / (digest + ".json")
                if not path.exists():
                    write(path, proof)
                if (
                    path.is_symlink()
                    or hashlib.sha256(path.read_bytes()).hexdigest() != digest
                ):
                    raise ValueError("Confirmation record differs")
                item["evidence"] = dict(
                    kind=mode,
                    record=dict(path="confirmation:" + path.name if self.storage.ws else str(path.relative_to(self.repo)), sha256=digest),
                )
            elif mode != "lead":
                raise ValueError("Unknown evidence type")
            links[dest] = item
            write(self.draft, draft)
        return item

    def chain(self, target, label, version):
        exhibit = read(self.storage.path("references"))[target][label]
        reference = exhibit["versions"][version].copy()
        links = self.state()[target][label]
        path = exhibit["source"]
        chain = []
        while path != reference["input_manifest"]["path"]:
            if path not in links or links[path] in chain:
                raise ValueError(f"Unresolved export link at {path}")
            item = links[path]
            chain.append(item)
            path = item["input"]["path"]
        reference["export_chain"] = chain

        def check(record):
            if self.artifact(record["path"]) != record:
                raise ValueError(f"Artifact changed: {record['path']}")
            if any(record == link.get("evidence", {}).get("record") for link in chain):
                return self.path(record["path"]).read_bytes()

        verify_chain(reference, exhibit, check)
        return chain


@contextmanager
def directory_lock(root):
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def serve(mapping, open_browser):
    template = Path(__file__).with_name("link_map.html").read_text(encoding="utf-8")
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, data, kind="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != "/" + token:
                return self.reply(404, b"{}")
            example = mapping.repo / "LINK_MAP_WALKTHROUGH.txt"
            section = ""
            if example.is_file() and not example.is_symlink():
                guide = example.read_text(encoding="utf-8").strip()
                if guide:
                    section = f'<section><h3>Example walkthrough</h3><p class="guide">{escape(guide)}</p></section>'
            page = template.replace("<!-- repository walkthrough -->", section)
            self.reply(200, page.encode("utf-8"), "text/html; charset=utf-8")

        def do_POST(self):
            if (
                self.path != "/" + token
                or self.headers.get("Origin") != origin
                or self.headers.get("Content-Type") != "application/json"
            ):
                return self.reply(403, b"{}")
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 65536:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(size))
                if data["action"] == "assign":
                    result = mapping.assign(data)
                elif data["action"] == "browse":
                    result = mapping.browse(data["prefix"])
                elif data["action"] == "chain":
                    result = mapping.chain(data["target"], data["label"], data["version"])
                elif data["action"] == "state":
                    result = mapping.entries()
                else:
                    raise ValueError("Unknown action")
                self.reply(200, json.dumps(result).encode())
            except (ValueError, KeyError, OSError, TypeError) as error:
                self.reply(400, json.dumps(dict(error=str(error))).encode())

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except PermissionError as exc:
        raise ValueError(f"Link-map browser permission denied on 127.0.0.1 ({exc}). "
                         "Allow local loopback listening or use the assign and chain CLI commands.") from exc
    except OSError as exc:
        raise ValueError(f"Link-map browser could not listen on 127.0.0.1 ({exc}). "
                         "Use the assign and chain CLI commands or retry.") from exc
    with server:
        origin = f"http://127.0.0.1:{server.server_port}"
        url = origin + "/" + token
        print(url, flush=True)
        if open_browser:
            webbrowser.open(url)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--mount", action="append", default=[], metavar="ALIAS=DIR")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("help", help="Read the CLI guide and any example walkthrough")
    commands.add_parser("gui").add_argument("--no-open", action="store_true")
    cmd = commands.add_parser("assign")
    for name in ("target", "label", "input", "output"):
        cmd.add_argument("--" + name, required=True)
    cmd.add_argument(
        "--kind", choices=["lead", "receipt", "researcher_confirmation"], default="lead"
    )
    for name in ("receipt", "researcher", "confirmation", "operation"):
        cmd.add_argument("--" + name, default="")
    cmd.add_argument("--additional-input", action="append", dest="additional_inputs", default=[])

    cmd.add_argument("--replace", action="store_true")
    cmd = commands.add_parser(
        "chain", help="Print the verified export_chain array for review"
    )
    for name in ("target", "label", "version"):
        cmd.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if args.command == "help":
        print((Path(__file__).resolve().parents[1] / "LINK_MAP_CLI.md").read_text())
        example = args.repo / "LINK_MAP_CLI_WALKTHROUGH.md"
        if example.is_file() and not example.is_symlink():
            print(example.read_text())
        return
    mounts = {
        k: Path(v).resolve(strict=True)
        for k, v in unique(x.split("=", 1) for x in args.mount).items()
    }
    mapping = Map(args.repo, mounts)
    if args.command == "gui":
        serve(mapping, not args.no_open)
    else:
        result = (
            mapping.assign(vars(args))
            if args.command == "assign"
            else mapping.chain(args.target, args.label, args.version)
        )
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError) as exc:
        sys.exit(str(exc))
