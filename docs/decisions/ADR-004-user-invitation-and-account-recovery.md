# ADR-004: User Invitation and Account Recovery

## Status

Accepted

## Date

2026-09-03

## Context

OIAP is deployed and is continuing beyond its original synthetic MVP
demonstration boundary. The identity and RBAC foundation, local email/password
authentication, Argon2id password hashing, opaque server-side sessions, CSRF
protection, first-login password change, and bounded production-demo identity
operations now exist. Normal production employee onboarding and self-service
account recovery do not.

ADR-003 selected the stable authentication and authorization boundaries. It
also described a temporary-credential first-login flow while its delivery and
recovery mechanisms were unresolved. Requiring an administrator or company
operator to generate, deliver, or retain a user's password is not the normal
production lifecycle OIAP now needs. Users must instead prove control of their
registered OIAP login email using a short-lived one-time password (OTP), then
choose their own password.

This ADR extends ADR-003. It preserves its local-credential separation,
Argon2id direction, opaque server-side sessions, server-controlled principal,
tenant isolation, deny-by-default authorization, CSRF controls, account states,
RBAC terminology, one-time bootstrap requirement, and future IdP/SSO boundary.
For normal user onboarding, it refines ADR-003's temporary-credential
first-login sequence by replacing the administrator-delivered temporary
password with email OTP activation and user-selected first-password setup. The
historical production-demo provisioning and password-reset procedures remain
special operational tooling; they do not define normal employee lifecycle
behavior.

The current database enforces email uniqueness within a tenant, not globally.
OIAP will retain that boundary. Local login and recovery will require an
explicit company identifier so the backend can route to and resolve the
candidate tenant before performing a tenant-scoped identity lookup. The company
identifier is caller-supplied input, not authoritative tenant or authorization
data. The backend validates and resolves the authoritative tenant server-side,
and it never searches other tenants when the supplied company context does not
produce an eligible result.

## Decision drivers

- Users must choose and control their own permanent passwords.
- Administrators must not know, email, retain, or maintain end-user passwords.
- Activation and recovery must prove control of the registered OIAP login
  email without treating email delivery alone as authorization.
- OTP disclosure, database theft, replay, brute force, resend abuse, and
  account enumeration must be bounded.
- User, tenant, department, roles, permissions, account state, and credential
  state must remain server-controlled and tenant-scoped.
- Password recovery must revoke existing access and return the user to normal
  authentication.
- The design must preserve ADR-003's opaque server-side sessions and future
  enterprise IdP/SSO migration boundary.
- Email delivery must be replaceable and must not own identity or security
  policy.
- Security-relevant lifecycle actions must be auditable without recording
  credential material.

## Decision

OIAP will implement tenant-scoped invitation/activation and forgotten-password
recovery using purpose-bound, account-bound, single-use OTP challenges delivered
to the registered OIAP login email.

The application/domain identity services own authorization, account state,
challenge validity, password policy, session revocation, audit intent, and the
decision to send. An `EmailDeliveryPort`-style application boundary will pass a
fully authorized delivery request to a configured provider adapter. This ADR
keeps that boundary provider-neutral; ADR-005 selects Amazon SES as the initial
production adapter.

Successful activation creates the user's first local credential from a password
the user supplies. Successful recovery replaces the local credential and
revokes all of the user's existing sessions. Both passwords are stored only as
Argon2id hashes. OTPs are stored only as protected hashes and become unusable
after successful consumption.

End-user passwords and end-user OTPs are application credential data. They
must not be stored in AWS Secrets Manager. Secrets Manager remains appropriate
for system, application, and infrastructure secrets such as database
credentials, provider/API keys, service credentials, deployment secrets, and a
server-side OTP hashing key or pepper if the implementation uses one. It is not
an employee credential store.

## Local authentication and company context

Local authentication retains explicit tenant/company context:

- Local login requires the company identifier, registered OIAP email, and
  password.
- Forgotten-password recovery requires the company identifier and registered
  OIAP email.
- Email remains unique within a tenant. Global email uniqueness is neither
  required nor introduced.

The company identifier is routing/input context only. The backend resolves it
to a tenant through server-controlled data and validates that tenant before any
identity or credential operation. The identifier supplied by the browser,
frontend state, a URL, or another caller is never an authorization claim and
must not become the tenant of the authenticated principal merely because the
caller supplied it. After successful login, the authoritative tenant and all
authorization context come from the server-resolved principal as required by
ADR-003.

Login and recovery repositories must query by the resolved tenant identifier
and normalized email at the database boundary. An unscoped email query followed
by an application-layer tenant check is prohibited. If the company identifier
is unknown, invalid, disabled, or does not contain the submitted email, OIAP
must not search globally or fall back to another tenant.

The company identifier may later be supplied implicitly by an approved
tenant-specific URL or deployment context without changing this boundary: it
remains untrusted routing input until the backend resolves it. A future
enterprise IdP may replace the local company/email/password credential flow,
while OIAP continues to derive the authoritative tenant and application
principal from validated server-side identity mapping.

## New-user invitation and activation

The normal production flow is:

1. An authenticated, authorized user manager or administrator requests creation
   of a tenant-scoped user with the registered email, department, and proposed
   role assignments.
2. OIAP validates tenant and department scope and applies ADR-003's explicit
   permission and approval rules. User creation and user approval remain
   separate actions, and an actor cannot approve their own user-creation
   request. Each operation requires its applicable permission, including
   `user.create`, `user.approve`, and `role.assign`; a role name alone does not
   imply permission.
3. OIAP creates the user in `pending` state. Approved role assignments are
   durable, tenant-scoped records but do not make the pending account usable.
4. Only after the required approval is recorded, OIAP creates an
   `account_activation` OTP challenge and requests delivery to the user's
   registered email. The email includes the approved sender identity, OIAP
   activation/login link, OTP, expiry guidance, and appropriate security
   guidance. It contains no permanent or temporary password.
5. The user opens the activation page and submits the registered email and OTP.
   The activation link or page may carry company/invitation routing context,
   but the backend resolves the authoritative tenant and challenge from
   server-controlled data. Caller-provided context is not authorization.
6. The backend verifies the tenant-, account-, and purpose-bound challenge. A
   successful verification grants only a short, bounded continuation for first
   password setup; it does not create a normal authenticated session.
7. The user submits their chosen password. OIAP validates the password through
   the approved password-policy boundary and stores only its Argon2id hash.
8. In one consistent state transition, OIAP consumes the activation challenge,
   creates the local credential, and changes the account from `pending` to
   `active`. A failed transaction must not leave a usable credential, reusable
   challenge, or partially activated account.
9. The user then performs normal email/password login. Activation does not
   automatically authenticate the user or issue a normal session.

Activation is not a substitute for administrative approval. Email possession
does not grant a tenant, department, role, permission, or account state. A
pending, rejected, disabled, unapproved, expired, or otherwise ineligible
account cannot become active through OTP verification.

## Forgotten-password recovery

The normal self-service recovery flow is:

1. The user selects **Forgot password?** and submits the company identifier and
   their registered OIAP login email.
2. The API returns the same generic externally visible response regardless of
   whether the account is unknown, rejected, disabled, locked, ambiguous, or
   otherwise ineligible: "If an eligible account exists for this email, a
   verification code has been sent."
3. If an eligible local-credential account exists, OIAP creates a
   `password_recovery` OTP challenge and requests email delivery. The email
   includes the approved sender identity, reset/recovery link, OTP, expiry
   guidance, and an instruction to ignore the email if the user did not request
   it. It contains no password.
4. The user submits the registered email and OTP. The backend verifies the
   tenant-, account-, and purpose-bound challenge using the same externally
   generic failure posture.
5. Successful verification grants only a short, bounded continuation for
   new-password setup. It is not a normal authenticated session and cannot be
   used for other application operations.
6. The user submits a new password. OIAP validates it and stores only its
   Argon2id hash.
7. In one consistent state transition, OIAP updates the credential, consumes
   the recovery challenge, clears applicable failed-login/lock state, advances
   authorization or credential state where required, and revokes all active
   sessions for the user. A retry must not consume the challenge twice or leave
   only part of this transition committed.
8. OIAP does not reuse a prior session or automatically create a new normal
   session. The user performs normal email/password login with the new password.

The backend resolves the company identifier through server-controlled tenant
data and performs the recovery lookup using the resolved tenant identifier and
normalized email in the repository/database query. It must not perform an
unscoped email lookup, search across tenants, or fall back to an account under a
different tenant.

Recovery eligibility is limited to an approved account state and local
credential type. Unknown tenants and unknown, rejected, disabled, locked,
externally authenticated, or otherwise ineligible accounts produce no
distinguishable public result. The internal outcome remains available to
authorized audit and operations paths.

## OTP lifecycle and security

OTP challenges must be:

- generated with a cryptographically secure random source;
- persisted only as hashes, never as plaintext;
- short-lived;
- single-use;
- bound to one purpose, one user/account, and one tenant;
- invalid after successful use or expiry;
- subject to a bounded failed-verification-attempt count;
- protected by request, resend, and verification rate limits;
- compared using an implementation suitable for secret verification, including
  constant-time comparison where applicable; and
- invalidated or superseded according to an explicit policy when a replacement
  challenge is issued.

Because human-entered OTPs have a small search space, an unkeyed fast digest
alone would not adequately protect a stolen challenge table. The implementation
must use a reviewed password-style hash or a keyed cryptographic construction
with a separately managed server-side secret, domain separation, and challenge
context. Only the derived hash is stored with the user challenge. A server-side
hashing key or pepper is a system secret and may be held in the approved runtime
secret mechanism; the OTP itself may not.

Challenge state must support at least:

- challenge identifier;
- tenant identifier;
- user/account identifier;
- purpose (`account_activation` or `password_recovery`);
- protected OTP hash;
- creation and expiration timestamps;
- consumed/used state and, where useful, consumption time;
- failed-attempt count;
- correlation/audit reference; and
- replacement/supersession state or an equivalent enforceable invariant.

Creation, replacement, verification, consumption, and the resulting account or
credential transition must use concurrency-safe database operations. Two
simultaneous successful submissions must not both consume one challenge.
Plaintext OTPs may exist only transiently for generation, request processing,
and delivery. They must not appear in logs, traces, errors, analytics, audit
events, queues that lack approved credential protections, or dead-letter
payloads.

OTP length, format, lifetime, maximum failed attempts, request/resend interval,
and throttling thresholds remain typed, validated implementation configuration.
This ADR does not hard-code values because the repository contains no approved
production values. Security review and abuse testing must approve them before
production enablement.

## Password handling

- Passwords must never be stored in plaintext.
- Local passwords must be hashed with Argon2id through the existing
  `PasswordHasher` boundary established by ADR-003.
- Passwords, password hashes, and password-derived diagnostic values must not
  be logged or included in audit events.
- Passwords must not be stored in frontend persistent storage, emailed, placed
  in URLs, committed to source control, or exposed to an email provider.
- End-user passwords must not be stored in AWS Secrets Manager.
- Password policy and input limits must be applied server-side. Frontend checks
  are usability controls only.
- Password submission requires transport protection and must use request and
  response handling that avoids reflecting credential material.

This ADR does not select final password complexity, breach-list, reuse-history,
or rotation rules. Those policy values require separate security/product
approval and should remain replaceable without changing the identity model.

## Account lifecycle

ADR-003's durable states remain `pending`, `active`, `rejected`, and `disabled`.
Temporary authentication lockout remains separate as `locked_until`.

- Invitation creates a `pending` account.
- Administrative approval authorizes invitation issuance but does not itself
  activate the account.
- Successful OTP verification alone does not activate the account.
- Atomic first-password setup and activation changes an eligible approved
  account to `active`.
- Rejection or disablement invalidates outstanding activation and recovery
  challenges and prevents new public challenges from becoming usable.
- Department, role, permission, or account changes take effect through the
  server-controlled authorization model and session invalidation behavior in
  ADR-003.
- Re-invitation and email-address changes require explicit lifecycle rules and
  must not silently transfer an outstanding challenge to another identity.

The current `must_change_password` field remains valid for the historical
bootstrap, production-demo, and authenticated password-change flows. It is not
required for normally invited users because they choose their first password
before activation. The implementation must not create a placeholder password
hash merely to satisfy the current credential schema; the credential should be
created only at successful first-password setup.

## Authorization and tenant isolation

All administrative user operations are tenant-scoped, server-authorized, and
deny-by-default. The backend derives the actor's tenant, department, roles, and
permissions from the authenticated principal. Frontend state, URL parameters,
email contents, and caller-supplied tenant identifiers are not authoritative.

The existing stable role and permission vocabulary remains controlling,
including `user_manager`, `user.create`, `user.read`, `user.update`,
`user.approve`, `user.disable`, and `role.assign`. The implementation must check
the permission required for each operation and the applicable tenant and
department scope. Current role mappings matter: for example, role assignment
cannot be inferred from user-management capability if the principal lacks
`role.assign`.

Repository reads and writes for users, approvals, roles, credentials,
challenges, and sessions must include tenant scope in the database operation.
Fetching by an unscoped email or identifier and applying tenant checks only
afterward is not an acceptable isolation boundary.

## Account-enumeration protection

Public recovery request responses must not disclose whether the supplied
company/tenant exists, whether the email exists in that tenant or another
tenant, or whether the account is rejected, disabled, locked, externally
authenticated, or otherwise ineligible. The generic response is:

> If an eligible account exists for this email, a verification code has been
> sent.

Equivalent wording may be used if it preserves the same information boundary.
HTTP status, response schema, message detail, timing, rate-limit behavior, and
observable delivery behavior must be reviewed for enumeration side channels.
Where practical, the service performs bounded dummy work for unknown or
ineligible accounts, consistent with the existing generic authentication
failure approach.

Activation and verification failures must also avoid revealing unnecessary
account state. Administrative interfaces may show authorized operational state,
but they are authenticated, permission-checked, tenant-scoped paths and are not
evidence that public recovery responses may disclose it.

## Session handling

ADR-003's opaque server-side session architecture remains unchanged. This ADR
does not introduce JWT access or refresh tokens.

Activation and recovery continuations are narrow credential-establishment
capabilities, not normal application sessions. If represented by a continuation
token, it must be short-lived, single-purpose, protected from frontend
persistent storage, stored server-side only as a hash when persistence is
needed, and unusable after completion.

After successful password recovery, all existing sessions for the user are
revoked in the same consistent operation as the credential update and challenge
consumption. No previous authenticated session is reused, and no normal session
is automatically issued. The user must authenticate normally with the new
password. Existing session cookie, expiry, revocation, CSRF, and
authorization-version requirements continue to apply.

## Email delivery boundary

Email delivery uses an application/provider adapter boundary:

```text
identity or user-management application service
    -> EmailDeliveryPort
        -> configured production email provider adapter
```

The application service supplies an already authorized, tenant-scoped delivery
request and security-approved template data. The adapter handles provider
translation, submission, bounded retries, provider identifiers, and delivery
result reporting. Provider webhooks, if later added, require signature
validation, idempotency, correlation, and minimal retained payloads.

The provider and adapter do not decide authorization, tenant, department, role
assignment, account state, OTP validity, password policy, or session
revocation. Provider acceptance means only that delivery was requested or
accepted; it is not proof that the user received the message. Audit event names
must distinguish requested, issued, provider-accepted/sent, delivered where
reliably known, and failed outcomes.

The activation email contains the approved OIAP/company sender identity,
activation link, one-time OTP, expiry/security guidance, and no password. The
recovery email contains the reset/recovery link, one-time OTP, expiry guidance,
an instruction to ignore an unrequested message, and no password. Links must
use an approved OIAP origin and must not embed the OTP, password, or other
reusable credential in the URL.

ADR-005 selects Amazon SES as the initial production adapter behind the
provider-neutral `EmailDeliveryPort`. SES does not change any identity, OTP,
authorization, tenant, password, session, or audit policy defined here, and a
future provider can replace SES through the same abstraction.

## Rate limiting and abuse controls

Invitation, resend, recovery request, OTP verification, and password setup
require bounded server-side controls. Limits should combine appropriate scopes,
such as tenant, account, normalized email digest, source network, challenge,
and broader system capacity, without exposing whether the target account
exists.

Controls must include:

- request and resend cooldowns and rolling-window limits;
- bounded OTP verification attempts and challenge invalidation on exhaustion;
- expiration and supersession enforcement;
- protection against concurrent replay and duplicate provider sends;
- generic public handling when a limit applies;
- bounded provider retries with idempotency where supported;
- monitoring for unusual request, failure, resend, and delivery patterns; and
- an authorized operational response that does not require disclosing or
  recovering plaintext OTPs.

Rate-limit keys and telemetry must minimize personal data. Limits must not lock
an attacker-controlled victim out of normal login indefinitely. CAPTCHA,
additional risk signals, or stronger authentication may be added later only
through reviewed controls; an LLM must not make abuse or eligibility decisions.

## Audit requirements

Security-relevant lifecycle events include:

- invitation requested;
- invitation approved, rejected, issued, sent, failed, and resent;
- activation verification succeeded or failed;
- account activated;
- password recovery requested;
- recovery OTP issued, sent, or failed;
- recovery verification succeeded or failed;
- password reset completed;
- sessions revoked; and
- administrative user, department, role, approval, and account-state changes.

Audit records may include the actor or system identifier, target user
identifier, tenant, action, timestamp, correlation ID, authorized purpose,
outcome, reason code, and provider message reference where appropriate.
Unauthenticated requests should use a minimized/pseudonymous requester or target
reference rather than unnecessary plaintext personal data.

Audit records, logs, traces, metrics, and provider metadata must not contain
plaintext OTPs, passwords, password hashes, session tokens, continuation tokens,
or unnecessary credential/challenge hashes. Failed verification events should
record a bounded outcome/reason, not the submitted value.

## Initial production administrator

Normal invitation requires an existing principal with the necessary minimum
administrative authority. ADR-003's one-time bootstrap-administrator requirement
therefore remains necessary.

The bootstrap process is distinct from normal production onboarding:

- **Initial bootstrap:** a one-time, controlled, auditable mechanism outside
  normal public APIs creates the first minimum administrative authority in a
  verified bootstrap state, forces credential rotation, and is disabled or
  safely idempotent after use.
- **Normal onboarding:** an existing authorized principal uses the governed
  invitation, approval, email OTP, and user-selected-password flow in this ADR.

Bootstrap must not become a general employee provisioner or bypass ongoing
approval and role-assignment policy. The existing development bootstrap and
production-demo identity/password-reset runbooks are historical or special
operational tools for deterministic synthetic/demo identities. They neither
implement nor define the normal lifecycle in this ADR, and their use of a
short-lived Secrets Manager secret for a special operator-generated demo
password is not precedent for storing end-user passwords or OTPs there.

## Future enterprise IdP and SSO

Invitation and recovery are the current local identity implementation. They
must preserve the separation between `UserIdentity`, local credential state,
and the normalized server-side application principal.

A future approved enterprise identity provider (IdP) or single sign-on (SSO)
adapter may replace local password and recovery verification. It must not
require replacement of OIAP's user identifiers, tenant and department mapping,
roles, permissions, approval records, authorization rules, account lifecycle,
audit history, or application principal. Accounts controlled by a future IdP
must not be silently routed through local password recovery; eligibility and
safe user guidance will be defined with that integration.

## Alternatives considered

### Administrator-generated permanent passwords

Rejected. This makes administrators responsible for knowing, delivering, and
potentially retaining employee credentials, increases disclosure risk, and
prevents users from exclusively controlling their passwords.

### Administrator-generated temporary passwords for normal onboarding

Rejected for the normal lifecycle. It was a bounded ADR-003 and production-demo
bridge, but requires a secure delivery procedure and creates avoidable password
handling by the organization. Email OTP activation plus user-selected password
better separates proof of email control from the final credential.

### Email magic links as the only activation or recovery proof

Not selected. Link-only flows increase dependence on URL handling, browser and
email-client behavior, and link leakage protections. The agreed flow requires
the registered email plus an OTP. A link may route to the OIAP page but must not
contain the OTP.

### Store end-user credentials in AWS Secrets Manager

Rejected. Secrets Manager is for application and infrastructure secrets, not a
tenant-scoped employee credential database or high-volume one-time challenge
store. PostgreSQL holds the application records, with only protected password
and OTP hashes persisted.

### Select a production email vendor now

Deferred. The application boundary and security responsibilities can be fixed
without prematurely coupling the lifecycle to Amazon SES or another vendor.

### Replace server-side sessions with JWTs

Rejected for the reasons in ADR-003. Immediate all-session revocation after
password recovery is direct and authoritative with the current opaque
server-side session design.

### Adopt an enterprise IdP immediately

Deferred until a provider, identity owner, tenant discovery and mapping,
claims contract, and deployment requirements are approved. The local identity
implementation remains replaceable rather than embedding local credentials in
application authorization.

## Consequences

### Positive

- Users choose their permanent passwords; administrators never need to know
  them.
- Activation and recovery use the same bounded challenge model with distinct
  purposes.
- Database compromise does not reveal plaintext OTPs or passwords.
- Recovery revokes existing sessions immediately and preserves normal login as
  the authentication boundary.
- Email provider selection remains replaceable.
- Existing tenant, RBAC, approval, audit, session, and future IdP boundaries are
  preserved.

### Negative and operational costs

- OIAP must operate challenge expiry, supersession, attempt limits, cleanup,
  rate limits, concurrency controls, and delivery monitoring.
- Email availability and deliverability become dependencies for local-account
  activation and recovery.
- Support procedures are required for users who cannot access their registered
  email, but those procedures must not bypass identity proofing.
- Users must provide company context for local login and recovery, and company
  identifier changes require controlled tenant-routing configuration.
- Email templates, sender authentication, bounce/complaint handling, provider
  data processing, and abuse monitoring require operational ownership.
- The current schema and services require additive implementation work for
  challenge state and pending-account credential creation.

## Security implications

- Email OTP is proof of access to the registered mailbox, not proof of role,
  tenant, department, approval, or authorization.
- Compromise of a mailbox may enable activation or recovery; future MFA or an
  enterprise IdP may be required by company risk policy.
- OTP entropy, expiry, attempts, rate limits, and protected hashing must be
  reviewed together. Hash-only storage does not compensate for a weak or
  unbounded verification flow.
- All lifecycle queries and updates must be tenant-scoped and fail closed.
- Recovery must never use cross-tenant email lookup or fallback behavior.
- Enumeration resistance must cover content, status, timing, rate-limit, and
  delivery side channels.
- Password setup, challenge consumption, account activation, credential update,
  and session revocation require atomic and replay-safe transitions.
- URLs, referrers, logs, traces, analytics, browser storage, audit events, email
  provider metadata, and support tooling must not leak credential material.
- Recovery completion is a high-value security event and requires monitoring
  and user notification without including sensitive values.

## Implementation sequence

Subject to separate implementation authorization, the intended sequence is:

1. Define the invitation and recovery domain model.
2. Add a database migration for OTP/challenge state.
3. Implement OTP generation, protected hashing, expiry, supersession,
   verification-attempt, and atomic-consumption logic.
4. Implement the user invitation service.
5. Implement activation verification.
6. Implement first-password setup and account activation.
7. Implement the forgot-password request service.
8. Implement password-recovery verification.
9. Implement new-password setup and all-session revocation.
10. Define the email delivery abstraction.
11. Add a configured production email adapter after separate provider approval.
12. Implement the user-management API.
13. Implement activation and recovery APIs.
14. Implement the administrative user-management frontend.
15. Implement the activation frontend.
16. Implement the forgot/reset-password frontend.
17. Add unit, integration, security, and frontend tests.
18. Perform local end-to-end validation.
19. Promote through `dev` to `main` and CI/CD only through separately approved
    Git and release actions.
20. Perform bounded AWS production validation under an approved runbook and
    rollback plan.

This sequence does not authorize implementation, dependency, Git, CI/CD, or AWS
changes.

## Acceptance criteria

- An authorized, tenant-scoped invitation follows existing creation, approval,
  and role-assignment policy and creates a pending account.
- The invited user can activate only with the registered email and a valid
  tenant-, account-, and purpose-bound activation OTP, then choose their own
  password.
- An eligible local-account user can request recovery without the response
  revealing whether the account exists or its state.
- Only protected OTP hashes and Argon2id password hashes are persisted.
- OTPs are short-lived, single-use, bounded by failed attempts and rate limits,
  invalid after expiry or consumption, and correctly superseded on replacement.
- Activation, recovery, rejection, disablement, and concurrent verification
  tests prove fail-closed state transitions and no cross-tenant use.
- Password recovery atomically replaces the credential, consumes the challenge,
  and revokes all existing sessions; the user must then log in normally.
- Frontend state is never authoritative and stores no password, OTP, session
  token, or continuation token persistently.
- Email delivery uses the provider abstraction and cannot decide identity,
  authorization, account, credential, challenge, or session policy.
- Audit evidence covers required lifecycle outcomes without credential or
  session material.
- End-user passwords and end-user OTPs are not stored in AWS Secrets Manager.
- Existing authentication, CSRF, session, RBAC, tenant isolation, approval,
  bootstrap, and future IdP tests remain passing.
- Production configuration values, company-identifier-to-tenant routing, email
  provider, sender identity, operational ownership, monitoring, support, and
  rollback are approved before enablement.

## Relationship to ADR-001, ADR-002, and ADR-003

- **ADR-001** remains controlling for PostgreSQL with pgvector as the initial
  vector store. ADR-004 adds identity challenge state to PostgreSQL but does not
  change vector storage or the `VectorStore` boundary.
- **ADR-002** remains controlling for the HR-first document automation and
  knowledge-agent slice. ADR-004 supplies normal production user lifecycle
  architecture and does not change document approval, retrieval, or LLM
  authority boundaries.
- **ADR-003** remains controlling for authentication, opaque server-side
  sessions, CSRF, server-resolved principals, Argon2id, account states, RBAC,
  tenant isolation, bootstrap, and future IdP migration. ADR-004 extends it with
  invitation and recovery. For normal production onboarding, ADR-004 proposes
  superseding only ADR-003's administrator-delivered temporary-credential
  first-login sequence with OTP activation and user-selected first-password
  setup. Acceptance alone does not change current runtime behavior. Until
  ADR-004 is implemented, current behavior and special runbooks remain unchanged.

## Related documents

- `docs/decisions/ADR-001-vector-database.md`
- `docs/decisions/ADR-002-hr-first-document-automation.md`
- `docs/decisions/ADR-003-authentication-and-session-management.md`
- `docs/decisions/ADR-005-amazon-ses-transactional-email.md`
- `docs/architecture/system-architecture.md`
- `docs/architecture/mvp-architecture.md`
- `docs/framework/framework-application-plan.md`
- `docs/implementation/mvp-implementation-plan.md`
- `docs/operations/production-demo-identity-runbook.md`
- `docs/operations/production-demo-password-reset-runbook.md`

## Revisit conditions

Revisit this ADR when an enterprise IdP/SSO and identity owner are approved;
MFA or stronger recovery proof is required; tenant discovery changes; email is
no longer an acceptable recovery channel; measured abuse requires additional
controls; a production email provider materially changes the boundary; or
company password, retention, audit, privacy, or incident policy changes.
