# A research workflow with human review

**[Explore the complete feature guide](docs/features.md)** · [Operating procedures](WORKFLOW.md) · [Regression tests](tests/README.md)

The current **Base edition** supports native execution and full scientific
verification without Docker. See [Future features](docs/future-features.md)
for the proposed Docker-based Pro edition.

The guide covers installation and recovery, Git review, data acquisition,
scientific approvals, provenance, manuscript builds and the literature wiki.
Follow [one survey result](docs/features.md#a-survey-result-from-download-to-publication)
from the original download to a verified paper.

You delegate one research task and approve its scope. The agent starts from the accepted `main`, creates a session branch in its own local clone, commits its changes, and runs the agreed checks. You review the resulting diff and decide whether to merge. **Local Git and GitHub use this same workflow. What you choose for the session is how the branch reaches you and where you approve it.**

| | Local Git | GitHub |
|---|---|---|
| How the branch reaches you | The agent keeps the branch in its clone and sends you a fetch command. | The agent pushes the branch to its GitHub fork and sends you a pull request (PR) URL. |
| How you review | Fetch into a named review branch in your checkout. While on `main`, inspect the commits and diff. | Open the PR. Inspect **Commits** and **Files changed**, then approve or request revisions. |
| Who can merge | The agent has project write access only to its workspace. You accept the reviewed branch with `git merge --ff-only` in your checkout. | The agent has write access to its fork. GitHub enforces the upstream review rules, and you merge the approved PR. |

A **clone** is the agent’s local working copy in either case. A GitHub **fork** is the hosted copy where the agent publishes its branch for you to review. One project can use both methods. For example, you can inspect a branch locally and then approve that same revision on GitHub. Merge once, at the agreed destination.

Start with a one-line documentation change in a disposable repository. Once you have seen the full review cycle work, repeat the setup in your research project.

For a working example of a paper that can be built independently, copy
[the standalone research example](examples/standalone/README.md) into an
empty directory with its sibling files. Its README separates compilation
from regenerating the result.

## Get the workflow

Clone the [canonical workflow repository](https://github.com/apsurek/agentic_research_workflow) or use an existing local checkout of it. Keep the workflow and research project in separate directories. Choose one clone command below.

```bash
# SSH
git clone git@github.com:apsurek/agentic_research_workflow.git
```

```bash
# HTTPS
git clone https://github.com/apsurek/agentic_research_workflow.git
```

## 1. Choose what to share

For the first run, use a repository containing a README and synthetic or public material. Use Git, Python 3.9 or later and an agent that can read project instructions and use Git. For hosted reviews, use a GitHub repository you administer. For local reviews, prepare the workspace in section 2 and review it as described in section 4. Obsidian is optional for the first run.

**Publishing this workflow is a separate decision from sharing your research.** To distribute the workflow, start a clean repository and copy the reviewed documentation into it. Review the files for private paths, project names and unpublished material. Keep your real session logs, participant records, data under access agreements and credentials in their authorized locations. Use the blank checkpoint template in the guide for examples. Before release, choose and include a license that grants the reuse permissions you intend. [GitHub’s licensing guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)

## 2. Protect the destination before giving the agent access

Create or select your human research repository first. For a new project, make an initial commit on main so the agent has an accepted baseline. Keep three separate locations: the reusable workflow source, your canonical research repository, and the agent’s independent clone. Open a dedicated workspace folder containing the agent clone and two sibling repositories for private memory and the Obsidian wiki. Place your checkout and the workflow source outside that folder and its writable parents. Confirm the agent can create branches and commits inside its own clone.

Choose the supported review methods when installing. A project may enable **local Git**, **GitHub**, or **both**. Record the permitted methods and the authoritative main repository in `PROJECT.md`. For each session, name where the human will approve and merge. If that choice is ambiguous, ask before publishing anything.

If a project switches methods between sessions, start from the latest accepted revision. When GitHub main is protected, submit locally reviewed commits through its PR process before treating them as accepted on GitHub. Record any difference between the local and hosted baselines in the handoff.

Start your sandboxed agent in **agent-workspace/**, an ordinary directory outside all Git checkouts. Configure the following access in the sandbox or operating system for either review method.

| Location | Access the agent needs |
|---|---|
| Canonical workflow source and canonical research checkout | Read-only, including their Git metadata. |
| Additional inputs you select, such as a folder of papers | Read-only. For example, read PDFs from the papers folder and write the approved Obsidian wiki in `agent-workspace/wiki/`. |
| `agent-workspace/research/` | Read and write, including its own Git metadata. Put shared research edits here. |
| `agent-workspace/wiki/` | Read and write for literature notes and vault history. |
| `agent-workspace/memory/` and workspace startup files | Read and write for private checkpoints, instructions and baseline checks. |

**ChatGPT example.** Select the agent workspace as the project folder. Make the canonical repositories and any approved source folders available read-only. In Codex, Claude Code or another sandboxed environment, use the same directory layout and access rules. Verify the effective permissions separately from selecting a working directory. If the agent does not load `AGENTS.md` automatically, explicitly direct it to read the workspace copy at startup.

New workspaces install their skills and scripts under `workflow_tools/`. The installer records the path in workspace AGENTS.md. Existing installations keep their recorded paths during upgrades unless a move is approved.

For a local installation, open an ordinary workspace directory. The reviewed installer can create each missing sibling repository or use repositories you have already prepared. It adds the following files.

| Workspace path | Purpose |
|---|---|
| `AGENTS.md` and `workflow_tools/research_state.py` | Integrated operating instructions and baseline checker. |
| `WORKFLOW.md`, `PROJECT.md`, `PROJECT.json` | Private operating manual and project profiles. |
| `research/` | Independent research clone. The installer leaves its files and Git history unchanged. This is the source of local fetches and hosted research proposals. |
| `test_space/` | Private empirical trials, each with code, data, results and a report. |
| `tex-build/` | Required writable folder for intermediate TeX builds, outside the three repositories. |
| `wiki/` | Open this folder as the Obsidian vault. Keep its files and Git history when replacing the research clone. |
| `memory/checkpoint.md` | Task history in its own private Git repository. Keep this directory when replacing research/. |

### Local Git setup

Keep your authoritative research checkout on `main`. Give the agent read access to that checkout and write access to a workspace containing a separate **independent clone**. A linked worktree shares Git references with its parent and is unsuitable for this boundary. Keep your own write credentials out of the agent environment. These restrictions take effect through filesystem permissions or the execution sandbox. A Git author name only labels commits.

To prepare the sibling repositories yourself before planning, create the agent checkout once in a directory the agent can write. Substitute actual paths:

```bash
mkdir -p "/path/to/agent-workspace/test_space" "/path/to/agent-workspace/tex-build"
git clone --no-local --branch main "/path/to/human-project" "/path/to/agent-workspace/research"
git init -b checkpoints "/path/to/agent-workspace/memory"
git init -b literature "/path/to/agent-workspace/wiki"
```

In this layout the agent clone’s `origin` points to the human checkout. After the workspace baseline check and resolution of any changes, the agent fetches the accepted base before editing:

```bash
git -C "/path/to/agent-workspace/research" fetch origin main
git -C "/path/to/agent-workspace/research" switch -c session/example FETCH_HEAD
git -C "/path/to/agent-workspace/research" rev-parse HEAD
```

Use a unique session branch name each time and record the printed base commit. For actual workspace sessions use the [baseline and session helper](workflow_tools/check-baseline/SKILL.md) to perform these steps and record checkpoints. The agent commits locally and keeps the clone available until review is complete.

### GitHub-managed setup

The simplest setup for a **public** repository is a fork. You own the destination repository. The agent uses separate credentials with write access to its fork and **no write or administrative access to your repository**. It pushes its session branch to the fork and opens a PR targeting your repository’s `main`. This also works for a solo researcher because the agent authors the PR under a distinct identity and you review it. [Creating a pull request from a fork](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request-from-a-fork)

For a hosted-only setup, create the same workspace folder, clone the authorized fork into research/, add the canonical repository as its upstream remote, and create test_space/ and tex-build/ and initialize memory/ and wiki/ as in the local commands above. Base research branches on the accepted upstream main. For a workspace supporting both methods, keep the local origin and add separately named remotes for the authorized fork and hosted upstream. Record which main governs each session.

As the human repository administrator:

1. Put a `.github/CODEOWNERS` file on the destination’s default branch. For a new repository, the line `* @YOUR-GITHUB-USERNAME` assigns every path to you. Replace the placeholder with your actual handle. In an existing file, review later matching patterns for overrides. Confirm the ownership file itself has a human owner with write access. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
2. In **Settings → Rules → Rulesets**, create an **active branch ruleset** targeting `main`. Require a PR, at least one approving review and code-owner review. Enable dismissal of stale approvals after new commits. Block force pushes and deletion. Keep the agent off every bypass list. [Creating a ruleset](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) · [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
3. For private research, keep both the repository and all working copies within the approved access boundary. Use a private fork if permitted. If your host or plan lacks the required controls, keep the agent local and review its diff yourself before transferring it. You can request and review the changes locally using section 4. Keep the hosted review pending until its access controls are available, or agree with the researcher to switch methods.

### Reserve a private folder for checkpoints

Follow the [workspace memory setup](WORKFLOW.md#workspace-memory-and-baseline-check). Start each agent session at the workspace root. The human fetches from its research/ child. Keep the memory/ repository private and retain it when replacing the research clone. Back it up separately if you need recovery after disk loss.

The installer records the human main commit and a fingerprint of local working files in workspace AGENTS.md and memory/checkpoint.md. At resume, a clean advance of local main automatically becomes the new baseline. A changed checkout with uncommitted work prompts confirmation. Uncommitted human changes become available through Git after the human commits them.

## 3. Ask the agent to install the workflow

The automated local installer requires a local workflow checkout and a local
human checkout on main. Choose local review or both methods for this path.
A hosted-only project follows the [hosted setup](#github-managed-setup).
A repository URL identifies a source to obtain before running local commands.

The agent fills the pinned installation template and shows the proposal,
private file changes and SHA-256 in chat. Approve the exact proposal after
review. The agent handles the temporary file and archives the approved plan
and receipt in `memory/plans/installations/<sha256>/`. Changes require a
new review. See the [installation and upgrade commands](workflow_tools/manage-workspace/SKILL.md).
Installation grants no authority to edit or approve research.

The local installer leaves `.codex/` alone, including when the sandbox blocks
access. Do not expand permissions. New private files and research clones use
a restrictive creation mask. If workflow main advances during an interrupted
installation, keep the old draft and receipt and follow
[interrupted installation recovery](WORKFLOW.md#recover-an-interrupted-installation).
The replacement needs its own chat approval and SHA-256.

For a fresh installation, open the workspace root and give the agent this prompt. Replace the bracketed values. You may supply the SSH or HTTPS workflow URL above or a read-only local checkout.

> Install the workflow from [workflow source] in this workspace. My canonical research checkout is [local path]. My additional read-only input folders are [paths or none]. I will review using [local Git / both]. Read the pinned workflow release’s fresh-install procedure. Inspect the workspace, research clone and memory repository. Show the destination of each file and ask about ambiguous project settings. After approval, install workspace instructions, private profiles and checkpoint. Verify the unchanged research checkout and report the installation receipt.

The [agent installation procedure](WORKFLOW.md#install-a-new-workspace) lists the files you should see. Review the private project profile in the workspace. Inspect the startup instructions and checkpoint in your workspace. A hosted-only installation can check the upstream commit; detecting uncommitted edits also requires access to the human checkout or a fingerprint supplied by its owner.

### Upgrade an existing project

Upgrades require a private schema 2 profile. Review the upgrade and any
migration together. Keep the approved digest for verification and recovery.
If interrupted, ask for a recovery preview before resuming. Preserve the old
research files and outstanding proposals.

If the agent previously worked directly inside a clone, leave that clone at its current path. Create a new workspace using section 2 and start the agent at the **new workspace root**. An existing sibling workspace can be upgraded in place. Give the agent this prompt:

> Upgrade from [workflow source]. The existing installation is [path]. My canonical research checkout is [local path]. Follow the upgrade procedure in WORKFLOW.md. Identify custom instructions, private notes, uncommitted work and outstanding review branches. Show what you will copy, preserve and change. After approval, migrate the workspace, verify the copied notes and baseline, and show the private verification receipt. Include mandatory schema migration in the plan I approve in chat.

Keep the old clone available until outstanding reviews and unpublished work are resolved. Review the [migration and verification steps](WORKFLOW.md#upgrade-an-existing-installation) before retiring it.

## 4. Run a five-minute trial

Open the agent in the test workspace. Give it this prompt:

> Read AGENTS.md, WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md from the workspace root. Propose one step to add a sentence describing the synthetic sample to the test repository’s README. Identify the base repository and branch, the destination for your session branch, and how you will verify the change. Wait for my approval.

Check the paths and scope. Then reply:

> Approved for this one step. Open a fresh session branch, record the checkpoints, make the edit, check the diff, and commit each coherent increment. At session end, send me the hosted PR URL or the local pull request with its fetch command.

On GitHub, open the PR and check three things:

- **Destination.** The base is your test repository’s `main`. The head is the new session branch. The author is the agent identity.
- **Contents.** Read **Files changed** and **Commits**. Expect the requested sentence. Verify that the branch history contains only the intended research changes and that the handoff reports the check results.
- **Control.** Before approving, confirm GitHub shows that the required human review is outstanding. If the PR is already mergeable without that review, stop and fix the ruleset before using real data. Once satisfied, approve the final revision and merge it yourself. Close the PR if you want to discard the trial.

### Review and approve a local pull request from main

1. **You delegate.** Name the task and the check you expect to pass. Keep your usual checkout on `main`. Give the agent a separate clone of the same project and limit its project write access to its workspace.
2. **The agent branches.** It creates a fresh session branch from your accepted `main` and records the base commit.
3. **The agent implements and checks.** It commits each focused change and reports the checks and results.
4. **The agent requests review.** From the workspace root it runs the installed local review helper, substituting the human checkout path from workspace AGENTS.md. The output is a text request identifying the source, branch and commits. The agent gives you that request, a summary and a ready-to-run fetch command. Keep the source clone available through review.

   ```bash
   python3 workflow_tools/prepare-local-review/scripts/handoff.py "/path/to/human-project"
   ```

5. **You review on main.** In your usual checkout, confirm the branch and inspect any outstanding edits. Fetch the proposal under a descriptive local name. The agent should fill in the path and names for you. These commands let you review by branch name.

   ```bash
   git status --short --branch
   git fetch "/path/to/agent-workspace/research" session/example:refs/heads/review/example
   git rev-parse review/example   # Compare with the head in the request
   git diff --stat main...review/example
   git diff main...review/example
   git log --oneline main..review/example
   ```

   For a revision, give the agent your comments, fetch the updated proposal and review the diff again. If a revised proposal has rewritten history, fetch it under a **fresh review branch name**. To decline, leave `main` where it is.

6. **You approve and merge.** Once satisfied with the fetched revision, run the following command yourself from `main`. This is your local approval action. If the histories have diverged, Git stops. Ask the agent to reconcile the branch with current `main` and return it for fresh review.

   ```bash
   git merge --ff-only review/example
   ```

7. **Remove the completed review branch.** After the fast-forward, run this in your checkout. The agent checks its corresponding session branch for cleanup when it next resumes.

   ```bash
   git merge-base --is-ancestor review/example main && git branch -d review/example
   ```

For TeX documents, register each standalone manuscript, appendix or presentation in PROJECT.md and PROJECT.json. Follow [Build TeX drafts](WORKFLOW.md#build-tex-drafts) to compile a selection and review its PDFs.

## 5. Start the first research task

Give the agent one question, the inputs it may use, the output you expect and a check you can evaluate. For example: “Using the synthetic sample, verify that each participant joins to exactly one session. Return the duplicate and unmatched counts and propose a plan before editing.”

At the next session, read the previous closing checkpoint. It should identify the baseline, decisions, files changed, checks run, PR and next authorized action. The agent starts a fresh branch for the new session. For detailed procedures on empirical pipelines, manuscript edits, literature searches and step and closing checkpoints, use the [workflow guide](WORKFLOW.md).

### What scientific approval covers

Review the implementation, the appropriateness of the method and the
trustworthiness of its outputs. The agent checks evidence and reports gaps.
You judge scientific substance and the authenticity of written arguments.
For disputed, ambiguous or dubious claims, supply your reasoning in writing.
The agent preserves it for future reviews. Drafts and working papers may
precede full verification. A build, a Git merge and a scientific decision
are separate actions. See [private scientific records](WORKFLOW.md#private-scientific-records).

## After you have a draft

8. **Review the code together.** Take one substantive section at a time. The agent explains each research operation and its dependencies. Review one operation or an explicitly listed group in chat or by CLI.
9. **Supply your section text.** Give the agent your approved wording. Your prose appears in black. The agent marks its proposed revisions in red.
10. **Check the finished claims.** The agent traces your prose to the tables and figures, regenerates the exhibits, and independently reproduces estimates in another language where feasible. You receive the discrepancies and any items that remain unverified before deciding on corrections.

### Try the research link map

From the workflow source checkout, create a disposable practice repository in a new directory. The launcher depends on that checkout. For independent reproduction use the [standalone example](examples/standalone/README.md).

    python3 examples/link-map/create.py ../link-map-practice
    cd ../link-map-practice
    ./links help
    ./links gui

The link-map example uses three local observations, creates real estimates and receipts, and leaves one export link for you to identify. The launcher uses the Python interpreter and workflow checkout that created it. The general [CLI guide](workflow_tools/provenance/LINK_MAP_CLI.md) also applies to installed research workspaces.
