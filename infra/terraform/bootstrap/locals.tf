locals {
  account_id = "543828674554"
  region     = "ap-south-1"

  # Existing shared storage owned by vora-platform-infrastructure.
  state_bucket_name = "vora-terraform-state-${local.account_id}"
  state_bucket_arn  = "arn:aws:s3:::${local.state_bucket_name}"

  production_key              = "vora-oiap/production/terraform.tfstate"
  production_workspace_prefix = "vora-oiap/production/workspaces"
  bootstrap_key               = "vora-oiap/bootstrap/terraform.tfstate"
  bootstrap_workspace_prefix  = "vora-oiap/bootstrap/workspaces"

  terraform_role_name = "vora-oiap-terraform-production-role"
  github_environment  = "terraform-production"
  github_oidc_subject = "repo:chathuranga-sudusinghe@231587889/vora-office-intelligence-automation@1323163268:environment:${local.github_environment}"

  # Existing account-level provider owned by shared platform infrastructure.
  github_oidc_arn = "arn:aws:iam::${local.account_id}:oidc-provider/token.actions.githubusercontent.com"

  common_tags = {
    project     = "vora-oiap"
    environment = "production"
    managed_by  = "terraform"
  }
}
