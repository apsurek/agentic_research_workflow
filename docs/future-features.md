# Future features

## Pro edition for technical research projects

**Pro is a proposed expanded version of the workflow for more technical projects
and researchers.** It would require Docker. It is intended for teams that
need independent evidence of runtime activity, stricter control of processes
running agent-written code, or repeatable deployment across machines.

The current [Base edition](features.md) supports full scientific verification
with native execution. Installing Docker does not activate Pro. No Pro runner
or installation option ships in this release. Both editions would share the
same scientific standards and leave substantive decisions with the researcher.

### When Pro would help

Consider a script that is authorized to clean one survey and write one panel.
Base can check its registered dependencies, inspect source, compare environments
and verify the declared output. Pro would also limit the process to its approved
resources and independently record attempted access to an unrelated dataset.
The researcher would see the exception and the agent's investigation, with
the full private event history available on demand.

### Proposed development sequence

| Phase | Extension | Acceptance target |
|---|---|---|
| P1 | Explicit opt-in and capability checks | Verify Docker, supported host settings and monitoring prerequisites before execution. Stop a requested Pro run if a required safeguard is unavailable. |
| P2 | Reproducible execution images | Pin images by digest and record build inputs, package locks, platform and native libraries. Compare native and container outputs before transferring trust. |
| P3 | Operation-specific permissions | Generate a reviewable manifest of permitted code, datasets, explicit collections, executables, temporary storage and output destinations. |
| P4 | Restricted production execution | Mount inputs read-only, deny unrelated paths and network access by default, and apply restrictions to child processes. Keep acquisition separate. |
| P5 | Independent runtime observation | Record file reads, directory enumeration, writes, modifications, deletions, executable launches, child processes, native library loads, network attempts and denials. Detect event loss and unavailable observation. |
| P6 | Transactional output publication | Generate outputs in isolated production storage. Check the complete set, schemas, fingerprints and access evidence before activating a generation. Preserve prior results on failure or interruption. |
| P7 | Protected evidence | Store permission manifests, receipts and observations outside both agent and research-process write authority. Give the workflow read-only references and private summaries. |
| P8 | Reconciliation and independent acceptance | Compare declared, statically discovered, environment and observed dependencies. Test denied access, undeclared libraries, missing observations, failed runs, rollback, upgrades and removal on disposable projects. |

Docker would provide the execution environment. Independent observation,
evidence protection and transactional publication each require additional
implementation and testing. A container starting successfully proves none
of those properties by itself.

### Boundaries and researcher control

- The researcher authorizes production runs. A trusted runner outside the
  research process enforces policy. Keep the Docker control socket, private
  workflow state, approval records and unrelated resources outside the job.
- Only reviewed raw acquisitions may be promoted. Regenerate processed data
  from registered code. Never publish exploratory artifacts from test_space.
  Consider immutable generations with a current manifest and configurable
  retention for large datasets.
- Summarize routine environment and temporary events. Highlight unexpected
  inputs, attempted writes, missing observations and scientific choices.
  Access alone does not prove an input influenced a result. Preserve evidence
  of failed runs and protect sensitive paths and arguments.
- Report scientific approval, runtime observation, enforced isolation and
  independent reproduction separately. Never claim unavailable protections.
  A requested Pro run must stop on loss of required protections. Returning
  to native execution requires a separate, explicit researcher decision.
- Keep one canonical repository. Add or remove Pro without reinstalling Base
  or rewriting existing research. Preserve historical registrations, decisions
  and receipts with their original assurance levels. Recheck environments
  and affected results after changes. Keep Pro infrastructure outside research
  unless it is independently required to reproduce the science.
