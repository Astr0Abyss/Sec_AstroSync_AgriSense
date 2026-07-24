# AgriSense crop-data handoff

This folder contains a source-traceable seven-crop dataset for the RAG and financial-calculator workstream.

- Use `normalized_crop_data.json` for Pydantic ingestion.
- Use `rag_ready_chunks.jsonl` for embedding/chunk ingestion.
- Use `source_manifest.csv` to resolve citations.
- Read `validation_report.md` before treating any default as production-ready.
- Null means unknown/missing. Never replace null with an LLM-generated agricultural number.
- RAG chunks are explanatory only and must never be parsed as calculator inputs.
- Use `financial_projections.csv` for inspectable default revenue, profit, ROI, and break-even outputs.
- All seven supported crops have complete structured cost, yield, and price inputs with compatible units.
- Profit, ROI, and break-even may run only when cost is `BDT_per_acre`, yield is `kg_per_acre`, and price is `BDT_per_kg`; missing or incompatible inputs block calculation.
- Projection inputs are cross-checked against the structured cost, yield, and price records.
- Current package status: **DATA HANDOFF READY**.
