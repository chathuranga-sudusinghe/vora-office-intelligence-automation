resource "aws_ecs_service" "backend" {
  name                               = var.service_name
  cluster                            = aws_ecs_cluster.this.arn
  task_definition                    = var.service_task_definition_arn
  desired_count                      = 1
  launch_type                        = "FARGATE"
  platform_version                   = "1.4.0"
  scheduling_strategy                = "REPLICA"
  availability_zone_rebalancing      = "ENABLED"
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  health_check_grace_period_seconds  = 60
  enable_execute_command             = false
  enable_ecs_managed_tags            = true
  propagate_tags                     = "NONE"
  force_delete                       = false
  force_new_deployment               = false

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  deployment_configuration {
    strategy             = "ROLLING"
    bake_time_in_minutes = 0
  }

  deployment_controller {
    type = "ECS"
  }

  network_configuration {
    subnets          = var.service_subnet_ids
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "Main"
    container_port   = 8000
  }

  lifecycle {
    prevent_destroy = true

    # Application CD registers and deploys task-definition revisions. Terraform
    # owns every other service setting and must not roll a CD release backward.
    ignore_changes = [task_definition]
  }
}
