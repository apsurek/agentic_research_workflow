"""Fingerprint disposable metadata and real runtimes without importing the package."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

tools = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"workflow_tools"
sys.path.insert(0, str(tools.resolve()))
import runtime_evidence as env

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    meta = root/"trialdep-1.dist-info"
    meta.mkdir()
    (meta/"METADATA").write_text("Metadata-Version: 2.1\nName: trialdep\nVersion: 1\n")
    (meta/"RECORD").write_text("trialdep.py,,\nexample.so,,\ntrialdep-1.dist-info/METADATA,,\n")
    (root/"trialdep.py").write_text("raise RuntimeError('must not import')\n")
    lib = root/"example.so"
    lib.write_bytes(b"fixture")
    sys.path.insert(0, str(root))
    spec = dict(runtime="python", packages=["trialdep"])
    before = env.capture(spec, [sys.executable])
    assert env.capture(spec) == before
    assert before["packages"]["trialdep"]["native"]["example.so"] == env.fingerprint(lib)
    lib.write_bytes(b"changed")
    after = env.capture(spec)
    assert env.changes(before,after) == {"packages":["trialdep"]}
    assert str(root) not in json.dumps(env.portable(after))
    for entry, cmd in [(dict(spec,libraries=["../invalid.so"]),None),(spec,["Rscript"]),
                       (dict(spec,packages=["missing-fixture-9105"]),None)]:
        try:
            env.capture(entry, cmd)
        except env.ERRORS:
            continue
        raise AssertionError(entry)
    print("PASS executable identity, native byte drift at unchanged version, portable export, missing and unsafe inputs")
    r = env.capture(dict(runtime="R", packages=["stats"]), ["Rscript"], True)
    assert r["packages"]["stats"]["version"] == r["installed_versions"]["stats"]
    assert r["native"] and r["executable_sha256"]
    assert env.capture(r["declaration"], inventory=True) == r
    print("PASS stable R runtime, package inventory, installed contents and native library hashes")
