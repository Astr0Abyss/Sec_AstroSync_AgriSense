# RAG Pipeline and Data Plan

## Tier 0 corpus strategy

Use a small, curated corpus rather than hundreds of documents.

Initial supported crops:

1. Boro rice
2. Aman rice
3. Maize
4. Mustard
5. Potato
6. Tomato

The final set may be adjusted only when source coverage is insufficient.

## Preferred source organizations

- Bangladesh Agricultural Research Council (BARC)
- Bangladesh Agricultural Research Institute (BARI)
- Department of Agricultural Extension (DAE)
- FAO as a secondary cross-check

## Pipeline

```mermaid
flowchart LR
    PDF[Official/public PDFs or pages] --> EX[Text extraction]
    EX --> CL[Cleanup + section detection]
    CL --> CH[Section-aware chunks]
    CH --> MD[Metadata validation]
    MD --> EM[OpenAI embeddings\n1536 dimensions]
    EM --> PG[(Neon pgvector)]
    Q[Agent retrieval query] --> F[Metadata filters]
    F --> VS[Vector similarity]
    VS --> RR[Optional lightweight rerank]
    RR --> CTX[Top cited evidence]
```

## Extraction

- Prefer PyMuPDF for text PDFs.
- Use pypdf as fallback.
- Do not run OCR by default.
- For scanned or badly extracted pages, manually curate the relevant Tier 0 sections or run targeted OCR only where necessary.
- Preserve page numbers whenever extraction permits.

## Chunking

Default:

- approximately 850 tokens
- approximately 120-token overlap
- never cross major crop/topic headings unnecessarily
- keep tables or fertilizer schedules as coherent structured chunks where possible

## Required metadata

```json
{
  "source_id": "barc-frg-2024",
  "title": "Fertilizer Recommendation Guide 2024",
  "organization": "BARC",
  "source_url": "...",
  "publication_year": 2024,
  "language": "en",
  "page_number": 123,
  "section_title": "...",
  "crop": "maize",
  "topic": "fertilizer",
  "season": "rabi",
  "soil_type": "loam",
  "unit_system": "kg_per_hectare",
  "license_note": "verify before redistribution"
}
```

## Retrieval

1. Construct a structured retrieval request from farm profile and current task.
2. Apply hard metadata filters when safe.
3. Embed the query with the same model/dimensions as ingestion.
4. Retrieve top 12 candidates using cosine distance.
5. Remove duplicates and low-quality chunks.
6. Select top 5 final chunks.
7. Return content plus complete source metadata.

The Tier 0 workflow uses explicit bounded overrides around this default:
six candidates for initial location/season/soil/water suitability and eight
crop-filtered candidates after the farmer selects a crop. Before explanation,
duplicate chunk IDs are removed and each supplied content excerpt is capped at
600 characters.

## Query examples

- `mustard rabi loam fertilizer split application Bangladesh`
- `boro rice irrigation schedule clay soil Bangladesh`
- `maize sowing window rabi Bangladesh temperature rainfall`

## Grounding contract

The generation model receives:

- normalized farmer profile
- live weather values
- deterministic outputs
- retrieved evidence list

It must:

- use only supplied evidence for agronomic claims
- attach supplied evidence chunk IDs to claims
- state uncertainty when evidence conflicts or is missing
- never invent a dosage, date, yield, or price

## Evaluation

Create at least 20 questions across the six crops:

- fertilizer amount/timing
- sowing window
- soil compatibility
- water need
- crop duration
- common risk/checkpoint
- expected yield reference

Measure:

- source relevance
- page correctness
- crop/topic filter correctness
- grounded-answer support
- unsupported-answer refusal

## Data governance

- Do not commit copyrighted PDFs unless redistribution is permitted.
- Commit a source manifest, hashes, extraction scripts, and safe curated excerpts when allowed.
- The README must label live data, sourced defaults, and mock/demo data.
