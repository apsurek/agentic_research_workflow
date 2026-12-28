---
name: build-tex
description: Inventory document versions and tracked build products during installation or upgrade. Compile registered TeX manuscripts, appendices, or slides in a research workspace and update their draft PDFs after validation.
---

For installation or upgrade, run `scripts/inventory_tex.py /path/to/research --accepted COMMIT` from this skill directory. Repeat `--pending REF` for relevant proposals. Review draft designations, ambiguous candidates, and the proposed cleanup with the researcher.

Run from the workspace containing research/ and tex-build/. Look up document roles in workspace PROJECT.md and target IDs in workspace PROJECT.json. For a new standalone document, register its ID and role in the Markdown profile and its source and final PDF paths in the JSON before building. Track the source, required project inputs, and successfully published PDF in the research session branch.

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
