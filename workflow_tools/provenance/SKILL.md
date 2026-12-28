---
name: provenance
description: Register and trace empirical dependencies from raw inputs through research code and keyed estimates to exhibits. Generate stage-specific diagrams and check displayed numbers.
---

Keep PROVENANCE.json in the configured private provenance directory. Follow schema.json and the worked register in the workflow source at tests/fixtures/provenance/PROVENANCE.json. Register steps using stable IDs, exact code paths and anchors (function names or notebook cell IDs), and the invocation. For manual steps, describe the action and provide manual_evidence. Every root is a raw source. Record restricted paths relative to an external mount alias. Bind external versions with SHA-256 when available. Check the code before adding an edge; distinguish an in-memory result from its CSV snapshot. Keep claim and approval records separate from this dependency register.

Use Python 3.9+ with jsonschema supporting Draft 2020-12. Graphviz dot is needed for SVG. From the workspace root:

```sh
tool=workflow_tools/provenance/scripts/provenance.py
reg=memory/provenance/PROVENANCE.json
python3 "$tool" validate "$reg"
python3 "$tool" validate "$reg" --values --mount data="$data"
python3 "$tool" trace "$reg" --id "$cell_id" --direction backward
python3 "$tool" trace "$reg" --code "$script_path" --direction forward
python3 "$tool" render "$reg" --from-processed --direction backward --svg memory/provenance/processed-inputs.svg
python3 "$tool" render "$reg" --from-processed --direction forward --only-stage --svg memory/provenance/processed-only.svg
```

Both trace and render accept --from-raw (acquire/import), --from-cleaned (clean), --from-processed (process), --from-combined (combine), --from-estimated (estimate/test), and --from-exhibit (produce exhibits). A stage selects all its nodes as starting points. Forward follows consumers; backward follows inputs and reverses diagram arrows. Add --only-stage to keep only the chosen stage and its internal edges. Use --id to restrict a trace to a single node or cell. JSON traces and DOT or SVG diagrams derive from the same edges.

An estimate family points to a CSV snapshot and declares its key columns, value column, units, sample and method. A mapped cell names the estimate, key values, scale, decimal places and a unique text locator with a named value group. Use below for threshold displays. Map table cells or plotted text labels to the actual exhibit file. For descriptive exhibits, connect the plotting step directly to its input data and use an empty cells array.

Validation checks schema and lineage. Add --values to check file availability, registered hashes, code anchors, unique result keys and the displayed values. An unmapped external alias reports unverified and returns nonzero. Re-execute trusted research code separately when reproduction is requested. Report which files, cells or plotted elements were compared and any remaining differences.

For an existing project, first run the pipeline inventory on its registered manuscript targets and data directories. Review both input registration and published-output tracing. Record exact unresolved read sites and prepared-input boundaries before selecting the next flow. See workflow_tools/pipeline/SKILL.md. Version 2 of PROVENANCE.json stores estimate definitions and exhibit cell mappings; it reads executable steps and artifact paths from the PROJECT.json pipeline register. Version 1 remains self-contained.

### Accepted exhibit references

Use benchmark.py before a reproduction run and again with the candidate full-precision CSV after the run. The canonical repository is the human checkout designated by the workspace baseline. Both CSVs must expose the registered keys, fields and selector columns. An empty selector selects the whole file. Numeric fields use explicit absolute tolerances. Preserve the resolution output with the run and confirm the accepted commit is still current before closeout.

From an installed workspace use the configured tools directory and input aliases.

    tool=workflow_tools/provenance/scripts/benchmark.py
    python3 "$tool" --workspace "$PWD" --canonical "$human" --target manuscript --label tab:allocation --inspect

Inspection reports only identity and SHA-256 hashes of the accepted document
and its literal TeX includes. Review actual rendered inclusion and investigate
dynamic, conditional or ambiguous TeX manually. Keep the candidate register at
memory/provenance/references/EXHIBIT_REFERENCES.json under the configured
provenance directory. A private: path resolves under references/evidence,
confirmation: under export_confirmations. Other aliases use registered mounts.
Before installation use the release script with --private-root pointing at
the prepared memory/provenance directory and --document specifying the
research-relative TeX entry instead of --workspace. Supply any --mount
alias=/path then. Keep private files outside research.

Repeat with --prepare in place of --inspect. Present the full packet, including
the edition (draft, work-in-progress, working-paper or published), source
identity, producing revision, evidence, comparison rules, unresolved scientific
questions and exact digest. After an explicit researcher reply of APPROVE
followed by a space and the full digest, use --approve "$reply" --reviewer
"$name" --message "$message_reference". Never infer consent. Commit the
packet and evidence in memory. Approval identifies a historical comparison
only. It grants no scientific verification, release or circulation permission.

Omit action flags for current resolution. Add --candidate /path/to/refit.csv
for numerical comparison. Use --history DIGEST to replay a previous decision
against its archived Git revision, even after the active register changes.
Preserve all evidence, including external versions. A new main revision or
changed evidence needs fresh approval. Prior decisions remain under
references/accepted. Legacy standalone examples retain marker checking.
Example entry under the target and label keys:

    {
      "source": "tables/allocation.tex",
      "active_reference": "correction-v2",
      "versions": {
        "correction-v2": {
          "edition": "published",
          "producer_commit": "<full research Git commit>",
          "input_manifest": {"path": "manifests/allocation.json", "sha256": "<digest>"},
          "estimates": {"path": "data:accepted/allocation.csv", "sha256": "<digest>"},
          "selector": {"model": "allocation"},
          "keys": ["programme", "specification", "term"],
          "fields": {"estimate": 1e-8, "se": 1e-8, "p": 1e-8}
        }
      }
    }

Pin a manifest identifying the actual input versions. The resolver verifies manifest bytes. Verify the underlying datasets against that manifest through the pipeline. For legacy or non-CSV products propose an auditable keyed comparison export and obtain acceptance before using it. Never let a candidate replace its own comparator. Review display changes with the exhibit's registered formatting and cell mappings.

Every active reference also requires an export_chain array in reverse production order. Each link has input and output records with path and sha256, plus evidence of the form {"kind":"receipt","record":{"path":"...","sha256":"..."}}. Start with the exact included source bytes, pass through the registered estimates artifact, and end at the input manifest. Include each intermediate rendering or promotion. A receipt is a JSON record naming the same input and output, the operation, and the recorded command array. Preserve recorded evidence; never invent a historical command or receipt. A reviewed manifest can identify multiple input datasets.

At the first unsupported link, present the known downstream file and candidate upstream exports and ask the researcher which export and operation supplied it. A researcher-confirmed link uses kind researcher_confirmation and a pinned JSON record with the exact endpoints, operation, researcher and their actual confirmation. Preserve this attribution during review. Record an answer that only identifies a candidate as a lead; finish resolving its artifact identity before proposing registration. Matching output values are insufficient evidence. Existing entries without a chain require reconciliation on the next check.

### Assign and explore export links

From the writable trial research checkout, launch the local browser editor with Python and the project's normal provenance dependencies. Use the same mount aliases as the research pipeline.

    python3 ../workflow_tools/provenance/scripts/link_map.py --repo . --mount data=/path/to/holdings gui

Choose a manuscript target and exhibit label. Browse to the input and its output, then save a candidate, attach a production receipt, or record the researcher's actual confirmation. A lead stays unresolved. Explore the incoming and outgoing dependencies of a selected step or file. The explorer can also open JSON exported by provenance.py trace, including backward traces. Closing the server with Ctrl-C ends the local session.

The CLI writes the identical review draft:

    python3 ../workflow_tools/provenance/scripts/link_map.py --repo . assign --target manuscript --label tab:allocation --input results/estimates.csv --output tables/allocation.tex
    python3 ../workflow_tools/provenance/scripts/link_map.py --repo . assign --target manuscript --label tab:allocation --input results/estimates.csv --output tables/allocation.tex --replace --kind receipt --receipt receipts/allocation.json

Review proposals/EXHIBIT_LINKS.proposed.json and export_confirmations/ in the private provenance directory. Once the intended reference version and endpoints are defined in the checkout register, use the chain command to emit its evidence-checked export_chain array for the registration review:

    python3 ../workflow_tools/provenance/scripts/link_map.py --repo . chain --target manuscript --label tab:allocation --version corrected

The browser also offers Download proposed register for an existing reference version after checking the chain. Review that candidate before integrating it.

Use --mount before the subcommand for every external alias. Publication remains subject to accepted-main benchmark verification.

For a teaching repository, put its example-specific instructions in LINK_MAP_WALKTHROUGH.txt at the checkout root. The Help dialog shows the example section only when this file contains text. Ordinary installations use the general Help.

Run link_map.py help for the full CLI guide. An example checkout can append a command walkthrough using LINK_MAP_CLI_WALKTHROUGH.md. The release README includes a standalone practice repository generator.
