"""Check a fresh practice checkout through the documented CLI path and the accepted benchmark."""

import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
# Each labeled form field must retain a glossary entry that reads its live label.
page = (root / "workflow_tools/provenance/scripts/link_map.html").read_text()
fields = set(re.findall(r'<label for="([^"]+)">', page)) | {"replace"}
documented = set(re.findall(r"\['@([A-Za-z]+)',", page))
assert fields == documented, (fields - documented, documented - fields)
evidence_options = re.findall(
    r'<option value="(lead|receipt|researcher_confirmation)">([^<]+)', page
)
cli_help = (root / "workflow_tools/provenance/LINK_MAP_CLI.md").read_text()
walkthrough = (root / "examples/link-map/template/LINK_MAP_WALKTHROUGH.txt").read_text()
for value, wording in evidence_options:
    assert f'#kind option[value="{value}"]' in page and wording in cli_help
    assert wording in walkthrough

with tempfile.TemporaryDirectory() as directory:
    repo = Path(directory) / "practice"
    create = [sys.executable, root / "examples/link-map/create.py", repo]
    subprocess.run(create, check=True)
    assert subprocess.run(create, capture_output=True).returncode != 0

    def run(*args, ok=True):
        p = subprocess.run(args, cwd=repo, text=True, capture_output=True)
        assert (p.returncode == 0) == ok, (p.stdout, p.stderr)
        return p.stdout

    assert "Example walkthrough" in run("./links", "help")
    assert run("git", "status", "--porcelain") == ""
    assert "mean,4.0" in (repo / "values.csv").read_text()
    scope = ["--target", "paper", "--label", "tab:mean"]
    assign = [
        "./links",
        "assign",
        *scope,
        "--input",
        "values.csv",
        "--output",
        "mean-table.tex",
    ]
    chain = ["./links", "chain", *scope, "--version", "demo"]
    assert json.loads(run(*chain))[0]["evidence"]["kind"] == "receipt"
    second = ["./links", "chain", "--target", "paper", "--label", "tab:captioned", "--version", "demo"]
    confirmed = json.loads(run(*second))
    assert [edge["evidence"]["kind"] for edge in confirmed] == ["researcher_confirmation", "receipt"]
    assert [f["path"] for f in confirmed[0]["additional_inputs"]] == ["caption.txt"]
    caption = repo / "caption.txt"
    original = caption.read_bytes()
    caption.write_text("changed")
    run(*second, ok=False)
    run(*chain)
    caption.write_bytes(original)
    run(*second)
    run(*assign, "--replace")
    run(*chain, ok=False)
    run(*assign, "--replace", "--kind", "receipt", "--receipt", "render-receipt.json")
    links = json.loads(run(*chain))
    assert [item["output"]["path"] for item in links] == [
        "mean-table.tex",
        "values.csv",
    ]
    register = repo / "EXHIBIT_REFERENCES.json"
    data = json.loads(register.read_text())
    data["paper"]["tab:mean"]["versions"]["demo"]["export_chain"] = links
    register.write_text(json.dumps(data))
    run("git", "add", register.name)
    run(
        "git",
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@localhost",
        "commit",
        "-qm",
        "Accept fixture",
    )
    run(
        sys.executable,
        root / "workflow_tools/provenance/scripts/benchmark.py",
        "--canonical",
        repo,
        *scope,
        "--candidate",
        "values.csv",
    )
print("Example checkout, documented CLI trial and accepted reference verified")
