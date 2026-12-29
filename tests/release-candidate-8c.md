# Stage 8C release candidate validation

**Result on 2026-12-29** — Passed the local release checks. Independent
acceptance remains pending. This report is separate from the tested revision.

| Pin | Value |
|---|---|
| Commit | `20e58cf4b3ff862906dd061f0363e02787adb690` |
| Git tree | `c87a8b351d9cb3960adf5666268aed9b46fa8390` |
| Environment | macOS arm64, Python 3.11.14, Git 2.39.5, local Git review |
| Regression suite | 30 scripts passed, 0 failed, 0 skipped |

## Regression evidence

Use a clean checkout of the commit above and the [suite instructions and 22
requirements](requirements.md). The validation run used four workers for 29
scripts and ran link-map.py separately with loopback access. The suite passed
the following checks, including expected refusals.

- Fresh installation and upgrade recovered after an interrupted private
  commit and a partial replacement respectively. Read-only plans, baseline
  drift, private file corruption and index-only changes were exercised.
- The synthetic scientific cycle matched two numerical candidates and required
  a researcher decision. Synthetic scientific approval did not grant circulation.
  Identical reruns renewed dependency evidence. Changed data reopened final
  PDF and figure review. Earlier decisions remained available.
- Local session recovery, review fetch, fast-forward and branch cleanup passed.
  Coordinated TeX builds exercised reciprocal references, bibliography,
  nonconvergence and rollback after a failed destination replacement.

## Additional disposable scenarios

These checks were run separately from the 30 scripts. They require independent
temporary copies. Do not remove an active workspace or private history.

1. **Self-hosting.** Use separate candidate clones for the workflow source
   and the research main. Test a fresh install and a second workspace initially
   installed from `281d53f`. The upgrade changed seven managed files. Both
   paths verified, repeated application wrote zero files, the canonical clone
   stayed unchanged and the installed tools passed standalone reproduction.
2. **Pending work and removal.** Install around a new Git repository containing
   the standalone example. Open an installed session, commit a synthetic
   README change, build to an external destination, close the checkpoint and
   obtain the handoff. Reapplying the current release with the pending ref
   preserved the checkout. Move the clone out, remove the temporary management
   tree and release copy, remove the generated mean, then run the research
   README regeneration and build commands. Extracted PDF text matched and
   the research snapshot including Git metadata returned to its prior state.
3. **Existing research project.** Test a fresh local install from accepted
   main and a legacy upgrade on a copy retaining pending work. Both verified
   schema 2, archived the exact plans and receipts, and wrote zero files on
   repeat application. Neither live tree changed. Export tracked research
   inputs without management files or previous target PDFs. Compile with
   latexmk in a clean environment and compare against the installed runner.
   All 434 fresh and 436 upgrade page previews and all four extracted texts
   matched. Neither build granted scientific approval.

## Open evidence and limits

One fresh manuscript page differed from the previously stored PDF in both
build paths. Reconcile that project-specific difference before relying on the
stored edition. Previews were compared at 480 pixels on the long edge.
This run did not establish full-resolution visual identity, repeat the
project's private empirical analysis, test hosted review or exercise an
automated uninstaller. The removal exercise used disposable copies only.
No release was published. Stage 9 should independently assess acceptance.
