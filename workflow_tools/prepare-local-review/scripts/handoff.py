"""Print a local review handoff from an installed workspace. Both checkouts are read-only."""
import argparse
from pathlib import Path
import shlex
import subprocess
import sys


sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from workspace import Workspace

def git(repo, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", repo, *args],
                                   text=True).strip()


def ancestor(repo, older, newer):
    result = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", older, newer])
    if result.returncode > 1:
        raise ValueError("Cannot verify proposal ancestry")
    return result.returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("human", type=Path)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--task-base")
    parser.add_argument("--review-name")
    args = parser.parse_args()
    human = args.human.resolve()
    ws = Workspace.open(args.workspace)
    research = ws.research
    records = ws.baseline_records(human)
    for repo in (research, human):
        if Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
            raise ValueError(f"Expected a checkout root: {repo}")
    if human == research:
        raise ValueError("Expected distinct human and research checkouts")
    helper = Path(__file__).resolve().parents[2] / "research_state.py"
    if not helper.is_file():
        helper = ws.root / "research_state.py"  # Legacy workspace layout
    subprocess.run([sys.executable, helper, human, "--check",
                    *records], check=True)
    branch = git(research, "symbolic-ref", "--short", "HEAD")
    if not branch.startswith("session/"):
        raise ValueError("Select the proposal's session branch")
    head = git(research, "rev-parse", "HEAD")
    base = git(human, "rev-parse", "refs/heads/main")
    if head == base:
        print("No commits to hand off relative to accepted main.")
        return
    if not ancestor(research, base, head):
        raise ValueError("Reconcile the proposal with the current accepted main")
    task = base
    if args.task_base:
        task = git(research, "rev-parse", "--verify", "--end-of-options", args.task_base + "^{commit}")
        if not ancestor(research, base, task) or not ancestor(research, task, head):
            raise ValueError("Task base must lie between accepted main and proposal head")
    review = args.review_name or "review/" + branch[len("session/"):]
    git(human, "check-ref-format", "refs/heads/" + review)
    if not review.startswith("review/"):
        raise ValueError("Use a review/ branch name")
    existing = git(human, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/" + review)
    for entry in existing.splitlines():
        ref, commit = entry.split()
        if ref == "refs/heads/" + review:
            known = subprocess.run(["git", "-C", research, "cat-file", "-e", commit],
                                   stderr=subprocess.DEVNULL).returncode == 0
            if not known or not ancestor(research, commit, head):
                raise ValueError("Review history differs; supply a fresh --review-name")
    if git(research, "status", "--porcelain"):
        print("Working changes exist. Only committed changes are in this proposal.")
    print(git(research, "request-pull", base, str(research), branch))
    q = shlex.quote
    print("\nFetch and inspect\n")
    print("cd " + q(str(human)))
    print("git fetch " + q(str(research)) + " " + q(f"{branch}:refs/heads/{review}"))
    print(f"git diff {task}..{head}")
    if task != base:
        print(f"git diff {base}..{head}  # cumulative")
    print("\nAfter human approval\n")
    print(f"git switch main && git merge --ff-only {head} &&")
    print(f"  git merge-base --is-ancestor {q(review)} main && git branch -d {q(review)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
