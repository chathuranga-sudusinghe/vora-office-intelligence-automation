<h1 align="center">V O R A</h1>

<p align="center">
  <strong>Office Intelligence Automation Platform</strong><br>
  Applied AI · Governed Knowledge Retrieval · Intelligent Automation
</p>

The Office Intelligence Automation Platform (OIAP) implements tenant-scoped
human resources (HR) knowledge retrieval. The Vora assistant answers from
approved, versioned synthetic documents, validates source citations, and reports
when the available evidence is insufficient.

## Contents

- [Overview and implemented capabilities](#overview)
- [Architecture](#architecture) and [security](#security-and-data)
- [AWS deployment and CI/CD](#aws-deployment-and-cicd)
- [Testing and evaluation](#testing-and-evaluation)
- [Technology stack and repository layout](#technology-stack-and-repository-layout)
- [Local setup](#local-setup)
- [Limitations](#current-limitations), [roadmap](#roadmap), and [documentation](#documentation)
- [AI Usage](#ai-usage), [About Vora](#about-vora), [Contributing](#contributing),
  and [License](#license)

## Overview

The current implementation is **HR Knowledge**, a retrieval-augmented generation
(RAG) workspace in the Vora assistant. A user signs in with a tenant identifier,
email, and password, then asks questions about the approved synthetic HR corpus.

| Status | Evidence |
| --- | --- |
| Implemented | Authenticated browser access, tenant-scoped retrieval, grounded answers, citation validation, and synthetic document lifecycle services. |
| Covered by automated checks | Backend and frontend tests, disposable PostgreSQL and pgvector integration checks, and deterministic retrieval and evaluation tests. |
| Historically demonstrated | The grounded HR flow ran on Amazon Web Services (AWS). Current availability, capacity, and operational readiness are unverified. See the [deployment history](CHANGELOG.md#development-history-before-100). |
| Planned | Enterprise identity, real-document onboarding, and governed office automation. See the [roadmap](#roadmap). |

## Implemented capabilities

- **HR workspace.** Sign-in, existing-session restoration, first-login password
  change, logout, and a chat interface with a per-answer Sources panel. The
  interface distinguishes insufficient evidence, rate limiting, and other
  errors.
- **Document lifecycle.** Application services record approval and publish
  eligible document versions. PostgreSQL stores documents, versions, chunks,
  embedding sets, and embeddings separately.
- **Retrieval and generation.** The application searches the authenticated
  tenant's active document versions and compatible embedding sets using cosine
  distance. OpenAI providers implement the runtime embedding and generation
  interfaces. Tests use deterministic implementations.
- **Backend and identity.** A FastAPI modular monolith uses typed configuration,
  repository interfaces, request correlation IDs, client-safe errors, and
  server-managed sessions. Role-based access control (RBAC) and explicit
  permission checks govern access to HR retrieval.

### Example workflow

Sign in to **HR Knowledge**, ask about a topic such as leave or remote work,
and open **Sources** to inspect the supporting document title and section.
The browser keeps the visible transcript in memory. Each request uses the
current question and its retrieved evidence.

## Architecture

### Application architecture

```mermaid
flowchart LR
    Browser["Browser"] --> UI["React and TypeScript"]
    UI --> API["FastAPI"]
    API --> Identity["Identity and session services"]
    API --> HR["HR retrieval and answer services"]
    Identity --> Repos["Repository interfaces"]
    HR --> Repos
    Repos --> DB["PostgreSQL and pgvector"]
    HR --> Providers["Embedding and generation interfaces"]
    Providers --> OpenAI["OpenAI APIs"]
```

The application separates HTTP routes, domain and service logic, persistence,
and provider integrations. See the [API composition](src/vora_oiap/api/router.py),
[services](src/vora_oiap/services/), [repositories](src/vora_oiap/repositories/), and
[provider interfaces](src/vora_oiap/providers/).

### Retrieval and evidence validation

```mermaid
flowchart TD
    Question["Authorized question"] --> Embed["Embed question"]
    Embed --> Search["Search active tenant evidence in pgvector"]
    Search --> Evidence{"Any matching chunks?"}
    Evidence -->|No| Insufficient["Return insufficient evidence"]
    Evidence -->|Yes| Context["Build bounded, labelled context"]
    Context --> Generate["Generate answer from evidence"]
    Generate -->|Empty or invalid output| Error["Return a safe API error"]
    Generate -->|Non-empty text| Validate{"Check cited source IDs"}
    Validate -->|Unknown source ID| Error
    Validate -->|Insufficient or uncited answer| Insufficient
    Validate -->|Supported citations| Answer["Return answer and source details"]
```

The server filters by tenant, document and embedding-set lifecycle, embedding
model, and vector dimension. Retrieved text is treated as untrusted evidence.
The grounding contract validates that cited source IDs were retrieved for the
request. Citation validation alone cannot establish the truth of every claim in
an answer. See the [retrieval service](src/vora_oiap/services/hr_retrieval.py) and
[answer service](src/vora_oiap/services/hr_rag.py).

`POST /api/v1/hr/ask` accepts a question and a compatibility `tenant_id` field.
The field must match the authenticated principal. Retrieval uses the
server-resolved tenant. A successful response includes `answer`, `citations`,
and `insufficient_evidence`. Insufficient evidence is a normal HTTP 200 result.
Source details use stable document keys and heading paths. See the
[route](src/vora_oiap/api/routes/hr_rag.py) and [API schema](src/vora_oiap/schemas/hr_rag.py).

### Authentication and authorization

```mermaid
flowchart TD
    Login["Tenant identifier, email, and password"] --> Verify["Verify local credentials"]
    Verify --> Session["Issue opaque session cookie"]
    Session --> Change{"Password change required?"}
    Change -->|Yes| Password["Change password with request checks"]
    Password --> Rotate["Rotate session and request token"]
    Rotate --> Resolve
    Change -->|No| Resolve["Resolve principal from server session"]
    Resolve --> Access{"HR permission and tenant match?"}
    Access -->|No| Deny["Reject HR request"]
    Access -->|Yes| Retrieve["Retrieve within the principal's tenant"]
```

See the [authentication routes](src/vora_oiap/api/routes/auth.py),
[session and request dependencies](src/vora_oiap/api/dependencies.py), and the
[authentication Architecture Decision Record (ADR)](docs/decisions/ADR-003-authentication-and-session-management.md).

## Security and data

- Local credentials are hashed with Argon2id. Session and cross-site request
  forgery (CSRF) token digests are persisted. The browser receives an
  `HttpOnly` session cookie. Trusted-origin and CSRF checks protect authenticated
  operations such as password changes and logout.
- The HR route enforces `hr_chat.use` and derives the retrieval scope from the
  authenticated principal. Logs use request correlation IDs, and API responses
  provide curated errors.
- The corpus and evaluation cases are synthetic. The
  [synthetic-data policy](docs/synthetic-data-policy.md) describes the
  approval and redaction requirements for any future real-document onboarding.
- Supply local credentials through the environment. The checked-in
  [backend](.env.example) and [frontend](frontend/.env.example) examples are
  configuration templates. Only public configuration belongs in browser-exposed
  `VITE_` variables.

See [SECURITY.md](SECURITY.md) for vulnerability reporting. AI-assisted
development follows [AGENTS.md](AGENTS.md).

## AWS deployment and CI/CD

Continuous integration is defined in GitHub Actions. No workflow deploys: the
AWS deployment workflows were removed while AWS is unavailable (issue #107), and
deployment returns under D-35 in the
[enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md).
Infrastructure ownership and deployment responsibilities are documented in the
[Terraform guide](infra/terraform/README.md). The following is the historical
demo topology and the intended routing described by the tracked configuration.

```mermaid
flowchart LR
    Browser["Browser"] --> CF["CloudFront"]
    CF -->|Frontend| S3["Amazon S3 static bundle"]
    CF -->|API| ALB["Application Load Balancer"]
    ALB --> ECS["Amazon ECS on Fargate"]
    Registry["Amazon ECR image registry"] --> ECS
    Secrets["AWS Secrets Manager"] --> ECS
    ECS --> DB["Amazon RDS for PostgreSQL and pgvector"]
    ECS --> OpenAI["OpenAI APIs"]
    ECS --> Logs["Amazon CloudWatch Logs"]
```

The portfolio demo previously used `oiap.vora-technologies.com` and an earlier
CloudFront hostname. See the [custom-domain milestone](CHANGELOG.md#production-custom-domain-2026-09-17)
and [domain runbook](infra/terraform/environments/production/CUSTOM_DOMAIN.md).
The diagram shows intended routing through CloudFront. The
[load balancer configuration](infra/terraform/modules/backend/load_balancing.tf)
declares a public HTTP origin. Effective origin access requires separate
deployment verification.
Shared Domain Name System (DNS) and Terraform state infrastructure are owned by
the private `vora-technologies/vora-platform-infrastructure` repository. OIAP
consumes those shared resources and manages its own records and application
resources. Operating the shared platform requires authorized access.

### Continuous integration

```mermaid
flowchart LR
    Event["Pull request or push to dev or main"] --> Python["Python: Ruff, mypy, tests"]
    Event --> Database["Database: PostgreSQL and pgvector tests"]
    Event --> Frontend["Front end: lint, types, tests, build"]
    Event --> Container["Container: build, import, offline migration SQL"]
    Event --> Scan["Dependency scan: uv.lock and package-lock.json"]
    Python --> Gate["CI gate"]
    Database --> Gate
    Frontend --> Gate
    Container --> Gate
    Scan --> Gate
```

The [CI workflow](.github/workflows/ci.yml) runs every job on every pull request
and push to `dev` and `main`. The `CI gate` job passes only when every other job
passes, and the branch rulesets on `dev` and `main` require it. Each action is
pinned to a full commit SHA, and the workflow uses no secrets or cloud
credentials. The container job builds the image without pushing it.

## Testing and evaluation

CI covers Ruff, mypy, tests, migrations, a container build, the frontend
lint, type checks, Vitest and production build, and a scan of both lock files.
Database tests run on a disposable PostgreSQL and pgvector service.

The [evaluation harness](src/vora_oiap/evaluation/) uses four synthetic documents and
twelve questions. Retrieval is scored by whether the expected evidence chunk
appears in the top one, three, or five results. Grounding checks cover valid
citations and insufficient evidence. Deterministic runs verify the pipeline
and scoring behavior. No production accuracy, scalability, or live model
performance measurement is claimed.

From the repository root:

```bash
uv run --no-sync pytest --ignore=tests/integration/database
uv run --no-sync ruff check .
uv run --no-sync ruff format --check src tests
uv run --no-sync mypy
```

Run `uv run --no-sync pytest tests/integration/database` only with `TEST_DATABASE_URL`
pointing to a separate disposable PostgreSQL and pgvector database. The suite
runs schema upgrades and downgrades.

From `frontend/`:

```bash
npm test
npm run lint
npm run typecheck
npm run build
```

## Technology stack and repository layout

| Area | Technologies and paths |
| --- | --- |
| Backend | Python 3.15, FastAPI, Uvicorn, Pydantic Settings, SQLAlchemy, and Psycopg in [`src/vora_oiap/`](src/vora_oiap/). |
| Frontend | React, TypeScript, Vite, Vitest, and Testing Library in [`frontend/`](frontend/). CI uses Node.js 26. |
| Data and AI | PostgreSQL with pgvector, Alembic [migrations](migrations/), and OpenAI APIs behind application provider interfaces. |
| Infrastructure and delivery | [Terraform](infra/terraform/), [Docker](Dockerfile), and [GitHub Actions](.github/workflows/). |
| Operational tooling and design | [Commands](src/vora_oiap/cli/), [tests](tests/), and [documentation](docs/). |

## Local setup

Use Linux or Windows Subsystem for Linux (WSL), Python 3.15,
[uv](https://docs.astral.sh/uv/) 0.13, Node.js 26, and a local PostgreSQL
database with pgvector. The database example in step 2 needs Docker. Commands
start at the repository root unless noted.

### 1. Install backend dependencies

```bash
uv python install 3.15
uv sync --locked
source .venv/bin/activate
test -f .env || cp .env.example .env
```

`uv python install 3.15` installs Python for your user only and leaves the system
Python unchanged. `uv sync --locked` creates `.venv` with the runtime and development
dependencies from `uv.lock` and installs `vora-oiap` in editable mode. The
activated shell shows `(vora-oiap)`.

Set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in the
local `.env` to match your database. Production credentials are supplied
through the deployment environment. The full backend configuration contract is
in [`.env.example`](.env.example) and [settings](src/vora_oiap/core/config.py).

### 2. Initialize a disposable development database

For a new local database, the following example publishes PostgreSQL on the
loopback address. `change-me` is a disposable local placeholder.
[Docker port publishing reference](https://docs.docker.com/engine/network/port-publishing/#publishing-ports)

Point Alembic at the disposable database before running the migration.

```bash
docker run --rm --detach --name oiap-postgres-dev \
  --env POSTGRES_USER=oiap \
  --env POSTGRES_PASSWORD=change-me \
  --env POSTGRES_DB=oiap \
  --publish 127.0.0.1:5432:5432 \
  pgvector/pgvector:pg16

# Wait up to 60 seconds for PostgreSQL, then run the migration.
timeout 60 bash -c 'until docker exec oiap-postgres-dev pg_isready -h localhost -U oiap -d oiap; do sleep 1; done' &&
  alembic upgrade head &&
  alembic current
```

A downgrade drops OIAP-owned tables. The initial downgrade retains the shared
vector extension.

### 3. Prepare the synthetic demo

Provision a development identity with a one-time password. The script applies
development and test safeguards, and the app requires a password change on
first login.

```bash
read -rsp "Synthetic bootstrap password: " OIAP_DEV_BOOTSTRAP_PASSWORD && echo
APP_ENV=development OIAP_DEV_BOOTSTRAP_PASSWORD="$OIAP_DEV_BOOTSTRAP_PASSWORD" \
  python -m vora_oiap.cli.bootstrap_dev_identity
unset OIAP_DEV_BOOTSTRAP_PASSWORD
```

Use the tenant identifier and email printed by the bootstrap script to sign in.
To try the full answer flow, configure `OPENAI_API_KEY` locally and seed the
synthetic corpus into the disposable database. The seeder writes to the
configured database and makes live embedding requests. It activates the fixed
synthetic corpus directly without a human approval decision. Use it only for
synthetic demo data. Normal HR answer requests also call the configured OpenAI
providers.

```bash
python -m vora_oiap.cli.seed_synthetic_hr
```

### 4. Run the application

From the repository root with the virtual environment active:

```bash
python -m uvicorn vora_oiap.main:app --reload
```

`python -m vora_oiap` starts the server on `127.0.0.1:8000` with fixed settings. It does not
read `UVICORN_*` environment variables; use the `uvicorn` command above for other options.

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
test -f .env || cp .env.example .env
npm run dev
```

Open the browser interface at [localhost:3000](http://localhost:3000). The API
defaults to `http://localhost:8000` and serves [interactive docs](http://localhost:8000/docs)
and the [OpenAPI schema](http://localhost:8000/openapi.json). For a different
backend, set `VITE_API_BASE_URL` and include the frontend origin in the
backend's `CORS_ORIGINS`. The readiness endpoint checks
configuration. Use the API and integration checks for dependency behavior.

## Current limitations

- **Identity and authorization.** The browser uses local accounts and sessions.
  Identity-challenge and invitation foundations exist, but the browser API
  currently exposes the local sign-in and password-change flow. Enterprise
  single sign-on, full user administration, and per-document authorization
  remain future work. The identity foundation still awaits production security
  testing.
- **Performance and readiness.** Retrieval uses an exact vector scan. The HR
  endpoint's rate limiter is in-process, with a default of five requests per
  client per minute per instance. AWS load and security testing remain pending.
  Current availability, backup, and incident response remain unverified.
- **Data and conversation.** The corpus is synthetic. Conversation history
  lasts only until the page state is reset. Retrieval context is scoped to
  one request.
- **Configuration.** `OPENAI_MAX_OUTPUT_TOKENS` appears in the environment
  example but is currently unused by application settings.

## Roadmap

The [enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md)
tracks the work toward governed production operation. Planned areas include
enterprise identity integration, approved real-document onboarding, distributed
rate limiting, broader office workflows, and human approval. LangGraph and the
Model Context Protocol (MCP) are design topics in the
[Phase 1 architecture](docs/architecture/hr-document-automation-phase1.md).

## Documentation

- **Design and planning.** [System architecture](docs/architecture/system-architecture.md),
  [initial architecture](docs/architecture/mvp-architecture.md),
  [initial implementation plan](docs/implementation/mvp-implementation-plan.md),
  and [framework application plan](docs/framework/framework-application-plan.md).
- **Architecture decisions.** [Vector storage](docs/decisions/ADR-001-vector-database.md),
  [HR retrieval](docs/decisions/ADR-002-hr-first-document-automation.md),
  [sessions](docs/decisions/ADR-003-authentication-and-session-management.md),
  [invitations and recovery](docs/decisions/ADR-004-user-invitation-and-account-recovery.md),
  and [transactional email](docs/decisions/ADR-005-amazon-ses-transactional-email.md).
- **Operations.** [Terraform](infra/terraform/README.md),
  [demo identity](docs/operations/production-demo-identity-runbook.md), and
  [demo password reset](docs/operations/production-demo-password-reset-runbook.md).
- **Policies and evidence.** [Technical references](docs/references.md),
  [governance adoption](docs/framework/agent-governance-adoption.md),
  [synthetic data](docs/synthetic-data-policy.md), and
  [development history](CHANGELOG.md).

## AI Usage

AI tools were used selectively during development, with maintainer review and
validation of AI-assisted changes before acceptance. AI agents working in this
repository follow [AGENTS.md](AGENTS.md).

## About Vora

Vora is an independent engineering portfolio brand created by Chathuranga Sudusinghe, focusing on applied AI, machine learning, and production-oriented software engineering.

Vora is not a registered company or commercial entity. Business environments and organizational scenarios represented in its projects are simulated for engineering and demonstration purposes.

The underlying software systems are real engineering implementations designed with production-oriented architecture, security, testing, scalability, maintainability, and cloud deployment practices.

## Contributing

Technical feedback and bug reports are welcome. External code contributions require separate signed terms before acceptance.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the branch flow, quality
requirements, pull request expectations, and data rules. Participation is
subject to the [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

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
