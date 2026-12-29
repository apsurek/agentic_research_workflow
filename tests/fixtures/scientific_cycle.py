"""One installed synthetic project, from raw input to a reviewed paper."""
import json
import subprocess
import sys
from pathlib import Path


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def snapshot(repo):
    return {str(p.relative_to(repo)): (p.lstat().st_mode, p.read_bytes() if p.is_file() else None)
            for p in repo.rglob("*")}


def exercise(root, benchmark):
    from workspace import Workspace
    from operations import fingerprint
    from research_review import read
    from verification import evaluate, report_for, retest
    from interpretations import review
    from numerical_claims import audit

    tools = root/"workflow_tools"
    repo = root/"research"
    memory = root/"memory"
    external = root.parent/"data"
    external.mkdir()
    raw = external/"raw.txt"
    raw.write_text("0.5")
    config = read(root/"PROJECT.json")
    config["external"]["data"] = dict(path=str(external), access="input")
    write(root/"PROJECT.json", config)
    ws = Workspace.open(root)

    def run(script, *args):
        proc = subprocess.run([sys.executable, "-B", tools/script, *args], cwd=root,
                              capture_output=True, text=True)
        assert not proc.returncode, (script, proc.stderr, proc.stdout[-800:])
        return proc.stdout

    steps, ops, units = {}, {}, {}
    artifacts = {"data":dict(role="raw", mount="data", path="raw.txt")}
    dep = repo/"version.txt"
    dep.write_text("1")
    units["library"] = {dep.name:["file"]}
    artifacts["registry"] = dict(role="raw",path="data-register.json")
    numeric = dict(type="number", units="share", description="Observed share",
                   nullable=False, use="published_field")
    write(repo/"data-register.json",dict(version=1,datasets=dict(
        raw=dict(root="data",path="raw.txt",primary_key=[],fields={"b":numeric}),
        results=dict(root="research",path="results.csv",producer="estimate",primary_key=["id"],
                     fields={"id":dict(numeric,type="string",description="ID",units="identifier"),"b":numeric})),
        non_data={"data-register.json":"Dataset paths","figure.svg":"Figure","paper.pdf":"Manuscript","table.tex":"Table"}))
    write(repo/"environment.json",dict(version=1,operations={
        op:dict(runtime="python", packages=[]) for op in ("estimate","render","draw")}))
    resolver = """import json
import sys
from pathlib import Path
def data_path(key, *, producer=None):
    entry = json.loads(Path("data-register.json").read_text())["datasets"][key]
    root = {"research":Path.cwd(), "data":Path(sys.argv[-1]).resolve().parent}[entry["root"]]
    return root / entry["path"]
"""
    for op, path, inp, output, body in [
        ("estimate","code/10_process_raw/001_estimate.py","data","results.csv",
         """open(data_path('results', producer='estimate'),'w').write('id,b\\nx,' + open(data_path('raw')).read() + '\\n')"""),
        ("render","code/40_exhibits/001_render.py","estimate","table.tex",
         r"""open('table.tex','w').write('\\begin{table}\\label{tab:a} ' + open(data_path('results')).read().split(',')[-1].strip() + '\\end{table}\n')"""),
        ("draw","code/40_exhibits/002_draw.py","estimate","figure.svg",
         """open('figure.svg','w').write('<svg xmlns="http://www.w3.org/2000/svg"><rect height="10" width="%s"/></svg>' % (100*float(open(data_path('results')).read().split(',')[-1]) + (int(open('version.txt').read())>2)))""")]:
        script = repo/path
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(resolver+body+"\n")
        units[op] = {path:["import:json","import:sys","import:pathlib","definition:data_path","statement"]}
        artifacts[op+"out"] = dict(role="generated",path=output)
        source = "data" if inp=="data" else inp+"out"
        steps[op] = dict(script=path, inputs=[source,"registry"], outputs=[op+"out"], purpose=op,
                         command=[sys.executable,"-B","{script}"]+([str(raw)] if inp=="data" else []), anchor="write")
        components = dict(input=["data:raw.txt" if inp=="data" else "results.csv","data-register.json"],implementation=[op])
        if op=="draw":
            components["dependency"] = ["library"]
        ops[op] = dict(description=op, components=components, outputs=[output],
                       depends_on=[] if inp=="data" else [inp])
    units["manuscript"] = {"paper.tex":["file"]}
    ops["paper"] = dict(description="Compile", components=dict(implementation=["manuscript"],
                        input=["table.tex"]), outputs=["paper.pdf"], depends_on=["render"])
    write(ws.record("inventory","PIPELINE.json"),dict(schema_version=1,steps=steps,
          artifacts=artifacts,targets={"paper":["renderout","drawout"]}))
    write(ws.record("inventory","operations/register.json"),dict(version=2, units=units,
          operations=ops, outputs=["results.csv","table.tex","figure.svg","paper.pdf"],
          final_outputs=["paper.pdf","figure.svg"], other={}))
    sys.path.insert(0,str(tools/"pipeline/scripts"))
    from pipeline import Pipeline, execute
    flow = Pipeline(repo)
    def regenerate():
        execute(flow, list(steps), {"data":external}, ws.record("validation","runs"))
    regenerate()
    assert (repo/"figure.svg").read_text().endswith('width="50.0"/></svg>')
    run("build-tex/scripts/build_tex.py","paper")
    initial, = ws.record("validation","deliverables").glob("*.json")
    trace = read(initial)["dependency_traces"]["paper"]
    assert not read(initial)["dependency_issues"], read(initial)["dependency_issues"]
    baseline = snapshot(repo)
    run("provenance/scripts/link_map.py","--repo",repo,"assign","--target","paper",
        "--label","tab:a","--input","results.csv","--output","table.tex")
    assert ws.record("provenance","proposals/EXHIBIT_LINKS.proposed.json").exists()
    def approve(*names):
        args = [a for name in names for a in ("--operation",name)]
        template = json.loads(run("research_review.py","template",*args))
        notes = {k:dict.fromkeys(v,"Fixture: trace the observed half share and its rendering") for k,v in template.items()}
        filename = "-".join(names)+".json"
        write(ws.record("validation","reviews/"+filename),notes)
        token = run("research_review.py","prepare",*args,"--notes",filename).split("Review SHA-256 ")[1].strip()
        run("research_review.py","chat", token,"--reviewer","Synthetic","--reference","fixture",
            "--reply","APPROVE "+token)
    approve("paper","draw")
    state, _ = evaluate(ws)
    assert state["verified"], state
    numbers = read(Path(audit(ws,"paper",trace)["path"]))
    assert len(numbers["tables"]) == len(numbers["prose"]) == 1
    operand = dict(path="results.csv",sha256=fingerprint(repo/"results.csv"),key={"id":"x"},column="b")
    rules = {k:dict(formula="b",units="share",operands={"b":operand}) for k in numbers["candidates"]}
    write(ws.record("validation","claims/numerical.json"),dict(version=1, targets=dict(paper=rules)))
    numbers = audit(ws,"paper",trace)
    assert numbers["counts"] == {"matched":2}, numbers
    coverage = {name:dict(sha256=sha, claims=["Half"] if name=="paper.tex" else [],
                review="Checked all text and the single descriptive exhibit.")
                for name,sha in numbers["sources"].items()}
    claim = dict(source="paper.tex",wording="The observed share was 0.5.",
                 evidence=["results.csv"],numerical=list(rules))
    write(ws.record("validation","claims/interpretations.json"),dict(version=1,
          targets=dict(paper=dict(claims=dict(Half=claim),coverage=coverage))))
    def inspect():
        return review(ws,"paper",numbers,"Half")
    question = dict(status="disputed",analysis="The estimate describes this observed sample.",
                    objection="This may imply a population parameter.",
                    alternative="Restrict the statement to the observed sample.")
    review(ws,"paper",numbers,"Half",question,inspect()["digest"])
    def report(decision=None):
        return report_for(ws,"fully-verified",["paper.pdf","figure.svg"],{"paper":trace},decision)
    disputed = report()
    assert disputed["publication_readiness"]["blockers"] == ["paper/interpretations"], disputed["publication_readiness"]
    assert disputed["integrated_review"]["summary"]["researcher"]["interpretations"] == ["paper/Half"]
    ticket = inspect()
    answer = dict(status="retained", reviewer="Synthetic", reference="fixture", meaning="Sample only.",
                  support="The export shows half.", response="I make no population inference.",
                  attestation=ticket["researcher_attestations"]["retained"])
    review(ws,"paper",numbers,"Half",answer,ticket["digest"],True)
    waiting = report()
    assert waiting["benchmarks"]["paper"]["comparisons"]["tab:a"]["reference"] == benchmark
    ready = waiting["publication_readiness"]
    assert ready["status"]=="awaiting-researcher", waiting
    assert waiting["integrated_review"]["summary"]["researcher"]["scientific_approval_due"]
    approved = report(dict(reply="APPROVE SCIENCE "+ready["review_sha256"],
                           reviewer="Synthetic", reference="fixture"))
    assert approved["verified"] and not approved["circulation_authorized"]
    assert snapshot(repo) == baseline
    protected = {p:p.read_bytes() for p in memory.rglob("*.json")
                 if "runs" not in p.relative_to(memory).parts and ".git" not in p.parts}
    dep.write_text("2")
    assert evaluate(ws)[0]["pending"] == {"library":["draw"]}
    assert retest(ws) and evaluate(ws)[0]["verified"]
    assert report()["publication_readiness"]["status"]=="awaiting-researcher"
    raw.write_text("0.6")
    regenerate()
    drift = report()
    assert not drift["verified"] and "data:raw.txt" in drift["changes"]["estimate"]
    assert "data:raw.txt" in drift["integrated_review"]["summary"]["investigate_first"]["changed_evidence"]
    assert not drift["benchmarks"]["paper"]["complete"]
    assert drift["final_review"]["paper.pdf"]["needs_review"] and drift["final_review"]["figure.svg"]["needs_review"]
    raw.write_text("0.5")
    regenerate()
    script = repo/steps["draw"]["script"]
    script.write_text(script.read_text().replace("100*","90*"))
    state = evaluate(ws)[0]
    assert state["operations"]["draw"] and not state["operations"]["paper"]
    regenerate()
    approve("draw")
    assert evaluate(ws)[0]["verified"]
    assert not report()["verified"]
    assert inspect()["history"][-1]["decision"] == answer
    changed = [str(p) for p, data in protected.items() if p.read_bytes() != data]
    assert not changed, changed
    assert snapshot(repo).keys() == baseline.keys()
    standalone = root.parent/"standalone"
    # Temporarily detach only the synthetic checkout from its management tree.
    before = snapshot(repo)
    repo.rename(standalone)
    try:
        assert snapshot(standalone) == before
        allowed = {"data-register.json","environment.json","paper.tex","results.csv","table.tex","version.txt","figure.svg","paper.pdf"}
        allowed.update(step["script"] for step in steps.values())
        assert {str(p.relative_to(standalone)) for p in standalone.rglob("*")
                if p.is_file() and ".git" not in p.parts} == allowed
        for name in allowed - {"paper.pdf"}:
            text = (standalone/name).read_text()
            assert str(root.parent) not in text and "workflow-reference" not in text
        for op, step in steps.items():
            subprocess.run([sys.executable,"-I","-B",step["script"]]+([raw] if op=="estimate" else []),
                           cwd=standalone, check=True)
        out = root.parent/"independent-output"
        out.mkdir()
        subprocess.run(["latexmk","-norc","-pdf","-halt-on-error",f"-outdir={out}","paper.tex"],
                       cwd=standalone, check=True, stdout=subprocess.PIPE)
        subprocess.run(["pdfinfo",out/"paper.pdf"], check=True, stdout=subprocess.PIPE)
        assert snapshot(standalone) == before
    finally:
        standalone.rename(repo)
    print("PASS integrated scientific review, private records, selective renewal and historical preservation")
