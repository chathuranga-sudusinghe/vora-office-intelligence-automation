# Contributing to OIAP

Thank you for your interest in the Office Intelligence Automation Platform
(OIAP). This is a maintainer-run project, so please open an issue to discuss a
change before investing significant effort in it.

External code contributions require separate signed terms before acceptance. See
[License](#license).

## Development Model

Work flows through short-lived branches and pull requests:

1. **Feature branch** — branch from `dev` and name the branch
   `<type>/issue-<number>-<topic>`.
2. **Pull request to `dev`** — open a pull request targeting `dev` when the
   change is complete and its checks pass.
3. **Validation and review** — automated checks run on the pull request, and
   the change is reviewed as described in [Review](#review).
4. **`dev` to `main`** — stable, validated changes are promoted from `dev` to
   `main` in a separate pull request. `main` is intended to stay releasable.

Do not push directly to `dev` or `main`.

## Development Setup

See [`README.md`](README.md) for runtime requirements, virtual environment
setup, database and pgvector setup, environment configuration, and how to start
the application. Setup instructions are not duplicated here, so that they do
not drift out of step with the README.

Database integration tests require a disposable PostgreSQL database configured
through `TEST_DATABASE_URL`. That database is upgraded and downgraded by the
test suite, so it must never point at a shared, development, staging, or
production database.

## Quality Requirements

Run the relevant checks locally before opening a pull request, and make sure
they pass.

Backend, from the repository root after `uv sync --locked`:

```bash
uv run --no-sync pytest --ignore=tests/integration/database
uv run --no-sync ruff check .
uv run --no-sync ruff format --check src tests
uv run --no-sync mypy
```

Frontend, from the `frontend/` directory:

```bash
npm test
npm run lint
npm run typecheck
npm run build
```

Run the backend checks for any change under `src/`, `tests/`, or
`migrations/`, and the frontend checks for any change under `frontend/`. A
change that touches both needs both.

New behaviour needs tests. Fixed bugs need a test that fails without the fix.

## Pull Requests

A pull request should have:

- **Focused scope** — one logical change. Split unrelated work into separate
  pull requests.
- **A clear title and description** — what changed, why, and anything a
  reviewer should look at closely.
- **An issue reference** — use `Refs #<number>` without closing keywords. The
  maintainer closes the issue after checking its acceptance criteria.
- **Relevant tests** — covering the new or changed behaviour.
- **No unrelated changes** — no drive-by reformatting, dependency bumps, or
  refactors that are not part of the stated scope.
- **No secrets or private data** — no credentials, API keys, tokens, real
  company or personal data, or machine-specific local paths.
- **Documentation updates where behaviour changes** — if a change alters
  configuration, an endpoint, a command, or a documented limitation, update the
  affected documentation in the same pull request.

Dependabot pull requests need no issue, project branch name or changelog line. They need the same
checks, review and approval. The release pull request summarizes them in the changelog.

## Review

OIAP currently has one maintainer. Before a merge, the final diff needs a read-only review by at
least one AI tool that took no part in the change, passing checks, and the maintainer's recorded
approval. Human review is optional for the maintainer's own changes. The maintainer can also add a
second AI tool or a human review. Both are optional.

A change by another contributor needs a human review by a qualified person who did not implement
it. This will apply to every change when OIAP becomes a team project.

After a material change, the review, the affected checks and the approval are repeated. AI review
and human review are recorded separately.

## Changelog and Releases

`main` receives only stable releases. Today no workflow deploys: a merge to `main` runs the
[CI workflow](.github/workflows/ci.yml) only. The promotion process in D-35 of the
[enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md) is updated
under issue #106 before `v0.1.0`. The [changelog](CHANGELOG.md) records each release so it can be
traced and audited.

- **First release:** no release has been made yet. The first release is `v0.1.0`. It is made when
  the v0.1.0 scope and acceptance criteria in issue #106 are met and the Owner approves the exact
  release candidate.
- **`v1.0.0`** follows when its scope in issue #106 is met, including the production readiness gate
  (PRD).
- **Every pull request to `dev`** adds a line under `Unreleased` in `CHANGELOG.md`, in the
  matching group (Added, Changed, Deprecated, Removed, Fixed, Security), with its pull
  request and issue links. Documentation-only and internal changes are included. Dependabot
  pull requests also target `dev`, but they need no changelog line. The release pull request
  summarizes them.
- **Every release pull request from `dev` to `main`** moves the `Unreleased` entries to a new
  version heading with the release date (`YYYY-MM-DD`) and adds its comparison link at the
  bottom of the file.
- **Versions** follow Semantic Versioning. Before 1.0.0, a minor version can contain incompatible
  changes, and the changelog names them. From 1.0.0, versions are measured against the public API
  declared in the release notes (the HTTP API and documented configuration): MAJOR for
  incompatible changes, MINOR for backward-compatible capabilities or deprecations, and PATCH for
  backward-compatible fixes.
- **After the release merges**, the Owner tags the `main` commit `vX.Y.Z` and creates the
  GitHub release from its changelog entry. Contributors and AI agents do not create tags or
  releases.

## AI-Assisted Contributions

AI assistance is permitted. AI agents follow the rules in [AGENTS.md](AGENTS.md).

You are responsible for any code you submit: understand it, test it, and be able
to explain why it is correct. Unreviewed generated output is not an acceptable
contribution, and AI-assisted work is held to exactly the same quality and
security standards as everything else.

## Data Policy

Public contributions must use synthetic or approved non-sensitive data only.

Do not add real company documents, employee or customer data, personal data, or
confidential internal material to this repository, including in tests, fixtures,
examples, and screenshots. Synthetic content should be clearly identifiable as
synthetic.

## Security

Do not report a suspected vulnerability in a public issue or pull request. See
[`SECURITY.md`](SECURITY.md) for the private reporting process and the current
security expectations.

## Code of Conduct

Participation in this project is subject to the
[`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

## License

Technical feedback and bug reports are welcome. Follow [SECURITY.md](SECURITY.md) for
private vulnerability reporting.

Before accepting a new external original contribution, OIAP requires a written
assignment of the applicable copyright economic rights in that contribution to
Chathuranga Sudusinghe. The contributor and Chathuranga Sudusinghe must both sign
the assignment before acceptance. The assignment preserves contributor attribution
and applicable moral rights and excludes third-party and pre-existing material.
Contributors must comply with the applicable licensing obligations for any
third-party material they submit.

See [LICENSE](LICENSE) for the terms governing eligible original OIAP material.
Separately licensed material remains subject to its own terms and notices.
