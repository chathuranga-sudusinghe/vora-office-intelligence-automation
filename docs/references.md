# Reference register

This register records the external and cross-repository sources behind material engineering
decisions in OIAP. Each entry gives the source, the section used, how it applies, the
verification date and its limits. Entries marked **Unverified** are named in a plan but were
not checked against a current source; they must be verified before the phase, gate or
issue named in their "Required before" column.

Verification method for Microsoft entries: the Markdown or HTML source of each page was read
from the published Microsoft documentation on 2026-12-06. Permission tables on Microsoft Graph
API pages come from shared include files; they were read from those files on the same date.
Microsoft documentation changes without versioning, so each fact must be rechecked before the
phase that depends on it. All Microsoft Graph entries refer to the v1.0 endpoint. Entries marked
"2026-12-06 (review)" were added after the independent review and read from the published page on
that date.

First used by: [OIAP enterprise restructuring plan](implementation/enterprise-restructuring-plan.md)
(issue #88).

## Microsoft Graph: SharePoint and OneDrive

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| MS-01 | [Overview of Selected permissions in OneDrive and SharePoint](https://learn.microsoft.com/en-us/graph/permissions-selected-overview) | Introduction; Selected scope table; "How Selected scopes work" | Least-privilege ingestion identity (plan §7.2, §7.3) | 2026-12-06 | Does not state whether delta and permission listing work under a Selected assignment |
| MS-02 | [driveItem: delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta) | Permissions; Response; "Retrieving the current deltaLink" (`token=latest`); `410 Gone` resync; scanning permissions hierarchies (`Prefer` headers, `Sites.FullControl.All` note) | Delta synchronization, quarantine and D-19 (plan §7.2, §7.4, P4) | 2026-12-06 | Least-privileged application permission listed as `Files.Read.All`; Selected-scope coverage unverified; permission processing requires `Sites.FullControl.All` |
| MS-03 | [List sharing permissions on a driveItem](https://learn.microsoft.com/en-us/graph/api/driveitem-list-permissions) | Introduction (owner and non-owner results); Permissions | D-19 (plan §7.2) | 2026-12-06 | Non-owners receive only permissions that apply to them |
| MS-20 | [Download driveItem content](https://learn.microsoft.com/en-us/graph/api/driveitem-get-content) | Response (`302 Found`, preauthenticated URL) | Egress design (plan §7.2, D-15) | 2026-12-06 (review) | The download host is not documented as fixed; URLs can expire within minutes |
| MS-04 | [Use delta query to track changes in Microsoft Graph data](https://learn.microsoft.com/en-us/graph/delta-query-overview) | Use delta query; state tokens | Synchronization design | 2026-12-06 | General guidance; resource-specific rules take precedence |

## Microsoft Graph: Outlook mail and calendar

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| MS-05 | [user: sendMail](https://learn.microsoft.com/en-us/graph/api/user-sendmail) | Response (`202 Accepted` note) | Uncertain send outcome and `Mail.Send` (plan §7.2, §7.3, §8.2) | 2026-12-06 | Delivery is subject to Exchange Online limits; this page's permission table was not read, and `Mail.Send` is recorded from MS-06 |
| MS-06 | [message: send](https://learn.microsoft.com/en-us/graph/api/message-send) | Permissions (`Mail.Send`); Response (`202 Accepted`) | D-20 (plan §7.2) | 2026-12-06 | Sends an existing mailbox draft; not used under D-20 |
| MS-21 | [Create message](https://learn.microsoft.com/en-us/graph/api/user-post-messages) | Permissions (`Mail.ReadWrite` for delegated and application) | D-20 (plan §7.2) | 2026-12-06 (review) | Creates a mailbox draft; not used under D-20 |
| MS-22 | [Immutable identifiers for Outlook resources](https://learn.microsoft.com/en-us/graph/outlook-immutable-id) | "Immutable ID with sending mail"; "Lifetime of immutable IDs" | Unresolved send handling (plan §7.2, §8.2) | 2026-12-06 (review) | The sent copy may appear later; the page does not give a time bound |
| MS-07 | [List messages](https://learn.microsoft.com/en-us/graph/api/user-list-messages) | Permissions | Delegated mail read (plan §7.3) | 2026-12-06 | Scope choice between `Mail.ReadBasic` and `Mail.Read` depends on whether bodies are needed |
| MS-08 | [calendar: getSchedule](https://learn.microsoft.com/en-us/graph/api/calendar-getschedule) | Permissions (delegated `Calendars.ReadBasic`); request body (`availabilityViewInterval` 5–1440); Response (1000-entry limit) | Availability lookup (plan §7.2, §7.3) | 2026-12-06 | No stated maximum number of schedules or time range |
| MS-09 | [user: findMeetingTimes](https://learn.microsoft.com/en-us/graph/api/user-findmeetingtimes) | Permissions (delegated `Calendars.Read.Shared`) | Meeting suggestions as the signed-in user (plan §7.2, §7.3) | 2026-12-06 | Application permissions not supported |
| MS-10 | [Create event](https://learn.microsoft.com/en-us/graph/api/user-post-events) | Example 1 (`transactionId`) | Event creation retry (plan §7.2, §8.2, P7) | 2026-12-06 | Reduces duplicate creation on retries; not a general idempotency guarantee; the least-privileged permission was not recorded |
| MS-24 | [Get free/busy schedule of users and resources](https://learn.microsoft.com/en-us/graph/outlook-get-free-busy-schedule) | Limits (reported as 20 entities and a period shorter than 62 days) | P7 availability (plan §15) | Unverified | Named by the final independent review; not read by the author |
| MS-25 | [Send Outlook messages from another user](https://learn.microsoft.com/graph/outlook-send-mail-from-other-user) | Overview | Why shared mailboxes are out of scope (plan §7.3, D-33) | Unverified | Named by the final independent review; not read by the author |

## Microsoft Graph: Teams and platform behavior

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| MS-11 | [Send chatMessage in a chat](https://learn.microsoft.com/en-us/graph/api/chat-post-messages) | Permissions (delegated `ChatMessage.Send`; application migration only) | D-16 (plan §7.2) | 2026-12-06 | Personal accounts not supported |
| MS-12 | [Send chatMessage in a channel](https://learn.microsoft.com/en-us/graph/api/channel-post-messages) | Permissions (delegated `ChannelMessage.Send`); migration example (`Teamwork.Migrate.All`) | D-16 (plan §7.2) | 2026-12-06 | As MS-11 |
| MS-13 | [Microsoft Graph throttling guidance](https://learn.microsoft.com/en-us/graph/throttling) | Best practices; `Retry-After` ("except where indicated"); batch throttling | Graph client retry policy (plan §7.2) | 2026-12-06 | Some resources do not return `Retry-After`; service-specific limits vary |
| MS-14 | [Paging Microsoft Graph data](https://learn.microsoft.com/en-us/graph/paging) | How paging works; custom headers for directory resources | Page links and headers (plan §7.2) | 2026-12-06 | Header reapplication is documented for directory resources |
| MS-15 | [Change notifications overview](https://learn.microsoft.com/en-us/graph/change-notifications-overview) | Subscription lifetime; lifecycle notifications | Delta first, notifications later (plan §7.2) | 2026-12-06 | Maximum lifetimes differ per resource |
| MS-16 | [Best practices for working with the Excel API](https://learn.microsoft.com/en-us/graph/workbook-best-practice) | Sessions; throttling | Deferred Excel work (P8) | 2026-12-06 | Not used by any proposed decision yet |

## Microsoft Exchange Online and Entra ID

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| MS-17 | [Role Based Access Control for Applications in Exchange Online](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac) | Overview; limitations (30 minutes to 2 hours cache); migration from Application Access Policies; combination with Entra grants | Application mailbox scoping (plan §7.2, D-08) | 2026-12-06 | Entra tenant-wide grants must be removed for scoping to be effective |
| MS-18 | [ID token claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference) | `groups` claim and overage | App roles instead of group claims (plan §7.2, D-09) | 2026-12-06 | Overage threshold stated for JWT tokens (200 groups) |
| MS-19 | [OAuth 2.0 authorization code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow) | Overview; PKCE; refresh tokens | Entra sign-in and token custody (plan §7.5, §7.6, P4a) | 2026-12-06 | Single-tenant registration accepted (D-10) |
| MS-23 | [Secure applications and APIs by validating claims](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation) | Validate the audience, tenant, subject and actor | Sign-in validation (plan §7.5) | 2026-12-06 (review) | Does not list signature, issuer or lifetime checks; see UV-06 |

## PostgreSQL

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| PG-01 | [PostgreSQL 16: Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html) | §5.8: bypass by superusers, `BYPASSRLS` and owners; `FORCE ROW LEVEL SECURITY`; default deny; `USING` and `WITH CHECK`; referential integrity checks bypass row security | Plan §10, P2 | 2026-12-06 (review) | The RDS engine minor version was not checked |
| PG-02 | [PostgreSQL 16: Privileges](https://www.postgresql.org/docs/16/ddl-priv.html) | Default privileges granted to `PUBLIC` (database `CONNECT` and `TEMPORARY`) | Shared-instance demo option (plan §12.2, D-23) | Unverified | Named by the second independent review; not read by the author |
| PG-03 | [PostgreSQL 16: SELECT](https://www.postgresql.org/docs/16/sql-select.html) | The locking clause (`FOR UPDATE`, `SKIP LOCKED`) | Work queue claim (plan §4, P3) | Unverified | Named by the final independent review; not read by the author |

## AWS

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| AWS-01 | [Access AWS services through AWS PrivateLink](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-aws-services.html) | Overview | Interface endpoints serve AWS services only (plan §11) | 2026-12-06 (review) | Does not cover Entra or Graph |
| AWS-02 | [Amazon ECS service auto scaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-auto-scaling.html) | Overview | Scale-to-zero metric source (plan §11) | Unverified | Named by the independent review; not read by the author |
| AWS-03 | [AWS Fargate pricing](https://aws.amazon.com/fargate/pricing/), [VPC pricing](https://aws.amazon.com/vpc/pricing/), [RDS for PostgreSQL pricing](https://aws.amazon.com/rds/postgresql/pricing/), [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), [Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/), [KMS pricing](https://aws.amazon.com/kms/pricing/) | Pricing dimensions | Cost drivers and inputs (plan §11) | Unverified | No price or ranking is taken from these pages; see UV-04 |
| AWS-04 | [Restrict access to Application Load Balancers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html) | Overview | Origin restriction (plan G13, §12.2, D-34) | Unverified | Named by the final independent review; not read by the author |
| AWS-05 | [Use managed cache policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-cache-policies.html) | Caching disabled policy | No shared caching of session responses (plan §12.2) | Unverified | Named by the final independent review; not read by the author |
| AWS-06 | [Introduction to RDS backups](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.html) | Introduction to backups | Automated backups (plan §13.2, D-37) | 2026-12-06 (review) | Retention limits are not stated on this page; live settings are UV-16 |
| AWS-07 | [Best practices for AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-best-practices.html) | Update frequency (at least daily); setting budget alerts (actual alerts once per period); advanced options (include or exclude credits) | Cost control (plan §13.2) | 2026-12-06 (review) | Alerts notify only; they do not stop spending |
| AWS-08 | [Restoring a DB instance to a specified time](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html) | Introduction (transaction logs uploaded every five minutes; restore creates a new instance) | Recovery point and drill (plan §13.2, D-37) | 2026-12-06 (review) | Upload cadence does not by itself prove a five-minute recovery point |
| AWS-09 | [Multi-AZ DB instance deployments](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html) | Introduction (synchronous standby in another zone) | Failover option (plan §13.2, D-37) | 2026-12-06 (review) | Typical failover time not stated |
| AWS-10 | [ECS deployment circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html) | How the circuit breaker detects failures (rollback to the most recent `COMPLETED` deployment; stalls if none) | Release management (plan §13.1, §13.2) | 2026-12-06 (review) | Rolling update controller only |
| AWS-11 | [Using AWS WAF with Amazon CloudFront](https://docs.aws.amazon.com/waf/latest/developerguide/cloudfront-features.html) | How AWS WAF works with distribution types | WAF on CloudFront (plan §13.2) | 2026-12-06 (review) | Web ACL region requirement not stated on this page |
| AWS-12 | [AWS WAF pricing](https://aws.amazon.com/waf/pricing/) | Pricing through January 31, 2027; "AWS WAF pricing is changing on February 1, 2027"; pricing from February 1, 2027 | Demo cost inputs (plan §11, D-27) | 2026-12-06 (review) | Through 31 January 2027, CAPTCHA is billed per submitted attempt, plus web ACL, rule and request charges; from 1 February 2027, web ACL, rule, CAPTCHA and Challenge charges are removed and usage is billed by protected resource and request. No price is used in the plan (UV-04) |
| AWS-13 | [CAPTCHA and Challenge in AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/waf-captcha-and-challenge-actions.html) | CAPTCHA and Challenge action behavior | Session admission (plan §12.2, §12.3) | 2026-12-06 (review) | A matching request with a valid token continues evaluation; a missing, invalid or expired token is blocked (CAPTCHA: HTTP 405). Token immunity times are on a separate page not read |
| AWS-14 | [Resources that you can protect with AWS WAF](https://docs.aws.amazon.com/waf/latest/developerguide/how-aws-waf-works-resources.html) | Amazon CloudFront distributions | Web ACL region for CloudFront (plan §15 RC gate, D-17) | 2026-12-06 (review) | The web ACL and its rule groups and sets are created in US East (N. Virginia), `us-east-1` |
| AWS-15 | [CAPTCHA JavaScript API](https://docs.aws.amazon.com/waf/latest/developerguide/waf-js-captcha-api.html) | Using the CAPTCHA JavaScript API | Browser integration (plan §12.2) | 2026-12-06 (review) | The page loads `jsapi.js` from the integration URL and needs an encrypted API key listing valid client domains; a web ACL CAPTCHA rule verifies the token |
| AWS-16 | [AWS IAM User Guide: Configure a role for the GitHub OIDC identity provider](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html#idp_oidc_Create_GitHub) | Limit role assumption with the GitHub `sub` condition key | Exact trust conditions in the Terraform bootstrap and production roots (#100) | 2026-12-08 | Live IAM trust and role assumption are unverified |

## Python packaging

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| PY-01 | [uv: Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) | `--locked`; editable installs; default groups | P0 exit criterion | 2026-12-06 | The migration itself needs a separate issue and approval |
| PY-02 | [uv: Managing dependencies](https://docs.astral.sh/uv/concepts/projects/dependencies/) | Dependency groups | P0 | 2026-12-06 | As PY-01 |
| PY-03 | [uv: Using uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/) | Non-editable installs; dev dependencies | P0 image build | 2026-12-06 | As PY-01 |
| PY-04 | [uv: Using uv in GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/) and [astral-sh/setup-uv](https://github.com/astral-sh/setup-uv) | Installation; caching | P0 CI | 2026-12-06 | Pinned in issue #107 to `v10.4.2` at `36300bab3f61b84e19f32b6bd26b7897f3c7e951`, tag read through the GitHub API on 2026-12-21 |
| PY-05 | [uv: The uv build backend](https://docs.astral.sh/uv/concepts/build-backend/) | Module discovery: the default module root is `src`, and the module name is the project name with dashes replaced by underscores | `uv_build` backend for `vora-oiap` with `src/vora_oiap/` (issue #107) | 2026-12-21 | Checked through a search summary of the official page; the build itself is checked by the CI container job |
| PY-06 | [Astral: uv audit](https://astral.sh/blog/uv-audit) and [uv preview features](https://docs.astral.sh/uv/concepts/preview/) | `uv audit` scans locked dependencies for known vulnerabilities; it is a preview feature | CI dependency scan (issue #107) | 2026-12-21 | Preview: flags and output can change. `--locked` confirmed with `uv audit --help` on uv 0.13.12; the `audit-command` preview flag follows the Vora Academic Intelligence Platform workflow |
| PY-07 | [PEP 790: Python 3.15 Release Schedule](https://peps.python.org/pep-0790/) and [Download Python](https://www.python.org/downloads/) | Release schedule; lifespan | Python version (D-40, issue #109) | 2026-12-22 | 3.15.3 was the latest release. Last regular bugfix release planned for 2028-10-03, and security fixes until about October 2031; future dates can change |
| PY-08 | [uv: Python versions](https://docs.astral.sh/uv/concepts/python-versions/) and [uv 0.13.15 release](https://github.com/astral-sh/uv/releases/tag/0.13.15) | Managed Python distributions; Python version files; automatic downloads | Python in CI and local setup (D-40, issue #109) | 2026-12-22 | uv downloads CPython from the Astral `python-build-standalone` project, not from python.org. Available versions are fixed for each uv release: uv 0.13.12 installs 3.15.2, and 3.15.3 needs uv 0.13.15. The image uses 3.15.3 from the Docker base image |
| PY-09 | [uv: Installing uv](https://docs.astral.sh/uv/getting-started/installation/) | Standalone installer: a specific version can be requested in the URL | Local setup in `docs/development.md` (issue #111) | 2026-12-29 | The page shows uv 0.14.0, and OIAP requires uv 0.13 |
| PY-10 | [uv: Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) | `--locked`; editable installation; development dependencies | Local setup in `docs/development.md` (issue #111) | 2026-12-29 | Newer check of the page in PY-01 |

## Docker

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| DK-01 | [Docker: Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/) | Publishing ports: a port published on `127.0.0.1` is reachable only from the Docker host | Disposable database in `docs/development.md` (issue #111) | 2026-12-29 | Before Docker 28.0.0, hosts on the same network segment could reach such ports |

## Node.js

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| JS-01 | [Node.js Release Working Group](https://github.com/nodejs/Release) | Release schedule | Node.js version (D-40, issue #109) | 2026-12-22 | Node.js 26 is Active LTS since 2026-10-28, moves to maintenance on 2027-10-20 and reaches end of life on 2029-04-30; future dates can change |

## GitHub

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| GH-01 | [Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) | Deployment protection rules; required reviewers (on GitHub Free, Pro or Team plans, only for public repositories); administrators can bypass by default and bypass can be disallowed | Production promotion (plan §13.2, D-35) | 2026-12-06 (review) | The repository's visibility, plan and live settings were not checked |
| GH-02 | [Linking a pull request to an issue](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) | Linking a pull request to an issue using a keyword: keywords in a PR description apply only when the PR targets the default branch; a closing keyword in a commit message closes the issue when the commit is merged into the default branch | Closure rule in `AGENTS.md`; adoption record, automatic issue closure | 2026-12-06 | Read with a plain HTTP request; repository auto-close setting not inspected |
| GH-03 | [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) and [About rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets) | Availability: in private repositories only with GitHub Pro, Team or Enterprise plans | Adoption record, branch protection gap and target host controls | 2026-12-06 | The repository owner's GitHub plan is pending Owner evidence |
| GH-04 | [Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository) | Granting bypass permissions: "For pull requests only" requires the bypass actor to open a pull request, and the bypass is recorded in the pull request and audit log | Adoption record, target host controls | 2026-12-06 | Bypass actors are roles, teams or apps; applied by the Owner after issue #97 |
| GH-05 | [GitHub Actions OIDC reference](https://docs.github.com/en/actions/reference/security/oidc) and [REST API endpoints for GitHub Actions OIDC](https://docs.github.com/en/rest/actions/oidc) | Example subject claims, Immutable subject claims, and Get the customization template for a repository | Environment-scoped immutable subjects following the repository rename (#100) | 2026-12-08 | Owner verified the default immutable template through the repository API. Live tokens and role assumption are unverified |
| GH-06 | [GitHub Actions policy now supports blocking and SHA pinning actions](https://github.blog/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/) and [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) | A workflow that uses an action not pinned to a full commit SHA fails when pinning is required; allowed-action patterns | `ci.yml` pins and the three allowed actions (issue #107) | 2026-12-21 | Live repository settings read through the REST API on 2026-12-21: `sha_pinning_required` true; allowed patterns `actions/checkout@*`, `actions/setup-node@*` and `astral-sh/setup-uv@*`; actions created by GitHub not allowed by default |
| GH-07 | [Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks) | Skipped jobs report success; a job that depends on others needs `always()`; workflows skipped by path filters leave required checks pending | `CI gate` job design and running every job on every pull request (issue #107) | 2026-12-21 | Checked through a search summary. The ruleset `protected-branch-integrity` requiring `CI gate` (strict) on `dev` and `main` was read through the REST API on 2026-12-21 |
| GH-08 | [Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass-before-merging) | Require status checks to pass before merging: with the strict setting, the topic branch must be up to date with the base branch | Sync gap in the adoption record (issue #111) | 2026-12-28 | The effect on a sync pull request is inferred and not tested |
| GH-09 | [Dependabot options reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference) | `commit-message`, `cooldown` (3 days by default, not for security updates), `groups`, `ignore`, `schedule` | `.github/dependabot.yml` (issue #111) | 2026-12-28 | The result on GitHub is not tested before the merge |
| GH-10 | [Dependabot supported ecosystems and repositories](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories) | Supported ecosystems maintained by GitHub; Docker; GitHub Actions | `.github/dependabot.yml`; uv and pgvector gaps in the adoption record (issue #111) | 2026-12-28 | Lists uv v0.11 and npm v7 to v12. Does not say whether service images in workflow files are updated |
| GH-11 | [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) | CODEOWNERS file location; CODEOWNERS syntax; CODEOWNERS and branch protection | `.github/CODEOWNERS` (issue #111) | 2026-12-28 | The result on GitHub is not tested before the merge |
| GH-12 | [Approving a pull request with required reviews](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews) | Note: authors cannot approve their own pull requests | Code owner exception in the adoption record (issue #111) | 2026-12-28 | Vendor behavior, not tested in this repository |
| GH-13 | [Creating a default community health file](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file) | A default file from the `.github` repository is shown for a repository that has no file of that type, and it is not included in clones | Central code of conduct and security policy (issue #119) | 2026-12-29 | The display for this repository is not tested before the merge |
| GH-14 | [Creating a commit with multiple authors](https://docs.github.com/en/pull-requests/how-tos/commit-changes/creating-a-commit-with-multiple-authors) | `Co-authored-by` trailers, one line for each co-author; the address must belong to the co-author's GitHub account to count as a contribution | AI credit pilot in the adoption record (issue #121) | 2026-12-29 | Checked through a search summary. Does not cover `Reviewed-by`, which is a project choice |
| GH-15 | [Email addresses reference](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference) | The `ID+USERNAME@users.noreply.github.com` address format | Codex address in the AI credit pilot (issue #121) | 2026-12-29 | Checked through a search summary. Confirms the format, not who owns the account |
| GH-16 | [Viewing a project's contributors](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-a-projects-contributors) | The graph shows the top 100 contributors, counts commits on the default branch and leaves out merge commits | First-use check of the AI credit pilot (issue #121) | 2026-12-29 | Checked through a search summary. Whether co-authors are shown on github.com was not confirmed |
| GH-17 | [Configuring commit squashing for pull requests](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/configuring-commit-squashing-for-pull-requests) | Default squash commit messages | Trailers in the final squash message (issue #121) | 2026-12-29 | Checked through a search summary. The message is checked at each merge |
| GH-18 | [Public GitHub profile `codex`](https://github.com/codex) | The profile describes OpenAI's coding agent and links to `openai.com/codex` | Expected account for the Codex address in the AI credit pilot (issue #121) | 2026-12-29 | Profile text checked through a search summary. It does not confirm the account ID 267193182 or which account the address links to. The first use checks this |
| GH-19 | [Managing environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments#creating-an-environment) | Creating an environment: a workflow that names a missing environment creates it without protection rules | The `database-tests` environment in the approval trial, ended 2026-12-30 (issue #123) | 2026-12-30 | Checked through a search summary. Required reviewers are covered by GH-01 |
| GH-20 | [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) and [Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) | `needs`: a job is skipped when a job it needs fails or is skipped, unless a condition lets it continue; the values of `needs.<job_id>.result` | Condition of the `Database` job in the approval trial, ended 2026-12-30 (issue #123) | 2026-12-30 | Checked through a search summary. The result of a rejected approval is tested on GitHub |
| GH-21 | [Variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) | `CI` is always `true` in GitHub Actions | Missing `TEST_DATABASE_URL` fails in CI (issue #123) | 2026-12-30 | Checked through a search summary |
| GH-22 | [Configuring default setup for code scanning](https://docs.github.com/en/code-security/code-scanning/enabling-code-scanning/configuring-default-setup-for-code-scanning) | Setup steps, languages and query suites | CodeQL setup (issue #123) | 2026-12-30 | Checked through a search summary |
| GH-23 | [Code scanning merge protection](https://docs.github.com/en/code-security/concepts/code-scanning/merge-protection#exceptions-and-limitations) | Exceptions and limitations: Dependabot pull requests analyzed by default setup; all lines of an alert must be in the pull request diff | Code scanning rule and its gap (issue #123) | 2026-12-30 | Checked through a search summary. Blocking is not tested in this repository |
| GH-24 | [About the tool status page](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page#how-codeql-defines-scanned-files) | How CodeQL defines scanned files: a file counts when some of its lines were processed | Code scanning record (issue #123) | 2026-12-30 | Checked through a search summary |
| GH-25 | [About setup types for code scanning](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types#about-default-setup) | Default setup does not scan pull requests from forks, and weekly scans start after a push or pull request triggers a scan | Code scanning record and gap (issue #123) | 2026-12-30 | Checked through a search summary |
| GH-26 | [Framework issue 51](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/issues/51) | Proposed conditions for automatic database tests in CI with synthetic data | Temporary exception in the adoption record and D-18 (issue #123) | 2026-12-30 | An open proposal, not a released rule. Its text can change |
| GH-27 | [Events that trigger workflows: `schedule`](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) | Runs on the default branch; `timezone`; turned off after 60 days without activity in a public repository | `security-scan.yml` and its gap (issue #123) | 2026-12-30 | Vendor behavior, not tested in this repository |

## OpenAI

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| OA-01 | [Data controls in the OpenAI platform](https://developers.openai.com/api/docs/guides/your-data) | Introduction (API data not used for training unless opted in); abuse monitoring retention (up to 30 days by default); data residency controls; Zero Data Retention (approval-gated) | Provider data handling (plan §13.2, D-17) | 2026-12-06 (review) | Regions are listed in a separate guide not read; the OIAP project's settings were not checked |

## Anthropic

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| AN-01 | [Claude Code: All settings](https://code.claude.com/docs/en/settings-reference) | `attribution`: the default commit trailer uses `noreply@anthropic.com` | Claude address in the AI credit pilot (issue #121) | 2026-12-29 | Checked through a search summary. The linked GitHub account is not tested. The default uses the model name, and the pilot uses `Claude` |

## Security scanning tools

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| SC-01 | [Gitleaks 8.30.1 release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) | Version 8.30.1 | Git history scan (issue #123) | 2026-12-30 | Checked through a search summary. Options were confirmed by the two scan runs |
| SC-02 | [git clone](https://git-scm.com/docs/git-clone#Documentation/git-clone.txt---mirror) and [git log](https://git-scm.com/docs/git-log) | `--mirror` maps all refs of the source; `--all` includes all refs | Coverage of the Git history scan (issue #123) | 2026-12-30 | Checked through a search summary. The refs in the copy were not listed |
| SC-03 | [zizmor: Usage](https://docs.zizmor.sh/usage/) | Operating modes; exit codes; ignoring results | Workflow check in `ci.yml` (issue #123) | 2026-12-30 | The page follows the latest version, 1.34.0. Exit codes 0, 13 and 14 were seen with 1.33.1 |
| SC-04 | [zizmor: Release notes](https://docs.zizmor.sh/release-notes/) | 1.33.1 and 1.34.0 | zizmor version in `pyproject.toml` (issue #123) | 2026-12-30 | 1.34.0 was released on 2026-12-29 and is not used yet |
| SC-05 | [zizmor: `dependabot-cooldown`](https://docs.zizmor.sh/audits/#dependabot-cooldown) | Audit rule | Cooldown gap in the adoption record (issue #123) | 2026-12-30 | Read from the tool output, which links to this page |
| SC-06 | [anchore/scan-action v7.4.3](https://github.com/anchore/scan-action/tree/11983a512817154c80a9db660c1a184be7513ed6) | Inputs; `action.js`; `GrypeVersion.js` | Image scan in `ci.yml` and `security-scan.yml` (issue #123) | 2026-12-30 | Installs Grype v0.122.1 at run time. Run on GitHub on 2026-12-30 |
| SC-07 | [Grype: Filter scan results](https://oss.anchore.com/docs/guides/vulnerability/filter-results/) | `--fail-on`; `--only-fixed`; ignore rules | Image scan rule (issue #123) | 2026-12-30 | Vendor documentation. Run on GitHub on 2026-12-30 |

## Testing and lint tools

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| TC-01 | [coverage.py: Change history](https://coverage.readthedocs.io/en/latest/changes.html) | 7.18.1: branch measurement fix for Python 3.14 and later | coverage version in `pyproject.toml` (issue #123) | 2026-12-30 | Checked through a search summary |
| TC-02 | [coverage.py: Configuration reference](https://coverage.readthedocs.io/en/latest/config.html) | `fail_under`; `precision`; `source_pkgs`; branch measurement | Backend coverage in `pyproject.toml` and `ci.yml` (issue #123) | 2027-01-01 | Checked through a search summary. Exit code 2 below the minimum was seen with 7.18.1 |
| TC-03 | [Vitest: coverage](https://vitest.dev/config/coverage) | `include`; `exclude`; `thresholds` with glob patterns | Frontend coverage in `frontend/vite.config.ts` (issue #123) | 2027-01-01 | Checked through a search summary |
| TC-04 | [Oxlint: Command-line interface](https://oxc.rs/docs/guide/usage/linter/cli) | `--deny-warnings` | `lint` script in `frontend/package.json` (issue #123) | 2026-12-30 | Checked through a search summary and the help text of 1.99.0 |

## Release conventions

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| RL-01 | [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) | Guiding Principles; Types of changes; Unreleased; Confusing Dates; file name | `CHANGELOG.md` format and the release rules in `CONTRIBUTING.md` (issue #92) | 2026-12-06 | Comparison links at the bottom of the file are shown in the example, not stated as a rule. The unversioned "Development history before the first release" section is a project addition, not part of the format |
| RL-02 | [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) | Summary; items 1 and 4 to 8; FAQ on the "v" prefix | Version numbers and `vX.Y.Z` tags; the first release is `v0.1.0` (changed from 1.0.0 in issue #111) | 2026-12-06 | History before `v0.1.0` is unversioned (project rule) |

## Project licensing

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| LIC-01 | [Central intellectual property policy, release v1.1.0](https://github.com/chathuranga-sudusinghe/.github/blob/v1.1.0/docs/intellectual-property.md#proprietary-portfolio-licensing-standard-v10) | Proprietary Portfolio Licensing Standard v1.0; project adoption and relicensing | Scope, reservations, and preserved permissions in the OIAP license (issue #102) | 2026-12-08 | Project policy. The linked central reference register records the underlying legal sources and their limits |
| LIC-02 | [Sri Lanka Intellectual Property Act No. 36 of 2003, WIPO Lex](https://www.wipo.int/wipolex/en/legislation/details/6705) | §§6–16 and 160 | Protected material, ownership, exceptions, signed agreements, and undisclosed information | 2026-12-08 | Enacted text. Applicability depends on the facts and jurisdiction |
| LIC-03 | [GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) | §§D and J | Public technical inspection, platform permissions, and AI-related rights | 2026-12-08 | Published terms. The applicable account agreement governs |
| LIC-04 | [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0) | §§2–6 and 7–8 | Preservation of valid historical grants and third-party obligations. Warranty and liability drafting reference | 2026-12-08 | The Apache terms apply where that license validly covers the material or revision |
| LIC-05 | [Sri Lanka Unfair Contract Terms Act No. 26 of 1997](https://www.parliament.lk/uploads/acts/gbills/english/3517.pdf) | §§2–4 and 10 | Limits on exclusions for negligence and breach of contract, and the reasonableness test for LICENSE §6 | 2026-12-08 | Application depends on the circumstances, including statutory scope and the nature of the liability |
| LIC-06 | [Sri Lanka Consumer Affairs Authority Act No. 9 of 2003](https://caa.gov.lk/web/images/Act/CAA_Act_E.pdf#page=18) | §32 | Preservation of applicable implied consumer warranties in LICENSE §6 | 2026-12-08 | Applies to qualifying supply of goods or services to consumers in the course of business |

## European Union law

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| EU-01 | [Regulation (EU) 2016/679 (General Data Protection Regulation)](https://eur-lex.europa.eu/eli/reg/2016/679/oj) | Chapter V (Articles 44–49), transfers of personal data to third countries | Data-protection baseline and transfers (plan D-17) | Unverified | Not read by the author |

## Unverified items

| ID | Item | Named in | Candidate source | Required before |
|---|---|---|---|---|
| UV-01 | LangGraph PostgreSQL checkpointer package, version and API | Plan §9, D-05 | LangGraph persistence documentation | ADR-013 |
| UV-02 | OpenAI Python SDK default timeout and retry values | Plan §2, G2 | openai-python documentation for the pinned version (`openai==3.1.0`) | ADR-007 |
| UV-03 | OWASP Top 10 for LLM Applications and OWASP ASVS: current versions | Plan §14 | OWASP project pages | Security test plan in P1 |
| UV-04 | AWS prices for every cost driver | Plan §11 | AWS-03 pages | Issue 19 budget approval |
| UV-05 | Microsoft 365 developer or test tenant eligibility and licensing | Plan §11, D-11 | [Developer Program FAQ](https://learn.microsoft.com/en-us/office/developer-program/microsoft-365-developer-program-faq) | TT |
| UV-06 | Full list of ID token checks (signature, issuer, lifetime) | Plan §7.5 | [Entra OpenID Connect documentation](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc) | ADR-010 |
| UV-07 | Selected-scope coverage of `driveItem` delta and content download | Plan §7.2 | Not settled by MS-01 or MS-02; needs a test on the test tenant | ADR-012 |
| UV-08 | Least-privileged permission for creating events through the write client | Plan §7.3 | MS-10 permission table | ADR-011 |
| UV-09 | Hosts used by SharePoint preauthenticated download URLs | Plan §7.2 | Not documented (MS-20); needs observation on the test tenant | Issue 7 and EG for the worker |
| UV-10 | Disclosure, privacy-notice, cookie and bot-check rules for the public demo in each market served | Plan §12.2 | No single source; needs an Owner-approved privacy assessment | PD launch acceptance |
| UV-11 | Deduplication window of the event `transactionId` | Plan §8.2 | Graph event resource documentation | ADR-013 |
| UV-12 | Exchange permission propagation and mailbox scoping on the test tenant | Plan §19 | MS-17 plus a test-tenant check | P6 |
| UV-13 | Live use of the deterministic demo identity, runbook execution and password distribution | Plan §12.1 | Owner operational evidence | PD cutover |
| UV-14 | Database identity used by each live process | Plan G5 | Owner operational evidence (task definitions and secrets) | P2 |
| UV-15 | Network topology beyond the ALB ingress, public IP and egress rules | Plan §19 | Owner operational evidence (Terraform state or AWS configuration) | Issue 7 and EG |
| UV-16 | RDS backup retention, point-in-time recovery and Multi-AZ settings | Plan §13.1 | Owner operational evidence (RDS configuration), then Terraform import (D-30) | PRD |
| UV-17 | Live AWS WAF configuration, CAPTCHA behaviour on the deployed path and actual cost | Plan §12, D-27 | Documented behaviour and pricing verified in AWS-12 to AWS-15; deployed checks in plan §12.3 | PD launch acceptance |
| UV-18 | Codex default instruction budget (`project_doc_max_bytes`, 32 KiB) and Claude Code direct `AGENTS.md` loading and its listing in `/context` by version | Adoption record, fresh-session checks (cited from IN-06) | OpenAI Codex configuration reference; Anthropic Claude Code memory documentation, checked against the installed builds | Claiming instruction budgets or complete loading as verified |

## Cross-repository sources

These sources are private Vora repositories, cited by commit. Links open only for people with
access.

| ID | Source | Section | Applies to | Read | Limits |
|---|---|---|---|---|---|
| IN-01 | [AI Agent Governance Framework `v3.0.1`, `docs/governance-core.md`](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/governance-core.md), commit `ff14ec65e23bdb44577a995c3c21a4aef453d753` | §8.1 status terms; §8.5 reference records | Status terms and this register | 2026-12-06 | Private repository |
| IN-02 | Vora AIP, `docs/project-plan.md`, commit `7e73c59678165ac192302c1c55a3aa52cfb19387` | "Current status" (lines 607–624); "Institution context" (lines 342–350); "Public demo"; decisions D11, D18, D22, D25, D26, D33, D37 | Plan §1, §4, §10 and §12 | 2026-12-06 | Historical source. OIAP has not used it since 2026-12-29. |
| IN-03 | [Vora company operating system, `policies/responsible-ai-use.md`](https://github.com/chathuranga-sudusinghe/vora-company-operating-system/blob/91901ad8e5b779d5a70b1ba901d2ca26407f3d22/policies/responsible-ai-use.md), commit `91901ad8e5b779d5a70b1ba901d2ca26407f3d22` | AI-assisted work and tool approval rules | Plan review process | 2026-12-06 | Private repository |
| IN-04 | [AI Agent Governance Framework `v3.0.1`, `docs/governance-core.md`](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/governance-core.md), commit `ff14ec65e23bdb44577a995c3c21a4aef453d753` | §§1–13: classification of every section; §5.4 issue closure; §7.1 files and layout; §13 enforcement layers | Clause map and enabled paths in `docs/framework/agent-governance-adoption.md` (issue #95) | 2026-12-06 | Private repository; file blob checked against the pinned commit |
| IN-05 | [AI Agent Governance Framework `v3.0.1`, `docs/project-adoption.md`](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/project-adoption.md), commit `ff14ec65e23bdb44577a995c3c21a4aef453d753` | §§1–5: baseline, sources and applicability, candidate review, verification before acceptance, adoption record | Adoption record structure and verification (issues #94 and #95) | 2026-12-06 | Private repository; file blob checked against the pinned commit |
| IN-06 | [AI Agent Governance Framework `v3.0.1`, `docs/ai-tool-governance.md`](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/ai-tool-governance.md), commit `ff14ec65e23bdb44577a995c3c21a4aef453d753` | Risk profiles; OpenAI Codex; Anthropic Claude Code; Verify before use; Owner instruction checks; Owner enforcement checks | Risk profile, tool inventory, fresh-session checks and enabled paths in the adoption record | 2026-12-06 | Private repository; file blob checked against the pinned commit. Vendor facts it cites (Codex 32 KiB default, Claude Code `AGENTS.md` loading by version) were not rechecked against OpenAI or Anthropic pages for issue #95; observed desktop behavior is recorded separately in the adoption record |

## Adopted framework releases

Public repositories by Chathuranga Sudusinghe, cited by commit and read on 2026-12-28 for issue
#111. The [adoption record](adoption.md) shows how each one is used and when it takes
effect.

| ID | Source | Section | Applies to | Verified | Limits |
|---|---|---|---|---|---|
| FW-01 | [AI Agent Governance Framework v3.4.0, governance core](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md) | §§1–13 | `AGENTS.md`; rule coverage, review policy and known gaps in the adoption record | 2026-12-28 | Replaces IN-01 and IN-04 from the effective date |
| FW-02 | [AI Agent Governance Framework v3.4.0, project adoption](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/project-adoption.md) | §§1–5; Migrate an existing project | Adoption steps and activation record | 2026-12-28 | Replaces IN-05 from the effective date |
| FW-03 | [AI Agent Governance Framework v3.4.0, AI tool governance](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/ai-tool-governance.md) | Common controls; Verify before use; Owner instruction checks | Execution paths and fresh-session checks | 2026-12-28 | Replaces IN-06 from the effective date. The vendor facts it cites were not checked again (UV-18) |
| FW-04 | [Centralized Repository Governance v1.4.0, governance policy](https://github.com/chathuranga-sudusinghe/.github/blob/c9fa06ffd671a35823a057291087fb37ebedd527/GOVERNANCE.md) | Classify before sharing; Contributions and releases; Framework adoption | Classification, issue closure and framework applicability | 2026-12-28 | Applies to this personal account |
| FW-05 | [Centralized Repository Governance v1.4.0, setup checklist](https://github.com/chathuranga-sudusinghe/.github/blob/c9fa06ffd671a35823a057291087fb37ebedd527/docs/repository-setup-checklist.md) | Project initialization and migration; Engineering and Governance README section | Adoption record; README section planned in issue #111 | 2026-12-28 | As FW-04 |
| FW-06 | [AI/ML Engineering Framework v3.0.0, requirements](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework/blob/88e7282fa96a0220a0846884f336ae12cbb0afe8/framework/requirements.md) and [profiles](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework/blob/88e7282fa96a0220a0846884f336ae12cbb0afe8/framework/profiles.md) | Requirement areas; Common core; Capability overlays | Engineering requirement areas in the adoption record | 2026-12-28 | Selection only. The link to criteria and evidence is child issue 3 of #106 |
| FW-07 | [VORA Platform Infrastructure v1.0.0, README](https://github.com/chathuranga-sudusinghe/vora-platform-infrastructure/blob/3d1d4750d6f8bf0a9441c8c7e223666ddadf9855/README.md) | Infrastructure ownership and reuse; Terraform state management | Platform use in the adoption record | 2026-12-28 | OIAP has not deployed on it yet |
