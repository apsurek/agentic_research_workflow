---
name: manage-workspace
description: Install a fresh local research workspace or inspect and upgrade an existing installation. Compare pinned releases with actual files and preview local and upstream changes.
---

Run the inspector from the proposed workflow source. Use its committed release and the skill directory designated by the installed workspace startup instructions. For example:

```sh
python3 workflow_tools/manage-workspace/scripts/inspect_workspace.py /path/to/workspace --release main
```

The inspector reads the workspace AGENTS.md directory record and detects older installations under workflow-tools/ or the legacy hidden skills directory. Use --skills-dir for another legacy path or to resolve ambiguity. If the installed pin is absent or unavailable, report unknown provenance. Supply --installed only when independent evidence identifies the installed release. Compare both diffs and the full clean merge preview with the researcher. Treat project profiles, startup instructions and checkpoints as project records. Resolve ambiguous mappings and obtain approval of the plan before any changes. This command only inspects. On a later apply, recheck the input revisions and file contents against the preview.

## Upgrade and migration approval

Run from the proposed canonical checkout. Verify permissions and the accepted human baseline first. Set workspace and human to absolute local paths. Set draft to a new file in a private temporary directory outside the workspace and all repositories. Add --legacy to inspection and planning only after identifying a genuine older installation with research-side profiles. A private schema 1 profile triggers conversion automatically. Include each pending ref with --pending REF. For mixed instructions review the extraction and resolve ambiguous files with --classify AGENTS.md=research or --classify AGENTS.md=local (also WORKFLOW.md). Research means leave the file inactive. Local means import its content privately. Neither choice edits the original.

    tool=workflow_tools/manage-workspace/scripts/upgrade.py
    python3 "$tool" plan "$workspace" "$draft" --human "$human" --release main

Show the exact rendered UPGRADE.template.md, required MIGRATION.template.md, inventory, diffs and plan SHA-256 together in chat. Explain decisions, unresolved conflicts and affected paths. Wait for explicit researcher approval covering the upgrade and any required migration. Never infer approval from a stored hash. The agent carries the reviewed digest forward. Replan after any change.

    python3 "$tool" apply "$workspace" "$draft" --sha256 "$approved_hash"
    python3 "$tool" verify "$workspace" "$draft" --sha256 "$approved_hash"

Closeout is part of both commands. Verify the private profile, accepted baseline, project roles, pending drafts and research state. Do not open a research branch or request a research merge for management work.

After interruption, retain the original digest and draft or use memory/plans/upgrades/<sha256>/upgrade.json. Run the read-only command below. Show the rendered RECOVERY.template.md and remaining diff in chat. Obtain separate recovery approval before repeating apply and verify. Stop on unexpected drift. Review restoration from the private snapshot separately if resume is unsafe.

    python3 "$tool" recovery "$workspace" "$draft" --sha256 "$approved_hash"

## Fresh local installation

Use the pinned local main release. Set workspace and human to absolute local paths and choices to a private JSON file outside the repositories. Inspect effective permissions, existing files and source revisions. Prepare private choices with review (local or both), timezone and fields.human_owner. Infer supported values and ask only about unresolved installation fields. Optional inputs map aliases to read-only directories. Defer research onboarding and block work that needs missing settings.

1. Run the plan command below. It renders INSTALLATION.template.md from the release and prints a private draft path and SHA-256. An optional explicit draft path after the workspace must be new and outside the workspace. After planning the file can be made read-only. Set draft to the printed path and approved_hash to the digest approved in chat.
2. Show the completed Markdown plan, relevant diffs, conflicts and digest in chat. Wait for explicit researcher approval of that exact proposal. Never infer approval from a hash. Keep the reviewed digest for the commands below. Any change requires a new review.
3. Only after approval, apply the draft and verify the archived copy. The agent handles the files and digest. No researcher terminal steps are needed.

```sh
installer=workflow_tools/manage-workspace/scripts/install.py
python3 "$installer" plan "$workspace" --human "$human" --choices "$choices"
# Stop for chat approval. Use the printed draft path and approved digest.
python3 "$installer" apply "$workspace" "$draft" --sha256 "$approved_hash"
python3 "$installer" verify "$workspace" --sha256 "$approved_hash"
```

The fresh-4 installer commits installation.md, installation.json and verification.json under memory/plans/installations/<sha256>/ with the private checkpoint. Preserve the draft until archival succeeds. Retry with the same approved bytes. Use the original release for interrupted fresh-2 plans. No research handoff is required.

For upgrade, migration and recovery proposals, fill only the named fields in the corresponding pinned UPGRADE.template.md, MIGRATION.template.md or RECOVERY.template.md. Present the completed template and exact diff in chat and obtain approval before execution.

For TeX installations include registration_scope in the choices, e.g. {"manuscript":["tab:allocation"],"online":[]}. Use the actual exhibit acceptance scope agreed with the researcher. During legacy adoption, a blocked reference starts the exhibit registration procedure in WORKFLOW.md. Surface the identified code and exhibits for review, preserve the failed status, and replan after private exhibit approval against the accepted revision. For nonempty scope, prepare the independent memory repository on checkpoints and commit its private approval evidence before planning. Follow the provenance skill.

## Replace an interrupted installation plan

Use the new canonical installer only for a fast-forward of workflow main
during an incomplete fresh-3 or fresh-4 installation. Keep .codex/ untouched.
Do not request elevation. Use the same reviewed choices and checkout paths.
Read old_hash from the prior approval and compare with .workflow-install.
Choose a new, unused external replacement path. If the original JSON was
not archived, append --previous-plan "$draft" to the plan command.

    installer=workflow_tools/manage-workspace/scripts/install.py
    python3 "$installer" plan "$workspace" "$replacement" --human "$human" --choices "$choices" --supersede "$old_hash"

Stop and show the complete replacement proposal, private diffs, previous and
new pins and the new SHA-256. Wait for explicit chat approval of the replacement
and that digest. Never reuse the earlier approval or infer approval from a file.
Only then carry the new approved digest as replacement_hash.

    python3 "$installer" apply "$workspace" "$replacement" --sha256 "$replacement_hash"
    python3 "$installer" verify "$workspace" --sha256 "$replacement_hash"

Retain all prior plans and receipts. If the same replacement is interrupted,
retry its exact bytes after checking drift. Preserve conflicts for review.
Use upgrade for a completed installation. Never reset a repository, discard
staged work or delete a marker to force a retry.
