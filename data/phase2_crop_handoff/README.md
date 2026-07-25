# Phase 2 validated crop-data handoff

This directory contains the validated, import-ready nine-crop handoff used by
Phase 3.

Included:

- relational CSV tables and the normalized JSON snapshot;
- the original seven-crop `rag_ready_chunks.jsonl` with 42 citation-ready chunks;
- validation report and workbook;
- the Phase 3 implementation handoff.

The repository loader verifies nine crops, 192 core structured records, 42
source-manifest records, 12 validation-issue records, and 42 legacy RAG chunks.
Jute and Sesame require separately validated vector evidence before the UI
offers them as selectable Neon-backed crops.

The original files under the handoff's `sources/` directory are deliberately
not copied here. Their manifest contains `link_only`, `team_internal`, and
`local_only` redistribution classifications. The source manifest, locations,
URLs, checksums, and citation metadata remain preserved without committing
restricted source files.

The source validator and its Node test suite were executed successfully in the
approved source directory. They are not copied because their bundle-integrity
test intentionally requires the restricted `sources/` originals.

Structured records are the sole numeric/calculation source. RAG chunks are
only for evidence-backed explanation and citation. Empty source values remain
null during ingestion.
