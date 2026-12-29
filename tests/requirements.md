# Research independence regression coverage

The numbers follow section 13 of the repository independence plan. Each row
names the script under tests/ and the observation that must hold. A mapping
identifies coverage. Record pass, failure or skip against the revision tested
in the release report.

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
