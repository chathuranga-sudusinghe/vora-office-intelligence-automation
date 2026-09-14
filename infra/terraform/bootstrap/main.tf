# This root manages only the OIAP Terraform identity and state permissions.
# The shared state bucket and GitHub OIDC provider are external references.
resource "aws_iam_role" "terraform_production" {
  name                 = local.terraform_role_name
  description          = "OIAP production Terraform identity; state access only until ownership review"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = local.github_oidc_arn }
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

# State access only: no infrastructure execution or bucket administration.
resource "aws_iam_role_policy" "production_state" {
  name = "vora-oiap-production-state"
  role = aws_iam_role.terraform_production.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListOnlyOIAPProductionPrefix"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = local.state_bucket_arn
        Condition = {
          StringLike = { "s3:prefix" = ["vora-oiap/production/*"] }
        }
      },
      {
        Sid      = "ReadWriteProductionState"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${local.state_bucket_arn}/${local.production_key}"
      },
      {
        Sid      = "ManageProductionLock"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = "${local.state_bucket_arn}/${local.production_key}.tflock"
      },
    ]
  })
}
