# Production custom domain

Implement `https://oiap.vora-technologies.com` on the existing OIAP distribution.
This configuration does not authorize an apply. No application, ECS, RDS,
deployment-role, portfolio website, or shared-zone resource changes are included.

## Architecture and addresses

| Address | Purpose |
|---|---|
| `module.acm.aws_acm_certificate.this` | Dedicated RSA_2048 DNS-validated certificate, exactly `oiap.vora-technologies.com`, using `aws.us_east_1` |
| `module.acm.aws_acm_certificate_validation.this` | Wait for ISSUED before returning the certificate ARN to CloudFront |
| `module.dns.data.aws_route53_zone.shared` | Read public zone `Z1007792W7LBWTJZI5W3` by ID; never own/import the zone |
| `module.dns.aws_route53_record.validation` | One ACM-provided CNAME, TTL 60, retained for renewal |
| `module.frontend.aws_cloudfront_distribution.this` | Import existing `E34DYZI9KL86U2`, then update viewer alias/certificate |
| `module.dns.aws_route53_record.frontend["A"]` | IPv4 alias to the existing distribution |
| `module.dns.aws_route53_record.frontend["AAAA"]` | IPv6 alias because this distribution already enables IPv6 |

The shared zone is owned by `vora-technologies/vora-platform-infrastructure`.
CloudFront alias targets use `d2d2u4ttuwfwlz.cloudfront.net` and CloudFront's
`Z2FDTNDATAQYW2` target zone, not the parent zone ID. Both aliases disable target
health evaluation. ACM supplies the validation CNAME name/value only after request;
no token is invented or hard-coded. No additional SAN or wildcard is requested.

The website certificate
`arn:aws:acm:us-east-1:543828674554:certificate/e6a21602-8365-4099-ab84-152c0e5de0e7`
and website distribution `EBAUYQN22BW07` remain untouched.

AWS requires viewer ACM certificates in
[us-east-1](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html)
and [both A and AAAA aliases when IPv6 is enabled](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html).
Use SNI-only and TLSv1.2_2021. Existing HTTP-only origin transport remains unchanged.

## Inventory and adoption

Read-only inspection on 2026-09-16 confirmed account `543828674554`, the public
zone identity, exact CloudFront configuration and tags, and absence of an OIAP
certificate with this primary name and OIAP DNS records. The production state
listed the existing IAM/backend resources but no frontend, ACM, or DNS resources.
No other repository or state was inspected; confirm no other owner manages the
OIAP distribution before approving adoption.

`custom_domain.tf` contains an import block for `E34DYZI9KL86U2`; a real plan must
show **import and in-place update**, never distribution creation/replacement.
The import becomes persistent only during a separately approved apply. No CLI
import has been run. If the distribution appears in another state, stop and agree
on a migration; do not import it into two states.

Certificate, DNS records, and distribution have `prevent_destroy`; certificate
also has `create_before_destroy`. Intentional replacement/removal requires review
of lifecycle protection. No new `ignore_changes` hides drift. Existing unrelated
CD ownership boundaries remain intact.

## Plan acceptance gate

Expect **1 import, 5 additions, 1 in-place change, 0 deletions**:
certificate, validation waiter, validation CNAME, and A/AAAA aliases are additions.
CloudFront changes only aliases, viewer certificate, and additive default tags
(`project`, `environment`, `managed_by`), preserving `Name=oiap-frontend`.
ACM's waiter is a Terraform resource, not a second certificate in AWS.

Reject replacements, distribution creation, origin/behavior/error/routing changes,
changes to ECS/RDS/IAM, root/www records, the website certificate/distribution, or
zone ownership. Resolve unexpected live drift before apply. Do not use `-target`
or ignore drift to force this plan through.

Before apply:

1. Confirm the branch, account, default workspace, OIAP backend key
   `vora-oiap/production/terraform.tfstate`, and exclusive CloudFront ownership.
2. Recheck OIAP DNS/certificate existence and public delegation. If a certificate
   or record has appeared, review adoption instead of creating/overwriting it.
   Confirm effective CAA policy permits Amazon certificate issuance.
3. Use an approved Terraform identity with scoped ACM, CloudFront, Route53 and
   state permissions. No deployment/bootstrap role permissions were changed here.
4. Initialize modules, create a fresh saved production plan, and review the exact
   import/update and all resource actions against the gate above. Standard remote
   planning writes lock metadata; obtain authorization for that operational step.
5. Obtain separate approval to apply the reviewed production plan. Do not apply
   the temporary local-state verification plan used during development.

From the repository root, after operational authorization:

```bash
terraform -chdir=infra/terraform/environments/production init -input=false -lockfile=readonly
terraform -chdir=infra/terraform/environments/production plan -input=false -lock-timeout=5m -out=custom-domain.tfplan
terraform -chdir=infra/terraform/environments/production show custom-domain.tfplan
```

After a separately approved apply, verify certificate ISSUED, distribution Deployed,
A/AAAA resolution, HTTPS for the new and original CloudFront hostnames, frontend
assets and `/api/v1/health`, and application login/session behavior. No application
code or origin policy adjustments are included. Keep the validation record for
renewal; rollback requires a reviewed plan, not resource deletion.

## Validation

Production and module tests use mocked providers only. They check certificate
scope, validated ARN wiring, retained routing/OAC/policies, TLS, aliases, public-zone
selection, rejection of wrong-zone names/unrelated validation, and IPv4-only behavior.
They do not verify AWS issuance, DNS propagation, permissions, or browser behavior.

```bash
terraform fmt -recursive infra/terraform
terraform fmt -check -recursive infra/terraform
terraform -chdir=infra/terraform/environments/production init -backend=false -input=false -lockfile=readonly
terraform -chdir=infra/terraform/environments/production validate
terraform -chdir=infra/terraform/environments/production test
# For each new module (acm, dns, frontend), initialize locally, validate and test.
git diff --check
```

A read-only real plan can be verified without AWS mutations by copying only OIAP's
configuration and state snapshot into a temporary local-backend directory, keeping
local locking enabled, and planning there. Such snapshots/plans are sensitive local
artifacts, never committed and never used to apply to production. The reviewed
production plan must be regenerated against the real backend before apply.

### Implementation verification (2026-09-16)

Terraform 1.16.0 / locked AWS provider 6.64.0: production validation passed;
production tests 5/5, ACM 1/1, DNS 4/4, frontend 1/1 passed. Formatting and
`git diff --check` passed. A real plan against a local copy of production state
confirmed 1 import, 5 additions, 1 in-place update, 0 deletions. Its JSON showed
CloudFront differences only in `aliases`, `viewer_certificate`, and `tags_all`;
all existing IAM/backend resources were no-ops. No origin or behavior changes.
No AWS mutation, remote state write, import execution, or Terraform apply occurred.
This is a point-in-time check; regenerate the production plan before approval.
