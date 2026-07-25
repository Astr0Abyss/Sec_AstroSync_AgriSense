# Tier 0 Scope and Acceptance Criteria

Tier 0 is complete only when one farmer can finish the entire flow without developer intervention.

## 1. Conversational intake

Required fields:

- location
- farm size
- soil type
- water availability
- budget
- target season

Acceptance:

- A vague message triggers targeted questions.
- Only missing fields are requested.
- Values are validated and normalized.
- Common Bangladesh wording such as lakh, bigha, winter/Boro, Aus, and Aman
  is accepted through structured extraction.
- The farmer can correct a value.
- The state resumes using the same conversation ID.
- A failed anonymous run offers a clean new conversation instead of replaying
  the same terminal failure.

## 2. Live weather grounding

Acceptance:

- Location is converted to coordinates through a real geocoding call or cache.
- Forecast comes from Open-Meteo.
- At minimum, temperature and precipitation/rainfall are used.
- Relevant raw values are stored in a weather snapshot.
- The final recommendation names the weather values used.
- UI displays weather attribution.

## 3. Crop recommendation

Acceptance:

- At least three crops are ranked.
- Every selectable crop matches the requested canonical season.
- If fewer than three validated structured crop records match, the flow asks
  for a supported season correction instead of ranking an incompatible crop.
- Each has suitability, water need, risk level, expected yield range, rough cost, rough profit, and reasons.
- Ranking is deterministic and inspectable.
- Changing farm size, budget, soil, season, water, or weather changes appropriate outputs.
- Every agronomic input is sourced or explicitly labeled as a configurable default.

## 4. Season plan

Acceptance:

- Farmer selects one recommended crop.
- A dated calendar is produced from land preparation to harvest.
- If the farmer omits a planting date, the engine anchors dates to the current
  or next sourced planting window using the weather observation date and
  exposes that deterministic assumption.
- Includes sowing, fertilizer, irrigation, weed/pest checkpoints, and harvest.
- Dates are deterministic offsets anchored to a chosen sowing window.
- Weather constraints can alter timing where a clear rule exists.
- Each activity preserves a source citation.

## 5. Financial projection

Acceptance:

- Itemized costs are visible and editable.
- Includes seed, fertilizer, labor, irrigation, pesticide, machinery/land prep, transport, and contingency as applicable.
- Calculates expected yield, revenue, net profit, ROI, and break-even.
- Unit tests verify formulas.
- Recalculates when farm size or prices change.
- Browser edits are sent to deterministic backend code; the browser never
  calculates totals, ROI, or break-even values.

## 6. Explainability

Acceptance:

Every important recommendation includes:

- farmer inputs used
- weather values used
- deterministic calculation or score
- retrieved source title and page/section
- uncertainty or limitation when evidence is incomplete

## 7. RAG knowledge base

Acceptance:

- Ingestion processes real public agricultural sources.
- Chunks preserve complete metadata.
- Retrieval runs through pgvector.
- Crop, fertilizer, and season-plan advice use retrieved evidence.
- At least 20 retrieval evaluation questions pass an agreed threshold.
- Unsupported questions return an evidence limitation rather than hallucinated guidance.

## 8. Visible agent trace

Acceptance:

The judge can inspect:

- graph node sequence
- tool name
- sanitized parameters
- raw external values required to verify output
- retrieved documents
- calculations
- timings/status
- final provider/model

Never show API keys, database URLs, personal data, or private chain-of-thought.

## 9. Memory

Acceptance:

- Active conversation resumes by conversation ID.
- Confirmed farm data remains available while the active conversation is
  resumed.
- Anonymous users do not receive reusable cross-session `memory_facts` or
  summaries.
- Reusable cross-session farmer memory is Tier 1 and requires sign-up.
- Exact facts come from SQL, not semantic guessing.

## Final Tier 0 demo case

The demo must begin with an incomplete farmer message and end with:

1. completed profile
2. live weather evidence
3. three crop rankings
4. selected crop
5. dated plan
6. financial projection
7. source-backed explanation
8. visible trace
9. same-conversation state that can be reopened in the current browser tab
