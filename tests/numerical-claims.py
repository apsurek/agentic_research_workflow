"""Exercise source-bound numerical claims and strict comparison failures."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
sys.path.insert(0, sys.argv[1] if len(sys.argv)>1 else str(source/"workflow_tools"))
import workspace
from research_review import read
from operations import fingerprint
from tex_dependencies import record
from numerical_claims import audit, discover

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name in ("memory","research","wiki"):
        subprocess.run(["git","init","-q",root/name],check=True)
    for name in ("tex-build","test_space","workflow_tools"):
        (root/name).mkdir()
    for name in ("AGENTS.md","WORKFLOW.md","PROJECT.md"):
        (root/name).write_text("fixture")
    cfg = read(source/"PROJECT.template.json")
    cfg["tex"]["targets"] = {"paper":dict(source="paper.tex", pdf="paper.pdf")}
    (root/"PROJECT.json").write_text(json.dumps(cfg))
    ws = workspace.Workspace.open(root)
    paper = ws.source("paper.tex")
    prose = "Effect $-0.125$; change 30.0\\%; p<0.05.\\label{tab:45} % 99\n"
    paper.write_text(prose)
    table = ws.source("values.csv")
    values = "id,estimate,change,mean,p\nA,-0.1251,0.12,0.4,0.049\n"
    table.write_text(values)
    token = record(ws, "paper", paper)
    def check():
        return read(Path(audit(ws, "paper", token)["path"]))
    first = check()
    assert first["counts"] == {"unresolved":3}, first
    ids = sorted(first["candidates"], key=lambda k:first["candidates"][k]["column"])
    def rule(formula, units, **fields):
        return dict(formula=formula, units=units, operands={
            k:dict(path="values.csv",sha256=fingerprint(table),key={"id":"A"},column=v)
            for k,v in fields.items()})
    rules = {ids[0]:rule("x","coefficient",x="estimate"),
             ids[1]:rule("x / m * 100","percent",x="change",m="mean"),
             ids[2]:rule("p","probability",p="p")}
    def register():
        ws.record("validation","claims/numerical.json").write_text(json.dumps(dict(version=1,targets={"paper":rules})))
    register()
    assert check()["counts"] == {"matched":3}
    for replacement, expected in [("0.05","discrepancy"),("NaN","blocked")]:
        table.write_text(values.replace("0.049",replacement))
        assert check()["counts"]=={"blocked":3}
        rules[ids[2]]=rule("p","probability",p="p")
        register()
        assert check()["candidates"][ids[2]]["status"]==expected
    table.write_text(values+values.splitlines(True)[1])
    rules[ids[2]]=rule("p","probability",p="p")
    register()
    assert "ambiguous" in check()["candidates"][ids[2]]["reason"]
    table.write_text(values)
    rules[ids[2]]=rule("p","probability",p="p")
    for invalid in ("x / 0","open(x)"):
        rules[ids[1]]=rule(invalid,"percent",x="change")
        register()
        assert check()["counts"]=={"blocked":1,"matched":2}
    paper.write_text("Other text.\n"+prose)
    try:
        check()
        raise AssertionError("stale trace accepted")
    except ValueError as e:
        assert "Rebuild" in str(e)
    token = record(ws,"paper",paper)
    assert not check()["stale"]
    paper.write_text(prose.replace("30.0","31.0"))
    token = record(ws,"paper",paper)
    assert len(check()["stale"])==3 and check()["counts"]=={"unresolved":3}
    assert first["counts"]=={"unresolved":3}
    print("PASS direct, negative, relative percent, strict inequality, drift, stale claims, ambiguity and unsafe expressions")

    from table_reviews import changes
    paper.write_text(r"""Outside 99. \begin{table*}\label{tab:one}
\begin{tabular}{lr}\input{panel}\end{tabular}
\begin{tabular}{lr}Second & 7\end{tabular}
\end{table*} See \ref{tab:one} and \ref{tab:one}.
% \begin{table} 999
\begin{longtable}{r}\label{tab:two} 8\end{longtable}
""")
    ws.source("panel.tex").write_text(r"\input{row}")
    cell = ws.source("row.tex")
    cell.write_text("First & 3\n")
    token = record(ws,"paper",paper)
    grouped = check()
    assert not grouped["table_issues"] and len(grouped["tables"]) == 2
    one = grouped["tables"]["tab:one"]
    assert len(one["cells"]) == 2 and len(one["sources"]) == 3, one
    assert len(grouped["tables"]["tab:two"]["cells"]) == 1 and len(grouped["candidates"]) == 4
    sibling = one["cells"][1]
    cell.write_text("First & 4\n")
    token = record(ws,"paper",paper)
    changed = check()
    delta = changes(grouped, changed)
    assert list(delta) == ["tab:one"] and len(delta["tab:one"]["edits"]) == 1
    edit = delta["tab:one"]["edits"][0]
    assert edit["previous"][0]["number"] == "3" and edit["current"][0]["number"] == "4"
    assert grouped["candidates"][sibling]["tables"] != changed["candidates"][sibling]["tables"]
    paper.write_text(r"\begin{table} 3")
    token = record(ws,"paper",paper)
    assert check()["table_issues"] and not check()["complete"]
    print("PASS nested table files, panels, repeated references, old/new cells, unrelated table, malformed TeX")

    from prose_reviews import changes as prose_changes
    sentence = ("The effect was 0.25 (SE 0.05,\n"
                r"CI [0.15, 0.35], $p<0.001$; see Table~\ref{tab:effect}).")
    second = "Another result, e.g. 4.5, differs."
    example = sentence+" "+second+"\n"+r"\begin{table}\label{tab:effect} 25 \end{table}"
    def scan(text):
        paper.write_text(text)
        trace = record(ws,"paper",paper)
        return read(Path(audit(ws,"paper",trace)["path"]))
    rules.clear()
    register()
    base = scan(example)
    group, other = sorted(base["prose"], key=lambda k:base["prose"][k]["line"])
    assert base["prose"][group]["wording"] == sentence
    assert len(base["prose"][group]["candidates"]) == 5
    assert base["prose"][other]["wording"] == second
    assert all(bool(c.get("tables")) != bool(c.get("prose")) for c in base["candidates"].values())
    for altered in [example.replace("0.05","0.06"),example.replace(" 25 "," 26 ")]:
        delta = prose_changes(base,scan(altered))
        assert list(delta) == [group] and delta[group]["status"] == "recheck", delta
    manual = {"Estimate":{"source":"paper.tex","wording":sentence+" "+second}}
    def override():
        ws.record("validation","claims/numerical.json").write_text(
            json.dumps(dict(version=1,targets={"paper":rules},prose={"paper":manual})))
    override()
    combined = scan(example)
    assert list(combined["prose"]) == ["Estimate"] and len(combined["prose"]["Estimate"]["candidates"])==6
    assert scan(example.replace("0.25","0.26"))["prose_issues"]
    manual["conflict"] = dict(source="paper.tex",wording=second)
    override()
    assert scan(example)["prose_issues"]
    manual.clear()
    override()
    simple = "The estimate was -0.125 and the p-value was 0.049."
    base = scan(simple)
    group, = base["prose"]
    a,b = base["prose"][group]["candidates"]
    rules[a] = rule("x","coefficient",x="estimate")
    rules[b] = rule("p","probability",p="p")
    override()
    assert scan(simple)["prose"][group]["complete"]
    rules[b]["formula"] = "p + 0.1"
    override()
    failed = scan(simple)["prose"][group]
    assert not failed["complete"] and failed["counts"]=={"matched":1,"discrepancy":1}
    print("PASS multiline claims, decimal/abbreviation boundaries, table drift, exact overrides, component discrepancy")
