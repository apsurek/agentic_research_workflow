---
name: check-baseline
description: Verify the canonical local research checkout at session start, resume, checkpoint, or handoff and adopt clean advances according to the project rule.
---

From the workspace root, use the canonical human checkout path recorded in workspace AGENTS.md. Execute the installed helper:

```sh
python3 workflow_tools/research_state.py "/path/to/human-project" --check AGENTS.md memory/checkpoint.md --accept-clean-advance
```

For an older installation, use the helper path recorded in its startup instructions. On an unchanged baseline, continue. When the helper records an advance, commit the refreshed memory checkpoint and fetch the verified main revision into the agent research clone. Use that base for new work. Preserve active branches and uncommitted agent edits. If changed human working files require confirmation, show the human the read-only Git status and ask which state to use. For a verification error, inspect the records and history as described in research/WORKFLOW.md. For inspection alone omit --accept-clean-advance. Hosted-only projects follow the remote procedure in WORKFLOW.md.
