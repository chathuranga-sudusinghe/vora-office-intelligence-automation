# Mocked plan only: tests must not create or modify AWS resources.
mock_provider "aws" {}

run "ecs_execution_role_safety" {
  command = plan

  assert {
    condition = (
      aws_iam_role.ecs_execution.name == "vora-oiap-ecs-execution-production-role" &&
      local.common_tags == {
        project     = "vora-oiap"
        environment = "production"
        managed_by  = "terraform"
      }
    )
    error_message = "The role name and OIAP production tags must remain exact."
  }

  assert {
    condition = jsondecode(aws_iam_role.ecs_execution.assume_role_policy) == {
      Version = "2012-10-17"
      Statement = [{
        Effect = "Allow"
        Action = "sts:AssumeRole"
        Principal = {
          Service = "ecs-tasks.amazonaws.com"
        }
      }]
    }
    error_message = "Only ECS tasks may assume the execution role."
  }

  assert {
    condition     = aws_iam_role_policy_attachment.ecs_task_execution.policy_arn == "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
    error_message = "The standard ECS task execution managed policy must be attached."
  }

  assert {
    condition = jsondecode(aws_iam_role_policy.ecs_execution_secrets.policy) == {
      Version = "2012-10-17"
      Statement = [{
        Sid    = "ReadOIAPRuntimeSecrets"
        Effect = "Allow"
        Action = ["secretsmanager:GetSecretValue"]
        Resource = [
          "arn:aws:secretsmanager:ap-south-1:543828674554:secret:oiap/openai-api-key-bQapSf",
          "arn:aws:secretsmanager:ap-south-1:543828674554:secret:rds!db-9109fc5a-c415-40de-a38a-f886e14c64b8-7pCosV",
        ]
      }]
    }
    error_message = "Secret access must remain limited to GetSecretValue on the two live OIAP secret ARNs."
  }
}

run "backend_adoption" {
  command = plan

  assert {
    condition     = module.backend.repository_name == "oiap-backend"
    error_message = "The production backend module must retain the existing ECR repository name."
  }

  assert {
    condition     = module.backend.log_group_name == "/ecs/oiap-backend-task"
    error_message = "The production backend module must retain the existing CloudWatch log group name."
  }

  assert {
    condition     = module.backend.cluster_name == "oiap-cluster"
    error_message = "The production backend module must retain the existing ECS cluster name."
  }

  assert {
    condition = module.backend.load_balancing_names == {
      security_group          = "oiap-alb-sg"
      ecs_task_security_group = "oiap-ecs-sg"
      load_balancer           = "oiap-backend-alb"
      target_group            = "oiap-backend-tg"
    }
    error_message = "The production backend module must retain the existing load-balancing resource names."
  }
  assert {
    condition     = module.backend.service_name == "oiap-backend-task-service-9yujqa33"
    error_message = "The production backend module must retain the existing ECS service name."
  }

}
