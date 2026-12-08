# IAM boundary

The production root owns OIAP-specific application IAM resources. The shared
account-level GitHub OpenID Connect (OIDC) provider and shared state platform remain
owned by `vora-platform-infrastructure`; OIAP references but does not recreate them.

## ECS execution role

The live `oiap-backend-task:21` task definition uses
`vora-oiap-ecs-execution-production-role` and has no task role. Terraform manages
that execution role, its standard Amazon ECS task execution policy attachment, and
`secretsmanager:GetSecretValue` access to the two runtime secret ARNs. Application
CD may pass this role only to `ecs-tasks.amazonaws.com` while registering a new
revision.

## Backend application deployment role

Terraform defines `vora-oiap-deploy-production-role` directly in the production
root because active project IAM currently follows the root convention; this
placeholder module does not own resources yet.

The backend and frontend deployment roles in the production root require exact
matches for the `sts.amazonaws.com` audience and the renamed repository's
default immutable GitHub OIDC subject for the `production` environment. Live
role assumption remains to be verified.

[GitHub OIDC subject format](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims)

The inline policy grants only the operations used by `_deploy-backend.yml`:

- ECR authentication globally, as required by `ecr:GetAuthorizationToken`.
- Image lookup and push operations on repository `oiap-backend` only.
- `ecs:DescribeServices` and `ecs:UpdateService` on the exact production service.
- `ecs:DescribeTaskDefinition` and `ecs:RegisterTaskDefinition` on `*` because AWS
  does not support resource-level authorization for task-definition operations. The
  workflow independently rejects source definitions outside `oiap-backend-task`.
- `iam:PassRole` on only `vora-oiap-ecs-execution-production-role`, further
  restricted by `iam:PassedToService = ecs-tasks.amazonaws.com`.

The role has no Terraform state access, IAM administration, infrastructure
management, secret reads, task execution permissions, frontend deployment
permissions, or wildcard ECS update access. Terraform continues to own stable ECS
service configuration; application CD owns image and task-definition revisions.

The deleted `oiap-github-actions-deploy-role` is not recreated or imported.

## Frontend application deployment role

Terraform separately defines `vora-oiap-frontend-deploy-production-role` with the
same exact repository and `production` environment OIDC trust. `_deploy-frontend.yml`
uses this role only for `aws s3 sync --delete` and CloudFront invalidation.

The inline policy grants only:

- `s3:ListBucket` on `arn:aws:s3:::oiap-frontend-543828674554`.
- `s3:PutObject` and `s3:DeleteObject` on
  `arn:aws:s3:::oiap-frontend-543828674554/*`.
- `cloudfront:CreateInvalidation` on
  `arn:aws:cloudfront::543828674554:distribution/E34DYZI9KL86U2`.

The bucket uses S3-managed AES256 encryption and BucketOwnerEnforced ownership, so
the workflow needs neither KMS nor ACL permissions. It does not download objects,
wait for invalidation completion, or deploy backend resources, so the role receives
no additional S3, CloudFront, ECS, ECR, IAM, secret, or Terraform-state permissions. The existing
frontend bucket and distribution remain external to this IAM change.

Future infrastructure execution policies, application task roles, and adoption of
other existing roles require separate review. Avoid competing ownership and broad
wildcard permissions. See the [foundation guide](../../README.md).
