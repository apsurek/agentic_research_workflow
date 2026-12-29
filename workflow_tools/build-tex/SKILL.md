---
name: build-tex
description: Inventory document versions and tracked build products during installation or upgrade. Compile registered TeX manuscripts, appendices, or slides in a research workspace and update their draft PDFs after validation.
---

For installation or upgrade, run `scripts/inventory_tex.py /path/to/research --accepted COMMIT` from this skill directory. Repeat `--pending REF` for relevant proposals. Review draft designations, ambiguous candidates, and the proposed cleanup with the researcher.

Run from the workspace containing research/ and tex-build/. Look up document roles in workspace PROJECT.md and target IDs in workspace PROJECT.json. For a new standalone document, register its ID and role in the Markdown profile and its source and final PDF paths in the JSON before building. Track authorized research sources and required inputs. Follow the project's PDF tracking policy.
Use --plan with a selection to inspect tex.portable version 1 without running
an engine or script. Use the configured driver and cwd. Check the expanded related selection
and registered output roots. Use the 480-pixel previews to locate changes. Inspect the PDFs at full resolution
for cross-references, bibliography and layout. Review scripts before execution,
including their commands and any absolute writes. Use a compilation-only
entry point with TEX_SOURCE, TEX_OUTPUT_DIR and TEX_TARGET. A temporary
checkout isolates ordinary relative writes but cannot confine untrusted code.
Require the PDF, log and recorder and keep empirical regeneration separate.
For an independence check, follow Standalone reproduction check in WORKFLOW.md.
Compare the documented research-only build against the managed build. Identify
missing instructions, required private data and untested regeneration explicitly.
See Build TeX drafts in WORKFLOW.md for the private profile contract.

Invoke the bundled script with one ID, several IDs, or --all. Example:

Use the skill directory recorded in workspace AGENTS.md in place of the default prefix below.

```sh
python3 workflow_tools/build-tex/scripts/build_tex.py manuscript online-appendix
```

Report the exit status and the printed paths. On status 1, give the researcher the intermediate PDF and warning for each affected target. On status 2, identify failed targets, logs and any published paths. Review subsequent fixes through another build. The script handles publication and leaves staging and committing to the research workflow.

Use --mode draft (default), work-in-progress or working-paper. For example,
`python3 workflow_tools/build-tex/scripts/build_tex.py --mode working-paper manuscript`.
Successful builds record a private report under validation/deliverables.
Report the path and unresolved issues. Publication here means local PDF creation.
External circulation requires the researcher's explicit decision.

### Inspect dependencies

Use --trace-only with target IDs or --all to inspect sources without compilation.
Normal builds request the TeX recorder. Each target prints a private JSON path
under provenance/dependencies. The deliverable report links the exact trace by
digest. For a later strict report pass --trace TARGET=DIGEST to verification.py
report for each TeX target. A changed PDF, input, register or upstream file
requires fresh verification.

Review the edges, nodes, recorded environment, build inputs and unresolved
findings. Follow literal inputs, imports and subfiles in their build context.
Check figures, appended PDFs, bibliography and code listings. Inspect observed-only
reads, especially custom macros. Review static-only references for conditions or
unused material. A recorder identifies files opened in one build configuration.
It cannot identify every possible branch or establish which claim a file supports.
Do not infer that a missing recorder, dynamic path or unknown origin is resolved.

A source-pdf designation in private inventory protects the original even if its hash changes. Check comparison_only in --plan. The runner retains the rebuilt copy privately and excludes it from published outputs. A source-only build writes traces without a deliverable report.
