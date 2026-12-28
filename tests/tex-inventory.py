"""Exercise the installed inventory entry point and verify read-only repeatability."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


SCRIPT = Path(__file__).resolve().parents[1] / "workflow_tools/build-tex/scripts/inventory_tex.py"


def snapshot(repo):
    files = {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(repo).parts}
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", "-C", repo, *args])
    return files, git("show-ref"), git("status", "--porcelain=v1", "-z"), (repo / ".git/index").read_bytes()


def inspect(repo, accepted, pending):
    args = ["python3", SCRIPT, repo, "--accepted", accepted, "--pending", pending]
    before = snapshot(repo)
    report = subprocess.check_output(args, text=True)
    assert subprocess.check_output(args, text=True) == report
    assert snapshot(repo) == before
    return report


def synthetic(repo):
    repo.mkdir()
    def git(*args):
        subprocess.run(["git", "-C", repo, *args], check=True, stdout=subprocess.DEVNULL)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Inventory test")
    git("config", "user.email", "test@example.invalid")
    ws = repo.parent
    for folder in ("wiki", "memory"):
        subprocess.run(["git", "init", "-q", ws / folder], check=True)
    for folder in ("test_space", "tex-build", "workflow_tools"):
        (ws / folder).mkdir()
    for name in ("AGENTS.md", "WORKFLOW.md"):
        (ws / name).write_text("fixture")
    targets = {}
    for name in ["manuscript", "appendix"]:
        (repo / name).mkdir()
        source = name + "/draft.tex"
        (repo / source).write_text("source")
        targets[name] = dict(source=source, pdf=name + "/draft.pdf")
    (repo / "paper.docx").write_bytes(b"word fixture")
    (ws / "PROJECT.md").write_text("## TeX targets\n| Target ID | Role | Authoritative draft |\n"
                                    "| manuscript | Paper | paper.docx |\n| appendix | Supplement | appendix/draft.tex |\n")
    config = json.loads((SCRIPT.parents[3] / "PROJECT.template.json").read_text())
    config["tex"]["targets"] = targets
    profile = ws / "PROJECT.json"
    (repo / "PROJECT.json").write_text("unrelated")
    profile.write_text(json.dumps(config))
    (repo / "manuscript/draft.aux").write_bytes(b"\\relax\n")
    (repo / "appendix/draft.log").write_text("research log")
    git("add", ".")
    git("commit", "-qm", "base")
    git("switch", "-qc", "pending")
    (repo / "alternate.tex").write_text("alternative")
    git("add", "alternate.tex")
    git("commit", "-qm", "pending")
    git("switch", "-q", "main")
    (repo / "appendix/draft.tex").unlink()
    report = inspect(repo, "main", "pending")
    for value in ("manuscript authoritative draft", "appendix authoritative draft",
                  "REVIEW: pending-only", "Review repeated filename draft.tex", "Supported: 1; ambiguous: 1"):
        assert value in report, value
    for path in ("appendix/draft.tex", "appendix/draft.pdf"):
        section = report.split("\n" + path + "  [")[1].split("\n\n")[0]
        assert "working tree: missing" in section
    assert report.splitlines()[-1] == "git --literal-pathspecs rm --cached -- manuscript/draft.aux"
    config["tex"]["targets"] = {}
    profile.write_text(json.dumps(config))
    assert "explicitly empty" in inspect(repo, "main", "pending")
    profile.unlink()
    result = subprocess.run(["python3", SCRIPT, repo, "--accepted", "main"], capture_output=True)
    assert result.returncode and b"workspace profile" in result.stderr


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        synthetic(Path(directory).resolve() / "research")
    print("Synthetic inventory and read-only checks passed")
