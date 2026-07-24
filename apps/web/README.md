# AgriSense AI web

Responsive Next.js App Router interface for the complete Tier 0 workflow.

## Configuration

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:3001
```

This is the only frontend runtime variable. Never expose database URLs, model
keys, credentials, tokens, or other server settings through `NEXT_PUBLIC_*`.

## Commands

Run from the repository root:

```text
pnpm install --reporter=append-only
pnpm web:dev
pnpm --filter web lint
pnpm --filter web typecheck
pnpm --filter web build
```

## Routes

| Route | Responsibility |
|---|---|
| `/` | Tier 0 overview and entry to the live workflow |
| `/conversation` | Real conversation, intake progress, SSE, location/crop interrupts, results, citations, and trace |
| `/recommendations` | Labeled three-crop UI fixture preview |
| `/plans/demo-plan` | Labeled calendar/finance UI fixture preview |
| `/traces/demo-run` | Labeled trace replay fixture |
| `/system` | Live health/readiness and designed unavailable states |

`/conversation` uses `lib/agent-api.ts` and does not import mock fixtures. It:

1. creates the relational conversation shell;
2. submits explicit structured intake;
3. asks for one missing field at a time;
4. consumes the real SSE stream;
5. confirms an offered location;
6. displays live weather, RAG citations, and three deterministic crop choices;
7. resumes the same run/thread after crop selection; and
8. renders the dated calendar, financial projection, and safe persisted trace.

`lib/mock-fixtures.ts` and `lib/use-sse-progress.ts` remain isolated for the
labeled preview routes and frontend demos. They are not in the live
conversation runtime path. The browser performs no authoritative scoring,
calendar arithmetic, or financial calculation.

The live page includes loading/working, retryable failure, low-confidence
evidence warning, waiting-for-input, selected, and completed states. Browser
verification covers desktop and mobile layout, all required SSE milestones,
same-thread resume, result rendering, and the absence of console errors or
secret markers.
