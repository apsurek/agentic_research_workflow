---
name: provenance
description: Register and trace empirical dependencies from raw inputs through research code and keyed estimates to exhibits. Generate stage-specific diagrams and check displayed numbers.
---

Keep PROVENANCE.json at the research repository root. Follow schema.json and the worked register in the workflow source at tests/fixtures/provenance/PROVENANCE.json. Register steps using stable IDs, exact code paths and anchors (function names or notebook cell IDs), and the invocation. For manual steps, describe the action and provide manual_evidence. Every root is a raw source. Record restricted paths relative to an external mount alias. Bind external versions with SHA-256 when available. Check the code before adding an edge; distinguish an in-memory result from its CSV snapshot. Keep claim and approval records separate from this dependency register.

Use Python 3.9+ with jsonschema supporting Draft 2020-12. Graphviz dot is needed for SVG. From the workspace root:

```sh
tool=workflow_tools/provenance/scripts/provenance.py
reg=research/PROVENANCE.json
python3 "$tool" validate "$reg"
python3 "$tool" validate "$reg" --values --mount data="$data"
python3 "$tool" trace "$reg" --id "$cell_id" --direction backward
python3 "$tool" trace "$reg" --code "$script_path" --direction forward
python3 "$tool" render "$reg" --from-processed --direction backward --svg processed-inputs.svg
python3 "$tool" render "$reg" --from-processed --direction forward --only-stage --svg processed-only.svg
```

Both trace and render accept --from-raw (acquire/import), --from-cleaned (clean), --from-processed (process), --from-combined (combine), --from-estimated (estimate/test), and --from-exhibit (produce exhibits). A stage selects all its nodes as starting points. Forward follows consumers; backward follows inputs and reverses diagram arrows. Add --only-stage to keep only the chosen stage and its internal edges. Use --id to restrict a trace to a single node or cell. JSON traces and DOT or SVG diagrams derive from the same edges.

An estimate family points to a CSV snapshot and declares its key columns, value column, units, sample and method. A mapped cell names the estimate, key values, scale, decimal places and a unique text locator with a named value group. Use below for threshold displays. Map table cells or plotted text labels to the actual exhibit file. For descriptive exhibits, connect the plotting step directly to its input data and use an empty cells array.

Validation checks schema and lineage. Add --values to check file availability, registered hashes, code anchors, unique result keys and the displayed values. An unmapped external alias reports unverified and returns nonzero. Re-execute trusted research code separately when reproduction is requested. Report which files, cells or plotted elements were compared and any remaining differences.

For an existing project, first run the pipeline inventory on its registered manuscript targets and data directories. Review both input registration and published-output tracing. Record exact unresolved read sites and prepared-input boundaries before selecting the next flow. See workflow_tools/pipeline/SKILL.md. Version 2 of PROVENANCE.json stores estimate definitions and exhibit cell mappings; it reads executable steps and artifact paths from the PROJECT.json pipeline register. Version 1 remains self-contained.
