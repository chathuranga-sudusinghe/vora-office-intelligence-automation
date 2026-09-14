output "ecs_execution_role_arn" {
  description = "ARN of the OIAP-specific production ECS task execution role."
  value       = aws_iam_role.ecs_execution.arn
}

output "backend_deploy_role_arn" {
  description = "ARN of the OIAP production backend application deployment role."
  value       = aws_iam_role.backend_deploy.arn
}

output "frontend_deploy_role_arn" {
  description = "ARN of the OIAP production frontend application deployment role."
  value       = aws_iam_role.frontend_deploy.arn
}

output "backend_ecr_repository_url" {
  description = "URL of the adopted OIAP backend ECR repository."
  value       = module.backend.repository_url
}

output "backend_log_group_arn" {
  description = "ARN of the adopted OIAP backend CloudWatch log group."
  value       = module.backend.log_group_arn
}

output "backend_ecs_cluster_arn" {
  description = "ARN of the adopted OIAP production ECS cluster."
  value       = module.backend.cluster_arn
}

output "backend_alb_security_group_id" {
  description = "ID of the adopted OIAP backend ALB security group."
  value       = module.backend.alb_security_group_id
}

output "backend_ecs_task_security_group_id" {
  description = "ID of the adopted OIAP backend ECS task security group."
  value       = module.backend.ecs_task_security_group_id
}

output "backend_alb_arn" {
  description = "ARN of the adopted OIAP backend Application Load Balancer."
  value       = module.backend.alb_arn
}

output "backend_alb_dns_name" {
  description = "DNS name of the adopted OIAP backend Application Load Balancer."
  value       = module.backend.alb_dns_name
}

output "backend_target_group_arn" {
  description = "ARN of the adopted OIAP backend target group."
  value       = module.backend.target_group_arn
}

output "backend_http_listener_arn" {
  description = "ARN of the adopted OIAP backend HTTP listener."
  value       = module.backend.http_listener_arn
}

output "backend_ecs_service_name" {
  description = "Name of the adopted OIAP production ECS service."
  value       = module.backend.service_name
}

output "backend_ecs_service_arn" {
  description = "ARN of the adopted OIAP production ECS service."
  value       = module.backend.service_arn
}
