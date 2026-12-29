---
name: pipeline
description: Adopt an existing research flow, inventory missing inputs and exhibit traces, and run or verify numbered empirical steps.
---

Run from the research repository, using the installed workspace copy of scripts/pipeline.py. Requires Python 3.9+ with jsonschema and a POSIX filesystem.

1. Start with discovery. In workspace-root ../PROJECT.json, list flow_inventory.code_roots, input_roots and output_roots as repository-relative directories. Use alias:directory for externally mounted data roots and pass --mount alias=/absolute/path. TeX discovery starts at each tex.targets source. Use working_directories to record non-root working directories by script. Inventory only reads source files. Reports default to memory/inventory/audit. Overrides must stay inside the configured inventory area. Run receipts go in memory/validation/runs.

       python3 ../workflow_tools/pipeline/scripts/pipeline.py inventory

2. Review FLOW_COVERAGE.md and its JSON evidence. Walk each published exhibit backward to its rendering step, estimates, analysis inputs and original sources. Walk each source forward to its consuming scripts and exhibits. Inspect the actual code at every uncertain edge. Literal reads in Python, R and Stata and literal TeX includes are discovery evidence. Computed filenames, custom readers, macros and unsupported languages need manual inspection. Record unresolved paths and inputs outside the scan. The denominator covers discovered exhibits in the selected documents. A matched cell verifies that value only.
3. Add explicitly adopted operations to PIPELINE.json and set PROJECT.json pipeline to its path relative to memory/inventory. Follow schema.json. Number each entry point NNN_description within code/00_download_data, 10_process_raw, 20_combine_data, 30_estimate, or 40_exhibits. Use shared/ or tests/ within a managed directory for supporting code. Preserve unrelated legacy folders. Record one producer per generated file and the exact argument vector with one {script} token. Declare the working directory and any post-run validation commands. Steps with acquisition inputs can use a pinned source-release manifest as their root. Represent an existing external panel with role prepared. Register raw source versions by checksum when frozen.
4. Save full-precision estimates before rendering. In PROVENANCE.json version 2, estimates maps each ID to artifact, label, keys, column, units, sample and method. exhibits maps a generated artifact ID to its cell array in the provenance schema. An empty array records file-level lineage only. For version 1, specify raw or prepared roots in flow_inventory.source_roles keyed by provenance node ID. Use flow_inventory.exhibit_ids to map a TeX label or reported source:line to the exhibit node when multiple floats share a file. Register each inline numerical claim selected for verification explicitly.
5. Run inventory again with --values. Compare the input and output denominators and review gaps. Inventory returns status 1 for outstanding work across the complete inventory. A missing mount, unresolved expression, or unregistered legacy script stays visible. Keep analyst decisions and scan scope with the report. Value agreement can coexist with an upstream prepared boundary.
6. Validate and run the chosen target. plan shows the command in execution order. run rebuilds prerequisites, checks return codes and saves the last receipt per step under the configured private validation runs directory (or --receipts DIR within private validation). It restores prior declared outputs on an ordinary step failure. Use a separate workspace per concurrent research run. Only invoke reviewed, trusted project commands. Input mounts are read-only. Only a researcher may run steps producing external
   processed datasets, using --researcher-production outside the agent sandbox.
   Keep output mounts read-only for the agent. Pass the registered --mount paths
   and configure scripts to use those same paths. See Production evidence in WORKFLOW.md.

       python3 ../workflow_tools/pipeline/scripts/pipeline.py validate
       python3 ../workflow_tools/pipeline/scripts/pipeline.py validate --target paper --values
       python3 ../workflow_tools/pipeline/scripts/pipeline.py plan --target paper
       python3 ../workflow_tools/pipeline/scripts/pipeline.py run --target paper
       python3 ../workflow_tools/pipeline/scripts/pipeline.py run --step make-table --only
       python3 ../workflow_tools/pipeline/scripts/pipeline.py verify --target paper

### Unit approval and output trust

Run inventory and inspect the candidate interfaces in APPROVAL_UNITS.proposed.json in the report directory. Reconcile them against the code, save APPROVAL_UNITS.json in the private validation directory, and commit it. PROJECT.json can set approval_units to another relative filename. Reconcile newly discovered definitions when code changes. The proposal never overwrites the adopted register.

A unit has direct inputs (artifact IDs), imports (module names), calls (authored function IDs), objects (formal argument to source), and outputs (unique names). Name an authored definition as its path relative to memory/inventory followed by :: and the function name. The <entry> unit covers executable file-level logic and its invocation. Rendering entry points are exhibit generators. Python and R/R Markdown definitions are extracted without executing the research code. Other entry-point languages use the source file as one implementation unit.

For an object argument, use the output name of the function that created it, for example code/20_combine_data/010_panel.py::build_panel/return. Bind external data to its registered artifact ID. Write literal: followed by JSON for a known constant, or use a list of sources for multiple call sites. A question mark is an unresolved binding and blocks trust in the affected chain. Confirm every binding and imported module when reviewing the driver's interface. External packages are approved by exact module name. Register project-owned helpers as code dependencies.

The report lists each unit's approval ID and the blockers for each output. A researcher can approve a function while its dataset or an object producer is pending. Approving a function hashes its own definition. A changed upstream dataset or helper invalidates downstream trust while preserving the consumer's logic approval. The driver's approval includes its own invocation and its declared wiring. Old evidence-scope approvals cannot certify these new units.

    python3 ../workflow_tools/pipeline/scripts/pipeline.py approve --finding FULL_ID --reviewer "Researcher name"

Supply the same --repo, --out and --mount arguments used for inventory. The researcher confirms interactively and records a reason. Keep FLOW_APPROVALS.json under memory/validation/approvals and APPROVAL_UNITS.json under memory/validation. Physical outputs also require a successful run whose current input/output checksums and graph signature match. A run made before unit registration must be repeated. The checker propagates trust along declared edges; scan diagnostics and missing or incorrect registrations need reconciliation. An in-memory return has producer lineage; the checker does not persist or hash individual Python or R object instances.

The approval record stores the logic identity and the reviewed direct interface separately. If argument wiring changes, the report retains the logic approval and requests confirmation of the new interface. Changing the contents of an upstream dataset or function leaves the consumer's interface approval valid.

Inventory reports the whole project's acceptance. Scoped validate and verify check the requested outputs and their dependency chains. Unrelated pending unit approvals do not block those outputs. Unresolved discovery errors can still prevent scoped verification.

In same-file Python calls, an inline comparison, slice or simple comprehension over caller-local values belongs to the authored caller. The reserved binding caller:expression requires an observed expression at that call site. The report lists the caller, callee, argument, expression, source line and available local assignments. Reuse the callee's existing logic approval and the approvals of its imports. Review a changed comparison or field selection in the caller. Each invocation inherits its caller's dependencies; a generic return shared by several such callers uses conservative combined trust.

## Operation inventory

Run `python3 ../workflow_tools/operations.py scan` from research before and after
registration. Keep the register at memory/inventory/operations/register.json
under the configured inventory directory. Use the following structure.

```json
{
  "version": 2,
  "outputs": ["tables/model.tex"],
  "final_outputs": ["tables/model.tex"],
  "units": {
    "fit": {"code/fit.py": ["import:math", "binding:RATE", "definition:estimate", "statement"]},
    "settings": {"spec.json": ["file"]}
  },
  "other": {"README.md": "Project documentation"},
  "operations": {
    "estimate": {
      "description": "Estimate the main regression family",
      "components": {
        "implementation": ["fit"],
        "configuration": ["settings"],
        "input": ["data:panel.csv"]
      },
      "outputs": ["tables/model.tex"],
      "depends_on": []
    }
  }
}
```

Migrate v1 operation registers explicitly. Keep the prior register in memory Git.
Scan before creating the replacement, map paths to stable unit IDs and select
every reported fragment exactly once. All roles except input reference unit IDs.
Reuse an ID across consumers. Group related imports, settings, definitions and
calls in a single unit or assign a shared setting its own ID. A standalone
Python import declaration gets automatic declaration approval only. Package
versions, execution and scientific results remain separate review questions.

Python and R use top-level statement boundaries (R requires Rscript). Nested
functions belong to their enclosing definition. Notebook selectors use unique
code cell IDs and hash decoded UTF-8 cell source. R Markdown and Quarto use
fenced chunks. Review ordinal selectors after insertion or reordering. For
other formats use a standalone file or explicit lines such as `# unit: clean`
to start each block. Include intervening text, comments and whitespace.
Keep exact file hashes alongside fragment hashes and logical unit digests.
Review moves separately from modified content. Resolve parser errors before
snapshotting. Never infer scientific approval from an unchanged hash.

Inventory outputs independently. Declare final deliverables in final_outputs.
Every operation must produce a final output or feed one through depends_on.
Use research-relative paths or registered aliases. Declare each generated
input's producer in depends_on. Check actual usage against the declared graph.
Keep independent operation IDs stable. The legacy other field preserves explanations but cannot clear an unresolved role. Include unsupported code in configured code_roots.
Review unclassified files, private pipeline entries, output_roots and external
locations for omissions. Discovery cannot infer all dynamically generated or
external outputs or establish that a declared dependency list is truthful.

Run the same command with snapshot to save a complete inventory to snapshot.json.
Review and commit the register and snapshot in memory before replacing the baseline.
Use check to compare against that snapshot. A nonzero exit indicates drift,
incomplete coverage or an error. Snapshotting grants no approval. Never invent
operations to clear a coverage gap.

## Research review of logical operations

Run from the workspace root using the installed tools directory. The example
uses the default validation directory. Substitute the configured location.

```sh
review=workflow_tools/research_review.py
mkdir -p memory/validation/reviews
python3 "$review" template --operation estimate > memory/validation/reviews/estimate.json
```

Repeat --operation for a group. As the agent, inspect the code, data provenance,
design and actual output evidence. Fill every item in the private template.
Explain purpose, implementation and wiring, scientific rationale, checks with
observed results, and limitations including unperformed checks. Distinguish
test evidence from replication. Use precise source and output references.
Never paste raw datasets, secrets or unpublished result dumps into notes.

```sh
python3 "$review" prepare --operation estimate --notes estimate.json
python3 "$review" show "$digest"
```

Use the printed full SHA-256 as digest. Present every item including upstream
operations, shared helpers, automatic declarations, hashes, evidence, remaining
gaps and approval meaning. The human decision covers every listed decision item.
For a different scope prepare a new review. Do not solicit approval if the
evidence does not warrant it.

* Terminal review uses `python3 "$review" cli "$digest" --reviewer "$name"`.
  The researcher reads the packet and types the decision in the terminal.
* Chat review requires the same complete presentation in chat. Ask for exactly
  `APPROVE <full SHA-256>` or `REJECT <full SHA-256>`. Only after that reply,
  transcribe it verbatim with the actual reviewer and conversation/message
  reference. Use `python3 "$review" chat "$digest" --reviewer "$name" --reference "$ref" --reply "$reply"`.
  This records an attestation. The tool cannot authenticate chat authorship.
  A general instruction to proceed or approval of a software stage does not qualify.

Review SHA-256 identifies the JSON packet in validation/reviews. Decisions
are stored under validation/approvals/operations, one receipt per packet with
per-item hashes and flags. Commit both in private memory. To revisit a decision,
document the revision in the assessment and present a fresh packet. Never edit
a receipt. A stale packet must be regenerated. Use the legacy finding procedure
separately where required until propagation is implemented.

## Propagate review decisions

From the workspace root run `python3 workflow_tools/verification.py status`.
A nonzero status indicates missing evidence or unresolved verification.
Read operations for reasons and final_review for affected final outputs.
Register externally versioned data as input aliases. Register dependency
implementations or version evidence as dependency units used by the run.
Inspect how the environment loads the declared dependency before rerunning.

Declare every registered scientific PDF in both outputs and final_outputs with exactly
one producer. For an external destination use its alias and relative path,
for example delivery:paper.pdf. Missing coverage blocks project verification.
Keep scoped reviews and provisional builds available.

A step receipt must match the pipeline, profile, operation and exact units of
that step and its prerequisites. After reapproval, rerun affected steps and
consumers before relying on results. Older receipts without execution_sha256
require a fresh execution. Preserve earlier reviews. If a result changes,
present the new evidence for review before requesting scientific approval.

For changed dependency-only units first run `python3 workflow_tools/verification.py retest`
within authorized execution scope. This executes registered pipeline commands
and replaces outputs. Use matching operation and pipeline step IDs, scripts,
inputs, prerequisites and generated files. It rebuilds affected consumers
and prerequisites, retaining comparisons in validation/comparisons. Automatic
renewal requires complete coverage and successful byte-identical evidence
for the entire comparison. If execution is unavailable, fails, or differs,
report why and keep verification pending. An ordinary status check never
executes the project. Do not infer package identity from a declaration alone.

For a table, figure or other file use
`python3 workflow_tools/verification.py report --mode work-in-progress --output results/plot.pdf`.
Repeat --output for a group. Use draft, work-in-progress or working-paper
for provisional reports. Use fully-verified to request a strict check that fails
on unresolved evidence. Present the report and remaining issues in the handoff.

## Classify files and clean generated artifacts

Run `python3 workflow_tools/file_roles.py report` from the installed workspace.
Use the configured tools directory. The private inventory/classifications
report groups unresolved files by exact content and lists references, retirement
candidates and cleanup paths. Inspect file contents, producing code, document
inclusions, source notes and Git history. Present each ambiguous file or
identical group with the evidence, proposed role, confidence and consequences.
Ask the researcher to verify or improve it. Do not assume silence means consent.

For a research-owned PDF that provides source material, such as participant
instructions, inspect its origin and show the researcher its path and SHA-256.
After explicit confirmation use the following command from the workspace root.
Use the hash that was reviewed. Replace the example values and tool directory.

~~~sh
python3 workflow_tools/file_roles.py source-pdf --path materials/instructions.pdf \
  --sha256 "$reviewed_hash" --investigation "Original instructions supplied to participants" \
  --reviewer "$researcher" --reference "$decision_reference"
~~~

This records the source in private inventory/file-roles.json. Commit the
reviewed change in memory. Preserve source PDFs and list them as inputs to
operations that consume them. Resolve conflicting generated output entries
before designation. Review changed bytes again. To reverse an approved
designation remove its entry after explicit review and restore applicable
producer registrations. Never use this role to bypass scientific review.

After confirmation, record the research-relative path in the private
inventory/file-roles.json mapping. Each value needs the report sha256, role,
investigation, reviewer and reference to the explicit decision. A changed hash
requires fresh investigation. Allowed decisions are source-pdf, documentation, bibliography,
manuscript, presentation, presentation-asset, input, output, code and
retirement-candidate. Register inputs with their consumers and outputs with
their producers. Keep active code and registered evidence under their checks.

For authorized cleanup on a session branch run
`python3 workflow_tools/file_roles.py cleanup` after checking the report.
Review the staged diff. The tool adds exact TeX byproduct paths and a .DS_Store
rule when found, and removes tracked copies from the index only. Keep these
changes in the research review. Preserve the existing local bytes and commit
history. Never perform this during read-only installation or baseline inspection.

## Numerical claim audit

The installed TeX build saves a private candidate inventory for each target.
Read numerical_claims in the deliverable report. To repeat a scan from the
workspace root with the recorded trace digest, run the following.

    python3 workflow_tools/numerical_claims.py scan --target manuscript --trace "$digest"

Inspect the returned private JSON file. Candidate IDs bind target, path, exact
source line bytes, repeated-line occurrence and numerical position within the
line. A line move alone preserves the ID. An edited line requires fresh mapping.
The agent registers evidence in validation/claims/numerical.json under the
configured validation directory. Example structure, with placeholders:

    {
      "version": 1,
      "targets": {
        "manuscript": {
          "<candidate ID>": {
            "units": "percent",
            "formula": "effect / mean * 100",
            "operands": {
              "effect": {"path":"results.csv","sha256":"<digest>","key":{"model":"A"},"column":"estimate"},
              "mean": {"path":"results.csv","sha256":"<digest>","key":{"model":"A"},"column":"control_mean"}
            }
          },
          "<another candidate ID>": {"nonclaim":"Table layout parameter"}
        }
      }
    }

Use research-relative paths or registered external aliases and exact string keys
unique across the CSV. Use a single operand name for a direct check. Arithmetic
allows addition, subtraction, multiplication, division, unary minus and numeric
constants. Supply the result in displayed units. Use percent for a percent sign.
Strict thresholds compare the unrounded number. Integers require exact agreement.
Decimals use round-half-even at the displayed precision. Review other formatting
conventions manually. Never change a formula just to make a discrepancy disappear.

Run check in place of scan to require complete candidate reconciliation. Inspect
unresolved, blocked, stale and discrepant entries, and retain the mapping and
audit history in private memory. Rebuild after source changes. A changed input
hash requires tracing and remapping. Related operations provide leads for
investigation and do not by themselves establish scientific provenance.

Follow WORKFLOW.md Rule 7 and Interpretation review for every traced source.
Run interpretations.py with --claim before raising any dispute, read prior
arguments in full and preserve the researcher's own written reasoning in
private memory. Report uncovered sources and stale or blocked claims separately.

Only the human researcher judges scientific sufficiency, attests to the
authenticity of their argument and grants final scientific approval. The
agent investigates evidence, checks calculations, presents objections and
alternatives, preserves decisions verbatim and flags changed evidence.
An agent finding of supported records an evidence check only. Never infer
researcher approval from that finding, a build or a software-stage approval.

For publication use verification.py report --mode fully-verified as documented
in WORKFLOW.md under Publication readiness. Operation status alone cannot
clear a deliverable. Include every selected output and its applicable TeX trace.
Check receipts, benchmark scope, numerical evidence and interpretations before
requesting the researcher's exact scientific decision. Never infer circulation rights.

Use the report diagnostics and table_review_items as described in WORKFLOW.md.
Group checks by table, present each table once, and distinguish outstanding
agent investigations from questions requiring researcher judgment. Compare
with --previous OLD_AUDIT_SHA and show changed values before renewed review.

Follow Prose review in WORKFLOW.md. Inspect the prose worklist and correct
ambiguous sentence boundaries with exact quotes. Present linked table changes
and component exceptions under the affected statement. Distinguish these
investigations from questions that need human scientific judgment.

Private inventory, adoption, approvals and receipts require an installed workspace.
Only disposable training examples may set WORKFLOW_EXAMPLE_ROOT to the exact
absolute resolved example checkout for a single command. This permits private
records inside that example. Never set it for a research project.
