# RAG Data Directory

```text
data/rag/
├── raw/       # ignored source PDFs/pages
├── curated/   # reviewed extracted text/structured tables
└── source-manifest.json
```

Copy `source-manifest.example.json` to `source-manifest.json` and replace placeholder URLs.

Do not commit raw PDFs unless redistribution is permitted. Commit ingestion code, metadata, hashes, and safe curated content.

`soil-evidence-supported-crops.jsonl` is a vector-only incremental delta for
the seven crops already supported by the deterministic Tier 0 runtime. It must
not be parsed for soil scoring or calculations. Validate it without database
writes:

```powershell
python -m agrisense_api.rag.cli ingest-vectors `
  --chunks-file data/rag/soil-evidence-supported-crops.jsonl `
  --source-manifest data/rag/soil-evidence-source-manifest.csv `
  --dry-run
```

Omit `--dry-run` only with approved development `DATABASE_URL` and
`OPENAI_API_KEY` environment variables. The command never writes structured
crop, cost, yield, calendar, or finance tables.
