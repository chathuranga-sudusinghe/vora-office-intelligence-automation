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

Phase 1 is now focused on an **HR Document Automation and Knowledge Agent**. The immediate implementation step is the PostgreSQL and pgvector document foundation. Later controlled Phase 1 stages will add a governed synthetic HR metadata schema and corpus, validation and standardized Markdown, retrieval baselines, grounded RAG, LangGraph workflow orchestration, an OIAP MCP server, and human-in-the-loop (HITL) approval.

PostgreSQL, pgvector, document ingestion, RAG, LangGraph, MCP, HITL workflows, and the final PDF/form interface are target capabilities, not currently implemented features. Phase 1 remains a FastAPI modular monolith; no microservice split is planned.

## Project status and data boundary

Current Phase 1 development will use clearly labelled synthetic HR documents only. No synthetic corpus has been generated yet, and no real company, employee, client, credential, or confidential data belongs in this repository. The synthetic sources will deliberately exercise the structure, metadata, access, approval, versioning, and ingestion rules intended for later approved real company documents.

Real company PDFs are a later controlled replacement, not a parallel development source. They must pass extraction, user review and correction, metadata and duplicate/version checks, sensitive-data and redaction checks, standardized-Markdown conversion, and human approval. Raw PDFs must never be sent directly to embeddings, and no source may enter active RAG retrieval without explicit human approval.

This foundation is not production-ready. The `/ready` endpoint confirms only that Phase 0 application configuration loaded successfully; it makes no database, vector-store, model, provider, or external-service readiness claim.

## Runtime

- Python 3.12
- FastAPI and Uvicorn
- Pydantic Settings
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

Settings are validated when the application is created. Invalid environment, version, log-level, prefix, or CORS values fail clearly. Application logging does not serialize the settings or environment.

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
