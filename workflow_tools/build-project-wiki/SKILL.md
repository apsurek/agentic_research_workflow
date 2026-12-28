---
name: build-project-wiki
description: Build or refresh the project's sibling literature wiki and relevance CSV using the shared Literature Mapper registers.
---

From the workspace or a descendant, read the workspace PROJECT.json's literature settings and any canonical paths the researcher already supplied. Resolve the shared library root (the parent of literature_extracts) and the mapper source checkout, or use the installed mapper in its Python environment. When a canonical location is unknown, ask the researcher for the missing location. A trial copy alone does not establish the canonical location.

Use external directories or registered aliases such as `papers:.` for the shared library and mapper. The command saves these settings in workspace PROJECT.json. Outside the workspace supply --workspace PATH or --research CHECKOUT. Run this example from research/. Omit --mapper-checkout for an installed mapper. Use --configure for a setup-only request.

    python3 ../workflow_tools/literature/project_wiki.py --shared-root "/path/to/library" --mapper-checkout "/path/to/literature_mapper"

For subsequent builds and updates, run the command without location flags. Use the Python interpreter that has the mapper dependencies. The project wiki is the sibling wiki directory. The default relevance CSV is ../wiki/literature_relevance.csv; the mapper creates its header on first build and reuses its contents thereafter. Report the CSV and index locations, included-paper count and outside-stub count. A new header-only CSV is ready for project screening. Keep human relevance decisions intact. Missing shared registers require a separate Literature Mapper build.
