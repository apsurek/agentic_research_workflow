"""Real two-step reruns and provisional output reports, using disposable evidence."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tools = Path(sys.argv[1]) if len(sys.argv) > 1 else source / "workflow_tools"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


mounted = "--processed" in sys.argv
if not mounted:
    subprocess.run([sys.executable, "-B", __file__, tools, "--processed"], check=True)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    ws = root / "project"
    repo = ws / "research"
    memory = ws / "memory"
    for name in ("memory", "wiki", "research"):
        subprocess.run(["git", "init", "-q", ws / name], check=True)
    for name in ("tex-build", "test_space", "workflow_tools"):
        (ws / name).mkdir()
    for name in ("PROJECT.md", "AGENTS.md", "WORKFLOW.md"):
        (ws / name).write_text("fixture")
    external = root / "external"
    external.mkdir()
    raw = external / "input.txt"
    raw.write_text("7")
    config = json.loads((source / "PROJECT.template.json").read_text())
    config["external"]["data"] = dict(path=str(external), access="input")
    write(ws / "PROJECT.json", config)
    os.environ["OMP_NUM_THREADS"] = "1"
    dep = repo / "version.txt"
    dep.write_text("1")
    (repo / "mid.txt").write_text("7")
    (repo / "result.txt").write_text("7")
    artifacts = dict(raw=dict(role="raw", mount="data", path="input.txt"),
                     mid=dict(role="generated", path="mid.txt"),
                     result=dict(role="generated", path="result.txt"))
    ops, steps = {}, {}
    units = {"library": {"version.txt": ["file"]}}
    for op, stage, inp, out, expression in [
        ("clean", "10_process_raw", "raw", "mid",
         f"int(open({str(raw)!r}).read()) + int(int(open('version.txt').read()) > 2)"),
        ("table", "40_exhibits", "mid", "result", "int(open('mid.txt').read())")]:
        path = "code/" + stage + "/001_" + op + ".py"
        (repo / path).parent.mkdir(parents=True)
        if op == "clean":
            expression += " + int(os.getenv('OMP_NUM_THREADS') == '7')"
        header = "import os\n" if op == "clean" else ""
        (repo / path).write_text(f"{header}open('{out}.txt','w').write(str({expression}))\n")
        units[op] = {path: ["import:os", "statement"] if header else ["statement"]}
        steps[op] = dict(script=path, inputs=[inp], outputs=[out], purpose=op,
                         command=[sys.executable, "-B", "{script}"], anchor="write")
        components = dict(input=["data:input.txt" if op == "clean" else "mid.txt"], implementation=[op])
        if op == "clean":
            components["dependency"] = ["library"]
        ops[op] = dict(description=op, components=components, outputs=[out+".txt"],
                       depends_on=[] if op == "clean" else ["clean"])
    intermediate = "mid.txt"
    trial = ws / "test_space"
    if mounted:
        processed = root / "processed"
        processed.mkdir()
        config["external"]["processed"] = dict(path=str(processed), access="output")
        write(ws / "PROJECT.json", config)
        mid = processed / "mid.txt"
        (repo / "mid.txt").rename(mid)
        for step in steps.values():
            script = repo / step["script"]
            script.write_text(script.read_text().replace("mid.txt", str(mid)))
        artifacts["mid"]["mount"] = "processed"
        intermediate = "processed:mid.txt"
        ops["clean"]["outputs"] = [intermediate]
        ops["table"]["components"]["input"] = [intermediate]
        write(trial / "acquisitions/data.json", {"trial": 100})
        write(trial / "pilot/results/mid.txt", 999)
        write(trial / "runs/clean.json", {"status": "ok"})
        (memory / "exploratory.md").write_text("Pilot reported 999. Follow up.")
    write(repo/"environment.json", dict(version=1, operations={
        k:dict(runtime="python", packages=[]) for k in steps}))
    write(memory/"inventory/PIPELINE.json", dict(schema_version=1, steps=steps,
          artifacts=artifacts, targets={"paper":["result"]}))
    write(memory/"inventory/operations/register.json", dict(version=2, units=units, operations=ops,
          outputs=[intermediate,"result.txt"], other={}, final_outputs=["result.txt"]))

    def run(tool, *args, expected=0):
        p = subprocess.run([sys.executable, "-B", tools/(tool+".py"), *args],
                           cwd=ws, text=True, capture_output=True)
        assert p.returncode == expected, (args, p.stderr, p.stdout[-900:])
        if args[0] == "status":
            assert p.stdout, p.stderr
        return p.stdout

    def status(expected):
        return json.loads(run("verification","status",expected=expected))

    caps = json.loads(run("verification","capabilities"))
    assert caps["edition"] == "base" and not caps["docker_required"] and not caps["pro_available"]
    assert caps["optional"] and set(caps["optional"].values()) == {"not_enabled"}
    initial_status = status(1)
    assert not initial_status["verified"] and initial_status["capabilities"] == caps
    group = ["--operation", "table"]
    template = json.loads(run("research_review","template",*group))
    notes = {k: dict.fromkeys(v,"Synthetic fixture") for k,v in template.items()}
    write(memory/"validation/reviews/test.json",notes)
    token = run("research_review","prepare",*group,"--notes","test.json").split("Review SHA-256 ")[1].strip()
    run("research_review","chat",token,"--reviewer","Fixture","--reply","APPROVE "+token,
        "--reference","synthetic")
    assert status(1)["final_review"]["result.txt"]["needs_review"]  # No run yet
    script = repo / steps["clean"]["script"]
    initial = script.read_bytes()
    script.write_bytes(initial + b"# unassigned\n")
    assert status(1)["coverage"]["unclaimed_fragments"]
    script.write_bytes(initial.replace(b"write(", b"write( "))
    assert status(1)["final_review"]["result.txt"]["needs_review"]
    script.write_bytes(initial)
    dep.write_text("2")
    assert status(1)["pending"]["library"] == ["clean","table"]
    if mounted:
        pipeline = "pipeline/scripts/pipeline"
        args = ["--repo", repo, "--target", "paper", "--mount", "data="+str(external),
                "--mount", "processed="+str(processed)]
        flag = "--researcher-production"
        run(pipeline, "plan", *args)
        body = script.read_text()
        script.write_text(body + f"\nopen({str(trial / 'pilot/results/mid.txt')!r}).read()\n")
        run(pipeline, "run", *args, flag, expected=1)
        script.write_text(body)
        config["external"]["processed"]["access"] = "input"
        write(ws / "PROJECT.json", config)
        run(pipeline, "run", *args, flag, expected=1)
        config["external"]["processed"]["access"] = "output"
        write(ws / "PROJECT.json", config)
        run(pipeline, "run", *args, expected=1)
        run(pipeline, "run", *args[:-1], "processed="+str(trial), flag, expected=1)
        run(pipeline, "run", *args[:-1], "processed="+str(external), flag, expected=1)
        run("verification","retest", expected=1)
        assert not (memory / "validation/runs/clean.json").exists()
        run("verification","retest", flag)
    else:
        run("verification","retest")
    assert status(0)["units"]["library"] == "renewed by identical rerun"
    if not mounted:
        previous = os.environ.get("OMP_NUM_THREADS")
        os.environ["OMP_NUM_THREADS"] = "3" if previous != "3" else "4"
        assert status(1)["pending"]["environment:clean"] == ["clean", "table"]
        run("verification", "retest")
        assert status(0)["environment_states"]["clean"] == "renewed by identical rerun"
        os.environ["OMP_NUM_THREADS"] = "7"
        run("verification", "retest", expected=1)
        assert (repo/"result.txt").read_text() == "8"
        assert status(1)["changes"]["table"]
        if previous is None:
            del os.environ["OMP_NUM_THREADS"]
        else:
            os.environ["OMP_NUM_THREADS"] = previous
        assert status(1)["operations"]["clean"]
        # Recreate receipts for the earlier reviewed environment.
        run("pipeline/scripts/pipeline","run","--repo",repo,"--target","paper",
            "--mount","data="+str(external))
        assert status(0)["verified"]
        print("PASS environment drift, dependent renewal, changed output and stale receipt rejection")
    strict = ["report","--mode","fully-verified","--output","result.txt"]
    def publication(expected=1, extra=()):
        return json.loads(run("verification", *strict, *extra, expected=expected).split("\n",1)[1])
    assert "datasets" in publication()["publication_readiness"]["blockers"]
    run("verification", "report", "--mode", "working-paper", "--output", "result.txt")
    write(repo/"data-register.json", dict(version=1, datasets={}, non_data={
        "data:input.txt": "Scalar fixture", intermediate: "Scalar fixture", "result.txt": "Scalar result"}))
    probe = repo / "unassigned.py"
    probe.write_text("open('untracked.csv')\n")
    assert "static_dependencies" in publication()["publication_readiness"]["blockers"]
    run("verification", "report", "--mode", "working-paper", "--output", "result.txt")
    probe.write_text("unused = 1\n")
    assert "code_use" in publication()["publication_readiness"]["blockers"]
    run("verification", "report", "--mode", "working-paper", "--output", "result.txt")
    probe.unlink()
    waiting = publication()
    ready = waiting["publication_readiness"]
    assert ready["status"] == "awaiting-researcher", waiting["static_dependencies"]
    decision = ["--reviewer","Fixture","--reference","synthetic",
                "--scientific-reply","APPROVE SCIENCE "+ready["review_sha256"]]
    assert "Require exact" in subprocess.run(
        [sys.executable,"-B",tools/"verification.py",*strict,*decision[:-1],"APPROVE"],
        cwd=ws,text=True,capture_output=True).stderr
    approved = publication(0, decision)
    assert approved["verified"] and not approved["circulation_authorized"]
    assert approved["capabilities"] == caps
    from hashlib import sha256
    prior = sha256((json.dumps(approved,sort_keys=True,indent=2)+"\n").encode()).hexdigest()
    compact = publication(0, ["--summary","--since",prior])
    assert compact["verified"] and not compact["agent_tasks"]
    assert not compact["comparison"]["changed_evidence"]
    assert not compact["researcher"]["scientific_approval_due"]
    assert (memory/"validation/deliverables"/(compact["report_sha256"]+".json")).exists()
    print("PASS compact comparison preserves existing scientific approval")
    assert not caps["optional"].keys() & approved["checks"].keys()
    packet = memory/"validation/publication/reviews"/(ready["review_sha256"]+".json")
    assert "capabilities" not in json.loads(packet.read_bytes())
    print("PASS Base scientific approval independent of optional Pro capabilities")
    assert publication(0)["publication_readiness"]["scientific_approval"]
    if mounted:
        before = status(0)
        shutil.rmtree(trial)
        trial.mkdir()
        assert status(0) == before
        assert publication(0)["publication_readiness"]["scientific_approval"]
        receipt = memory / "validation/runs/clean.json"
        prior = receipt.read_bytes()
        receipt.unlink()
        assert not status(1)["verified"]
        write(receipt, dict(json.loads(prior), researcher_production=False))
        assert not status(1)["verified"]
        receipt.write_bytes(prior)
        mid.write_text("changed")
        assert intermediate in status(1)["changes"]["table"]
        mid.unlink()
        (repo / "result.txt").unlink()
        assert not status(1)["verified"]
        run(pipeline, "run", *args, flag)
        assert mid.read_text() == (repo / "result.txt").read_text() == "7"
        assert raw.read_text() == "7" and not list(trial.iterdir())
        assert status(0)["verified"]
        register = memory / "inventory/operations/register.json"
        broken = json.loads(register.read_bytes())
        broken["operations"]["clean"]["outputs"] = []
        write(register, broken)
        run(pipeline, "run", *args, flag, expected=1)
        broken["operations"]["clean"]["outputs"] = [intermediate]
        broken["operations"]["table"]["outputs"].append(intermediate)
        write(register, broken)
        assert intermediate in status(1)["coverage"]["multiple_producers"]
        run(pipeline, "run", *args, flag, expected=1)
        print("PASS external producer, research-local result, drift, regeneration and empty trial space")
        sys.exit(0)
    receipt = memory/"validation/runs/table.json"
    original = receipt.read_bytes()
    write(receipt, dict(json.loads(original), status="failed"))
    assert "execution" in publication()["publication_readiness"]["blockers"]
    receipt.write_bytes(original)
    assert publication(0)["verified"]
    legacy = json.loads(original)
    legacy.pop("execution_sha256")
    write(receipt, legacy)
    assert "execution" in publication()["publication_readiness"]["blockers"]
    receipt.write_bytes(original)
    print("PASS exact scientific approval, receipt drift, circulation separation")
    dep.write_text("bad")
    run("verification","retest",expected=1)
    assert (repo/"result.txt").read_text()=="7" and status(1)["pending"]
    dep.write_text("3")
    run("verification","retest",expected=1)
    assert (repo/"result.txt").read_text()=="8"
    assert "result.txt" in status(1)["changes"]["table"]
    assert not publication()["publication_readiness"]["scientific_approval"]
    dep.write_text("1")
    for name in ("mid.txt","result.txt"):
        (repo/name).write_text("7")
    raw.write_text("9")
    changed = status(1)
    assert "data:input.txt" in changed["changes"]["table"] and changed["units"]["clean"]=="approved"
    for mode in ("draft","work-in-progress","working-paper","fully-verified"):
        run("verification","report","--mode",mode,"--output","result.txt",expected=int(mode=="fully-verified"))
    reports = [json.loads(p.read_text()) for p in (memory/"validation/deliverables").glob("*.json")]
    assert all(not r["circulation_authorized"] and r["capabilities"] == caps for r in reports)
    assert {r["mode"] for r in reports if not r["verified"]} == {
        "draft","work-in-progress","working-paper","verification-blocked"}
    print("PASS dependency reruns, identical renewal, different bytes, external drift and provisional reports")

    # Restore the inputs before replaying the Stage 9 false positive.
    raw.write_text("7")
    pipeline = "pipeline/scripts/pipeline"
    def rerun():
        run(pipeline, "run", "--repo", str(repo), "--target", "paper", "--mount", "data="+str(external))

    def approve_current():
        template = json.loads(run("research_review","template",*group))
        write(memory/"validation/reviews/test.json",
              {k:dict.fromkeys(v,"Fixture reassessment") for k,v in template.items()})
        token = run("research_review","prepare",*group,"--notes","test.json").split("Review SHA-256 ")[1].strip()
        run("research_review","chat",token,"--reviewer","Fixture","--reply","APPROVE "+token,
            "--reference","synthetic")

    # Create successful receipts for 7 with version 2.
    dep.write_text("2")
    rerun()
    dep.write_text("3")
    approve_current()
    assert (repo/"result.txt").read_text()=="7"
    assert status(1)["final_review"]["result.txt"]["needs_review"]
    stale = publication()
    assert set(stale["execution"]["issues"]) == {"clean","table"}
    assert "execution" in stale["publication_readiness"]["blockers"]
    decision[-1] = "APPROVE SCIENCE "+stale["publication_readiness"]["review_sha256"]
    refused = subprocess.run([sys.executable,"-B",tools/"verification.py",*strict,*decision],
                             cwd=ws,capture_output=True,text=True)
    assert refused.returncode and "Resolve verification blockers" in refused.stderr
    rerun()
    assert (repo/"result.txt").read_text()=="8"
    assert not publication()["verified"]  # The reviewer saw 7.
    approve_current()
    assert publication()["publication_readiness"]["status"]=="awaiting-researcher"

    # Editing any upstream unit must also invalidate the downstream receipt,
    # even when all data, scripts and output bytes remain unchanged.
    register = memory/"inventory/operations/register.json"
    spec = json.loads(register.read_bytes())
    for role in ("helper","configuration","invocation"):
        spec["operations"]["clean"]["components"][role] = [role]
        spec["units"][role] = {role+".txt":["file"]}
        (repo/(role+".txt")).write_text("one")
    write(register,spec)
    rerun()
    approve_current()
    assert status(0)["verified"]
    for role in ("helper","configuration","invocation"):
        (repo/(role+".txt")).write_text("two")
        approve_current()
        assert set(publication()["execution"]["issues"])=={"clean","table"}
        rerun()
        assert status(0)["verified"]
    print("PASS reapproval blocked for stale 7, rerun produced 8, transitive component drift")

    # Simulate an edit between execution and recording the outputs.
    manifest = memory/"inventory/PIPELINE.json"
    plan = json.loads(manifest.read_bytes())
    plan["steps"]["clean"]["checks"] = [[sys.executable, "-c",
        "open('version.txt','w').write('4')"]]
    write(manifest, plan)
    (repo/"mid.txt").write_text("previous")
    failed = subprocess.run([sys.executable,"-B",tools/(pipeline+".py"),"run","--repo",repo,
                             "--step","clean","--mount","data="+str(external)],cwd=ws,
                            capture_output=True,text=True)
    assert failed.returncode and "execution inputs changed during run" in failed.stderr, failed
    assert (repo/"mid.txt").read_text()=="previous"
    assert json.loads((memory/"validation/runs/clean.json").read_bytes())["status"]=="failed"
    print("PASS mid-run dependency drift blocked and prior output restored")
