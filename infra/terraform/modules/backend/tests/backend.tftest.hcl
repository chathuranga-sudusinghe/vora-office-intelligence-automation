# Mocked plan only: tests must not create or modify AWS resources.
mock_provider "aws" {
  mock_resource "aws_lb_target_group" {
    override_during = plan
    defaults = {
      arn = "arn:aws:elasticloadbalancing:ap-south-1:543828674554:targetgroup/oiap-backend-tg/8274124395eeaccd"
    }
  }
}

override_resource {
  target          = aws_security_group.alb
  override_during = plan
  values = {
    id = "sg-08eb066f65f94a581"
  }
}

override_resource {
  target          = aws_security_group.ecs_tasks
  override_during = plan
  values = {
    id = "sg-0da689c3af4697290"
  }
}

override_resource {
  target          = aws_ecs_cluster.this
  override_during = plan
  values = {
    arn = "arn:aws:ecs:ap-south-1:543828674554:cluster/oiap-cluster"
  }
}

run "existing_repository_contract" {
  command = plan

  variables {
    repository_name              = "oiap-backend"
    log_group_name               = "/ecs/oiap-backend-task"
    cluster_name                 = "oiap-cluster"
    vpc_id                       = "vpc-0e469debc56a28e73"
    alb_security_group_name      = "oiap-alb-sg"
    ecs_task_security_group_name = "oiap-ecs-sg"
    alb_name                     = "oiap-backend-alb"
    alb_subnet_ids = [
      "subnet-0014aded41dcc73b1",
      "subnet-00f07b6c2ff0808f8",
      "subnet-032ebf5040220fcd3",
    ]
    target_group_name           = "oiap-backend-tg"
    service_name                = "oiap-backend-task-service-9yujqa33"
    service_task_definition_arn = "arn:aws:ecs:ap-south-1:543828674554:task-definition/oiap-backend-task:21"
    service_subnet_ids = [
      "subnet-00f07b6c2ff0808f8",
      "subnet-032ebf5040220fcd3",
      "subnet-0014aded41dcc73b1",
    ]
  }

  assert {
    condition     = aws_ecr_repository.this.name == "oiap-backend"
    error_message = "The existing ECR repository name must remain exact."
  }

  assert {
    condition     = aws_ecr_repository.this.image_tag_mutability == "IMMUTABLE"
    error_message = "The existing repository must retain immutable image tags."
  }

  assert {
    condition     = !aws_ecr_repository.this.force_delete
    error_message = "The adopted repository must not allow forced deletion of images."
  }

  assert {
    condition     = aws_ecr_repository.this.image_scanning_configuration[0].scan_on_push
    error_message = "The existing repository must retain scan-on-push."
  }

  assert {
    condition     = aws_ecr_repository.this.encryption_configuration[0].encryption_type == "AES256"
    error_message = "The existing repository must retain AES256 encryption."
  }

  assert {
    condition = (
      aws_cloudwatch_log_group.this.name == "/ecs/oiap-backend-task" &&
      aws_cloudwatch_log_group.this.retention_in_days == 14 &&
      aws_cloudwatch_log_group.this.log_group_class == "STANDARD" &&
      !aws_cloudwatch_log_group.this.deletion_protection_enabled &&
      aws_cloudwatch_log_group.this.kms_key_id == null
    )
    error_message = "The existing log group name, retention, class, deletion protection, and lack of KMS encryption must remain exact."
  }

  assert {
    condition = (
      aws_ecs_cluster.this.name == "oiap-cluster" &&
      length(aws_ecs_cluster.this.setting) == 1 &&
      alltrue([
        for setting in aws_ecs_cluster.this.setting : setting.name == "containerInsights" && setting.value == "disabled"
      ]) &&
      length(aws_ecs_cluster.this.service_connect_defaults) == 0 &&
      length(aws_ecs_cluster.this.configuration) == 1 &&
      length(aws_ecs_cluster.this.configuration[0].execute_command_configuration) == 1 &&
      aws_ecs_cluster.this.configuration[0].execute_command_configuration[0].logging == "DEFAULT" &&
      aws_ecs_cluster.this.configuration[0].execute_command_configuration[0].kms_key_id == null &&
      length(aws_ecs_cluster.this.configuration[0].execute_command_configuration[0].log_configuration) == 0
    )
    error_message = "The ECS cluster must retain disabled Container Insights, default ECS Exec logging without KMS or log destinations, and no Service Connect defaults."
  }

  assert {
    condition = (
      aws_ecs_cluster_capacity_providers.this.capacity_providers == toset(["FARGATE", "FARGATE_SPOT"]) &&
      length(aws_ecs_cluster_capacity_providers.this.default_capacity_provider_strategy) == 0
    )
    error_message = "The cluster must retain both Fargate capacity providers and no default capacity provider strategy."
  }

  assert {
    condition = (
      aws_security_group.alb.name == "oiap-alb-sg" &&
      aws_security_group.alb.description == "Security group for OIAP Application Load Balancer" &&
      aws_security_group.alb.vpc_id == "vpc-0e469debc56a28e73" &&
      !aws_security_group.alb.revoke_rules_on_delete &&
      aws_vpc_security_group_ingress_rule.alb_http.ip_protocol == "tcp" &&
      aws_vpc_security_group_ingress_rule.alb_http.from_port == 80 &&
      aws_vpc_security_group_ingress_rule.alb_http.to_port == 80 &&
      aws_vpc_security_group_ingress_rule.alb_http.cidr_ipv4 == "0.0.0.0/0" &&
      aws_vpc_security_group_egress_rule.alb_all.ip_protocol == "-1" &&
      aws_vpc_security_group_egress_rule.alb_all.cidr_ipv4 == "0.0.0.0/0"
    )
    error_message = "The ALB security group and its standalone ingress/egress rules must remain exact."
  }
  assert {
    condition = (
      aws_security_group.ecs_tasks.name == "oiap-ecs-sg" &&
      aws_security_group.ecs_tasks.description == "Security group for OIAP ECS backend tasks" &&
      aws_security_group.ecs_tasks.vpc_id == "vpc-0e469debc56a28e73" &&
      !aws_security_group.ecs_tasks.revoke_rules_on_delete &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.security_group_id == aws_security_group.ecs_tasks.id &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.referenced_security_group_id == aws_security_group.alb.id &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.ip_protocol == "tcp" &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.from_port == 8000 &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.to_port == 8000 &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.cidr_ipv4 == null &&
      aws_vpc_security_group_ingress_rule.ecs_tasks_from_alb.cidr_ipv6 == null &&
      aws_vpc_security_group_egress_rule.ecs_tasks_all.security_group_id == aws_security_group.ecs_tasks.id &&
      aws_vpc_security_group_egress_rule.ecs_tasks_all.ip_protocol == "-1" &&
      aws_vpc_security_group_egress_rule.ecs_tasks_all.cidr_ipv4 == "0.0.0.0/0"
    )
    error_message = "The ECS task security group must allow only TCP:8000 from the ALB security group and retain all IPv4 egress."
  }


  assert {
    condition = (
      aws_lb.backend.name == "oiap-backend-alb" &&
      !aws_lb.backend.internal &&
      aws_lb.backend.load_balancer_type == "application" &&
      length(aws_lb.backend.security_groups) == 1 &&
      aws_lb.backend.subnets == toset([
        "subnet-0014aded41dcc73b1",
        "subnet-00f07b6c2ff0808f8",
        "subnet-032ebf5040220fcd3",
      ]) &&
      aws_lb.backend.ip_address_type == "ipv4"
    )
    error_message = "The internet-facing application ALB must retain its security group, subnets, and IPv4 address type."
  }

  assert {
    condition = (
      aws_lb_target_group.backend.name == "oiap-backend-tg" &&
      aws_lb_target_group.backend.protocol == "HTTP" &&
      aws_lb_target_group.backend.port == 8000 &&
      aws_lb_target_group.backend.target_type == "ip" &&
      aws_lb_target_group.backend.vpc_id == "vpc-0e469debc56a28e73" &&
      aws_lb_target_group.backend.protocol_version == "HTTP1" &&
      !aws_lb_target_group.backend.lambda_multi_value_headers_enabled &&
      !aws_lb_target_group.backend.proxy_protocol_v2 &&
      length(aws_lb_target_group.backend.health_check) == 1 &&
      aws_lb_target_group.backend.health_check[0].enabled &&
      aws_lb_target_group.backend.health_check[0].protocol == "HTTP" &&
      aws_lb_target_group.backend.health_check[0].port == "traffic-port" &&
      aws_lb_target_group.backend.health_check[0].path == "/api/v1/health" &&
      aws_lb_target_group.backend.health_check[0].interval == 30 &&
      aws_lb_target_group.backend.health_check[0].timeout == 5 &&
      aws_lb_target_group.backend.health_check[0].healthy_threshold == 5 &&
      aws_lb_target_group.backend.health_check[0].unhealthy_threshold == 2 &&
      aws_lb_target_group.backend.health_check[0].matcher == "200" &&
      length(aws_lb_target_group.backend.stickiness) == 1 &&
      !aws_lb_target_group.backend.stickiness[0].enabled &&
      aws_lb_target_group.backend.stickiness[0].type == "lb_cookie" &&
      aws_lb_target_group.backend.stickiness[0].cookie_duration == 86400
    )
    error_message = "The backend target group, health check, protocol version, target type, and disabled stickiness must remain exact."
  }

  assert {
    condition = (
      aws_lb_listener.http.port == 80 &&
      aws_lb_listener.http.protocol == "HTTP" &&
      aws_lb_listener.http.certificate_arn == null &&
      length(aws_lb_listener.http.default_action) == 1 &&
      aws_lb_listener.http.default_action[0].type == "forward" &&
      aws_lb_listener.http.default_action[0].target_group_arn == aws_lb_target_group.backend.arn &&
      length(aws_lb_listener.http.default_action[0].forward) == 1 &&
      length(aws_lb_listener.http.default_action[0].forward[0].target_group) == 1 &&
      one(aws_lb_listener.http.default_action[0].forward[0].target_group).arn == aws_lb_listener.http.default_action[0].target_group_arn &&
      length(aws_lb_listener.http.default_action[0].forward[0].stickiness) == 1 &&
      !aws_lb_listener.http.default_action[0].forward[0].stickiness[0].enabled &&
      aws_lb_listener.http.default_action[0].forward[0].stickiness[0].duration == 3600 &&
      length(aws_lb_listener.http.default_action[0].redirect) == 0
    )
    error_message = "The listener must remain HTTP on port 80 with one forward action, disabled stickiness, and no TLS or redirect."
  }
  assert {
    condition = (
      aws_ecs_service.backend.name == "oiap-backend-task-service-9yujqa33" &&
      aws_ecs_service.backend.cluster == aws_ecs_cluster.this.arn &&
      aws_ecs_service.backend.task_definition == "arn:aws:ecs:ap-south-1:543828674554:task-definition/oiap-backend-task:21" &&
      aws_ecs_service.backend.desired_count == 1 &&
      aws_ecs_service.backend.launch_type == "FARGATE" &&
      aws_ecs_service.backend.platform_version == "1.4.0" &&
      aws_ecs_service.backend.scheduling_strategy == "REPLICA" &&
      aws_ecs_service.backend.availability_zone_rebalancing == "ENABLED" &&
      aws_ecs_service.backend.deployment_minimum_healthy_percent == 100 &&
      aws_ecs_service.backend.deployment_maximum_percent == 200 &&
      aws_ecs_service.backend.health_check_grace_period_seconds == 60 &&
      !aws_ecs_service.backend.enable_execute_command &&
      aws_ecs_service.backend.enable_ecs_managed_tags &&
      aws_ecs_service.backend.propagate_tags == "NONE" &&
      !aws_ecs_service.backend.force_delete &&
      !aws_ecs_service.backend.force_new_deployment &&
      length(aws_ecs_service.backend.deployment_circuit_breaker) == 1 &&
      aws_ecs_service.backend.deployment_circuit_breaker[0].enable &&
      aws_ecs_service.backend.deployment_circuit_breaker[0].rollback &&
      length(aws_ecs_service.backend.deployment_configuration) == 1 &&
      aws_ecs_service.backend.deployment_configuration[0].strategy == "ROLLING" &&
      aws_ecs_service.backend.deployment_configuration[0].bake_time_in_minutes == "0" &&
      length(aws_ecs_service.backend.deployment_controller) == 1 &&
      aws_ecs_service.backend.deployment_controller[0].type == "ECS" &&
      length(aws_ecs_service.backend.network_configuration) == 1 &&
      aws_ecs_service.backend.network_configuration[0].subnets == toset([
        "subnet-00f07b6c2ff0808f8",
        "subnet-032ebf5040220fcd3",
        "subnet-0014aded41dcc73b1",
      ]) &&
      aws_ecs_service.backend.network_configuration[0].security_groups == toset([aws_security_group.ecs_tasks.id]) &&
      aws_ecs_service.backend.network_configuration[0].assign_public_ip &&
      length(aws_ecs_service.backend.load_balancer) == 1 &&
      one(aws_ecs_service.backend.load_balancer).target_group_arn == aws_lb_target_group.backend.arn &&
      one(aws_ecs_service.backend.load_balancer).container_name == "Main" &&
      one(aws_ecs_service.backend.load_balancer).container_port == 8000 &&
      length(aws_ecs_service.backend.capacity_provider_strategy) == 0 &&
      length(aws_ecs_service.backend.service_connect_configuration) == 0
    )
    error_message = "The ECS service must preserve its Fargate deployment, networking, load balancer, desired count, and operational settings."
  }

}
