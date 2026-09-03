# ADR-005: Amazon SES for Transactional Identity Email

## Status

Accepted

## Date

2026-09-03

## Context

ADR-004 defines production user invitation, account activation, and
forgotten-password recovery for OIAP. It requires delivery of short-lived,
single-use OTPs to the registered OIAP login email through a replaceable
`EmailDeliveryPort`, but deliberately left the production email provider
undecided.

OIAP is already hosted on AWS. Amazon Simple Email Service (SES) provides a
managed transactional email service within that operating environment and
supports verified sender identities, regional sending configuration, sending
quotas, delivery-event reporting, and AWS Identity and Access Management (IAM)
authorization. Selecting SES avoids introducing a separate email-platform
account while retaining the provider boundary required by ADR-004.

Email delivery is a security-sensitive dependency, but it is not an identity or
authorization authority. Provider acceptance of a message does not prove that
the intended user received it, and delivery failure must not change user,
credential, OTP, session, tenant, role, or permission state.

## Decision drivers

- Deliver account-activation and password-recovery OTP emails reliably.
- Fit the existing AWS-hosted operating environment.
- Preserve ADR-004's provider-neutral application boundary.
- Keep OTP, credential, account, authorization, tenant, and session policy
  inside OIAP.
- Use short-lived AWS runtime identity and least privilege where possible.
- Avoid static AWS access keys in source code or application configuration.
- Support observable sending, bounce, complaint, quota, and failure behavior.
- Allow a future provider replacement without changing core identity logic.
- Minimize credential data exposed to the delivery provider and operational
  telemetry.

## Decision

Amazon SES is OIAP's initial production email provider for transactional
identity emails.

The integration boundary is:

```text
identity or user-management application service
    -> EmailDeliveryPort
        -> Amazon SES adapter
```

The application/domain layer depends only on OIAP-owned delivery request and
result contracts. It must not import or expose `boto3`, SES request/response
types, SES error types, message identifiers, configuration-set types, or other
provider-specific behavior. The Amazon SES adapter translates the
`EmailDeliveryPort` contract into SES calls and maps provider results and
failures back to stable OIAP results.

SES may later be replaced by another provider adapter without changing
invitation, OTP, activation, recovery, password, session, authorization,
tenant-isolation, or audit policy.

## Supported initial email types

The initial SES adapter supports only these transactional identity purposes:

1. `account_activation`
2. `password_recovery`

Account-activation email contains:

- the approved OIAP/company sender identity;
- an approved OIAP activation link;
- the one-time activation OTP;
- expiry and security guidance; and
- no temporary or permanent password.

Password-recovery email contains:

- the approved OIAP/company sender identity;
- an approved OIAP recovery link;
- the one-time recovery OTP;
- expiry guidance;
- guidance to ignore the message if the user did not request it; and
- no password.

Marketing, newsletters, general notifications, document workflow messages, and
other email purposes are outside this decision and require separate scope and
policy review.

## Amazon SES responsibilities

The Amazon SES adapter and SES service are responsible only for the delivery
boundary:

- translating an approved OIAP delivery request into the configured SES API
  call;
- sending from an approved, verified identity in the explicitly configured AWS
  Region;
- returning or mapping provider acceptance and failure information;
- supporting bounded retries only when the OIAP operation is safe and
  idempotent;
- exposing minimal provider correlation data needed for operations;
- integrating with the approved delivery, bounce, and complaint event path; and
- supplying provider/service metrics needed for quota, reputation, failure, and
  delivery monitoring.

SES acceptance means only that SES accepted the send request. It is not proof
of delivery, mailbox access, OTP verification, or user identity.

## OIAP responsibilities

OIAP remains solely responsible for:

- authorizing the invitation or recovery operation;
- resolving and enforcing the authoritative tenant;
- applying tenant-scoped repository access and preventing cross-tenant fallback;
- determining account and recovery eligibility without enumeration;
- generating the OTP with a cryptographically secure random source;
- hashing, expiring, superseding, consuming, and invalidating OTPs;
- enforcing request, resend, and failed-verification limits;
- verifying the tenant-, account-, and purpose-bound OTP;
- activating the approved account;
- validating password policy and hashing passwords with Argon2id;
- completing password recovery;
- revoking every existing session after successful recovery;
- maintaining opaque server-side session behavior;
- deciding whether a message should be requested or retried;
- recording safe audit events and correlation; and
- ensuring delivery failure cannot activate an account, reset a password,
  consume a valid challenge incorrectly, or grant access.

Amazon SES does not decide identity, authorization, tenant, department, role,
permission, account state, OTP validity, password policy, credential state,
session state, or audit policy.

## EmailDeliveryPort abstraction

`EmailDeliveryPort` is an OIAP application port, not an SES-shaped wrapper. Its
request contract should contain only the minimum provider-neutral information
needed to deliver an already authorized identity email, such as the recipient,
approved sender/template identity, purpose, approved OIAP link, transient OTP,
expiry guidance, and correlation/idempotency context.

The port result distinguishes stable application outcomes such as accepted,
transient failure, and permanent failure without exposing provider-specific
types to application/domain services. Provider message identifiers may be
retained only as minimized operational correlation metadata.

Template ownership and security rules remain inside OIAP. The adapter may use
SES-supported sending features, but SES templates, configuration sets, or SDK
objects must not become sources of identity policy. A future adapter must be
able to satisfy the same port contract.

## Sender and domain verification

Before production use:

- the approved OIAP/company sending email address or domain must be verified in
  SES;
- the sender identity must be verified in the same configured AWS Region used
  for sending;
- the approved From, Source, Sender, and Return-Path behavior must be documented;
- domain authentication and deliverability controls, including DKIM and
  applicable SPF/DMARC alignment, must be reviewed and configured according to
  company ownership and security policy;
- production email links must use an approved OIAP origin; and
- sender/domain ownership, renewal, DNS change, and incident responsibilities
  must have named operators.

This ADR does not verify an identity, change DNS, or create SES resources.

## SES sandbox and production access

SES sandbox and production-access state is regional. Before sending production
identity email to normal employee addresses, operators must confirm that the
selected AWS account and sending Region have appropriate SES production access.
If the account/Region remains sandboxed, production access must be requested and
approved through a separate authorized operational change.

Sandbox restrictions, recipient verification requirements, daily quotas, and
per-second sending rates must not be treated as production capacity. Sending
quotas and rates remain environment-specific operational configuration and must
be understood, monitored, and tested before enablement. This ADR does not
request production access or a quota increase.

## Bounce and complaint handling

A production implementation must define an authenticated, idempotent,
least-privilege event path for delivery, bounce, and complaint signals. SES
configuration sets and supported AWS event destinations may be evaluated by the
implementation design, but this ADR does not select or create the event
resources.

The handling policy must:

- correlate events to a delivery request without storing credential material;
- validate the event source and reject forged or replayed events;
- minimize recipient and provider metadata;
- distinguish provider acceptance, delivery where reliably reported, bounce,
  complaint, and processing failure;
- monitor bounce/complaint rates and SES reputation signals;
- prevent unsafe repeated sends to suppressed or persistently failing
  recipients;
- define retention, alerting, incident, and support ownership; and
- never activate an account, verify an OTP, reset a password, revoke a session,
  or otherwise change identity state merely because of a provider event.

Failed or delayed delivery leaves the challenge governed by OIAP expiry,
supersession, resend, and attempt rules. It does not make the challenge valid
for longer and does not trigger automatic account activation or password reset.

## Security boundaries

- OTP plaintext may exist only transiently in the approved activation or
  recovery email payload needed for delivery.
- OTP plaintext must not be stored in SES templates, SES configuration,
  provider metadata, event payload retention, logs, traces, metrics, audit
  events, dead-letter records, or support tooling.
- OTPs must not be placed in activation or recovery URLs.
- Passwords, password hashes, session tokens, continuation tokens, and
  credential/challenge hashes must never be sent through SES.
- End-user passwords and OTPs are not AWS Secrets Manager records.
- SES and the SES adapter cannot verify OTPs or decide account eligibility.
- The adapter receives only the minimum recipient and message data required for
  the current send.
- Provider errors returned to public flows must not reveal tenant, account,
  email, or eligibility state.
- The generic recovery response from ADR-004 remains unchanged regardless of
  provider outcome.
- Logs, audit records, and CloudWatch/SES monitoring must use safe correlation
  and outcome data without retaining OTP plaintext or unnecessary email
  content.
- Provider retries must be bounded and protected against duplicate sends.
- IAM permissions must be least-privilege and restricted to required SES send
  actions and approved sender resources where supported.

## Configuration and secrets

The SES adapter requires typed, startup-validated non-secret configuration,
including the explicitly selected AWS Region, approved sender identity, and any
approved template or configuration-set identifiers. Environment-specific
values are supplied through the existing runtime configuration boundary.

AWS access should use the workload's normal runtime IAM identity, such as an
ECS task role, and the AWS SDK's standard credential resolution rather than
static access keys. Static AWS access keys must not be embedded in source code,
committed files, frontend bundles, container images, or ordinary application
configuration.

Application-level secrets remain in the approved runtime secret mechanism.
Database credentials, API keys, and service credentials may be runtime secrets;
end-user passwords and OTPs are not. The application must not persist the
transient plaintext OTP merely to retry provider delivery. Retry and resend
design must remain consistent with ADR-004's challenge lifecycle and
supersession rules.

## Monitoring and operations

Before production enablement:

- confirm the selected AWS account, SES Region, verified sender identity, and
  production-access status;
- understand the Region-specific daily sending quota and maximum sending rate;
- provide CloudWatch/SES visibility for sends, failures, throttling, bounces,
  complaints, and reputation indicators;
- define alert thresholds and a human-owned response path;
- test safe behavior for transient failure, permanent failure, throttling,
  timeout, duplicate request, delayed event, bounce, and complaint;
- confirm public responses remain enumeration-resistant during provider
  failures;
- document rollback or disablement of the SES adapter; and
- validate that disabling email delivery fails closed without changing account
  or credential state.

No specific Region, quota, alarm, event destination, or retention period is
hard-coded by this ADR.

## Alternatives considered

### SendGrid

Not selected initially. SendGrid could satisfy the delivery adapter in the
future, but it adds a separate provider account, credential, billing, data
handling, monitoring, and operational surface while OIAP is already AWS-hosted.
It remains a viable replacement if SES deliverability, features, cost, or
operational evidence becomes unsuitable.

### Mailgun

Not selected initially for the same reasons as SendGrid: an additional
provider, credential, data-processing, and operational boundary is not currently
justified. It remains replaceable behind `EmailDeliveryPort`.

### SMTP through a normal mailbox

Rejected for production identity email. A normal employee/shared mailbox is not
an appropriate transactional delivery service and creates weak boundaries for
credentials, quotas, monitoring, bounce/complaint handling, sender reputation,
automation, and operational ownership.

### Direct SES calls from core identity services

Rejected. Direct provider-specific calls would couple identity policy,
application error handling, tests, and future migration to SES and its SDK.
Core services must call `EmailDeliveryPort`; only the adapter knows SES.

## Consequences

### Positive

- Transactional identity email fits the existing AWS deployment environment.
- AWS runtime IAM can avoid long-lived static provider credentials.
- SES verification, quota, reputation, and event capabilities support a
  production operating model.
- The provider remains replaceable without changing core identity behavior.
- OIAP retains authority over all security-relevant lifecycle decisions.

### Negative and operational costs

- SES sender verification, production access, Region configuration, quota
  management, monitoring, and bounce/complaint operations must be established.
- Email delivery depends on the selected AWS account and Region.
- OIAP must securely pass a transient OTP into the adapter while preventing
  retention in logs, traces, retries, and provider metadata.
- Delivery and event processing introduce asynchronous failure, idempotency,
  support, and monitoring responsibilities.
- A later provider migration still requires adapter, configuration,
  deliverability, security, and operational validation.

## Implementation implications

A separately authorized implementation phase will:

1. define the provider-neutral `EmailDeliveryPort` request and result contracts;
2. implement and test a fake delivery adapter without external calls;
3. implement the Amazon SES adapter outside application/domain policy;
4. add only the approved AWS SDK dependency if the runtime does not already
   provide the required client;
5. add typed SES configuration with explicit Region and sender identity;
6. grant the runtime identity only the required SES send permissions;
7. integrate safe correlation, bounded retry, and delivery-result mapping;
8. implement the approved bounce/complaint event path;
9. add unit, integration, security, failure, and adapter contract tests;
10. validate templates contain no passwords, hashes, session tokens, or OTPs in
    URLs and do not retain OTP plaintext;
11. validate sandbox/production-access, quota, monitoring, failure, and rollback
    behavior in a bounded environment; and
12. enable production sending only after security and operations approval.

This sequence records implications only. It does not authorize code,
dependencies, IAM, SES, DNS, CI/CD, or deployment changes.

## Acceptance criteria

- Only `account_activation` and `password_recovery` use the initial SES
  adapter.
- Core application/domain services depend on `EmailDeliveryPort`, not SES or
  AWS SDK types.
- OIAP remains authoritative for OTP, account, password, recovery, session,
  authorization, tenant-isolation, and audit behavior.
- OTP plaintext exists only transiently in the approved email payload and is
  absent from URLs, durable provider configuration, logs, audit, monitoring,
  and retained provider metadata.
- Passwords, password hashes, session tokens, and credential/challenge hashes
  are never supplied to SES.
- End-user passwords and OTPs are not stored in AWS Secrets Manager.
- Sender identity/domain ownership and verification are approved in the
  explicitly configured Region.
- The account/Region has suitable SES production access and understood quotas
  before normal employee delivery is enabled.
- Bounce, complaint, delivery, throttling, and failure behavior is monitored and
  has an approved response path.
- Provider acceptance or delivery failure never activates or resets an account,
  verifies or consumes an OTP, grants authorization, or changes session state.
- Public recovery behavior remains enumeration-resistant.
- The adapter is replaceable through the same contract.
- ADR-003 authentication/session/RBAC boundaries and ADR-004
  invitation/recovery/security boundaries remain regression protected.

## Relationship to ADR-004 and ADR-003

ADR-004 remains controlling for user invitation, activation, recovery, OTP
lifecycle, password handling, tenant resolution and isolation, enumeration
protection, session revocation, authorization, auditing, templates, and the
`EmailDeliveryPort` abstraction. ADR-005 resolves ADR-004's deferred provider
selection by choosing Amazon SES as the initial production adapter. It does not
change any ADR-004 lifecycle or security decision.

ADR-003 remains controlling for Argon2id local credentials, opaque server-side
sessions, CSRF, server-resolved principals, RBAC, tenant isolation, bootstrap,
and the future enterprise IdP/SSO boundary. SES is not part of authentication
or authorization and does not replace or modify ADR-003.

## Related documents

- `docs/decisions/ADR-003-authentication-and-session-management.md`
- `docs/decisions/ADR-004-user-invitation-and-account-recovery.md`
- `docs/architecture/system-architecture.md`
- `docs/framework/framework-application-plan.md`
- `docs/implementation/mvp-implementation-plan.md`
- Amazon SES verified identities:
  <https://docs.aws.amazon.com/ses/latest/dg/verify-addresses-and-domains.html>
- Amazon SES sending quotas and sandbox:
  <https://docs.aws.amazon.com/ses/latest/dg/quotas.html>
- Amazon SES IAM:
  <https://docs.aws.amazon.com/ses/latest/dg/control-user-access.html>
- Amazon SES configuration sets and event destinations:
  <https://docs.aws.amazon.com/ses/latest/dg/using-configuration-sets.html>

## Revisit conditions

Revisit this decision if SES deliverability, availability, quotas, cost,
regional constraints, security posture, or operational burden no longer meets
OIAP requirements; another provider becomes an approved organizational
standard; deployment moves away from AWS; or the future enterprise IdP owns
activation and recovery delivery.
