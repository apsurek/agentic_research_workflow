"""Recompute the example mean and table and record the two export links."""

import csv
import hashlib
import json
from pathlib import Path
import sys


def save(name, value):
    Path(name).write_text(json.dumps(value, indent=2) + "\n")


def artifact(name):
    return {"path": name, "sha256": hashlib.sha256(Path(name).read_bytes()).hexdigest()}


def build(operation):
    if operation == "estimate":
        src, dst = "inputs.json", "values.csv"
        values = json.loads(Path(src).read_text())["observations"]
        with Path(dst).open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["measure", "value"])
            writer.writerow(["mean", sum(values) / len(values)])
    elif operation == "render":
        src, dst = "values.csv", "mean-table.tex"
        with Path(src).open() as stream:
            (row,) = csv.DictReader(stream)
        Path(dst).write_text(
            "% workflow-reference tab:mean demo\n"
            "\\begin{table}\n\\caption{Sample mean}\\label{tab:mean}\n"
            "\\begin{tabular}{lr}Mean & "
            + row["value"]
            + "\\\\\n\\end{tabular}\n\\end{table}\n"
        )
    elif operation == "render-captioned":
        with Path("values.csv").open() as stream:
            (row,) = csv.DictReader(stream)
        caption = Path("caption.txt").read_text().strip()
        Path("captioned-table.tex").write_text(
            "% workflow-reference tab:captioned demo\n"
            f"\\begin{{table}}\n\\caption{{{caption}}}\\label{{tab:captioned}}\n"
            f"\\begin{{tabular}}{{lr}}Mean & {row['value']}\\\\\n"
            "\\end{tabular}\n\\end{table}\n"
        )
        return
    else:
        raise ValueError("Choose estimate, render or render-captioned")
    save(
        operation + "-receipt.json",
        {
            "operation": operation,
            "command": ["python3", "build.py", operation],
            "input": artifact(src),
            "output": artifact(dst),
        },
    )


if __name__ == "__main__":
    build(sys.argv[1])
