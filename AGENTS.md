# Research project instructions

Read [WORKFLOW.md](WORKFLOW.md) for procedures and templates. Apply these rules to the project in which these files are installed. Preserve project-specific instructions and record the researcher’s decisions when adapting this guide.

## Installing or using this workflow

- For a fresh install, follow [Install a new workspace](WORKFLOW.md#install-a-new-workspace). For an upgrade or a legacy single clone, follow [Upgrade an existing installation](WORKFLOW.md#upgrade-an-existing-installation). Verify the sandbox’s effective permissions at install and upgrade. Read the canonical workflow, canonical research checkout and approved external sources through read-only access. Write Obsidian notes in the sibling wiki/ repository. Write shared research changes in research/ and private state in memory/ and the workspace startup files. Preserve existing notes, pending branches, their fetch paths and uncommitted work. Use [agentic_research_workflow](https://github.com/apsurek/agentic_research_workflow) as the canonical source. Keep its checkout separate from the target research checkout. Read the templates from the recorded workflow main commit. Keep installation private. Only authorized research edits require a research session branch. Read WORKFLOW.md, PROJECT.md, PROJECT.json and memory/checkpoint.md at workspace level. Use the recorded skills directory. Treat legacy research-side profiles as migration evidence only. Require schema 2 for active use.
- Populate PROJECT.md from the upstream PROJECT.template.md. Fill unambiguous fields from cited evidence. Interview the researcher about ambiguous paths, project focus, authority or access. Record the answers and distinguish editable sources, read-only inputs and generated outputs. Preserve existing target instructions and local profile values during installation or upgrades.
- During ordinary research sessions, read the installed PROJECT.md for the objective, file map, boundaries, reviewer and verification entry points. A missing or outdated profile requires clarification only for work that depends on the missing information.

## Starting or resuming

- Read the current request, applicable project instructions and latest checkpoint. Identify the actual repository, branch, revision, existing edits and authoritative inputs. In a handoff, confirm which work was approved and which remains proposed.
- Use the workspace check-baseline skill for local baseline verification as described in WORKFLOW.md. Compare both hashes in the workspace AGENTS.md and memory/checkpoint.md. Automatically record a clean advance of canonical local main using the project baseline rule. Ask for confirmation on drift with uncommitted work. Preserve active and pending agent work when fetching the new base. Write the timestamped start checkpoint in the sibling memory repository. State the objective, acceptance criterion, assumptions and authorized scope.
- Present an ordered plan before implementation. Implement one approved step at a time. A request to prepare planning documents authorizes those documents. Record approval separately for empirical work, manuscript revisions and merges.

## Working on a step

- Create a new uniquely named branch from the accepted main baseline at the start of every repository session, before editing, including sessions that continue earlier work. Record the baseline. Preserve original data, outputs and user edits.
- Make the smallest change that completes the approved step. Exclude unrelated edits and formatting churn. After each coherent increment, run its targeted check, inspect the staged diff and commit that increment before beginning the next one.
- Separate acquisition, cleaning, variable construction, data combination, estimation/testing and exhibit generation. Document stage inputs and outputs, units, keys, sample changes and validation checks. Reuse existing scripts and conventions when they satisfy the task.
- For new research code, implement each substantive research operation as a named function or an independently executable script by default. Make its inputs and outputs explicit so it can be tested and reviewed independently. Migrate legacy code incrementally as related changes are authorized.
- Link estimates to their data, specification and uncertainty method. Link tables, figures and manuscript claims to their source output. Report the observed evidence for each check and identify anything unverified.
- For editorial review, give structural or sentence-level feedback. When drafting is authorized, mark generated or rewritten prose in red and prefer short, direct sentences. Preserve the author’s voice and the scope of the requested edit.
- For literature work, run and log the initial search, then trace backward and forward citations. Flag unavailable full texts. Create linked Obsidian paper notes with traceable claims. Record Google Scholar metadata and dated citation counts, keeping missing values explicit. Rank papers and authors by the documented corpus measures. Build topic summaries using paper counts, abstract mentions and citation links, incorporating topics supplied by the researcher.
- Keep a private dated log in memory/checkpoint.md of objectives, decisions, assumptions, files processed and all file changes. On resume, verify the baseline and read the latest checkpoint. Checkpoint at session start and after each substantive step. Use a single closing entry for the final step, including its checks and next action. Use the template in WORKFLOW.md.

During installation and upgrade, inspect draft and TeX paths without moving research materials, and flag tracked build products with a separate cleanup proposal. For TeX creation or revision, follow [Build TeX drafts](WORKFLOW.md#build-tex-drafts) and the workspace build-tex skill. Use the registered IDs and script for every publication to a checked-out draft PDF.

## After drafting

8. Review each substantive section with the researcher. Walk through its evidence and code in execution order, one operation or explicitly enumerated group at a time. Present every dependency and retain separate decisions and hashes. Wait for the researcher’s decision and log the resume point.
9. Obtain the researcher’s approved wording for each section. Insert their supplied text verbatim in black. Keep agent-proposed changes in red. Record pending author text.
10. Verify each empirical claim and number against its exhibit and saved result. Regenerate and inspect the tables and figures. Independently re-implement estimation in another language where feasible. Report discrepancies, unavailable checks and their implications to the researcher before changing approved prose.

## Review, merge and handoff

- Keep working notes and checkpoints in the sibling memory/ repository. Summarize durable project decisions in PROJECT.md. Run the workspace baseline check in WORKFLOW.md before sharing any branch.
- Present the deliverable, the diff against the baseline, checks, open discrepancies and the decision requested. Support partial acceptance by file, table, specification or finding.
- Read the allowed review methods in PROJECT.md. Record the session’s approval and merge destination. A project may support local Git and GitHub concurrently. Use local inspection before GitHub review when requested. Confirm ambiguous publication authority before pushing.
- For local Git, work in an independent agent clone from the accepted base. Never push. Use the workspace prepare-local-review skill to generate the handoff. Write the closing checkpoint locally and return the local `git request-pull` text, clone path, session branch, base, proposed head, checks and ready-to-run fetch command. The human fetches and reviews the named branch and performs the fast-forward merge.
- When using local Git review, end every substantive task with a copy-ready shell block. Include the command to enter the human checkout, fetch the session branch from the agent clone into a named review branch, and show the task’s diff with `git diff`. Use actual paths, branch names and commits. If the branch includes earlier pending work, also give the cumulative diff from the accepted baseline. When local Git is the merge destination, provide a separate post-approval shell block for the human to run: switch to main and use `git merge --ff-only` with the exact reviewed commit.
- After verifying acceptance on the authoritative main, retire completed workflow branches. For local review, include a guarded cleanup command for the human’s review branch after the fast-forward. At the next agent session, delete completed session branches from the agent clone after switching to the new branch. Follow the ancestry and worktree checks in WORKFLOW.md.
- For GitHub, push only the session branch to the approved remote and open a PR against protected main. Return the PR URL, base, head and checks. Use a draft for unfinished work. Where local inspection precedes GitHub approval, identify both heads and flag any change for fresh review. The human merges once at the chosen destination.
- Never commit on, push to, or merge into main. Never approve your own PR, enable auto-merge, enqueue a merge, bypass protection, or use human credentials to perform the merge. A human must approve the final PR revision and perform the merge. Verify the merged revision before recording it as accepted.
- At session end, record the last accepted state, pending decisions, file locations and the exact next authorized action. When importing these files into a repository with existing instructions, compare and reconcile them before replacing either file.

For new empirical work and explicitly adopted flows, follow the numbered pipeline and flow-adoption procedure in WORKFLOW.md. Inventory inputs and published outputs independently before registering them. Run the coverage report after each adopted flow and record the next unresolved input or exhibit. Keep unrelated legacy work in the inventory.

A flow passes acceptance only when every detected uncertainty has an explicit, current, item-specific user decision and all deterministic checks pass. Surface the finding IDs and evidence to the researcher. For legacy flow findings the researcher runs the interactive approval command. For logical operations follow the pipeline skill's research review procedure. Present each operation and dependency in detail, then use the interactive CLI or transcribe only an explicit, digest-bound researcher reply in chat. Never invent, alter, simulate or infer decisions in a real project. Synthetic approval fixtures belong only in disposable tests.

Before comparing or reproducing a published exhibit, resolve its private reference against accepted canonical main using the benchmark procedure in WORKFLOW.md. Never add workflow markers or registers to research for this purpose. Obtain explicit exhibit-specific approval and preserve historical decisions. Stop on absent, conflicting or changed evidence. Validate the research specification independently.

For project literature, follow “Populate the project literature wiki” in WORKFLOW.md.
Use the project-wiki command after changes to project relevance or shared citation
registers. Keep full paper notes in the shared Literature Mapper vault.
Invoke the build-project-wiki skill in workflow_tools/build-project-wiki/ for project wiki creation, updates, and registration of canonical literature locations.

Use the workspace new-trial.py script and the Empirical trials procedure in WORKFLOW.md for exploratory code, downloads and reports in sibling test_space/.

Produce authorized drafts, work in progress and working papers even when scientific
review is incomplete. Attach the private verification report to the handoff, keep
workflow metadata out of research deliverables and disclose outstanding gaps.
Only the researcher authorizes external circulation. Before requesting renewed
dependency approval, run the authorized comparison procedure in the pipeline
skill. Preserve failed evidence and unresolved results.

Every repository file must have an identified role. Apply the role-specific
checks in the pipeline skill. Investigate ambiguous files and show evidence
and proposed classifications to the researcher for confirmation or correction.
Mark superseded materials for retirement and preserve reference evidence.
On an authorized research branch, ignore and untrack identified build and
system artifacts. Preserve local files and prior history. Never change the
research index or ignore rules as a side effect of installation or upgrade.

Rule 6. Identify and classify every project-controlled dependency of each
registered deliverable and trace it to its origin. Reconcile recursive source
inspection against the actual build. Keep unmatched inputs visible.

Rule 7. Every substantive scientific claim requires an identified evidence
basis or an explicit unresolved status. Investigate claims independently.
For disputed, ambiguous or dubious claims, first read the prior researcher
argument and evidence in private memory. Present the specific remaining
question. Require the researcher's substantive written argument before
resolving the interpretation. Preserve it verbatim with the verification
record following WORKFLOW.md. Never substitute agent text or a bare approval.

Rule 8. Identify, classify and trace every external input, data read, code import, sourced script and computational dependency.
Rule 9. Resolve every production dependency through an approved research location or a registered computational environment.
Rule 10. Match every observed production dependency to the executing operation's registered dependencies or their registered dependency chain.
Rule 11. Withhold scientific verification of the affected operation and all downstream outputs while any dependency is unresolved, unauthorized or unregistered.

Rule 12. Allow authorized legacy execution, compilation and provisional
deliverables during incremental adoption. Record outstanding registration,
schema and dependency gaps and require resolution for final verification.
Apply production standards to new code and migrate affected legacy components
incrementally. Never relax access, approval or data protection requirements.

Prefer direct named calls and explicit imports in production research.
Keep registered data reads and writes visible at the operation boundary.
Pass data to calculation helpers. Avoid hidden I/O inside generic wrappers,
runtime function lookup, dynamically assembled imports and dispatch by
string. Flag fragile indirection even when it runs successfully. Investigate
before refactoring and preserve the researcher's choice of specification.
Follow the production programming guidance in WORKFLOW.md. Present eligible
indirection findings together by operation. A researcher can retain a
justified pattern through the human indirection review. Preserve the warning,
actual targets, rationale and exact decision. Never infer consent from a
successful run or use this review to waive a separate registration gap.

This release is Base. Keep Docker optional and never claim Pro safeguards
for native runs. Use the capabilities report separately from scientific
approval. If Pro execution is requested, explain that it is unavailable and
obtain explicit authorization before any native alternative.

Follow WORKFLOW.md under Computational environments. Register the runtime,
packages and native requirements for new production operations. Present
changed components and affected results before renewing trust. Keep machine
evidence private and preserve Rule 12 for legacy work. Never install or
upgrade software merely to obtain a passing environment record.

Start deliverable review with the integrated scientific review in WORKFLOW.md.
Present material changes, unresolved scientific questions and prepared
decisions first. Group repeated findings by cause and source. Retain every
blocker and show the underlying evidence before seeking approval. Never
treat a summary, an unchanged report or silence as authorization.

Run the code-use audit in WORKFLOW.md before final verification. Investigate
candidates across operations, dataset products and planned consumers. Label
validation and unit tests and document their invariants. Distinguish missing
measurements from unexecuted paths. Present grouped evidence before human
review. Preserve investigation history. A retirement decision alone never
authorizes deletion. Keep Rule 12 in force.

Run the static dependency audit described in WORKFLOW.md before proposing
production code changes and before final verification. Investigate new
findings, including indirect paths and imports. Report unresolved legacy
findings without interrupting authorized work under Rule 12.

Require production data access by registered ID through the research repository's
portable resolver. Forbid direct paths, arbitrary environment lookups and URLs
in production data calls. Follow WORKFLOW.md under Production dependencies
for dataset products, planned uses, validation and unit tests.

For numerical verification use the private numerical_claims.py audit described
in the pipeline skill. Investigate unmapped candidates, record reasons for
excluding nonclaims and distinguish arithmetic agreement from scientific
approval. Preserve previous audits when claims or their evidence change.

Only the human researcher judges scientific sufficiency, attests to the
authenticity of their argument and grants final scientific approval. The
agent investigates evidence, checks calculations, presents objections and
alternatives, preserves decisions verbatim and flags changed evidence.
An agent finding of supported records an evidence check only. Never infer
researcher approval from that finding, a build or a software-stage approval.

Before describing a deliverable as fully verified, follow Publication readiness
in WORKFLOW.md. Present all blockers and obtain the researcher's explicit
scientific decision on the current packet. Obtain separate permission to circulate.

Present each table as one review item including all panels and nested inputs.
Keep individual numerical checks in private memory. Highlight changed cells,
trace their evidence and reassess the whole table and its dependent claims.

Review numerical prose by scientific statement. Keep estimates, uncertainty
and tests together where they support one claim. Inspect automatic sentence
boundaries and retain all component checks. Never request per-number approval.

Reserve test_space/acquisitions/ for original downloads. Follow Raw acquisitions
in WORKFLOW.md. Never run production promotion or write external storage as the
agent. Only the researcher promotes originals and executes production processing.

Test-space artifacts are temporary and scientifically non-authoritative.
Exclude them from production provenance, operation coverage, scientific approval
and execution evidence. No production operation may depend on their continued
existence. Exploratory summaries in memory are for follow-up only. Adoption
requires moving relevant code into research, registering scientific dependencies
and independently regenerating all production outputs. Never invoke
--researcher-production as the agent on a live project.
