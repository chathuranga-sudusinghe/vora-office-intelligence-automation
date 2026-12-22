# Production demo password-reset runbook

This runbook describes a future one-off ECS/Fargate reset for the existing Vora
demo identity. The command has not been executed against AWS or production RDS.

## Preconditions

- Deploy an image containing `src/vora_oiap/cli/reset_production_demo_password.py`.
- Confirm the ECS cluster, backend task family, container, private subnets, security
  groups, task role, and RDS target from approved production configuration.
- Confirm Alembic revision `0002_identity_rbac_foundation` is applied.
- Confirm the target is tenant ID
  `8a2a1bd7-c66e-5aae-8ef3-616e351ffd75`, tenant key `tenant-synthetic`, and
  `employee@example.test`.
- Generate a unique, non-secret correlation ID of at most 128 characters.

## Temporary password secret

Create a dedicated short-lived AWS Secrets Manager secret through an approved,
no-echo operator workflow. Never place the password in shell history, ECS environment
overrides, logs, source control, tickets, or task-definition JSON.

Reference that secret from a temporary backend task-definition revision:

```json
{
  "name": "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD",
  "valueFrom": "<temporary-password-secret-arn>"
}
```

Preserve all existing task settings and secret references. Do not update the ECS
service to use the temporary revision.

## One-off command

Run one Fargate task with the backend service's reviewed private networking. Override
the command and only these non-secret values:

```text
command: python -m vora_oiap.cli.reset_production_demo_password
APP_ENV=production
OIAP_PRODUCTION_DEMO_PASSWORD_RESET_CONFIRMATION=RESET-OIAP-PRODUCTION-DEMO-PASSWORD
OIAP_PRODUCTION_DEMO_EXPECTED_DB_HOST=<exact-reviewed-rds-endpoint>
OIAP_PRODUCTION_DEMO_EXPECTED_DB_NAME=<exact-reviewed-database-name>
OIAP_PRODUCTION_DEMO_PASSWORD_RESET_CORRELATION_ID=<unique-correlation-id>
```

Illustrative AWS interface only:

```bash
aws ecs run-task \
  --cluster <cluster-name> \
  --launch-type FARGATE \
  --task-definition <temporary-task-definition-arn> \
  --network-configuration '<reviewed-private-network-configuration>' \
  --overrides '<reviewed-command-and-non-secret-environment-overrides>'
```

Require exit code `0`. Safe output contains only the correlation ID, tenant ID,
email, mandatory-password-change state, reset completion, and session-revocation
count. Any failure rolls back the credential update and session revocations together.
Do not retry by weakening validation.

## Verification and cleanup

1. Review the task exit code and safe CloudWatch summary.
2. Confirm all previous browser sessions require authentication.
3. Log in through CloudFront with the temporary password and verify immediate
   mandatory password change.
4. Verify Vora access after changing the password.
5. Remove the temporary task-definition revision from operational use and schedule
   deletion of only the dedicated reset-password secret under the approved recovery
   policy.
6. Retain the correlation ID and task ARN as the audit record, never the password.
