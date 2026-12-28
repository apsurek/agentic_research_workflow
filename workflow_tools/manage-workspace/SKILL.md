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

Use the pinned local main release. Inspect effective permissions, existing files and source revisions. Prepare private choices with review (local or both), timezone and fields.human_owner. Infer supported values and ask only about unresolved installation fields. Optional inputs map aliases to read-only directories. Defer research onboarding and block work that needs missing settings.

1. Run the plan command below. It renders INSTALLATION.template.md from the release and prints a private draft path and SHA-256. An optional explicit draft path after the workspace supports external read-only storage.
2. Show the completed Markdown plan, relevant diffs, conflicts and digest in chat. Wait for explicit researcher approval of that exact proposal. Never infer approval from a hash. Keep the reviewed digest for the commands below. Any change requires a new review.
3. Only after approval, apply the draft and verify the archived copy. The agent handles the files and digest. No researcher terminal steps are needed.

```sh
installer=workflow_tools/manage-workspace/scripts/install.py
python3 "$installer" plan "$workspace" --human "$human" --choices "$choices"
# Stop for chat approval. Use the printed draft path and approved digest.
python3 "$installer" apply "$workspace" "$draft" --sha256 "$approved_hash"
python3 "$installer" verify "$workspace" --sha256 "$approved_hash"
```

The fresh-3 installer commits installation.md, installation.json and verification.json under memory/plans/installations/<sha256>/ with the private checkpoint. Preserve the draft until archival succeeds. Retry with the same approved bytes. Use the original release for interrupted fresh-2 plans. No research handoff is required.

For upgrade, migration and recovery proposals, fill only the named fields in the corresponding pinned UPGRADE.template.md, MIGRATION.template.md or RECOVERY.template.md. Present the completed template and exact diff in chat and obtain approval before execution.

For TeX installations include registration_scope in the choices, e.g. {"manuscript":["tab:allocation"],"online":[]}. Use the actual exhibit acceptance scope agreed with the researcher. During legacy adoption, a blocked reference starts the exhibit registration procedure in WORKFLOW.md. Surface the identified code and exhibits for review, preserve the failed status, and replan after acceptance on main.
