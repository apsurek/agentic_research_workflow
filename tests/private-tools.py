"""Exercise installed management tools without any real research or literature."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1]


def run(*args, cwd=None, error=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if error:
        assert result.returncode and error in result.stderr, result
    else:
        assert not result.returncode, result
    return result.stdout.strip()


def tree(root):
    return {str(p.relative_to(root)): (p.lstat().st_mode, p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def exercise(tmp):
    bare = tmp / "uninstalled/research"
    bare.mkdir(parents=True)
    run("git", "init", "-q", bare)
    (bare / "PROJECT.json").write_text('{"project":"unrelated"}')
    (bare / ".gitignore").write_text("audit/\n")
    (bare / "audit").mkdir()
    (bare / "audit/existing").write_text("preserve")
    before = tree(bare)
    pipeline = SOURCE / "workflow_tools/pipeline/scripts/pipeline.py"
    adopt = SOURCE / "workflow_tools/provenance/scripts/adopt.py"
    for command in ([pipeline, "inventory", "--repo", bare],
                    [pipeline, "approve", "--repo", bare, "--finding", "x", "--reviewer", "fixture"],
                    [adopt, bare, "--out", bare / "audit"],
                    [adopt, bare, "--out", bare / "audit", "--approve", "x", "--reviewer", "fixture"]):
        run(sys.executable, "-B", *command, cwd=bare, error="installed workspace")
        assert tree(bare) == before
    print("PASS uninstalled inventory and adoption refusal including ignored files and Git")
    root = tmp / "private workspace"
    root.mkdir()
    repo = root / "research"
    for name in ("research", "memory", "wiki"):
        run("git", "init", "-qb", "main", root / name)
    for name in ("test_space", "tex-build", "research/code"):
        (root / name).mkdir()
    tools = root / "workflow_tools"
    shutil.copytree(SOURCE / "workflow_tools", tools)
    trial = [sys.executable, tools / "new-trial.py"]
    wiki = [sys.executable, tools / "literature/project_wiki.py"]
    for name in ("AGENTS.md", "WORKFLOW.md", "PROJECT.md"):
        (root / name).write_text("workspace instructions")
    library = tmp / "library"
    extracts = library / "literature_extracts"
    extracts.mkdir(parents=True)
    for name in ("sources.json", "edges.json", "stub_papers.json", "unmatched_refs.csv"):
        (extracts / name).write_text("fixture")
    mapper = tmp / "mapper"
    (mapper / "litmap").mkdir(parents=True)
    (mapper / "litmap/__init__.py").touch()
    (mapper / "litmap/wiki.py").write_text(
        "from pathlib import Path\nimport sys\n"
        "assert sys.argv[2] == '--project-wiki'\n"
        "assert (Path(sys.argv[1]) / 'literature_extracts').is_dir()\n"
        "(Path(sys.argv[3]) / 'index.md').write_text('synthetic wiki')\n")
    config = json.loads((SOURCE / "PROJECT.template.json").read_text())
    config["external"]["papers"] = dict(path=str(library), access="input")
    config["decision"] = "preserve"
    profile = root / "PROJECT.json"
    profile.write_text(json.dumps(config))
    (repo / "PROJECT.json").write_text("unrelated")
    (repo / ".gitignore").write_text("ignored\n")
    run("git", "-C", repo, "add", ".")
    run("git", "-C", repo, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "commit", "-qm", "baseline")
    (repo / "ignored").write_text("prior")
    (repo / "code/new").write_text("pending")
    research, inputs, software = tree(repo), tree(library), tree(mapper)
    graph = root / "memory/provenance/PROVENANCE.json"
    graph.parent.mkdir(parents=True)
    shutil.copyfile(SOURCE / "tests/fixtures/provenance/PROVENANCE.json", graph)
    trace = [sys.executable, tools / "provenance/scripts/provenance.py", "validate"]
    assert "Valid graph" in run(*trace, graph, cwd=repo)
    trial_mount = "papers=" + str(root / "test_space")
    run(*trace, graph, "--mount", trial_mount, cwd=repo, error="exclude test_space")
    run(sys.executable, tools / "provenance/scripts/link_map.py", "--mount", trial_mount,
        "chain", "--target", "paper", "--label", "tab:a", "--version", "demo",
        cwd=repo, error="exclude test_space")
    pipeline = [sys.executable, tools / "pipeline/scripts/pipeline.py", "inventory"]
    run(*pipeline, cwd=repo / "code", error="research root")
    run(*pipeline, "--out", repo / "audit", cwd=repo, error="relative")
    result = subprocess.run(pipeline, cwd=repo, capture_output=True, text=True)
    assert (root / "memory/inventory/audit/FLOW_COVERAGE.json").is_file(), result
    assert tree(repo) == research
    opts = ["--question", "Test?", "--benchmark", "baseline"]
    for name, cwd, extra in [("nested", repo / "code", []), ("outside", tmp, ["--workspace", root])]:
        dest = Path(run(*trial, name, *opts, *extra, cwd=cwd))
        assert dest == root / "test_space" / name
        assert "modified" in (dest / "report.md").read_text()
        assert all((dest / d).is_dir() for d in ("code", "data", "results"))
    run(*trial, "outside", *opts, cwd=root, error="already exists")
    run(*trial, "../escape", *opts, cwd=root, error="lowercase trial")
    run(*wiki, "--configure", "--shared-root", "papers:.", "--mapper-checkout", mapper, cwd=repo / "code")
    private = json.loads(profile.read_text())
    assert private["decision"] == "preserve" and private["literature"]["shared_root"] == "papers:."
    run(*wiki, "--workspace", root, cwd=tmp)
    assert (root / "wiki/index.md").read_text() == "synthetic wiki"
    run(*wiki, "--research", repo, "--configure", cwd=tmp)
    run(*wiki, "--workspace", root, "--research", tmp, cwd=tmp, error="conflicts")
    run(*wiki, "--shared-root", repo, "--configure", cwd=root, error="outside the workspace")
    assert json.loads(profile.read_text()) == private
    profile.unlink()
    for cmd in (wiki, [*trial, "blocked", *opts]):
        run(*cmd, cwd=repo, error="Missing or empty workspace profile")
    assert tree(repo) == research and tree(library) == inputs and tree(mapper) == software


with tempfile.TemporaryDirectory() as directory:
    exercise(Path(directory).resolve())
print("PASS: trials, synthetic wiki, aliases, nested and explicit invocation, unchanged research including .git")
