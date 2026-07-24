# AgriSense AI web

Responsive Next.js App Router interface for the complete Tier 0 workflow.

Production: https://agrisense-ai-tier0.vercel.app

## Configuration

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:3001
```

The loopback value above is a local-development example, not a source-code
fallback. When this variable is absent the client uses the current origin.
Cross-origin environments must configure the public FastAPI origin. This is
the only frontend runtime variable. Never expose database URLs, model keys,
credentials, tokens, or other server settings through `NEXT_PUBLIC_*`.

The Vercel production project sets:

```env
NEXT_PUBLIC_API_URL=https://sec-agrisense.duckdns.org
```

## Commands

Run from the repository root:

```text
pnpm install --reporter=append-only
pnpm web:dev
pnpm --filter web lint
pnpm --filter web typecheck
pnpm --filter web test
pnpm --filter web build
```

## Routes

| Route | Responsibility |
|---|---|
| `/` | Tier 0 overview and entry to the live workflow |
| `/conversation` | Real conversation, intake progress, SSE, location/crop interrupts, results, citations, and trace |
| `/recommendations` | Legacy redirect to the real conversation workflow |
| `/plans/{planId}` | Legacy redirect to the real conversation workflow until a plan-read API exists |
| `/traces/{runId}` | Real persisted trace loaded from the existing trace API |
| `/system` | Live health/readiness with loading, retry, and unavailable states |

`/conversation` uses `lib/agent-api.ts` and does not import mock fixtures. It:

1. creates the relational conversation shell;
2. submits a plain-language request plus any explicit structured intake;
3. asks for one missing field at a time with examples and sends
   `reply_to_field` so natural answers can be interpreted safely;
4. consumes the real SSE stream;
5. confirms an offered location;
6. displays live weather, RAG citations, and three deterministic crop choices;
7. resumes the same run/thread after crop selection; and
8. renders the dated calendar, financial projection, and safe persisted trace.

Production routes import no mock result data. Contract-shaped mocks live only
under `tests/fixtures/`. The browser performs no authoritative scoring,
calendar arithmetic, or financial calculation.

The live page includes loading/working, reconnectable stream failure, terminal
start-over, low-confidence
evidence warning, waiting-for-input, selected, and completed states. Browser
tests verify the existing API URLs, SSE parsing, three crop cards, score
breakdowns, finance assumptions, dated calendar activities, citations, and the
persisted trace ID.

The SSE client validates the response content type, parses fragmented CRLF and
multi-line frames, cancels and releases its reader on abort/unmount, and
deduplicates canonical milestones and safe trace events during replay. On an
interrupted or cleanly truncated connection it polls the authoritative run
status before replaying the persisted event boundary, sends the last live
sequence as `Last-Event-ID`, and exposes connecting, streaming, reconnecting,
waiting, completed, and failed progress states. Navigation aborts whichever
mutation, stream, or poll is active; a late mutation resolution cannot start
work after unmount. A failed initial run request leaves the form available to
retry against the already-created conversation. A terminal failed run offers a
new clean conversation instead of replaying the same failed SSE boundary.

The live conversation route stores only the current conversation/run IDs,
explicit structured intake, and planting date in versioned `sessionStorage`.
A same-tab page refresh restores that bounded state and reconnects to the
existing run. Raw request text, API keys, database settings, credentials,
trace payloads, and server secrets are not stored in the browser session.
This same-tab recovery is active-conversation state, not reusable farmer
memory. Robi/Airtel signup, sign-in, and profile pages now send the six
required farm facts to the FastAPI account API. Authenticated conversation
creation reuses that saved profile; the account migration must be reviewed and
applied to the intended Neon database before this path is enabled there.
