locals {
  # Account ID is a non-secret compatibility guard, sourced from CD workflows.
  production_account_id = "543828674554"
  primary_region        = "ap-south-1"
  certificate_region    = "us-east-1"

  project     = "vora-oiap"
  environment = "production"
  name_prefix = "${local.project}-${local.environment}"

  common_tags = {
    project     = local.project
    environment = local.environment
    managed_by  = "terraform"
  }
}
