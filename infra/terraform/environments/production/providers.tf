# Credentials come from the standard AWS credential chain (SSO or a separately
# approved assumed role). No deployment role is implicitly reused for Terraform.
provider "aws" {
  region              = local.primary_region
  allowed_account_ids = [local.production_account_id]

  default_tags {
    tags = local.common_tags
  }
}

# CloudFront viewer certificates must be in us-east-1. Regional origin/ALB
# certificates use the primary provider instead.
provider "aws" {
  alias               = "us_east_1"
  region              = local.certificate_region
  allowed_account_ids = [local.production_account_id]

  default_tags {
    tags = local.common_tags
  }
}
