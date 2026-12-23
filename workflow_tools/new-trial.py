"""Create one empirical trial in the workspace's private test_space directory."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


def create(root, name, question, benchmark):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("Use a lowercase trial name with words separated by hyphens")
    if not question.strip() or not benchmark.strip():
        raise ValueError("Supply a research question and comparison benchmark")
    root = root.resolve(strict=True)
    space, research = root / "test_space", root / "research"
    if not space.is_dir() or space.resolve() != space or (space / ".git").exists():
        raise ValueError("Expected an ordinary installed test_space directory")
    if subprocess.run(["git", "-C", str(space), "rev-parse", "--git-dir"],
                      capture_output=True).returncode == 0:
        raise ValueError("test_space must be outside Git working trees")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(research), *args], text=True).strip()
    if Path(git("rev-parse", "--show-toplevel")) != research:
        raise ValueError("Expected an independent research checkout")
    head = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain"))
    dest = space / name
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"Trial already exists: {dest}")
    with TemporaryDirectory(dir=space) as temp:
        trial = Path(temp) / name
        trial.mkdir()
        for folder in ("code", "data", "results"):
            (trial / folder).mkdir()
        (trial / "report.md").write_text(f"""# {question.strip()}

Benchmark: {benchmark.strip()}
Research HEAD: `{head}`
Research working tree at creation: {'modified (identify relevant uncommitted inputs below)' if dirty else 'clean'}

## Inputs
List aliases and relative paths. For downloads record URL, retrieval date, and checksum.

## Reproduction
Give numbered script commands and the baseline reproduction result.

## Findings
Link results. For a control replacement report the change in estimate and sample.

## Limitations and disposition
Record adopt, retain for follow-up, or reject. Link this report and finding in the closing checkpoint.
""", encoding="utf-8")
        trial.rename(dest)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--question", required=True)
    parser.add_argument("--benchmark", required=True)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print(create(args.workspace, args.name, args.question, args.benchmark))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
