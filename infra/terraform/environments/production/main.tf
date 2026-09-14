resource "aws_iam_role" "ecs_execution" {
  name        = local.ecs_execution_role_name
  description = "OIAP production ECS task execution role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = "sts:AssumeRole"
      Principal = {
        Service = "ecs-tasks.amazonaws.com"
      }
    }]
  })

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_iam_role_policy_attachment" "ecs_task_execution" {
  role       = aws_iam_role.ecs_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "ecs_execution_secrets" {
  name = "vora-oiap-ecs-execution-production-secrets"
  role = aws_iam_role.ecs_execution.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "ReadOIAPRuntimeSecrets"
      Effect = "Allow"
      Action = ["secretsmanager:GetSecretValue"]
      Resource = [
        local.openai_api_key_secret_arn,
        local.rds_credentials_secret_arn,
      ]
    }]
  })
}

module "backend" {
  source = "../../modules/backend"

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

  providers = {
    aws = aws
  }
}
