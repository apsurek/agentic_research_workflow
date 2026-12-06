---
name: pipeline
description: Adopt an existing research flow, inventory missing inputs and exhibit traces, and run or verify numbered empirical steps.
---

Run from the research repository, using the installed workspace copy of scripts/pipeline.py. Requires Python 3.9+ with jsonschema and a POSIX filesystem.

1. Start with discovery. In PROJECT.json, list flow_inventory.code_roots, input_roots and output_roots as repository-relative directories. Use alias:directory for externally mounted data roots and pass --mount alias=/absolute/path. TeX discovery starts at each tex.targets source. Use working_directories to record non-root working directories by script. Inventory only reads source files. Supply the parent of the intended report files with --out.

       python3 ../workflow_tools/pipeline/scripts/pipeline.py inventory --out audit

2. Review FLOW_COVERAGE.md and its JSON evidence. Walk each published exhibit backward to its rendering step, estimates, analysis inputs and original sources. Walk each source forward to its consuming scripts and exhibits. Inspect the actual code at every uncertain edge. Literal reads in Python, R and Stata and literal TeX includes are discovery evidence. Computed filenames, custom readers, macros and unsupported languages need manual inspection. Record unresolved paths and inputs outside the scan. The denominator covers discovered exhibits in the selected documents. A matched cell verifies that value only.
3. Add explicitly adopted operations to PIPELINE.json and set PROJECT.json pipeline to its repository-relative path. Follow schema.json. Number each entry point NNN_description within code/00_download_data, 10_process_raw, 20_combine_data, 30_estimate, or 40_exhibits. Use shared/ or tests/ within a managed directory for supporting code. Preserve unrelated legacy folders. Record one producer per generated file and the exact argument vector with one {script} token. Declare the working directory and any post-run validation commands. Steps with acquisition inputs can use a pinned source-release manifest as their root. Represent an existing external panel with role prepared. Register raw source versions by checksum when frozen.
4. Save full-precision estimates before rendering. In PROVENANCE.json version 2, estimates maps each ID to artifact, label, keys, column, units, sample and method. exhibits maps a generated artifact ID to its cell array in the provenance schema. An empty array records file-level lineage only. For version 1, specify raw or prepared roots in flow_inventory.source_roles keyed by provenance node ID. Use flow_inventory.exhibit_ids to map a TeX label or reported source:line to the exhibit node when multiple floats share a file. Register each inline numerical claim selected for verification explicitly.
5. Run inventory again with --values. Compare the input and output denominators and review gaps. Inventory returns status 1 for outstanding work across the complete inventory. A missing mount, unresolved expression, or unregistered legacy script stays visible. Keep analyst decisions and scan scope with the report. Value agreement can coexist with an upstream prepared boundary.
6. Validate and run the chosen target. plan shows the command in execution order. run rebuilds prerequisites, checks return codes and saves the last receipt per step under .pipeline-runs/ (or --receipts DIR). It restores prior declared outputs on an ordinary step failure. Use a separate workspace per concurrent research run. Only invoke reviewed, trusted project commands. External mounts refer to immutable inputs; configure the research scripts' own data locations as required.

       python3 ../workflow_tools/pipeline/scripts/pipeline.py validate
       python3 ../workflow_tools/pipeline/scripts/pipeline.py validate --target paper --values
       python3 ../workflow_tools/pipeline/scripts/pipeline.py plan --target paper
       python3 ../workflow_tools/pipeline/scripts/pipeline.py run --target paper
       python3 ../workflow_tools/pipeline/scripts/pipeline.py run --step make-table --only
       python3 ../workflow_tools/pipeline/scripts/pipeline.py verify --target paper

### User decisions on unverifiable items

Inventory checks values and returns status 1 whenever acceptance is blocked, including without --strict. Validation and receipt verification also enforce this gate. Running a producer or printing a plan does not grant flow acceptance. Inspect FLOW_COVERAGE.md for the finding, its current ID and any deterministic failures.

The researcher runs this command in their own interactive terminal, confirms the individual ID and supplies their reason:

    python3 ../workflow_tools/pipeline/scripts/pipeline.py approve --finding FULL_FINDING_ID --reviewer "Researcher name"

Use the same --repo, --out and --mount settings as the inventory. Record any extra files inspected for an opaque reader or macro in PROJECT.json flow_inventory.review_files before requesting the decision. These repository-relative or mount-relative paths bind the decision to those files. FLOW_APPROVALS.json is a human-maintained review ledger; review its Git diff like a manuscript approval. Agents must not populate it for real projects. The local ledger assumes trusted repository editors.

A scope decision binds the configured roots, targets and discovered filenames. Other decisions bind the unit, unresolved sites, upstream registered dependencies, relevant file contents, shared helpers and declared review files. A prior decision for different evidence never resolves the current finding. Scope and per-exhibit completeness need human review even when the registered values all match. An opaque reader, dynamic expression or unsupported TeX construct stays visible after approval. Wrong displayed values, broken locators and unresolved registration failures must be repaired.

The review unit is an exhibit, dataset, function, script, archive, document or the discovery scope. Inspect the underlying evidence in FLOW_COVERAGE.json or in the interactive prompt. Approve only when the complete stated limitation is acceptable. A previous line-level approval does not transfer to a grouped decision.

Review fingerprints distinguish a supported Python function and its referenced definitions, a literal TeX exhibit and its registered lineage, a prepared dataset, and conservative file evidence. The report and approval prompt name the evidence scope. Line numbers remain navigation aids for supported functions and exhibits. Function fingerprints cover the selected function body, including computations, and its statically identified same-module dependencies. Exhibit fingerprints cover the literal exhibit block, including its caption, included files, document setup and upstream evidence. Unresolved or unsupported source structures use conservative file evidence. Changed evidence components appear in the report when the ledger contains a previous fingerprint for that question. Prior line-oriented evidence is not carried over to a narrower fingerprint.
