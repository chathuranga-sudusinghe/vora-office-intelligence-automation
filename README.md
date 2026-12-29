<h1 align="center">V O R A</h1>

<p align="center">
  <strong>Office Intelligence Automation Platform</strong><br>
  Applied AI · Governed Knowledge Retrieval · Intelligent Automation
</p>

The Office Intelligence Automation Platform (OIAP) answers human resources (HR) questions from
approved company documents. Supported answers cite their sources, and the Vora assistant says so when
the evidence is insufficient. All documents in this repository are synthetic.

## Status

OIAP has no release yet and is not a running service. The first release, `v0.1.0`, is in progress.

| Status | What it covers |
| --- | --- |
| Implemented | Sign-in, HR retrieval within one tenant, answers with checked citations, and document lifecycle services |
| Checked in CI | Backend and frontend tests, migrations and retrieval on PostgreSQL with pgvector, container build, and dependency scan |
| Shown earlier | A demo of the HR flow ran on Amazon Web Services (AWS). The AWS account it used is retired. See the [development history](CHANGELOG.md#development-history-before-the-first-release). |
| Planned | A public demo and a chat agent in `v0.1.0`. See the [roadmap](#roadmap). |

## How it works

A user signs in, asks a question about a topic such as leave or remote work, and opens **Sources** to
see the document title and section behind the answer.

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

The citation check confirms that each cited source was retrieved for the question. It does not prove
that every claim in the answer is true. The
[current implementation](docs/architecture/system-architecture.md#40-current-implementation) section
of the architecture document covers the application structure, sign-in, AWS history and CI.

## Security and data

- The server takes the tenant from the signed-in session and checks the HR permission before
  retrieval. Retrieved text is treated as untrusted evidence.
- Passwords are hashed with Argon2id. Sessions use an `HttpOnly` cookie, with trusted-origin and
  cross-site request forgery (CSRF) checks for signed-in operations such as password change.
- Documents and evaluation questions are synthetic, under the
  [synthetic data policy](docs/synthetic-data-policy.md).
- Report vulnerabilities privately, as [SECURITY.md](SECURITY.md) describes.

## Technology

| Area | Technologies |
| --- | --- |
| Backend, in [`src/vora_oiap/`](src/vora_oiap/) | Python 3.15, FastAPI, SQLAlchemy, Psycopg |
| Frontend, in [`frontend/`](frontend/) | React, TypeScript, Vite, Node.js 26 |
| Data and AI | PostgreSQL with pgvector, Alembic [migrations](migrations/), OpenAI APIs behind provider interfaces |
| Delivery | [Docker](Dockerfile), [GitHub Actions](.github/workflows/ci.yml), [Terraform](infra/terraform/README.md) from the earlier AWS setup |

## Quick start

The [development guide](docs/development.md) lists the requirements and explains each step: install
the dependencies, start a disposable PostgreSQL database, create a synthetic user, and run the
backend and frontend. Answering questions needs an OpenAI API key and makes paid requests.

## Testing and evaluation

[CI](.github/workflows/ci.yml) runs on every pull request to `dev` and `main`, and all jobs must pass
before a merge. The [evaluation harness](src/vora_oiap/evaluation/) scores retrieval and citations on
four synthetic documents and twelve questions. CI runs it with deterministic providers, so it checks
the pipeline and not the quality of a live model. No accuracy, load or performance result is claimed.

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

## Limitations

- Users have local accounts only. There is no enterprise single sign-on, user administration screen
  or access control for each document.
- Retrieval compares the question with every eligible vector of the tenant and has no relevance limit.
  The rate limit is counted separately in each running instance.
- Conversation history is lost when the page is reloaded, and each question is answered on its own.
- Production security, load, backup and recovery have not been tested.

## Roadmap

- **`v0.1.0`:** the application on AWS, a demo session without sign-in, and a LangGraph chat agent
  with read-only tools. [Issue #106](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/106) tracks the work.
- **`v1.0.0`:** access control for each document, the full workflow for signed-in users, measured
  retrieval quality, staging and tested recovery.
- **Later:** enterprise identity and Microsoft 365 integration. These and real HR data are outside
  both releases. See the [enterprise restructuring plan](docs/implementation/enterprise-restructuring-plan.md).

## Documentation

- **Architecture:** [system architecture](docs/architecture/system-architecture.md) and
  [decision records](docs/decisions/)
- **Development:** [development guide](docs/development.md) and [changelog](CHANGELOG.md)
- **Operations of the earlier demo:** [Terraform guide](infra/terraform/README.md) and
  [runbooks](docs/operations/)
- **Evidence:** [reference register](docs/references.md) and [adoption record](docs/adoption.md)

## About Vora

Vora is an independent engineering portfolio brand created by Chathuranga Sudusinghe, focusing on applied AI, machine learning, and production-oriented software engineering.

Vora is not a registered company or commercial entity. Business environments and organizational scenarios represented in its projects are simulated for engineering and demonstration purposes.

The underlying software systems are real engineering implementations designed with production-oriented architecture, security, testing, scalability, maintainability, and cloud deployment practices.

## Contributing

Technical feedback and bug reports are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the branch
flow and pull request rules, and the [Code of Conduct](CODE_OF_CONDUCT.md). External code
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
