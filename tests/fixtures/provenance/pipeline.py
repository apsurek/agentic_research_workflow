"""Small reproducible fixture. Run inside a disposable research repository."""
import csv
from pathlib import Path


def read(path):
    with open(path, newline="") as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    with open(path, "w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def clean():
    write("clean.csv", [{"id": r["id"].strip(), "answer": r["answer"].strip()} for r in read("raw.csv")])


def process():
    write("scores.csv", [{"id": r["id"], "score": int(r["answer"] == "yes")} for r in read("clean.csv")])


def combine():
    arms = {r["id"]: r["arm"] for r in read("assignment.csv")}
    write("analysis.csv", [dict(r, arm=arms[r["id"]]) for r in read("scores.csv")])


def estimate():
    rows = read("analysis.csv")
    def mean(arm):
        scores = [int(r["score"]) for r in rows if r["arm"] == arm]
        return sum(scores) / len(scores)
    write("results.csv", [{"contrast": "A-B", "difference": mean("A") - mean("B")}])


def exhibits():
    value = float(read("results.csv")[0]["difference"])
    Path("table.tex").write_text(f"A minus B & {value:.2f}\\\\\n")
    Path("figure.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="30">'
                                  f'<rect width="{100*abs(value)}" height="10"/>'
                                  f'<text x="0" y="25">A minus B: {value:.2f}</text></svg>\n')


if __name__ == "__main__":
    clean()
    process()
    combine()
    estimate()
    exhibits()
