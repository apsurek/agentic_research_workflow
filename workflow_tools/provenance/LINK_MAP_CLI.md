# Research link map CLI

Run commands in the writable research checkout. In a standard installation, set this shell variable once:

    tool=../workflow_tools/provenance/scripts/link_map.py
    python3 "$tool" help

Use `--repo DIR` to select another checkout. Put global options before the subcommand. Add `--mount ALIAS=DIR` once per external data directory; refer to its files as `ALIAS:relative/path`. The tool hashes external files in place. Type `assign --help`, `chain --help`, or `gui --help` after the script name for command syntax.

## Choose the document and files

- `--target` corresponds to **Manuscript target**. Use the document ID registered in the workspace profile ../PROJECT.json.
- `--label` corresponds to **Exhibit label**. Use the table or figure's TeX label.
- `--input` answers **Which file did this step read?**
- Repeat `--additional-input PATH` for **Additional files read by this step**. The evidence JSON must list these artifacts under `additional_inputs`, sorted by path, each with its path and SHA-256.
- `--output` answers **Which file did this step create?**

Choose one processing step per assignment. Both files must exist. Use repository-relative paths or mounted paths.

## Save a lead

    python3 "$tool" assign --target DOCUMENT --label LABEL --input INPUT --output OUTPUT

This is **I think this step used this file** (`--kind lead`, the default). It writes a candidate to EXHIBIT_LINKS.proposed.json. Leads remain unresolved. CLI examples with uppercase arguments require your project's own values.

## Attach evidence

For **I have a saved record of the run**, supply the JSON record produced by that operation:

    python3 "$tool" assign --target DOCUMENT --label LABEL --input INPUT --output OUTPUT --replace --kind receipt --receipt RECEIPT

For **A researcher confirms this step**, supply the actual confirmation:

    python3 "$tool" assign --target DOCUMENT --label LABEL --input INPUT --output OUTPUT --replace --kind researcher_confirmation --researcher "NAME" --operation "OPERATION" --confirmation "STATEMENT"

To reuse a **Saved researcher confirmation (JSON)**, pass `--kind researcher_confirmation --receipt FILE`.

Use `--replace` only to change an existing draft assignment for the same output. In the GUI this is **Replace existing draft link for this output**. An incorrect receipt, changed bytes, or a cycle blocks the corresponding check. Both interfaces share the same draft and confirmation records.

## Check the complete chain

    python3 "$tool" chain --target DOCUMENT --label LABEL --version VERSION

Use a version defined for the exhibit in the private register under the configured provenance directory (default ../memory/provenance/references/EXHIBIT_REFERENCES.json). Success prints the checked export_chain array and returns exit status 0. An unresolved step or checksum mismatch returns a nonzero status. Review the array before incorporating it into the register. **Download proposed register** in the GUI produces a full proposed JSON register containing this array. In an installation keep the candidate in private provenance/references and obtain separate digest-bound approval against canonical main.

## Explore interactively

    python3 "$tool" gui

Open **Help** for the GUI control guide. Use `gui --no-open` to print the local address without launching a browser. Keep that terminal open; Ctrl-C stops the server. For a registered processing graph, provenance.py trace exports the JSON used by **Explore an exported trace JSON**.

The browser editor listens only on 127.0.0.1 using a temporary port.
If local listening is denied, inspect stderr and use assign and chain
without a browser. The --no-open option still starts a listener.
Run python3 tests/link-map.py --mode cli for offline diagnostics and
python3 tests/link-map.py --mode browser for the local integration test
from the workflow source checkout. The default runs both.
