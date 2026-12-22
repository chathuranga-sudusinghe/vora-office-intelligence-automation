# OIAP Terraform foundation

Current custom-domain implementation: [production domain runbook](environments/production/CUSTOM_DOMAIN.md).
The shared public Route53 zone is now confirmed as `Z1007792W7LBWTJZI5W3`, owned
by `vora-technologies/vora-platform-infrastructure`. OIAP references it and owns
only its own validation and alias records. The older DNS migration inventory below
is historical; OIAP must not create or adopt the shared zone or website resources.

The application production root defines the OIAP-specific ECS task execution plus
backend and frontend application deployment roles and manages the adopted production
ECR, CloudWatch, ECS cluster, backend load-balancing resources, and stable ECS service configuration. It does not manage
an ECS task-definition resource or application release revisions. The separate
[bootstrap root](bootstrap/README.md) remains limited to the OIAP Terraform identity
and state permissions. The shared state platform is owned by
`vora-technologies/vora-platform-infrastructure`. Repository configuration does not
execute imports, applies, task revisions, service updates, DNS changes, or workflow
automation; each state or infrastructure operation requires separate authorization
and review.

## Layout and ownership

```text
infra/terraform/
├── README.md
├── bootstrap/                       # Project identity/state policy; partial S3 backend
│   └── README.md                    # Resources, trust, permissions, migration
├── environments/
│   └── production/                  # Application root; default workspace
│       ├── versions.tf              # Terraform and AWS provider constraints
│       ├── .terraform.lock.hcl      # Provider version/checksums; keep in Git
│       ├── backend.tf               # Partial S3 backend
│       ├── backend.tfbackend.example
│       ├── locals.tf                # Account, regions, naming, tags
│       ├── providers.tf             # Default AWS and aws.us_east_1
│       └── main.tf                  # IAM resources and backend module
└── modules/
    ├── dns/README.md
    ├── acm/README.md
    ├── frontend/README.md
    ├── backend/README.md
    ├── rds/README.md
    └── iam/README.md
```

The backend directory implements the adopted ECR, log group, ECS cluster, ALB stack,
and stable ECS service configuration.
ACM, DNS, and frontend now implement the custom domain and existing CloudFront
adoption described in the runbook. RDS and IAM module directories remain placeholders.
Implemented modules declare their own
`required_providers` and receive providers from the root; they never configure credentials.
The application uses isolated production state and bootstrap has separate OIAP
project state. Shared storage does not mean shared authorization.
Module separation is not state separation; review blast radius before adopting
RDS/IAM or introducing additional roots. Do not use CLI workspaces to switch
accounts/environments; future environments get separate roots and backend keys.

Primary AWS region is `ap-south-1`. The root alias `aws.us_east_1` is reserved for
CloudFront viewer ACM certificates. Regional ALB certificates use the primary
provider. AWS requires CloudFront viewer ACM certificates in `us-east-1`:
[AWS certificate requirements](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html).
Both application provider configurations restrict the account to `543828674554`.
Bootstrap uses only `ap-south-1`; it does not need an ACM provider or manage certificates.

For future module calls, explicitly pass `aws = aws` for regional resources and
`aws = aws.us_east_1` for the viewer-certificate module instance. If a child later
uses multiple configurations, declare `configuration_aliases` there and pass
both explicitly. Keep DNS validation records owned by DNS; ACM owns certificate
and validation completion. This avoids two modules owning the same record.

## Naming and tagging

Required provider defaults are `project = vora-oiap`, `environment = production`,
and `managed_by = terraform`. Future approved new resources may use
`vora-oiap-production-<component>` as a naming prefix; this does **not** rename
existing `oiap-*` resources. Apply naming rules per AWS service constraints.
Do not derive imported resource names from the new prefix. Module resources must
not override these reserved tags. Default tags may propose updates on import;
review tag changes separately instead of treating them as an automatic no-op.

## Production inventory and evidence

The live inventory and DNS architecture below were verified and supplied by the
project owner on 2026-09-12. This documentation update did not query AWS or DNS.
Repository-derived details are listed separately; approval of future architecture
does not mean those resources already exist or authorize their creation here.
Names and IDs are not secret values. Preserve existing physical names on adoption.

### 1. Verified live production resources

| Component | Verified value |
|---|---|
| AWS account / primary region | `543828674554` / `ap-south-1` |
| ECR repository | `oiap-backend` |
| ECR configuration | Immutable tags; scan on push; AES256 encryption; no lifecycle or repository policy; no existing tags |
| Backend log group | /ecs/oiap-backend-task; 14-day retention; STANDARD class; no KMS key; deletion protection false; no existing tags |
| ECS cluster | `oiap-cluster` |
| ECS cluster configuration | ACTIVE; Fargate usage; Container Insights disabled; ECS Exec logging DEFAULT with no KMS key or CloudWatch/S3 log configuration; FARGATE and FARGATE_SPOT associated; no default strategy or Service Connect defaults; no existing tags |
| ECS service | `oiap-backend-task-service-9yujqa33` |
| ECS service configuration | ACTIVE; task definition `oiap-backend-task:21`; desired/running 1/1; FARGATE 1.4.0; REPLICA; ECS rolling deployment 100/200 with circuit-breaker rollback; 60-second health grace; ECS managed tags enabled; propagation NONE; Availability Zone rebalancing enabled; ECS Exec disabled; no Service Connect; no tags |
| ECS task family / container | `oiap-backend-task` / `Main` |
| ALB security group | `sg-08eb066f65f94a581` / `oiap-alb-sg`; TCP 80 from `0.0.0.0/0`; all egress to `0.0.0.0/0`; no tags |
| ECS task security group | `sg-0da689c3af4697290` / `oiap-ecs-sg`; TCP 8000 from `sg-08eb066f65f94a581`; all egress to `0.0.0.0/0`; no tags |
| Backend ALB | `oiap-backend-alb`; internet-facing application ALB; IPv4; `sg-08eb066f65f94a581`; subnets `subnet-0014aded41dcc73b1`, `subnet-00f07b6c2ff0808f8`, `subnet-032ebf5040220fcd3`; no tags |
| Backend target group | `oiap-backend-tg`; HTTP:8000; IP targets; HTTP1; `/api/v1/health`; 30s interval; 5s timeout; thresholds 5/2; matcher 200; no tags |
| Backend listener | HTTP:80; forwards to `oiap-backend-tg`; forward weight 1; stickiness disabled; no HTTPS listener; no tags |
| RDS identifier | `oiap-postgres` |
| RDS engine / instance class | PostgreSQL `16.14` / `db.t4g.micro` |
| RDS database / port | `oiap` / `5432` |
| RDS publicly accessible / encrypted | `false` / `true` |
| RDS VPC | `vpc-0e469debc56a28e73` |
| RDS security group | `sg-0e8beaa196c98b54c` |
| Secrets Manager | RDS-managed master-user secret; `oiap/database-url`; `oiap/openai-api-key` |
| Frontend S3 bucket | `oiap-frontend-543828674554` |
| OIAP CloudFront distribution | `E34DYZI9KL86U2` |
| Current OIAP CloudFront hostname | `d2d2u4ttuwfwlz.cloudfront.net` |
| Existing Vora portfolio website | `vora-technologies.com` and `www.vora-technologies.com` |
| Current authoritative DNS | Hostinger |
| Account-level GitHub OIDC provider | `arn:aws:iam::543828674554:oidc-provider/token.actions.githubusercontent.com` (external/shared; not managed/imported here) |
| Legacy application CD role | `oiap-github-actions-deploy-role` was intentionally deleted and must not be recreated |
| Existing non-OIAP-state buckets | `edip-artifacts-e57ac5e7`, `edip-terraform-state-e57ac5e7`, `vora-technologies-website-prod`; do not reuse or migrate |
| Portfolio website CloudFront distribution | `EBAUYQN22BW07` |
| Portfolio website ACM certificate | `arn:aws:acm:us-east-1:543828674554:certificate/e6a21602-8365-4099-ab84-152c0e5de0e7` |
| Website certificate status/domains | ISSUED, DNS validated, renewable; `vora-technologies.com`, `www.vora-technologies.com` |

The ALB stack and ECS service networking are verified, including the service subnets,
task security group, target-group attachment, container name, and container port.
The two runtime secret ARNs used by the inspected task definition are inventoried and
referenced only by IAM; Terraform does not read their values or manage the secret
resources. Preserve RDS-managed master credentials and never copy secret values into
Terraform or create a duplicate master-user secret.

The owner reports that the exported Hostinger zone contains the root domain and
`www` pointing to the **existing Vora website CloudFront distribution**, plus ACM
validation CNAME records. The export's exact record names/values/TTLs and website
distribution hostname are not reproduced in the supplied inventory. The verified
website distribution is `EBAUYQN22BW07`; its certificate above remains untouched. Do not
substitute the OIAP distribution `E34DYZI9KL86U2` for the portfolio website target.

### 2. Repository-derived values (not additional live verification)

Sources: [`_deploy-backend.yml`](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/3a012e00dab9db0aa6c47b030b1a4e147db53e9e/.github/workflows/_deploy-backend.yml),
[`_deploy-frontend.yml`](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/3a012e00dab9db0aa6c47b030b1a4e147db53e9e/.github/workflows/_deploy-frontend.yml), and the root README
deployment diagram. These workflows were removed in issue #107; deployment is paused until D-35.

| Component | Repository evidence |
|---|---|
| ECR registry | `543828674554.dkr.ecr.ap-south-1.amazonaws.com` |
| Backend application CD role | `arn:aws:iam::543828674554:role/vora-oiap-deploy-production-role`; Terraform-defined, backend-only, and referenced by `_deploy-backend.yml` |
| Frontend application CD role | `arn:aws:iam::543828674554:role/vora-oiap-frontend-deploy-production-role`; Terraform-defined, frontend-only, and referenced by `_deploy-frontend.yml` |
| OIAP routing | CloudFront default behavior to S3; `/api/*` to ALB, then ECS |
| Deployment ownership | CD registers image-only ECS task revisions, selects the service revision, uploads frontend files, and invalidates CloudFront |
| Live task IAM | `oiap-backend-task:21` uses `vora-oiap-ecs-execution-production-role`; `taskRoleArn` is null |
| Runtime secret references | Existing OpenAI API key secret and RDS-managed database credential secret ARNs are referenced by the inspected task configuration; values were not read |

Preserve the existing OIAP routing and CloudFront hostname during later custom-domain
integration. Application deployment roles are not Terraform execution identities.
The backend CD role cannot manage infrastructure, and the Terraform production role must not deploy
application releases.

### 3. Resources and configuration not yet inventoried

- RDS ARN/endpoint, subnet group/subnet IDs, parameter group, storage settings,
  encryption key ARN, backup retention, maintenance settings, deletion protection,
  and snapshot/recovery configuration. The DB identifier, version/class, private
  access, encryption status, VPC, and security group are already verified above.
- Rotation and consumer configuration for the verified runtime secrets. Their two
  base secret ARNs are now referenced by IAM only; Terraform does not read values.
- Task-definition ownership beyond the verified execution role, null task role, and
  runtime secret references. Application CD continues to own image and task-definition
  revision releases; Terraform owns only the stable ECS service configuration.
- Portfolio website CloudFront hostname, complete Hostinger DNS export, exact ACM
  validation CNAMEs, TTLs, and DNSSEC/delegation status. The website distribution ID
  and its issued certificate ARN/domains are now verified above; OIAP's future
  certificate is not managed by the current configuration.
- Whether an applicable Route 53 hosted zone or OIAP viewer certificate already
  exists. Check before future provisioning to avoid duplicates.
- Availability of the project role name before apply, the approved bootstrap
  operator identity, and GitHub environment protection. The shared state bucket is
  external platform infrastructure; OIAP defines only
  `vora-oiap-terraform-production-role` and its state policy.

Synthetic test RDS hostnames are not production inventory. Missing detail is a
reason to complete inventory, not to recreate a verified existing resource.

### 4. Approved future resources and integration

| Approved target | Status and boundary |
|---|---|
| Route 53 public DNS for `vora-technologies.com` | Approved future DNS authority; hosted-zone existence/ID must be checked first |
| ACM TLS | Approved future certificate management; OIAP viewer certificate must cover `oiap.vora-technologies.com` in `us-east-1`; ARN/existence not yet confirmed |
| OIAP ECS execution identity | Project-specific execution role used by live task revision 21; Terraform-managed and passable only to ECS tasks |
| OIAP backend deployment identity | New `vora-oiap-deploy-production-role`; GitHub OIDC trust restricted to this repository and the `production` environment; backend ECR/ECS release permissions only |
| OIAP frontend deployment identity | New `vora-oiap-frontend-deploy-production-role`; the same exact repository/environment OIDC trust; permissions limited to syncing the production frontend bucket and invalidating the OIAP distribution |
| OIAP custom hostname | `oiap.vora-technologies.com`; future DNS/ACM/alias integration with existing OIAP distribution `E34DYZI9KL86U2` |
| Shared Vora state bucket / Terraform identity | Bucket and controls owned by `vora-platform-infrastructure`; OIAP bootstrap owns only its project role and prefix-scoped state policy |
| Future Vora subdomains | AWS/Terraform DNS and certificate/integration ownership, subject to separately reviewed changes |

These architecture approvals do not make Terraform configuration self-executing or
authorize future resource creation, state imports, DNS changes, or applies.
Reuse suitable existing resources when verified; do not provision duplicates.

## Approved DNS ownership and migration safety

**Current state:** Hostinger remains authoritative until a separately approved
cutover. **Target state:** Hostinger retains domain registration only; AWS/Terraform
owns Route 53 DNS, ACM, CloudFront integration, and future subdomains including
`oiap.vora-technologies.com`. Registration is not being transferred to AWS.
Registrar-side nameserver/delegation changes remain a coordinated Hostinger action.
Route 53 owns DNS records; the ACM module owns certificate/validation completion.

The portfolio website must remain operational throughout migration. For the later
reviewed migration, not for execution in this foundation:

1. Preserve the full Hostinger zone export and verify the exact current website
   CloudFront target, root/`www` records, ACM validation CNAMEs, TTLs, and any other
   records/dependencies in that export. Do not infer that the listed records are
   the complete zone or invent missing values.
2. Check for an existing Route 53 zone before separately approving creation or
   adoption. Reproduce the required records with equivalent Route 53 record
   semantics. Preserve website targets and ACM validation CNAME names/values;
   use Route 53's assigned zone NS/SOA rather than copying Hostinger authority
   records. Coordinate any existing DNSSEC/DS configuration before delegation.
3. Verify root and `www` resolution, existing website HTTPS, certificate validation,
   and all exported services against the prepared zone before changing delegation.
   Do not point the portfolio website at the OIAP distribution.
4. Change authoritative nameservers at Hostinger only after approval and successful
   checks. Keep the old zone/service available through DNS cache propagation,
   record the prior delegation for rollback, and monitor both root and `www`.
5. Handle OIAP's ACM certificate, CloudFront alias, and Route 53 record as a separately
   reviewed integration. Validate TLS and preserve the existing OIAP hostname and
   `/api/*` behavior; do not disrupt the portfolio website's certificate or aliases.

The original foundation phase did not define DNS/certificate resources. The current
custom-domain configuration adds OIAP-only resources and a declarative CloudFront
import; executing it requires separate plan review and apply approval.
The existing Vora website distribution and shared
zone require explicit ownership coordination, not implicit OIAP-only takeover.

## Tooling and offline validation

Terraform `>= 1.10, < 2` is required for S3 lockfile support. AWS provider major
version 6 is constrained in `versions.tf`; the lock file selects the exact release.
Review upgrades deliberately; do not routinely use `init -upgrade`.

From the repository root:

```bash
terraform fmt -recursive infra/terraform
terraform fmt -check -recursive infra/terraform
terraform -chdir=infra/terraform/environments/production init -backend=false -input=false
terraform -chdir=infra/terraform/environments/production validate
```

This init downloads/verifies provider packages and writes only local initialization
metadata and the provider lock file. It does not initialize S3 or create AWS
resources. Validation checks syntax/provider schemas, not production compatibility,
permissions, or drift. No AWS credentials are needed for these commands.
Do not run init from placeholder module directories. The implemented backend module
has its own mocked contract test and may be initialized with `-backend=false`.

## Remote state: preparation only

The production backend references the existing platform-owned bucket
`vora-terraform-state-543828674554` with the project-specific key
`vora-oiap/production/terraform.tfstate`, region `ap-south-1`, encryption, and
native S3 locking. The shared platform owner is
`vora-technologies/vora-platform-infrastructure`; OIAP must not create, import,
manage, tag, or destroy the bucket or its controls.

The [bootstrap root](bootstrap/README.md) owns only the OIAP role and its
prefix-scoped state policy. Its separate project state key is
`vora-oiap/bootstrap/terraform.tfstate`. The production role cannot access that
bootstrap key, `vora-platform/*`, `vora-edip/*`, or other project prefixes.
Shared storage does not mean shared authorization. Backend declarations do not
initialize or migrate state; those operations require explicit operator action and review.

The platform repository must enforce versioning, blocked public access, encryption,
TLS-only access, and recovery controls on the shared bucket. OIAP owns only its
least-privilege state-prefix permissions.
Use S3 native locking (`use_lockfile = true`), not a new DynamoDB lock table.
The execution identity needs access to the state object and lock object, including
DeleteObject on the `.tflock` object to release locks; state-object deletion is
not normally needed. If an approved customer-managed KMS key is selected, include
its key ID in the local backend file and grant only the necessary key access.
See [HashiCorp S3 backend documentation](https://developer.hashicorp.com/terraform/language/backend/s3).

Only after the backend and identity are independently approved:

```bash
cd infra/terraform/environments/production
cp backend.tfbackend.example backend.local.tfbackend
# Confirm platform storage and OIAP role access; verify account, bucket, and key.
# Authenticate through your approved AWS SSO/role process; never paste keys here.
terraform init -reconfigure -backend-config=backend.local.tfbackend
```

Use the `default` workspace and the dedicated key
`vora-oiap/production/terraform.tfstate`. Verify the state identity and existing
resource ownership before initialization. **Never point this root at an unrelated
or differently owned populated Terraform state**: configuration/state mismatches
could propose destructive changes. If state already exists elsewhere, stop and
review ownership/state migration;
do not blindly use `-reconfigure`, `-migrate-state`, or `terraform state push`.

Backend credentials are independent of provider credentials. Provider account
restrictions do not grant permissions; the backend example separately restricts
the account. Do not reuse or expand the existing deployment role implicitly.
The existing CD role and any CD OIDC trust issue remain outside bootstrap ownership.
The new Terraform role has exact environment trust and state access only. Its
proposed protected GitHub environment is `terraform-production`; reviewers and
`main`-only deployment restrictions must be configured separately before use.
No infrastructure execution permissions are granted until ownership/import review.

## Inventory and import workflow

1. Use the owner-verified inventory above as the baseline. Complete the remaining
   read-only inventory of exact ARNs/settings, dependencies, existing Terraform
   ownership, and backup/recovery status before modeling resources. Do not treat
   approved future DNS/ACM architecture as proof that those resources already exist.
2. Agree on CD/Terraform ownership before importing. CD currently updates the ECS
   service task definition and uploads frontend objects. Terraform must not revert
   task revisions or manage uploaded build objects. Model a deliberate ownership
   boundary; do not mask all drift with blanket `ignore_changes`.
3. Implement only the selected module resources using the existing physical names
   and settings. Confirm version-specific import ID formats in AWS provider docs.
   Do not import a resource already owned by another state.
4. Prepare the approved remote backend, then import one dependency group at a time.
   Existing resources must never be adopted by applying a creation plan. Several
   backend resources have already completed their separately authorized import and
   post-import review. Before any remaining or recovery import, inspect state and
   never import an address that is already present.
5. Review the post-import plan. Require no unintended changes, no replacements,
   no deletions, and no new infrastructure. Resolve provider defaults and tag
   differences before considering a separate change apply.

Reference commands for separately authorized adoption or state recovery follow.
Some adoptions have already occurred; always inspect the target state first and do
not repeat an import for an address that is already managed:

```bash
terraform import 'module.backend.aws_ecr_repository.this' 'oiap-backend'
terraform import 'module.backend.aws_cloudwatch_log_group.this' '/ecs/oiap-backend-task'
terraform import 'module.backend.aws_ecs_cluster.this' 'oiap-cluster'
terraform import 'module.backend.aws_ecs_cluster_capacity_providers.this' 'oiap-cluster'
terraform import 'module.backend.aws_security_group.alb' 'sg-08eb066f65f94a581'
terraform import 'module.backend.aws_vpc_security_group_ingress_rule.alb_http' 'sgr-0220c954ac757504e'
terraform import 'module.backend.aws_vpc_security_group_egress_rule.alb_all' 'sgr-0df3fbafa658f714e'
terraform import 'module.backend.aws_security_group.ecs_tasks' 'sg-0da689c3af4697290'
terraform import 'module.backend.aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb' 'sgr-035d33d5e528fc18a'
terraform import 'module.backend.aws_vpc_security_group_egress_rule.ecs_tasks_all' 'sgr-038bee0f0e73b6170'
terraform import 'module.backend.aws_lb.backend' 'arn:aws:elasticloadbalancing:ap-south-1:543828674554:loadbalancer/app/oiap-backend-alb/b2961e9edf113bd3'
terraform import 'module.backend.aws_lb_target_group.backend' 'arn:aws:elasticloadbalancing:ap-south-1:543828674554:targetgroup/oiap-backend-tg/8274124395eeaccd'
terraform import 'module.backend.aws_lb_listener.http' 'arn:aws:elasticloadbalancing:ap-south-1:543828674554:listener/app/oiap-backend-alb/b2961e9edf113bd3/fdaa892e96ce38f9'
terraform import 'module.backend.aws_ecs_service.backend' 'oiap-cluster/oiap-backend-task-service-9yujqa33'
terraform import 'module.frontend.aws_s3_bucket.this' 'oiap-frontend-543828674554'
```

Standalone VPC security-group rule resources import by their AWS `sgr-...` IDs. The
ALB, target group, and listener import by full ARN rather than by name. Import the
security group and both rules separately; importing only the group does not put the
standalone rule resources into state.

AWS provider v6.64.0 reads an imported forward action into both
`target_group_arn` and `forward.target_group`. The backend module configures both
with the same ARN, which the provider explicitly permits, while the forward block
preserves target weight and disabled stickiness. It also declares the observed
false values for target-group Lambda multi-value headers, proxy protocol v2, and
security-group rule revocation on delete.

The ECS task security group and both standalone task rules should likewise show
only additive provider default tags after import.

After importing the taggable backend resources, the root provider default tags are
expected to propose adding project = vora-oiap, environment = production, and
managed_by = terraform because the live resources have no tags. This is additive
tag-only drift to review, not a reason to add ignore_changes. The ECS capacity
provider association does not support tags. The imported load-balancing stack should
otherwise preserve the existing HTTP-only behavior, rules, subnet placement, health
check, and disabled stickiness; its next plan should therefore be tag-only.
The ECS service should add only provider default tags after import. Terraform owns
its stable configuration and desired count, while `ignore_changes = [task_definition]`
delegates only revision releases to application CD. Provider v6.64.0 may retain
computed values such as deployment bake time `"0"`, the ECS service-linked role,
empty collections, and `wait_for_steady_state = false`; these are provider-normalized
state, not ownership exceptions.
The live API also returns circuit-breaker reset/threshold details that AWS provider
v6.64.0 does not expose in its ECS service schema; the provider reads only the
supported `enable` and `rollback` values, so those extra API fields are not plan drift.

The cluster keeps Container Insights disabled and preserves ECS Exec logging DEFAULT
without KMS encryption or a CloudWatch/S3 log destination, and omits Service Connect
defaults.

Start with inventory and the state prerequisite, then a small isolated resource
such as ECR. Model IAM/network dependencies before ECS/RDS; handle ACM/DNS
validation ownership together, then frontend distribution/aliases. Do not import
shared Route 53 zones, IAM policies, or network objects without the owner's approval.
RDS adoption additionally requires confirmed backups, retention, deletion
protection, and an explicit replacement/destroy review.

## Plan and apply safety

After remote backend initialization and reviewed import configuration:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -input=false -lock-timeout=5m -out=production.tfplan
terraform show production.tfplan
```

Run formatting from `infra/terraform` to include all future modules. Plan may read
AWS and write remote lock metadata; a saved plan can contain sensitive values.
Keep state, plans, local backend files, and local tfvars out of Git and public logs.
Secrets stay in Secrets Manager; do not read secret values through Terraform data
sources or place them in variables/outputs. `sensitive = true` only hides display;
it does not remove values from state. Reference approved secret ARNs instead.

The repository does not automate Terraform apply. The current domain plan must
meet the custom-domain runbook acceptance gate; existing IAM/backend resources
must remain unchanged.
The live task definition already uses the OIAP execution role. This configuration
does not manage or recreate the former shared execution role and does not register
application task definitions. Applies require review of the exact saved plan, identity, state, and workspace. Apply only that reviewed plan, never
`-auto-approve` or an unreviewed fresh plan. Do not use `-target` as the normal
workflow, `-lock=false`, force-unlock, or destroy to work around an error.
Import/adoption and intended infrastructure changes should be separate reviews.
