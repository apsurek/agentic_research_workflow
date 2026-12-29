# Workflow regression tests

Use this directory for repeatable tests and the synthetic inputs they need.
For a researcher-facing overview see the [feature guide](../docs/features.md).
Start with [running the suite](#running-the-suite) or find a test below.

## Feature coverage

| Area | Scripts | What to inspect |
|---|---|---|
| Installation and permissions | [fresh-install.py](fresh-install.py), [install-recovery.py](install-recovery.py), [inspect-workspace.py](inspect-workspace.py) | Baseline identity, hidden changes, mixed umasks, protected .codex, superseded record privacy, exact retry after repeated faults and preservation of user edits |
| Upgrade and migration | [upgrade-closeout.py](upgrade-closeout.py), [workspace-paths.py](workspace-paths.py) | Existing decisions, required migration, private paths, directory repair evidence and safe refusal |
| Sessions and review | [session-lifecycle.py](session-lifecycle.py), [local-review.sh](local-review.sh), [sibling-memory.sh](sibling-memory.sh) | Checkpoints, branch continuity, review fetch, merge and cleanup in temporary repositories |
| Private tools and trials | [private-tools.py](private-tools.py), [acquisition.py](acquisition.py) | Installed roots, wiki and trial isolation, read-only refusal, raw versioning and receipt integrity |
| Inventory and file roles | [file-roles.py](file-roles.py), [source-pdf.py](source-pdf.py), [operations.py](operations.py) | Classification, protected source documents, complete producer coverage and dependency edges |
| Dataset registration | [dataset-register.py](dataset-register.py) | Portable resolution, schema drift, planned fields, path confinement and missing registration |
| Static dependencies | [static-dependencies.py](static-dependencies.py), [indirection-review.py](indirection-review.py) | Python, R and notebook parsing, Git baseline, package and operation checks |
| Computational environments | [runtime-evidence.py](runtime-evidence.py), [verification.py](verification.py) | Python and R packages, native library drift, execution receipts and renewal |
| Integrated review | [integrated-review.py](integrated-review.py), [verification.py](verification.py), [private-benchmark.py](private-benchmark.py) | Blocker preservation, comparisons, researcher questions, approval and drift across an installed scientific cycle |
| Code use | [code-use.py](code-use.py) | Cross-cell references, coverage evidence, planned variables, decisions, retirement and stale reviews |
| Execution and trust | [pipeline-adoption.py](pipeline-adoption.py), [unit-trust.py](unit-trust.py), [caller-expressions.py](caller-expressions.py) | Inherited approvals, exact code changes, rollback and stale results |
| Human decisions | [research-review.py](research-review.py), [verification.py](verification.py) | Review packets, stale receipts, external processed outputs, Base approval without Pro, empty trial space and provisional reports |
| Evidence and benchmarks | [provenance.py](provenance.py), [exhibit-benchmark.py](exhibit-benchmark.py), [private-benchmark.py](private-benchmark.py) | Lineage, keyed values, accepted revision, historical evidence and an integrated synthetic scientific review |
| Link map | [link-map.py](link-map.py), [link-map-example.py](link-map-example.py) | CLI, browser, startup failures, private drafts and worked example |
| Claims | [numerical-claims.py](numerical-claims.py), [interpretations.py](interpretations.py), [substantive-review.py](substantive-review.py) | Numerical mappings, grouped tables and prose, interpretation history and researcher attestations |
| Document inventory | [tex-inventory.py](tex-inventory.py), [tex-dependencies.py](tex-dependencies.py) | Candidate targets, nested source tracing, recorder observations and unresolved inputs |
| Compilation and independence | [build-profiles.py](build-profiles.py), [build-drivers.py](build-drivers.py), [build-coordination.py](build-coordination.py), [build-tex.sh](build-tex.sh), [standalone.py](standalone.py) | Engines, repository drivers, linked targets, external delivery, rollback and independent reproduction |

## Research independence requirements

These stable IDs identify the original research independence checks. A mapping
identifies coverage. Record pass, failure or skip against the revision tested.

| ID | Requirement | Test and observable result |
|---|---|---|
| 1 | Fresh HEAD | fresh-install.py compares the clone HEAD with accepted main after interruption, retry and verification. |
| 2 | Research files | fresh-install.py compares paths, modes, bytes and link targets, including ignored files and directories. |
| 3 | No workflow files in research | fresh-install.py rejects planned research destinations and compares the entire resulting tree with the original. |
| 4 | No staging or commits | fresh-install.py checks index entries, HEAD and branch, then tests drift confined to the index or a tag. |
| 5 | Four workspace files | fresh-install.py checks AGENTS.md, WORKFLOW.md, PROJECT.md and PROJECT.json against approved bytes, baseline and profile values. |
| 6 | Pinned tools | fresh-install.py compares each tracked workflow tool with its installed bytes from the pinned clone. |
| 7 | Missing and altered files | fresh-install.py removes and corrupts each workspace file and the baseline helper. Verification must reject each case without repairing it. |
| 8 | Baseline drift | fresh-install.py advances human main after planning and checks refusal before installation. upgrade-closeout.py changes working bytes without a commit. |
| 9 | Upgrade isolation | upgrade-closeout.py compares refs, HEAD, raw index and a dirty tree including staged, unstaged, untracked and ignored paths. |
| 10 | Local decisions | upgrade-closeout.py checks local rules, custom tools, aliases, settings, checkpoint and wiki through migration and repeat application. |
| 11 | Conflicting names | fresh-install.py keeps research-owned files with all four profile names, including unrelated JSON. |
| 12 | Lossless migration | upgrade-closeout.py checks review templates, original bytes, historical evidence, converted fields and refusal of snapshot drift. |
| 13 | Invocation paths | workspace-paths.py and private-tools.py exercise discovery, nested and explicit paths, ambiguity and no research-profile fallback. |
| 14 | Literature privacy | private-tools.py checks mapper configuration, sibling wiki and unchanged research including Git metadata. |
| 15 | Private scientific records | private-tools.py, private-benchmark.py and its scientific cycle fixture exercise inventory, provenance and approval evidence with research tree comparisons. |
| 16 | Benchmark and approval integrity | private-benchmark.py, research-review.py and verification.py exercise stale evidence, historical replay, exact receipts and changed inputs. |
| 17 | Independent instructions | standalone.py executes the README commands. fresh-install.py repeats them from a detached installed checkout. |
| 18 | Independent reproduction | fresh-install.py moves the disposable research clone away from its workspace, retires the management paths and regenerates a missing result before compiling with a clean environment. standalone.py compares managed and independent pixels. |
| 19 | Research inputs and external PDFs | build-coordination.py checks observed bibliography and peer inputs, external deliveries, absence of research PDFs and rollback. |
| 20 | Interrupted operations | fresh-install.py interrupts the private commit and retries. upgrade-closeout.py previews recovery from a partial replacement and checks idempotence. |
| 21 | Read-only plans | fresh-install.py asserts the directory is unwritable, uses the original plan for apply and verify and checks no sidecar appeared. |
| 22 | Authorized research handoff | session-lifecycle.py and local-review.sh exercise branch opening, resume, actual changes, generated fetch and fast-forward commands and cleanup in disposable repositories. |

## Running the suite

Use a committed checkout. Several fixtures clone HEAD. Run as an ordinary
user with Python assertions enabled, Git, jsonschema, the documented TeX
engines, latexmk, bibliography tools, Poppler and loopback access for the
link-map test. Run from the repository root with the same Python environment
available to shell scripts.

~~~sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
failed=0
for test in tests/*.py tests/*.sh; do
    echo "$test"
    case "$test" in
        *.py) python3 -B "$test" || failed=1 ;;
        *.sh) sh "$test" || failed=1 ;;
    esac
done
exit "$failed"
~~~

The removal check simulates retaining the research repository while retiring
the surrounding workspace. It does not delete user data or test an uninstall
command. The isolation checks use temporary paths and clean environments,
without an OS sandbox denying access to every other file. Snapshot comparisons
cover observable state at checkpoints, not transient writes between checks.
Scientific approval records in these fixtures are synthetic.


## Fixture and maintenance policy

- [The example provenance register](fixtures/provenance/PROVENANCE.json) and
  [its generator](fixtures/provenance/pipeline.py) support provenance and
  link-map tests. The provenance tool guide also references this register.
- [The scientific cycle](fixtures/scientific_cycle.py) is imported by the
  private benchmark test. Keep it with the suite.
- Run experimental faults and destructive independence checks only inside
  disposable fixtures. Never point these tests at a live research checkout
  or clear a real project's trial directory.
- Keep generated outputs, temporary clones, local plans, session notes and
  one-off audit reports outside this directory. Preserve reusable regression
  cases here. Update the feature map when adding or retiring a test.
- When reporting a run, distinguish synthetic approvals from real research
  decisions, and document which data, builds and review routes were exercised.
  The browser test needs loopback access. Report any blocked checks explicitly.
