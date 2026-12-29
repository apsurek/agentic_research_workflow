"""Exercise both public interfaces against the same temporary research checkout."""

import argparse
import hashlib
import re
import selectors
import time
from unittest.mock import patch
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

root = Path(__file__).resolve().parents[1]
tool = root / "workflow_tools/provenance/scripts/link_map.py"
parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=("cli", "browser", "all"), default="all")
mode = parser.parse_args().mode


def startup(server, timeout=10):
    deadline = time.monotonic() + timeout
    data = bytearray()
    with selectors.DefaultSelector() as poll:
        poll.register(server.stdout, selectors.EVENT_READ)
        while len(data) < 1024 and poll.select(max(0, deadline-time.monotonic())):
            char = server.stdout.read(1)
            if not char or char == b"\n":
                break
            data.extend(char)
            if time.monotonic() >= deadline:
                break
    url = data.decode(errors="replace")
    if re.fullmatch(r"http://127\.0\.0\.1:[0-9]+/[\w-]+", url):
        return url
    reason = "startup timeout" if time.monotonic() >= deadline else "missing or invalid startup URL"
    if server.poll() is None:
        server.kill()
    _, err = server.communicate(timeout=5)
    raise RuntimeError(f"Link-map {reason}, exit {server.returncode}: {err.decode(errors='replace')}")


if mode != "browser":
    sys.path.insert(0, str(tool.parent))
    import link_map
    for error, message in [(PermissionError("denied"), "permission denied"),
                           (OSError("unavailable"), "could not listen")]:
        with patch.object(link_map, "ThreadingHTTPServer", side_effect=error):
            try:
                link_map.serve(None, False)
            except ValueError as exc:
                assert message in str(exc) and "127.0.0.1" in str(exc)
            else:
                raise AssertionError("Missing bind diagnostics")
    for code, marker, limit in [("import sys; sys.exit('bind failed')", "bind failed", 5),
                                ("import time; time.sleep(20)", "startup timeout", 0.2)]:
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, bufsize=0)
        try:
            startup(child, limit)
        except RuntimeError as exc:
            assert marker in str(exc) and child.poll() is not None
        else:
            raise AssertionError("Startup error ignored")


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp) / "research"
    shutil.copytree(root / "tests/fixtures/provenance", repo)
    import os
    os.environ["WORKFLOW_EXAMPLE_ROOT"] = str(repo.resolve())
    cmd = [sys.executable, str(tool), "--repo", str(repo)]
    source = repo / "table.tex"
    source.write_text("% workflow-reference tab:a first\n\\label{tab:a}\n")
    manifest = repo / "inputs.json"
    manifest.write_text("{}")
    estimates = repo / "values.csv"
    estimates.write_text("id,b\nx,0.5\n")

    def artifact(path):
        return dict(
            path=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )

    original = json.dumps(
        {
            "paper": {
                "tab:a": {
                    "source": source.name,
                    "active_reference": "first",
                    "versions": {
                        "first": {
                            "input_manifest": artifact(manifest),
                            "estimates": artifact(estimates),
                        }
                    },
                }
            }
        }
    )
    register = repo / "EXHIBIT_REFERENCES.json"
    register.write_text(original)
    args = ["--target", "paper", "--label", "tab:a"]

    def cli(*argv, success=True):
        proc = subprocess.run(cmd + list(argv), capture_output=True, text=True)
        assert (proc.returncode == 0) == success, (proc.stdout, proc.stderr)
        return proc.stdout

    if mode != "browser":
        cli("assign", *args, "--input", "values.csv", "--output", "table.tex")
        cli("chain", *args, "--version", "first", success=False)
        assert register.read_text() == original
        print("PASS CLI draft isolation, bind errors, stderr and timeout", flush=True)
    if mode == "cli":
        sys.exit(0)
    server = subprocess.Popen(
        cmd + ["gui", "--no-open"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    try:
        url = startup(server)
        origin = url.rsplit("/", 1)[0]

        def api(data, request_origin=origin, expected=None):
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode(),
                headers={"Content-Type": "application/json", "Origin": request_origin},
            )
            try:
                return json.load(urllib.request.urlopen(req, timeout=5))
            except urllib.error.HTTPError as exc:
                if exc.code == expected:
                    raise
                raise RuntimeError(f"Link-map HTTP {exc.code}: {exc.read().decode()}") from exc

        # Browsers may preconnect without sending an HTTP request on that socket.
        with socket.create_connection(("127.0.0.1", int(origin.rsplit(":", 1)[1]))) as idle:
            assert b"Explore dependencies" in urllib.request.urlopen(url, timeout=3).read()
        def help_page():
            return urllib.request.urlopen(url, timeout=3).read().decode()

        normal = help_page()
        assert "How to map a processing step" in normal and "Example walkthrough" not in normal
        assert "render-receipt.json" not in normal and "mean-table.tex" not in normal
        (repo / "LINK_MAP_WALKTHROUGH.txt").write_text("Choose the <example> exhibit.")
        example = help_page()
        assert "Example walkthrough" in example and "Choose the &lt;example&gt; exhibit." in example
        assert "responses" in api({"action": "state"})["nodes"]
        assert any(
            row.get("file") == "values.csv"
            for row in api({"action": "browse", "prefix": "./"})
        )
        update = dict(
            action="assign",
            target="paper",
            label="tab:a",
            input="values.csv",
            output="table.tex",
            replace=True,
            kind="researcher_confirmation",
            researcher="Test author",
            operation="render",
            confirmation="I rendered this export.",
        )
        try:
            api(update, "http://invalid.test", expected=403)
            raise AssertionError("Accepted cross-origin write")
        except urllib.error.HTTPError as e:
            assert e.code == 403
        api(update)
        cli(
            "assign",
            *args,
            "--input",
            "table.tex",
            "--output",
            "values.csv",
            success=False
        )
        receipt = repo / "receipt.json"
        receipt.write_text(
            json.dumps(
                dict(
                    input=artifact(manifest),
                    output=artifact(estimates),
                    operation="estimate",
                    command=["estimate"],
                )
            )
        )
        cli(
            "assign",
            *args,
            "--input",
            "inputs.json",
            "--output",
            "values.csv",
            "--kind",
            "receipt",
            "--receipt",
            "receipt.json"
        )
        assert len(json.loads(cli("chain", *args, "--version", "first"))) == 2
        extra = repo / "controls.csv"
        extra.write_text("id,x\nx,1\n")
        args_extra = dict(update, additional_inputs=[extra.name])
        record = api(args_extra)["evidence"]["record"]["path"]
        api(dict(args_extra, receipt=record, researcher="", confirmation="", operation=""))
        verified = json.loads(cli("chain", *args, "--version", "first"))
        assert verified[0]["additional_inputs"] == [artifact(extra)]
        try:
            api(dict(update, receipt=record), expected=400)
            raise AssertionError("Accepted evidence for a different input set")
        except urllib.error.HTTPError as error:
            assert error.code == 400
        extra.write_text("changed")
        cli("chain", *args, "--version", "first", success=False)
        api(update)
        estimates.write_text("id,b\nx,999\n")
        cli("chain", *args, "--version", "first", success=False)
        assert register.read_text() == original
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
print(
    "CLI, browser service, draft persistence, graph loading and evidence checks passed"
)
