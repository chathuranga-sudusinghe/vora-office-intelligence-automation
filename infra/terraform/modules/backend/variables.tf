variable "repository_name" {
  description = "Name of the existing ECR repository to adopt."
  type        = string
}

variable "log_group_name" {
  description = "Name of the existing backend CloudWatch log group to adopt."
  type        = string
}

variable "cluster_name" {
  description = "Name of the existing production ECS cluster to adopt."
  type        = string
}

variable "vpc_id" {
  description = "ID of the VPC containing the existing backend load-balancing stack."
  type        = string
}

variable "alb_security_group_name" {
  description = "Name of the existing ALB security group to adopt."
  type        = string
}

variable "ecs_task_security_group_name" {
  description = "Name of the existing ECS task security group to adopt."
  type        = string
}

variable "alb_name" {
  description = "Name of the existing backend Application Load Balancer to adopt."
  type        = string
}

variable "alb_subnet_ids" {
  description = "Subnet IDs currently attached to the existing backend ALB."
  type        = set(string)
}

variable "target_group_name" {
  description = "Name of the existing backend target group to adopt."
  type        = string
}

variable "service_name" {
  description = "Name of the existing production ECS service to adopt."
  type        = string
}

variable "service_task_definition_arn" {
  description = "Full task-definition ARN used only to seed ECS service adoption; application CD owns later revisions."
  type        = string
}

variable "service_subnet_ids" {
  description = "Subnet IDs currently configured on the existing ECS service."
  type        = set(string)
}
