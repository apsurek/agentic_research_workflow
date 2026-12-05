---
name: manage-workspace
description: Inspect a research workspace before upgrading it. Compare pinned releases with actual files and preview local and upstream changes.
---

Run the inspector from the proposed workflow source. Use its committed release and the skill directory designated by the installed workspace startup instructions. For example:

```sh
python3 workflow_tools/manage-workspace/scripts/inspect_workspace.py /path/to/workspace --release main
```

The inspector reads the workspace AGENTS.md directory record and detects older installations under workflow-tools/ or the legacy hidden skills directory. Use --skills-dir for another legacy path or to resolve ambiguity. If the installed pin is absent or unavailable, report unknown provenance. Supply --installed only when independent evidence identifies the installed release. Compare both diffs and the full clean merge preview with the researcher. Treat project profiles, startup instructions and checkpoints as project records. Resolve ambiguous mappings and obtain approval of the plan before any changes. This command only inspects. On a later apply, recheck the input revisions and file contents against the preview.

For release-managed files, open a dedicated session branch and run the following from the proposed workflow source. Keep the plan outside the workspace. Review the printed diff and the plan, including removals and merged contents. Record the approved plan hash before applying.

```sh
python3 workflow_tools/manage-workspace/scripts/upgrade.py plan "$workspace" "$plan" --release main
python3 workflow_tools/manage-workspace/scripts/upgrade.py apply "$workspace" "$plan" --sha256 "$approved_hash"
python3 workflow_tools/manage-workspace/scripts/upgrade.py verify "$workspace" "$plan" --sha256 "$approved_hash"
```

Apply checks the reviewed branch, revision, startup and profile records, and every managed file before writing. A retry accepts files already matching the approved result. Replan after unexpected drift. After verifying managed files, use the proposed workflow checkout for project-record closeout. Supply the verified human research checkout and any pending research refs (`--pending REF`, repeatable). Review the inventory and exact startup/profile diff before recording its separate approval hash.

```sh
closeout=workflow_tools/manage-workspace/scripts/closeout.py
python3 "$closeout" plan "$workspace" "$closeout_plan" --human "$human" --upgrade-plan "$plan" --upgrade-sha256 "$approved_hash"
python3 "$closeout" apply "$workspace" "$closeout_plan" --sha256 "$approved_closeout_hash"
python3 "$closeout" verify "$workspace" "$closeout_plan" --sha256 "$approved_closeout_hash"
```

Verify before committing the research changes. Complete the private checkpoint and use the review method in PROJECT.md. Report inventory cleanup candidates separately. If a project answer or custom command requires manual reconciliation, preserve the decision and regenerate both plans against the revised records. For baseline drift, run the workspace baseline procedure and replan if a guarded record changed.
