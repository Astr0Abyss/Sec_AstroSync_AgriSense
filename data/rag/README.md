# RAG Data Directory

```text
data/rag/
├── raw/       # ignored source PDFs/pages
├── curated/   # reviewed extracted text/structured tables
└── source-manifest.json
```

Copy `source-manifest.example.json` to `source-manifest.json` and replace placeholder URLs.

Do not commit raw PDFs unless redistribution is permitted. Commit ingestion code, metadata, hashes, and safe curated content.
