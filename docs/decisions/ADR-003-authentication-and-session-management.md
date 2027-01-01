# ADR-003: Authentication and Session Management

## Status

Accepted

This ADR accepts the architecture for the next implementation phase. It does
not claim that authentication, session management, identity persistence, or
RBAC is currently implemented.

## Date

2026-08-28

## Context

OIAP is currently a React frontend backed by a FastAPI modular monolith. The
deployed HR Knowledge RAG path supports grounded answers, citations,
insufficient-evidence handling, correlation IDs, and rate limiting, but it has
no real-user authentication or authorization boundary.

The current HR question request includes a caller-provided `tenant_id`. That
value is routing input for the synthetic implementation; it is not verified
identity and must not be treated as an authorization control. Frontend state is
also not a trusted source of tenant, role, department, or permission data.

Real Vora Technologies HR documents must not be introduced until authenticated
identity and deterministic authorization are implemented and validated. The
initial authentication design therefore needs to support immediate account and
session revocation, server-side authorization state, tenant isolation, a
mandatory first-login password change, and a later transition to an approved
enterprise identity provider without making the current RAG behavior depend on
the authentication mechanism.

## Decision drivers

- Authentication must precede authorization.
- Authorization must precede retrieval and disclosure.
- Disabled or otherwise ineligible users must lose access promptly.
- Tenant, department, role, and permission context must be derived server-side.
- Browser JavaScript must not hold reusable authentication tokens.
- Passwords and temporary credentials must never be stored in plaintext.
- The first implementation should fit the existing React and FastAPI modular
  monolith without unnecessary token lifecycle complexity.
- Identity and credential storage must remain replaceable by a future approved
  enterprise IdP or SSO integration.

## Decision

OIAP will initially use opaque server-side sessions for browser authentication.

- The client receives a cryptographically random, meaningless session value
  only through an `HttpOnly` cookie.
- PostgreSQL stores only a cryptographic hash of the session token together
  with the server-side session record. The raw token is not persisted.
- Authentication tokens, session identifiers, refresh tokens, and credentials
  are not stored in `localStorage` or `sessionStorage`.
- The backend resolves the current user, tenant, department, account state,
  roles, and permissions from server-controlled data.
- Backend authorization checks are authoritative. Frontend permission-aware UI
  is a usability feature only.
- User identity and local credentials are represented separately so a future
  IdP can replace local credential verification without replacing the user,
  role, approval, audit, and application-authorization model.
- Passwords will be hashed with Argon2id through a maintained password-hashing
  library in the later implementation phase. This ADR adds no dependency and
  implements no password handling.
- The authentication boundary will remain replaceable by a future approved
  enterprise IdP/SSO adapter. Application authorization will continue to use a
  normalized server-side principal regardless of authentication source.

## Session cookie and lifecycle security

The production session cookie will use:

- `Secure`;
- `HttpOnly`;
- an explicit `SameSite` policy;
- `Path=/`; and
- a `__Host-` cookie name when the final deployment topology permits the
  required secure, host-only cookie semantics.

The final `SameSite` value is deployment-dependent. `Strict` is preferred when
the approved login and navigation flows tolerate it. `Lax` may be selected when
required by an approved same-site navigation flow, with the residual risk
documented and the explicit CSRF controls below still enforced. `SameSite=None`
is not an initial default and would require a separately justified cross-site
deployment, `Secure`, and corresponding CORS and CSRF review.

Sessions will be rotated after:

- successful login;
- successful password change; and
- privilege-sensitive changes where retaining the existing session would risk
  stale or elevated authorization state.

Disabling a user revokes all of that user's sessions immediately. Role or
permission changes must become effective server-side without trusting cached
frontend state; the implementation may revoke affected sessions or use an
equivalent server-side authorization-version check. Sessions require absolute
expiry, an approved idle-expiry policy, explicit revocation, and a cleanup
process for expired and revoked records.

Session identifiers and plaintext credentials must not appear in application,
audit, proxy, or diagnostic logs.

## CSRF approach

Every state-changing cookie-authenticated route will require explicit CSRF
protection. `SameSite` is defense in depth and is not the sole control.

The initial approach will use a synchronizer token bound to the authenticated
server-side session:

1. The backend generates and validates the CSRF token using server-controlled
   session state.
2. The React client obtains the token through an authenticated bootstrap or
   dedicated CSRF response and keeps it in memory, not persistent browser
   storage.
3. The client sends it in a custom header for unsafe methods such as `POST`,
   `PUT`, `PATCH`, and `DELETE`.
4. The backend validates the token and the request `Origin` against an explicit
   trusted-origin allowlist. A carefully defined `Referer` fallback may be used
   only where browser behavior requires it.
5. Safe HTTP methods must not mutate server state. The only exception is the
   session activity time.

The exact trusted origins, cookie `SameSite` value, local-development cookie
handling, reverse-proxy behavior, and whether frontend and API are same-origin
remain deployment-dependent. They must be resolved in configuration and
deployment review before authentication is exposed outside controlled local
development.

## Account and credential states

The durable user account states are:

- `pending`: created but not approved and unable to authenticate;
- `active`: approved and eligible to authenticate, subject to credential and
  temporary lock state;
- `rejected`: approval rejected and unable to authenticate; and
- `disabled`: administratively disabled and unable to authenticate.

Temporary authentication lockout is represented separately by `locked_until`.
It is not another durable account lifecycle state.

The credential flag `must_change_password` records whether a user is restricted
to the first-login credential-change flow. It is not a role or permission.

Pending, rejected, disabled, or currently locked users cannot receive a normal
authenticated session. A temporary lock blocks new sign-ins and password changes.
It does not end existing sessions.

## Initial roles

The initial stable role keys are:

- `employee`;
- `user_manager`;
- `knowledge_contributor`;
- `knowledge_approver`; and
- `system_admin`.

`knowledge_contributor` and `knowledge_approver` remain separate roles to
support separation of duties. A `system_admin` does not automatically gain
access to restricted HR knowledge. Technical administration and content
entitlement are separate concerns, and restricted content requires explicit
authorization.

## Initial permissions

The initial stable permission keys are:

- `profile.read_own`;
- `hr_chat.use`;
- `user.create`;
- `user.read`;
- `user.update`;
- `user.approve`;
- `user.disable`;
- `role.assign`;
- `knowledge.document.submit`;
- `knowledge.document.review`; and
- `knowledge.document.approve`.

Possessing a permission is necessary but may not be sufficient. Tenant,
department, resource scope, account state, approval separation, and document
access policy remain additional server-side conditions.

## Approval rules

- User creation and user approval are separate actions.
- An actor cannot approve their own user-creation request.
- Approval authority is determined by permissions and applicable tenant or
  department scope, not by a hardcoded named person.
- User approval decisions and document approval decisions remain separate
  durable records because they have different targets and invariants.
- Shared application services may provide consistent approval-policy, audit,
  correlation, and separation-of-duties behavior without merging the records.
- Knowledge contributors cannot approve their own document submissions.

## Tenant handling

The authoritative tenant comes from the authenticated principal resolved by
the backend. Frontend tenant state and caller-provided tenant values are never
trusted for authorization.

Repository reads and writes must be tenant-scoped in their database queries.
Fetching a record by an unscoped identifier and relying only on a later
application check is not an acceptable tenant-isolation boundary.

Sign-in and session use require an active tenant. While a tenant is disabled,
its users cannot sign in, and their existing sessions are rejected.

During a separately implemented compatibility transition, the existing
caller-provided `tenant_id` may remain in the HR API contract, but the backend
must use the authenticated principal's tenant and either ignore the caller
value or reject a mismatch without disclosing cross-tenant information.

## First-login behavior

After an eligible actor approves a user:

1. The approved workflow creates an active account, authorized role
   assignments, and a high-entropy temporary credential.
2. Only an Argon2id hash of the temporary credential is stored.
3. The plaintext temporary credential is delivered once through a separately
   approved operational channel and is never stored or logged.
4. The first successful login creates a restricted session while
   `must_change_password` is true.
5. That restricted session may access only current-session inspection,
   password change, and logout operations.
6. A successful password change clears `must_change_password` and rotates the
   session before normal application access is granted.

The delivery channel, expiry period, reset process, and recovery behavior for
temporary credentials remain implementation and operational decisions. They
must be approved before real users are provisioned.

## Bootstrap administrator

The identity foundation requires a one-time, controlled bootstrap mechanism for
the first authorized administrator because normal role assignment and approval
cannot begin without an existing authority.

The later implementation must:

- run through an explicit, auditable administrative procedure outside normal
  public API access;
- be limited to an empty or otherwise verified bootstrap state;
- avoid credentials in source code, migration files, command-line history, and
  logs;
- create only the minimum authority required to begin governed administration;
- force credential rotation on first login; and
- disable or make the bootstrap path safely idempotent after successful use.

This ADR defines no bootstrap credential, secret, employee identity, or command.
The exact operational mechanism requires a separate implementation and security
review before use.

## Alternatives considered

### JWT access and refresh tokens

JWTs are useful for distributed APIs and delegated access, but they are not the
initial choice for the current single React client and FastAPI modular
monolith. Access-token expiry, refresh-token rotation and storage, revocation,
disabled-user handling, and stale role or tenant claims would add complexity
without current evidence that stateless or cross-service authentication is
needed. JWTs may be reconsidered for an approved non-browser API or distributed
service boundary through a later ADR.

### Adopt an external identity provider immediately

An enterprise IdP is the preferred eventual source for organizational SSO and
MFA, but OIAP does not yet have an approved provider, directory mapping,
tenant-discovery model, claims contract, deployment topology, or company
identity owner. Selecting an IdP now would turn unresolved organizational
decisions into implementation assumptions. The initial model therefore keeps
identity separate from local credentials and normalizes the authenticated
principal so an approved IdP can replace credential verification later.

## Consequences

### Positive

- Individual and all-user session revocation is straightforward.
- Current account, tenant, role, and permission state remains server-side.
- Disabled-user and privilege-change handling does not depend on waiting for a
  self-contained token to expire.
- Browser JavaScript does not need access to reusable authentication tokens.
- The approach fits the current modular monolith and PostgreSQL foundation.
- Separation of identity and credentials creates a practical migration boundary
  for a future enterprise IdP.

### Negative and operational costs

- Authenticated requests require a database or bounded server-side session
  lookup and authorization-state resolution.
- Cookie authentication creates explicit CSRF responsibilities.
- Session expiry, revocation, cleanup, monitoring, and incident procedures must
  be implemented and operated.
- PostgreSQL session capacity, indexes, retention, and cleanup behavior require
  measurement.
- Cross-origin frontend/API deployment makes cookie, CORS, trusted-origin, and
  CSRF configuration more complex; same-origin deployment is preferable where
  operationally suitable.
- Migrating to an enterprise IdP later still requires identity linking, claims
  mapping, account lifecycle, session migration, and security validation.

## Security boundaries

- The frontend is untrusted for authentication and authorization decisions.
- Authentication precedes authorization.
- Authorization precedes retrieval and disclosure.
- Authorization is deterministic and deny-by-default.
- The LLM is never an authentication or authorization authority.
- Prompts never decide access.
- LangGraph or any later workflow orchestrator cannot grant access.
- MCP or any later tool interface must call the same authorized application
  services as the HTTP API.
- Tenant and document access filtering must occur before evidence reaches the
  LLM; authorization cannot be repaired by filtering generated output.
- Restricted metadata, titles, counts, excerpts, citations, and existence
  signals must not leak through errors or denied requests.

## Out of scope

This ADR does not implement or decide the detailed design of:

- the document-authorization migration;
- frontend login or first-login UI;
- user-management UI;
- LangGraph;
- MCP;
- ingestion or use of real Vora Technologies documents;
- email, WhatsApp, or voice channels;
- temporary-credential delivery infrastructure;
- a specific external IdP; or
- production deployment secrets and credentials.

No current RAG behavior, frontend behavior, API contract, database schema, or
dependency is changed by this ADR.

## Implementation follow-up

The next approved implementation step is:

`migration 0002_identity_rbac_foundation`

That step must receive its own implementation scope and validation plan. It is
not implemented by this ADR.

## Validation and revisit conditions

Implementation acceptance will require migration, domain, repository,
authentication API, session lifecycle, CSRF, permission enforcement,
cross-role, cross-tenant, disabled-user, and negative authorization tests. The
existing RAG, citation, insufficient-evidence, rate-limit, API-contract,
frontend, theme, and responsive behavior must remain regression protected.

Revisit this decision when an enterprise IdP and identity owner are approved,
non-browser or delegated API access is required, service decomposition creates
a justified distributed authentication boundary, or measured server-side
session cost exceeds agreed operational thresholds.

## Related documents and guidance

- `docs/architecture/system-architecture.md`
- `docs/architecture/mvp-architecture.md`
- `docs/architecture/hr-document-automation-phase1.md`
- `docs/decisions/ADR-001-vector-database.md`
- `docs/decisions/ADR-002-hr-first-document-automation.md`
- `docs/synthetic-data-policy.md`
- OWASP Session Management Cheat Sheet:
  <https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html>
- OWASP Cross-Site Request Forgery Prevention Cheat Sheet:
  <https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html>
- OWASP Password Storage Cheat Sheet:
  <https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html>
- FastAPI security guidance:
  <https://fastapi.tiangolo.com/tutorial/security/>
