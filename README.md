# A research workflow with human review

Use this workflow to delegate one research task at a time and inspect exactly what changed. You choose the objective and approve the plan. The agent works on a fresh branch, commits each small change, and opens a pull request (PR) at session end. You review the final changes and decide whether to merge them into `main`.

Start with a one-line documentation change in a disposable repository. Once you have seen the full review cycle work, repeat the setup in your research project.

## Create the canonical repository from this package

Extract the archive. Use the four Markdown files inside `research-workflow/` as the root contents of a **new workflow repository**. As maintainer, create its initial commit on `main`, choose the license for your release, and configure the protections below. Give adopters the resulting clone URL or a local clone path. Keep each research project in its own checkout. The agent-led installation in section 2 uses the Markdown files directly and requires no installer script.

## 1. Choose what to share

For the first run, use a repository containing a README and synthetic or public material. You need Git, a GitHub repository you administer, and an agent that can read project instructions and use Git. Obsidian is optional for the first run.

**Publishing this workflow is a separate decision from sharing your research.** To distribute the workflow, start a clean repository and copy the reviewed documentation into it. Review the files for private paths, project names and unpublished material. Keep your real session logs, participant records, data under access agreements and credentials in their authorized locations. Use the blank checkpoint template in the guide for examples. Before release, choose and include a license that grants the reuse permissions you intend. [GitHub’s licensing guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)

## 2. Ask the agent to install the workflow

The **workflow repository** holds the reusable release on its own `main`. Your **research repository** holds an installed copy customized for your project. Keep them in separate checkouts. The source checkout can be shared across projects. Each project gets its own profile and history.

Give the agent the workflow repository URL or local clone and the exact research checkout you want to use. Complete the access setup in section 3 before granting write access. Then use this prompt, replacing the two bracketed locations:

> Install the workflow from [workflow URL or local clone] into [research checkout]. Inspect both first. Use the workflow repository’s main and record its commit. Read its installation procedure in WORKFLOW.md. Fill the project profile wherever the evidence gives one answer. Interview me about the remaining choices. Show the proposed paths, permissions and any conflicts with existing instructions. After I approve the setup step, install on a new branch and open a PR in my research repository.

| Source file | Installed in the research checkout |
|---|---|
| [AGENTS.md](AGENTS.md) | Root agent instructions, integrated with existing instructions if present |
| [WORKFLOW.md](WORKFLOW.md) | Research procedures and checkpoint templates |
| [PROJECT.template.md](PROJECT.template.md) | A completed `PROJECT.md` naming the research question, authoritative files, allowed edits, outputs, checks and reviewer |

The agent leaves your project README in place and begins a project-specific log. During setup you might be asked, “The build references two manuscripts. Which is the submission draft I may edit?” You can answer once and have that decision recorded in the project profile. The first PR lets you check every inferred path and every answer before adopting the workflow.

## 3. Protect the destination before giving the agent access

The simplest setup for a **public** repository is a fork. You own the destination repository. The agent uses separate credentials with write access to its fork and **no write or administrative access to your repository**. It pushes its session branch to the fork and opens a PR targeting your repository’s `main`. This also works for a solo researcher because the agent authors the PR under a distinct identity and you review it. [Creating a pull request from a fork](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request-from-a-fork)

As the human repository administrator:

1. Put a `.github/CODEOWNERS` file on the destination’s default branch. For a new repository, the line `* @YOUR-GITHUB-USERNAME` assigns every path to you. Replace the placeholder with your actual handle. In an existing file, review later matching patterns for overrides. Confirm the ownership file itself has a human owner with write access. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
2. In **Settings → Rules → Rulesets**, create an **active branch ruleset** targeting `main`. Require a PR, at least one approving review and code-owner review. Enable dismissal of stale approvals after new commits. Block force pushes and deletion. Keep the agent off every bypass list. [Creating a ruleset](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) · [Available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
3. For private research, keep both the repository and all working copies within the approved access boundary. Use a private fork if permitted. If your host or plan lacks the required controls, keep the agent local and review its diff yourself before transferring it. Record the PR step as pending until you have a protected destination.

## 4. Run a five-minute trial

Open the agent in the test checkout. Give it this prompt:

> Read AGENTS.md and WORKFLOW.md. Propose one step to add a sentence to this test README explaining where the session log lives. Identify the base repository and branch, the destination for your session branch, and how you will verify the change. Wait for my approval.

Check the paths and scope. Then reply:

> Approved for this one step. Open a fresh session branch, record the checkpoints, make the edit, check the diff, and commit each coherent increment. At session end, open the PR and send me its URL.

On GitHub, open the PR and check three things:

- **Destination.** The base is your test repository’s `main`. The head is the new session branch. The author is the agent identity.
- **Contents.** Read **Files changed** and **Commits**. Expect the requested sentence and the session log. Check that each commit has a clear purpose and the log records what was verified.
- **Control.** Before approving, confirm GitHub shows that the required human review is outstanding. If the PR is already mergeable without that review, stop and fix the ruleset before using real data. Once satisfied, approve the final revision and merge it yourself. Close the PR if you want to discard the trial.

## 5. Start the first research task

Give the agent one question, the inputs it may use, the output you expect and a check you can evaluate. For example: “Using the synthetic sample, verify that each participant joins to exactly one session. Return the duplicate and unmatched counts and propose a plan before editing.”

At the next session, read the previous closing checkpoint. It should identify the baseline, decisions, files changed, checks run, PR and next authorized action. The agent starts a fresh branch for the new session. For detailed procedures on empirical pipelines, manuscript edits, literature searches and two-hour checkpoints, use the [workflow guide](WORKFLOW.md).

## After you have a draft

8. **Review the code together.** Take one substantive section at a time. The agent shows one code step, its inputs and its result, then waits for your decision before moving on.
9. **Supply your section text.** Give the agent your approved wording. Your prose appears in black. The agent marks its proposed revisions in red.
10. **Check the finished claims.** The agent traces your prose to the tables and figures, regenerates the exhibits, and independently reproduces estimates in another language where feasible. You receive the discrepancies and any items that remain unverified before deciding on corrections.
