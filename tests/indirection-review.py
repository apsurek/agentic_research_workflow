"""Exercise human resolution, invalidation and non-waivable registration gaps."""
import json
import os
from pathlib import Path
import pty
import select
import time
import shutil
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]
tools = source / "workflow_tools"
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name in ("memory", "wiki", "research"):
        subprocess.run(["git", "init", "-q", root/name], check=True)
    for name in ("workflow_tools", "tex-build", "test_space"):
        (root/name).mkdir()
    for name in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md"):
        (root/name).write_text("fixture")
    shutil.copyfile(source/"PROJECT.template.json", root/"PROJECT.json")
    repo = root/"research"
    code = repo/"analysis.py"
    code.write_text("methods[key](panel)\nimportlib.import_module(package)\n")
    helper = repo/"helper.py"
    helper.write_text("estimate(panel)\n")
    (repo/"result.txt").write_text("fixture")
    (repo/"data-register.json").write_text('{"version":1,"datasets":{},"non_data":{"result.txt":"report"}}')
    spec = dict(version=2, outputs=["result.txt"], final_outputs=["result.txt"], other={},
                operations={"fit":dict(description="Estimate",outputs=["result.txt"],depends_on=[],
                    components=dict(implementation=["code"], helper=["helper"]))},
                units={"code":{"analysis.py":["statement","statement#2"]},
                       "helper":{"helper.py":["statement"]}})
    folder = root/"memory/inventory/operations"
    folder.mkdir(parents=True)
    (folder/"register.json").write_text(json.dumps(spec))
    def run(tool, *args, rc=0):
        p = subprocess.run([sys.executable,tools/tool,"--workspace",root,*args],
                           capture_output=True,text=True)
        assert p.returncode == rc, (p.stderr,p.stdout[-400:])
        return p.stdout
    def check(rc=1):
        return json.loads(run("static_dependencies.py","--strict",rc=rc))
    review = ["indirection_review.py","--operation","fit","--targets","helper.estimate and math",
              "--rationale","The reviewed dispatch table selects the recorded estimator only."]
    assert check()["unresolved"] == 3
    token = run(*review).split()[-1]
    options = ["--reviewer","Fixture","--reference","test chat","--reply"]
    run(*review,*options,"APPROVE",rc=1)
    helper.write_text("estimate(other)\n")
    run(*review,*options,"APPROVE INDIRECT "+token,rc=1)
    helper.write_text("estimate(panel)\n")
    run(*review,*options,"APPROVE INDIRECT "+token)
    result = check(0)
    assert len(result["findings"]) == 3 and all(f["reviewed_issue"] for f in result["findings"])
    assert result["indirection_decisions"]["fit"]["reference"] == "test chat"
    path = next((root/"memory/validation/indirection/decisions").glob("*.json"))
    original = path.read_bytes()
    path.write_text(json.dumps(dict(json.loads(original),rationale="changed")))
    assert not check()["complete"]
    path.write_bytes(original)
    helper.write_text("estimate(other)\n")
    assert check()["unresolved"] == 3
    token = run(*review).split()[-1]
    master, slave = pty.openpty()
    try:
        with subprocess.Popen([sys.executable,tools/review[0],"--workspace",root,*review[1:],
                               "--reviewer","Fixture","--interactive"], stdin=slave,
                              stdout=slave, stderr=slave) as proc:
            output = b""
            deadline = time.monotonic() + 30
            sent = False
            while proc.poll() is None:
                if time.monotonic() > deadline:
                    proc.kill()
                    raise AssertionError(output[-500:])
                if select.select([master], [], [], 0.2)[0]:
                    output += os.read(master, 8192)
                if not sent and b"or cancel:" in output:
                    os.write(master, ("APPROVE INDIRECT "+token+"\n").encode())
                    sent = True
            assert proc.returncode == 0 and sent, output[-500:]
    finally:
        os.close(master)
        os.close(slave)
    assert check(0)["indirection_decisions"]["fit"]["reference"] == "interactive terminal"
    code.write_text("methods[key](panel)\nopen('hidden.csv')\n")
    token = run(*review).split()[-1]
    run(*review,*options,"APPROVE INDIRECT "+token)
    result = check()
    assert result["unresolved"] == 1 and result["findings"][-1]["issue"] == "bypasses dataset resolver"
    print("PASS grouped chat, CLI, evidence drift, stale replies, edited record and direct bypass")
