resource "aws_iam_role" "backend_deploy" {
  name                 = local.backend_deploy_role_name
  description          = "OIAP production backend application deployment role"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.github_oidc_provider_arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${local.github_repository}:environment:${local.github_environment}"
        }
      }
    }]
  })

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_iam_role_policy" "backend_deploy" {
  name = "vora-oiap-deploy-production"
  role = aws_iam_role.backend_deploy.name

  policy = jsonencode({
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
        Resource = local.backend_ecr_repository_arn
      },
      {
        Sid      = "DescribeOIAPBackendService"
        Effect   = "Allow"
        Action   = ["ecs:DescribeServices"]
        Resource = local.backend_ecs_service_arn
      },
      {
        # ECS task-definition describe/register actions do not support
        # resource-level permissions. The workflow still validates the family.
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
        Resource = local.backend_ecs_service_arn
      },
      {
        Sid      = "PassOIAPExecutionRoleToECSTasks"
        Effect   = "Allow"
        Action   = ["iam:PassRole"]
        Resource = "arn:aws:iam::${local.production_account_id}:role/${local.ecs_execution_role_name}"
        Condition = {
          StringEquals = {
            "iam:PassedToService" = "ecs-tasks.amazonaws.com"
          }
        }
      },
    ]
  })
}

resource "aws_iam_role" "frontend_deploy" {
  name                 = local.frontend_deploy_role_name
  description          = "OIAP production frontend application deployment role"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.github_oidc_provider_arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${local.github_repository}:environment:${local.github_environment}"
        }
      }
    }]
  })

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_iam_role_policy" "frontend_deploy" {
  name = "vora-oiap-frontend-deploy-production"
  role = aws_iam_role.frontend_deploy.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListFrontendBucket"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = local.frontend_bucket_arn
      },
      {
        Sid    = "SyncFrontendObjects"
        Effect = "Allow"
        Action = [
          "s3:DeleteObject",
          "s3:PutObject",
        ]
        Resource = "${local.frontend_bucket_arn}/*"
      },
      {
        Sid      = "InvalidateFrontendDistribution"
        Effect   = "Allow"
        Action   = ["cloudfront:CreateInvalidation"]
        Resource = local.frontend_distribution_arn
      },
    ]
  })
}
