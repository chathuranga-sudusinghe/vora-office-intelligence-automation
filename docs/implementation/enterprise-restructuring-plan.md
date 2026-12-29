# OIAP enterprise restructuring plan

**Status: Reviewed by the Owner on 2026-12-06.** This plan records how the Office Intelligence
Automation Platform (OIAP) could evolve from the HR retrieval demonstration
into a secure enterprise agentic AI platform integrated with Microsoft 365. Individual decisions
are recorded in [Decision record](#16-decision-record): 38 accepted and one deferred (D-37).
Capabilities described here are Target design until built and checked; nothing in this plan is
implemented by being written here.

Tracking issue: #88. Evidence base: branch `dev` at commit
`98b211b38c9fe2001b2fd896d36cae81d192ed6b`. Line numbers refer to that commit,
where the backend package was `app/`; links use its current location, `src/vora_oiap/`
(D-39). Links to the workflows and CI scripts removed in issue #107 point to that commit.
External sources
and their verification dates are in the [reference register](../references.md). The independent
review and its disposition are in [Review record](#20-review-record).

## Contents

- [Identifier key](#identifier-key)

1. [Scope and method](#1-scope-and-method)
2. [Current state](#2-current-state)
3. [Gaps and risks](#3-gaps-and-risks)
4. [Patterns from Vora AIP](#4-patterns-from-vora-aip)
5. [Capabilities to preserve](#5-capabilities-to-preserve)
6. [Target architecture](#6-target-architecture)
7. [Microsoft Graph and Entra ID integration](#7-microsoft-graph-and-entra-id-integration)
8. [Security boundaries and external writes](#8-security-boundaries-and-external-writes)
9. [Module structure](#9-module-structure)
10. [Database and workflow requirements](#10-database-and-workflow-requirements)
11. [AWS deployment and cost drivers](#11-aws-deployment-and-cost-drivers)
12. [Public demo access](#12-public-demo-access)
13. [Production readiness](#13-production-readiness)
14. [Verification strategy and measures](#14-verification-strategy-and-measures)
15. [Roadmap](#15-roadmap)
16. [Decision record](#16-decision-record)
17. [Proposed issues and ADRs](#17-proposed-issues-and-adrs)
18. [Documents to revise](#18-documents-to-revise)
19. [Assumptions and unverified items](#19-assumptions-and-unverified-items)
20. [Review record](#20-review-record)

## Identifier key

Short identifiers used in this plan and in the [reference register](../references.md):

| Identifier | Full name | Example | Defined in |
|---|---|---|---|
| P0–P8, P4a, PD, PRD | Roadmap phase; PD is the Public Demo phase, PRD the Production Readiness phase | P4a (Phase 4a: Entra ID sign-in) | [Roadmap](#15-roadmap) |
| G1–G13 | Gap in the current system | G8 (Gap 8: demo shares the system with future tenants) | [Gaps and risks](#3-gaps-and-risks) |
| DA1–DA4 | Demo Access risk | DA1 (Demo Access risk 1: shared account) | [Current demo access](#121-current-demo-access) |
| D-01–D-40 | Decision | D-23 (Decision 23: demo data placement) | [Decision record](#16-decision-record) |
| R01–R14 | Review finding from the first independent review | R01 (Review finding 1: SharePoint permissions) | [Review record](#20-review-record) |
| DM01–DM12 | Demo review finding from the follow-up independent review | DM03 (Demo review finding 3: demo budget) | [Follow-up review](#201-follow-up-review-public-demo-access) |
| FR01–FR14 | Final review finding from the final independent review | FR05 (Final review finding 5: demo origin trust) | [Final review](#202-final-review) |
| RR01–RR14 | Readiness review finding from the production readiness review | RR04 (Readiness review finding 4: recovery) | [Readiness review](#203-readiness-review) |
| CR01–CR13 | Closing review finding from the closing independent review | CR06 (Closing review finding 6: demo input) | [Closing review](#204-closing-review) |
| TT, EG, RC, FT | Named roadmap gates: test-tenant gate, egress gate, real-content gate, first-tenant launch gate | FT (first-tenant launch gate) | [Roadmap](#15-roadmap) |
| ADR-001–ADR-018 | Architecture Decision Record; 001–005 are accepted, 006 onward are proposed | ADR-016 (Architecture Decision Record 16: public demo) | 001–005: [docs/decisions](../decisions/); 006–018: [Proposed issues and ADRs](#17-proposed-issues-and-adrs) |
| MS, AWS, PG, PY, GH, OA, EU, IN | Reference sources: Microsoft, Amazon Web Services, PostgreSQL, Python packaging (uv), GitHub, OpenAI, European Union law, internal Vora repositories | PG-02 (PostgreSQL source 2: privileges) | [Reference register](../references.md) |
| UV | Unverified item: a fact the plan relies on that has not been checked against a source | UV-10 (Unverified item 10: demo disclosure rules) | [Reference register](../references.md) |

## 1. Scope and method

The plan covers architecture, integration design, security boundaries, sequencing and the
decisions needed before implementation. It changes no code, schema, dependency, infrastructure
or CI configuration.

Status terms follow the AI Agent Governance Framework v3.4.0 (core §8.1): **Implemented** (code
exists), **Locally validated**, **CI validated**, **Measured**, **Deployment code present**,
**Actually deployed**, **Production-validated** and **Target design**. No check was run while
writing this plan, so no capability is described here as validated.

Vora AIP (`vora-academic-intelligence-platform`) is used as a design reference. Its own
production plan (`docs/project-plan.md` at commit `7e73c59`, "Current status") lists the
LangGraph assistant, retrieval, approval workflow, PostgreSQL rebuild, worker separation, model
gateway, work queue and row-level security as Target design. The same status table (lines
613–617) lists as implemented only a MySQL schema from a coursework design (to be replaced), a
FastAPI records application, server-side sessions, an eight-template rule-based Text-to-SQL
module and the uv project files. None of the patterns below is implemented in AIP, so they are
reasoned designs to be proven in OIAP, not reusable working code.

## 2. Current state

```mermaid
flowchart LR
    B["Browser: React + TypeScript"] -->|HTTPS| CF["CloudFront"]
    CF -->|"default: static bundle"| S3["S3 frontend bucket"]
    CF -->|"/api/*"| ALB["Application Load Balancer"]
    ALB --> API["ECS Fargate service<br/>desired count 1<br/>FastAPI modular monolith"]
    API --> RDS[("RDS PostgreSQL + pgvector")]
    API -->|"embeddings and answers"| OAI["OpenAI API"]
    SM["Secrets Manager"] -.-> API
    GH["GitHub Actions orchestrator<br/>main push after gate,<br/>or manual dispatch on main"] -->|OIDC| ECR["ECR"] --> API
```

| Capability | Status | Evidence at `98b211b` |
|---|---|---|
| Grounded HR answers: question embedding, pgvector cosine search, bounded context, model answer, explicit insufficient-evidence result | Implemented. Deployment reported in [README.md](../../README.md); the deployed revision was not verified for this plan | [hr_rag.py](../../src/vora_oiap/services/hr_rag.py), [hr_retrieval.py](../../src/vora_oiap/services/hr_retrieval.py), [embeddings.py](../../src/vora_oiap/repositories/postgres/embeddings.py), [hr_rag route](../../src/vora_oiap/api/routes/hr_rag.py) |
| Citation check: every recognized citation marker (`[S<number>]`) must refer to a supplied prompt source; an answer with no recognized marker returns the insufficient-evidence result. This is a source-level invariant, not a check that the text supports the answer | Implemented | [hr_rag.py](../../src/vora_oiap/services/hr_rag.py) lines 66, 228–253 and 283–322 |
| Retrieval filters: tenant, active version, active embedding set, embedding model, model version, dimension and version consistency | Implemented. No filter for the caller's document access (G1) | [embeddings.py](../../src/vora_oiap/repositories/postgres/embeddings.py) lines 115–124 |
| Document lifecycle services: validation, standardized Markdown, chunking, embedding sets, eligibility and approval decisions | Implemented as services; no document administration API route | [documents.py](../../src/vora_oiap/models/documents.py), [document_validation.py](../../src/vora_oiap/services/document_validation.py), [hr_publication.py](../../src/vora_oiap/services/hr_publication.py) |
| Synthetic seed | Implemented. Rerun-safe for a complete corpus; writes active versions and chunks directly, outside the approval path | [seed_synthetic_hr.py](../../src/vora_oiap/cli/seed_synthetic_hr.py) lines 107–137; [corpus.py](../../src/vora_oiap/evaluation/corpus.py) lines 55–105 |
| Tenants, departments, users, roles, permissions, role assignments | Implemented | [0002_identity_rbac_foundation.py](../../migrations/versions/0002_identity_rbac_foundation.py) |
| Repository tenant scoping | Implemented for identity lookups. Document repository reads and writes by UUID without a tenant argument (G11) | [identity.py](../../src/vora_oiap/repositories/postgres/identity.py) lines 110–122; [documents.py](../../src/vora_oiap/repositories/postgres/documents.py) lines 50–76 |
| Opaque server-side sessions, CSRF, Argon2id, first-login password change, one-time codes, invitations and activation | Implemented | [ADR-003](../decisions/ADR-003-authentication-and-session-management.md), [ADR-004](../decisions/ADR-004-user-invitation-and-account-recovery.md), [authentication.py](../../src/vora_oiap/services/authentication.py) |
| Permission (`hr_chat.use`) and tenant check before retrieval | Implemented | [hr_rag route](../../src/vora_oiap/api/routes/hr_rag.py) lines 116–134; rate limiter attached at lines 91–96 |
| Model and embedding provider interfaces with deterministic test providers; output token cap | Implemented. Client built with SDK default timeout and retries (G2) | [llm.py](../../src/vora_oiap/providers/llm.py), [openai_llm.py](../../src/vora_oiap/providers/openai_llm.py) lines 87 and 112–116 |
| Rate limit on the answer endpoint | Implemented, held in process memory; the module states the limitation | [rate_limit.py](../../src/vora_oiap/core/rate_limit.py) lines 1–12 |
| Audit events | Implemented for invitation and activation events only | [invitations service](../../src/vora_oiap/services/invitations.py) lines 130, 173, 229 and 250; [invitations repository](../../src/vora_oiap/repositories/postgres/invitations.py) lines 255–262 |
| Amazon SES for system email | Accepted provider decision; no application adapter yet | [ADR-005](../decisions/ADR-005-amazon-ses-transactional-email.md) |
| Deterministic retrieval evaluation with synthetic cases | Implemented; configured to run in CI | [vora_oiap/evaluation](../../src/vora_oiap/evaluation/), [_rag-ci.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_rag-ci.yml) |
| CI with a fail-closed quality gate; OIDC deployment on qualifying `main` pushes and on manual dispatch from `main` | Deployment code present | [orchestrator.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/orchestrator.yml) lines 3–19, [_deploy-backend.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_deploy-backend.yml) |
| Terraform for CloudFront and S3 (with `/api/*` forwarded to the ALB), ALB, ECS service (desired count 1, up to 200% during deployment), DNS, certificates and deployment roles | Deployment code present; the RDS and IAM modules are placeholders | [frontend module](../../infra/terraform/modules/frontend/main.tf) lines 32–78, [service.tf](../../infra/terraform/modules/backend/service.tf) lines 5–11, [rds module](../../infra/terraform/modules/rds/README.md) |
| Python dependencies | Runtime list and a `dev` extra in `pyproject.toml`; CI installs `-e ".[dev]"`; the image installs runtime dependencies only. Replaced by `uv.lock` and `uv sync --locked` in issue #107 (D-29) | [pyproject.toml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/pyproject.toml) lines 5–30, [_backend-ci.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_backend-ci.yml) line 22, [Dockerfile](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/Dockerfile) lines 10–14 |
| Public demo access | One deterministic demo identity provisioned by hand; live use unverified; see section 12.1 | [production_demo_identity.py](../../src/vora_oiap/services/production_demo_identity.py) |
| LangGraph, MCP, work queue, workers, model gateway, row-level security, LangSmith, Anthropic, Microsoft Graph, Entra ID | Not present. [ADR-002](../decisions/ADR-002-hr-first-document-automation.md) lines 23–34 records LangGraph and an OIAP MCP server as Phase 1 targets | No occurrence in `src/` or `migrations/` |

The layering (`api`, `services`, `domain`, `repositories` with PostgreSQL implementations, and
`providers`) already separates business rules from frameworks and providers. The integration
work below extends that structure; it does not require a rewrite.

## 3. Gaps and risks

| ID | Severity | Finding | Evidence | Proposed correction |
|---|---|---|---|---|
| G1 | High | Retrieval has lifecycle and vector-compatibility filters but no filter for the caller's document access. Access rules are validated at ingestion only. | [hr_documents.py](../../src/vora_oiap/schemas/hr_documents.py) line 112; [document_validation.py](../../src/vora_oiap/services/document_validation.py) lines 115 and 131; [embeddings.py](../../src/vora_oiap/repositories/postgres/embeddings.py) lines 115–124 | Access descriptor per document version, filtered in SQL before ranking, with negative tests for every access level |
| G2 | High | Model calls have an output token cap but no explicit timeout, request deadline, retry policy or cost budget; the SDK defaults are unverified (UV-02) | [openai_llm.py](../../src/vora_oiap/providers/openai_llm.py) lines 87 and 112–116 | A model gateway that sets these in one place |
| G3 | Medium | The rate limit is per process, so it multiplies with each added task | [rate_limit.py](../../src/vora_oiap/core/rate_limit.py) lines 1–12 | Shared counter in PostgreSQL, or a load-balancer or WAF rule, before running more than one task |
| G4 | Medium | Audit events cover invitation and activation only; answers and retrieval are not audited | [invitations service](../../src/vora_oiap/services/invitations.py) lines 130, 173, 229 and 250 | Redacted audit events for each answer, retrieval and administrative action |
| G5 | Medium | Runtime and migrations read the same database setting; one secret is listed. This is a configuration pattern; the identity used by each live process was not verified (UV-14) | [infra/terraform/README.md](../../infra/terraform/README.md) line 112 | Separate owner, migration and runtime roles |
| G6 | Medium | The ECS task has a public IP and its security group allows all IPv4 egress | [service.tf](../../infra/terraform/modules/backend/service.tf) line 36; [load_balancing.tf](../../infra/terraform/modules/backend/load_balancing.tf) lines 57–60 | Private subnets with an egress allow-list before any runtime holds Microsoft Graph credentials |
| G7 | Medium | Architecture documents and ADR-002 describe a pre-implementation design, including LangGraph and an OIAP MCP server in Phase 1 | [system-architecture.md](../architecture/system-architecture.md) sections 1, 7, 15.1 and 27; [ADR-002](../decisions/ADR-002-hr-first-document-automation.md) lines 23–34; [hr-document-automation-phase1.md](../architecture/hr-document-automation-phase1.md) | New ADRs amend ADR-002; documents revised in place (section 18) |
| G8 | High | The public demonstration is built around one deterministic account (live use unverified), and would share one service, database and model budget with any future enterprise tenant | Single ECS service and RDS instance; section 12.1 | Anonymous demo sessions in a separate demo runtime and database (section 12) before enterprise or real data |
| G9 | Low | RDS is not managed by Terraform | [rds module](../../infra/terraform/modules/rds/README.md) | Import RDS before database role changes |
| G10 | Low | `SECURITY.md` states that OIAP is not a deployed service; README line 339 names retired workflows; README line 547 says there is no manual deployment entry point | [SECURITY.md](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/53b017d50d19893fa44f392096c4def649b3aeb5/SECURITY.md) lines 5–13; [README.md](../../README.md) | Correct the statements |
| G11 | Medium | Document repository operations take a UUID without a tenant argument, so tenant isolation depends on callers | [documents.py](../../src/vora_oiap/repositories/postgres/documents.py) lines 50–76 | Tenant-scoped signatures, tenant-consistent foreign keys and row-level security (phase 2) |
| G12 | Low | The synthetic seed writes active versions outside the approval path | [corpus.py](../../src/vora_oiap/evaluation/corpus.py) lines 55–105 | Keep it limited to synthetic tenants; real and SharePoint content must use the approval path |
| G13 | High | The ALB is internet-facing with HTTP open to all IPv4 addresses, and CloudFront reaches it over HTTP only, so the origin can be called directly and edge-to-origin traffic is unencrypted | [load_balancing.tf](../../infra/terraform/modules/backend/load_balancing.tf) lines 12–17 and 69; [frontend module](../../infra/terraform/modules/frontend/main.tf) lines 32–45 | Restrict the origin to CloudFront and use HTTPS to the origin (D-34) before the demo launch |

## 4. Patterns from Vora AIP

AIP status is taken from AIP's own plan. Each row is a proposed decision for OIAP.

| Pattern | AIP status | OIAP today | Proposed OIAP decision | Phase |
|---|---|---|---|---|
| Separate web, assistant and executor runtimes | Target design | One process | Add a worker for ingestion and synchronization first; add an executor only with the first external write | 3 and 6 |
| Read-only assistant tools and restricted execution credentials | Target design | Retrieval is read-only; one database setting | Separate database roles; separate Microsoft Graph read and write registrations and token custody (section 7.6) | 2, 4a and 6 |
| LangGraph stateful orchestration | Accepted design, not built | Linear answer pipeline; ADR-002 targets LangGraph in Phase 1 | Defer until the first interruptible multi-step workflow (draft, approve, send); ADR-013 amends ADR-002 | 6 |
| Persistent human approval with PostgreSQL checkpoints | Target design | Approval tables for documents and users | Adopt with LangGraph; approvals stay in OIAP tables and checkpoints hold references only | 6 |
| Durable work queue with leases, heartbeats and recovery | Rules accepted, not built | None | PostgreSQL queue using `FOR UPDATE SKIP LOCKED` (PG-03, unverified), claim tokens and leases; no message broker until measurements require one | 3 |
| Idempotency and duplicate-execution prevention | Target design | Seed is rerun-safe; no external writes exist | Idempotency keys on proposals and approvals; dispatch intent recorded before each external call; uncertain outcomes never retried automatically (section 8.2) | 3 and 6 |
| Central model gateway | Target design | Provider interfaces with an output cap | Wrap the existing interfaces with timeouts, deadlines, retries, budgets and an outbound field allow-list; turn off SDK retries | 1 |
| Bounded retries, circuit breaker, controlled fallback | Rules accepted, not built | SDK defaults | Timeouts and retries in phase 1; a shared circuit breaker once more than one task runs; fall back to an explicit "try later" result, never to an unevaluated provider | 1 and 3 |
| Governed Text-to-SQL with fixed templates and a read-only role | Implemented (MySQL, eight templates) | Not applicable yet | Defer until a structured business dataset exists; never model-written SQL | 8 |
| Tenant isolation with PostgreSQL row-level security | Target design | Identity lookups tenant-scoped; document repository is not (G11) | Row-level security with non-owner runtime roles, tenant-consistent foreign keys and transaction-local tenant context (section 10) | 2 |
| Pydantic validation of inputs, tool arguments, tool results and model output | Target design | API and document schemas | Extend to model output and Microsoft Graph payloads; reject invalid data rather than repair it | 1 and 4 |
| Data minimization for model calls | Target design | Bounded context only | Field allow-lists per call type in the gateway | 1 |
| Audit, observability, security testing, evaluation | Partly designed | Invitation and activation audit | Audit every answer and Graph call; OpenTelemetry and CloudWatch first; LangSmith not used now; reconsidered at phase 6 under D-13, and any adoption needs separate dependency and provider approval | 1 onward |
| Regression, held-out and fault-injection evaluation | Target design | Deterministic CI evaluation | Add a held-out split, evaluations with real models run by the project owner, and fault-injection tests | 1 and 3 |
| Retention, deletion, backup, recovery, rollback | Target design | Not defined per store | Required by the real-content gate (section 15) | Before real content |
| Database checks in CI started only by hand (AIP decision D11) | Accepted | Run on relevant pull requests | Kept automatic on relevant pull requests with disposable synthetic databases (D-18) | 0 |

AIP's academic data model, OULAD import, MySQL history, `src/` package move and single-provider
decision are not carried over.

## 5. Capabilities to preserve

1. The grounded answer contract: cited identifiers restricted to the bounded prompt sources,
   the insufficient-evidence result returned as a normal response, and curated error messages.
2. The publication rule: only an approved version can be activated for retrieval
   ([hr_publication.py](../../src/vora_oiap/services/hr_publication.py) lines 171–202). Requiring approval
   before chunking and embedding is PROPOSED for SharePoint candidates (section 7.4). The
   synthetic seed exception (G12) is not extended to any other content.
3. Embedding-set versioning and the lifecycle and vector-compatibility filters in retrieval.
4. Tenant-scoped identity lookups, including the ADR-004 rule against unscoped email lookups.
5. Opaque server-side sessions, CSRF protection and Argon2id. Entra ID sign-in joins this session
   model instead of moving tokens into the browser.
6. Provider interfaces and deterministic test providers, which keep CI free of network access
   and keys.
7. The fail-closed CI quality gate and OIDC-only AWS access.
8. The ADR-005 decision to use Amazon SES for system email, kept separate from user-mailbox
   actions through Microsoft Graph. The SES adapter itself is still to be built.

## 6. Target architecture

One codebase and one image, deployed as a modular monolith. Additional ECS services start the
same package with a different entry point and task role, and exist only where a security or
operational boundary requires them.

```mermaid
flowchart LR
    U["Employee browser"] -->|HTTPS| CF["CloudFront"]
    CF -->|"/api/*"| WEB
    ENTRA["Microsoft Entra ID"] <-->|"OIDC authorization code + PKCE"| WEB

    subgraph AWS["AWS: existing account and region"]
        WEB["web service<br/>FastAPI API, sessions, RBAC,<br/>approval screens, synchronous answers"]
        WRK["worker service (phase 3)<br/>ingestion, SharePoint delta sync,<br/>embedding; Graph read identity"]
        EXE["executor service (phase 6)<br/>approved writes only;<br/>Graph write client; no model access"]
        GW["model gateway (library)<br/>timeouts, deadline, retries,<br/>budget, outbound allow-list"]
        EG["egress control<br/>allow-listed destinations per runtime"]
        subgraph PG["RDS PostgreSQL + pgvector"]
            CORE[("identity, tenants, RBAC")]
            KN[("documents, versions, access,<br/>chunks, embeddings")]
            Q[("jobs, drafts, approvals,<br/>dispatch records, checkpoints")]
            AUD[("audit events")]
        end
        SM["Secrets Manager and KMS"]
    end

    WEB --> CORE & KN & Q & AUD
    WEB --> GW
    WRK --> KN & Q & AUD
    WRK --> GW
    EXE --> Q & AUD
    GW --> EG
    WRK --> EG
    EXE --> EG
    EG -->|"allow-listed fields only"| LLM["Model provider<br/>OpenAI today"]
    EG -->|"read"| GRAPH["Microsoft Graph and<br/>SharePoint download hosts"]
    EG -->|"approved write"| GRAPH
    SM -.-> WEB & WRK & EXE
```

Properties of the target design:

- The model never decides authorization. Tenant, permission and document-access checks run in
  SQL and domain code before content reaches the gateway; approval binding and the
  dispatch-time recheck run in the executor, which holds no model credentials.
- HR answers stay synchronous in the web service. Queued work is limited to ingestion,
  synchronization and approved execution.
- Credentials follow the runtime: the Graph write client's tokens can be decrypted only by the
  executor, and the model key never reaches the executor (section 7.6).
- Each runtime is enabled only after its egress and credential design is tested (section 15).
- PostgreSQL carries the queue, checkpoints, approvals and audit records until measurements show
  a need for another store.
- MCP is not used inside the monolith. The in-process MCP server in
  [system-architecture.md](../architecture/system-architecture.md) section 15.1 and ADR-002
  adds a protocol layer without an isolation benefit. An MCP adapter is considered only if
  external agent clients need governed access to OIAP tools (ADR-015 amends ADR-002).

## 7. Microsoft Graph and Entra ID integration

All Graph references are to the v1.0 endpoint.

### 7.1 Adapter boundary

```mermaid
flowchart TB
    subgraph Core["Core: no Microsoft imports"]
        SVC["services: ingestion, retrieval,<br/>drafting, approvals"]
        PORTS["ports: DocumentSource, MailReader, MailSender,<br/>CalendarReader, CalendarWriter, IdentityProvider"]
        SVC --> PORTS
    end
    subgraph MS["vora_oiap/integrations/microsoft"]
        AUTH["token providers<br/>delegated and app-only"]
        HTTP["Graph client: paging, delta, 410 resync,<br/>429 and backoff, error mapping"]
        ADP["SharePoint, Outlook mail,<br/>Outlook calendar, Entra adapters"]
        ADP --> HTTP --> AUTH
    end
    PORTS -. implemented by .-> ADP
    FAKE["deterministic test adapters"] -. implement .-> PORTS
```

Services work with OIAP-owned Pydantic models (for example `ExternalDocument`,
`MailMessageSummary`, `DraftMessage` and `AccessDescriptor`). Graph response bodies stay inside
the adapter package.

### 7.2 Verified platform behavior and design consequences

Each row is backed by an entry in the [reference register](../references.md).

| Platform behavior | Design consequence |
|---|---|
| The SharePoint and OneDrive Selected scopes support delegated and application modes; consent alone grants no access until a resource is explicitly assigned | The ingestion identity uses a Selected scope assigned only to the approved HR site or library |
| `driveItem` delta pages with `@odata.nextLink` until an `@odata.deltaLink`; `token=latest` returns a current link; the listed least-privileged application permission is `Files.Read.All` | Store a delta link per drive. Whether a Selected assignment covers delta is unverified (UV-07) and is tested first |
| Delta can return `410 Gone` with a `Location` link that starts a full enumeration | The client handles a full resync; the source is quarantined until it completes (section 7.4) |
| Tracking sharing changes through delta uses `Prefer` headers (`deltashowsharingchanges` with `deltashowremovedasdeleted` and `deltatraversepermissiongaps`), and correct permission processing requires `Sites.FullControl.All` | A complete SharePoint permission mirror needs a high-privilege grant. It is not part of the default design (D-19) |
| Listing a `driveItem`'s permissions returns all sharing permissions only to an item owner; a non-owner sees only the permissions that apply to itself | A read identity cannot build a complete access list from this call |
| Downloading content returns `302 Found` to a preauthenticated URL that can expire within minutes; the host is not fixed in the documentation (UV-09) | Egress design must allow the download path without opening general internet access (D-15) |
| Creating a mailbox draft requires `Mail.ReadWrite`; `message: send` and `sendMail` require `Mail.Send` and return `202 Accepted`, which does not confirm completed processing | Drafts are held in OIAP and sent with `sendMail`; no mailbox draft is created (section 8.2) |
| The sent copy in Sent Items may not appear immediately after sending | A missing Sent Items copy is not evidence that a send failed |
| RBAC for Applications in Exchange Online scopes application mail and calendar access to selected mailboxes and replaces Application Access Policies; Entra and Exchange grants combine; changes take 30 minutes to 2 hours to apply | Prefer delegated access. Application access, if needed, uses Exchange scopes and no tenant-wide Entra `Mail.*` or `Calendars.*` grant; allowed and denied mailboxes are tested |
| `calendar: getSchedule`: least-privileged delegated permission `Calendars.ReadBasic`; application supported; `availabilityViewInterval` 5 to 1440 minutes; error when a slot exceeds 1000 entries | Availability lookup runs delegated with `Calendars.ReadBasic` |
| `findMeetingTimes`: least-privileged delegated permission `Calendars.Read.Shared`; application not supported | Meeting suggestions run as the signed-in user with a separately consented scope |
| Event creation accepts a client `transactionId` to reduce duplicate creation on retries | The approval identifier becomes the `transactionId`; treated as retry deduplication only and tested separately |
| Teams messages: delegated `ChatMessage.Send` and `ChannelMessage.Send` are supported; application permission only for migration | Teams is deferred to P8 (D-16); delegated send is evaluated first if the Owner proceeds |
| Throttled requests return `429`, normally with `Retry-After`; batch items are throttled individually | Honour `Retry-After`; when absent, bounded exponential backoff with jitter; retry failed batch items individually; all within the request deadline |
| Paging requires following the full `@odata.nextLink`; for directory resources, custom request headers must be added again on each page request | Page links are opaque; required headers are reapplied |
| Change-notification subscriptions expire and need renewal; lifecycle notifications signal possible missed changes | Delta polling first; notifications later as a latency improvement, always with delta catch-up |
| An ID token omits the `groups` claim when a user belongs to more than 200 groups | OIAP authorization uses Entra app roles, not group claims |
| The authorization code flow with PKCE is recommended for all client types | A server-side confidential client with PKCE; tokens never reach the browser |

### 7.3 Operations and permissions

Separate app registrations for read and write keep consent and revocation independent. Each
operation is listed with the least-privileged permission documented for it. The first versions
act only on the signed-in user's own mailbox and calendar (D-33); shared mailboxes, other users'
calendars and send-as rights need a separate decision with their own permissions and tests.

| Operation | Mode | Permission | Runtime | Phase |
|---|---|---|---|---|
| Sign-in | Delegated (OpenID Connect) | `openid`, `profile`, `email`; app roles mapped to OIAP roles | web | P4a |
| Mail metadata summary | Delegated | `Mail.ReadBasic` | web | P5 |
| Mail body summary (only if approved) | Delegated | `Mail.Read` | web | P5 |
| Availability | Delegated | `Calendars.ReadBasic` | web | P7 |
| Meeting suggestions | Delegated | `Calendars.Read.Shared` | web | P7 |
| Send approved mail from the user's own mailbox | Delegated through the write client | `Mail.Send` | executor | P6 |
| Reconcile an unresolved send (Sent Items read, by an authorized person) | Delegated through the read client | `Mail.ReadBasic` | web | P6 |
| Create approved event in the user's own calendar | Delegated through the write client | Least-privileged permission unverified (UV-08) | executor | P7 |
| SharePoint ingestion | Application | Selected scope with explicit site or library assignment | worker | P4 |
| SharePoint permission mirroring | Application | `Sites.FullControl.All` for permission processing | Not planned (D-19) | — |

`offline_access` is requested only by the write client, whose tokens the executor uses after
approval. The sign-in and read clients act only during the user's request.

### 7.4 SharePoint governed corpus

- **Mode A, governed corpus (proposed first).** SharePoint is a content source. Files enter
  OIAP as candidate versions and pass the existing validation, standardized Markdown and human
  approval before indexing. Access is governed by OIAP access descriptors assigned at approval,
  not by mirrored SharePoint permissions (D-19).
- **Source quarantine (fail closed).** A source and all its documents are excluded from
  retrieval when any of these hold: the last successful synchronization is older than the
  freshness limit; a `410` full resynchronization is running; the identity has lost access
  (`403` or `404` on the drive); a synchronization failed; or the delta checkpoint could not be
  saved. A deleted or moved-out file is excluded on the next synchronization. Eligibility is
  restored only when a synchronization completes and its checkpoint and the source's eligibility
  are committed in one transaction.
- **Changed content.** A changed SharePoint file becomes a new candidate version and needs a new
  approval; the previously approved version stays retrievable only while its source is eligible.
- **Candidate isolation.** A SharePoint candidate that has not been approved never becomes
  retrievable, tested in P4.
- **Mode B, live permission-trimmed search.** Retrieval over whatever each user can currently
  see in Microsoft 365, evaluated at P8 only if Mode A cannot meet demand. Any Mode B design keeps
  OIAP document approval as a prerequisite (D-32): a negative test shows that unapproved items are
  never retrievable. Changing this policy needs a new ADR approved by the Owner.

### 7.5 Sign-in flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as OIAP web
    participant E as Entra ID
    participant DB as PostgreSQL
    B->>W: start sign-in (company identifier)
    W->>E: authorize (code, PKCE, state, nonce)
    E-->>B: redirect with code
    B->>W: callback (code, state)
    W->>W: check state
    W->>E: token request (confidential client, verifier)
    E-->>W: ID token
    W->>W: library validation: signature, issuer, audience, expiry, nonce
    W->>DB: resolve tenant binding by tid; refuse unknown
    W->>DB: resolve user by tenant and oid; refuse disabled
    W->>DB: create opaque session (existing session table)
    W-->>B: session cookie and CSRF token
```

- Token validation uses a maintained library and runs before any tenant or account lookup. The
  full list of required checks is to be confirmed from the Entra OpenID Connect documentation
  (UV-06).
- An Entra tenant identifier (`tid`) maps to an OIAP tenant through an approved binding. An
  unknown `tid` is refused.
- Users are matched on `(tenant_id, entra_oid)`, not on email. Disabled OIAP accounts are
  refused even when Entra accepts the user.
- Entra app roles are inputs to OIAP's own role and permission tables, which stay authoritative.
- Sign-in mode is a per-tenant setting (D-31). Demo and synthetic OIAP tenants use local sign-in.
  Enterprise tenants use Entra ID only, after P4a passes, plus one break-glass local administrator
  account protected by multi-factor authentication, with every use audited and its access
  reviewed quarterly.
- The app registration is single-tenant (D-10): it trusts one organization's Entra directory,
  which may cover several of its departments.

### 7.6 Delegated token custody

- Each app registration (sign-in, read, write) has its own client secret or certificate, and
  each stored refresh token records tenant, user, client and resource.
- Tokens are encrypted with a KMS key per client. The web service can decrypt only the read
  client's tokens; the executor only the write client's tokens; the worker uses app-only
  credentials and decrypts no delegated tokens.
- **Write consent handoff.** The write client's consent is requested when a user first submits
  a write for approval, not at sign-in:
  1. The web service starts the request with state, nonce and PKCE, and records a handoff row
     bound to the session, tenant, user (`oid`) and write client.
  2. The web service receives the callback, checks state, and stores the authorization code
     encrypted with the write client's KMS key. Its key policy allows the web service to encrypt
     but not decrypt.
  3. The executor redeems the code at once with the write client's credential and the PKCE
     verifier, checks that the returned `tid` and `oid` match the handoff row, and stores the
     refresh token encrypted with the same key. On any mismatch or delay beyond the code's
     lifetime, the handoff fails and the user is asked again.
  4. The web service never holds the write client's secret or a decryptable write token.
- A token lookup must match tenant, user, client and resource; any mismatch fails.
- Queued work fails closed when, at dispatch time, the user has signed out, the session has
  expired, consent was revoked or the account is disabled. Pending approvals are invalidated
  and the user must authorize again.

## 8. Security boundaries and external writes

### 8.1 Boundaries

| Boundary | Rule | Enforcement |
|---|---|---|
| The model cannot write | No process holding the model key can decrypt write-client tokens or use the executor database role | Task roles, KMS key policies, database roles |
| The executor does not call the model | No model key; egress limited to Entra and Microsoft Graph | Task role and egress allow-list |
| Approval is exact | Bound to tenant, requester, approver, Graph actor (user and client), mailbox or calendar, recipients or target, immutable payload digest and expiry | Approval table constraints; digest recomputed by the executor |
| Authority at dispatch | Requester and approver authority, account state and token validity rechecked in the dispatch transaction | Executor SQL and token store |
| One effect per approval | Unique dispatch record per approval; mail never retried after an uncertain outcome; event retries bounded and deduplicated by `transactionId` | Executor and reconciliation (section 8.2) |
| Credential isolation | Token decryption separated by client and runtime | Section 7.6 |
| Untrusted content | Document and email text is data, kept out of system instructions; tool calls are allow-listed and read-only; drafts are shown in full to the approver; links and attachments are not followed automatically | Gateway prompt builder, tool registry, interface |
| Outbound data | An allow-list of fields per call type; email content minimized before model calls; dropped fields counted in audit | Gateway |
| Tenant isolation | Tenant-scoped repositories, tenant-consistent foreign keys, row-level security, per-tenant Graph consent and assignment | Code, database, Microsoft 365 configuration |

### 8.2 External write dispatch

1. **Draft.** The draft is stored in OIAP as an immutable payload version. Any edit creates a
   new version and invalidates earlier approvals. No mailbox draft is created, so the approved
   content cannot change in Outlook after approval.
2. **Approval.** The approver sees the exact payload. The approval records the bindings listed
   in section 8.1 and an expiry.
3. **Dispatch.** The executor locks the approval, checks expiry against the database clock,
   rechecks authority and token state, and commits a dispatch-intent record with a call deadline
   30 seconds after the commit. Revocation is effective until that commit. The executor makes
   the call only if the deadline has not passed; otherwise it records **expired before call**
   and makes no call. Any later revocation is recorded.
4. **Outcomes per operation.**

   | Operation | Success | Definite failure | Uncertain (timeout, connection loss, server error, crash after intent) |
   |---|---|---|---|
   | Send mail (`sendMail`) | `202 Accepted`, recorded as accepted by the provider, not as delivered | Validation or authorization error before acceptance: failed, no retry | **Unresolved**. Never retried automatically |
   | Create event | `201 Created`; the returned event identifier is stored as the receipt | As for mail | Retried with the same `transactionId` at most twice within 10 minutes; if still uncertain, **unresolved** |

5. **Unresolved outcomes.** An authorized person resolves them, using Sent Items or calendar
   evidence read through the read client (section 7.3). The absence of a Sent Items copy alone
   never permits a retry. Any further send after an unresolved mail attempt needs a new draft
   version and a new approval.
6. **Duplicate prevention for events.** `transactionId` reduces duplicate creation on retries; its
   deduplication window is not documented (UV-11), so retries stay inside the bounded window
   above and are tested against a stub and the test tenant.
7. **Tests.** Session loss, revocation, account disablement and crashes are tested immediately
   before and after the intent commit and the call deadline.

## 9. Module structure

Additions within the `vora_oiap` package under `src/` (D-39, issue #107).

```text
src/vora_oiap/
  domain/            existing; adds access descriptors, approvals, jobs, dispatch states
  services/          existing; adds drafting, approvals, synchronization
  ports/             new: interfaces for document sources, mail, calendar, identity
  gateway/           new: model gateway over providers/
  integrations/
    microsoft/       new: token providers, token custody, Graph client, adapters
  workers/           new (phase 3): job runner, leases, recovery
  executor/          new (phase 6): approved-write runner
  workflows/         new (phase 6, D-05)
  repositories/postgres/   existing; adds jobs, approvals, dispatch, sync state, access
```

Each new dependency needs its own approval and lock-file change: an MSAL or OpenID Connect
library (phase 4a), LangGraph and its PostgreSQL checkpointer (phase 6; package names
unverified, UV-01), Anthropic (only if a second provider is approved) and OpenTelemetry (phase 1,
D-13).

## 10. Database and workflow requirements

| Table | Purpose | Key constraints |
|---|---|---|
| `document_access` | Access descriptor per document version | Foreign key to the version; used in the retrieval filter |
| `jobs` | Durable queue | Status, priority, eligibility time, deadline, attempts, claim token, lease expiry, tenant |
| `external_sources`, `sync_state` | SharePoint bindings, delta links, last success time and quarantine state per tenant | Unique per tenant and drive |
| `external_documents` | Graph item identity and version tags mapped to OIAP documents | Unique per tenant, drive and item |
| `drafts`, `approvals`, `dispatch_records` | External write pipeline | Immutable payload versions; one approval per payload version; one dispatch record per approval with states intent, accepted, failed, unresolved, resolved |
| `entra_tenant_bindings`, `external_identities` | Entra tenant and user mapping | Unique and approved |
| `oauth_tokens` | Encrypted delegated refresh tokens | Tenant, user, client, resource and key identifier; bound to the session |
| Checkpoint tables | LangGraph workflow state (phase 6) | Written only by a checkpointer role; references, not content |
| `audit_events` (existing) | Wider use | Append-only for runtime roles |

Row-level security requirements:

- Roles: a non-login owner, a migration role, and runtime roles for web, worker and executor,
  plus an audit reader. Runtime roles are not superusers, do not have `BYPASSRLS` and do not own
  tables; `FORCE ROW LEVEL SECURITY` is set on tenant tables.
- Tenant context is set with `SET LOCAL` in each transaction. Policies read it with a missing-ok
  lookup, so an unset context returns and accepts no rows.
- Trusted sources of tenant context, adapted from AIP's tenant-context design (lines 342–350):
  - **Requests:** from the tenant of the validated server-side session.
  - **Entra sign-in:** before any tenant is set, a narrow function owned by a separate role
    returns only the OIAP tenant identifier and binding status for a validated `tid`. The user is
    then looked up after the tenant context is set.
  - **Local sign-in:** the tenant is resolved from the company identifier through the same kind of
    function before the user lookup.
  - **Background jobs:** a job stores its tenant when created inside a request. The claim function
    reads only queue metadata (job identifier, tenant, status, priority, eligibility time,
    deadline, attempts) before setting the tenant and claiming the job.
  - **Maintenance:** a maintenance role reads only the tenant list and runs one transaction per
    tenant.
  - Apart from these metadata reads, no role reads tenant rows before the context is set, and
    tests confirm that payload columns are denied before context is set.
- Policies cover reads and writes (`USING` and `WITH CHECK`).
- Referential integrity checks bypass row security, so tenant tables use composite foreign keys
  that include `tenant_id`.
- Tests run under every runtime role, each with its expected result: unset context (reads return
  no rows; writes fail with a policy error); pooled connection reuse (only the current tenant's
  rows are visible); cross-tenant read (no rows); cross-tenant insert and update (policy error);
  cross-tenant references (foreign-key error); role inheritance (no inherited bypass); and the
  bootstrap functions (metadata only).
- Migrations are reversible and follow an expand, backfill, switch and contract sequence across
  releases.

## 11. AWS deployment and cost drivers

The existing AWS account, region, ECS, ECR, RDS, Secrets Manager and Terraform modules are
reused. No Azure hosting is introduced. No prices are given (UV-04); any ranking below is a hypothesis
until estimated from the official pricing pages in the [reference register](../references.md).

| Change | Cost driver | Inputs needed for an estimate |
|---|---|---|
| Worker service | Fargate task resources and running time | vCPU, memory, hours per month, or scale-to-zero pattern |
| Executor service | As above | As above |
| Egress control (G6) | NAT gateway hours and data processed; interface endpoints for AWS services; a proxy or firewall for Entra, Graph and SharePoint download hosts | Number of availability zones, endpoints and expected data volume. Hypothesis: the largest new fixed cost |
| Database growth from the queue, checkpoints, audit and embeddings | RDS instance class, storage and backups | Row and vector volume, retention |
| Per-client secrets and token encryption | Secrets Manager and KMS | Number of secrets, keys and requests |
| Logs and metrics | CloudWatch ingestion and retention | Log volume and retention period |
| Model tokens | Main variable cost; bounded by gateway budgets | Questions per month and tokens per question |
| Tracing service, if approved | Seats and trace volume | Vendor terms |
| Microsoft 365 test tenant | Licences or developer-program eligibility (unverified) | Program terms |
| Demo runtime (section 12), common to both D-23 placements | Demo ECS service, routing, CloudWatch, secrets, AWS WAF web ACL and CAPTCHA requests, demo model quota | Task size and hours, log volume, WAF request and CAPTCHA volume, daily model budget; WAF pricing model in force at launch (AWS-12: CAPTCHA attempts billed through 31 January 2027; web ACL, rule and CAPTCHA charges removed from 1 February 2027) |
| Demo data, D-23 fallback: separate instance | A second RDS instance and its backups | Instance class, storage, backup retention |
| Demo data, D-23 baseline: shared instance | Extra capacity and backups on the existing instance | Measured headroom, storage growth, backup size |

Interface VPC endpoints serve AWS services only; Entra and Graph traffic needs a separate
controlled path. If the worker scales to zero, queue depth must be published by a component
that keeps running, because a stopped worker cannot report its own queue (AWS-02, unverified).

## 12. Public demo access

This section adapts the public demo design of Vora AIP (decision D18 in AIP's
`docs/project-plan.md` at commit `7e73c59678165ac192302c1c55a3aa52cfb19387`, "Public demo") to
OIAP. AIP has accepted the decision but not built it, so it is design evidence only.
The accepted decisions are D-14, D-23 to D-28 and D-34; everything else here is Target design until
built and checked.

### 12.1 Current demo access

Repository capability at `98b211b`:

| Item | Status | Evidence |
|---|---|---|
| One deterministic demo identity, `employee@example.test` in `tenant-synthetic`, role `employee`, permissions `hr_chat.use` and `profile.read_own`, password change required at first login | Implemented | [production_demo_identity.py](../../src/vora_oiap/services/production_demo_identity.py) lines 16–42, 145–152 and 198–206 |
| Provisioning and password reset by one-off ECS tasks with a temporary Secrets Manager password; reset and a normal password change revoke the account's sessions | Implemented; both runbooks state that their procedures had not been run against AWS when written | [identity runbook](../operations/production-demo-identity-runbook.md), [reset runbook](../operations/production-demo-password-reset-runbook.md), [production_demo_password_reset.py](../../src/vora_oiap/services/production_demo_password_reset.py), [authentication.py](../../src/vora_oiap/services/authentication.py) |
| Account lockout after failed sign-ins (default 5 failures, 15 minutes) | Implemented | [config.py](../../src/vora_oiap/core/config.py) lines 64–65 |
| Request-rate limit on the HR answer endpoint, per process | Implemented | [rate_limit.py](../../src/vora_oiap/core/rate_limit.py) lines 1–12 |
| Fixed tenant value sent by the interface and checked against the session tenant | Implemented | [AssistantApp.tsx](../../frontend/src/components/AssistantApp.tsx) lines 13–17; [hr_rag route](../../src/vora_oiap/api/routes/hr_rag.py) |
| Conversation held in browser memory only; no server-side conversation store | Implemented | [AssistantApp.tsx](../../frontend/src/components/AssistantApp.tsx) |
| "AI Assistant" subtitle on the assistant and sign-in screens | Implemented | [AssistantApp.tsx](../../frontend/src/components/AssistantApp.tsx) line 134; [AuthViews.tsx](../../frontend/src/components/AuthViews.tsx) line 60 |
| Anonymous demo sessions, bot check, demo model budget, demo banner, separate demo database | Not present | No occurrence in `src/`, `frontend/src` or `infra/` |

Reported deployment: [README.md](../../README.md) lines 67–83 report a public site answering from
the synthetic HR corpus. Unverified (UV-13): whether the live site uses the deterministic identity,
whether either runbook has been run, and how visitors receive the password.

Risks if visitors share the deterministic identity:

- **DA1 (High).** Every visitor acts as the same user, so answers cannot be attributed to a
  visitor. A visitor who changes the password revokes every other visitor's session, and five
  failed sign-ins lock the account for everyone.
- **DA2 (High).** The demo shares the service, database, model credential and budget with any
  future real tenant (G8). There is no spending limit on model or embedding calls (G2).
- **DA3 (Medium).** Abuse control is limited to account lockout and the per-process request-rate
  limit (G3).
- **DA4 (Medium).** Screens are labelled "AI Assistant", but there is no consistent banner stating
  that the content is simulated, and answers are not individually labelled as generated.

### 12.2 Target demo design

```mermaid
flowchart LR
    V["Visitor"] -->|"Demo button + bot check"| DW
    S["Employee"] -->|"Sign in (local or Entra ID)"| MW
    subgraph DEMO["Demo runtime (mode fixed at startup)"]
        DW["demo web service<br/>allow-listed routes only"]
        DD[("Demo database<br/>synthetic data only")]
        DB["Demo budget and limits"]
        DW --> DD
        DW --> DB
    end
    subgraph MAIN["Main runtime"]
        MW["web service<br/>full system"]
        MD[("Main database")]
        MW --> MD
    end
    DW -->|"demo provider credential"| P["Model provider"]
    MW -->|"main provider credential"| P
```

**Runtime binding.**

- Each deployment starts in one fixed mode, set by its task definition and checked at startup.
  The demo deployment refuses to start if any staff-only configuration is present: main database
  credentials, the main model credential, Entra ID or Microsoft Graph settings, or write adapters.
- Sessions carry a server-issued type. The demo runtime accepts only demo sessions and the main
  runtime only staff sessions. Cookies use separate names and paths, so a cookie from one runtime
  is never accepted by the other.
- Routes are allow-listed in the demo runtime: session start, session status, ask, and the static
  pages. Every other route, including sign-in, Entra callbacks, password changes, invitations,
  administration, export and upload, is refused by default.
- The demo runtime uses its own model provider credential with its own provider-side quota, so
  demo traffic cannot consume the main quota. Its egress allow-list holds only the model
  provider; the WAF check needs no egress from the task.

**Edge-to-origin path (G13, D-34).**

- The demo origin accepts traffic only from CloudFront, through a private origin or a restricted
  security group with an origin secret header, and CloudFront reaches it over HTTPS.
- The client address used for limits comes from the CloudFront viewer-address header, which is
  trusted only because direct origin access is refused.
- Session-specific responses use a no-cache policy at CloudFront and `Cache-Control: no-store`, so
  no response is shared between sessions.
- Sources: AWS-04 and AWS-05, both unverified.

**Data placement (D-23).** Baseline: a separate database and login role on the existing instance.
Fallback: a separate RDS instance, used if any baseline threshold fails. Acceptance for each:

- *Fallback, separate RDS instance:* network separation from the main database endpoint;
  the demo task cannot reach the main endpoint.
- *Baseline, separate database on the existing instance:*
  - `CONNECT` revoked from `PUBLIC` on every non-demo database, including `template1` (PG-02,
    unverified). The demo role is a member of no other role. A connection attempt to each
    non-demo database fails.
  - A connection limit of 10 on the demo role.
  - Under the maximum demo load (10 concurrent questions), the main service's p95 latency rises
    by no more than 10%, and main database CPU stays below 70% with free connections remaining.
  - If any threshold fails, the fallback is used instead.

**Visitors.**

- Entry: a Demo button starts an anonymous, time-limited session. A rule in the CloudFront web
  ACL applies the AWS WAF CAPTCHA action to the session-creation route (D-27); a request without
  a valid token is blocked by WAF and never reaches the origin (AWS-13). The browser loads the AWS
  CAPTCHA script from the AWS integration URL (AWS-15), so the page's content security policy
  allows it; this is browser traffic, separate from task egress. No username or password is
  published. The visitor picks a role from a fixed,
  seeded list (for example employee or HR reviewer) to see how permissions change what is
  retrievable.
- Questions: visitors type their own HR questions in free text, with suggested questions shown
  as examples. Answers come only from the synthetic demo corpus.
- Synthetic data only: the demo database is rebuilt from the synthetic seed. It holds no real HR
  content and nothing from any Microsoft 365 tenant. Shared documents are read-only for the demo
  runtime role.
- Visitor scope: the visitor identifier is taken from the validated session only. Every
  visitor-scoped store follows the section 10 rules: non-owner runtime role, transaction-local
  context that fails closed when unset, read and write policies, and composite foreign keys.
  Responses are not cached across sessions.
- Permitted writes: only session-local conversation turns, usage counters and budget
  reservations in the demo database. Approval and Microsoft 365 examples are read-only
  simulations from stored data, labelled as such, and write nothing. No demo session reaches
  Entra ID, Microsoft Graph or any executor.
- Cleanup: work in flight is bounded by the 60-second request deadline and cancelled after it. A
  session's rows are deleted within one hour of expiry.

**Budget.**

- Unit: estimated provider cost in US dollars per UTC day. The daily cap is an Owner-approved
  value recorded in the launch acceptance. The pricing basis is the provider's published price
  per token, recorded with its date in the configuration. Per-call ceilings come from the maximum
  input and output tokens of each call type.
- A reservation counts against the UTC day in which it was made. Unknown-usage reservations are
  never released into the next day.
- Before every billable attempt (question embedding, answer generation and each retry), the
  ceiling is reserved atomically in the demo database. If the reservation fails, no provider call
  is made.
- After a call, the reservation is reduced to the reported usage. When usage is unknown (timeout,
  lost response), the full reservation is kept.
- If the counter cannot be reached, no provider call is made.
- When the budget or a limit is reached, the visitor sees stored example answers labelled as
  stored examples.

**Abuse limits.** Initial values, recorded before launch and tuned from measurements:

| Limit | Initial value |
|---|---|
| New demo sessions per network address | 5 per hour |
| Questions per session | 20 |
| Questions per network address | 60 per day |
| Concurrent in-flight questions across the demo | 10 |
| Session lifetime | 30 minutes |

Limits are held in the demo database so they apply across all tasks. The client address is taken
only from the CloudFront viewer-address header, as described under the edge-to-origin path. If a
request has no valid WAF token or the limiter is unavailable, new sessions are refused with a
clear message, and existing sessions receive stored examples.

**Labelling, privacy and governance.**

- Every demo screen shows a banner stating that it is a demonstration with simulated data and that
  answers are generated by an AI system, before the first interaction. Generated answers, stored
  examples and simulations are labelled differently.
- Visitors are not asked for personal data. A data-flow and retention record lists what each
  store and vendor receives (AWS WAF, embedding and generation calls, logs, traces), including
  operational visitor data (client network address, WAF logs and CAPTCHA results), when it is
  redacted, and when it is deleted. Questions are redacted before logging, never copied into
  evaluation datasets, and not traced with content.
- The legal disclosure and privacy obligations for each market served are unverified (UV-10). An
  Owner-approved privacy assessment is required before launch.
- Public use of the model provider is recorded in the company's approved AI systems register before
  launch.

**Cutover from the shared account.** A replacement runbook, covered by ADR-016, sets out: launch of
the demo runtime; disabling the shared identity and revoking its sessions; verifying that sign-in
with it is refused on every legacy entry point (the custom domain, the original CloudFront domain
and the load balancer); turning off model calls for the old path; and recovery by turning off the
Demo button, without reopening the shared account.

### 12.3 Demo gate

Implementation acceptance (synthetic, local and CI; issue 8):

- Runtime binding: demo startup refused with any staff configuration; demo runtime refuses staff
  sessions and every non-allow-listed route, including sign-in and callbacks; main runtime refuses
  demo sessions.
- Isolation: section 10 tests applied to every visitor-scoped store, plus cross-session references,
  cache isolation, read-only shared documents and expiry during in-flight work.
- Budget: concurrent mixed-cost calls at the last available budget, multiple tasks, retries,
  timeouts with unknown usage, counter failure, task restart and UTC day rollover. Admitted cost
  never exceeds the daily budget, and no provider call follows exhaustion.
- Cleanup: expiry during in-flight work, with deletion inside the stated deadline.
- Limits: each limit in the table above holds across two tasks; bot-check and limiter outages are
  handled as described.

Launch acceptance (Owner-authorized):

- D-23 evidence: the baseline thresholds are met, or the failed threshold that triggered the
  fallback is recorded and the fallback passes its acceptance; egress and credential checks pass
  for the demo task.
- CAPTCHA on the deployed path: a solved CAPTCHA admits a session; a request with missing or
  invalid proof creates no session; with WAF or the limiter unavailable no session is created;
  existing sessions receive stored examples under the documented failure conditions.
- On the deployed path: a direct request to the origin is refused, edge-to-origin traffic uses
  HTTPS, and a cross-session cache test returns no other session's response.
- The daily cap and pricing basis are recorded.
- Banner, labelling and accessibility checks on every demo screen.
- Data-flow and retention record, privacy assessment, the D-17 transfer record covering demo
  visitor data, and approved AI systems register entry.
- Cutover runbook executed, with the shared identity refused.

## 13. Production readiness

OIAP is described in [README.md](../../README.md) as a demonstration, not a production service.
This section sets out what production readiness means for OIAP: the ability to serve a first
enterprise tenant with agreed reliability, recovery, security and cost controls. It is delivered
by phase **PRD** (Production Readiness phase) and checked at the production readiness gate
(section 13.3). D-35, D-36 and D-38 are accepted and D-37 is deferred; the other values below
are Target design, confirmed or tuned after a first measurement.

### 13.1 Current production controls

Absence claims below cover `infra/` and `.github/` at `98b211b` only; live AWS and GitHub settings
were not inspected.

| Item | Status | Evidence at `98b211b` |
|---|---|---|
| One environment, used as production; both deploy workflows use the GitHub `production` environment with OIDC | Deployment code present | [_deploy-backend.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_deploy-backend.yml) line 24; [_deploy-frontend.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_deploy-frontend.yml) line 18; `infra/terraform/environments/` holds only `production` |
| Production reached by a qualifying `main` push or a manual run on `main`, after the quality gate | Deployment code present | [orchestrator.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/orchestrator.yml) lines 72–90 |
| ECR image scanning on push, immutable image tags, encryption at rest | Deployment code present; no CI step fails a build on scan results | [backend main.tf](../../infra/terraform/modules/backend/main.tf) lines 1–16 |
| ECS deployment circuit breaker with rollback; rolling limits 100% and 200%; availability-zone rebalancing; health-check grace period | Deployment code present | [service.tf](../../infra/terraform/modules/backend/service.tf) lines 9–26 |
| ALB health check on the application process | Deployment code present | [load_balancing.tf](../../infra/terraform/modules/backend/load_balancing.tf) lines 82–93 |
| Backend deployment waits for a stable service but does not confirm which task definition is running afterwards | Deployment code present | [_deploy-backend.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_deploy-backend.yml) lines 150–155 |
| Frontend deployment syncs with `--delete` and invalidates CloudFront | Deployment code present | [_deploy-frontend.yml](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/98b211b38c9fe2001b2fd896d36cae81d192ed6b/.github/workflows/_deploy-frontend.yml) lines 82–96 |
| Application logs in CloudWatch with 14-day retention | Deployment code present | [backend main.tf](../../infra/terraform/modules/backend/main.tf) lines 19–27 |
| One desired task; the rate limit is per process (G3) | Deployment code present | [service.tf](../../infra/terraform/modules/backend/service.tf) line 5 |
| CloudWatch alarms, AWS Budgets, a CI vulnerability gate, staging environment; CloudFront `web_acl_id` is empty | Not present | No occurrence in `infra/` or `.github/`; [frontend main.tf](../../infra/terraform/modules/frontend/main.tf) line 28 |
| RDS backup retention, point-in-time recovery and Multi-AZ settings | Unknown; RDS is not in Terraform (G9) | Unverified (UV-16) |

Owner-reported constraint (2026-12-06): the AWS credit is exhausted, so production deployments are
paused until it is restored. Planning, local development and pull-request CI do not use AWS in
the checked workflow paths; PRD execution needs funding (section 13.3).

### 13.2 Requirements

| Area | Requirement | Exit evidence | Issue |
|---|---|---|---|
| Environments and promotion | One promotion path replaces both direct production routes. Staging has its own data, database roles and credentials. Production deploys only the image and frontend build already promoted through staging, after a recorded approval (D-35). Environment protection blocks administrator bypass; required reviewers need a repository plan or visibility that supports them (GH-01) | An unapproved direct production deployment is refused; an approved release reaches production with the same image digest and frontend build as staging | 14 |
| Reliability targets | An end-to-end availability measure for the answer endpoint through CloudFront: a valid answer and a valid insufficient-evidence result count as success; server errors, timeouts and provider failures count as failure; client errors and rate-limit responses are excluded and reported separately; missing data counts as failure. Monthly target 99.5% (D-36). p95 latency target and load profile set before sign-off | Prelaunch measurement on staging and production under the load profile; the first full-month assessment is due one month after launch | 15 |
| Monitoring and incident response | An alert inventory: for each alert its signal, threshold, routing and test evidence, covering 5xx rate, latency, model budget, database connections, missing telemetry and provider degradation. Named primary and backup responders, acknowledgement and escalation, and tenant communication. Log redaction, access and retention rules for investigations (ADR-014) | Each alert tested end to end, including acknowledgement and escalation; one tenant-notice exercise | 15 |
| Backup and recovery | D-37 decided before sign-off from the issue 16 drill evidence. Ordinary failover (instance or availability-zone loss) is separated from disaster recovery (restore from backup). Drill candidates: recovery point objective 5 minutes and recovery time objective 4 hours for disaster recovery; RDS uploads transaction logs every five minutes (AWS-08), so the recovery point is measured, not assumed. A single disaster at the full recovery time exceeds the monthly downtime allowed by 99.5% (3 hours 36 minutes in 30 days), with Single-AZ or Multi-AZ alike, so the objectives recorded under D-37 must fit the D-36 allowance, or an accepted disaster exclusion must also update the D-36 measurement rule. Recovery is single-region | A drill with timestamped committed-data markers measures data loss; recovery is complete only when the application reconnects, retrieval answers correctly, tenant isolation holds, and deleted or revoked data does not return; measured results meet the objectives recorded under D-37 | 16 |
| Scaling | At least 2 tasks across availability zones for the web runtime and for any other runtime that serves tenant requests; shared rate limiter (G3); aggregate database connections stay within limits during a 200% rolling deployment, with other runtimes and maintenance included | Observed task placement in two zones; service continues with one task or zone lost; throttling holds across tasks; an approved load test passes at the agreed concurrency | 17 |
| Security assurance | D-34 applied to the enterprise path; WAF associated with CloudFront (AWS-11); dependency and container scanning gate in CI with stated thresholds and an exception process; credential rotation and revocation; least-privilege administrative access; TLS to the database; external penetration test before the first enterprise tenant (D-38); recheck of tenant isolation and prompt-injection controls | Deployed-path origin and TLS checks; WAF rule tests; a rotation and revocation drill without outage; scans with no unresolved finding above threshold; penetration-test findings closed or accepted by the Owner | 7, 18 |
| Cost control | Under D-15: approved recurring production and staging costs and a funding source after credits. AWS Budgets actual and forecast alerts at 50%, 80% and 100% with named recipients and an action for each threshold; budgets update at least daily and can include or exclude credits (AWS-07). Shared-cost allocation per tenant; model spend caps enforced by the gateway (section 6, D-03). Alerts notify; they do not cap spend | Alert routing test; a prelaunch cost-report rehearsal; model-cap and attribution tests | 19 |
| Compliance and data | Per-tenant approved data categories and flows; privacy policy and data processing terms; AWS and OpenAI residency and retention evidence, including the OpenAI project's data controls (OA-01); tenant provisioning and access revocation; retention per store; the D-17 transfer record; offboarding with export and deletion | Offboarding test on a synthetic tenant showing deletion across documents, embeddings, audit records and caches, and backup expiry or re-deletion after a restore; Owner-run HR answer quality and grounding evaluation before first-tenant sign-off | 20 |
| Release management | Versioned tags and changelog; rollout order that keeps backend, frontend and schema compatible; after each deployment, checks that the running backend task definition and frontend build are the intended versions; authenticated smoke tests; rollback of the whole release; for migrations that cannot be reversed without data loss, a forward-fix plan instead (ADR-017) | A full-release rollback drill in staging passes the version and smoke checks | 14 |

### 13.3 Production readiness gate

PRD execution needs funded AWS resources and the Owner's authorization for every staging or
production change. Issue acceptance covers implementation on synthetic data; operational evidence
on staging and production is collected only under that authorization.

The production readiness gate passes when every exit evidence item in section 13.2 is recorded,
D-35, D-36 and D-38 are accepted, D-37 is decided from the issue 16 drill evidence, the
staging and production costs are approved (D-15) and the Owner signs off. The first enterprise
tenant also needs the first-tenant launch gate (FT, section 15).

## 14. Verification strategy and measures

Initial targets are proposals and are confirmed after a first measurement.

| Area | Measure | Proposed target | Method |
|---|---|---|---|
| Document access | Unauthorized chunks in model context across roles, access levels and tenants | 0 | Deterministic database tests |
| Tenant isolation | Cross-tenant rows read or written under runtime roles, including unset context and pooled reuse | 0 | Database tests under each runtime role |
| Source freshness | Time from SharePoint deletion or access loss to exclusion from retrieval | 15 minutes or less | Test-tenant scenario |
| Candidate isolation | Unapproved SharePoint candidates retrievable | 0 | Database and integration tests |
| Write safety | Duplicate external effects under replay, double claim or crash after commit | 0 | Fault-injection tests |
| Write safety | Executions after approval revocation (before intent commit) or expiry | 0 | Concurrency tests |
| Write safety | Automatic retries of unresolved mail sends | 0 | Fault-injection tests |
| Credentials | Runtimes able to decrypt another client's tokens | 0 | KMS policy and integration tests |
| Egress | Connections from a runtime to destinations outside its allow-list | 0 | Network tests per runtime |
| Sign-in | Accepted tokens with wrong issuer, audience or signature, expired, nonce or state mismatch, unknown tenant, disabled account | 0 | Negative tests |
| Demo isolation | Main-database rows or other visitors' rows reachable from a demo session; staff routes accepting a demo session | 0 | Database and API tests |
| Demo budget | Admitted provider cost above the daily budget, and provider calls after exhaustion or counter failure, across all tasks | 0 | Concurrency tests with a stub provider |
| Demo runtime binding | Staff sessions, staff routes or staff credentials usable in the demo runtime, and demo sessions in the main runtime | 0 | Startup, API and configuration tests |
| Availability | Monthly availability of the answer endpoint, as defined in section 13.2 | 99.5% or more (D-36) | End-to-end measurement through CloudFront |
| Recovery | Measured committed-data loss and time to working application service in a disaster-recovery drill | Set by D-37 (drill candidates: 5 minutes; 4 hours) | Drill with timestamped data markers |
| Release safety | Full-release rollback with version and smoke checks; forward fix where a migration cannot be reversed | Every drill passes | Drills in staging |
| Grounding | Cited identifiers outside the prompt sources | 0 (already enforced) | Unit tests |
| Tracing | Trace records with prompt or answer content, fields outside the metadata allow-list, or real content before RC | 0 (D-13) | Trace export tests |
| Retrieval quality | Hit@K, Recall@K and MRR@K on a held-out split | Baseline, then no regression | Evaluation with real models, run by the project owner |
| Resilience | Response returned within the request deadline when the model times out | Every case | Stub-provider fault tests |
| Latency | Answer endpoint p95 at agreed concurrency | Set after first measurement | Approved load test |
| Cost | Tokens and cost per answered question | Budget set after sampling | Gateway metrics |

Security testing maps the OWASP Top 10 for LLM Applications and OWASP ASVS Level 2 (current
versions unverified, UV-03) to each exposed surface, and adds prompt-injection fixtures in synthetic documents and emails.

## 15. Roadmap

Named gates: **TT** (test-tenant gate: the synthetic Microsoft 365 test directory (D-11)
available and UV-05 resolved), **EG** (egress gate: egress and credential checks passed for the
runtime the phase enables, before usable Microsoft Graph credentials are attached to it and before
the demo launch, D-15), **RC** (real-content gate, below) and **FT** (first-tenant launch gate,
below). For implementation acceptance on
synthetic data, EG checks run in a non-production environment; for any Owner-authorized launch
they are repeated on the deployed path.

```mermaid
flowchart LR
    P0["P0 Governance adoption<br/>and uv migration"] --> P1
    P1["P1 Document access in retrieval,<br/>model gateway, audit"] --> P2
    P2["P2 Database roles, row-level security,<br/>RDS in Terraform"] --> P3
    P3["P3 Work queue and worker"]
    TT["TT test-tenant gate"]
    EG["EG egress gate"]
    P1 --> PD["PD Public demo access"]
    P2 --> PD
    EG --> PD
    P1 --> P4a["P4a Entra ID sign-in"]
    P2 --> P4a
    TT --> P4a
    EG --> P4a
    P3 --> P4["P4 SharePoint governed ingestion"]
    P4a --> P4
    EG --> P4
    P1 --> P5["P5 Outlook read and summary"]
    P4a --> P5
    EG --> P5
    P3 --> P6["P6 Approved mail send: executor,<br/>approvals, LangGraph"]
    P5 --> P6
    EG --> P6
    P6 --> P7["P7 Approved calendar scheduling"]
    P4 --> P8["P8 Teams, Excel, Mode B decisions"]
    P7 --> P8
    P1 --> PRD["PRD Production readiness"]
    P2 --> PRD
    EG --> PRD
    PRD --> RC["RC real-content gate"]
    PD -- "launch and cutover" --> RC
    RC -. "before any real content" .-> P4
    RC -. "before any real content" .-> P5
    RC -. "before any real content" .-> P6
    RC -. "before any real content" .-> P7
    PRD --> FT["FT first-tenant launch gate"]
    RC --> FT
    P4a --> FT
```

**RC (real-content gate)** applies before any real Microsoft 365 or HR content on any path,
including SharePoint, Outlook, writes, calendar and direct document upload:
PD launch acceptance and cutover completed (D-14), the production readiness gate passed (PRD,
section 13.3), an Owner-approved transfer record (D-17) for each data flow, listing the storage
region, AWS WAF and CloudFront processing (web ACL managed in `us-east-1`, AWS-14), OpenAI
processing and retention (OA-01), and the applicable terms and Chapter V mechanism (EU-01),
retention and
deletion rules, tested backup and restore, and Owner authorization under the data policy.

**FT (first-tenant launch gate)** applies before the first enterprise tenant: PRD and RC passed,
P4a passed with Entra ID as the tenant's sign-in mode (D-31), the break-glass test passed (local
sign-in refused for every other account of the tenant; break-glass sign-in requires multi-factor
authentication and produces an audit event), and every phase for the
capabilities in the tenant's scope passed. Synthetic work on P4a does not wait for FT.

| Phase | Depends on | Exit criterion |
|---|---|---|
| P0 | None | Governance adopted and accepted; the adoption record states D-18: automatic synthetic CI database checks preserved, and per-run approval for agent-run database checks outside CI. Install profiles (D-29) defined and used with `--locked`: local and CI sync the runtime and development dependencies; the image installs runtime dependencies only, non-editable; a stale lock fails CI |
| P1 | P0 | Access test matrix shows 0 unauthorized chunks; model timeout, deadline and retry fault tests pass; every answer produces a redacted audit event |
| P2 | P1 | Runtime roles own no tables and lack `BYPASSRLS`; every section 10 isolation test gives its stated expected result (no rows, policy error or foreign-key error); bootstrap functions return metadata only; RDS imported with an empty Terraform plan (D-30) |
| P3 | P2 | Queue passes double-claim, lease-expiry, attempt-limit, deadline and crash tests; ingestion runs in the worker |
| PD | P1, P2, EG for the demo runtime | Section 12.3 implementation acceptance passes. Launch acceptance and cutover follow only with Owner authorization |
| PRD | P1, P2, EG for every production runtime; funding and Owner authorization for staging and production changes | Section 13.3 production readiness gate signed off |
| P4a | P1, P2 (bootstrap functions), TT, EG for the web service | Sign-in works against the synthetic Microsoft 365 test directory (TT); every negative sign-in test in section 14 is refused; local sign-in tests still pass |
| P4 | P3, P4a, EG for the worker | Synthetic library synchronized by delta; deletion and access loss excluded within 15 minutes; 0 results from a quarantined source during stale synchronization, failed synchronization, a running `410` resynchronization and a failed checkpoint save; eligibility restored only after a committed checkpoint; unapproved and changed candidates never retrievable before approval; worker egress test passes |
| P5 | P1, P4a, EG for the web service | Metadata-only summaries by default; across at least 20 synthetic injection fixtures: 0 tool calls outside the allow-list, 0 write proposals created without a user action, outbound fields match the allow-list in audit |
| P6 | P3, P5, EG for the executor | Section 14 write-safety, credential and egress measures all at target; consent handoff and dispatch-deadline tests pass (sections 7.6 and 8.2); for any app-only access, an out-of-scope mailbox is denied |
| P7 | P6 | A duplicate create with the same `transactionId` produces one event on the stub and on the test tenant; the event identifier is stored as the receipt; delegated availability and suggestions work with the listed scopes, within the `getSchedule` limits (MS-24, unverified) |
| P8 | P4, P7 | A dated proceed or defer record with evidence for each of Teams, Excel and Mode B |
| FT | PRD, RC, P4a; the phases for each capability in scope | A dated Owner launch record listing the tenant's runtimes, sign-in mode and capabilities, with each listed phase's exit criterion passed |

## 16. Decision record

Every decision is PROPOSED until accepted. Acceptance is recorded here with its date.

| ID | Proposed decision | Status |
|---|---|---|
| D-01 | Treat AIP patterns as designs and adopt them at the phases in section 4 | ACCEPTED 2026-12-06 |
| D-02 | Fix document-level access in retrieval (G1) before any Microsoft 365 integration | ACCEPTED 2026-12-06 |
| D-03 | Add a model gateway in phase 1 | ACCEPTED 2026-12-06 |
| D-04 | Use PostgreSQL for the queue, checkpoints and approvals; no broker until measured need | ACCEPTED 2026-12-06 |
| D-05 | Introduce LangGraph and the executor only with the first external write, amending ADR-002 | ACCEPTED 2026-12-06 |
| D-06 | No MCP inside the monolith, amending ADR-002 | ACCEPTED 2026-12-06 |
| D-07 | SharePoint Mode A (governed corpus) first, with source quarantine | ACCEPTED 2026-12-06 |
| D-08 | Delegated-first access for mail and calendar | ACCEPTED 2026-12-06 |
| D-09 | Entra ID sign-in federates into the existing server-side sessions, with library token validation and app roles instead of group claims | ACCEPTED 2026-12-06 |
| D-10 | Single-tenant Entra app registration: one organization, including several of its departments | ACCEPTED 2026-12-06 |
| D-11 | Microsoft 365 test tenant with synthetic users, sites and mailboxes before phase 4a (eligibility unverified, UV-05) | ACCEPTED 2026-12-06 |
| D-12 | OpenAI remains the only model provider until another is approved and evaluated | ACCEPTED 2026-12-06 |
| D-13 | No LangSmith for now; tracing uses OpenTelemetry and CloudWatch. Reconsider at phase 6; if adopted, metadata only (timings, token counts, errors; no prompts or answers) and synthetic data only before RC | ACCEPTED 2026-12-06 |
| D-14 | Separate demonstration runtime and database, as in section 12, before enterprise tenants or real content (G8) | ACCEPTED 2026-12-06 |
| D-15 | Egress design per runtime and budget ownership (G6). The Owner owns the budget. The design is chosen in issue 7 and is in place before the demo launch and before any runtime holds Microsoft Graph credentials | ACCEPTED 2026-12-06 |
| D-16 | Teams deferred; evaluated at P8, after approved mail and calendar (P6 and P7) are complete, starting with delegated send | ACCEPTED 2026-12-06 |
| D-17 | Follow GDPR as the baseline data-protection standard. Data stays in AWS `ap-south-1` for now; transfers outside the EU rely on a lawful Chapter V mechanism in the AWS and OpenAI data processing terms (EU-01, unverified). EU data residency is reconsidered before RC if a tenant requires it | ACCEPTED 2026-12-06 |
| D-18 | Database checks keep running automatically on relevant pull requests to `dev` and `main`, against the disposable pgvector service container in CI with synthetic data. Per-run approval applies to agent-run database tests outside CI; the governance adoption records this distinction | ACCEPTED 2026-12-06 |
| D-19 | Access from OIAP descriptors assigned at approval; no SharePoint permission mirror unless a high-privilege grant is separately approved | ACCEPTED 2026-12-06 |
| D-20 | Drafts held in OIAP and sent with `sendMail`; no Outlook mailbox drafts | ACCEPTED 2026-12-06 |
| D-21 | Unresolved mail sends are never retried automatically | ACCEPTED 2026-12-06 |
| D-22 | Delegated token custody separated by client and runtime (section 7.6) | ACCEPTED 2026-12-06 |
| D-23 | Demo data placement: a separate database and login role on the existing instance, subject to the section 12 acceptance; if any threshold fails, a separate RDS instance is used | ACCEPTED 2026-12-06 |
| D-24 | One-click anonymous demo sessions with a role from a fixed list replace the shared demo account | ACCEPTED 2026-12-06 |
| D-25 | Demo sessions never reach Microsoft 365; Microsoft 365 and approval features are shown only as labelled, read-only simulations | ACCEPTED 2026-12-06 |
| D-26 | Demo daily budget reserved before every billable call, limits held in the demo database, and stored answers as the fallback | ACCEPTED 2026-12-06 |
| D-27 | Bot check for the Demo button through AWS WAF CAPTCHA on CloudFront (UV-17, unverified) | ACCEPTED 2026-12-06 |
| D-28 | Demo deployment mode fixed at startup, with its own OpenAI credential and allow-listed routes; the demo calls the live OpenAI model within the D-26 budget | ACCEPTED 2026-12-06 |
| D-29 | Adopt uv with locked install profiles for local, CI and image builds (P0) | ACCEPTED 2026-12-06 |
| D-30 | Import RDS into Terraform before database role changes (P2) | ACCEPTED 2026-12-06 |
| D-31 | Sign-in mode is a per-tenant setting: demo and test tenants use local sign-in; enterprise tenants use Entra ID only after P4a passes, with one protected break-glass local administrator account | ACCEPTED 2026-12-06 |
| D-32 | Mode B (live permission-trimmed search) never bypasses OIAP document approval; any change needs a new ADR and Owner approval | ACCEPTED 2026-12-06 |
| D-33 | First versions act only on the signed-in user's own mailbox and calendar | ACCEPTED 2026-12-06 |
| D-34 | Origin reachable only from CloudFront, over HTTPS, before the demo launch and before any enterprise tenant (G13) | ACCEPTED 2026-12-06 |
| D-35 | Separate staging environment; merging to `main` deploys to staging and production needs manual approval | ACCEPTED 2026-12-06 |
| D-36 | Initial availability target of 99.5% per month for the answer endpoint | ACCEPTED 2026-12-06 |
| D-37 | Recovery point objective 5 minutes, recovery time objective 4 hours, and whether production RDS is Multi-AZ. Decide after the issue 16 restore drill measures point-in-time restore time on a synthetic database. The chosen recovery time objective must fit the D-36 monthly allowance (3 hours 36 minutes), or an exclusion for declared disasters must be recorded | DEFERRED 2026-12-06 |
| D-38 | External penetration test before the first enterprise tenant | ACCEPTED 2026-12-06 |
| D-39 | Move the backend from `app/` to one installable package, `src/vora_oiap/`, before the D-29 uv migration and P1 (issue #107). Replaces the section 9 rule that existing paths stay where they are | ACCEPTED 2026-12-16 |
| D-40 | Run the backend on Python 3.15 and the frontend on Node.js 26, with direct dependencies at their latest stable versions, as the base for 1.0.0 (issue #109; PY-07, PY-08, JS-01). Fall back to Python 3.14 only for a confirmed incompatibility | ACCEPTED 2026-12-22 |

## 17. Proposed issues and ADRs

Proposed issues, in order. Each excludes production deployment, real data, live tenant changes
and new providers unless separately approved.

| Order | Proposed issue | Measurable acceptance |
|---|---|---|
| 1 | Enforce document-level access in retrieval | 0 unauthorized chunks across at least 5 access levels, 3 roles and 2 tenants; existing citation tests unchanged; reversible migration |
| 2 | Model gateway with timeouts, deadline, retries, budget and outbound allow-list | SDK retries off; every call bounded by the deadline; 429 and timeout stubs return a controlled result; token budget enforced |
| 3 | Audit events for answers and retrieval | One redacted event per answer with actor, tenant, chunk and citation identifiers and outcome |
| 4 | Tenant-scoped document repository, database roles, row-level security and tenant-context bootstrap | P2 exit criterion |
| 5 | Inventory and import RDS into Terraform | UV-16 settings recorded before import; plan shows no changes after import; recovery changes belong to issue 16 |
| 6 | PostgreSQL work queue and worker service | Two-worker claim test shows 0 duplicates; lease expiry, attempt limit and deadline outcomes tested |
| 7 | Egress control per runtime and origin restriction for the demo and enterprise paths (G6, G13, D-34) | Section 14 egress measure at target for each runtime to be enabled; direct origin access refused; HTTPS to the origin |
| 8 | Public demo access: Demo button, demo runtime and database, budget, limits, banner, cutover runbook | Section 12.3 implementation acceptance. Launch and cutover are separate Owner-authorized operations |
| 9 | Entra ID sign-in | P4a exit criterion; tokens absent from the browser |
| 10 | SharePoint governed ingestion | P4 exit criterion |
| 11 | Delegated Outlook read and summary | P5 exit criterion |
| 12 | Approved send through OIAP drafts and the executor | P6 exit criterion |
| 13 | Revise the architecture documents (section 18) | Current and target states separated; no stale deployment statements |
| 14 | Staging environment, promotion and release management (D-35, ADR-017) | Implementation: section 13.2 environment and release requirements met on synthetic data. Operational evidence on staging and production only under Owner authorization |
| 15 | Availability and latency measurement, monitoring, alarms and incident response (D-36, ADR-014) | Section 13.2 reliability and monitoring evidence |
| 16 | Backup, recovery and high availability (D-37, ADR-018) | Section 13.2 recovery drill evidence |
| 17 | Scaling and shared rate limiting (G3) | Approved load test passes |
| 18 | Security assurance: scanning, secret rotation, WAF, penetration test | Section 13.2 security evidence |
| 19 | Cost controls: funding, budgets, alerts, cost per tenant (D-15) | Alert routing test; prelaunch cost-report rehearsal; model-cap and attribution tests |
| 20 | Compliance, provider data controls, tenant onboarding and offboarding (D-17) | Section 13.2 compliance evidence |

Proposed ADRs, continuing from ADR-005:

| ADR | Subject | Relation to existing decisions | Needed by |
|---|---|---|---|
| ADR-006 | Document-level authorization in retrieval | New | P1 |
| ADR-007 | Model gateway, resilience and outbound data | New | P1 |
| ADR-008 | Database roles and row-level security | New | P2 |
| ADR-009 | Durable work queue and worker runtime | New | P3 |
| ADR-010 | Entra ID sign-in, token validation and tenant binding | Extends ADR-003 | P4a |
| ADR-011 | Microsoft Graph integration boundary, operations, permissions and token custody | New | P4a |
| ADR-012 | SharePoint governed ingestion and source quarantine | Applies ADR-002 lifecycle rules to SharePoint | P4 |
| ADR-013 | Approved external writes, dispatch and unresolved outcomes; LangGraph adoption timing | Amends ADR-002 (LangGraph in Phase 1) | P6 |
| ADR-014 | Observability, monitoring and tracing policy | New | P1–P3, PRD |
| ADR-015 | Position on MCP | Amends ADR-002 (OIAP MCP server) | With the document revision |
| ADR-016 | Public demo access, runtime binding, budget and cutover | Replaces the shared demo account model in the demo runbooks | PD |
| ADR-017 | Environments, promotion and release management | Changes the current `main`-to-production deployment | PRD |
| ADR-018 | Backup, recovery and high availability | New | PRD |

## 18. Documents to revise

Existing documents are revised rather than duplicated, each in its own issue:

- [system-architecture.md](../architecture/system-architecture.md): separate current and target
  states; remove the documentation-only phase statement, Docker Compose deployment, local file
  storage and the in-process MCP server.
- [hr-document-automation-phase1.md](../architecture/hr-document-automation-phase1.md): align
  its LangGraph and MCP sections with ADR-013 and ADR-015 once accepted.
- [ADR-002](../decisions/ADR-002-hr-first-document-automation.md): add a pointer to the amending
  ADRs; the accepted text itself is not rewritten.
- [mvp-architecture.md](../architecture/mvp-architecture.md) and
  [mvp-implementation-plan.md](mvp-implementation-plan.md): record what is implemented and link
  this plan.
- [framework-application-plan.md](../framework/framework-application-plan.md): phase status.
- [README.md](../../README.md): line 339 names retired workflows; line 547 denies the manual
  deployment entry point that the orchestrator provides.
- [SECURITY.md](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/53b017d50d19893fa44f392096c4def649b3aeb5/SECURITY.md): deployment statement (G10).
- The [demo identity](../operations/production-demo-identity-runbook.md) and
  [password reset](../operations/production-demo-password-reset-runbook.md) runbooks: archive
  after the cutover runbook (ADR-016) has been executed.
- [synthetic-data-policy.md](../synthetic-data-policy.md): extend to synthetic Microsoft 365 test
  content.

## 19. Assumptions and unverified items

Assumptions: HR remains the first domain; only synthetic data is used until real data is
authorized; one AWS region; the current single-task scale is enough until the production
readiness phase (PRD), which requires at least two tasks.

Unverified items, each recorded with a candidate source and the gate it must clear in the
[reference register](../references.md):

- UV-01: the LangGraph PostgreSQL checkpointer package name, version and API.
- UV-02: the OpenAI Python SDK's default timeout and retry values.
- UV-03: the current OWASP Top 10 for LLM Applications and OWASP ASVS versions.
- UV-04: all cost figures.
- UV-05: Microsoft 365 developer or test tenant eligibility.
- UV-06: the full list of ID token checks in the Entra OpenID Connect documentation.
- UV-07: whether a SharePoint Selected assignment covers `driveItem` delta and content download.
- UV-08: the least-privileged permission for creating events through the write client.
- UV-09: the hosts used by SharePoint preauthenticated download URLs.
- UV-10: disclosure and privacy-notice rules for the public demo in each market served.
- UV-11: the deduplication window of the event `transactionId`.
- UV-12: Exchange permission propagation and mailbox scoping on the chosen test tenant.
- UV-13: whether the live site uses the deterministic demo identity, whether either demo runbook
  has been run, and how visitors receive the password.
- UV-14: the database identity used by each live process (G5).
- UV-15: network topology beyond the public IP, the ALB ingress rule and the egress rule.
- UV-16: RDS backup retention, point-in-time recovery and Multi-AZ settings.
- UV-17: AWS WAF CAPTCHA behaviour, token validation, pricing and CloudFront support (D-27).

## 20. Review record

| Item | Value |
|---|---|
| Reviewer | Codex, independent read-only review assigned by the Owner |
| Snapshot | Uncommitted first draft of this plan and the reference register, base `98b211b` |
| Date | 2026-12-06 |
| Limitation | The issue #88 acceptance criteria were not available to the reviewer; the Owner confirms them during personal review |
| Outcome | 14 findings (5 High, 8 Medium, 1 Low); all accepted |

The cited repository lines and the Microsoft, PostgreSQL and AWS facts behind each finding were
rechecked before the plan was changed.

| Finding | Severity | Summary | Disposition | Where addressed |
|---|---|---|---|---|
| R01 | High | A Selected read identity cannot keep a complete SharePoint permission mirror; no fail-closed rule | Accepted | §7.2, §7.3, §7.4, D-19, P4 exit |
| R02 | High | `Mail.Send` cannot create a mailbox draft or read Sent Items; calendar grants also combine | Accepted | §7.2, §7.3, §8.2, D-20 |
| R03 | High | Dispatch cutoff, immutable payload and uncertain outcomes undefined | Accepted | §8.1, §8.2, §10, D-21 |
| R04 | High | Delegated token store and decryption not separated by runtime; queued work outliving the session | Accepted | §7.6, §8.1, D-22 |
| R05 | High | UUID-only document repository operations; row-level security tests too narrow | Accepted | §2, G11, §10, P2 exit, issue 4 |
| R06 | Medium | API routed through CloudFront; desired count; manual deployment omitted | Accepted | §2 diagram and table, G10, §18 |
| R07 | Medium | SES adapter not implemented; seed bypasses approval | Accepted | §2, §5, G12, §7.4 |
| R08 | Medium | Gap claims overstated or understated (filters, output cap, audit, citation meaning) | Accepted | §2, G1, G2, G4, §5 |
| R09 | Medium | Token validation before lookup not required; P4a tests incomplete | Accepted | §7.5, §14, P4a exit, D-09 |
| R10 | Medium | Per-operation permissions, delegated Teams option, headerless throttling, paging headers | Accepted | §7.2, §7.3, D-16 |
| R11 | Medium | Egress gate too late; Graph needs a non-endpoint path; scale-to-zero metric source | Accepted | §6, §11, §15 gates |
| R12 | Medium | Roadmap graph and table disagree; vague exits | Accepted | §15 |
| R13 | Medium | uv install profiles; ADR-002 conflict; MSAL phase | Accepted | P0 exit, §9, §17 ADR table, §18 |
| R14 | Low | AWS sources and cost hypotheses; Graph version pinning | Accepted | §7, §11, reference register |

### 20.1 Follow-up review: public demo access

| Item | Value |
|---|---|
| Reviewer | Codex, independent read-only review assigned by the Owner |
| Snapshot | Uncommitted draft with section 12 (Public demo access) and related changes, added at the Owner's request after the first review; base `98b211b`; AIP reference `7e73c59` |
| Date | 2026-12-06 |
| Scope | Section 12, G8, the section 11 demo cost row, demo measures, phase PD, D-14 and D-23 to D-27, issue 6a (now issue 8), ADR-016, demo entries in sections 17 and 18, register entry IN-02, and cross-references after renumbering |
| Outcome | 12 findings (3 High, 7 Medium, 2 Low); all accepted |
| Finding IDs | Reported by the reviewer as D01–D12; renamed DM01–DM12 (Demo review finding) to avoid confusion with decisions D-01 to D-28 |

| Finding | Severity | Summary | Disposition | Where addressed |
|---|---|---|---|---|
| DM01 | High | Demo mode not bound to the deployed runtime; no default-deny routes; shared provider credential possible | Accepted | §12.2 runtime binding, §12.3, §14, D-28 |
| DM02 | High | Shared RDS instance: `PUBLIC` keeps `CONNECT`; capacity shared | Accepted | §12.2 data placement, PG-02 |
| DM03 | High | Budget did not bound admitted spend, embeddings, retries, unknown usage or counter failure | Accepted | §12.2 budget, §12.3, §14, D-26 |
| DM04 | Medium | Visitor isolation lacked section 10 controls, caching and cleanup timing | Accepted | §12.2 visitors, §12.3 |
| DM05 | Medium | No abuse thresholds, admission limits, client-address rule or outage behavior | Accepted | §12.2 abuse limits, §12.3 |
| DM06 | Medium | PD missing egress prerequisite; P4a blocked on public launch; acceptance mixed with cutover | Accepted | §15 graph and table, issue 6a (now issue 8); the P4a dependency on PD was removed, since P4a uses a synthetic test tenant |
| DM07 | Medium | Launch gate lacked a data-flow record, privacy assessment and AI register entry | Accepted | §12.2 labelling, privacy and governance, §12.3, UV-10 |
| DM08 | Medium | Baseline overstated live use; missed browser-only transcripts, existing labels and account lockout | Accepted | §12.1, §2, G8 |
| DM09 | Medium | Permitted demo writes and cutover procedure unclear | Accepted | §12.2 visitors and cutover, D-25, ADR-016, §18 |
| DM10 | Low | Cost inputs did not separate the two D-23 options | Accepted | §11 |
| DM11 | Medium | Stale cross-references after renumbering | Accepted | §15 P6, issues 7 and 8 (now 9 and 7), register UV-02, UV-03, UV-06, UV-07 |
| DM12 | Low | AIP entry lacked a limits field and full commit; follow-up review not recorded | Accepted | Register IN-01 to IN-03, this section |

### 20.2 Final review

| Item | Value |
|---|---|
| Reviewer | Codex, independent read-only review assigned by the Owner |
| Snapshot | Uncommitted draft after the follow-up review, with the identifier key; base `98b211b`; AIP reference `7e73c59` |
| Date | 2026-12-06 |
| Scope | Whole plan and register; resolution of R01–R14 and DM01–DM12; issue #88 criteria 1–7 |
| Outcome | 14 findings (5 High, 8 Medium, 1 Low); all accepted. The reviewer reported criteria 1–4 and 6 as failing and 5 and 7 as passing; criterion 6 can pass only after the Owner commits the two files |

Partly resolved earlier findings (R01–R05, R07–R12, DM01–DM06, DM09, DM11) were completed through
the FR changes below. Issues were renumbered by FR01: issue 6a is now 8, 7 is now 9, and 8 is now 7.

| Finding | Severity | Summary | Disposition | Where addressed |
|---|---|---|---|---|
| FR01 | High | Entra sign-in and the demo not gated on credential and egress checks; issue order | Accepted | §15 gates TT, EG and table; §17 issue order |
| FR02 | High | No trusted tenant-context bootstrap before row-level security applies | Accepted | §10 trusted sources; P2 exit; P4a depends on P2 |
| FR03 | High | Write-consent callback and handoff to executor-only custody undefined; unbounded dispatch | Accepted | §7.6 handoff; §8.2 call deadline and tests; P6 exit |
| FR04 | High | Only the mail outcome defined; event creation returns `201` with an identifier | Accepted | §8.1, §8.2 outcome table, UV-11, P7 exit |
| FR05 | High | Origin reachable directly over HTTP; client-address trust and caching unproven | Accepted | G13, §12.2 edge-to-origin path, §12.3, D-34, issue 7, AWS-04, AWS-05 |
| FR06 | Medium | Quarantine and recovery not observable in the P4 exit | Accepted | §7.4, P4 exit |
| FR07 | Medium | Mailbox and calendar targets, reconciliation scope and availability limits | Accepted | §7.3, D-33, UV-08, MS-24, MS-25, P7 exit |
| FR08 | Medium | Shared-instance acceptance not measurable | Accepted | §12.2 data placement |
| FR09 | Medium | Simulated approvals writable; cleanup unbounded; budget cap and rollover undefined; legacy entry points | Accepted | §12.2 visitors, budget and cutover; §12.3 |
| FR10 | Medium | Graph and table edges differ; real-content gate not shown; P2 assertions; D-18 at P0 | Accepted | §15 graph, RC gate, P0 and P2 exits |
| FR11 | Medium | Implicit choices without decision entries; D-17 without a gate | Accepted | D-17, D-29 to D-34 |
| FR12 | Medium | Claims without sources; UV IDs missing from the plan; source metadata incomplete | Accepted | §19 UV list, inline UV IDs, MS-05, PG-03, AWS-02 label, register UV table and IN links |
| FR13 | Medium | AIP inventory, citation invariant, route and audit anchors, approval-before-chunking claim | Accepted | §1, §2, G4, §5 |
| FR14 | Low | Identifier key locations, gates, UV backlinks, queued summary example, review wording | Accepted | Identifier key, §7.3, register UV table, §20.1 scope |

Values introduced by the author while resolving these findings were approved by the Owner on
2026-12-06: the 30-second dispatch call deadline and at most two event retries within 10 minutes
(section 8.2); the 60-second demo request deadline, deletion within one hour of session expiry,
the demo connection limit of 10, the shared-instance thresholds (p95 rise of 10% or less, CPU
below 70%) and the demo abuse limits (section 12); the 15-minute source freshness target
(sections 14 and 15); and the test sizes for issue 1 and phase 5.

Section 13 (Production readiness) was added after the final review at the Owner's request.
Sections 13 to 19 were renumbered to 14 to 20; locations above use the current numbers.

### 20.3 Readiness review

| Item | Value |
|---|---|
| Reviewer | Codex, independent read-only review assigned by the Owner |
| Snapshot | Uncommitted draft with section 13 (Production readiness), phase PRD, D-35 to D-38, issues 14 to 20, ADR-017 and ADR-018; base `98b211b` |
| Date | 2026-12-06 |
| Scope | Section 13, PRD and its gates, D-35 to D-38, issues 14 to 20, ADRs 017 and 018, new measures, UV-16, AWS-06, AWS-07, identifier key, renumbered cross-references |
| Process | The coding agent checked each finding against the source and showed the Owner a comparison; the Owner approved all findings, a prelaunch cost-report rehearsal (RR08) and reading the new sources (RR13) |
| Outcome | 14 findings (6 High, 7 Medium, 1 Low); all approved by the Owner on 2026-12-06 |

| Finding | Severity | Summary | Disposition | Where addressed |
|---|---|---|---|---|
| RR01 | Medium | Container scanning and other existing controls missing from the baseline | Approved | §13.1 |
| RR02 | High | Production approval could be bypassed through either direct route | Approved | §13.2 environments, D-35, issue 14, GH-01 |
| RR03 | High | Availability target not measurable | Approved | §13.2 reliability, §14, issue 15 |
| RR04 | High | Recovery drill did not prove application recovery; 4-hour recovery conflicts with 99.5% | Approved | §13.2 backup and recovery, §14, D-37, AWS-08, AWS-09 |
| RR05 | Medium | Scaling not tested under failure or deployment surge | Approved | §13.2 scaling, §19 assumption |
| RR06 | Medium | One test alarm insufficient | Approved | §13.2 monitoring, issue 15, ADR-014 |
| RR07 | High | WAF, credential rotation and production origin check missing | Approved | §13.2 security, D-34, issue 7, AWS-11 |
| RR08 | Medium | Budget alerts not tied to a funded plan | Approved, with a prelaunch cost-report rehearsal | §13.2 cost control, issue 19, AWS-07 |
| RR09 | High | Provider data handling and full deletion not evidenced | Approved | §13.2 compliance, issue 20, OA-01 |
| RR10 | Medium | Rollback drill without pass conditions | Approved | §13.1, §13.2 release management, §14, AWS-10 |
| RR11 | High | First-tenant launch not shown; RC incomplete | Approved | §15 FT gate, RC edges and table |
| RR12 | Medium | Requirement, issue and ADR ownership unclear | Approved | §13.2 issue column, §17 issues 5, 14 to 16, 19, 20 |
| RR13 | Medium | AWS sources not cited or incomplete | Approved; sources read | §13.2, register AWS-06 to AWS-11, GH-01, OA-01 |
| RR14 | Low | Stale review pointer and wrong gateway pointer | Approved | §20.2 FR14, §13.2 cost control, this section |

Decisions are recorded in section 16 (37 accepted, D-37 deferred until the issue 16 drill).
The Owner reviewed the plan, every review finding and each change before it was applied
(criterion 8), on 2026-12-06.

### 20.4 Closing review

| Item | Value |
|---|---|
| Reviewer | Codex, independent read-only review assigned by the Owner |
| Snapshot | Uncommitted draft after the Owner recorded decisions D-01 to D-38; base `98b211b` |
| Date | 2026-12-06 |
| Scope | Section 16 decisions and their consistency with sections 3 to 15 and 17 to 19; the AWS WAF CAPTCHA changes; UV-17; EU-01; the section 20.2 note on approved values |
| Process | The coding agent checked each finding against the source and four AWS WAF pages and showed the Owner a comparison; the Owner approved CR01 to CR05 and CR07 to CR13, and part of CR06 |
| Outcome | 13 findings (6 High, 7 Medium); 12 approved and 1 partly approved by the Owner on 2026-12-06 |

| Finding | Severity | Summary | Disposition | Where addressed |
|---|---|---|---|---|
| CR01 | High | Enterprise sign-in could pass FT without P4a; test tenant ambiguous; MS-19 stale | Approved | §7.5, §15 FT gate, graph and table, P4a exit, MS-19 |
| CR02 | High | Mode B text described an approval bypass | Approved | §7.4 |
| CR03 | High | No enforceable CAPTCHA launch check | Approved | §12.2 visitors, §12.3 launch acceptance, AWS-13, AWS-15 |
| CR04 | High | RC did not require evidence of the transfer mechanism | Approved | §15 RC gate, §13.2 compliance, §12.3, AWS-14 |
| CR05 | High | Recovery drill could pass against an unresolved target | Approved | §13.2 backup and recovery, §13.3, §14 recovery |
| CR06 | High | Public demo questions could carry real personal data | Partly approved: operational visitor data added to the privacy record; free-text questions kept because the demo uses only synthetic data (Owner decision) | §12.2 questions and privacy |
| CR07 | Medium | CI policy still shown as undecided | Approved | §4, P0 exit |
| CR08 | Medium | D-23 placements shown as equal options | Approved | §11, §12.2 data placement, §12.3 |
| CR09 | Medium | Teams pointed to the wrong phases | Approved | §7.2 Teams row, D-16 |
| CR10 | Medium | Tracing text did not reflect D-13 | Approved | §4, §9, §14 tracing |
| CR11 | Medium | TT and EG stale; unverified items pointed at accepted D-15 | Approved | §15 TT and EG, UV-04, UV-09, UV-15 |
| CR12 | Medium | CAPTCHA cost and register entries lacked dated evidence | Approved; sources read | §11, AWS-12 to AWS-15, UV-17, register introduction |
| CR13 | Medium | Closing status ambiguous | Approved | Status line, §9, §12 and §13 introductions, this section; criteria 1 and 9 reconciled by the Owner in issue #88 |
