# Changelog

All notable changes to OIAP are recorded here. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

A release is a stable version merged from `dev` to `main`. No release has been made yet, and the
first release is `v0.1.0`. The release rules are in
[CONTRIBUTING.md](CONTRIBUTING.md#changelog-and-releases).

Work merged to `main` before this changelog existed is recorded under
[Development history before the first release](#development-history-before-the-first-release),
grouped by milestone and dated by the last merge in each group. Those milestones are not releases
and have no version or tag.

## [Unreleased]

### Added

- Enterprise restructuring plan and reference register ([#89], issue [#88]).
- `AGENTS.md` as the single AI agent governance file ([#89]).
- This changelog, the release rules in `CONTRIBUTING.md`, and release convention sources
  RL-01 and RL-02 in `docs/references.md` ([#93], issue [#92]).
- Review-handling rule, root `tmp/` rule and protected-path list in `AGENTS.md`; `/tmp/` in
  `.gitignore`; adoption record in `docs/framework/agent-governance-adoption.md`
  ([#96], issue [#94]).
- Clause map, tool inventory, fresh-session check results and per-path verification in the
  adoption record; framework and GitHub sources IN-04 to IN-06 and GH-02 to GH-04, and
  unverified item UV-18, in `docs/references.md` (issue [#95]).
- `.github/CODEOWNERS` and weekly Dependabot updates for uv, npm, Docker and GitHub Actions, with
  the related rule in `CONTRIBUTING.md` (issue [#111]).
- CodeQL code scanning, a merge rule on `dev` for high and critical alerts in changed lines, and
  records of the first scan and the Git history scan in `docs/adoption.md` (issue [#123]).
- CI scans the backend image with Grype and checks the workflow files with zizmor. A new weekly
  workflow, `security-scan.yml`, scans the dependencies and a new image build (issue [#123]).
- CI measures backend and frontend test coverage and fails below the recorded minimums. Sign-in,
  permission and tenant isolation files have their own minimums. A frontend lint warning also fails
  CI (issue [#123]).
- Sign-in has its own request limit per client address, set by `LOGIN_RATE_LIMIT_REQUESTS` and
  `LOGIN_RATE_LIMIT_WINDOW_SECONDS` (issue [#129]).

### Changed

- `AGENTS.md` is rewritten for AI Agent Governance Framework v3.4.0, and `docs/adoption.md` records
  the four framework versions, rule coverage, repository settings and known gaps. The new
  rules apply from the effective date in that record (issue [#111]).
- `CONTRIBUTING.md` sets the review rules for a project with one maintainer and for contributors,
  and the first release is `v0.1.0` instead of 1.0.0 (issue [#111]).
- `README.md` has a contents list, one diagram and the adopted framework versions. Setup and test
  commands moved to `docs/development.md`, and implementation details to section 40 of
  `docs/architecture/system-architecture.md` (issues [#111] and [#119]).
- The central `.github` code of conduct and security policy replace `CODE_OF_CONDUCT.md` and
  `SECURITY.md`. `CONTRIBUTING.md` keeps only the OIAP rules (issue [#119]).
- AI guidance in `README.md` and `CONTRIBUTING.md` points to `AGENTS.md` ([#91], issue [#90]).
- `AGENTS.md` adoption accepted by the Owner; dependency guidance now points to
  `pyproject.toml` ([#96], issue [#94]).
- Aligned repository links and Terraform OIDC trust with the renamed repository,
  rebuilt the local Python environment, and clarified Vora's portfolio identity
  and AWS demo history ([#101], issue [#100]).
- Adopted a project-specific proprietary software license for eligible original OIAP material
  and aligned the README and contribution terms ([#103], issue [#102]).
- Reorganized the README around implementation status, architecture, deployment, and local setup.
- Moved the backend from `app/` to the installable `vora_oiap` package under `src/`, and the
  commands from `scripts/` into `vora_oiap.cli` and `vora_oiap.evaluation`, with no behavior
  change; `python -m vora_oiap` starts the local server (issue [#107]).
- Python dependencies are locked in `uv.lock` and installed with uv (D-29); the project is named
  `vora-oiap`, and the image installs the locked runtime dependencies only (issue [#107]).
- One CI workflow, `ci.yml`, replaces the orchestrator and its five reusable workflows. It pins
  every action to a full commit SHA, scans both lock files, builds the image without pushing it,
  and ends in the `CI gate` check that the branch rulesets require (issue [#107]).
- The backend runs on Python 3.15 and the frontend on Node.js 26 (D-40). All direct dependencies
  were at their latest stable versions on 2026-12-22, including SQLAlchemy 2.1, Vitest 5 and
  TypeScript 7, with no API or schema change ([#110], issue [#109]).
- Python code in `src` and `tests` is formatted with Ruff, and CI checks the formatting
  ([#110], issue [#109]).
- `AGENTS.md` and `docs/adoption.md` start a pilot that credits AI tools in commit messages, and
  `CONTRIBUTING.md` states what the review and approval record holds (issue [#121]).
- Database tests fail in CI when `TEST_DATABASE_URL` is missing. They start automatically on pull
  requests, after a short trial of an approval step (issue [#123]).

### Removed

- `AI_USAGE.md`, replaced by `AGENTS.md` ([#89]).
- The backend and frontend deployment workflows, the changed-path classifier and the
  task-definition renderer, with their tests. No workflow deploys until deployment returns under
  D-35 (issue [#107]).

### Fixed

- Links to the deleted `AI_USAGE.md` removed; `AGENTS.md` workflow links now point to
  `orchestrator.yml` ([#91], issue [#90]).
- Temporary sign-in locks count attempts consistently, restart the count after a lock ends, and keep
  existing sessions (issue [#129]).
- After a correct password, sign-in and password change recheck the credential before they continue.
  A password change also revokes sessions created while it runs (issue [#129]).
- Sign-in and existing sessions require an active tenant (issue [#129]).
- A log call with `exc_info=False` no longer raises an error in the JSON log formatter
  ([#110], issue [#109]).

## Development history before the first release

### Production custom domain (2026-09-17)

Released in [#81].

#### Added

- Production custom domain.

#### Fixed

- Authentication on the production custom domain and the legacy origin.

### Infrastructure as code and CI orchestration (2026-09-14)

#### Added

- Reusable CI orchestration, with dependencies declared in `pyproject.toml` ([#68]).
- Terraform foundation and production inventory ([#70]).
- Terraform bootstrap and adoption of the production infrastructure ([#72]).
- Safe manual production deployment trigger ([#78]).

#### Changed

- Branding aligned with Vora Technologies ([#66]).
- Least-privilege production deployments restored ([#74]).

#### Fixed

- GitHub OIDC subjects aligned with the Vora template ([#76]).

### Authentication, RBAC and identity (2026-09-04)

#### Added

- Authentication and role-based access control foundation ([#54]).
- Production demo identity provisioning and password reset ([#56], [#58]).
- User invitation, recovery and SES architecture ([#60]).
- One-time passcode challenge foundation ([#62]).
- Invitation and activation services ([#64]).

### Responsive interface redesign (2026-08-27)

#### Changed

- Responsive user interface and theme redesign ([#52]).

### AWS deployment and public demo (2026-08-21)

#### Added

- Repository prepared for public release ([#32]).
- Backend Docker configuration ([#34]).
- Synthetic HR corpus seed command ([#36]).
- Backend deployment to AWS with GitHub Actions ([#42]).
- Automated frontend deployment in production ([#44]).
- Public demo rate limiting ([#46]).
- Conversational HR chat interface ([#48]).
- Public AWS demo documentation ([#50]).

#### Changed

- AWS RDS database configuration ([#38]).
- Improved seed failure diagnostics ([#40]).

### HR document pipeline and grounded RAG (2026-08-17)

#### Added

- PostgreSQL and pgvector document foundation ([#4]).
- Branch-aware GitHub Actions workflow ([#6]).
- HR document schema and validation ([#8]).
- Standardized HR Markdown renderer ([#10]).
- HR approval and publication foundation ([#12]).
- HR chunking, embedding and semantic retrieval foundations ([#14], [#16], [#18]).
- Grounded HR RAG answer layer ([#20]).
- OpenAI LLM and embedding providers ([#22], [#24]).
- HR RAG evaluation baseline ([#26]).
- HR RAG API endpoint and frontend ([#28], [#30]).

#### Changed

- Phase 1 aligned with HR document automation ([#3]).

### Project foundation (2026-08-06)

#### Added

- Project foundation, architecture, MVP governance and MVP implementation plan ([#1]).
- Phase 0 project and quality foundation ([#2]).

[Unreleased]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/compare/main...dev

[#1]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/1
[#2]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/2
[#3]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/3
[#4]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/4
[#6]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/6
[#8]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/8
[#10]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/10
[#12]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/12
[#14]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/14
[#16]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/16
[#18]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/18
[#20]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/20
[#22]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/22
[#24]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/24
[#26]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/26
[#28]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/28
[#30]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/30
[#32]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/32
[#34]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/34
[#36]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/36
[#38]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/38
[#40]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/40
[#42]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/42
[#44]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/44
[#46]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/46
[#48]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/48
[#50]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/50
[#52]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/52
[#54]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/54
[#56]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/56
[#58]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/58
[#60]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/60
[#62]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/62
[#64]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/64
[#66]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/66
[#68]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/68
[#70]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/70
[#72]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/72
[#74]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/74
[#76]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/76
[#78]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/78
[#81]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/81
[#88]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/88
[#89]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/89
[#90]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/90
[#91]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/91
[#92]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/92
[#93]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/93
[#94]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/94
[#95]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/95
[#96]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/96
[#100]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/100
[#101]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/101
[#102]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/102
[#103]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/103
[#107]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/107
[#109]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/109
[#110]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/pull/110
[#111]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/111
[#119]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/119
[#121]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/121
[#123]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/123
[#129]: https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/129
