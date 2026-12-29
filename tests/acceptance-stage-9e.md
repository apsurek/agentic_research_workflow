# Stage 9E independent acceptance audit

**Hold final acceptance** of `5ee1ead59888800178d70d21fdb1e5ae24d52d7c`
(tree `5429666d045aa60d41dee8bc8cec8c1039313271`). The audit used a
separate clone of clean local canonical main. A fresh agent reviewed the
original independence specification, regression map and earlier findings.
The coordinator reproduced the two additional failures independently.
This report makes no production changes.

## H — High, exact recovery retry blocked after a second interruption

1. Use the disposable commit fixture in tests/install-recovery.py. Let the
   original private commit fail, advance workflow main and approve a replacement
   using the synthetic decision. Leave unrelated staged work intact.
2. For the first replacement apply only, have the fixture's audit hook raise
   on os.rename when the destination ends in /verification.json. This stops the
   replacement after the new checkpoint is written but before its private commit.
3. Compare the output of `git -C memory show :checkpoint.md` with the original
   plan's checkpoint content. Compare the working file with the replacement's
   checkpoint content. Both match byte-for-byte. No human edit intervened.
4. Remove the fault injection and retry exactly the approved replacement.
   Apply exits 1 with `Preserve staged private changes before recovery: checkpoint.md`.
   The retry preserves the tree but cannot complete. The index and working
   copy show AM for checkpoint.md.

The staging check in install.py lines 268–273 and 559 treats this legitimate
transition as conflict. This fails requirement 20. Require a retry to recognize
only independently authenticated prior and replacement states, complete the
private commit, verify, and write zero files on repeat. Preserve unrelated
staged work. A one-byte unapproved index or working change must still block
without writes. Do not reset, unstage or bypass the general conflict check.

## G — Medium, private checks omit superseded evidence

In the same commit fixture, set the previous fresh-4 archive's installation.json
to 0644 just before taking the prior snapshot. Planning, apply, verification
under 022 and 077 and repeat apply all succeeded. The mode remained 0644.
The enclosing memory directory was 0700. No unauthorized read was demonstrated.

In a separate run, widening the prior marker after planning did not prevent
the switch. After recovery, active installation.json at 0644 was rejected,
but the superseded copy at 0644 or with a second hard link passed. Changing
its bytes correctly blocked verification. See install.py lines 243–248,
505–522 and 587–592. Enforce private modes and link counts for historical
records at planning, preflight and verification and for the active prior
marker before switching. Test drift at each boundary and preserve originals.

## Independent retests

| Prior finding | Observed result |
|---|---|
| A | Renewed approval could not reuse stale 7. Rerunning produced 8. |
| B | Uninstalled private writes refused, including ignored-file checks. |
| C | Hidden tracked edits rejected, including skip-worktree. |
| D | Damaged directory repair receipts rejected. |
| E | Local and external PDF producer coverage enforced. |
| F | External intermediate and local result regenerated. Remapping to identical bytes rejected. |

The auditor and coordinator separately exercised F with external folders at
0500 and files at 0400 for verification. Clearing test_space left synthetic
scientific approval valid. The coordinator found identical status and no
changes to research, memory or external inputs and outputs across status
checks. Regeneration ran separately with researcher execution simulated.

## Suite and ICAB results

All 33 existing scripts passed, 0 failures and 0 skips. Python 3.11.14
and Git 2.39.5 were used. The link-map browser test ran separately with
loopback access. G and H are additional cases outside the [mapped suite](requirements.md).
Mixed umasks, protected .codex, ordinary retry, legacy recovery and detached
reproduction passed in the original fixtures.

| Disposable ICAB check | Fresh | Legacy upgrade copy |
|---|---:|---:|
| Installation writes | 53 | 52 |
| Verify / repeat writes | 0 / 0 | 0 / 0 |
| Manuscript previews matched | 33 | 35 |
| Appendix previews matched | 401 | 401 |
| First build vs stored manuscript | Page 7 differed | No changes |

Both installations verified schema 2 and archived reviewed plan bytes.
Fresh installation created a 0600 marker and no .codex directory. Both
installed toolsets passed the synthetic raw acquisition and external
production fixtures. Source designation protected the appendix while
retaining manuscript producer requirements. Missing benchmark evidence
blocked scientific verification as expected. No circulation was authorized.

Emptying the trial directory on each copy preserved the operation coverage
issues and all 870 page previews. Standalone builds from exported research
inputs matched private render previews at 480-pixel scale. Extracted text
matched the managed manuscript and retained source appendix. Both original
ICAB trees including Git metadata matched pre-test snapshots.

Scope excludes full-resolution identity, ICAB private data regeneration,
hosted review and live migration. The harness supplied standalone TeX commands.
Removal and regeneration were demonstrated on a detached synthetic fixture.
Retest both G and H independently after correction before final acceptance.
