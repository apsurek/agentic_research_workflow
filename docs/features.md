# Research workflow feature guide

Use this guide to decide what to delegate, what evidence to expect and when you
need to make a decision. The [setup guide](../README.md) gets you started.
[WORKFLOW.md](../WORKFLOW.md) defines the procedures. The linked tool guides
give commands and file formats. A project uses the versions pinned at installation.

## Base edition

Base includes all scientific review and approval procedures described here.
It requires no Docker installation. Use the [capability report](../WORKFLOW.md#workflow-capabilities)
to distinguish available tools from the evidence for a specific run.
[Future features](future-features.md) describes the proposed Pro expansion.

| I want to… | Start here |
|---|---|
| Set up, upgrade, recover or retire a workspace | [Installation and independence](#installation-and-independence) |
| Delegate a task and review changes | [Sessions and Git](#sessions-and-git) |
| Download data or try an alternative model | [Acquisitions and trials](#acquisitions-and-trials) |
| Bring an existing analysis under review | [Inventory and adoption](#inventory-and-adoption) |
| Know which results I can trust after an edit | [Operations and approvals](#operations-and-approvals) |
| Trace a table back to its inputs | [Provenance and benchmarks](#provenance-and-benchmarks) |
| Verify numbers and scientific arguments | [Claims and interpretations](#claims-and-interpretations) |
| Revise a paper or build a working draft | [Manuscripts and delivery](#manuscripts-and-delivery) |
| Organize papers, citations and reading priorities | [Literature and wiki](#literature-and-wiki) |
| See the whole process in one example | [A survey result from download to publication](#a-survey-result-from-download-to-publication) |

## Installation and independence

The research repository carries the materials a researcher needs to reproduce
the work. The surrounding workspace carries the agent's configuration and
review history. A fresh installation clones accepted research without adding
workflow files or making a research commit.

| Location | What belongs there |
|---|---|
| Workspace root | `AGENTS.md` for startup and boundaries, `WORKFLOW.md` for procedures, `PROJECT.md` for decisions, `PROJECT.json` for machine-readable settings |
| Installed tools | Pinned scripts, skills and schemas. Use the directory recorded in workspace instructions, normally `workflow_tools/`. |
| `research/` | Independent Git checkout, research code, replication instructions, manuscript sources, data origins and summary statistics, publication inputs and full-precision reported model results, including suppressed coefficients |
| `memory/` | Private Git history of plans, checkpoints, inventory, provenance, decisions, comparisons and execution records |
| `wiki/` | Separate Git repository for literature notes, links and screening decisions |
| `test_space/` | Temporary trials and original downloads awaiting promotion, outside Git |
| `tex-build/` | Intermediate builds, logs, recorder files and previews, outside research by default |
| External storage | Versioned raw data, reproducible processed datasets, additional unpublished results and optional PDF destinations |

**Install.** The agent checks permissions and the research baseline, inventories
existing files and drafts, and fills the [installation template](../INSTALLATION.template.md).
Review the proposed locations, revision, diff and SHA-256 in chat before apply.
Verification compares accepted tracked bytes, file types, executable modes and
index, and checks the planned checkout fingerprint including ignored files,
links and refs. Unrelated research files with the same names as workspace
profiles stay in place. The installer uses umask 077 for new clones and private
records and leaves `.codex/` alone.

**Upgrade or migrate.** Inspect local rules, pending branches, custom tools and
old configuration first. Review the [upgrade](../UPGRADE.template.md) and,
when required, [migration](../MIGRATION.template.md) proposals. Active work
requires [workspace schema 2](../workflow_tools/PROJECT.v2.schema.json).
Legacy configuration must migrate. Original records and selected scientific
history are archived privately. Imported history carries no automatic approval.
Recheck the receipt even for a directory repair.

**Recover.** For unchanged inputs retry the approved installation bytes after
checking drift. If workflow main advances during an incomplete installation,
review a replacement with its own digest. Keep the previous approvals and
archives. Conflicting edits need reconciliation. For an interrupted upgrade,
inspect the [recovery proposal](../RECOVERY.template.md) and remaining diff.
See [installation commands](../workflow_tools/manage-workspace/SKILL.md) and
[repeated interruption handling](../WORKFLOW.md#recover-an-interrupted-installation).

**Retire or transfer.** Resolve pending branches and preserve unpublished work
and private records before separating the research checkout. Test the recipient's
documented commands with only declared dependencies and authorized data.
Check regeneration separately from compilation. This is a manual procedure.
See the [standalone example](../examples/standalone/README.md).

## Sessions and Git

Agree on one objective, scope and acceptance criterion. The [baseline and
session helper](../workflow_tools/check-baseline/SKILL.md) checks the human
checkout, records clean advances under the project policy and surfaces local
changes for confirmation. The agent works on a named session branch. Dated
start, step and end checkpoints record decisions, affected files, verification,
open questions and the next action. Resume from the checkpoint and preserve
dependencies on earlier proposals.

Review the actual diff and test results. For [local review](../workflow_tools/prepare-local-review/SKILL.md)
the agent supplies fetch, inspection and fast-forward commands for the exact
commit. For hosted review the agent uses an authorized fork and pull request.
The repository host must enforce branch protections. Choose one destination
for acceptance. Clean up only after checking ancestry, pending dependencies
and worktrees. See [review options](../README.md).

| Decision | What it authorizes |
|---|---|
| Installation or migration approval | The exact reviewed management plan |
| Task authorization | Work within the agreed scope |
| Git acceptance | Incorporation of the reviewed revision |
| Raw promotion or production execution | The specified data transfer or computation |
| Operation approval | Confidence in implementation, scientific appropriateness and outputs for the evidence reviewed |
| Scientific approval of a deliverable | The specific evidence and outputs in the current approval packet |
| Circulation authorization | Sharing as explicitly directed by the researcher |

Each decision is separate. A successful run, a merged branch or a generated PDF
cannot grant the remaining approvals.

## Acquisitions and trials

**Original data.** Download authorized publisher bytes into
`test_space/acquisitions/<dataset>/<filename>`. Keep original archives intact.
[Acquisition preparation](../workflow_tools/acquisition.py) records the source,
publisher, retrieval time, method, rights, size and hash. Verify publisher
checksums when available. The researcher confirms origin and runs promotion
outside the agent sandbox. Promotion verifies the reviewed bytes, preserves
existing versions and records a receipt. Identical content at the same version
path is reused. A hash alone cannot establish authenticity.

**Exploration.** Use [new-trial.py](../workflow_tools/new-trial.py) to record a
question, benchmark and starting revision. Keep trial code, data, results and
a report together. Compare samples as well as estimates. Record adopt, retain
or reject in the checkpoint. Keep useful summaries for context. No trial file
or summary supplies production evidence. Before discarding trials, safeguard
any original acquisitions awaiting promotion.

**Production.** Register raw and processed paths as separate aliases.
`output` describes the processed directory's role in researcher execution.
Keep both directories read-only for the agent. The researcher runs registered
repository code with `--researcher-production` for external generation. The
flag records intent. Filesystem permissions enforce access. Only original
acquisitions can be promoted. Extraction, cleaning and transformations must
be reproducible from recorded inputs and code. See [raw acquisitions](../WORKFLOW.md#raw-acquisitions)
and [production evidence](../WORKFLOW.md#production-evidence).

## Inventory and adoption

Start with a read-only inspection of research and a private inventory report.
The [pipeline guide](../workflow_tools/pipeline/SKILL.md) covers code roots,
data aliases, working directories, numbered scripts, published exhibits and
unresolved reads. Trace outputs backward and sources forward. Review computed
paths, manual steps and unsupported languages explicitly. Use the standalone
practice override only inside a disposable example.

The workflow defines twelve coverage rules.

1. Every scientific output has exactly one producing operation.
2. Every code unit belongs to at least one operation.
3. Every portion of research code belongs to an identified unit.
4. Every operation produces a final output or contributes to one downstream.
5. Every repository file has an identified role.
6. Every project-controlled deliverable dependency has a classification and traceable origin.
7. Every substantive claim has evidence or an explicit unresolved status.

8. Identify, classify and trace every external input, data read, code import, sourced script and computational dependency.
9. Resolve every production dependency through an approved research location or a registered computational environment.
10. Match every observed production dependency to the executing operation's registered dependencies or their registered dependency chain.
11. Withhold scientific verification of the affected operation and all downstream outputs while any dependency is unresolved, unauthorized or unregistered.

12. Permit authorized legacy work during incremental [dataset registration](../WORKFLOW.md#dataset-registration), keeping unresolved gaps visible until final verification.

[Static dependency review](../WORKFLOW.md#static-dependency-review) compares
Python, R and notebook access with registered operations and separates
existing findings from additions. It flags common indirect calls and
unsupported source extensions for [programming review](../WORKFLOW.md#production-programming-guidance).
The [human indirection review](../WORKFLOW.md#human-indirection-review) lets
researchers retain justified indirect calls with a decision bound to the
reviewed implementation. The original warnings remain visible.
Rules 8–11 require agent review. The tools do not automatically observe all
runtime access or enforce a filesystem boundary. See [Production dependencies](../WORKFLOW.md#production-dependencies).

[File classification](../workflow_tools/file_roles.py) distinguishes code,
inputs, generated outputs, manuscripts, presentation assets, bibliography,
documentation and other roles. Investigate ambiguous files and show the
researcher the proposed classification. Flag obsolete material for retirement.
Deletion requires separate authorization.

For a publisher document or participant-instructions PDF, record the reviewed
`source-pdf` designation, origin, reviewer, decision reference and exact hash.
Register consumers. A source requires no producer. A private comparison build
preserves the original. Changed bytes reopen review. Scientific manuscript
PDFs still need producers, including external destinations.

Authorized cleanup adds ignore rules for identified build byproducts and
Finder metadata and removes tracked copies from the index while retaining
local bytes. Review that diff separately from installation.

## Operations and approvals

A natural operation can clean one database, construct a variable family,
merge several inputs, estimate a model family or generate a table or figure.
Prefer named functions or independent scripts for new work. Existing projects
can enroll one operation at a time while unresolved coverage stays visible.

**Identify the implementation.** [Operation scans, snapshots and comparisons](../workflow_tools/operations.py)
track logical units, source fragments, files and dependencies. A unit may group
a function, its settings and its call. Assign shared helpers or configuration
separate IDs. Exact bytes matter, including formatting. Python and R support
top-level units, notebooks use code cell IDs and source, and R Markdown and
Quarto use chunks. Review ambiguous boundaries and ordinal selectors. Automatic
approval of a standalone Python import declaration covers only that declaration.

**Review.** The agent prepares a [research review packet](../workflow_tools/research_review.py)
with the operation, underlying units, inputs, outputs and upstream dependencies.
Reviewers can approve or reject via chat or CLI. Group decisions require every
item to be presented explicitly. Private packets and receipts retain the
evidence used for each decision. A scoped review can pass while project-wide
coverage remains incomplete.

**Execute.** Inspect the [pipeline register format](../workflow_tools/pipeline/schema.json).
Plan a target or step, review its commands and prerequisites, then execute
within the authorized scope. The runner checks declared inputs, commands,
implementation bindings and generated files. An ordinary step failure restores
prior declared outputs. It cannot undo arbitrary side effects of project code.
Verification checks current evidence without running research scripts.

| What changed | Required response |
|---|---|
| Implementation, helper, invocation or configuration | Inspect affected units, renew applicable decisions and refresh stale execution receipts. Reapproval alone cannot establish execution. |
| Dependency only | Retest affected work. Automatic renewal requires complete coverage and a successful byte-identical comparison. |
| External input | Record the new version and affected results. Renew human review of dependent final manuscripts, tables and figures even if their bytes match. |
| Missing output, altered output or stale receipt | Identify the producer and regenerate or investigate before relying on the result. |
| Trial contents removed | Production results, coverage, approvals, verification and compilation must remain independent of those files. |

For the current status use [verification.py](../workflow_tools/verification.py).
`status` checks recorded evidence. `retest` executes code and may replace
outputs. Use [the pipeline procedure](../workflow_tools/pipeline/SKILL.md#propagate-review-decisions)
to decide which is appropriate.

## Integrated scientific review

Use [the compact report](../WORKFLOW.md#integrated-scientific-review) to see
the first action, scientific decisions, changed results and grouped agent
work. Compare a prior private report by its SHA-256. Every blocker remains
visible and the full record links source groups to their original findings.
Optional Pro capabilities remain outside scientific approval.

## Code use and retirement

The [code-use review](../WORKFLOW.md#code-use-and-retirement) identifies
possible unused imports, calculations and fields, branches needing evidence,
tests and validation guards. It accepts optional line and branch evidence
without requiring monitoring software. Investigate downstream use and schema
commitments before proposing retirement. One decision can cover all listed
items in a file. Open cases affect final verification only.

## Computational environments

[Runtime recording](../WORKFLOW.md#computational-environments) captures Python
and R versions, executable and declared package hashes, selected native
libraries, platform and numerical settings. A portable specification remains
in research. Keep installation paths and detailed inventories in memory.
Review affected operations together. Retest changed environments against
reviewed outputs and renew only on byte-identical results. Runtime tracing
of arbitrary library loads is outside this check.

## Provenance and benchmarks

The [provenance guide](../workflow_tools/provenance/SKILL.md) explains how to
register sources, steps, manual evidence, estimates and displayed cells.
Trace forward from data or code to affected exhibits, or backward from an
exhibit to raw, cleaned, processed, combined or estimated inputs. Inspect JSON
traces or render stage-specific DOT and SVG diagrams. Validation can check
hashes, code anchors, keyed values, scales and rounding.

Use the [link map](../workflow_tools/provenance/LINK_MAP_CLI.md) through its
CLI or local browser interface to construct a proposed chain. Distinguish
leads, run receipts and explicit researcher confirmations. A proposal still
needs evidence and review. Try the [practice project](../examples/link-map/template/README.md).

Before reproducing a published exhibit, resolve the private reference against
accepted research main. Check the source, exhibit identity, producer revision,
input manifest and export chain. Obtain exhibit-specific approval. The
[benchmark tool](../workflow_tools/provenance/scripts/benchmark.py) compares
full-precision CSV exports by keys, selectors, fields and declared tolerances.
Missing or conflicting evidence blocks the comparison. Retain historical
versions and identify replays by their original revision. Research files
need no workflow-specific reference markers.

## Claims and interpretations

Trace registered manuscripts and appendices through nested inputs and actual
build dependencies. Investigate missing, dynamic or ambiguous dependencies.
The agent checks every substantive claim it identifies and reports gaps.

- **Numbers.** [Scan and check candidates](../workflow_tools/numerical_claims.py).
  Bind each scientific value to a source hash, row, field, units and display
  rule. Reconstruct derived values at full precision. Explain nonclaims such
  as identifiers. A coincidental match cannot establish provenance.
- **Tables.** Review each logical table together with its panels, headings,
  cells and notes. Keep the individual checks and compare with prior audits.
- **Prose.** Group related numbers and tests by scientific statement. Inspect
  sentence boundaries and use exact spans to split or join claims when needed.
  Candidate counts measure discovery work, not the number of human decisions.
- **Interpretations.** [Inspect prior reasoning](../workflow_tools/interpretations.py)
  before raising a question. For ambiguous, disputed or dubious claims, present
  the evidence and objection. The researcher supplies a substantive written
  argument and determines whether to retain or revise the claim. Preserve their
  words verbatim, with the decision, evidence and history. Reassess after changes.

The researcher judges scientific sufficiency and attests to the argument's
authenticity. Automated checks bind records to evidence. They cannot identify
every interpretation. Numbers embedded in graphics, arbitrary macros or
word-only expressions remain areas for manual investigation and future tooling.

## Manuscripts and delivery

Agree on structural review, editing or drafting. Walk through substantive
sections with the author. Keep generated or substantially rewritten prose red
in the review copy under the default policy and incorporate author-supplied
text in black. Preserve marked and clean versions as agreed. Inspect rendered
pages, citations, figure labels, notes and uncertainty. Report discrepancies
before revising approved text.

The [TeX build guide](../workflow_tools/build-tex/SKILL.md) covers accepted
and pending draft inventory, build planning, dependency-only tracing and
compilation of one or several targets. Profiles configure engines including
pdfLaTeX and XeLaTeX, repository-owned drivers, working directories, bibliography,
multiple passes, reciprocal references, build roots and PDF destinations.
Compare previews to locate changes and inspect the full-resolution pages.
Separate manuscript compilation from empirical regeneration.

| Report mode | Intended use |
|---|---|
| `draft` | Internal work with outstanding issues recorded privately |
| `work-in-progress` | Preliminary discussion with unresolved checks visible |
| `working-paper` | Present the report and remaining issues for researcher review before circulation |
| `fully-verified` | Require current coverage, operation and execution evidence, applicable build traces, benchmarks, numbers, interpretations and explicit scientific approval |

Reports preserve blockers and evidence privately without automatic manuscript
watermarks. A successful build can still have unresolved scientific checks.
For independent replication, rebuild exhibits, compare full-precision results
and reimplement estimation in another language where feasible. Record
unavailable checks and explain discrepancies. Only the researcher authorizes
circulation. See [publication readiness](../WORKFLOW.md#publication-readiness-stage-6f4).

## Literature and wiki

Define scope, search sources and stopping conditions. Log queries, exclusions,
access status, versions and citation rounds. Deduplicate works, keep stable keys
and link claims to original pages. Distinguish abstract-only notes from verified
full texts. Maintain exportable references and document missing access.

The [project wiki tool](../workflow_tools/build-project-wiki/SKILL.md) uses
shared Literature Mapper registers to build a sibling Obsidian wiki and
relevance CSV. Preserve human screening decisions. Track papers outside the
included corpus as stubs. Use dated external citation counts and within-corpus
links separately to prioritize reading. Document author disambiguation,
coverage and cutoffs. Build topic notes around evidence, disagreement and open
questions. The researcher and agent conduct the search and synthesis. The
wiki tool requires the shared registers to exist.

## A survey result from download to publication

Suppose a paper reports a treatment effect of 3.2 percentage points.

1. The agent records an original survey archive in `test_space/acquisitions/`.
   The researcher checks its origin and promotes the reviewed bytes into raw storage.
2. A trial suggests an improved missing-value rule. The agent documents the
   rationale and transfers the adopted code into the reviewed research branch.
3. Register cleaning, estimation and table generation. The researcher runs
   the production pipeline to create `processed:panel.csv`. The estimate and
   publication table are regenerated from that version.
4. Trace the table cell and sentence to the same full-precision coefficient.
   For a probability difference of 0.032, verify the multiplication by 100.
   Check the sample, comparator, uncertainty and supporting interpretation.
5. Present the operations and their dependencies for review. Build the paper,
   inspect the changed pages and review the strict report. If the raw survey
   changes, trace the affected results and reopen final review.
6. Test independence in a disposable copy. Empty the trial directory, verify
   that approval status is unchanged, regenerate missing outputs from production
   inputs and rebuild the manuscript using its research-only instructions.

For maintainers, the [regression guide](../tests/README.md) maps features
to repeatable tests and describes the limits of the fixtures.
