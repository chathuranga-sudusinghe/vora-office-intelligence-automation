# RDS boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** Existing database and explicitly assigned subnet/parameter-group configuration; no schema or pgvector migration execution.
- **Proposed inputs:** Verified DB identifier/ARN, engine/version, storage settings, subnet/security-group IDs, encryption key ARN, backup/maintenance settings, and approved secret reference.
- **Proposed outputs:** Non-secret DB identifier, endpoint and port if required by consumers.
- **Provider wiring:** Primary AWS provider in ap-south-1.
- **Adoption constraints:** Verified production DB: `oiap-postgres`, PostgreSQL `16.14`, `db.t4g.micro`, database `oiap`, port `5432`, publicly accessible `false`, encrypted `true`, VPC `vpc-0e469debc56a28e73`, security group `sg-0e8beaa196c98b54c`. Preserve these settings. The runtime OpenAI API key and RDS-managed database credential secret ARNs used by the inspected ECS task definition are inventoried and referenced only by IAM; Terraform does not read their values or manage those secrets. Consumer and rotation details, including whether `oiap/database-url` remains in use, still require review. Never set a plaintext master password or read a secret value into state. Subnet/parameter groups, storage/KMS details, backup/retention and deletion-protection settings still need confirmation before adoption; review prevent_destroy and snapshot behavior. Never use synthetic test hostnames or create a duplicate DB/managed secret.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
