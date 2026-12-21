# Production demo identity provisioning runbook

This runbook describes a future, one-time ECS/Fargate execution of the dedicated
Vora demo identity provisioner. Implementing this command does not provision AWS
or RDS, and the procedure below has not been executed against the deployed system.

## Scope and guarantees

The command provisions only the deterministic `tenant-synthetic` employee identity
for `employee@example.test`. It requires the seeded tenant from migration 0002,
assigns only `employee`, verifies `hr_chat.use`, and requires a password change on
first login. It refuses conflicting or partially matching state and commits all
writes in one transaction.

The development bootstrap remains a separate local-only command and must never be
used for this procedure.

## Preconditions

- Deploy an image containing `src/vora_oiap/cli/provision_production_demo_identity.py`.
- Confirm the selected ECS cluster, task family, container name, VPC subnets, and
  security groups are those used by the Vora backend service.
- Confirm the task role can read the existing application secrets and the temporary
  demo-password secret, and that networking permits access only to the intended RDS
  instance.
- Confirm the backend task configuration resolves `APP_ENV=production`, the intended
  RDS endpoint in `DB_HOST`, and the intended database in `DB_NAME`.
- Run the normal migration task first. The provisioner requires Alembic revision
  `0002_identity_rbac_foundation` exactly and verifies the identity tables.
- Choose a unique, non-secret correlation ID no longer than 128 characters.

## Temporary password handling

Create a dedicated, short-lived AWS Secrets Manager secret through an approved
operator workflow. Enter the generated temporary password through a no-echo prompt
or the AWS console; do not place it in shell history, task environment overrides,
logs, tickets, source control, or task-definition JSON.

Register a temporary revision of the existing backend task definition that adds
this secret reference to the target container:

```json
{
  "name": "OIAP_PRODUCTION_DEMO_TEMPORARY_PASSWORD",
  "valueFrom": "<temporary-password-secret-arn>"
}
```

Preserve the existing image, task role, execution role, database secret references,
logging configuration, CPU, memory, and network mode. Do not update the ECS service
to use this temporary task-definition revision.

## One-off task

Run one Fargate task in the backend service's cluster and private networking. Use the
temporary task-definition revision and override only the container command and these
non-secret environment values:

```text
command: python -m vora_oiap.cli.provision_production_demo_identity
APP_ENV=production
OIAP_PRODUCTION_DEMO_CONFIRMATION=PROVISION-OIAP-PRODUCTION-DEMO-IDENTITY
OIAP_PRODUCTION_DEMO_EXPECTED_DB_HOST=<exact-rds-endpoint-from-approved-config>
OIAP_PRODUCTION_DEMO_EXPECTED_DB_NAME=<exact-database-name-from-approved-config>
OIAP_PRODUCTION_DEMO_CORRELATION_ID=<unique-non-secret-correlation-id>
```

Illustrative interface only (replace every placeholder from reviewed deployment
configuration; do not add the password as an environment override):

```bash
aws ecs run-task \
  --cluster <cluster-name> \
  --launch-type FARGATE \
  --task-definition <temporary-task-definition-arn> \
  --network-configuration '<reviewed-private-network-configuration>' \
  --overrides '<reviewed-command-and-non-secret-environment-overrides>'
```

Wait for the task to stop and require exit code `0`. Its safe output should contain
the correlation ID, tenant ID, email, role, permission verification, mandatory
password-change state, and atomic completion message. It must not contain the
temporary password, password hash, database password, or secret values. Any nonzero
exit means the transaction was rolled back; investigate the named error class and
database state rather than retrying with weakened checks.

## Verification and cleanup

1. Review the one-off task's exit code and safe CloudWatch log summary.
2. Log in through CloudFront using tenant ID
   `8a2a1bd7-c66e-5aae-8ef3-616e351ffd75` and `employee@example.test`.
3. Verify the application forces an immediate password change, then verify the Vora
   assistant is accessible after that change.
4. Remove the temporary task-definition revision from operational use and schedule
   deletion of the dedicated temporary-password secret according to the approved
   recovery window. Do not delete application database or OpenAI secrets.
5. Retain the correlation ID and task ARN as the audit record; never retain the
   temporary password.

A rerun is supported only while the exact original first-login credential and RBAC
state remain unchanged and the same temporary password is supplied. After the user
changes the password, reruns intentionally fail closed.
