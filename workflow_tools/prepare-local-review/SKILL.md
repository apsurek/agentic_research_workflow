---
name: prepare-local-review
description: Prepare the local Git fetch, diff, and human fast-forward handoff for a completed or partially completed research task.
---

Use for local review from the workspace root or a descendant. From another directory invoke the installed script by absolute path with --workspace PATH. Check the local baseline, inspect and commit the intended changes, and record the task checks and open issues. Supply the canonical human checkout from workspace AGENTS.md. For a branch containing earlier pending work, pass the commit immediately preceding the current task as --task-base. Run:

Use the skill directory recorded in workspace AGENTS.md in place of the default prefix below.

```sh
python3 workflow_tools/prepare-local-review/scripts/handoff.py "/path/to/human-project"
```

Return the request and commands along with the checks actually run. If the named human review branch has incompatible history, use --review-name with a fresh review/ name. Keep the source branch available. The printed acceptance commands are for the human. If local inspection precedes GitHub approval, return only the review commands and follow the hosted handoff procedure.
