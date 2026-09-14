# IAM boundary

The production root now defines the OIAP-specific ECS task execution identity.
Other IAM adoption remains deferred until ownership and policy review.

## ECS execution-role migration

Current live task definition: `oiap-backend-task:20`.

Current execution role: `ecsTaskExecutionRole`.

Target execution role: `vora-oiap-ecs-execution-production-role`.

The target trusts only `ecs-tasks.amazonaws.com` for `sts:AssumeRole`, attaches
the AWS-managed `AmazonECSTaskExecutionRolePolicy`, and adds only
`secretsmanager:GetSecretValue` for the existing OIAP OpenAI API key and
RDS-managed OIAP database credential secret ARNs.

The old `ecsTaskExecutionRole` is external and remains untouched. Do not delete it
until a separately reviewed ECS task definition revision uses the new role and the
ECS service rollout is verified healthy. This change does not register a task
definition or update a service.

The live task has `taskRoleArn = null`. No task runtime role is created because
the application does not currently require direct AWS API access.

## Other IAM boundaries

The bootstrap root separately owns
`vora-oiap-terraform-production-role` and its state-only policy; those resources
remain unchanged. The shared state bucket and account-level GitHub OIDC provider
remain owned by shared platform infrastructure.

Retain `oiap-github-actions-deploy-role` without editing it. Future infrastructure
execution policies, application task roles, and adoption of existing roles require
separate review. Avoid competing ownership or broad wildcard permissions.
