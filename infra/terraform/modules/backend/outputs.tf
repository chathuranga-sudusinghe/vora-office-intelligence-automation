output "repository_name" {
  description = "Name of the adopted ECR repository."
  value       = aws_ecr_repository.this.name
}

output "repository_url" {
  description = "URL of the adopted ECR repository."
  value       = aws_ecr_repository.this.repository_url
}

output "log_group_arn" {
  description = "ARN of the adopted backend CloudWatch log group."
  value       = aws_cloudwatch_log_group.this.arn
}

output "log_group_name" {
  description = "Name of the adopted backend CloudWatch log group."
  value       = aws_cloudwatch_log_group.this.name
}

output "cluster_arn" {
  description = "ARN of the adopted production ECS cluster."
  value       = aws_ecs_cluster.this.arn
}

output "cluster_name" {
  description = "Name of the adopted production ECS cluster."
  value       = aws_ecs_cluster.this.name
}

output "alb_security_group_id" {
  description = "ID of the adopted ALB security group."
  value       = aws_security_group.alb.id
}

output "ecs_task_security_group_id" {
  description = "ID of the adopted ECS task security group."
  value       = aws_security_group.ecs_tasks.id
}

output "alb_arn" {
  description = "ARN of the adopted backend Application Load Balancer."
  value       = aws_lb.backend.arn
}

output "alb_dns_name" {
  description = "DNS name of the adopted backend Application Load Balancer."
  value       = aws_lb.backend.dns_name
}

output "target_group_arn" {
  description = "ARN of the adopted backend target group."
  value       = aws_lb_target_group.backend.arn
}

output "http_listener_arn" {
  description = "ARN of the adopted backend HTTP listener."
  value       = aws_lb_listener.http.arn
}

output "load_balancing_names" {
  description = "Physical names of the adopted backend load-balancing resources."
  value = {
    security_group          = aws_security_group.alb.name
    ecs_task_security_group = aws_security_group.ecs_tasks.name
    load_balancer           = aws_lb.backend.name
    target_group            = aws_lb_target_group.backend.name
  }
}

output "service_name" {
  description = "Name of the adopted production ECS service."
  value       = aws_ecs_service.backend.name
}

output "service_arn" {
  description = "ARN of the adopted production ECS service."
  value       = aws_ecs_service.backend.arn
}
