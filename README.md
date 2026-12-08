# Office Intelligence Automation Platform

## Overview

The Office Intelligence Automation Platform (OIAP) is an AI engineering project
for controlled internal knowledge retrieval, built around one principle: an
assistant should answer only from approved source documents, and should show
which ones it used.

The current focus is an **HR RAG MVP** — a retrieval-augmented generation
service exposed through **Vora**, OIAP's user-facing AI assistant. Vora answers
HR questions strictly from an approved, versioned document set, returns
validated citations for supported answers, and says so plainly when the
available sources do not support an answer. **HR Knowledge** is the current
workspace/module behind that experience.

The longer-term goal is governed office automation: document ingestion with
human approval, workflow orchestration, and assistive automation that keeps a
person in the decision loop rather than acting autonomously.

**Current status:** The authentication and role-based access control (RBAC)
foundation is implemented in this repository. The portfolio demo previously
ran on AWS. Current availability is unverified, and live verification is
deferred until cloud resources are available. The current code supports
tenant-scoped local login, opaque server-side sessions, first-login password
change, roles and permissions, and authenticated access to the synthetic HR
assistant. See [Current Limitations](#current-limitations).

## About Vora

Vora is an independent engineering portfolio brand created by Chathuranga Sudusinghe, focusing on applied AI, machine learning, and production-oriented software engineering.

Vora is not a registered company or commercial entity. Business environments and organizational scenarios represented in its projects are simulated for engineering and demonstration purposes.

The underlying software systems are real engineering implementations designed with production-oriented architecture, security, testing, scalability, maintainability, and cloud deployment practices.

## Current Milestone

The portfolio demo ran its grounded HR flow end to end on AWS, served through
CloudFront and backed by ECS Fargate, RDS PostgreSQL with pgvector, and the
OpenAI APIs. The current implementation adds authenticated browser access and
server-side tenant and permission enforcement. GitHub Actions defines the
backend and frontend deployment paths from `main`.

The grounded answer flow behind it:

```
User
  -> React chat UI
    -> FastAPI
      -> query embedding (OpenAI)
        -> pgvector semantic retrieval (PostgreSQL)
          -> grounded LLM answer (OpenAI)
            -> validated citation(s) shown under the answer
```

A question typed into the browser is embedded, matched against approved
synthetic HR chunks by cosine distance, assembled into a bounded prompt
context, answered by the model under a grounding instruction, checked so that
every citation the answer claims actually exists in the retrieved evidence, and
returned to the UI with its sources. When retrieval finds nothing usable, the
service returns an explicit insufficient-evidence result instead of an
unsupported answer.

Each question is answered independently. The browser keeps the conversation
transcript for the session, but no prior turn is sent to the backend and the
model holds no memory between questions — every answer is grounded solely in
the sources retrieved for that one question.

The AWS deployment was sized for demonstration. Load and security testing of
that deployment remain pending.

## AWS Demo History

The demo used `oiap.vora-technologies.com` and previously used a CloudFront
hostname. Current endpoint availability is unverified.

The demo used a small synthetic HR corpus covering leave, remote work, expenses,
and probation. The application returns an insufficient-evidence response for
questions the corpus cannot support.

`POST /api/v1/hr/ask` is rate limited to **5 requests per minute per client**;
exceeding that returns `429` and the interface shows a dedicated rate-limit
message rather than a generic error.

## Implemented Capabilities

Only features that exist in this repository are listed here.

### Backend and RAG

- FastAPI modular monolith with a typed application composition root.
- Typed configuration via Pydantic Settings, with validation of environment,
  version, log level, API prefix, CORS origins, database URL, pool, timeout,
  and embedding dimension.
- PostgreSQL with the pgvector extension, accessed through SQLAlchemy 2.0 and
  Psycopg 3, with Alembic migrations.
- Document lifecycle foundation: documents, versions, chunks, embedding sets,
  and embeddings, with candidate/approved/active/superseded states and
  repository-controlled transitions.
- Vendor-neutral embedding and LLM provider protocols, with an OpenAI embedding
  provider, an OpenAI LLM provider (Responses API), and deterministic
  test-only implementations behind the same interfaces.
- Semantic retrieval over pgvector using cosine distance, filtered by tenant,
  active document version, active embedding set, model, and dimension, with
  deterministic ordering for ties.
- Grounded HR RAG service: bounded prompt context, a grounding system prompt
  that treats retrieved content as untrusted evidence rather than instructions,
  citation validation that rejects any source the answer invented, and an
  explicit insufficient-evidence outcome.
- Stable, non-revealing API error contract — internal exceptions, provider
  messages, and stack traces are never returned to clients.
- Structured JSON-compatible logging and request correlation IDs
  (`X-Correlation-ID` on every response).
- Tenant-scoped local authentication using company/tenant identifier, email,
  and password, with Argon2id password hashing and generic login failures.
- Opaque server-managed sessions stored as token digests, delivered through an
  `HttpOnly` browser cookie, with `/auth/me` principal bootstrap and logout.
- Synchronizer-token CSRF protection with trusted-origin validation for
  state-changing authenticated requests.
- Mandatory first-login password change, old-session revocation, and session
  plus CSRF-token rotation after a successful password change.
- Server-resolved principals with tenant, account status, roles, and explicit
  permissions. `/hr/ask` requires `hr_chat.use`, rejects restricted first-login
  sessions and tenant mismatches, and derives retrieval scope from the
  authenticated principal.

### Frontend

- React + Vite + TypeScript interface for Vora in the HR Knowledge workspace.
- Login, existing-session bootstrap, mandatory password-change, security-error,
  and logout flows. Session cookies remain browser-managed and the CSRF token
  remains in memory rather than browser storage.
- Multi-turn transcript held in browser-session state: earlier questions and
  answers stay visible instead of being replaced.
- Assistant header stays fixed while the transcript scrolls, with the composer
  pinned at the bottom.
- Enter sends, Shift+Enter inserts a newline, and the view auto-scrolls to the
  newest turn.
- Per-answer collapsible **Sources** control, collapsed by default.
- Typed API client with runtime validation of every response field, including
  each citation object.
- Dedicated insufficient-evidence state, visually distinct from an error.
- Dedicated rate-limit message for `429`, distinct from a generic failure.
- Safe error states — no raw backend exception text or internal detail is shown.

### Citations and Sources

Citation data is fully preserved end to end. The backend still validates every
citation the model claims, and the API response still carries the complete
citation objects.

What changed is presentation only: the internal markers (`[S1]`, `[S2]`) are
hidden from the visible answer text so it reads naturally, and the supporting
detail — source title, section or heading path, and document identifier — is
available under the **Sources** control on that specific answer. Nothing was
removed from the data model or from the grounding checks.

### Evaluation and Testing

- Synthetic HR evaluation corpus of four documents and twelve questions.
- Evidence-aware retrieval evaluation that distinguishes the correct document
  with the correct evidence chunk, the correct document with the wrong chunk,
  and a wrong document, reported as Hit@1 / Hit@3 / Hit@5.
- Structural grounding checks covering citation validity and correct
  insufficient-evidence behaviour.
- Deterministic unit and integration test suites, with database integration
  tests running against real PostgreSQL and pgvector rather than a substitute.
- Frontend tests with Vitest and Testing Library.
- Manual smoke scripts for the OpenAI LLM and embedding providers, and a
  manual evaluation runner.

### Engineering and Safety

- Strict typing (`mypy --strict`) and linting (Ruff for the backend, oxlint
  for the frontend). See [Quality Checks](#quality-checks) for exactly which
  checks run in CI, which run at deploy time, and which are local only.
- Continuous delivery on merge to `main`: the backend image is built and pushed
  to ECR, a new ECS task definition revision is registered with the
  container image and explicit production origin allowlist updated, the service is updated and waited on for stability,
  and the frontend bundle is built, synced to S3, and followed by a CloudFront
  invalidation.
- GitHub Actions authenticates to AWS with an OIDC-federated IAM role. No
  long-lived AWS access keys are stored as repository secrets.
- Secrets handled as `SecretStr`; database credentials and query parameters are
  kept out of logs.
- Synthetic-only HR content, with tests that guard the data boundary.
- Explicit CORS allowlist; wildcard origins are rejected by configuration
  validation.
- Governance documents: [LICENSE](LICENSE), [SECURITY.md](SECURITY.md),
  [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and
  [AGENTS.md](AGENTS.md).

## Architecture

### Application architecture

```
React/Vite frontend
        |
        v
   FastAPI API
        |
        v
  HR RAG service
   |          |
   v          v
OpenAI     PostgreSQL
LLM        + pgvector
             |
             v
       approved synthetic
          HR chunks
```

OIAP is a **modular monolith**. The API layer owns HTTP concerns only;
retrieval, prompting, grounding, and citation decisions live in the service
layer; persistence sits behind repository contracts; and embedding and LLM
access sits behind provider protocols, so a vendor can be replaced without
touching business logic.

There are no microservices, no message bus, and no service mesh, and none are
planned for this phase.

### AWS deployment architecture

```
User
  |
  v
CloudFront  (single public entry point, HTTPS)
  |
  |-- default behaviour ----> S3            (static frontend bundle)
  |
  '-- /api/* behaviour -----> ALB
                               |
                               v
                          ECS Fargate       (FastAPI container from ECR)
                               |
              +----------------+----------------+
              v                                 v
     RDS PostgreSQL + pgvector            OpenAI API
                                   (generation and embeddings)
```

Serving the UI and the API from one CloudFront distribution keeps the browser
on a single origin, so the frontend needs no cross-origin configuration.

Application secrets are supplied to the ECS task from AWS Secrets Manager and
are never baked into the image or committed to the repository. Container logs go
to CloudWatch as structured JSON, each line carrying the request correlation ID.

Specific AWS resource identifiers — account ID, distribution ID, cluster and
service names, secret ARNs — are deliberately kept out of this README.

## HR RAG API

```
POST /api/v1/hr/ask
```

Request fields:

| Field | Type | Description |
|---|---|---|
| `question` | string | The HR question to answer. Non-empty, length-bounded. |
| `tenant_id` | string | Compatibility field that must match the authenticated principal's tenant key. |

The route requires a valid server-side session and the `hr_chat.use`
permission. Although the compatibility request contract still carries
`tenant_id`, the backend does not trust it as authority: a mismatch is rejected,
and repository retrieval uses the authenticated principal's tenant key.

Response fields:

| Field | Type | Description |
|---|---|---|
| `answer` | string | The grounded answer text, with inline source markers. |
| `citations` | array | The approved sources the answer referenced — business document key, title, heading path, chunk position, and similarity distance. |
| `insufficient_evidence` | boolean | `true` when the approved sources did not support an answer. |

Internal identifiers — chunk, document, version, and embedding-set UUIDs — are
deliberately not exposed. Citations carry the stable business document key
instead.

An insufficient-evidence result is a normal `200` response, not an error.
Failures return a stable status code with a curated message; internal detail is
logged rather than returned.

## Synthetic Evaluation Baseline

The repository includes a reproducible evaluation harness built on a **fully
synthetic** HR corpus:

- **4 synthetic HR documents** — leave, remote work, expenses, and probation.
- **12 evaluation questions** — 9 that should be answerable from a specific
  document, and 3 that should correctly produce an insufficient-evidence
  result.
- **Evidence-aware retrieval scoring** — a question counts as a hit only when
  the expected evidence chunk is retrieved, not merely when some chunk from the
  right document appears. Reported as Hit@1 / Hit@3 / Hit@5.
- **Grounding checks** — that citations are valid and that questions without
  supporting evidence produce the insufficient-evidence outcome.

No evaluation results are committed to this repository. Numbers are produced by
running the harness locally, against either the deterministic providers or the
real OpenAI providers.

Any result produced this way is a **synthetic evaluation baseline** only. It
measures behaviour on twelve authored questions over four authored documents.
It is not a measure of production accuracy, and it should not be read as one.

## Technology Stack

| Area | Technologies |
|---|---|
| Language and runtime | Python 3.12 |
| API | FastAPI, Uvicorn, Pydantic, Pydantic Settings |
| Data | PostgreSQL, pgvector, SQLAlchemy 2.0, Psycopg 3, Alembic |
| AI providers | OpenAI API — Responses API for generation, Embeddings API for vectors |
| Frontend | React, TypeScript, Vite |
| Backend quality | Pytest, Ruff, MyPy |
| Frontend quality | Vitest, Testing Library, oxlint, TypeScript project builds |
| AWS — delivery | ECR, ECS Fargate, Application Load Balancer |
| AWS — edge and storage | CloudFront, S3 |
| AWS — data and platform | RDS for PostgreSQL (pgvector), Secrets Manager, CloudWatch |
| CI/CD | GitHub Actions with OIDC-federated AWS access |

## Repository Structure

```
app/           FastAPI application: api, core, domain, models,
               repositories, schemas, services, providers, evaluation
frontend/      React + Vite + TypeScript interface and its tests
migrations/    Alembic environment and versioned migrations
scripts/       Manual smoke tests and the evaluation runner
tests/         Unit tests and PostgreSQL integration tests
docs/          Architecture, ADRs, framework, implementation,
               and synthetic-data policy documents
.github/       ci.yml (pull-request checks) and cd.yml (production delivery)
```

`Dockerfile` and `.dockerignore` at the repository root build the backend image
that CD pushes to ECR.

## Local Setup

Commands below are for Linux or WSL, run from the repository root.

### Backend

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
```

Edit `.env` for local development: set `DB_HOST`, `DB_PORT`, `DB_NAME`,
`DB_USER`, and `DB_PASSWORD` for your local database and, if you intend to use
the real providers, set `OPENAI_API_KEY`. Never commit `.env`.

After applying migrations, provision the deterministic synthetic development
identity with a one-time password supplied only through the environment:

```bash
read -rsp "Synthetic bootstrap password: " OIAP_DEV_BOOTSTRAP_PASSWORD && echo
export APP_ENV=development OIAP_DEV_BOOTSTRAP_PASSWORD
python -m scripts.bootstrap_dev_identity
unset OIAP_DEV_BOOTSTRAP_PASSWORD
```

This command is intentionally limited to `development` or `test`, refuses
suspicious staging/production and AWS RDS targets, creates no production user,
stores only an Argon2id hash, and forces a password change at first login. It
prints the synthetic company identifier and email but never prints the
password. Do not reuse a real password or commit it to a file.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
```

`VITE_API_BASE_URL` defaults to `http://localhost:8000`. Only `VITE_`-prefixed
variables reach the browser bundle, so no secret belongs in that file.

## Local PostgreSQL + pgvector

A disposable local database can be started with Docker:

```bash
docker run --rm --detach --name oiap-postgres-dev \
  --env POSTGRES_USER=oiap \
  --env POSTGRES_PASSWORD=change-me \
  --env POSTGRES_DB=oiap \
  --publish 5432:5432 \
  pgvector/pgvector:pg16
```

- This is for **local development only**.
- `change-me` is a placeholder. Replace it in any environment that persists,
  and keep real credentials out of Git and logs.
- Database integration tests use a separate disposable database configured
  through `TEST_DATABASE_URL`. That suite upgrades and downgrades its target
  database, so it must never point at a shared, development, staging, or
  production database.

## Database Migrations

From the repository root, with the virtual environment active:

```bash
alembic upgrade head
alembic current
```

`alembic downgrade` exists but is destructive: it drops OIAP-owned tables. Use
it only against a disposable local or test database, never against a database
holding data you need. The initial downgrade deliberately retains the shared
PostgreSQL `vector` extension. Re-run `alembic upgrade head` before using
repository operations again.

## Running the Application

Backend, with the virtual environment active:

```bash
python -m uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```bash
cd frontend
npm run dev
```

- Backend: `http://localhost:8000`
- Frontend: `http://localhost:3000`

The frontend dev server uses port 3000 because the backend CORS allowlist
contains `http://localhost:3000` by default.

Available endpoints:

- `GET /api/v1/health`
- `GET /api/v1/ready`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/csrf`
- `POST /api/v1/auth/change-password`
- `POST /api/v1/auth/logout`
- `POST /api/v1/hr/ask`

The API accepts a safe `X-Correlation-ID` request header or generates one.
Every response includes it. Correlation IDs support tracing only; they are not
authentication or authorization values.

## API Documentation

FastAPI serves interactive OpenAPI documentation while the backend is running:

- Swagger UI: `http://localhost:8000/docs`
- OpenAPI schema: `http://localhost:8000/openapi.json`

## Quality Checks

Backend, from the repository root with the virtual environment active:

```bash
python -m pytest
ruff check .
mypy app
```

Database integration tests require a disposable PostgreSQL database with
pgvector and never substitute SQLite:

```bash
TEST_DATABASE_URL=postgresql+psycopg://oiap:change-me@localhost:5432/oiap_test \
  python -m pytest tests/integration/database
```

Frontend, from the `frontend/` directory:

```bash
npm test
npm run lint
npm run typecheck
npm run build
```

### CI/CD orchestration

`pyproject.toml` is the Python dependency source of truth. Runtime and dev pins
are unchanged. Use `python -m pip install -e ".[dev]"` for development/CI;
`python -m pip install .` installs runtime dependencies only. The Docker image
uses the latter and packages only `app`, while retaining its existing migration
and operational-script copies.

`.github/workflows/orchestrator.yml` is the sole entry point: PRs to `dev`/`main`
and pushes to `main`. Five `workflow_call` workflows own implementation:

| Workflow | Responsibility |
|---|---|
| `_backend-ci.yml` | Ruff, MyPy, all non-database tests, non-RAG database tests (including Alembic upgrade/downgrade), Docker build |
| `_frontend-ci.yml` | npm ci, lint, typecheck, tests, production build |
| `_rag-ci.yml` | Database `test_hr_*.py`: deterministic retrieval, citations, grounding and evaluation |
| `_deploy-backend.yml` | Existing immutable SHA image reuse/build and ECS image/origin-allowlist rollout |
| `_deploy-frontend.yml` | Existing production build, S3 sync and CloudFront invalidation |

Backend and RAG database jobs each use their own disposable PostgreSQL 16 +
pgvector service, on relevant PRs to **both** branches and relevant main pushes.
Fast RAG unit/API tests stay in backend CI; database RAG tests run only in RAG CI.
Together these cover the existing test suite without duplicate test execution.
No live OpenAI calls or keys are required. Deterministic evaluation validates
pipeline/scoring behavior, not real-model semantic Hit@K quality.

`.github/scripts/ci_scope.py` classifies a full-history Git diff: merge-base to
PR head, or push-before to push-after (all commits). It includes removed paths
and both sides of renames, without GitHub API changed-file limits.

| Paths | Checks | Main-push deployment |
|---|---|---|
| `app/`, `migrations/`, `scripts/`, `data/`, `alembic.ini`, `.env.example` | Backend + RAG | Backend |
| `tests/` | Backend + RAG | None |
| `frontend/` (excluding Markdown docs) | Frontend | Frontend |
| `.github/`, `pyproject.toml`, `Dockerfile`, `.dockerignore` | All | Both |
| `docs/`, Markdown outside backend/data paths, `LICENSE` | Gate only | None |
| Other unclassified configuration | All, conservatively | None |

Shared backend configuration, models, and dependency wiring justify checking
RAG on every backend change. Data paths are checked before Markdown exclusions.
The stable `quality-gate` fails on detection failure, failed/cancelled jobs, or
unexpectedly skipped required checks. Only unneeded checks may be skipped.
Configure branch protection to require **quality-gate** after the first run;
this change does not edit repository settings.

Deployments run only on relevant main pushes after the gate succeeds. CI gets
`contents: read`; OIDC permission is granted only to deployment callers/jobs.
Deployment lanes are serialized independently with cancellation disabled, so
frontend-only runs do not replace pending backend deployments. The existing
`production` environment and all AWS resource identifiers are preserved. There
is no manual deployment entry point or duplicate legacy workflow.

Production backend CD sources `CORS_ORIGINS` from `PRODUCTION_CORS_ORIGINS` in
`.github/scripts/render_backend_task_definition.py`, rather than inheriting the
running task's potentially stale value. The transition allowlist is exactly:

```json
["https://d2d2u4ttuwfwlz.cloudfront.net", "https://oiap.vora-technologies.com"]
```

The renderer changes only `Main`'s image and `CORS_ORIGINS`, removes AWS-managed
registration metadata, and verifies all other task settings are preserved. It
fails if the target container is missing/ambiguous or CORS is supplied as a secret.
Frontend CD sets `VITE_API_BASE_URL` to an explicit empty string, producing
relative `/api/v1/...` requests on either hostname. This avoids cross-site API
calls to the legacy URL without relaxing SameSite cookie protection.
Application CD still owns task-definition revisions; Terraform's stable service
ownership is unchanged. `Settings.auth_trusted_origins` derives directly from this
allowlist, so no separate CSRF setting is needed. Secure, HttpOnly, host-only
session cookies and synchronizer-token checks remain unchanged. Users sign in
separately on each hostname; cookies are not shared across domains.

After the main-push deployment reaches steady state, verify each hostname in a
separate browser session: health returns 200; valid sign-in returns 200;
`GET /api/v1/auth/me` returns 200; `POST /api/v1/auth/csrf` returns 204 and
`X-CSRF-Token`; logout with that token returns 204. Check that the session cookie
is `__Host-oiap-session`, Secure, HttpOnly, Path=/, SameSite=Lax, without Domain.
On an authenticated session, logout without a CSRF token or with a wrong token
must return 403. An untrusted Origin must fail the CSRF bootstrap/logout with
403 even with a valid token. CORS preflights must return the exact allowed Origin
and `Access-Control-Allow-Credentials: true`; untrusted origins receive no
`Access-Control-Allow-Origin`. Do not share session cookies or CSRF tokens in logs.

Concurrency prevents overlapping deployments within a lane; it does not guarantee
chronological rollout order when separate main-push CI runs finish out of order.
Keep main promotions serialized until deployment ordering is addressed separately.

The Terraform configuration uses the renamed repository's verified immutable
GitHub OIDC identity. Live IAM trust reconciliation and deployment verification
are deferred until cloud resources are available.

AWS/IAM changes, production Alembic execution, and Terraform infrastructure are
explicitly outside Phase 1.

## Configuration

Backend settings are read from the environment, or from `.env` in local
development. All values are validated at application startup; invalid values
fail with a clear error.

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `office-intelligence-automation-platform-oiap` | Application name reported by the API |
| `APP_ENV` | `development` | One of `development`, `test`, `staging`, `production` |
| `APP_VERSION` | `0.1.0` | Semantic version string |
| `LOG_LEVEL` | `INFO` | One of `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `API_PREFIX` | `/api/v1` | Absolute, normalized API path prefix |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | JSON array of explicit browser origins; also supplies CSRF trusted origins; wildcards are rejected |
| `DB_HOST` | `localhost` | Database host; the RDS endpoint in a deployed environment |
| `DB_PORT` | `5432` | Database port, 1–65535 |
| `DB_NAME` | `oiap` | Database name |
| `DB_USER` | `oiap` | Database user |
| `DB_PASSWORD` | local placeholder | Database password; handled as a secret |
| `DATABASE_POOL_SIZE` | `5` | Connection pool size, 1–50 |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `5` | Connection timeout in seconds, 1–60 |
| `EMBEDDING_DIMENSION` | `1536` | Embedding dimension enforced against each embedding set |
| `RATE_LIMIT_REQUESTS` | `5` | Requests allowed per client per window on `/hr/ask`, 1–10000 |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window length in seconds, 1–3600 |
| `RATE_LIMIT_TRUSTED_PROXY_HOPS` | `1` | Proxies appending to `X-Forwarded-For` in front of the app (CloudFront + ALB = 1) |
| `SESSION_ABSOLUTE_TTL_SECONDS` | `28800` | Absolute opaque-session lifetime in seconds |
| `SESSION_LAST_SEEN_UPDATE_INTERVAL_SECONDS` | `300` | Minimum interval between persisted session last-seen updates; may be unset |
| `FAILED_LOGIN_THRESHOLD` | `5` | Failed local login attempts before temporary credential lockout |
| `LOCKOUT_DURATION_SECONDS` | `900` | Credential lockout duration in seconds |
| `AUTH_COOKIE_SECURE` | `false` locally | Enables a Secure session cookie; staging and production force this on |
| `AUTH_COOKIE_SAMESITE` | `lax` | Session-cookie SameSite policy (`lax` or `strict`) |
| `OPENAI_API_KEY` | unset | Required only for the real OpenAI providers; handled as a secret |
| `OPENAI_MODEL` | `gpt-5-mini` | Model used for grounded generation |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Model used for embeddings |

Frontend configuration:

| Variable | Default | Description |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Base URL of the backend API |

The application builds the `postgresql+psycopg://` SQLAlchemy URL from the five
`DB_*` values, so no complete connection string is configured or stored. This
lets a deployment inject `DB_USER` and `DB_PASSWORD` straight from a managed
secret without assembling a URL by hand.

**`OPENAI_API_KEY` must never be committed.** It is supplied through the
environment and is held as a secret value in configuration. `.env.example`
contains placeholders only; `.env` is ignored by Git and must stay that way.

Note: `.env.example` also lists `OPENAI_MAX_OUTPUT_TOKENS`, and
`TEST_DATABASE_URL` is read directly by the database test fixtures.
`OPENAI_MAX_OUTPUT_TOKENS` is **not** currently read by application settings,
so setting it has no effect; it is a known cleanup item rather than active
configuration.

## Current Limitations

OIAP is an engineering demonstration with the following implementation limits.

- **Local credentials only.** Authentication is implemented, but there is no
  enterprise identity provider, single sign-on, account recovery, or production
  user-provisioning workflow yet. The repository-supported bootstrap identity
  is synthetic and restricted to development/test environments.
- **Compatibility tenant field remains.** `/hr/ask` still accepts `tenant_id`
  in the request body, but rejects mismatches and derives retrieval scope from
  the authenticated principal. Removing the redundant client field is future
  contract cleanup.
- **RBAC scope is currently narrow.** Roles and permissions are persisted and
  `hr_chat.use` is enforced for the HR assistant, but per-document access rules
  and administrative user/approval APIs are not implemented.
- **Rate limiting is in-process only.** `/hr/ask` allows 5 requests per client
  per minute, but the counters live in each application instance, so N running
  tasks permit N times that rate and every deployment resets the windows. It is
  a cost control against casual abuse and runaway clients, not a distributed
  production limiter; that needs shared storage or an edge WAF rate rule. There
  is still no spend quota on the OpenAI account itself.
- **Conversation lives in the browser only.** The transcript is React state for
  the current session. It is lost on refresh, is not stored server-side, and is
  never sent back to the API — each question is answered independently, with no
  model memory of earlier turns.
- **Synthetic HR data only.** Every document is authored demonstration content.
  No real company, employee, or customer information is present, and none
  belongs in this repository.
- **Portfolio-scale deployment.** The historical AWS environment demonstrated
  the architecture. Production availability, capacity, backup, and
  incident-response capabilities remain unverified.
- **No ANN vector index yet.** Retrieval performs an exact scan, which is
  correct but does not scale to large corpora.
- **`/ready` is configuration-level only.** It confirms that application
  configuration loaded; it is not a full dependency readiness probe and makes no
  database, vector-store, or provider health claim.
- **LangGraph orchestration is not implemented.**
- **MCP integration is not implemented.**
- **Human-in-the-loop approval workflows are not implemented.**
- **Document ingestion from real PDFs is not implemented.** The corpus is
  authored synthetic content.

## Roadmap

Delivered:

1. Public, recruiter-ready repository.
2. AWS deployment.
3. CI/CD continuous deployment.
4. Public-demo rate limiting.
5. Conversational chat interface.
6. Local authentication, opaque sessions, CSRF protection, first-login password
   change, roles and permissions, and authenticated tenant enforcement for the
   HR assistant.

7. Frontend CI lint, typecheck, test, and build validation (implemented in Phase 1).

Planned, without committed dates:
8. Enterprise identity integration, governed production user provisioning,
   recovery, and broader authorization policies.
9. Shared or edge-level rate limiting, plus an OpenAI spend quota.
10. LangGraph orchestration.
11. MCP integration.
12. Human-in-the-loop approval workflows.
13. Broader office automation modules.

## Data and Security

All HR content in this repository is **synthetic and clearly labelled as such**.
No real company, employee, customer, confidential, or credential data belongs
in this repository, in any form — including tests, fixtures, examples, and
screenshots.

Real company documents are a later, controlled replacement rather than a
parallel development source. They would have to pass extraction, human review
and correction, metadata and version checks, sensitive-data and redaction
checks, standardized-Markdown conversion, and explicit human approval before
entering retrieval. Raw documents must never be sent directly to embeddings.

- Vulnerability reporting and security expectations: [SECURITY.md](SECURITY.md)
- Synthetic-data rules: [docs/synthetic-data-policy.md](docs/synthetic-data-policy.md)
- No secrets, credentials, keys, or tokens are committed to Git; configuration
  is supplied through the environment.
- Local passwords are Argon2id-hashed. Browser sessions are opaque and
  server-managed; persisted session and CSRF values are SHA-256 digests rather
  than raw tokens. Authentication and `hr_chat.use` authorization are enforced
  before HR retrieval, but this foundation has not been security-tested as a
  production identity system.

## AI Usage

AI tools were used selectively during development, with maintainer review and
validation of AI-assisted changes before acceptance. AI agents working in this
repository follow [AGENTS.md](AGENTS.md).

## Contributing

Technical feedback and bug reports are welcome. External code contributions require separate signed terms before acceptance.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the branch flow, quality
requirements, pull request expectations, and data rules. Participation is
subject to the [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Documentation

Current design and policy references:(ADR = Architecture Decision Record)
- [Synthetic-data policy](docs/synthetic-data-policy.md)
- [ADR-001: PostgreSQL with pgvector as the initial vector store](docs/decisions/ADR-001-vector-database.md)
- [ADR-002: HR-first document automation and knowledge agent](docs/decisions/ADR-002-hr-first-document-automation.md)
- [ADR-003: Authentication and session management](docs/decisions/ADR-003-authentication-and-session-management.md)

Earlier **planning and reference** documents, written before the current
implementation existed. They record intended design and sequencing, and should
be read as planning material rather than as a description of what the code does
today:

- [System architecture](docs/architecture/system-architecture.md)
- [MVP architecture](docs/architecture/mvp-architecture.md)
- [Phase 1: HR document automation](docs/architecture/hr-document-automation-phase1.md)
- [MVP implementation plan](docs/implementation/mvp-implementation-plan.md)
- [Framework application plan](docs/framework/framework-application-plan.md)

Where a planning document and this README disagree, this README and the code
are authoritative.

## License

Eligible original OIAP material is covered by the [Proprietary Software License — All
Rights Reserved](LICENSE). OIAP is available for technical inspection and engineering
evaluation under applicable law and the GitHub Terms of Service. Separately licensed
material remains subject to its own terms and notices.

OIAP is a sole-owned project with respect to its original material. Chathuranga
Sudusinghe has confirmed that he holds the copyright economic rights in that
material. Before accepting external original contributions, OIAP requires a
written assignment of the applicable copyright economic rights to Chathuranga
Sudusinghe, signed by both parties. See [CONTRIBUTING.md](CONTRIBUTING.md#license)
for the assignment terms.
