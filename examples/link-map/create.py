"""Create an independent link-map practice repository at a new destination."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination", type=Path)
args = parser.parse_args()
here = Path(__file__).resolve().parent
repo = args.destination.resolve()
if repo.exists():
    parser.error("Choose a new directory; the destination already exists")
tool = here.parents[1] / "workflow_tools/provenance/scripts/link_map.py"
shutil.copytree(here / "template", repo)


def run(*args):
    return subprocess.check_output(args, cwd=repo, text=True).strip()


def save(name, value):
    (repo / name).write_text(json.dumps(value, indent=2) + "\n")


run("git", "init", "-q", "-b", "main")
run("git", "config", "example.linkmap", str(tool))
run("git", "config", "example.python", sys.executable)
(repo / "caption.txt").write_text("Mean of the practice observations\n")
save("inputs.json", {"observations": [2, 4, 6]})
save(
    "PROJECT.json",
    {
        "schema_version": 1,
        "tex": {
            "build_profile": "latexmk-pdf",
            "targets": {"paper": {"source": "paper.tex", "pdf": "paper.pdf"}},
        },
    },
)
(repo / "paper.tex").write_text(
    "\\documentclass{article}\n\\begin{document}\n\\input{mean-table}\n\\input{captioned-table}\n\\end{document}\n"
)


def commit(message):
    run("git", "add", ".")
    run(
        "git",
        "-c",
        "user.name=Example builder",
        "-c",
        "user.email=example@localhost",
        "commit",
        "-qm",
        message,
    )


commit("Add example inputs and producing code")
producer = run("git", "rev-parse", "HEAD")
for action in ("estimate", "render", "render-captioned"):
    run(sys.executable, "build.py", action)
receipt = json.loads((repo / "estimate-receipt.json").read_text())
reference = {
    "producer_commit": producer,
    "input_manifest": receipt["input"],
    "estimates": receipt["output"],
    "keys": ["measure"],
    "fields": {"value": 0},
    "selector": {},
}
exhibits = {}
links = str(repo / "links")
for label, output in [("tab:mean", "mean-table.tex"), ("tab:captioned", "captioned-table.tex")]:
    scope = ["--target", "paper", "--label", label]
    run(links, "assign", *scope, "--input", "inputs.json", "--output", "values.csv",
        "--kind", "receipt", "--receipt", "estimate-receipt.json")
    if label == "tab:mean":
        evidence = ["--kind", "receipt", "--receipt", "render-receipt.json"]
    else:
        evidence = [
            "--additional-input", "caption.txt", "--kind", "researcher_confirmation",
            "--researcher", "Fictional example researcher",
            "--operation", "python3 build.py render-captioned",
            "--confirmation", "Synthetic training statement: the renderer read values.csv and caption.txt to write captioned-table.tex.",
        ]
    run(links, "assign", *scope, "--input", "values.csv", "--output", output, *evidence)
    exhibits[label] = {"source": output, "active_reference": "demo", "versions": {"demo": reference}}

save("EXHIBIT_REFERENCES.json", {"paper": exhibits})
commit("Seed receipt-backed and researcher-confirmed exhibit chains")
print(f"Created {repo}\nRun ./links help or ./links gui from that directory.")
