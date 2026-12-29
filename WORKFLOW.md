# Research project workflow

Use this guide to start a project, revise an existing analysis, or transfer work between people or agent sessions. Put it beside the repository’s AGENTS.md. The guide describes how to do the work. AGENTS.md gives the agent its operating instructions. Both files are designed to travel together.

## Workflow capabilities

Base uses native execution and needs no Docker installation or background
service. Project software and existing sandbox requirements still apply.
Run `python3 workflow_tools/verification.py capabilities` from the workspace,
substituting the installed tools directory when necessary. This command
describes the release without inspecting Docker, executing research code
or requiring completed registration.

The same capabilities object appears in status and saved publication reports.
An available scientific verification feature does not mean a project passed.
Read publication_readiness for the decision. Optional execution controls
marked not_enabled are separate from mandatory checks and never block Base
verification. Native execution does not demonstrate independent monitoring
or isolation of the production process. Preserve all agent sandbox boundaries.
Pro is planned and cannot be enabled in this release.

## Install a new workspace

For local Git installation from an available human checkout, run the manage-workspace fresh-install commands from the proposed workflow source. Planning accepts an existing empty workspace directory or prepared sibling repositories. It shows which repositories apply will create. The same commands support projects allowing both review methods when installation uses local review. Use the hosted setup in README.md for a hosted-only source.

1. **Verify paths and sandbox permissions.** Identify the read-only workflow source, the canonical human checkout or hosted upstream, the workspace directory from which the agent runs, and its independent research clone. Verify that `research/`, `memory/` and `wiki/` have distinct Git top-level directories and that the workspace itself is outside every Git working tree. Check the effective access configuration. Keep the human checkout, workflow source and additional inputs read-only and outside writable roots. Confirm read access to each authorized source and write access to the independent research clone, sibling memory and wiki repositories, and workspace startup files. Record private paths in workspace AGENTS.md and use aliases in the private profile. For a paper collection, distinguish the read-only PDF source from the writable wiki destination at workspace-relative `wiki/`. Explicitly load workspace AGENTS.md if the environment requires it. If the open folder is the old agent clone, follow the upgrade procedure below.
2. **Pin the release and inspect the project.** Read AGENTS.md, WORKFLOW.md, PROJECT.template.md, PROJECT.template.json, and the complete bundled workflow_tools/ directory from the same workflow main commit. Record that commit. For an offline source record which revision was available. Read existing project instructions, the profile, build entry points, permissions, research branch and outstanding edits before proposing changes. Confirm the accepted main and review destination.
3. **Present the mapping and resolve ambiguities.** Show the destinations in the table below, inferred profile values and evidence, conflicts, and any existing files requiring integration. For TeX projects, complete the [draft and build-file inventory](#confirm-draft-locations-and-inventory-build-files) before registering targets. Ask about unresolved decisions only. Implement the approved setup one step at a time.

| Destination relative to the workspace | Installation action |
|---|---|
| `AGENTS.md` | Create or integrate the local startup instructions. Name the human source, review mode, check command and the files to read: WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md. Include both accepted baseline lines. |
| `workflow_tools/research_state.py` | Copy the helper from the pinned release. Invoke it from the workspace root. |
| `test_space/` | Create or preserve this ordinary writable directory outside Git. |
| `tex-build/` | Create this writable sibling directory outside all working trees, including for projects with no registered TeX targets. |
| `workflow_tools/` (default) | Install all managed skills, including pipeline, build-project-wiki and provenance, plus shared scripts and literature tools from the pinned release. Record the installed paths in workspace AGENTS.md. Preserve unrelated project skills. |
| `PROJECT.json` | Initialize from the pinned PROJECT.template.json (schema 2). Register the agreed targets and record each ID and role in PROJECT.md. Preserve other project settings when integrating existing configuration. |
| `wiki/` | Use this sibling Git repository as the Obsidian vault. Commit literature changes here. |
| `memory/checkpoint.md` | Initialize the opening checkpoint in the private sibling repository. Include the accepted baseline lines, current objective and next action. Commit to its checkpoints branch. |
| `WORKFLOW.md` | Install the pinned manual. Preserve project rules in the local section of AGENTS.md. |
| `PROJECT.md` | Render PROJECT.template.md with project-specific values and evidence. Preserve existing decisions. |

Use `workflow_tools/` as the default workspace directory for all bundled skills and scripts, including the shared baseline helper. Record `Workflow skills directory: workflow_tools` on its own line in workspace AGENTS.md and explicitly direct the agent to read the relevant SKILL.md there. On upgrade, detect existing `workflow-tools/`, `.agents/skills/`, custom skill directories and the legacy root baseline helper. Preserve their paths and substitute those paths in installed commands unless a relocation is approved. When relocating, verify the copied tools and update startup commands before retiring old files.

4. **Review the installation plan in chat.** Follow the fresh commands in workflow_tools/manage-workspace/SKILL.md. The installer creates a temporary draft outside the workspace by default. Show the completed pinned template, exact private diffs and SHA-256. Obtain explicit approval for those bytes. Replan and repeat review after changes. Inspect the source revision, research baseline, preserved documentation, private file diffs and configured paths. The researcher can move the approved plan into read-only storage. Keep the SHA-256 separately.
5. **Apply and verify.** Apply the approved draft and verify using the approved digest. The private archive under memory/plans/installations/<sha256>/ contains installation.md, installation.json and verification.json. Check the private receipt, checkpoint, pinned tools and unchanged research HEAD, branch refs, index and working files including ignored files. Retry an interrupted operation with the same plan after checking drift. Installation ends without a research branch, commit or handoff.
6. **Research documentation.** Inspect existing documentation first. Only propose README.txt for independent replication instructions. Obtain separate authorization and research review before any edits. Never require this for installation.

### Profile and plan compatibility

Use PROJECT.template.json from the pinned revision. The private profile uses
schema_version 2, research.path set to research, external aliases, TeX targets
and three record paths relative to memory/. Check the installed workspace
validator and consult workflow_tools/PROJECT.v2.schema.json in the pinned source. The pipeline and
provenance schema.json files govern their respective private registers.
The portable TeX profile has its own version 1. New installation plans use
fresh-4. The installer recognizes fresh-3 for existing installations and
explicit recovery. The workspace schema remains version 2.
Finish an interrupted fresh-2 installation with its original release before
upgrading. Preserve historical records and never activate an unknown schema.

### Installation permissions

The installer uses umask 077 for the preview and installed clones regardless
of the invoking shell. New regular files normally have mode 0600 and new
directories and executable research files 0700. Existing research permissions
are never rewritten. Verification still checks exact checkout modes, bytes,
symlinks, index and refs. A later chmod is drift. Keep the private archive,
receipt and managed private profiles owner-only. Do not loosen a sandbox,
change the caller's umask or chmod a research checkout to make verification pass.
The installer needs no access to .codex/ and neither creates nor modifies it.

### Recover an interrupted installation

1. Keep the active .workflow-install receipt, private repositories, original
   approved digest and plan. Use memory/plans/installations/<old SHA-256>/
   installation.json if archived. Never delete the marker to restart.
2. For unchanged baselines, retry the exact approved apply and verify commands.
   For an already committed installation use the upgrade procedure below.
3. If workflow main advanced before completion, run the
   [replacement planning procedure](workflow_tools/manage-workspace/SKILL.md#replace-an-interrupted-installation-plan)
   from the new release. Keep the same workspace, source checkouts, accepted
   research baseline and reviewed choices. The old SHA-256 identifies the
   interrupted run only. Show the new revision, full proposal, remaining
   changes and new SHA-256 in chat. Require explicit fresh approval of the
   replacement plan and its digest before apply. Repeat if main advances again.
4. A replacement checks the prior marker, original approved bytes, existing
   archive, managed files, research and repository state. Conflicts stop
   recovery. Preserve local edits and reconcile them separately with the
   researcher. Changed research baselines, unrelated workflow history and
   retired tools still present require separate review.
5. The replacement archives superseded.sha256 beside its own plan before
   switching the active receipt. Prior archived bytes stay in place. When
   interruption preceded archival, the replacement plan embeds the original
   draft. Keep the original until the replacement verifies and the private
   commit is confirmed. A verification file left by a failed private commit
   alone does not establish a completed installation.
6. Keep the prior marker and all archived records in the replacement chain
   owner-only (0400 or 0600) with a single link. Investigate altered modes,
   links or bytes before retrying. Never silently repair the evidence.
7. An interrupted replacement may leave the original approved checkpoint in
   the index and the replacement checkpoint on disk. Retry the identical
   approved replacement. The installer accepts this split only after checking
   the active receipt, predecessor plan, exact checkpoint bytes and index
   entry. Leave the index intact. Resolve any other conflict separately.

For an interrupted fresh-3 **new** clone only, a uniform 022 versus 077
creation difference can explain a mismatch with its original preview.
The recovery check reconstructs the prior mode pattern in memory, checks
the old digest, then binds the replacement to the actual exact modes.
Prepared repositories and private files never use this compatibility rule.

## Upgrade an existing installation

1. **Inventory before writing.** Run the proposed release’s manage-workspace inspector on the existing workspace. The inspector uses the recorded skill directory or detects an existing standard or fallback installation. Use --skills-dir to resolve ambiguity. Review the installed/workspace/proposed comparisons, profile fields, and any combined previews before approving an upgrade plan. Recheck the sandbox permissions and external input mappings from the fresh-install procedure, including any new source directories. Read the installed release from PROJECT.md and compare it with the requested release. Identify the actual layout, remotes, accepted main, current branch, dirty files, untracked or ignored notes, existing checkpoints, pending proposal heads and fetch paths. Identify custom instructions and profile answers. A matching release still needs migration if the workspace layout is old.
2. **Preserve the old checkout.** For a single-clone installation, have the human open a separate ordinary workspace prepared as in the README. Keep the old clone at its original path while it serves outstanding reviews or contains unpublished work. Create research/ from accepted main. Record outstanding branches, commits, dirty files and their locations in private memory. Continue a pending task from its preserved source only with the agreed scope.
3. **Protect the three repositories.** Keep legacy notes, literature, attachments, pending refs and dirty or ignored files intact. Prepare any missing sibling repositories separately. Retain the old workspace for pending reviews. Copy approved legacy notes into a distinct private location with byte verification. Reconcile collisions before moving any material. Research cleanup requires a separate authorized research change.
4. **Plan mandatory migration.** Follow workflow_tools/manage-workspace/SKILL.md from the proposed release. Private PROJECT.json must validate as schema 2. Only explicit legacy inspection and migration may use research-side profiles. Preserve research-relative paths, decisions, registrations and external aliases. Identify uncertain ownership before extraction. Unknown releases, unsupported schemas and ambiguous records require reconciliation. Never substitute an unrelated research profile when private configuration is missing.
5. **Obtain chat approval.** Present the pinned upgrade template and required migration template together with the inventory, exact diffs and digest. Obtain explicit approval of the combined proposal. A hash checks the bytes. It does not confer authority. A changed proposal needs new approval.
6. **Apply and verify.** Use the reviewed plan and digest. The private release pin changes last. The command checks installed content, schema, baseline and research state. It archives approved plans and verification under memory/plans/upgrades/ and migration proposals under memory/plans/migrations/, keyed by digest. Pre-upgrade profiles and original legacy records live under memory/configuration/revisions/<digest>/. An unchanged installation needs no new memory commit. No research handoff is required.
7. **Recover.** For interrupted changes preview the recovery template and remaining diff with the same plan. Obtain chat approval before resuming. Preserve unexpected drift and reconcile separately. Use the original compatible release for historical snapshots and migrate before reactivation. Old two-plan closeout files cannot authorize this upgrade.

## Confirm draft locations and inventory build files

During installation and upgrade, run the read-only inventory from the proposed workflow release. Use the verified accepted research commit. Supply each relevant pending ref explicitly (omit the option when none apply).

```sh
python3 workflow_tools/build-tex/scripts/inventory_tex.py /path/to/workspace/research --accepted "$accepted_commit" --pending "$proposal_ref"
```

The report shows working-tree profile designations, document candidates in each selected tree, and tracked cleanup candidates in the current index. A repeated filename can be legitimate for independent targets. Review free-form legacy profile entries manually. For explicit per-target draft mappings, the TeX targets section in PROJECT.md accepts a three-column table ordered as target ID, role, authoritative draft path (one research-relative path per row). A named path or file size alone does not establish authority.

1. **Confirm each canonical draft and TeX entry point.** Show the target ID, authoritative draft (Word, TeX or another designated format), compilable TeX source, and published PDF. Give the current and intended research-relative paths and identify the revision supplying each file. Check the accepted tree against PROJECT.md and any existing PROJECT.json. Flag missing files, empty placeholders, duplicates and candidates found only on a pending branch. Carry forward an existing designation when the file and location match. Ask the researcher to resolve competing versions or an unclear destination before registering that target. Other confirmed targets can proceed.
2. **Keep or move the confirmed files.** If the researcher designates a new location, move the authorized draft, TeX source or existing final PDF on the research session branch. Use `git mv` for tracked files, verify the destination is available, and preserve read-only originals when importing an authorized copy. Check the moved files against their pre-move contents, update dependent paths and both profiles, then test the affected TeX target. Report old and new locations and any build warnings. Preserve the last published PDF until the normal build checks pass.
3. **Flag legacy build products and propose cleanup.** From the research checkout, inspect tracked paths, including clean files. For common candidates run:

   ```sh
   git ls-files -- '*.aux' '*.log' '*.toc' '*.out' '*.nav' '*.snm' '*.synctex.gz' '*.fls' '*.fdb_latexmk' '*.blg'
   ```

   Verify each candidate against the target and its build outputs. In particular, logs and output files may serve other project purposes. Report the confirmed count and paths, and list ambiguous files separately. Propose a separate cleanup commit using `git rm --cached -- <confirmed paths>` and narrowly scoped ignore rules if in-place builds can recreate them. Preserve sources, bibliography inputs, figures and final PDFs. Perform the cleanup only when authorized, then verify the index and rebuild the affected targets using tex-build/.

## Build TeX drafts

Keep target registrations in the private workspace PROJECT.json (schema 2).
Describe document roles and the research-owned reproduction procedure in
PROJECT.md. Keep standalone instructions with the research materials. Never
require private profiles, approval records or workflow software to compile
a standalone research checkout. Compile existing publication inputs separately
from empirical regeneration. PDF tracking is a project decision.

### Standalone reproduction check

Use a disposable export of the intended research revision. Exclude legacy
management files, private settings, caches, Git metadata and prior target
PDFs. Preserve research inputs, including PDFs embedded in the manuscript.
Start with a clean home and environment, outside the installed workspace.
Run the documented research command with only the documented dependencies.
Check the recorder, warnings, output pages and changes to the entire export,
including ignored files. Compare with a managed build from the same inputs
and engine. Report any discrepancies and any undocumented commands used.

Test compilation with prepared inputs first. Test regeneration separately
only within the approved research scope and with authorized data. Report
missing data or instructions explicitly. A successful compilation alone
does not establish empirical reproducibility. Keep installation and upgrade
read-only with respect to research documentation. Propose any necessary
README or script changes separately.

The example in examples/standalone runs both steps. To reuse its executable
from a private script profile with the default source directory, configure
compile.sh as the profile script with no arguments. A standalone caller
passes the output directory as argument one.

Existing targets retain the latexmk-pdf default using pdfLaTeX, the entry
file's parent directory, latexmk's bibliography and multipass handling,
workspace tex-build scratch storage and a research-relative PDF. The
optional tex.portable version 1 extension describes other build plans.
The following is the tex section only.

~~~json
{
  "build_profile": "latexmk-pdf",
  "targets": {
    "paper": {"source":"paper/main.tex","pdf":"paper.pdf"},
    "appendix": {"source":"appendix/main.tex","pdf":"appendix.pdf"}
  },
  "portable": {
    "version": 1,
    "profiles": {
      "unicode": {"engine":"xelatex"},
      "local": {"script":"build.sh","args":["--appendix"]}
    },
    "bindings": {
      "paper": {"profile":"unicode","bibliography":["refs.bib"],
                "related":["appendix"],"build_root":"scratch","pdf_root":"delivery"},
      "appendix": {"profile":"local","cwd":".","related":["paper"]}
    }
  }
}
~~~

For fresh installation supply targets and portable in the reviewed choices,
plus outputs mapping scratch and delivery to separate existing absolute
directories outside the workspace. Installed aliases live in external with
access output. Existing workspace profiles can omit the extension. Migration
preserves the schema 2 default without inserting new settings in research.

From the workspace root inspect a plan without execution, writes or approval.

~~~sh
python3 workflow_tools/build-tex/scripts/build_tex.py --plan paper
~~~

Resolve source, script, cwd and bibliography relative to research. Resolve
pdf under pdf_root when supplied, otherwise under research. A build_root
selects the parent of future isolated run directories. Engine names are
single executable names. Script arguments are literal strings. Related IDs
denote a joint selection, including reciprocal references, without specifying
pass order. The plan records resolved paths and hashes of the declared inputs.
Its digest identifies that configuration and selection only. Actual dependency
traces and output checks remain necessary.

### Build drivers

The executable field indicates runner support. Check the installed tools
separately. A named pdflatex, xelatex or lualatex engine selects the
corresponding latexmk mode with project rc files disabled. Other configured
executables run directly once and must accept the TeX recorder, interaction,
halt-on-error and output-directory flags and produce a PDF. No engine fallback
is attempted. Use a research script when additional passes are necessary.
Selecting a target also builds its transitive related list. Declare both directions
for reciprocal references. Use unique source stems and xr externaldocument
by stem. Each round reads the previous round's peer .aux files via TEXINPUTS.
Scripts must preserve that search path. After five rounds without identical
auxiliary bytes, publication stops. Each driver handles its own internal
passes. Declared bibliography directories extend BIBINPUTS. Check actual
BibTeX or Biber reads in the dependency trace.

Each configured build_root holds isolated runs. External PDFs appear as
alias:relative/path.pdf in reports and operation registrations. Tracking a
research PDF is optional. The runner leaves the Git index untouched.
Poppler pdftoppm renders every candidate page at 480 pixels on the long
edge. Inspect preview images in the trace directory and compare changed
page numbers with previous images. A null comparison means no readable
baseline. Inspect fine detail at full resolution separately. Matching previews
do not prove numerical or scientific correctness.

A script binding selects an executable research-relative file with its own
interpreter declaration and literal argument list. Inspect the script and
its dependencies first. Select a trusted compilation-only invocation.
Do not run a combined analysis and manuscript script without separate
research authorization. The runner never invokes the empirical pipeline.
Scripts receive these environment variables, also usable by standalone callers.

| Variable | Value |
|---|---|
| TEX_SOURCE | Absolute entry path in a temporary research copy |
| TEX_OUTPUT_DIR | Absolute private output directory for this run |
| TEX_TARGET | Registered document ID |

The working directory is relative to the copy, defaulting to the entry
directory. The copy omits .git and symlinks. Ordinary relative writes disappear
when the run finishes. The copy is not a security sandbox. Absolute writes,
external programs and network access retain the caller's permissions.
Allow space for a temporary checkout. Do not modify manuscript inputs or
regenerate exhibits in the script. Use already prepared publication inputs.

Example executable research script with no workflow imports, accepting the
same paths from standalone callers through positional arguments.

~~~sh
#!/bin/sh
set -eu
source_file=${TEX_SOURCE:-${1:?supply TeX source}}
out=${TEX_OUTPUT_DIR:-${2:?supply output directory}}
exec latexmk -norc -pdf -recorder -interaction=nonstopmode -halt-on-error \
  "-outdir=$out" "$source_file"
~~~

A successful driver must leave a readable PDF, log and nonempty .fls recorder
in the target output directory using the source stem. The recorder must
include the registered source. Review unresolved warnings and private
transcripts. Profile changes, including script bytes and arguments, invalidate
prior custom build evidence. No build automatically commits or circulates a PDF.

Run the installed script from the workspace root. Supply one ID, a space-separated selection, or `--all`. Use Python 3.9+ on POSIX, latexmk with pdfLaTeX, installed document packages and bibliography tools, and Poppler pdfinfo and pdftoppm. Run it on trusted project sources. Relative inputs resolve from the configured working directory. The script serializes invocations and uses a fresh run directory under the selected build root for each selected document. Keep its logs, auxiliary files and intermediate PDFs there for review.

```sh
python3 workflow_tools/build-tex/scripts/build_tex.py manuscript online-appendix
```

| Exit | Result | Publication |
|---|---|---|
| 0 | Every selected target compiled and its PDF passed validation. | Replace the selected final PDFs. |
| 1 | Compilation produced readable PDFs, with unresolved citations or references after the final pass. | Warn, print intermediate PDF paths and retain the prior final PDFs. |
| 2 | Invalid configuration, compilation failure, unreadable PDF or publication error. | Compilation errors withhold the entire selection. Publication and reporting errors trigger rollback. Process interruption is not transactional. |

After validating the registry, attempt every selected target. The highest severity governs the selection. Prepare all final copies before replacement; each replacement is atomic. The build command never stages or commits. During installation, verify that each ID appears in both profiles, output destinations are unique and scoped to research or registered output roots, and the configured build tools are available before the first TeX build.

## Workspace memory and baseline check

The session, review, trial and project wiki commands discover a single enclosing workspace from the current directory, including nested research directories. From another approved directory invoke the installed script by absolute path and pass `--workspace /physical/path/to/workspace`. For session.py place the option after the subcommand. Use the actual workspace path without symlink components. An incomplete private profile requires repair or migration before running these tools.

Use `research_state.py HUMAN --workspace WORKSPACE` to compare the private baseline records from anywhere. Supplying only HUMAN prints the observed fingerprint. Only the startup section and private checkpoint receive a clean baseline advance. Keep local instructions outside that section.

An interrupted session opening leaves `memory/runtime/session-opening.json`. Retry the identical opening command. Preserve conflicting records and reconcile before continuing. If an older installation left `research/.git/workflow-session-opening.json`, resolve that pending opening with the original release before starting a new session. Do not silently discard either record.

Open an ordinary workspace directory containing a root AGENTS.md and three independent sibling repositories, research/, memory/ and wiki/. Keep the human checkout outside this workspace with read-only access. The human fetches only the session branch from research/. Store resume notes, review status, checkpoints and their commits in memory/. Promote durable decisions to PROJECT.md. Preserve pending branches, uncommitted agent work and an accessible source for outstanding review requests before replacing research/. Rename the old clone and retain it until its proposals have been resolved.

The check-baseline skill runs this procedure using the existing helper. During installation copy the baseline helper from the selected workflow revision into the installed tool directory. Create workspace AGENTS.md with the human checkout path, instructions to read WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md, and the startup command below. Before initial adoption, inspect human checkout status and confirm how to handle existing edits. From the workspace root run:

```sh
python3 workflow_tools/research_state.py "/path/to/human-project"
```

Copy the two output lines together into workspace AGENTS.md and memory/checkpoint.md. Keep these live hashes outside the tracked research instructions so recording them cannot itself change human main. Commit checkpoints in the private memory repository. On startup, resume, before handoff and at checkpoints run:

```sh
python3 workflow_tools/research_state.py "/path/to/human-project" --check AGENTS.md memory/checkpoint.md --accept-clean-advance
```

When canonical local main advances from the last accepted commit and its checkout is clean, the helper records the new baseline automatically in both workspace files. Commit the refreshed memory checkpoint, fetch the verified revision into research/, and use it for new work. Preserve existing session branches and edits; review any reconciliation separately. A matching baseline needs no action. If the checkout has changed and contains staged, unstaged or nonignored untracked work, pause to confirm before adopting it. A rewritten history, invalid record or unreadable checkout is a verification error: inspect the cause before relying on the baseline. To inspect without updating records, omit `--accept-clean-advance`. Preserve the historical installation base in PROJECT.md.

The fingerprint covers staged index entries and the names, file contents, executable flags and symlink targets of tracked and ordinary nonignored untracked files. It reads these files at each check. Run while the human checkout is idle. Ignored untracked data requires a separate agreed manifest if relevant. Unsupported nested repositories require a separate check. For GitHub-only access use `git ls-remote <upstream> refs/heads/main` and compare its revision with both records. Record `Research workspace SHA-256: unobserved` in both files. Use this remote comparison in the startup instructions in place of the local helper. Ask the human to run the helper in their checkout and supply its output if local edit detection is required.


## 1. Establish the baseline

Start by recording the researcher’s objective in their words. Identify the intended audience, research question, deliverable and acceptance criterion. Record the authoritative draft, data vintage, code entry points and baseline commit or dated snapshot. Inspect outstanding local edits before creating a branch. If the repository and a review copy disagree, identify both versions and ask which governs only when that choice affects the work.

For an existing project, inventory the files needed for the approved step. For each, record its path, role, origin, version and availability. Link earlier discussions to decisions by title, date and a short quotation or precise paraphrase. Distinguish a researcher request, an approved decision, an assistant proposal and a superseded decision. A suggestion in an old review is evidence of a proposal. Verify its status before treating it as an instruction.

For a new project, document the intended unit of observation, source population, outcomes and comparisons as far as they are known. Mark undecided items as open. Create folders and scripts when there is work for them.

## 2. One branch and one pull request per repository session

For local Git projects, use the session commands in the installed check-baseline skill to open the branch, record checkpoints and review cleanup candidates. Supply known pending dependencies when opening a session. Legacy handoff evidence and branches to retain can be supplied at cleanup.

1. **Open a fresh branch before the first edit.** A session runs from its opening checkpoint to its closing checkpoint. A new thread or a resumed session after closure gets a new branch, even when continuing the same task. Verify the repository, intended remote, current main revision and working-tree status. Create a uniquely named branch from the accepted main baseline, for example `session/20261201-1523-seller-audit`. If there are unrelated local changes, preserve them and use another independent agent clone with the same access and memory setup. Record the base revision. If prior work is awaiting review, record its PR as a dependency and check the new diff for duplicated work.
2. **Limit the diff.** Identify the approved step, its deliverable and its acceptance check. Change only the files and lines needed to complete it. Preserve user edits. Skip unrelated refactoring, reformatting, regenerated outputs and speculative improvements. Record follow-up ideas separately.
3. **Commit each increment immediately.** Treat one independently explainable change as an increment, such as correcting a contrast label and updating its affected table. Before starting the next increment, run the relevant check, inspect the staged diff, and commit only the intended changes with a descriptive message. Preserve the individual commits for review. Include a fix discovered later in its own commit.
4. **Review the complete session diff.** Compare the branch with its PR base. Account for each changed file and report the checks actually run, their outcomes and open issues. The researcher may accept individual findings or request a narrower PR. Prepare any requested revision on a session branch and subject the final diff to review.
5. **Hand off using the selected method.** For local review, write the closing checkpoint in the sibling memory/ repository and run the installed prepare-local-review skill from the workspace root. Its script runs git request-pull in the independent clone and prints the review and acceptance commands. Keep it available and supply the fetch command, base, head, checks and open issues. The agent never pushes in local mode. The human fetches into a review branch, inspects its head and diff, and runs `git merge --ff-only review/NAME` on main upon approval. For GitHub review, use the following hosted procedure. Write the closing checkpoint in the sibling memory/ repository. Push only the session branch to the authorized fork and open one PR against `main`. The PR identifies the objective, base, commits, changed files, checks, outstanding issues and requested human decision. Use a draft PR when work is incomplete. Verify the PR URL, base and head, and return them in the handoff. If the host, credentials or network prevent publication, retain the branch and commits, provide the prepared PR description, and mark publication pending. If there is genuinely no diff, report that fact; do not manufacture an empty change to obtain a PR.
6. **Reserve main for the human.** The agent must never push to, commit on, or merge into `main`, approve its own PR, enable auto-merge, enqueue a merge or bypass protection. A human reviews and approves the final revision and performs the merge. Researcher approval of a step authorizes the scoped work. Record acceptance on main only after verifying the merged PR and resulting revision.

7. **Clean up after acceptance.** Record the reviewed head and the authoritative main revision in the checkpoint. For local review, the human removes the completed review branch in their checkout. At the next session, fetch authoritative main, open the new session branch and list candidates with `git branch --merged FETCH_HEAD --list "session/*"`. For each completed proposal, verify its current tip with `git merge-base --is-ancestor <branch> <accepted-main-commit>`, then run `git branch -d <branch>` only on success. Skip active tasks, branches checked out in any worktree, and heads still needed for review. Keep any branch that fails either check. For hosted review, verify the merged PR and its final head before removing a session branch from the authorized fork. If a squash or rebase prevents ancestry verification, retain the branch for separate review.

### Choosing the method within one project

Record allowed methods in PROJECT.md and the chosen method, accepted baseline and merge destination in each session log. For local reviews give the agent project write access only to its dedicated workspace and read access to the human checkout. If both methods are enabled, the researcher can select one per session or inspect locally before approving on GitHub. Enabling GitHub as an option does not authorize publishing each local task. For a combined review, compare the fetched head with the hosted PR head and review any additional commits. Merge once at the selected destination. Before starting another session, verify the accepted commit there and reconcile any divergence through the applicable review process.

### Enforce the GitHub boundary on the repository host

For GitHub, configure an active rule targeting `main` that requires a pull request and at least one approving review, dismisses stale approvals after new commits, and blocks force pushes and deletion. Require review by designated human owners for all paths, including the ownership file itself. Use a distinct agent identity with permission to publish session branches and open PRs. Reserve updates to main for the human merger where the host supports that restriction. Keep agent credentials out of bypass lists and withhold permission to change protection settings. If the agent uses the researcher’s own credentials, the host sees the same identity for both. Document the actual configuration and any unavailable controls before claiming enforcement. [GitHub ruleset options](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

## 3. Separate the empirical pipeline

Use the project’s existing language and conventions. The names below are examples. Stages may be scripts, notebook sections with explicit inputs and outputs, or existing pipeline targets. A later stage must be runnable against the named outputs of its predecessors.

| Stage | Responsibility | Evidence to retain |
|---|---|---|
| Acquire or import | Download source data or register supplied raw exports. Preserve the original bytes and acquisition details. | Source URL or supplied path, retrieval date, release, coverage, and checksum where it distinguishes versions. Document manual access steps for restricted inputs. |
| Clean | Standardize types, identifiers, dates, labels, missing values and units within each source. | Before/after counts, parse failures, duplicate keys, exclusions and reasons. Retain original identifiers or a crosswalk. |
| Process | Construct outcomes, exposures, treatments, geographic units or other research variables. | Formula, units, timing, eligible population, edge cases, and a worked observation for consequential transformations. |
| Combine | Join or stack sources to produce an analysis file at a declared level. | Keys, expected join cardinality, pre/post row counts, unmatched records by source and the rule used for duplicates or ambiguous matches. |
| Estimate or test | Define the estimand and sample, then run each regression or test. Save machine-readable results. | Specification, contrast direction, units, observations, independent assignment or sampling units, uncertainty method, and applicable weights, degrees of freedom and seed. |
| Produce exhibits | Generate tables and visualizations from saved estimates or declared plotting data. | Script and input, labels and units, denominator, intervals, manuscript exhibit ID and output file. Check signs, scale, rounding and notes against the underlying values. |

For a registered empirical flow, track PROVENANCE.json in the private provenance directory. Use the provenance skill in the installed tool directory to validate it, trace a cell back to its raw sources, trace a changed input or script forward to registered exhibits, and generate full or stage-specific diagrams. Assign each node to the corresponding stage above. Document actual dependencies when a script combines multiple stages or skips one. Keep the register in memory; generate the visualization from it. Record the extent of registration and numerical verification for each exhibit.

For reproduction, first run the original specification against its documented inputs when available. Preserve its output. Compare it with the proposed revision on the same sample, then isolate sample changes. If a discrepancy remains, trace it through the earliest differing stage. Record whether the check passed, failed, or could not be run, and why. A table that compiles still needs a numerical check.

**Examples.** Trace a seller response through the outcome and results table, a geographic exposure through its boundary vintage and join, or an instrumental-variable estimate through its first stage and estimation sample.

## 4. Review and edit manuscripts

- Establish whether the task is structural review, sentence-level editing, or drafting. For review requests, identify the passage, explain the logical or evidentiary issue and ask any unresolved substantive question. Draft replacement prose when requested.
- Use red font for generated or substantively rewritten prose in the review copy. Keep surrounding author text in its existing style. Follow explicit project exceptions. In LaTeX, use the existing revision macro or a scoped red command with xcolor. In Word, apply red font to the changed runs. For Markdown, preview the renderer’s color support and use a rendered review copy if needed.
- Prefer short sentences with one inferential step each. Keep qualifications adjacent to the claim they qualify. Use the author’s terminology. For an empirical result, state the comparison, magnitude and units before its interpretation.
- Check each numerical claim against an exhibit or saved result. Distinguish a registered specification from an exploratory one by linking to the dated plan. For literature claims, cite the original passage, table or page whenever available.
- Compile or render the review copy. Inspect the changed pages, references, red markup, figure labels and table notes. Preserve the marked review copy when preparing an approved clean copy. Use steps 8–10 for author text and final verification.

## 5. Build a literature database in Obsidian

### Discovery and acquisition

1. **Specify coverage.** Record the question, researcher-supplied topics, disciplines, dates, source types, databases and inclusion criteria. Start with an initial search across the agreed sources. Log query strings, filters, search dates, hits, included records and exclusion reasons.
2. **Resolve records.** Give each work a stable citation key. Deduplicate by DOI where available, then title, authors and year. Link working-paper and journal versions, documenting which version supplies each claim. Keep a bibliography that can be exported as BibTeX.
3. **Trace citations.** For each seed, inspect its references and the works citing it. Record the citing and cited keys, discovery source and tracing round. Repeat on relevant additions within the agreed scope. Report the stopping condition, such as a complete round yielding no new eligible works, or a time limit with an explicit remaining queue.
4. **Track access.** Record full text verified, abstract only, or full text sought, together with a lawful acquisition link or outstanding action. Date the access check. Give abstract-based notes a visible status. Add verified methods, limitations and page references after obtaining the text.
5. **Record Google Scholar metadata.** Capture the matched title, authors, publication year, venue where shown, record URL, cited-by count and date observed. Record the version grouping when visible. If Scholar cannot be accessed or a match is ambiguous, leave the count missing and flag it. Store counts from other providers in separately labeled fields.

### Notes, links and counts

Use one short, neutral Markdown note per work. Use workspace-relative `wiki/` as the vault root. A minimal vault can contain `Papers/`, `Authors/`, `Topics/` and a search log. Give the paper note a stable filename. Use Obsidian links such as `[[Paper key]]` for navigation and label the relationship. Count verified citation edges separately from editorial links such as “related method” or “contrasting finding.”

| Paper-note field | Contents |
|---|---|
| Identity and status | Citation key, full reference, DOI or stable link, version, full-text status and last checked date |
| Short summary | Question, setting or sample, design, main finding with units when relevant, and the authors’ stated limits |
| Evidence | Page, section, exhibit or abstract supporting each substantive claim |
| Links | Authors, topics, verified citations to other included papers, and separately labeled thematic links |
| Metadata and review | Google Scholar fields, discovery source, close-reading reason and reviewer status |

**Close-reading queue.** Generate separate rankings by dated Google Scholar citation count and by number of distinct included works citing each paper. For authors, count distinct included works and distinct corpus works citing their included work. Resolve author identities before aggregating. Document self-citation handling, version deduplication, corpus date and the cutoff used for each flag. A work can qualify on either paper ranking. Display the counts and reason so the researcher can revise a cutoff without rebuilding the vault.

**Topic synthesis.** Start with any topics specified by the researcher. Add candidates using the number of distinct papers assigned to a topic, the number of abstracts mentioning a documented term or synonym, and citation links within and between topic groups. Report the abstract-coverage denominator and count a paper once per topic. Inspect the papers supporting each proposed grouping. For each retained topic, write a brief linked account of the question, evidence, points of agreement, disagreements and open questions. Use citation counts for reading priority. Assess evidentiary weight from the underlying studies.

## 6. Keep a dated project record

Keep an append-only log in workspace-relative `memory/checkpoint.md`. Preserve older tracked logs on upgrade unless the human separately approves a migration. Record local date, wall-clock time and timezone at session start, after each substantive step, and at session end. On resume, verify the baseline and read the latest checkpoint for the current branch. Record the result, checks performed and next action for each substantive step. When that step closes the session, write one end entry covering the step and handoff. A session can span several messages. When pausing for review or moving threads, write a closing checkpoint. If a checkpoint was missed, log the actual time and mark any reconstructed details.

Copy this block for each checkpoint. Use “none” or “pending” where appropriate.

```markdown
### YYYY-MM-DD HH:MM TZ — start / step / end
Research main: <accepted human main commit>
Research workspace SHA-256: <accepted fingerprint>
- Project, branch or working copy, baseline revision, session owner:
- Researcher’s objective and source of instruction:
- Approved step, acceptance criterion and scope:
- Work completed since previous checkpoint:
- Decisions, decision maker, rationale and source:
- Assumptions, unresolved questions and affected results:
- Files read or processed; versions or manifest:
- Files created, changed, moved or deleted; reason and paths:
- Verification command or procedure, expected result, observed result:
- Approval status, accepted revision, deferred items:
- Exact next action, prerequisites and handoff location:
```

For large batches, link a manifest with one row per file. Keep sensitive raw data and participant identifiers in their authorized locations. Store paths or access instructions in the log as appropriate. Keep the original decision when a later decision supersedes it, and link the replacement.

## 7. Submit one step for approval

Use a short review record. Specify the decision at the level where the researcher can act on it.

| Item | What to record |
|---|---|
| Scope | Step, baseline, objective and authorized outputs |
| Change | Files, specifications or exhibits affected, with links |
| Verification | Expected and observed results, including discrepancies |
| Interpretation | Which conclusions change, which remain unresolved, and why |
| Decision | Pending, accepted, revision requested, deferred or rejected, with date and decision maker |
| Handoff | Accepted revision or working-copy path, session branch, proposed head, fetch details or PR URL, merge destination and review state, dependencies and next proposed step |

A step is ready for review once its deliverables exist and its checks are documented. It becomes accepted when the researcher approves it. A new thread should be able to locate the inputs, reproduce the checks, identify the last approval and resume at the recorded next action.

## 8. Walk through each substantive section with the researcher

After drafting, list the substantive sections in manuscript order, including analytical appendices. For each section, identify the claims, exhibits and code that produce its evidence. For a section based entirely on theory or prior literature, review the argument and cited evidence and record that it has no empirical code.

For each empirical section, start at the first relevant input and move through the actual code in execution order. Present a natural operation or an explicitly listed group. Show each dependency and its evidence separately. Identify the file and function, notebook cell or line, show the relevant operation, and explain its inputs, output and effect on the section’s result. Where a choice affects the result, show a worked observation, sample count or intermediate estimate. Ask the researcher to accept, correct or defer the presented items. Use the private research review procedure for scientific approval. Wait for the decision before advancing. Record the decision and exact resume point in the session log. If a correction changes downstream evidence, revisit the affected steps.

For example, in an auction-results section, first show how one raw seller response becomes a valuation. Once that step is accepted, show which observations enter the game comparison. Review the estimation call and the table-generation call in subsequent exchanges. Later sections may reference an already reviewed step at the same revision and focus the walkthrough on what changes.

## 9. Incorporate author-supplied section text in black

For each reviewed section, invite the researcher to supply the wording they approve for the manuscript. They may provide a new passage or explicitly designate their existing passage by file, section and revision. Record which text they supplied and where it belongs. If wording is outstanding, mark the section as awaiting author text.

Insert the supplied wording verbatim in black in the review copy and check the rendered section. Preserve citations, qualifications and numerical precision. Keep any agent-proposed additions or rewrites in red for separate review. If verification raises a concern, flag the passage and ask the author to supply or approve the correction. Record author approval and empirical verification separately.

## 10. Verify the prose, regenerate exhibits and independently reproduce estimates

1. **Trace each claim.** Work through the author’s text sentence by sentence. Map each quantitative or substantive empirical claim to a specific table cell, figure series or plotted value and its underlying result. Check the sample, comparison, sign, magnitude, scale, denominator and uncertainty. Check that the wording supports the inference drawn, including causal language and claims of equivalence. For external claims, use the cited source. Mark unsupported claims explicitly.
2. **Rebuild the evidence.** Rerun the generating code from the recorded inputs and revision into a separate verification location. Trace each table cell to its result and each plotted series to its plotting data. Compare the rebuilt and manuscript exhibits, including row and series labels, axes, units, intervals, rounding, notes and sample counts. Inspect the rendered output for errors that would survive a numerical comparison.
3. **Re-implement estimation in another language where feasible.** Use the specified analysis inputs and a separately written implementation, for example Python for an R estimate. Start from the model or test specification. Match observation IDs, outcome construction, weights, contrasts, clustering, degrees of freedom and inference conventions as applicable. Compare unrounded estimates, uncertainty and sample counts using documented tolerances appropriate to the method. If unavailable software, data or methods prevent replication, record the affected estimate, reason and any narrower check completed.
4. **Flag and resolve discrepancies.** For each issue record the section and claim, exhibit location, manuscript value or wording, rebuilt result, independent result if available, and effect on interpretation. Mark each check as verified, discrepant or unverified. Give the researcher the discrepancy list before revising their prose. After any approved correction, regenerate the affected exhibits, recheck dependent claims and record the outcome. Carry unresolved items into the handoff.

### Adopt and execute numbered research flows

Inventory existing code, data inputs, output directories and registered TeX documents before registering a flow. Follow the pipeline instructions in the installed tool directory. At installation or upgrade, record the inventory roots and the next exhibit to adopt in the project profile. Scope new numbered entry points to the approved flow. Preserve existing legacy code until its migration is approved.

Maintain PIPELINE.json for artifact locations, roles, executable commands and dependencies. Point PROJECT.json at that file on adoption. Use PROVENANCE.json version 2 to bind keyed estimates to manuscript values. Keep estimates and exhibit formatting independently runnable. Compare FLOW_COVERAGE.md and FLOW_COVERAGE.json before and after each adoption. Report missing inputs, missing producers and consumers, untraced exhibits, prepared boundaries, and matched cell counts with denominators. Dynamic reads require review; inventory coverage is limited to the configured roots and discoverable document targets.

Review four kinds of units: source datasets by their content digest, authored functions by their implementation digest, imported modules by module name, and exhibit generators by their implementation. Register direct inputs, imports, calls, outputs and object-argument producers. Track decisions per unit. A single explicit decision may cover a fully enumerated group. Compute output trust from its producer and the complete chain of dependencies. Preserve downstream logic approvals when upstream evidence changes. For a saved output require a matching successful execution receipt. Hard verification failures still block acceptance. Follow workflow_tools/pipeline/SKILL.md for registration and review.

## Select the accepted comparison before reproducing an exhibit

From the canonical research checkout's accepted main, resolve the document target and stable exhibit label with the provenance benchmark procedure. Record the resolved commit, version, input manifest, producing revision, selected rows and artifact hash in the run evidence. A clean advance of main triggers a new resolution. A script's historical self-check is additional evidence only. During legacy adoption reconcile the included manuscript source, current-refit selectors and historical sources before proposing a register. Report conflicts to the researcher and keep reproduction unverified until resolved.

Check the declared research specification independently of matching archived numbers. Before window averages, validate expected canonical units, years, uniqueness at the intended grain, and nonmissing values for each required variable. Use the project's established harmonized inputs or versioned crosswalk before joins and aggregation. Report missing unit-years and any unmatched source identifiers. Keep historical reproduction results and proposed corrections separately identified.

A replacement remains a candidate until the researcher accepts a private exhibit packet for the exact canonical revision. Review the old and proposed hashes, reason, keyed full-precision diff and every changed displayed cell (including rounding and significance symbols). Retain prior version records and immutable artifacts.

### Exhibit registration after a blocked installation

For fresh installations with TeX targets, include a registration_scope object in the reviewed choices. Each target lists the stable labels in the requested acceptance test. Use an empty list only for a target explicitly outside the exhibit test or with no exhibits. A project-wide adoption must inventory every included exhibit. Report the tested scope.

1. Trace the accepted manuscript build entry through its includes to the labeled exhibit. Bring the researcher the exhibit name, actual source path and displayed quantities. Work backward from the included file to its writer or promotion step, the full-precision export that step consumed, the producing estimator invocation and its prepared inputs. Record evidence for each link. A matching refit, a source comment or a catalog entry can identify candidates. Numerical agreement alone does not establish which export supplied the exhibit.
2. Present one review row per exhibit. Identify its prepared inputs, producing code and evidenced revision, estimate artifact and checksum, row selector, unique keys, comparison tolerances and any outstanding specification failure. When the export chain is incomplete or conflicts with the researcher’s account, record “export chain unresolved” and keep registration blocked. Attribute discrepancies to the specific replay that produced them. A canonical specification finding requires evidence from the canonical production chain. Interview the researcher at the first missing link: show the known files, ask which export or build command supplied the exhibit, then trace the answer in both directions. Record researcher identification separately from independently verified links.
3. Prepare the input manifest and private EXHIBIT_REFERENCES.json entry following the provenance procedure. Use the existing exhibit label without editing the manuscript. Verify the candidate against the rendered exhibit and test the resolver on a disposable review copy. Registration records published history; a failed specification stays open. Preserve all prior references.
4. After explicit private benchmark approval, regenerate the plan and rerun apply and verify. A missing, stale or conflicting required reference blocks installation. Display the blocked exhibits and next registration action. Never report that a separate numerical comparison completed installation.

The accepted-reference resolver enforces an ordered, evidence-backed export chain from the included exhibit through its numeric export to its input manifest. An unresolved link blocks scoped installation and the benchmark check. Adoption inventory in a fresh-installed research workspace records the missing link as an exhibit gap. The researcher's confirmed identification and a recorded production receipt are distinct evidence types. See the provenance procedure for record formats.

During registration the researcher can assign export links through the provenance link_map.py browser editor or its assign command. Both write the same review draft. Use the explorer to inspect registered processing steps and follow inputs or downstream uses when tracing an uncertain export.

## Populate the project literature wiki

Literature Mapper maintains the shared raw collection, flat extracts, citation registers
and full paper notes. Record its library root in the workspace PROJECT.json
under `literature.shared_root` (for example, `~/local_documents/literature` or `papers:.` for a registered external library). Keep both library and mapper outside the workspace.
When adopting the literature workflow, refreshing project relevance or incorporating
updated citation registers, run this command from the workspace's research checkout:

    python3 ../workflow_tools/literature/project_wiki.py

Use the Python environment containing literature_mapper with project-wiki support.
For an independent mapper source checkout, add `--mapper-checkout /path/to/literature_mapper`.
The command always selects the mapper's project view and writes to the sibling wiki.
The first run creates wiki/literature_relevance.csv if needed. Populate it with the
project's reviewed decisions or proposed model decisions and rerun. An empty CSV
produces an empty index. Preserve the human fields when updating model judgments.
Keep the CSV, index, and paper stubs outside research/. If the shared registers
are missing, report which mapper build is needed. The shared build is a separate task.

Invoke the `build-project-wiki` skill for this procedure. Supply newly identified
locations with `--shared-root` and, for a source checkout, `--mapper-checkout`.
The command records them and the sibling relevance CSV path in PROJECT.json.

## Empirical trials

From the workspace root, use the installed tools directory:

```sh
python3 workflow_tools/new-trial.py alternative-control --question "Does replacing the control change the estimate?" --benchmark "Table 2, column 3 at the recorded research revision"
```

Read authorized holdings in place through registered aliases. Write numbered scripts
under the trial's code/, new downloads and trial-derived data under data/, and
outputs under results/. Record download URLs, dates and checksums. Document the
commands and baseline reproduction in report.md. Record differences in estimates
and samples separately. At close, record adopt, retain for follow-up, or reject
and link the report and finding from memory/checkpoint.md. To adopt a result,
promote its scripts and register inputs and outputs in the production pipeline.
Reproduce it from registered inputs before using it in a manuscript. Production
steps must never depend on test_space/. Preserve existing trials on upgrade.

## Private scientific records

Use the inventory, validation and provenance directories configured under memory.
Keep PIPELINE.json and audit reports in inventory, APPROVAL_UNITS.json, approvals
and run receipts in validation, and PROVENANCE.json, proposals and export
confirmations in provenance. Artifact paths still describe research or external
mounts. Store revision-bound exhibit decisions under provenance/references/accepted.
Keep historical exports available at their recorded hashes. Never infer verification from a directory or an import.

During upgrade, inspect candidate metadata. Repeat --import-record with each
selected research-relative path when planning. Review the plan and hashes before
applying. Preserve originals in place. The private scientific-history/<plan SHA>
archive contains original bytes under originals/ and a manifest recording the
baseline, checkout, hashes and sizes. Historical records confer no active trust.

Keep data origins, summary statistics, main results, tables, figures and complete
full-precision results for reported models (including suppressed coefficients)
in research. Store datasets and additional unpublished results externally.
For external data keep only metadata and hashes in memory.

### Scientific review and subsequent automation

Define one operation per natural step, such as cleaning one database, constructing
a structurally similar variable family, a multi-merge, one figure or table, or a
regression family. Reconcile the union of operation outputs to all project outputs
with one producer each. Assign every code file to at least one operation.
Record exact hashes separately for implementation, helpers, invocation,
configuration and dependencies. Keep separate approval flags and propagate
dependency decisions to consumers. Present every item in full in the agent's
research review for chat or CLI, including grouped approvals. Human approval
covers implementation correctness, scientific appropriateness given current
knowledge and trust in outputs.

For changed dependencies first rerun affected work. Automatic renewal requires
evidence of byte-identical outputs. Record external data changes and trace all
affected results without requiring approval of the data itself. Require human
review of dependent final manuscripts, tables and figures. These rules describe
the intended review process. Storage alone does not enforce them.

### Record human research decisions

Use the installed research_review.py procedure in the pipeline skill. The agent
supplies a separate assessment of every operation and logical unit, including
upstream dependencies. The researcher may approve or reject the enumerated set
through chat or a terminal. Preserve the exact packet and receipt in private
memory. A decision applies to the evidence shown. Keep unresolved project
coverage visible during scoped review. Do not convert a decision into a legacy
flow approval, execution receipt, publication clearance or permission to merge.

### Provisional deliverables and verification

Drafts support internal work. Work in progress supports preliminary discussion.
For a working paper, present the verification report and review outstanding
issues with the researcher before circulation. Use the fully verified designation
only after the strict report passes and applicable execution, numerical,
benchmark and claim checks are complete. The operation checker evaluates
registered evidence only. It does not independently replicate scientific claims.

An authorized preliminary run or build can proceed with incomplete scientific
approvals. Preserve technical checks on file paths, frozen inputs and build errors.
Keep status and uncertainty private, with no automatic changes to manuscript
text or watermarks. Researcher authorization for circulation is separate from
approval of the underlying results. Generating a report never authorizes sending.

Use the installed verification.py and the pipeline skill. Preserve each report
and comparison in private memory. Record changed input hashes and affected
outputs. An external data refresh requires no human decision on the data.
Recheck dependent results and obtain renewed human approval for affected
final manuscripts, tables and figures, including byte-identical final files.

### File coverage and retirement

The fifth coverage rule requires an identified role for every repository file.
Assign every portion of research code to a unit, every unit to an operation,
and exactly one producer to each scientific output. Every operation must
contribute to a final output. Check input provenance, manuscript and slide
claims, and bibliography references under their respective procedures.
Documentation and repository settings need no scientific producer. Treat
presentation screenshots separately from computed figures. Preserve the
original sources of participant instruments. Keep research inputs, active
references and scientific results out of artifact cleanup.

A PDF of original source material, including a compilation of participant
instructions, may have the researcher-confirmed source-pdf role. This is a
decision about the file's purpose, independent of whether TeX can rebuild it.
Keep its origin, reviewer, decision reference and exact SHA-256 privately.
It requires no scientific producer or final-output entry. List it as an input
where used. Missing or changed bytes block full verification. A registered
TeX target with that role builds a private comparison without replacing the
original. All other registered PDFs retain the producer requirement.

Use file_roles.py as described in the pipeline skill. An unresolved file blocks
complete verification. Investigate before asking the researcher to confirm or
correct the proposed role. Flag historical files for retirement from active
use. Distinguish superseded material from the designated reference version.
Retirement flags never authorize deletion, moving files or rewriting history.

### Rule 6. Deliverable dependencies

Every project-controlled dependency of a registered deliverable must be
identified, classified and traceable to its origin. Run recursive tracing for
each target and reconcile actual reads using the build-tex skill. Document
conditional inputs, generated materials, indirect exports, unrecognized files
and any differences between intended and observed inputs. Follow producers
back to their operations, units and inputs. A successful build alone cannot
resolve unknown provenance. Keep provisional production available.

### Rule 7. Evidence and researcher reasoning

Only the human researcher judges scientific sufficiency, attests to the
authenticity of their argument and grants final scientific approval. The
agent investigates evidence, checks calculations, presents objections and
alternatives, preserves decisions verbatim and flags changed evidence.
An agent finding of supported records an evidence check only. Never infer
researcher approval from that finding, a build or a software-stage approval.

Every substantive scientific claim must have an identified evidence basis
or an explicit unresolved status. Investigate numerical, interpretive, causal,
theoretical and literature claims. Aggregate routine successful checks. Bring
the researcher the exact wording, evidence, alternatives and outstanding
scientific question whenever a claim is ambiguous, disputed or dubious.

Before raising a question, search memory/validation/claims/ under the configured
validation area by stable claim ID, wording and related evidence. Read earlier
arguments in full. Apply the existing reasoning to unchanged evidence. Explain
what is new or still unresolved before asking again. If no substantive argument
exists, keep the issue open and ask the researcher for one in writing. The
argument must explain what the claim means, why the evidence supports that
reading and how the objection or competing interpretation is addressed.
A yes/no answer, status flag or agent paraphrase cannot settle it.

Preserve the researcher's own words verbatim in a new private verification
record under claims/<claim-id>/, alongside the exact claim and source location,
wording hash, evidence paths and hashes, objection, researcher identity, message
reference, date, disposition and link to the prior record. Commit it in memory.
Keep prior versions when wording or evidence changes. Reassess affected claims
with those arguments in view. Record a retained interpretation separately from
a demonstrated numerical match. Never clear an arithmetic discrepancy by
interpretive approval or silently change the manuscript.

### Numerical claim verification

Use the pipeline skill's numerical audit on each traced manuscript, appendix
and presentation. Keep claim mappings, results and exclusions in private memory.
Separate discovery of possible numbers from verification of scientific claims.
Record each numerical statement's location, units, source artifact hash, row
keys, fields and calculation. Inspect the producing code and sample definition.
Do not accept a coincidentally matching value as evidence of the intended source.

Compare direct results and independently reconstruct derived quantities at full
precision before checking the displayed rounding or inequality. Report matches
in aggregate and show discrepancies with location, evidence and calculation.
Investigate ambiguous mappings, unsupported syntax and PDF-only material
within the current scope. Source matching alone does not certify rendering
or scientific interpretation.
Keep provisional outputs available while any issue remains open.

**Revisit in a future stage.** Numerical discovery currently excludes values
embedded in graphics, generated by arbitrary macros, or expressed entirely
in words. Disclose these limits in coverage reports. Leave these cases outside
the current review requirements and do not count them as verified.

### Interpretation review (Stage 6F.3)

Run workflow_tools/interpretations.py with --workspace ROOT --target NAME
--trace SHA after building. Open the private report for the traced source
hashes and uncovered files. Read each source in full. In the validation
area create claims/interpretations.json using this structure.

    {"version":1,"targets":{"paper":{
      "claims":{"Gap":{"source":"paper.tex","wording":"The groups differ.",
        "evidence":["results.csv"],"numerical":[]}},
      "coverage":{"paper.tex":{"sha256":"...","claims":["Gap"],
        "review":"Reviewed all sentences and captions for substantive claims."}}
    }}}

Use stable project-wide IDs, unique exact quotes, research paths or approved
alias paths, and numerical candidate IDs from the same target. List the
sorted claim IDs in each source review. Explain exclusions even for an empty
list. Coverage is an agent attestation, not automated semantic discovery.

Add --claim Gap to inspect the current evidence, full history and related
arguments. Read these before asking questions. Reuse unchanged decisions.
Add --digest DIGEST from this inspection and --decision PRIVATE_JSON to
append a decision. Use status supported, unsupported or unresolved plus
analysis explaining the evidence and its limits. For ambiguous, dubious or
disputed claims also supply objection and alternative, and new_question
explaining what changed or remains unresolved when prior context exists.

For objections present the complete packet and both researcher_attestations.
Only the researcher selects retained or revision-required and supplies the
matching attestation, meaning, support and response in their own words.
Use --researcher-decision PRIVATE_JSON instead of --decision with the same
--digest. Include status, reviewer, reference, meaning, support, response
and attestation. The researcher may enter the decision directly via CLI or
the agent may transcribe an explicit chat reply verbatim with its message
reference. Never generate the argument or attest on the researcher's behalf.
The tool checks record structure and review binding. It cannot authenticate
the speaker or judge reasoning. Keep unattested historical decisions open.
A complete evidence review grants no scientific approval. Commit the register and
event files in private memory. A changed source or evidence requires
reassessment. Missing records and unmatched numbers block verification.
Draft and working-paper builds remain available.

### Publication readiness (Stage 6F.4)

For each selected TeX target inventory all included exhibits in the private
validation area in publication/benchmarks.json. Use the following format.

    {"targets":{"paper":{"review":"Table A is the sole exhibit.",
      "candidates":{"tab:a":"results.csv"}}}}

Use current keyed CSV exports in research or an approved alias. Explain
an empty candidate map explicitly. Reconcile every label with the private
accepted register. The agent checks inventory completeness manually.
The checker compares each listed export against the accepted canonical
reference. Unresolved coverage, changed evidence or missing pipeline
receipts block final verification. Use the configured TeX build trace for
PDF production. Other operations need matching pipeline execution evidence.

Run verification.py report --mode fully-verified with repeated --output PATH
and --trace TARGET=SHA256 from the build. Inspect checks and publication_readiness
in the private report. Blocked reports list failed checks. Resolve the issues
and rerun. Exit status 1 also covers awaiting-researcher. Present the exact
outputs, hashes, checks, prior decisions and limitations from the private
publication/reviews packet. Only the human decides scientific sufficiency.
For an explicit scientific approval repeat the same report command adding
--scientific-reply "APPROVE SCIENCE DIGEST" --reviewer NAME --reference MESSAGE.
Use the complete review_sha256 and the researcher's exact reply in chat or CLI.
Never infer approval from a software request. This records an attestation,
without authenticating the speaker. Recheck immediately before use. Any
changed packet needs its own decision. Preserve packets and decisions in
private memory. A verified selection grants no permission to circulate.
Draft, work-in-progress and working-paper reports remain available.

### Table review and verification diagnostics

Review each logical table once, including all panels, headings, notes and
nested TeX inputs. Present its label, sources, producing operations, evidence,
direct and derived checks, outstanding exceptions and linked interpretations.
Show every table explicitly when grouping decisions. The existing scientific
decision covers the listed table hashes together. Never request approval per
cell. A matched count alone cannot establish scientific approval.

Read diagnostics in the private deliverable report. Separate raw candidate
counts, table units, outstanding agent investigations, operation reviews,
questions requiring human judgment and the final scientific decision.
Outside-table counts are candidates, not a count of distinct prose claims.
Use numerical_claims/TARGET/table_review/units in the report and follow the
audit path to tables/LABEL/cells and candidates for the individual checks.
Classify nonclaims with reasons. Check empty tables and custom or dynamic
environments manually. Resolve ambiguous boundaries before relying on totals.
Use stable unique labels. Unlabelled tables use source and ordinal as a fallback.

To compare with an earlier grouped audit run numerical_claims.py scan with
--target NAME --trace SHA --previous OLD_AUDIT_SHA. Use the old audit filename
without .json. Review changed spans against the actual rows and columns,
especially with repeated values. Trace the cause through the mappings and
evidence. Recheck the entire affected table and linked claims. Present old
and new values and evidence changes for renewed review. Preserve prior audits.

### Prose review

Present one scientific statement with all its component checks. For example,
an estimate, standard error, confidence interval and p-value can form one
review item. Retain both interval bounds and each displayed comparison.
Read diagnostics by target and follow prose_review/units to the exact wording,
source, first numerical line, evidence hashes and referenced tables. In the
private numerical audit, prose/ID/candidates lists the individual checks.

Sentence grouping is a starting point for agent investigation. Inspect
headings, equation fragments, footnotes, dates and formatting separately.
Record reasoned nonclaim mappings for nonclaims. A group of nonclaims stays
in the audit and drops out of the review list. Use the interpretation register
for scientific reasoning and human adjudication. A prose group is no approval.

When one statement spans sentences or a sentence makes distinct claims, add
an optional top-level prose object to the private claims/numerical.json,
alongside version and targets. For example, the following single entry uses
a stable ID and a unique, contiguous quote from the traced source.

    {"prose":{"paper":{"Effect":{"source":"paper.tex",
      "wording":"The difference was 0.5. Its standard error was 0.1."}}}}

Provide nonoverlapping exact quotes for the relevant spans. Keep line breaks
and TeX commands. Check prose_issues for stale quotes and overlaps. Automatic
grouping stops at file boundaries. Inspect custom macros and claims spanning
files manually. Use --previous OLD_AUDIT_SHA to compare prose_changes. Edited
wording may appear as removal and addition. Recheck all the components and
linked interpretations after an evidence change. Present every affected
statement explicitly in the existing grouped scientific decision.

## Raw acquisitions

Keep external storage read-only for agents. Register the existing external raw/
directory in private PROJECT.json under external as alias raw with access input.
Register processed/ separately as an output alias. This describes its role
in researcher execution. Keep the agent sandbox read-only for both directories. Check effective sandbox permissions.
Never grant external write access to the agent or run promotion via escalation.

Download authorized original bytes into test_space/acquisitions/<dataset>/<filename>.
Create this directory on demand. Keep publisher archives intact. Put exploratory
extraction, transformations and test outputs in ordinary trial directories.
Never promote trial results or derived files. Use a credential-free source URL.
From the workspace root, using the installed tools directory, for example

    python3 workflow_tools/acquisition.py prepare --dataset survey --filename survey.zip --publisher Agency --source https://example.org/survey.zip --retrieved 2026-01-01T00:00:00Z --method 'Direct HTTPS download' --rights 'Public use'

Review the source, retrieval details, rights, size, hash and destination with
the researcher. Check publisher checksums when available. Record the acquisition
script revision and parameters in --method if applicable. Stop at awaiting
researcher execution. Only the researcher runs the following outside the agent
sandbox after checking the tool, original bytes and manifest in a quiet workspace.

    python3 workflow_tools/acquisition.py promote MANIFEST_SHA256 --raw /absolute/project/raw --confirm-original

The command relies on human confirmation of origin. It verifies byte identity,
publishes raw/<dataset>/<sha256>/<filename> without replacement and records a
receipt in memory/inventory/acquisitions/ alongside the manifest. Keep both in
private history. Retry the same manifest after interruption. Retain staged bytes
until the receipt and destination are verified. No automatic cleanup.

Register the versioned input and hash. Record origin and summary statistics in
research. Only the researcher runs registered repository code to regenerate
processed/ from raw inputs and recorded dependencies. Each processed file needs
one producer. Use the same code with trial output paths for agent tests. Never
use test_space as a production input. Verify production input, code and output
hashes and trace changed results before requesting affected final approvals.
Execution alone grants no scientific approval.

## Production evidence

Everything in test_space is temporary. No trial artifact, execution receipt or
exploratory summary in memory can establish production provenance, operation
coverage, scientific approval or execution evidence. To adopt a trial, transfer
the relevant code into research, register dependencies and producers, then
independently regenerate every production output. Deleting all test_space
contents must leave production reproducibility, approval validity, scientific
verification and manuscript compilation intact. Test this on disposable copies.
Keep pending original downloads until promoted or intentionally discarded.

In the private profile, map raw to a dedicated external input directory and
processed to a separate output directory. The sandbox must deny agent writes to
both. Mark an intermediate as generated with mount processed and path clean.csv
in the pipeline. Register processed:clean.csv as the cleaning operation's output
and the consuming operation's input, with an explicit dependency on cleaning.
Declare the publication input under its repository-relative path. Never promote
processed files. Use the same repository code and scientific logic in trials.

The researcher reviews the commands, scripts and paths and runs from research
outside the agent sandbox, for example

    python3 ../workflow_tools/pipeline/scripts/pipeline.py run --target paper --mount raw=/project/raw --mount processed=/project/processed --researcher-production

For pending dependency renewal the researcher can instead run
`python3 ../workflow_tools/verification.py retest --researcher-production`.
The flag records execution intent. It does not authenticate a person or grant
filesystem access. Do not escalate agent access. Agent checks use
`python3 ../workflow_tools/verification.py status` and the usual review and
publication reports. Execution and scientific approval remain separate.

Review computed paths and subprocesses explicitly. Literal code checks and
TeX recorder checks cannot detect every undeclared read by arbitrary scripts.
Keep scripts independent of private notes and trial paths. When uncertain,
reproduce from declared inputs in isolation before accepting evidence.

## Production dependencies

Apply rules 8–11 in AGENTS.md before reporting scientific verification.
Review declarations against source and available execution evidence, including
indirect dependencies. Record discrepancies and observation gaps privately.
If coverage cannot be established, keep the affected results unresolved even
when automated checks pass. Drafts may identify outstanding work.

Keep the portable data register, resolver and setup instructions in research.
Map dataset IDs to storage roles and relative locations. Configure machine
roots separately so a recipient can run the analysis without workflow tools.
Require registered IDs for production dataset reads and writes. Forbid direct
absolute or relative paths, arbitrary environment paths and network URLs in
analysis code even when they point to registered files. Only the resolver
may translate IDs to paths under configured roots. Reject unknown IDs, root
escapes including symlinks, and unauthorized writes. Acquire remote data
separately. Preserve human control of raw promotion and processed production.

Trace apparently unused reads and fields through later operations and exported
datasets. A dataset can itself be a final scientific output. Register its
producer and final output even if no regression consumes it. A dataset schema
can document field names, types, units, keys, missingness and intended uses.
For example, keep income_sq if promised in the released panel or consumed by
a later regression. For planned use, record the intended consumer and revisit
at the next relevant review. A plan alone cannot establish a live dependency
or justify an otherwise disconnected production operation.

Label validation code and unit tests explicitly and link them to the operation
or invariant they check. Exercise defensive branches with appropriate fixtures.
Test evidence does not replace production execution. Investigate unexplained
unused code for omitted scientific steps before proposing removal. Preserve
the investigation record and obtain authorization before deleting dead code.

## Dataset registration

Rule 12 permits authorized legacy execution, builds and provisional reports
with open findings. Apply registered access to new production code. Migrate
legacy reads and writes incrementally. Never grant new permissions to keep a
legacy run working. Investigate bypasses during code review before final signoff.

In the research root, add a reviewed data-register.json and copy the portable
[Python resolver](workflow_tools/data_paths.py) alongside it for Python projects.
Track the resolver as research code. Other languages must implement the same
ID and root checks independently of the private workflow. Do not change an
existing research checkout during installation. Example for a released panel:

```json
{
  "version": 1,
  "datasets": {
    "panel": {
      "root": "processed", "path": "panel.csv", "producer": "clean",
      "primary_key": ["id"],
      "fields": {
        "id": {"type":"string","units":"identifier","nullable":false,"description":"Household ID","use":"published_field"},
        "income_sq": {"type":"number","units":"USD squared","nullable":true,"description":"Income squared","use":"planned_use","consumer":"nonlinear model"}
      }
    }
  },
  "non_data": {"paper.pdf":"Manuscript"}
}
```

Use research for repository files or an approved external alias. Register
processed:panel.csv in clean's outputs and in final_outputs for a dataset
product. Omit producer for original inputs. Standalone recipients supply
their own mounts, for example `mounts = {"processed": (directory, "output")}`
with an absolute canonical directory and input for read-only roots. Use
`data_path("panel", mounts)` for reads and pass `producer="clean"` for
authorized writes. A returned path does not enforce OS permissions. Keep
external writes in researcher production runs.

Declare every field with type integer, number, string, boolean, date or
category and use active, published_field, planned_use, validation or
intermediate. Document units and meaning. Planned fields require a consumer.
Use [] when no key exists. Every operation input and output must be a dataset
or have a non_data explanation. Common data extensions require registration.
A project with no such artifacts can use an empty datasets object.

Run `python3 workflow_tools/datasets.py` from the workspace for a read-only
inventory. Add `--strict` for a failing exit on registration gaps. Publication
reports bind the register hash and require completeness for final approval.
CSV/TSV checks assume UTF-8, headers, empty missing values, ISO dates, boolean
true/false or 1/0 and exact text keys. Other formats require separate content
review (schema_review). Review the actual data and resolver use independently.
The audit covers declared operations, without tracing arbitrary file access.

## Static dependency review

From the workspace run the installed tool (substitute the installed tools
directory for workflow_tools on older workspaces).

```sh
python3 workflow_tools/static_dependencies.py
python3 workflow_tools/static_dependencies.py --check-new
python3 workflow_tools/static_dependencies.py --strict
```

The first command reports without blocking work. Use the second during
development to identify newly introduced unresolved calls. It fails if
the baseline is unavailable or scanning fails. The last requires full
reconciliation. Publication reports include the findings and source hashes.
Open findings block final scientific approval, never provisional reports.
Keep paths and detailed results private. Report counts and changed issues
first, with the operation, file, line and unit or notebook cell available.

The comparison uses the recorded research main commit in workspace AGENTS.md.
Legacy means the same call was present in that file at that revision. The
comparison counts occurrences and uses Python call structure, parsed R
calls and notebook cell identity. New copies count separately. Renaming a
file or editing a call can flag an existing call. This dates source
occurrences, not the age of a registration error. Recheck all findings if
registration changes. Unknown history never establishes legacy status.

For dataset calls use a literal ID directly in the resolver call, for example
`read.csv(data_path("panel", mounts))`. Bind the read to an operation input
and the write to its output and named producer. Explicit non_data artifacts
and code components are checked separately. Register local modules and
repository-relative sourced scripts as units of the operation or a prerequisite.
Declare third-party imports by operation in the optional top-level packages
mapping in data-register.json, for example `"packages":{"clean":["pandas"]}`.
Use Python import names or R package names. Python standard library detection
uses the scanning interpreter. A declaration does not establish installation,
identity, version or approval of a package.

The scanner parses .py, .R, fenced R chunks in .Rmd and .qmd, and Python or R .ipynb code cells without running
research code. R requires Rscript. Review parse failures, notebook magics,
indirect arguments, wrappers, conditional execution and computed imports.
R locations refer to the enclosing top-level statement. Common APIs are
recognized syntactically. Aliasing, custom APIs, other languages and runtime
effects require independent inspection. A clean scan cannot prove that all
actual reads and writes were observed or prevent an unauthorized access.

## Production programming guidance

Keep the data source, selected method and output destination visible in the
operation. Prefer ordinary imports and direct calls to named functions. Pass
loaded data or explicit parameters into reusable calculation helpers. A
successful run or byte-identical result cannot establish which callable a
runtime lookup will select in a different environment.

For example, avoid dispatching a reader through a configuration string:

```python
panel = getattr(pd, config["reader"])(config["path"])
result = estimators[config["method"]](panel)
```

Use explicit dependencies for the selected and reviewed specification:

```python
panel = pd.read_csv(data_path("panel", mounts))
result = estimate_panel(panel)
```

In R, prefer `panel <- read.csv(data_path("panel", mounts))` and
`estimate_panel(panel)` over `get(reader)(path)` or `do.call(method, args)`.
If multiple specifications are required, declare their inputs, name the
alternatives and show the selection conditions. Preserve the intended method
and options. Escalate ambiguous scientific choices to the researcher.

A visible fixed target such as `do.call(rbind, results)` or its cbind
counterpart is reported as fixed-dispatch. Once assigned to an operation,
this pattern alone does not block approval. Inspect the arguments separately.

Inspect indirect-call, dynamic-import and unsupported-source findings even
when the program runs. Trace wrappers to the actual file or package, compare
the call with the operation register and simplify new code before submission.
Group repeated symptoms by wrapper or call site. When changing legacy code,
compare outputs and renew affected reviews. Under Rule 12 authorized work
may continue while findings remain. Unresolved findings block final
verification. An unsupported source needs scanner support or migration
before this automated check can pass. Do not suppress it by renaming files.
The scanner recognizes selected syntax and known code extensions. Review
unrecognized wrappers and other languages manually.

## Human indirection review

A researcher may retain a justified indirect call after reviewing its
implementation, possible targets, selection conditions, dependencies and
tests. Trace the actual implementation first. Show every eligible finding
in the selected operation with the corresponding code and evidence.
Explain any bypass risk, including how the registered locations are enforced.
Record the researcher's rationale for retaining the design. Stop if targets
remain unknown or any required use is unauthorized.

Use the installed tool from the workspace. Replace the example details with
the reviewed operation, targets and reasoning. Keep private material out of
shared logs. Previewing creates a private packet without granting approval.

```sh
review=(python3 workflow_tools/indirection_review.py --operation fit
  --targets 'methods selects estimate_panel or estimate_weighted'
  --rationale 'The fixed mapping covers both prespecified models. Tests compare each branch to its direct call.')
"${review[@]}"
```

For chat, present the complete packet and ask the researcher to reply
`APPROVE INDIRECT <SHA256>` using the displayed review digest. Record the
exact reply, reviewer and message reference. For terminal review the
researcher runs the interactive alternative personally.

```sh
"${review[@]}" --reviewer "$reviewer" --reference "$message" --reply "$reply"
# Alternative for a researcher working in a terminal
"${review[@]}" --reviewer "$reviewer" --interactive
```

Cancellation or withholding approval leaves the findings unresolved.
The command checks the exact reply and evidence. It cannot authenticate a
chat author or judge the scientific sufficiency of the rationale. Inspect
the next static scan for reviewed_issue and indirection_decisions. Decisions
live under private validation/indirection. A change to the reviewed calls,
operation or upstream unit hashes, inputs, dataset register, pipeline or
project profile requires fresh review. Prior records remain available.

This resolves only assigned indirect dispatch, dynamic imports and computed
targets such as wrapper arguments. It cannot clear a literal data-path
bypass, an identified missing registration or producer edge, an unparsed
source, a missing operation, or any independent verification check. It
grants no execution permission, operation approval or publication approval.

## Computational environments

For new pipeline operations maintain environment.json at the research
root. Document how to recreate the environment with ordinary research
tools. Keep platform-specific package locks when available. No workflow
software is required to run the research independently. For example:

```json
{
  "version": 1,
  "operations": {
    "clean": {"runtime":"python","packages":["numpy","pandas"]},
    "estimate": {"runtime":"R","packages":["sandwich","stats"]}
  }
}
```

Use operation IDs matching pipeline steps. Include registered package names
and the distributions needed by each step, including relevant transitive
dependencies. This version expects import and distribution names to match.
Declare optional libraries as an array of runtime-relative library filenames
under libraries. Use a trusted interpreter environment and PATH. Run the
workflow under the Python interpreter used for Python steps. R steps must
use the Rscript resolved on PATH. The R probe uses --vanilla. Compare actual
startup options, local modules, library paths and numerical settings when
reviewing a project. Record RNG algorithms and seeds in the operation code
or configuration. The recorder does not infer them from arbitrary scripts.

From the workspace, adjust workflow_tools to the installed tools directory.
The following examples inspect the environment without loading research
scripts or installing packages.

```sh
python3 workflow_tools/runtime_evidence.py --runtime python --package numpy --inventory --record
python3 workflow_tools/runtime_evidence.py --runtime R --package stats --inventory --record
python3 workflow_tools/runtime_evidence.py --runtime python --package numpy --portable
```

The inventory lists installed versions. Only selected packages receive
content hashes. Add --compare with the previous SHA-256 and the same options
to inspect changes. Private records live under validation/environments.
Review portable output before sharing it with the replication instructions.
It summarizes selected versions, settings and platform without installation
paths. It is not a complete lockfile.

The review packet and run receipts include per-operation snapshots. The
runner compares them before and after execution. Declared evidence includes
the interpreter, package file hashes aggregated by relative filename,
individual package native libraries, selected runtime binaries and numerical
settings. Python excludes bytecode caches and files outside the distribution
root. R hashes installed package directories. The snapshot does not trace
actual runtime imports, all system dependencies, callbacks or subprocesses.

Use verification.py status to inspect environment_states and
environment_changes. Compare these with the initial review. For a change,
use verification.py retest under existing authorization. External production
still requires researcher execution. Automatic renewal requires complete
coverage, current inputs, matching operation evidence and byte-identical
outputs for all affected steps. A changed result requires investigation
and fresh applicable decisions. A new scientific publication decision is
separate. A missing or unavailable environment blocks final verification
for executable steps. Continue authorized legacy work under Rule 12.

## Code use and retirement

Start with `python3 workflow_tools/code_use.py --summary` from the workspace.
Use the actual installed tools folder. Omit --summary for details and add
--strict for a nonzero exit on outstanding work. Final verification requires
accounted findings and no outstanding retirements. Rule 12 preserves authorized
execution, compilation and preliminary reports. This check neither executes
research code nor changes research files.

### Investigate before proposing changes

Check possible-external-use against the reported call sites. A matching name
is a lead and cannot prove the caller selected that definition.
Inspect Python and R scripts, notebook cells and fenced R chunks in R Markdown
or Quarto. Static checks use names within the source, including other parseable
Python cells. They cannot establish runtime use, precise scope, dynamic dispatch
or downstream consumption. Python checks include unused imports, adjacent
overwrites and simple unreachable paths. R package declarations need review
because packages can supply functions without an explicit namespace. Unsupported
or unparseable sources remain visible. Trace likely omissions through helpers,
subsequent regressions, exported datasets and consumers. Ask the researcher
about missing merges, variables or alternative specifications.

Group the work by file and explain each proposed disposition. Show the
relevant operation, code, evidence and consequences. A matching registered
producer and field can supply schema context. Confirm the field belongs to
that product. A planned use requires a named consumer and later reconsideration.
A released dataset may itself be the product. Label defensive checks and
unit tests and exercise failure cases using appropriate fixtures. Preserve
exploratory history privately. Other provenance and approval gates still apply.

### Optional evidence

Base requires no coverage package. Missing measurement means unknown. Review
unmeasured branches using documented evidence or justified conditional use.
Where available, normalize a coverage tool's line and branch data into the
following JSON in the private validation area under
`code-use/coverage/<source-sha256>.json`. Obtain the digest from the exact
source measured. Retain the original report and run reference privately.
Use one-based lines and branch pairs of source and destination line numbers.
A negative destination denotes exit. Use cell review for notebooks.

```json
{
  "file": "code/clean.py",
  "source_sha256": "<full SHA-256>",
  "scope": "production",
  "reference": "run identifier and retained report",
  "executed_lines": [1, 2, 4],
  "missing_lines": [3],
  "executed_branches": [[2, 4]],
  "missing_branches": [[2, 3]]
}
```

Use scope test for test-only evidence. Only production evidence with at least
two observed destinations and no missing edge at that line can account for a
simple branch automatically. Investigate reported misses. The tool checks
identity and consistency, without authenticating the origin of supplied data.
Coverage of a line does not prove its scientific necessity or correctness.

### Record a grouped disposition

Register the operation and code units before review. Use the digest from
outstanding as GROUP. Save the template privately and fill in each role,
reason and evidence reference, preserving the original finding and order.
Choose used, conditional, validation, unit-test, planned-use, published-field
or retire. Specify invariant for checks and tests, consumer for planned-use
and dataset for published-field. Use the configured private validation
directory in place of the default below.

```sh
mkdir -p memory/validation/code-use/notes
python3 workflow_tools/code_use.py --group "$GROUP" > memory/validation/code-use/notes/review.json
# After filling the notes, preview the exact packet
python3 workflow_tools/code_use.py --group "$GROUP" --notes review.json
```

Present every item and the SHA-256 to the researcher. For chat require
`APPROVE USE <digest>` and preserve the exact reply and message reference.
Alternatively the researcher can use the interactive terminal.

```sh
python3 workflow_tools/code_use.py --group "$GROUP" --notes review.json --reviewer "$reviewer" --reference "$message" --reply "$reply"
python3 workflow_tools/code_use.py --group "$GROUP" --notes review.json --reviewer "$reviewer" --interactive
```

Chat identity is attested. These private decisions are specific to the file,
findings, evidence and mappings. Changes reopen affected groups. Separate
logical-unit approvals still operate independently. A retire item stays open
until resolved. Obtain separate authorization, remove confirmed dead code on
a review branch, update registers, rerun affected operations, compare outputs
and rescan. Keep the old review and Git history. Never remove a branch solely
because one sample failed to exercise it.

## Integrated scientific review

Use the installed tools directory for this workspace. For a draft or working
paper start with a compact report. Supply every requested deliverable with
--output and use current build trace digests for registered TeX targets.

```sh
python3 workflow_tools/verification.py report --mode working-paper \
  --output paper.pdf --trace "paper=$TRACE" --summary
```

The first line gives the private evidence path. The JSON includes report_sha256,
the digest of the complete saved report. To see what changed, use a previous
report for exactly the same deliverables in this workspace.

```sh
python3 workflow_tools/verification.py report --mode working-paper \
  --output paper.pdf --trace "paper=$TRACE" --summary --since "$PREVIOUS_REPORT_SHA256"
```

Comparison requires an integrated report. The tool verifies the prior contents,
rejects mismatched output sets and retains continuing blockers alongside opened
and cleared ones. A changed source group can reflect changed evidence, new work
or resolution. Check the underlying records. Report timestamps alone do not
change the scientific review digest.

1. Check mode and publication_status separately. A provisional report can
   succeed while final verification remains blocked. Start with first_action
   and investigate_first. Trace changed inputs to every affected operation,
   inspect numerical discrepancies, and check any rejected decisions. Retesting
   still requires the applicable authorization.
2. Present outstanding researcher questions with evidence and any prior
   interpretation. Present the full scientific packet before asking for a
   decision. Use its review_sha256 for scientific approval, never report_sha256.
   Do not approve or circulate anything from the summary alone.
3. Work through agent_tasks in order. Each blocker appears in one task.
   Investigate registration gaps before attributing downstream failures.
   Prepare code-use and indirection reviews where appropriate. Check
   environments, execution receipts and relevant build traces. Retain
   every table and prose check. Investigative work counts are not approval
   requests. Missing registration may prevent discovery of additional work.
4. In the full JSON, integrated_review.sources groups open findings once per
   source file. Each dependencies entry is a zero-based index into
   static_dependencies.findings. Each code_groups entry is a key in
   code_use.groups. Consult diagnostics for table and prose worklists,
   claim links and per-check actions. A previously reviewed warning remains
   in its original record. Review preparation also lists separate schema
   reviews and outstanding retirement groups.

Omit --summary to print the complete report. The integrated view is derived
after the existing scientific checks and approval digest. Sorting, grouping
and comparison cannot clear findings or create decisions. Rule 12, the
existing exit codes and Base capability limits continue to apply.
