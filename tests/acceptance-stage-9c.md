# Stage 9C independent acceptance audit

**Hold final acceptance** of `23b5125c3c2818702c3a63ed030688bf1ae22c99`.
Local canonical main was clean at that revision before and after testing.
The only change in this review is this report. A fresh auditor received the
original independence specification, the regression map and the previous
findings. The coordinator separately ran the suite, both ICAB scenarios and
a second reproduction of finding F.

## Prior findings

All five [original findings](acceptance-stage-9.md) passed independent retesting.

| Finding | Observed result |
|---|---|
| A | Reapproval could not validate stale execution. The rerun produced 8. |
| B | Uninstalled inventory, approval and run attempts failed without changing checkout paths, modes or bytes. |
| C | Hidden tracked bytes and executable mode changes were refused, including skip-worktree edits. The suite also covered assume-unchanged and preserved ignored extras. |
| D | Same-release repair verification refused an altered receipt and a missing receipt. A genuine no-op remained idempotent. |
| E | Both placeholder and absent registered PDFs lacked a producer and blocked project acceptance after scoped approval and a current run. |

## F. High — external processed datasets break the production chain

Section 11 requires external dataset outputs alongside research-local publication
inputs. The approved acquisition design assigns production execution to the
researcher and keeps the agent read-only. A researcher can run scripts separately,
but the private pipeline cannot represent this producer and consumer together
in an executable plan. Treating the processed file as a new raw input would
lose its upstream lineage.

Reproduce in a disposable copy of the two-step fixture in verification.py,
before any synthetic approval.

1. Keep raw input data:input.txt and local result.txt. Create an external
   processed directory separate from data and the workspace. Move mid.txt
   there. Point both scripts at the moved file.
2. Set PROJECT.json external.processed to that directory with access input.
   Set the generated mid artifact's mount to processed. Use processed:mid.txt
   in the register's output list, clean outputs and table input. Keep the
   dependency on clean and the final output result.txt.
3. Run operations.py scan and verification.py status from the workspace.
   Both refuse with `Read-only input: processed`. Operations checks write
   access even when recording a producer (operations.py, line 135).
4. Run pipeline.py plan --repo RESEARCH --target paper --mount data=RAW
   --mount processed=PROCESSED with absolute paths. Repeat with access output.
   Both plans exit 1 with `clean: invalid or duplicate producer for mid`.
   The pipeline rejects every mounted generated artifact before execution
   (workflow_tools/pipeline/scripts/pipeline.py, line 116). The independent
   auditor reproduced this with an output alias named delivery.

For acceptance, demonstrate researcher execution from registered repository
code, exactly one producer for the external intermediate, a local publication
input and read-only agent verification of both steps. Bind receipts to code,
dependencies, inputs and outputs. Check drift, missing or duplicate producers,
and refusal of agent writes and derived promotion. Exercise the chain on a
disposable fixture, rerun the suite and ICAB scenarios and independently
retest F. Keep the raw-only promotion and sandbox restrictions.

## Regression and integration results

All 32 scripts passed, zero failures and zero skips. The coordinator ran
31 with four workers and link-map.py separately with loopback permission.
All [22 mapped checks](requirements.md) passed as exercised. The external
delivery test under 19 covers PDFs. It does not exercise F.

| ICAB disposable scenario | Fresh | Legacy upgrade copy |
|---|---:|---:|
| Installed files written | 53 | 52 |
| Verify / repeat application writes | 0 / 0 | 0 / 0 |
| Manuscript previews matched | 33 | 35 |
| Appendix previews matched | 401 | 401 |
| Changed pages against prior manuscript | 7 only | None |

Both archived the reviewed plans and verified schema 2. Synthetic raw promotion,
version retention and refusal checks passed. Both PDFs initially needed producers.
A synthetic source designation preserved the appendix bytes and left the
manuscript producer requirement intact. Missing benchmark evidence blocked
verification. Neither run granted scientific approval or circulation.

Standalone TeX used exported research inputs with management files and prior
PDFs removed. Build commands came from the harness. Recorded inputs did not
reference the original workspace or workflow checkout. All 870 page previews
matched managed renders at 480-pixel scale. Extracted text matched the managed
manuscript and retained source appendix respectively. Full-resolution identity,
private empirical regeneration, live migration and hosted review were untested.
The removal fixture exercised a detached checkout with retired management paths.
Both live ICAB trees including Git metadata matched their pre-test snapshots.
