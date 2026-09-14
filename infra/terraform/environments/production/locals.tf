locals {
  # Account ID is a non-secret compatibility guard, sourced from CD workflows.
  production_account_id = "543828674554"
  primary_region        = "ap-south-1"
  certificate_region    = "us-east-1"

  project     = "vora-oiap"
  environment = "production"
  name_prefix = "${local.project}-${local.environment}"

  ecs_execution_role_name = "vora-oiap-ecs-execution-production-role"

  # Existing secret ARNs from the live oiap-backend-task:20 configuration.
  # These references do not read or manage secret values or secret resources.
  openai_api_key_secret_arn  = "arn:aws:secretsmanager:ap-south-1:543828674554:secret:oiap/openai-api-key-bQapSf"
  rds_credentials_secret_arn = "arn:aws:secretsmanager:ap-south-1:543828674554:secret:rds!db-9109fc5a-c415-40de-a38a-f886e14c64b8-7pCosV"

  common_tags = {
    project     = local.project
    environment = local.environment
    managed_by  = "terraform"
  }
}
