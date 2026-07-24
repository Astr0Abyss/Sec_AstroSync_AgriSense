# AgriSense AI web

Responsive Next.js App Router Tier 0 experience shell for farmers and judges.

## Requirements

- Node.js 20.9 or newer
- pnpm 11.9
- a running AgriSense API, or the unavailable states will be shown

## Configuration

Set the public API origin in a local environment file:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:3001
```

`NEXT_PUBLIC_API_URL` is intentionally the only frontend runtime setting in
this foundation. Never place database URLs, model keys, or other private
backend settings in a `NEXT_PUBLIC_*` variable.

## Commands

From the repository root:

```text
pnpm install
pnpm web:dev
pnpm web:lint
pnpm web:typecheck
pnpm web:build
```

## Routes

| Route | Shell responsibility |
|---|---|
| `/` | Tier 0 workflow overview and fixture weather evidence |
| `/conversation` | Farmer chat, missing-field progress, and correction boundary |
| `/recommendations` | Three-crop comparison and local selection preview |
| `/plans/demo-plan` | Dated season calendar and editable financial inputs |
| `/traces/demo-run` | Judge-visible safe trace with mock SSE replay |
| `/system` | Live health/readiness and designed UI states |

`GET /health` and `GET /ready` are the only live requests. All agronomy,
weather, recommendation, RAG, plan, finance, selection, and trace content is
isolated in `lib/mock-fixtures.ts` and visibly labeled as fixture data. The
frontend does not perform authoritative crop scoring, date calculations, or
financial arithmetic.
