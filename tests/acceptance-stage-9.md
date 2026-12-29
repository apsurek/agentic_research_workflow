# Stage 9 independent acceptance audit

**Hold acceptance** of `081038c9e767e6eae01988f13688ee8cecef0df9`.
The local main revision was confirmed before testing. A fresh auditor received
the original specification and decision criteria without earlier conclusions.
The auditor used disposable fixtures and reported A–D. The coordinating run
independently reproduced A and B, found E and ran the integrations below.
No production change or release is part of this report.

## Findings and required regression cases

### A. High — a new approval can reuse a stale execution

In the two-step fixture in tests/verification.py, after the version 2 rerun,
set version.txt to 3. Prepare and synthetically approve the table group again
without running the steps. Request a fully verified result.txt and supply the
exact new synthetic science decision. The report returned verified=true with
no blockers for 7. Executing clean and table produced 8. Circulation remained
unauthorized. No real approval was issued.

At workflow_tools/verification.py lines 55–76 and 206–226 renewed approval
removes the pending dependency change while the receipt checks only part of
the execution context. See workflow_tools/pipeline/scripts/pipeline.py lines
233–261. Bind execution evidence to the reviewed pipeline and effective
component hashes. Require a current run even after reapproval. Test a changed
helper, dependency and configuration, including an identical-output rerun.

### B. High — private inventory can be written inside research

Create a disposable ordinary Git checkout named research without an installed
workspace. Give it an unrelated PROJECT.json containing {"project":"unrelated"}.
Run workflow_tools/pipeline/scripts/pipeline.py inventory --repo CHECKOUT.
It exits 1 after creating audit/FLOW_COVERAGE.json and audit/FLOW_COVERAGE.md
inside the checkout. See workflow_tools/workspace.py lines 243–261 and
workflow_tools/scientific_records.py lines 40–58. Require an installed
workspace by default. Keep example behavior explicit. Verify zero writes on
refusal, including ignored files, and check related adoption commands.

### C. High — a prepared checkout can differ from accepted main

In the prepared case of tests/fresh-install.py, set the Git assume-unchanged
flag on README.txt and change its contents before planning. Git status appears
clean. Apply and verify both reported the baseline unchanged. The installer
checks status and derives its reference fingerprint from the prepared clone
(workflow_tools/manage-workspace/scripts/install.py lines 169–171 and 226).
Compare tracked bytes, modes and index independently against accepted main,
or refuse uncertifiable states. Test hidden tracked edits and legitimate
ignored extras separately.

### D. Medium — directory repair can bypass receipt verification

After migration in tests/upgrade-closeout.py remove the empty test_space
directory in the fixture. Plan and apply a same-release upgrade. Replace the
new archived verification.json with unexpected text. Verify still succeeds.
The current-directory shortcut in workflow_tools/manage-workspace/scripts/upgrade.py
lines 261–268 returns before archive checks at lines 269–319. Persist the
planned repair requirement and reject altered or missing evidence after
repair. Keep genuinely unchanged upgrades idempotent.

### E. High — project coverage can omit a registered manuscript

Register paper.tex and paper.pdf in the two-step verification fixture before
operation review. Leave the PDF out of the operation register. With a placeholder
PDF present and again with the PDF absent, verification status returned
verified=true and no coverage issues. This concerns operation coverage.
It does not show publication approval for that PDF.

workflow_tools/file_roles.py lines 46–53 labels the PDF a deliverable.
workflow_tools/operations.py lines 138–143 and 165–176 require the output role
but omit registered deliverables from the required set. Reconcile registered
target paths including external aliases with final outputs and producers.
Require missing and duplicate producers to block project-wide acceptance while
preserving scoped operation review and provisional builds.

## Results against the original requirements

Numbers refer to the [22 regression requirements](requirements.md). All 30
existing scripts passed, including the loopback link-map test. No scripts were
skipped. Passing the existing tests did not resolve the additional findings.

| Requirements | Audit assessment |
|---|---|
| 1–6 | Passed for ordinary fresh installs, including conflicting names and Git state. See C for baseline identity. |
| 7 | Fresh missing and altered file checks passed. Upgrade receipt integrity failed in D. |
| 8 | Failed for prepared checkout drift in C. Ordinary drift checks passed. |
| 9–12 | Passed tested migration, preservation, history and retry cases. |
| 13–15 | Supported invocation and literature tests passed. Default fallback and private record isolation failed in B. |
| 16 | Failed for stale execution in A. Benchmark checks passed. E separately violates complete producer coverage. |
| 17–19 | Passed on synthetic reproduction and external delivery. Existing-project documentation and data limits below. |
| 20 | Interrupted installation and upgrade recovery passed. Directory repair verification failed in D. |
| 21–22 | Read-only plans and local handoffs passed. Hosted review was untested. |

A disposable synthetic project retained a pending branch through a same-release
upgrade. After removing the temporary management tree and release clone, the
retained research checkout regenerated its numerical input and matched the
managed PDF text. The research snapshot including Git metadata was restored.
This exercised manual removal, not an automated uninstall command.

A fresh local installation and legacy upgrade copy both verified schema 2.
Repeat application wrote zero files in each. Both archived the exact plans.
Standalone and managed output matched on all 434 fresh and 436 upgrade page
previews and all extracted texts. Both live trees including Git metadata were
unchanged. One fresh manuscript page differed from the prior stored PDF.
The comparison used 480-pixel previews and prepared research inputs. It did
not test full-resolution identity or regenerate private empirical data.
The standalone TeX commands were supplied by the test harness. No hosted
review or live project migration was performed.

Reopen acceptance only after the five regression cases pass on a corrected
pin, followed by the full suite, both integration scenarios and independent
retesting. This audit records failures without changing the code under review.
