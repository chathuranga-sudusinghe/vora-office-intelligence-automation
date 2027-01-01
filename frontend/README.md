# OIAP HR Assistant frontend

A minimal React + Vite + TypeScript interface for the OIAP grounded HR answer
endpoint. It proves one flow end to end: ask a question, see a grounded answer
with its approved sources, and get a clear state when evidence is missing or
the backend is unavailable.

## Prerequisites

The OIAP FastAPI backend must be running and reachable. From the repository
root:

```bash
uvicorn vora_oiap.main:app --reload --port 8000
```

## Running

```bash
cd frontend
npm ci
npm run dev
```

The dev server binds to <http://localhost:3000> because that is the origin in
the backend CORS allowlist. The port is pinned with `strictPort`, so a clash
fails loudly instead of silently moving to an origin the backend would reject.

## Scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Dev server on port 3000 |
| `npm run build` | Type-check and produce a production bundle in `dist/` |
| `npm run preview` | Serve the production bundle on port 3000 |
| `npm run typecheck` | Strict TypeScript project check |
| `npm run lint` | oxlint. A warning fails the check. |
| `npm run test` | Vitest unit and component tests |
| `npm run test:coverage` | All tests, with the coverage minimums from `vite.config.ts` |
| `npm run test:watch` | Vitest in watch mode |

## Configuration

Copy `.env.example` to `.env.local` to point at a different backend:

```bash
cp .env.example .env.local
```

`VITE_API_BASE_URL` defaults to `http://localhost:8000`. Only `VITE_`-prefixed
variables are exposed to the browser bundle, so never put a secret in them.

## Scope

The interface covers sign-in, password change, sign-out and HR questions with
sources. It has no document administration, and the conversation is lost when
the page is reloaded.
