# Backend infrastructure boundary

This module defines the existing production ECR repository, CloudWatch log group,
ECS cluster/capacity-provider association, ECS service, and backend ALB stack for
adoption. It does not define the task definition, container image, autoscaling, or
Service Connect, and does not add HTTPS, certificates, redirects, or WAF.

- **Current ownership:** Existing ECR repository `oiap-backend`, imported at `module.backend.aws_ecr_repository.this` in a separately approved operation.
- **Current ownership:** Existing CloudWatch log group /ecs/oiap-backend-task, imported at module.backend.aws_cloudwatch_log_group.this in a separately approved operation.
- **Current ownership:** Existing ECS cluster oiap-cluster and its FARGATE and FARGATE_SPOT association, imported as two resources in separately approved operations.
- **Current ownership:** Existing ALB security group and standalone rules, application load balancer, target group, and HTTP listener.
- **Current ownership:** Existing ECS task security group and standalone ALB-sourced ingress and all-traffic egress rules.
- **Current ownership:** Existing ECS service stable configuration, networking, desired count, load-balancer attachment, and deployment behavior. Application CD owns task-definition revisions.
- **Inputs:** Existing backend names, security-group names, VPC ID, ALB/service subnet IDs, and the revision-21 task-definition adoption seed.
- **Outputs:** Existing backend identifiers, ARNs, repository URL, ALB DNS name, service identity, and physical load-balancing names.
- **Provider wiring:** Primary AWS provider in ap-south-1.
- **ECR settings:** Immutable tags, scan on push, and AES256 encryption. No lifecycle policy or repository policy is managed.
- **Log group settings:** 14-day retention, STANDARD class, no KMS key, and AWS deletion protection disabled. Terraform prevent_destroy protects it from planned destruction.
- **ECS cluster settings:** Container Insights disabled; ECS Exec logging DEFAULT with no KMS key or log configuration; FARGATE and FARGATE_SPOT associated; no default strategy or Service Connect defaults.
- **Load-balancing settings:** ALB-specific security group with standalone HTTP ingress and all-traffic egress rules and `revoke_rules_on_delete = false`; internet-facing IPv4 application ALB across the three existing subnets; HTTP:8000 IP target group with the existing health check, Lambda multi-value headers disabled, and proxy protocol v2 disabled; HTTP:80 listener forwarding with stickiness disabled.
- **ECS task network settings:** Private task security group allowing only TCP:8000 from the module-managed ALB security group, with the existing all-traffic IPv4 egress rule and `revoke_rules_on_delete = false`.
- **ECS service settings:** One Fargate 1.4.0 replica with desired count 1; rolling 100/200 deployment with circuit-breaker rollback; 60-second health grace period; ECS managed tags enabled; public task IP enabled in the three existing subnets; `Main:8000` attached to the existing target group; ECS Exec and Service Connect disabled.
- **Adoption constraints:** Retain all existing physical names and behavior. Managed production resources and rules have prevent_destroy; do not bypass it. Do not add HTTPS, redirects, certificates, WAF, public task ingress, or additional security rules. Terraform owns the service except `task_definition`; application CD owns image releases and task-definition revisions through `ignore_changes = [task_definition]` only. Desired count and all other service settings remain Terraform-owned.

The module declares its AWS provider source and receives the configured provider
from the production root. It does not configure credentials or own remote-state
storage. Root provider default tags are intentionally inherited. The taggable live
resources currently have no tags, so their first post-import plans should propose
the standard OIAP tags. The ECS capacity-provider association does not support tags.
Standalone security-group rules import by their AWS sgr IDs; ALB, target group, and
listener resources import by ARN. ECS services import by
`cluster-name/service-name`. Review additive drift rather than suppressing it.
AWS provider v6.64.0 reads a forward action's target group in both the action-level
`target_group_arn` and the explicit `forward.target_group` representation during
import. This module intentionally configures both with the same ARN, as required
by the provider's validator, to preserve the imported shape without changing the
single-target routing, weight, or disabled stickiness configuration.
See [foundation guide](../../README.md).
