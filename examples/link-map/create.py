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
    "\\documentclass{article}\n\\begin{document}\n\\input{mean-table}\n\\end{document}\n"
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
for action in ("estimate", "render"):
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
save(
    "EXHIBIT_REFERENCES.json",
    {
        "paper": {
            "tab:mean": {
                "source": "mean-table.tex",
                "active_reference": "demo",
                "versions": {"demo": reference},
            }
        }
    },
)
run(
    str(repo / "links"),
    "assign",
    "--target",
    "paper",
    "--label",
    "tab:mean",
    "--input",
    "inputs.json",
    "--output",
    "values.csv",
    "--kind",
    "receipt",
    "--receipt",
    "estimate-receipt.json",
)
commit("Seed the estimation link and leave the rendering link for practice")
print(f"Created {repo}\nRun ./links help or ./links gui from that directory.")
