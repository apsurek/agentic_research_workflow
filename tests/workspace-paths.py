"""Run with python3 -B tests/workspace-paths.py. No real project is used."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "workflow_tools"
sys.path.insert(0, str(TOOLS))
from workspace import Workspace, PROFILES, instructions, sections


def init(directory):
    subprocess.run(["git", "init", "-q", str(directory)], check=True)


class Paths(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name).resolve()
        self.root = self.parent / "project workflow"
        self.root.mkdir()
        self.repo = self.root / "research"
        for name in ("memory", "wiki", "research"):
            init(self.root / name)
        for name in ("workflow_tools", "tex-build", "test_space"):
            (self.root / name).mkdir()
        for name in PROFILES:
            (self.root / name).write_text("private")
            (self.repo / name).write_text("unrelated")
        self.config = json.loads((TOOLS.parent / "PROJECT.template.json").read_text())
        self.path = self.root / "PROJECT.json"
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.config))

    def test_instructions(self):
        local = "Keep rules verbatim.\n\n"
        old = instructions(canonical="v1", startup="commands", local=local)
        upgraded = instructions(**{**sections(old), "canonical": "v2"})
        self.assertEqual(sections(upgraded)["local"], local)
        self.assertEqual(instructions(**sections(upgraded)), upgraded)
        self.assertEqual(upgraded.count(local), 1)
        for bad in (old + "extra", old + old, old.replace("begin local", "begin startup")):
            self.assertRaises(ValueError, sections, bad)

    def test_discovery(self):
        nested = self.repo / "code"
        nested.mkdir()
        for directory in (self.root, self.repo, nested, self.root / "wiki"):
            w = Workspace.open(start=directory)
            self.assertEqual(w.profiles["PROJECT.json"], self.path)
            self.assertEqual(w.source("code"), nested)
            self.assertEqual(w.record("inventory", "a"), self.root / "memory/inventory/a")
        self.assertEqual(Workspace.open(self.root, repo=self.repo).root, self.root)
        self.assertRaises(ValueError, Workspace.open, self.root, repo=self.parent)
        self.assertRaises(ValueError, Workspace.open, start=self.parent)
        for name in PROFILES:
            self.assertEqual((self.repo / name).read_text(), "unrelated")

    def test_no_fallback(self):
        (self.repo / "PROJECT.json").write_bytes(self.path.read_bytes())
        self.path.unlink()
        self.assertRaises(ValueError, Workspace.open, start=self.repo)

    def test_configuration(self):
        for bad in ('{"x":1,"x":2}', '[]', '{"schema_version":1}', 'invalid'):
            self.path.write_text(bad)
            self.assertRaises(ValueError, Workspace.open, self.root)
        for location in ("../research", "/tmp", "validation/sub", ".", "configuration", ".git"):
            self.config["records"]["inventory"] = location
            self.save()
            self.assertRaises(ValueError, Workspace.open, self.root)

    def test_links(self):
        w = Workspace.open(self.root)
        (self.repo / "link").symlink_to(self.root / "memory")
        for name in ("link/file", "../x", ".git/config", "/tmp/a", "a/../b"):
            self.assertRaises(ValueError, w.source, name)
        (self.root / "memory/inventory").symlink_to(self.repo)
        self.assertRaises(ValueError, w.record, "inventory", "a")
        self.assertRaises(ValueError, Workspace.open, self.root)

    def test_ambiguous(self):
        for name in ("research", "memory", "wiki"):
            (self.parent / name).mkdir()
        self.assertRaises(ValueError, Workspace.open, start=self.repo)
        self.assertEqual(Workspace.open(self.root).root, self.root)

    def test_metadata(self):
        metadata = self.root / "wiki/.git"
        metadata.rename(self.parent / "metadata")
        metadata.symlink_to(self.repo / ".git")
        self.assertRaises(ValueError, Workspace.open, self.root)

    def test_nested_git(self):
        init(self.parent)
        self.assertRaises(ValueError, Workspace.open, self.root)

    def test_external(self):
        for name in ("inputs", "results"):
            (self.parent / name).mkdir()
        aliases = self.config["external"]
        aliases["data"] = dict(path=str(self.parent / "inputs"), access="input")
        aliases["pdf"] = dict(path=str(self.parent / "results"), access="output")
        self.save()
        w = Workspace.open(self.root)
        target = self.parent / "results/a.pdf"
        self.assertEqual(w.external("pdf:a.pdf", write=True), target)
        self.assertEqual(w.external(target, write=True), target)
        for bad in ("data:x", self.parent / "inputs/x", "unknown:x", "pdf:../x", self.repo):
            self.assertRaises(ValueError, w.external, bad, write=True)
        for bad in (self.repo, self.parent, self.parent / "inputs"):
            aliases["pdf"]["path"] = str(bad)
            self.save()
            self.assertRaises(ValueError, Workspace.open, self.root)


if __name__ == "__main__":
    unittest.main()
