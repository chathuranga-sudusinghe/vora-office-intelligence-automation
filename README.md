<h1 align="center">V O R A</h1>

<p align="center">
  <strong>Office Intelligence Automation Platform</strong><br>
  Applied AI · Governed Knowledge Retrieval · Intelligent Automation
</p>

The Office Intelligence Automation Platform (OIAP) answers human resources (HR) questions from
approved company documents. Supported answers cite their sources, and the Vora assistant says so when
the evidence is insufficient. All documents in this repository are synthetic.

## Contents

- [Overview](#overview) and [implemented capabilities](#implemented-capabilities)
- [Architecture](#architecture) and [HR retrieval and cited answers](#hr-retrieval-and-cited-answers)
- [Security, data, and human oversight](#security-data-and-human-oversight)
- [AWS deployment and CI/CD](#aws-deployment-and-cicd)
- [Testing and evaluation](#testing-and-evaluation)
- [Technology stack and repository layout](#technology-stack-and-repository-layout)
- [Local setup](#local-setup)
- [Current limitations](#current-limitations), [roadmap](#roadmap),
  [engineering and governance](#engineering-and-governance), and [documentation](#documentation)
- [About Vora](#about-vora), [contributing](#contributing), and [license](#license)

## Overview

OIAP is maintained by [Chathuranga Sudusinghe](https://github.com/chathuranga-sudusinghe). Its first
workspace is **HR Knowledge**. A user signs in, asks a question about a topic such as leave or remote
work, and opens **Sources** to see the document title and section behind the answer.

OIAP has no release yet and is not a running service. The first release, `v0.1.0`, is in progress. It
adds a public demo and a chat agent, and runs the application on Amazon Web Services (AWS).

| State | Evidence |
| --- | --- |
| Implemented | Sign-in, HR retrieval within one tenant, answers with checked citations, and document lifecycle services |
| Checked in CI | Backend and frontend tests, migrations and retrieval on PostgreSQL with pgvector, container build, image scan, dependency scan, and workflow check |
| Shown earlier | A demo of the HR flow ran on AWS. The AWS account it used is retired. See the [development history](CHANGELOG.md#development-history-before-the-first-release). |
| Planned | A public demo and a chat agent in `v0.1.0`. See the [roadmap](#roadmap). |

## Implemented capabilities

- **HR workspace.** Sign-in, session restoration, password change at the first sign-in, logout, and a
  chat interface with a Sources panel for each answer. The interface shows separate messages for
  insufficient evidence, rate limiting and other errors.
- **Document lifecycle.** Application services validate documents, record approval decisions and
  publish eligible versions. PostgreSQL stores documents, versions, chunks and embeddings separately.
- **Retrieval and answers.** The application searches the active documents of the signed-in user's
  tenant and answers from the evidence it finds. OpenAI provides the embeddings and the answers. Tests
  use deterministic providers.
- **Backend and identity.** A FastAPI application with typed configuration, request correlation IDs,
  safe error messages, server-side sessions and permission checks.

## Architecture

The React interface calls a FastAPI backend. The backend separates HTTP
[routes](src/vora_oiap/api/router.py), [services](src/vora_oiap/services/),
[repositories](src/vora_oiap/repositories/) and [model providers](src/vora_oiap/providers/).

### How it works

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

The [current implementation](docs/architecture/system-architecture.md#40-current-implementation)
section of the architecture document has the diagrams for the
[application structure](docs/architecture/system-architecture.md#401-application-structure),
[sign-in](docs/architecture/system-architecture.md#403-sign-in-and-authorization),
[earlier AWS demo](docs/architecture/system-architecture.md#404-aws-history) and
[CI](docs/architecture/system-architecture.md#405-continuous-integration).

## HR retrieval and cited answers

Retrieval uses only active documents of the signed-in user's tenant and orders their text sections by
similarity to the question. The answer must cite the sections it used. An answer that cites an unknown
source is rejected, and an answer without a citation becomes an insufficient-evidence result.

The citation check confirms that each cited source was retrieved for the question. It does not prove
that every claim in the answer is true. See the [retrieval service](src/vora_oiap/services/hr_retrieval.py),
the [answer service](src/vora_oiap/services/hr_rag.py) and the
[detailed rules](docs/architecture/system-architecture.md#402-documents-retrieval-and-answers).

## Security, data, and human oversight

- The server takes the tenant from the signed-in session and checks the HR permission before
  retrieval. Retrieved text is treated as untrusted evidence.
- Passwords are hashed with Argon2id. Sessions use an `HttpOnly` cookie, with trusted-origin and
  cross-site request forgery (CSRF) checks for signed-in operations such as password change.
- Documents and evaluation questions are synthetic, under the
  [synthetic data policy](docs/synthetic-data-policy.md).
- The publication service requires a recorded approval before a document version becomes active. The
  [synthetic seed command](src/vora_oiap/cli/seed_synthetic_hr.py) skips this step and is for demo data
  only.
- Report vulnerabilities privately, as the central
  [security policy](https://github.com/chathuranga-sudusinghe/.github/blob/dev/SECURITY.md)
  describes. No release is supported yet, so reports apply to the current `dev` branch.

## AWS deployment and CI/CD

The [CI workflow](.github/workflows/ci.yml) runs on every pull request to `dev` and `main`, and on
every push to these branches. All jobs must pass before a merge. The workflow uses no secrets or cloud
credentials.

No workflow deploys OIAP today. The [Terraform configuration](infra/terraform/README.md) describes the
earlier AWS demo. The new deployment for `v0.1.0` is planned on
[VORA Platform Infrastructure](https://github.com/chathuranga-sudusinghe/vora-platform-infrastructure)
in [issue #106](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/106).

## Testing and evaluation

CI covers linting, type checks, backend and frontend tests, database migrations, a container build, an
image scan, a dependency scan and a workflow check. Database tests run on a disposable PostgreSQL
database with pgvector. CI fails when test coverage falls below a
[recorded minimum](docs/adoption.md#coverage-and-lint) or the frontend linter reports a warning.

The [evaluation harness](src/vora_oiap/evaluation/) scores retrieval and citations on four synthetic
documents and twelve questions. CI runs it with deterministic providers, so it checks the pipeline and
not the quality of a live model. No accuracy, load or performance result is claimed.

The [development guide](docs/development.md#checks) lists the commands for each check.

## Technology stack and repository layout

| Path | Purpose |
| --- | --- |
| [`src/vora_oiap/`](src/vora_oiap/) | Backend: Python 3.15, FastAPI, SQLAlchemy and Psycopg |
| [`src/vora_oiap/providers/`](src/vora_oiap/providers/) | Interfaces for the model providers, with OpenAI and deterministic versions |
| [`src/vora_oiap/evaluation/`](src/vora_oiap/evaluation/) | Synthetic documents, questions and scoring |
| [`src/vora_oiap/cli/`](src/vora_oiap/cli/) | Setup and operations commands |
| [`frontend/`](frontend/) | Browser interface: React, TypeScript, Vite and Node.js 26 |
| [`migrations/`](migrations/) | Alembic migrations for PostgreSQL with pgvector |
| [`tests/`](tests/) | Unit, API and database tests |
| [`infra/terraform/`](infra/terraform/README.md) | Terraform from the earlier AWS setup |
| [`Dockerfile`](Dockerfile), [`.github/`](.github/) | Container image, CI, code ownership and dependency updates |
| [`docs/`](docs/) | Architecture, decisions, development, operations and governance |

## Local setup

Use Linux or Windows Subsystem for Linux (WSL). Follow the [development guide](docs/development.md) to:

1. [Install the backend](docs/development.md#1-install-the-backend) with Python 3.15 and uv 0.13.
2. [Create a disposable database](docs/development.md#2-create-a-disposable-database) with Docker.
3. [Prepare the synthetic demo](docs/development.md#3-prepare-the-synthetic-demo) and its user.
4. [Run the application](docs/development.md#4-run-the-application), then open
   [localhost:3000](http://localhost:3000).

Answering questions needs an OpenAI API key and makes paid requests.

## Current limitations

- Users have local accounts only. There is no enterprise single sign-on, user administration screen
  or access control for each document.
- Retrieval compares the question with every eligible vector of the tenant and has no minimum
  relevance threshold. The rate limit is counted separately in each running instance.
- Conversation history is lost when the page is reloaded, and each question is answered on its own.
- Production security, load, backup, recovery and incident response have not been tested. Do not
  expose the API to an untrusted network.
- OIAP is a portfolio project without any commitment to availability, support, maintenance or response
  times.

## Roadmap

1. Replace the CI and CD workflows with new quality gates, and define the `v0.1.0` acceptance criteria.
2. Add the Claude model provider and a LangGraph chat agent with read-only tools, and evaluate the
   agent. Chat history is deleted when the session expires.
3. Add a demo session without sign-in, first-administrator setup and invitations.
4. Build the AWS infrastructure and one container setup for local use and AWS. Publishing
   **`v0.1.0`** then starts the deployment, which waits for approval and is followed by live checks.
5. For **`v1.0.0`**, add access control for each document, new HR documents, the full workflow for
   signed-in users, measured retrieval quality, staging and tested recovery.

[Issue #106](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/106)
tracks this work. Enterprise identity and Microsoft 365 integration come later. These and real HR data
are outside both releases. See the
[enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md).

## Engineering and Governance

| Framework | Adoption status | Approved version |
| --- | --- | --- |
| [AI Agent Governance Framework](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework) | In force since 2026-12-28, with [known gaps](docs/adoption.md#known-gaps) | v3.4.0 |
| [Centralized Repository Governance](https://github.com/chathuranga-sudusinghe/.github/blob/dev/GOVERNANCE.md) | Adopted as a pinned requirement | v1.4.0 |
| [AI/ML Engineering Framework](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework) | Adopted as a pinned requirement. Evidence is not mapped yet. | v3.0.0 |
| [VORA Platform Infrastructure](https://github.com/chathuranga-sudusinghe/vora-platform-infrastructure) | Adopted as the base for the AWS deployment. Not used yet. | v1.0.0 |

The [adoption record](docs/adoption.md) holds the exact commits, the requirements that apply and the
acceptance. AI agents follow [AGENTS.md](AGENTS.md), and the review rules are in
[CONTRIBUTING.md](CONTRIBUTING.md#review).

## Documentation

- **Architecture:** [system architecture](docs/architecture/system-architecture.md),
  [HR document automation](docs/architecture/hr-document-automation-phase1.md) and the
  [initial architecture](docs/architecture/mvp-architecture.md)
- **Decisions:** [vector storage](docs/decisions/ADR-001-vector-database.md),
  [HR retrieval](docs/decisions/ADR-002-hr-first-document-automation.md),
  [sessions](docs/decisions/ADR-003-authentication-and-session-management.md),
  [invitations and recovery](docs/decisions/ADR-004-user-invitation-and-account-recovery.md) and
  [transactional email](docs/decisions/ADR-005-amazon-ses-transactional-email.md)
- **Planning:** [enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md),
  [initial implementation plan](docs/implementation/mvp-implementation-plan.md) and
  [framework application plan](docs/framework/framework-application-plan.md)
- **Development:** [development guide](docs/development.md), [frontend guide](frontend/README.md) and
  [changelog](CHANGELOG.md)
- **Operations of the earlier demo:** [Terraform guide](infra/terraform/README.md),
  [demo identity](docs/operations/production-demo-identity-runbook.md) and
  [demo password reset](docs/operations/production-demo-password-reset-runbook.md)
- **Evidence and policies:** [reference register](docs/references.md),
  [adoption record](docs/adoption.md) and [synthetic data policy](docs/synthetic-data-policy.md)

## About Vora

Vora is an independent engineering portfolio brand created by Chathuranga Sudusinghe, focusing on applied AI, machine learning, and production-oriented software engineering.

Vora is not a registered company or commercial entity. Business environments and organizational scenarios represented in its projects are simulated for engineering and demonstration purposes.

The underlying software systems are real engineering implementations designed with production-oriented architecture, security, testing, scalability, maintainability, and cloud deployment practices.

## Contributing

Technical feedback and bug reports are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the branch
flow and pull request rules, and the central
[Code of Conduct](https://github.com/chathuranga-sudusinghe/.github/blob/dev/CODE_OF_CONDUCT.md). External code
contributions need separate signed terms before acceptance.

## License

Eligible original OIAP material is covered by the [Proprietary Software License — All Rights
Reserved](LICENSE). It is available for technical inspection and engineering evaluation under
applicable law and the GitHub Terms of Service. Separately licensed material keeps its own terms.

OIAP is a sole-owned project with respect to its original material. Chathuranga Sudusinghe has
confirmed ownership of the copyright economic rights in that material. External original
contributions require a written assignment of the applicable copyright economic rights to
Chathuranga Sudusinghe, signed by both parties. The terms are in
[CONTRIBUTING.md](CONTRIBUTING.md#license).
