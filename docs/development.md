# Development guide

How to set up OIAP locally, run it with synthetic data and run the checks. The branch flow, review
rules and pull request expectations are in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Requirements

- Linux or Windows Subsystem for Linux (WSL)
- Python 3.15
- [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.13. CI uses 0.13.12. The project
  does not accept 0.14, so install a 0.13 version instead of the latest one.
- Node.js 26
- PostgreSQL with pgvector. The example in step 2 runs it in Docker.

Commands start at the repository root unless noted.

## Local setup

### 1. Install the backend

```bash
uv python install 3.15
uv sync --locked
source .venv/bin/activate
test -f .env || cp .env.example .env
```

`uv python install 3.15` installs Python for your user only and leaves the system Python unchanged.
[`uv sync --locked`](https://docs.astral.sh/uv/concepts/projects/sync/) creates `.venv` with the
runtime and development dependencies from `uv.lock` and installs `vora-oiap` in editable mode. The
activated shell shows `(vora-oiap)`.

Set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` in the local `.env` to match your
database. The defaults match the example in step 2. All settings are defined in
[config.py](../src/vora_oiap/core/config.py), and [`.env.example`](../.env.example) shows the common
ones. `OPENAI_MAX_OUTPUT_TOKENS` appears in the example, but the application does not read it yet.

### 2. Create a disposable database

Use Docker Engine 28.0.0 or newer. The example
[publishes the port on the loopback address](https://docs.docker.com/engine/network/port-publishing/#publishing-ports),
so that only your computer can reach it. In older releases, other computers on the same network
segment could also reach it.

The example uses the same pgvector version as [CI](../.github/workflows/ci.yml). `change-me` is a
placeholder for local use only.

```bash
docker run --rm --detach --name oiap-postgres-dev \
  --env POSTGRES_USER=oiap \
  --env POSTGRES_PASSWORD=change-me \
  --env POSTGRES_DB=oiap \
  --publish 127.0.0.1:5432:5432 \
  pgvector/pgvector:1.0.0-pg16

# Wait up to 60 seconds for PostgreSQL, then run the migrations.
timeout 60 bash -c 'until docker exec oiap-postgres-dev pg_isready -h localhost -U oiap -d oiap; do sleep 1; done' &&
  alembic upgrade head &&
  alembic current
```

Check that `.env` points to the disposable database before you run a migration. A downgrade drops
the tables that OIAP owns. The downgrade of the first migration keeps the shared vector extension.

### 3. Prepare the synthetic demo

Create a development user with a one-time password. The command runs only when `APP_ENV` is
`development` or `test`, and the application asks for a new password at the first sign-in.

```bash
read -rsp "Synthetic bootstrap password: " OIAP_DEV_BOOTSTRAP_PASSWORD && echo
APP_ENV=development OIAP_DEV_BOOTSTRAP_PASSWORD="$OIAP_DEV_BOOTSTRAP_PASSWORD" \
  python -m vora_oiap.cli.bootstrap_dev_identity
unset OIAP_DEV_BOOTSTRAP_PASSWORD
```

Sign in with the tenant identifier and email that the command prints.

To try the full answer flow, set `OPENAI_API_KEY` in the local `.env` and load the synthetic
documents:

```bash
python -m vora_oiap.cli.seed_synthetic_hr
```

This command writes to the configured database and makes paid OpenAI embedding requests. It activates
a fixed set of synthetic documents without a human approval decision, so use it for synthetic demo
data only. Each HR question also calls the OpenAI APIs.

### 4. Run the application

Start the backend with the virtual environment active:

```bash
python -m uvicorn vora_oiap.main:app --reload
```

`python -m vora_oiap` also starts the server on `127.0.0.1:8000`, with fixed settings. It does not
read `UVICORN_*` environment variables, so use the `uvicorn` command for other options.

In a second terminal, start the frontend:

```bash
cd frontend
npm ci
test -f .env || cp .env.example .env
npm run dev
```

| Address | Content |
| --- | --- |
| [localhost:3000](http://localhost:3000) | Browser interface |
| [localhost:8000/docs](http://localhost:8000/docs) | Interactive API documentation |
| [localhost:8000/openapi.json](http://localhost:8000/openapi.json) | OpenAPI schema |

To use a different backend, set `VITE_API_BASE_URL` in `frontend/.env` and add the frontend origin to
`CORS_ORIGINS` in the backend `.env`. Values that start with `VITE_` are visible in the browser, so
never put a secret in them. The readiness endpoint checks the configuration only, not the database
or OpenAI.

## Checks

Backend, from the repository root after `uv sync --locked`:

```bash
uv run --no-sync pytest --ignore=tests/integration/database
uv run --no-sync ruff check .
uv run --no-sync ruff format --check src tests
uv run --no-sync mypy
uv run --no-sync zizmor --offline --strict-collection .github/workflows
```

[zizmor](https://docs.zizmor.sh/usage/) checks the workflow files for security problems without
network access. CI also scans the backend image, and a weekly workflow repeats the dependency and
image scans.

Frontend, from `frontend/`:

```bash
npm run test:coverage
npm run lint
npm run typecheck
npm run build
```

Database tests need a separate disposable PostgreSQL and pgvector database. The tests read
`TEST_DATABASE_URL` from the shell, not from `.env`, and are skipped without it, except in CI, where
they fail. This example adds a separate database to the container from step 2:

```bash
docker exec oiap-postgres-dev createdb -U oiap oiap_test
TEST_DATABASE_URL=postgresql+psycopg://oiap:change-me@localhost:5432/oiap_test \
  uv run --no-sync pytest tests/integration/database
```

The backend coverage minimum needs the results of all backend tests. With the same
`TEST_DATABASE_URL`, run:

```bash
TEST_DATABASE_URL=postgresql+psycopg://oiap:change-me@localhost:5432/oiap_test \
  uv run --no-sync coverage run -m pytest
uv run --no-sync coverage report
```

CI also checks a separate minimum for the sign-in, permission and tenant isolation files. The list
is in the database job of the [CI workflow](../.github/workflows/ci.yml).

The database tests upgrade and downgrade the schema, so `TEST_DATABASE_URL` must never point to a
shared, development, staging or production database.
