---
name: check-baseline
description: Verify the canonical local research checkout at session start, resume, checkpoint, or handoff and adopt clean advances according to the project rule.
---

From the workspace root, use the canonical human checkout path recorded in workspace AGENTS.md. Execute the installed helper:

```sh
python3 workflow_tools/research_state.py "/path/to/human-project" --check AGENTS.md memory/checkpoint.md --accept-clean-advance
```

For an older installation, use the helper path recorded in its startup instructions. On an unchanged baseline, continue. When the helper records an advance, commit the refreshed memory checkpoint and fetch the verified main revision into the agent research clone. Use that base for new work. Preserve active branches and uncommitted agent edits. If changed human working files require confirmation, show the human the read-only Git status and ask which state to use. For a verification error, inspect the records and history as described in workspace WORKFLOW.md. For inspection alone omit --accept-clean-advance. Hosted-only projects follow the remote procedure in WORKFLOW.md.

For local sessions run the bundled `scripts/session.py` with Python 3.9+ from the workspace root. For nested invocations use the installed script path. Outside the workspace pass --workspace PATH after the subcommand. The baseline helper also accepts --workspace PATH in place of --check AGENTS.md memory/checkpoint.md. Use the project timezone, the verified human checkout, and a fresh session name. Reuse the exact opening command to recover from memory/runtime/session-opening.json. If legacy intent exists inside the research Git directory, preserve it and reconcile using the original release. Supply known branch dependencies with repeated `--depends-on session/NAME`.

```sh
session=workflow_tools/check-baseline/scripts/session.py
python3 "$session" open "$name" --human "$human" --timezone "$zone" --objective "$scope" --criterion "$check"
python3 "$session" resume --human "$human"
python3 "$session" checkpoint step --human "$human" --notes "$notes"
python3 "$session" checkpoint end --human "$human" --notes "$notes"
python3 "$session" cleanup --human "$human"
```

Supply checkpoint notes using the fields in WORKFLOW.md. On resume, verify the baseline and read the displayed checkpoint for the current branch. Record the result, checks and next action after each substantive step. For the final step run only the end command. After closure, use the project's existing review handoff. At opening or cleanup, supply historical local request-pull files with repeated `--handoff FILE` and outstanding external dependencies with `--keep session/NAME`. Review the printed dispositions. To delete a listed branch, repeat cleanup with the same evidence and protections and `--delete session/NAME=FULL_HEAD`. The command checks eligibility again and deletes only the matching tip in the agent checkout.
