# ECS / ECR backend boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** Existing ECR repository, ECS cluster/service and a reviewed boundary for task-definition configuration. ALB/network/logging ownership must be decided before extending this module.
- **Proposed inputs:** Existing repository/cluster/service names; observed task family/container; approved subnet/security-group and target-group IDs; execution/task-role and secret ARNs.
- **Proposed outputs:** Repository URL and cluster/service identifiers.
- **Provider wiring:** Primary AWS provider in ap-south-1.
- **Adoption constraints:** Retain oiap-backend, oiap-cluster, oiap-backend-task-service-9yujqa33, task family oiap-backend-task, and container Main. CD registers image-only task revisions and selects the service task definition; resolve that ownership explicitly before adoption. Do not hardcode a current image or invent ALB/VPC resources.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
