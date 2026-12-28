---
name: manage-workspace
description: Install a fresh local research workspace or inspect and upgrade an existing installation. Compare pinned releases with actual files and preview local and upstream changes.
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

## Fresh local installation

Start in the workflow source checkout with the accepted release on its local main. Give the installer the existing ordinary workspace directory and the canonical human checkout. Verify sandbox access separately. Prepare the choices JSON outside the workspace using the confirmed project answers. Use `review` (`local` or `both`), an IANA `timezone`, and a `fields` object keyed by the placeholders in PROJECT.template.md. Supply values and their evidence from the project or interview. The installer fills the revision, base and local review defaults. It lists unresolved field names if further answers are needed.

Use `targets` with the same ID/source/PDF mapping as workflow_tools/PROJECT.v2.template.json. Set it to an empty object when the project has no TeX targets. Existing registrations are retained. Put document roles in the profile. Optional `inputs` maps approved aliases to absolute read-only paths in the private startup instructions. For an existing custom profile, review the default combined text or pass an integrated Markdown file with `--profile FILE`; the same placeholder substitutions apply.

```sh
installer=workflow_tools/manage-workspace/scripts/install.py
python3 "$installer" plan "$workspace" "$plan" --human "$human" --choices "$choices"
python3 "$installer" apply "$workspace" "$plan" --sha256 "$approved_hash"
python3 "$installer" verify "$workspace" "$plan" --sha256 "$approved_hash"
```

Keep the new plan outside the workspace and canonical checkouts. Inspect the baseline, excluded uncommitted human edits, draft inventory, repository creations and full diff before recording the approved hash. If the researcher commits additional work first, regenerate the plan. The fresh-2 plan contains private paths. Store it privately. The human can place it in a read-only directory before apply and verify. Both operations read only the plan and require no write access to its directory. The workspace-local `.workflow-install` receipt identifies the approved installation for retries. Verify from the workspace as installed, before subsequent research commits or human acceptance. Report the verified research baseline and pinned release. The installer commits only the private memory checkpoint. No research handoff is required. Use the same plan and digest for retry. Reconcile unexpected drift before proceeding.

For TeX installations include registration_scope in the choices, e.g. {"manuscript":["tab:allocation"],"online":[]}. Use the actual exhibit acceptance scope agreed with the researcher. During legacy adoption, a blocked reference starts the exhibit registration procedure in WORKFLOW.md. Surface the identified code and exhibits for review, preserve the failed status, and replan after acceptance on main.
