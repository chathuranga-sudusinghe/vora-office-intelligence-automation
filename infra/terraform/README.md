# OIAP Terraform foundation

This is a resource-free scaffold for adopting existing production infrastructure.
It does not create, read, import, rename, or take ownership of AWS resources.
There are no resource/data/import blocks or active module calls. No Terraform
workflow or production apply automation is introduced.

## Layout and ownership

```text
infra/terraform/
├── README.md
├── environments/
│   └── production/                  # Only executable root; default workspace
│       ├── versions.tf              # Terraform and AWS provider constraints
│       ├── .terraform.lock.hcl      # Provider version/checksums; keep in Git
│       ├── backend.tf               # Partial S3 backend
│       ├── backend.tfbackend.example
│       ├── locals.tf                # Account, regions, naming, tags
│       ├── providers.tf             # Default AWS and aws.us_east_1
│       └── main.tf                  # Intentionally no module calls
└── modules/
    ├── dns/README.md
    ├── acm/README.md
    ├── frontend/README.md
    ├── backend/README.md
    ├── rds/README.md
    └── iam/README.md
```

Module directories define proposed ownership/contracts only; they are not yet
implemented Terraform modules. They will declare their own `required_providers`
and receive providers from the root, never configure credentials themselves.
Start with one isolated production state to avoid premature cross-state coupling.
Module separation is not state separation; review blast radius before adopting
RDS/IAM or introducing additional roots. Do not use CLI workspaces to switch
accounts/environments; future environments get separate roots and backend keys.

Primary AWS region is `ap-south-1`. The root alias `aws.us_east_1` is reserved for
CloudFront viewer ACM certificates. Regional ALB certificates use the primary
provider. AWS requires CloudFront viewer ACM certificates in `us-east-1`:
[AWS certificate requirements](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html).
Both provider configurations restrict the account to `543828674554`.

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
| ECS cluster | `oiap-cluster` |
| ECS service | `oiap-backend-task-service-9yujqa33` |
| ECS task family / container | `oiap-backend-task` / `Main` |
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
| Existing Vora company website | `vora-technologies.com` and `www.vora-technologies.com` |
| Current authoritative DNS | Hostinger |

The VPC and security-group IDs above are verified for RDS; they do not establish
the ECS/ALB subnet or security-group configuration. Secret existence/names are
verified, but their exact ARNs have not been supplied. Obtain approved ARNs for
future references; never read or copy secret values into Terraform. Preserve
RDS-managed master credentials; do not create a duplicate master-user secret.

The owner reports that the exported Hostinger zone contains the root domain and
`www` pointing to the **existing Vora website CloudFront distribution**, plus ACM
validation CNAME records. The export's exact record names/values/TTLs and website
distribution ID/hostname are not reproduced in the supplied inventory. Do not
substitute the OIAP distribution `E34DYZI9KL86U2` for the company website target.

### 2. Repository-derived values (not additional live verification)

Sources: `.github/workflows/_deploy-backend.yml`,
`.github/workflows/_deploy-frontend.yml`, and the root README deployment diagram.

| Component | Repository evidence |
|---|---|
| ECR registry | `543828674554.dkr.ecr.ap-south-1.amazonaws.com` |
| Existing application CD role | `arn:aws:iam::543828674554:role/oiap-github-actions-deploy-role` |
| OIAP routing | CloudFront default behavior to S3; `/api/*` to ALB, then ECS |
| Deployment ownership | CD registers image-only ECS task revisions, selects the service revision, uploads frontend files, and invalidates CloudFront |
| Runtime wiring | Secrets Manager references and CloudWatch logging; exact runtime ARNs/configuration still need inventory |

Preserve the existing OIAP routing and CloudFront hostname during later custom-domain
integration. The application CD role is not an approved Terraform execution role.

### 3. Resources and configuration not yet inventoried

- RDS ARN/endpoint, subnet group/subnet IDs, parameter group, storage settings,
  encryption key ARN, backup retention, maintenance settings, deletion protection,
  and snapshot/recovery configuration. The DB identifier, version/class, private
  access, encryption status, VPC, and security group are already verified above.
- Exact ARNs for the three verified Secrets Manager entries; generated name of the
  RDS-managed master-user secret and current consumer/rotation configuration.
- ECS/ALB subnet and security-group IDs; ALB, listeners, target groups, execution/task
  roles, log groups, and complete policies/configuration. Shared-network ownership
  and any existing Terraform state ownership also need confirmation.
- Company website CloudFront distribution ID/hostname, complete Hostinger DNS export,
  exact ACM validation CNAMEs, certificate ARNs/domains, TTLs, and DNSSEC/delegation
  status. Website domains and current Hostinger authority are already verified.
- Whether an applicable Route 53 hosted zone or OIAP viewer certificate already
  exists. Check before future provisioning to avoid duplicates.
- Approved state bucket, optional state KMS key, and Terraform execution identity.
  None are provisioned or selected by this foundation.

Synthetic test RDS hostnames are not production inventory. Missing detail is a
reason to complete inventory, not to recreate a verified existing resource.

### 4. Approved future resources and integration

| Approved target | Status and boundary |
|---|---|
| Route 53 public DNS for `vora-technologies.com` | Approved future DNS authority; hosted-zone existence/ID must be checked first |
| ACM TLS | Approved future certificate management; OIAP viewer certificate must cover `oiap.vora-technologies.com` in `us-east-1`; ARN/existence not yet confirmed |
| OIAP custom hostname | `oiap.vora-technologies.com`; future DNS/ACM/alias integration with existing OIAP distribution `E34DYZI9KL86U2` |
| Future Vora subdomains | AWS/Terraform DNS and certificate/integration ownership, subject to separately reviewed changes |

These are architecture approvals, not authorization to create resources, import
state, change DNS delegation, or run apply during this documentation phase.
Reuse suitable existing resources when verified; do not provision duplicates.

## Approved DNS ownership and migration safety

**Current state:** Hostinger remains authoritative until a separately approved
cutover. **Target state:** Hostinger retains domain registration only; AWS/Terraform
owns Route 53 DNS, ACM, CloudFront integration, and future subdomains including
`oiap.vora-technologies.com`. Registration is not being transferred to AWS.
Registrar-side nameserver/delegation changes remain a coordinated Hostinger action.
Route 53 owns DNS records; the ACM module owns certificate/validation completion.

The company website must remain operational throughout migration. For the later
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
   Do not point the company website at the OIAP distribution.
4. Change authoritative nameservers at Hostinger only after approval and successful
   checks. Keep the old zone/service available through DNS cache propagation,
   record the prior delegation for rollback, and monitor both root and `www`.
5. Handle OIAP's ACM certificate, CloudFront alias, and Route 53 record as a separately
   reviewed integration. Validate TLS and preserve the existing OIAP hostname and
   `/api/*` behavior; do not disrupt the company website's certificate or aliases.

No DNS records, certificates, hosted zones, nameservers, imports, or AWS resources
are changed by this scaffold. The existing Vora website distribution and shared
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
Do not run init from module placeholder directories.

## Remote state: preparation only

The partial backend is intentionally unusable until an existing, separately
approved state bucket is identified and configured. Do not use the frontend
asset bucket for state. This root must not create its own backend infrastructure.
This bootstrap explanation remains appropriate: the newly verified application
inventory does not establish a state bucket, state key ownership, or execution
identity. Review backend bootstrapping separately if no approved bucket exists;
any future bootstrap belongs outside this production root and must finish before
this root can initialize its remote backend. Do not add a bucket resource here.

The state bucket must have versioning, blocked public access, encryption, TLS-only
access, least-privilege bucket/object permissions, and a recovery procedure.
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
# Replace the bucket placeholder; verify account, region, key, and encryption.
# Authenticate through your approved AWS SSO/role process; never paste keys here.
terraform init -reconfigure -backend-config=backend.local.tfbackend
```

Use the `default` workspace and the dedicated key
`vora-oiap/production/terraform.tfstate`. Verify that this key is unused before
first adoption. **Never point this empty scaffold at an existing populated
Terraform state**: the missing resource configuration could propose destruction.
If state already exists elsewhere, stop and review ownership/state migration;
do not blindly use `-reconfigure`, `-migrate-state`, or `terraform state push`.

Backend credentials are independent of provider credentials. Provider account
restrictions do not grant permissions; the backend example separately restricts
the account. Do not reuse or expand the existing deployment role implicitly.
The known CD OIDC trust issue is outside this foundation.

## Future inventory and import workflow — do not execute yet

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
   Existing resources must never be adopted by applying a creation plan. CLI
   `terraform import` writes state; it is not authorized in this foundation.
5. Review the post-import plan. Require no unintended changes, no replacements,
   no deletions, and no new infrastructure. Resolve provider defaults and tag
   differences before considering a separate change apply.

Examples for a **later reviewed phase only**, once those resource addresses
actually exist (they do not exist in this scaffold):

```bash
terraform import 'module.backend.aws_ecr_repository.this' 'oiap-backend'
terraform import 'module.frontend.aws_s3_bucket.this' 'oiap-frontend-543828674554'
```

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

No apply is authorized or needed for this scaffold. Later applies require human
review of the exact saved plan, correct identity/state/workspace, no unexplained
replacement/deletion, and explicit approval. Apply only that reviewed plan, never
`-auto-approve` or an unreviewed fresh plan. Do not use `-target` as the normal
workflow, `-lock=false`, force-unlock, or destroy to work around an error.
Import/adoption and intended infrastructure changes should be separate reviews.
