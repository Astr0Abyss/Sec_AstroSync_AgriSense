# AgriSense AI web

Minimal Next.js App Router foundation for the farmer-facing dashboard.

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

The page requests `GET /health` and `GET /ready`, displays checking and
unavailable states, and leaves the Tier 0 product views as explicit
placeholders.
