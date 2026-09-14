resource "aws_security_group" "alb" {
  name                   = var.alb_security_group_name
  description            = "Security group for OIAP Application Load Balancer"
  vpc_id                 = var.vpc_id
  revoke_rules_on_delete = false

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_vpc_security_group_ingress_rule" "alb_http" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "0.0.0.0/0"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_vpc_security_group_egress_rule" "alb_all" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_security_group" "ecs_tasks" {
  name                   = var.ecs_task_security_group_name
  description            = "Security group for OIAP ECS backend tasks"
  vpc_id                 = var.vpc_id
  revoke_rules_on_delete = false

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_vpc_security_group_ingress_rule" "ecs_tasks_from_alb" {
  security_group_id            = aws_security_group.ecs_tasks.id
  referenced_security_group_id = aws_security_group.alb.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_vpc_security_group_egress_rule" "ecs_tasks_all" {
  security_group_id = aws_security_group.ecs_tasks.id
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_lb" "backend" {
  name               = var.alb_name
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = var.alb_subnet_ids
  ip_address_type    = "ipv4"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_lb_target_group" "backend" {
  name                               = var.target_group_name
  port                               = 8000
  protocol                           = "HTTP"
  protocol_version                   = "HTTP1"
  target_type                        = "ip"
  vpc_id                             = var.vpc_id
  lambda_multi_value_headers_enabled = false
  proxy_protocol_v2                  = false

  health_check {
    enabled             = true
    protocol            = "HTTP"
    port                = "traffic-port"
    path                = "/api/v1/health"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 5
    unhealthy_threshold = 2
    matcher             = "200"
  }

  stickiness {
    enabled         = false
    type            = "lb_cookie"
    cookie_duration = 86400
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.backend.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn

    forward {
      target_group {
        arn    = aws_lb_target_group.backend.arn
        weight = 1
      }

      stickiness {
        enabled  = false
        duration = 3600
      }
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}
