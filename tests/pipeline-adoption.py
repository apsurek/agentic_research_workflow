"""Exercise the installed workflow on a synthetic repository. Uses no external data."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]
PY = sys.executable


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def exercise(repo, tools, reports):
    def cli(*args, expect=0, program="pipeline"):
        driver = tools / program / "scripts" / (program + ".py")
        result = subprocess.run(
            [PY, driver, *args],
            cwd=repo,
            text=True,
            capture_output=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        assert result.returncode == expect, (args, result.stdout, result.stderr)
        return result.stdout + result.stderr

    # Only the generated fixture may contain these simulated reviewer decisions.
    if (repo / "FLOW_APPROVALS.json").exists() or (repo / "PIPELINE.json").exists():
        raise ValueError("Use a fresh synthetic repository")

    def fixture_decisions(report, selected):
        ledger = repo / "FLOW_APPROVALS.json"
        doc = json.loads(ledger.read_text()) if ledger.exists() else {"version": 1, "approvals": {}}
        for item in report["manual_review"]:
            if selected(item):
                doc["approvals"][item["id"]] = {
                    "reviewer": "synthetic reviewer",
                    "components": item["components"],
                    "reason": "fixture expectation",
                    "time": "2000-01-01T00:00:00Z",
                    "finding": item["finding"],
                }
        write_json(ledger, doc)

    def inventory(name, expected):
        folder = reports / name
        if expected == 0:
            result = subprocess.run(
                [PY, tools / "pipeline/scripts/pipeline.py", "inventory", "--out", folder],
                cwd=repo,
                capture_output=True,
            )
            assert result.returncode in {0, 1}
            draft = json.loads((folder / "FLOW_COVERAGE.json").read_text())
            fixture_decisions(
                draft,
                lambda i: i["kind"] in {"scope", "exhibit"},
            )
        cli("inventory", "--strict", "--values", "--out", folder, expect=expected)
        return json.loads((folder / "FLOW_COVERAGE.json").read_text())

    project = json.loads((repo / "PROJECT.json").read_text()) if (repo / "PROJECT.json").exists() else {}
    project.update(
        pipeline="PIPELINE.json",
        flow_inventory={
            "code_roots": ["code"],
            "input_roots": ["data/raw"],
            "output_roots": ["results", "exhibits"],
        },
        tex={
            "build_profile": "latexmk-pdf",
            "targets": {"paper": {"source": "paper.tex", "pdf": "paper.pdf"}},
        },
    )
    write_json(repo / "PROJECT.json", project)
    for folder in ["data/raw", "data/work", "results", "exhibits", "sections"]:
        (repo / folder).mkdir(parents=True, exist_ok=True)
    (repo / "paper.tex").write_text(r"""\documentclass{article}
\begin{document}
\input{sections/results}
\end{document}
""")
    (repo / "sections/results.tex").write_text(r"""\begin{table}
\caption{Difference in mean outcomes}\label{tab:difference}
\input{exhibits/difference_table}
\end{table}
\begin{figure}
\caption{Estimated difference}\label{fig:difference}
\input{exhibits/difference_figure}
\end{figure}
""")
    inputs = {"responses": "data/raw/responses.csv", "assignments": "data/raw/assignments.csv"}
    (repo / "release").mkdir()
    (repo / "release/responses.csv").write_text("id,y\n1,1\n2,1\n3,1\n4,0\n")
    (repo / inputs["assignments"]).write_text("id,arm\n1,A\n2,A\n3,B\n4,B\n")
    artifacts = {k: dict(path=v, role="raw") for k, v in inputs.items()}
    steps = {}

    def step(key, script, reads, output, path, body):
        script = "code/" + script
        f = repo / script
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body)
        artifacts[output] = dict(path=path, role="generated")
        steps[key] = dict(
            script=script,
            purpose=key.replace("-", " "),
            anchor=body.splitlines()[0],
            command=[PY, "{script}"],
            inputs=reads,
            outputs=[output],
        )

    artifacts["response-release"] = dict(path="release/responses.csv", role="raw")
    step(
        "acquire-responses",
        "00_download_data/010_acquire_responses.py",
        ["response-release"],
        "responses",
        inputs["responses"],
        'from pathlib import Path\nPath("data/raw/responses.csv").write_bytes(Path("release/responses.csv").read_bytes())\n',
    )
    for number, (key, path) in enumerate(inputs.items(), 1):
        output = "data/work/" + key + ".csv"
        step(
            "clean-" + key,
            f"10_process_raw/{number*10:03}_clean_{key}.py",
            [key],
            "cleaned-" + key,
            output,
            f'from pathlib import Path\ntext = Path("{path}").read_text()\nPath("{output}").write_text(text.strip()+"\\n")\n',
        )
        steps["clean-" + key]["stage"] = "cleaned"
    # The assignment cleaner also checks that every assignment has a recorded response.
    cleaner = repo / steps["clean-assignments"]["script"]
    cleaner.write_text(
        cleaner.read_text()
        + """response_ids = {line.split(",")[0] for line in Path("data/raw/responses.csv").read_text().splitlines()[1:]}
assert all(line.split(",")[0] in response_ids for line in text.splitlines()[1:])
"""
    )
    steps["clean-assignments"]["inputs"].append("responses")
    step(
        "join",
        "20_combine_data/010_join_assignments.py",
        ["cleaned-responses", "cleaned-assignments"],
        "panel",
        "data/work/panel.csv",
        """import csv
from pathlib import Path
with open("data/work/assignments.csv") as f:
    arms = {row["id"]:row["arm"] for row in csv.DictReader(f)}
with open("data/work/responses.csv") as f:
    lines = [row["id"]+","+arms[row["id"]]+","+row["y"] for row in csv.DictReader(f)]
Path("data/work/panel.csv").write_text("id,arm,y\\n"+"\\n".join(lines)+"\\n")
""",
    )
    step(
        "fit",
        "30_estimate/010_estimate_difference.py",
        ["panel"],
        "estimates",
        "results/estimates.csv",
        """import csv
from pathlib import Path
from statistics import mean
with open("data/work/panel.csv") as f:
    rows = list(csv.DictReader(f))
def average(arm):
    return mean(float(r["y"]) for r in rows if r["arm"] == arm)
Path("results/estimates.csv").write_text(f"contrast,value\\nA-B,{average('A')-average('B')}\\n")
""",
    )
    for number, kind in enumerate(["table", "figure"], 1):
        path = "exhibits/difference_" + kind + ".tex"
        template = (
            r"\begin{tabular}{lr}Difference & {value:.2f}\\\end{tabular}"
            if kind == "table"
            else r"\begin{picture}(80,12)\put(0,0){Difference = {value:.2f}}\end{picture}"
        )
        body = f"""import csv
from pathlib import Path
with open("results/estimates.csv") as f:
    value = float(next(csv.DictReader(f))["value"])
Path("{path}").write_text({template!r}.replace("{{value:.2f}}", format(value,".2f"))+"\\n")
"""
        step(
            "make-" + kind, f"40_exhibits/{number*10:03}_make_{kind}.py", ["estimates"], kind, path, body
        )
    plan = dict(
        schema_version=1, steps=steps, artifacts=artifacts, targets={"paper": ["table", "figure"]}
    )
    paper_cells = {}
    for kind, loc in [
        ("table", r"Difference & (?P<value>-?[0-9.]+)"),
        ("figure", r"Difference = (?P<value>-?[0-9.]+)"),
    ]:
        paper_cells[kind] = [
            dict(
                id=kind + "-value",
                estimate="difference",
                key={"contrast": "A-B"},
                locator=loc,
                scale=1,
                digits=2,
            )
        ]
    overlay = dict(
        schema_version=2,
        estimates={
            "difference": dict(
                artifact="estimates",
                label="Difference A minus B",
                keys=["contrast"],
                column="value",
                units="share",
                sample="four synthetic records",
                method="Difference in group means",
            )
        },
        exhibits=paper_cells,
    )

    def save():
        write_json(repo / "PIPELINE.json", plan)
        write_json(repo / "PROVENANCE.json", overlay)

    save()
    order = cli("plan", "--target", "paper")
    assert [s.split(":")[0] for s in order.splitlines()] == list(steps)
    cli("run", "--target", "paper")
    inventory("00-gate-approved-fixture", 0)
    cli("verify", "--target", "paper")
    # Begin adoption from the legacy files on disk, independently of either register.
    (repo / "PROVENANCE.json").unlink()
    registered_only = inventory("01a-execution-only", 1)
    assert registered_only["counts"]["registered_inputs"] == registered_only["counts"]["inputs"]
    assert registered_only["counts"]["linked_exhibits"] == 0
    (repo / "PIPELINE.json").unlink()
    empty = inventory("01-unregistered", 1)
    assert empty["counts"]["registered_inputs"] == 0
    assert empty["counts"]["published_exhibits"] == 2 and empty["counts"]["linked_exhibits"] == 0
    # Drop a real raw input and its edge; drop the published table annotation.
    saved = artifacts.pop("assignments")
    steps["clean-assignments"]["inputs"].remove("assignments")
    table = paper_cells.pop("table")
    table_step = steps.pop("make-table")
    table_output = artifacts.pop("table")
    plan["targets"]["paper"].remove("table")
    save()
    partial = inventory("02-input-and-output-gaps", 1)
    assert any(
        "data/raw/assignments.csv" in s and "020_clean_assignments.py" in s for s in partial["worklist"]
    )
    assert any("difference_table.tex" in s for s in partial["worklist"])
    assert partial["counts"]["linked_exhibits"] == 1 and partial["counts"]["traced_to_raw"] == 0
    assert partial["counts"]["verified_mappings"] == 1
    artifacts["assignments"] = saved
    steps["clean-assignments"]["inputs"].append("assignments")
    save()
    fixed_input = inventory("03-input-repaired", 1)
    assert fixed_input["counts"]["traced_to_raw"] == 1
    paper_cells["table"] = table
    steps["make-table"] = table_step
    artifacts["table"] = table_output
    plan["targets"]["paper"].append("table")
    save()
    inventory("04-repaired-fixture-decisions", 0)
    cli("validate", "--target", "paper", "--values")
    paper_cells.pop("table")
    save()
    assert "blocked" in cli("validate", "--target", "paper", expect=1)
    paper_cells["table"] = table
    save()
    final = inventory("04-complete", 0)
    assert final["counts"]["traced_to_raw"] == final["counts"]["exhibits_with_verified_value"] == 2
    assert {r["label"] for r in final["publication"]} == {"tab:difference", "fig:difference"}
    artifacts["assignments"]["role"] = "prepared"
    save()
    boundary = inventory("05-prepared-boundary", 1)
    assert any(
        "prepared-input boundary" in i["finding"] and not i["approval"]
        for i in boundary["manual_review"]
    )
    fixture_decisions(boundary, lambda i: "prepared-input boundary" in i["finding"])
    inventory("05a-approved-boundary", 0)
    assert boundary["counts"]["traced_to_raw"] == 0 and boundary["counts"]["verified_mappings"] == 2
    assert all(r["prepared_boundaries"] == ["assignments"] for r in boundary["publication"])
    artifacts["assignments"]["role"] = "raw"
    save()
    for direction, node, expected in [
        ("forward", "assignments", {"table", "figure"}),
        ("backward", "table-value", {"response-release", "assignments"}),
    ]:
        trace = json.loads(
            cli("trace", "PROVENANCE.json", "--id", node, "--direction", direction, program="provenance")
        )
        assert expected <= set(trace["nodes"])
    # Format just the table; the saved estimate and the entire upstream receipt remain unchanged.
    fit_receipt = repo / ".pipeline-runs/fit.json"
    estimates = repo / "results/estimates.csv"
    before = (fit_receipt.read_bytes(), estimates.stat().st_mtime_ns)
    renderer = repo / steps["make-table"]["script"]
    original = renderer.read_text()
    renderer.write_text(original.replace(".2f", ".3f"))
    table[0]["digits"] = 3
    save()
    cli("run", "--step", "make-table", "--only")
    assert before == (fit_receipt.read_bytes(), estimates.stat().st_mtime_ns)
    assert inventory("06-format-only", 0)["counts"]["verified_mappings"] == 2
    # Normal exit with stale output and nonzero exit after a partial write must both roll back.
    exhibit = repo / artifacts["table"]["path"]
    prior = exhibit.read_bytes()
    for code in [
        "import csv\n",
        'import csv\nopen("exhibits/difference_table.tex","w").write("partial")\nraise SystemExit(2)\n',
    ]:
        renderer.write_text(code)
        cli("run", "--target", "paper", expect=1)
        assert exhibit.read_bytes() == prior
        assert json.loads((repo / ".pipeline-runs/make-table.json").read_text())["status"] == "failed"
    renderer.write_text(original)
    table[0]["digits"] = 2
    save()
    raw = repo / "release/responses.csv"
    raw.write_text(raw.read_text().replace("2,1", "2,0"))
    cli("run", "--target", "paper")
    changed = inventory("07-raw-correction", 0)
    assert changed["counts"]["verified_mappings"] == 2
    assert "0.00" in exhibit.read_text() and "0.00" in (repo / artifacts["figure"]["path"]).read_text()
    for key, bad, error in [("inputs", ["table"], "cycle"), ("outputs", ["panel"], "producer")]:
        orig = steps["fit"][key]
        steps["fit"][key] = bad
        save()
        assert error in cli("validate", expect=1)
        steps["fit"][key] = orig
    save()
    extra = renderer.parent / "030_unregistered.py"
    extra.write_text("pass\n")
    assert "Unregistered runnable" in cli("validate", expect=1)
    extra.unlink()
    cli("validate")
    # Blind spots must block inventory, validation and receipt verification.
    helper = repo / "code/shared/reader.py"
    helper.parent.mkdir(exist_ok=True)
    helper.write_text("def ingest(name): return open(name).read()\n")
    cleaner = repo / steps["clean-responses"]["script"]
    cleaner.write_text(
        cleaner.read_text() + "\n# custom input reader\nfrom shared.reader import ingest\n"
    )
    with cleaner.open("a") as stream:
        stream.write('if __name__ == "__manual_test__": ingest("data/raw/responses.csv")\n')
    project["flow_inventory"]["script_roles"] = {"code/shared/reader.py": "shared"}
    write_json(repo / "PROJECT.json", project)
    tex = repo / "paper.tex"
    tex.write_text(
        tex.read_text().replace(
            r"\begin{document}",
            r"\newcommand{\extra}{\input{sections/results}}" + "\n" + r"\begin{document}",
        )
    )
    report = inventory("08-unresolved", 1)
    items = report["manual_review"]
    for term in ("unverified call ingest", "dynamic input expression", "unsupported TeX command"):
        assert any(any(term in site for site in i["evidence"]) for i in items), term
    for action in ("verify", "validate"):
        assert "blocked" in cli(action, "--target", "paper", expect=1)
    pending = [i for i in items if not i["approval"]]
    chosen = pending[0]
    fixture_decisions(report, lambda i: i["id"] == chosen["id"])
    partial = inventory("09-one-decision", 1)
    assert partial["acceptance"]["pending"] == len(pending) - 1
    fixture_decisions(report, lambda i: True)
    approved = inventory("10-reviewed", 0)
    assert approved["acceptance"]["approved"] and not approved["acceptance"]["pending"]
    cli("validate", "--target", "paper")
    def current_units():
        folder = reports / "unit-fingerprints"
        proc = subprocess.run([PY, tools / "pipeline/scripts/pipeline.py", "inventory", "--out", folder],
                              cwd=repo, capture_output=True)
        assert proc.returncode in {0, 1}, proc.stderr
        return {i["subject"]: i for i in json.loads((folder / "FLOW_COVERAGE.json").read_text())["manual_review"]}

    # The preceding fixture deliberately installs a dynamic macro. Audit the
    # literal case separately, after removing that source of ambiguity.
    tex.write_text(tex.read_text().replace(r"\newcommand{\extra}{\input{sections/results}}", ""))
    fixture_decisions({"manual_review": list(current_units().values())}, lambda i: True)
    before = current_units()
    function = "code/shared/reader.py::ingest"
    label = "paper / tab:difference"
    helper.write_text("def independent(): return 1\n\n" + helper.read_text())
    section = repo / "sections/results.tex"
    section.write_text("Unrelated introduction prose.\n" + section.read_text())
    after = current_units()
    assert after[function]["approval"] and after[function]["id"] == before[function]["id"]
    # Shared helper edits conservatively reopen exhibits whose upstream code is opaque.
    fixture_decisions({"manual_review": list(after.values())}, lambda i: True)
    section.write_text("More unrelated prose.\n" + section.read_text())
    assert current_units()[label]["approval"]
    section.write_text(section.read_text().replace("Difference in mean outcomes", "Difference in dollars"))
    assert "exhibit content" in current_units()[label]["changed_components"]
    helper.write_text(helper.read_text().replace("open(name)", 'open(name + ".csv")'))
    stale = inventory("11-stale", 1)
    assert "definition ingest" in next(i for i in stale["manual_review"] if i["subject"] == function)["changed_components"]
    fixture_decisions(stale, lambda i: True)
    exhibit.write_text(exhibit.read_text().replace("0.00", "9.99"))
    mismatch = inventory("12-mismatch", 1)
    fixture_decisions(mismatch, lambda i: True)
    assert inventory("13-mismatch-reviewed", 1)["acceptance"]["failures"]
    # Removing an approved function must leave an explicit retirement question.
    ledger = repo / "FLOW_APPROVALS.json"
    history = json.loads(ledger.read_text())
    selected = next(i for i in stale["manual_review"] if i["subject"] == function)
    history["approvals"][selected["id"]].update(kind="function", subject=function)
    write_json(ledger, history)
    helper.write_text("def replacement(name): return 1\n")
    retired = current_units()[function]
    assert retired["kind"] == "removed" and not retired["approval"]
    print(
        "PASS: independent discovery, separate repairs, prepared boundary, both trace directions, "
        "format-only run, raw correction, rollback, cycle, duplicate producer, unregistered script, "
        "pending/partial/complete manual decisions, stale decisions and non-waivable mismatch"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path)
    p.add_argument("--tools", type=Path, default=SOURCE / "workflow_tools")
    p.add_argument("--reports", type=Path)
    args = p.parse_args()
    if args.repo:
        exercise(args.repo.resolve(), args.tools.resolve(), args.reports.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "research"
            subprocess.run(["git", "init", "-q", repo], check=True)
            exercise(repo, args.tools, Path(tmp) / "reports")
