"""Run against a disposable installation only, or create an isolated fixture."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

source = Path(__file__).resolve().parents[1]


def exercise(root, tools, raw):
    def run(*args, fail=None):
        result = subprocess.run([sys.executable, "-B", tools / "acquisition.py", *args],
                                cwd=root, text=True, capture_output=True)
        if fail:
            assert result.returncode and fail in result.stderr, result
        else:
            assert not result.returncode, result
        return result.stdout.split()[-1] if result.stdout else None

    profile = root / "PROJECT.json"
    old = profile.read_bytes()
    config = json.loads(old)
    raw.mkdir()
    config["external"]["raw"] = dict(path=str(raw), access="input")
    profile.write_text(json.dumps(config))
    try:
        stage = root / "test_space/acquisitions/example"
        stage.mkdir(parents=True)
        blocked = subprocess.run([sys.executable, "-B", tools / "pipeline/scripts/pipeline.py",
                                  "inventory", "--mount", f"raw={stage}"],
                                 cwd=root / "research", capture_output=True, text=True)
        assert blocked.returncode and "exclude test_space" in blocked.stderr, blocked
        data = stage / "survey.zip"
        data.write_bytes(b"publisher bytes")
        prepare = ["prepare", "--dataset", "example", "--publisher", "Fixture",
                   "--source", "https://example.org/survey.zip", "--method", "direct",
                   "--retrieved", "2026-01-01T00:00:00Z", "--rights", "fixture", "--filename"]
        run(*prepare, "../survey.zip", fail="single original")
        key = run(*prepare, data.name)
        assert not list(raw.iterdir())
        promote = ["promote", key, "--raw", raw, "--confirm-original"]
        run(*promote[:-1], fail="confirm-original")
        run(*promote[:3], raw.parent / "processed", promote[-1], fail="exact registered")
        data.write_bytes(b"edited")
        run(*promote, fail="changed since review")
        assert not list(raw.iterdir())
        data.unlink()
        data.symlink_to(profile)
        run(*promote, fail="canonical")
        data.unlink()
        data.write_bytes(b"publisher bytes")
        receipt = run(*promote)
        records = root / "memory/inventory/acquisitions"
        info = json.loads((records / (receipt + ".json")).read_bytes())
        original = raw / info["path"]
        assert info["manifest"] == key and original.read_bytes() == data.read_bytes()
        inode = original.stat().st_ino
        run(*promote)
        assert original.stat().st_ino == inode
        data.write_bytes(b"publisher update")
        promote[1] = run(*prepare, data.name)
        run(*promote)
        assert len(list(raw.rglob(data.name))) == 2 and original.read_bytes() == b"publisher bytes"
        (records / (promote[1] + ".json")).write_text("{}")
        run(*promote, fail="Changed manifest")
        print("PASS raw promotion, receipt, versioning, duplicate, changed bytes, tamper, links and scope")
    finally:
        profile.write_bytes(old)


with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp).resolve()
    if len(sys.argv) > 1:
        installed = Path(sys.argv[1]).resolve()
        exercise(installed.parent, installed, tmp / "raw")
    else:
        root = tmp / "workspace"
        root.mkdir()
        for folder in ("test_space", "workflow_tools", "tex-build"):
            (root / folder).mkdir()
        for folder in ("research", "memory", "wiki"):
            subprocess.run(["git", "init", "-q", root / folder], check=True)
        for name in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md"):
            (root / name).write_text("fixture")
        (root / "PROJECT.json").write_bytes((source / "PROJECT.template.json").read_bytes())
        exercise(root, source / "workflow_tools", tmp / "raw")
