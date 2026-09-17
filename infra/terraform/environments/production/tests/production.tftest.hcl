# Mocked plan only: tests must not create or modify AWS resources.
mock_provider "aws" {
  source          = "./tests/mocks"
  override_during = plan
}
mock_provider "aws" {
  alias           = "us_east_1"
  source          = "./tests/mocks"
  override_during = plan
}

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

run "backend_deploy_role_safety" {
  command = plan

  assert {
    condition = (
      aws_iam_role.backend_deploy.name == "vora-oiap-deploy-production-role" &&
      aws_iam_role.backend_deploy.max_session_duration == 3600
    )
    error_message = "The backend deployment role name and session duration must remain exact."
  }

  assert {
    condition = jsondecode(aws_iam_role.backend_deploy.assume_role_policy) == {
      Version = "2012-10-17"
      Statement = [{
        Effect = "Allow"
        Action = "sts:AssumeRoleWithWebIdentity"
        Principal = {
          Federated = "arn:aws:iam::543828674554:oidc-provider/token.actions.githubusercontent.com"
        }
        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
            "token.actions.githubusercontent.com:sub" = "repo:vora-technologies@325160595/vora-oiap-office-intelligence-automation@1323163268:environment:production"
          }
        }
      }]
    }
    error_message = "Backend deployment OIDC trust must remain restricted to the OIAP repository and production environment."
  }

  assert {
    condition = jsondecode(aws_iam_role_policy.backend_deploy.policy) == {
      Version = "2012-10-17"
      Statement = [
        {
          Sid      = "AuthenticateToECR"
          Effect   = "Allow"
          Action   = ["ecr:GetAuthorizationToken"]
          Resource = "*"
        },
        {
          Sid    = "PushOIAPBackendImage"
          Effect = "Allow"
          Action = [
            "ecr:BatchCheckLayerAvailability",
            "ecr:BatchGetImage",
            "ecr:CompleteLayerUpload",
            "ecr:DescribeImages",
            "ecr:InitiateLayerUpload",
            "ecr:PutImage",
            "ecr:UploadLayerPart",
          ]
          Resource = "arn:aws:ecr:ap-south-1:543828674554:repository/oiap-backend"
        },
        {
          Sid      = "DescribeOIAPBackendService"
          Effect   = "Allow"
          Action   = ["ecs:DescribeServices"]
          Resource = "arn:aws:ecs:ap-south-1:543828674554:service/oiap-cluster/oiap-backend-task-service-9yujqa33"
        },
        {
          Sid    = "ReadAndRegisterTaskDefinition"
          Effect = "Allow"
          Action = [
            "ecs:DescribeTaskDefinition",
            "ecs:RegisterTaskDefinition",
          ]
          Resource = "*"
        },
        {
          Sid      = "DeployOIAPBackendService"
          Effect   = "Allow"
          Action   = ["ecs:UpdateService"]
          Resource = "arn:aws:ecs:ap-south-1:543828674554:service/oiap-cluster/oiap-backend-task-service-9yujqa33"
        },
        {
          Sid      = "PassOIAPExecutionRoleToECSTasks"
          Effect   = "Allow"
          Action   = ["iam:PassRole"]
          Resource = "arn:aws:iam::543828674554:role/vora-oiap-ecs-execution-production-role"
          Condition = {
            StringEquals = {
              "iam:PassedToService" = "ecs-tasks.amazonaws.com"
            }
          }
        },
      ]
    }
    error_message = "Backend deployment permissions must remain limited to the exact ECR, ECS, and execution-role workflow targets."
  }
}

run "frontend_deploy_role_safety" {
  command = plan

  assert {
    condition = (
      aws_iam_role.frontend_deploy.name == "vora-oiap-frontend-deploy-production-role" &&
      aws_iam_role.frontend_deploy.max_session_duration == 3600
    )
    error_message = "The frontend deployment role name and session duration must remain exact."
  }

  assert {
    condition = jsondecode(aws_iam_role.frontend_deploy.assume_role_policy) == {
      Version = "2012-10-17"
      Statement = [{
        Effect = "Allow"
        Action = "sts:AssumeRoleWithWebIdentity"
        Principal = {
          Federated = "arn:aws:iam::543828674554:oidc-provider/token.actions.githubusercontent.com"
        }
        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
            "token.actions.githubusercontent.com:sub" = "repo:vora-technologies@325160595/vora-oiap-office-intelligence-automation@1323163268:environment:production"
          }
        }
      }]
    }
    error_message = "Frontend deployment OIDC trust must remain restricted to the OIAP repository and production environment."
  }

  assert {
    condition = jsondecode(aws_iam_role_policy.frontend_deploy.policy) == {
      Version = "2012-10-17"
      Statement = [
        {
          Sid      = "ListFrontendBucket"
          Effect   = "Allow"
          Action   = ["s3:ListBucket"]
          Resource = "arn:aws:s3:::oiap-frontend-543828674554"
        },
        {
          Sid    = "SyncFrontendObjects"
          Effect = "Allow"
          Action = [
            "s3:DeleteObject",
            "s3:PutObject",
          ]
          Resource = "arn:aws:s3:::oiap-frontend-543828674554/*"
        },
        {
          Sid      = "InvalidateFrontendDistribution"
          Effect   = "Allow"
          Action   = ["cloudfront:CreateInvalidation"]
          Resource = "arn:aws:cloudfront::543828674554:distribution/E34DYZI9KL86U2"
        },
      ]
    }
    error_message = "Frontend deployment permissions must remain limited to exact S3 sync and CloudFront invalidation targets."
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

# Terraform requires a resource override for declarative imports under mocks.
override_resource {
  target = module.frontend.aws_cloudfront_distribution.this
  values = {
    id             = "E34DYZI9KL86U2"
    domain_name    = "d2d2u4ttuwfwlz.cloudfront.net"
    hosted_zone_id = "Z2FDTNDATAQYW2"
  }
}
