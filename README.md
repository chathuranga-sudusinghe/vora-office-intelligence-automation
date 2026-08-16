# Office Intelligence Automation Platform

The Office Intelligence Automation Platform (OIAP) is a company-facing AI engineering project intended to provide controlled internal knowledge retrieval and, in later approved phases, human-governed office automation workflows.

## Project status

Phase 0 is completed foundation work. It provides:

- a minimal FastAPI modular-monolith skeleton;
- typed configuration with Pydantic Settings;
- structured JSON-compatible application logging;
- safe request correlation IDs;
- health and configuration-only readiness endpoints;
- a consistent API error contract; and
- Pytest, Ruff, and MyPy quality configuration.

Phase 1 is now focused on an **HR Document Automation and Knowledge Agent**. Its PostgreSQL and pgvector database/document foundation provides validated database settings, a SQLAlchemy session boundary, Alembic migrations, initial document-lifecycle tables, repository contracts, and PostgreSQL implementations. Later controlled Phase 1 stages will add a governed synthetic HR metadata schema and corpus, validation and standardized Markdown, retrieval baselines, grounded RAG, LangGraph workflow orchestration, an OIAP MCP server, and human-in-the-loop (HITL) approval.

Document ingestion, retrieval, embedding-provider calls, RAG, LangGraph, MCP, HITL workflow execution, and the final PDF/form interface remain target capabilities, not currently implemented features. Phase 1 remains a FastAPI modular monolith; no microservice split is planned.

## Project status and data boundary

Current Phase 1 development will use clearly labelled synthetic HR documents only. No synthetic corpus has been generated yet, and no real company, employee, client, credential, or confidential data belongs in this repository. The synthetic sources will deliberately exercise the structure, metadata, access, approval, versioning, and ingestion rules intended for later approved real company documents.

Real company PDFs are a later controlled replacement, not a parallel development source. They must pass extraction, user review and correction, metadata and duplicate/version checks, sensitive-data and redaction checks, standardized-Markdown conversion, and human approval. Raw PDFs must never be sent directly to embeddings, and no source may enter active RAG retrieval without explicit human approval.

This foundation is not production-ready. The `/ready` endpoint confirms only that Phase 0 application configuration loaded successfully; it makes no database, vector-store, model, provider, or external-service readiness claim.

## Runtime

- Python 3.12
- FastAPI and Uvicorn
- Pydantic Settings
- PostgreSQL with the pgvector extension
- SQLAlchemy, Psycopg 3, Alembic, and pgvector-python
- Pytest, Ruff, and MyPy

The repository currently uses a Linux/WSL-style `.venv`. On another environment, create an equivalent Python 3.12 virtual environment using the platform's normal commands.

## Local setup

From WSL or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env` only for local development and change non-secret values as needed. Do not commit `.env` or credentials. `CORS_ORIGINS` is a JSON array; production origins require company confirmation.

## Local PostgreSQL and pgvector setup

Use PostgreSQL with the `vector` extension installed. One optional disposable local database command is:

```bash
docker run --rm --detach --name oiap-postgres-dev \
  --env POSTGRES_USER=oiap \
  --env POSTGRES_PASSWORD=change-me \
  --env POSTGRES_DB=oiap \
  --publish 5432:5432 \
  pgvector/pgvector:pg16
```

This is a development database only. Replace the example password in any persistent environment and keep credentials outside Git and logs. Set `DATABASE_URL` to a `postgresql+psycopg://` URL for that database.

Run migrations from the repository root:

```bash
alembic upgrade head
alembic current
alembic downgrade base
```

The initial downgrade removes OIAP-owned tables but deliberately retains the shared PostgreSQL `vector` extension. Re-run `alembic upgrade head` after a downgrade before using repository operations.

## Start the application

With the virtual environment active:

```bash
python -m uvicorn app.main:app --reload
```

Default endpoints:

- `GET http://127.0.0.1:8000/api/v1/health`
- `GET http://127.0.0.1:8000/api/v1/ready`

The API accepts a safe `X-Correlation-ID` request header or generates a UUID. Every response includes `X-Correlation-ID`. Correlation IDs support tracing only; they are not authentication or authorization values.

## Quality checks

With the virtual environment active, run:

```bash
python -m pytest
ruff check .
mypy app
```

Database integration tests require a disposable PostgreSQL database with pgvector and never substitute SQLite:

```bash
TEST_DATABASE_URL=postgresql+psycopg://oiap:change-me@localhost:5432/oiap_test \
  python -m pytest tests/integration/database
```

The integration suite upgrades and downgrades its configured database. Never point `TEST_DATABASE_URL` at a shared, development, staging, or production database.

On this repository's current WSL environment, the equivalent commands from PowerShell are:

```powershell
wsl bash -lc "cd /mnt/d/my_AI_projects/office-intelligence-automation-platform-oiap && .venv/bin/python -m pytest"
wsl bash -lc "cd /mnt/d/my_AI_projects/office-intelligence-automation-platform-oiap && .venv/bin/ruff check ."
wsl bash -lc "cd /mnt/d/my_AI_projects/office-intelligence-automation-platform-oiap && .venv/bin/mypy app"
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_NAME` | `office-intelligence-automation-platform-oiap` | Service identifier |
| `APP_ENV` | `development` | `development`, `test`, `staging`, or `production` |
| `APP_VERSION` | `0.1.0` | Semantic application version |
| `LOG_LEVEL` | `INFO` | Standard configured log level |
| `API_PREFIX` | `/api/v1` | Normalized API route prefix |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Explicit browser origins; wildcard is rejected |
| `DATABASE_URL` | Local PostgreSQL/Psycopg URL | Secret database connection URL; validated and redacted in settings output |
| `DATABASE_POOL_SIZE` | `5` | SQLAlchemy connection-pool size, from 1 to 50 |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `5` | PostgreSQL connection timeout, from 1 to 60 seconds |
| `EMBEDDING_DIMENSION` | `1536` | Expected future embedding dimension; each embedding set records and enforces its own value |

Settings are validated when the application is created. Invalid environment, version, log-level, prefix, CORS, PostgreSQL URL, pool, timeout, or embedding-dimension values fail clearly. Database credentials use a secret setting and SQLAlchemy hides query parameters; application logging does not serialize settings or connection URLs.

## Database-foundation limitations

- Application startup validates database configuration but does not connect or change the Phase 0 configuration-only `/ready` contract.
- The schema provides lifecycle states and repository-controlled approval/activation, not the future document workflow.
- Vectors are stored without an ANN index; no retrieval service or embedding provider exists yet.
- The vector column accepts dimensions required by versioned embedding sets; repository operations enforce exact dimension and document-version compatibility.
- Audit metadata is structured JSON only. Retention, tamper evidence, access policy, and export remain future governed decisions.
- Local Docker or native PostgreSQL setup does not establish production readiness, backup, recovery, security, or availability evidence.

## Architecture and governance references

- `docs/architecture/system-architecture.md`
- `docs/architecture/mvp-architecture.md`
- `docs/architecture/hr-document-automation-phase1.md`
- `docs/implementation/mvp-implementation-plan.md`
- `docs/framework/framework-application-plan.md`
- `docs/synthetic-data-policy.md`
- `docs/decisions/ADR-001-vector-database.md`
- `docs/decisions/ADR-002-hr-first-document-automation.md`

Later phases must continue to follow the baseline-first sequence, deterministic access filtering before LLM generation, evidence-grounded citations, human escalation, and the prohibition on autonomous risky actions.
