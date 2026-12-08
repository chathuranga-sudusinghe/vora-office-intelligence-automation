# OIAP Terraform bootstrap

This root manages only the OIAP project-specific Terraform identity and production
state policy. It does not own the shared Terraform state platform.

## Ownership boundary

The shared platform owner is
`vora-technologies/vora-platform-infrastructure`. That repository owns
`vora-terraform-state-543828674554` and its versioning, encryption, public access
block, ownership controls, bucket policy, lifecycle protection, and platform tags.
OIAP references the bucket as external infrastructure and must not create, import,
manage, tag, or destroy it.

OIAP owns its project-specific role
`vora-oiap-terraform-production-role`, inline policy
`vora-oiap-production-state`, production state
`vora-oiap/production/terraform.tfstate`, and native lock object. The bootstrap
root has a separate OIAP state key: `vora-oiap/bootstrap/terraform.tfstate`.

Shared storage does not mean shared authorization. OIAP permissions are limited
to `vora-oiap/production/*`; they do not grant access to `vora-platform/*`,
`vora-edip/*`, or any other project prefix.

## Managed resources

A plan contains only:

- `aws_iam_role.terraform_production`
- `aws_iam_role_policy.production_state`

The account-level GitHub OIDC provider is existing shared infrastructure and is
referenced only by
`arn:aws:iam::543828674554:oidc-provider/token.actions.githubusercontent.com`.
It is not created or imported here.

## Trust and permissions

The role trust permits `sts:AssumeRoleWithWebIdentity` with exact matches for
the `sts.amazonaws.com` audience and the renamed repository's default immutable
GitHub OIDC subject for the `terraform-production` environment. The subject binds
the owner and repository names and IDs to the environment. Live role assumption
remains to be verified.

[GitHub OIDC subject format](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims)

The inline policy grants:

1. `s3:ListBucket` on the shared bucket only when
   `s3:prefix` matches `vora-oiap/production/*`.
2. `s3:GetObject` and `s3:PutObject` on exactly
   `vora-oiap/production/terraform.tfstate`.
3. `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` on exactly
   `vora-oiap/production/terraform.tfstate.tflock`.

DeleteObject is only for releasing the native S3 lock. The role receives no
state-object deletion, bucket administration, IAM self-modification, secret,
application deployment, or infrastructure execution permission.

## Backend configuration

The production backend uses `vora-oiap/production/terraform.tfstate`. The
bootstrap example uses the separate OIAP-owned key
`vora-oiap/bootstrap/terraform.tfstate`; the production role cannot access it.
A separately approved bootstrap operator is required. No backend is initialized
or migrated by this task.

## Validation

```bash
terraform fmt -recursive infra/terraform
terraform fmt -check -recursive infra/terraform
terraform -chdir=infra/terraform/bootstrap init -backend=false -input=false
terraform -chdir=infra/terraform/bootstrap validate
terraform -chdir=infra/terraform/bootstrap test
terraform -chdir=infra/terraform/bootstrap plan -input=false
git diff --check
```

Expected plan: two OIAP IAM resources and no shared S3/platform resources.
Do not apply, import, commit, or push as part of this task.
