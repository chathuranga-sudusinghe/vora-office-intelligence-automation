locals {
  # Account ID is a non-secret compatibility guard, sourced from CD workflows.
  production_account_id = "543828674554"
  primary_region        = "ap-south-1"
  certificate_region    = "us-east-1"

  project     = "vora-oiap"
  environment = "production"
  name_prefix = "${local.project}-${local.environment}"

  ecs_execution_role_name   = "vora-oiap-ecs-execution-production-role"
  backend_deploy_role_name  = "vora-oiap-deploy-production-role"
  frontend_deploy_role_name = "vora-oiap-frontend-deploy-production-role"

  github_environment       = "production"
  github_oidc_subject      = "repo:vora-technologies@325160595/vora-oiap-office-intelligence-automation@1323163268:environment:${local.github_environment}"
  github_oidc_provider_arn = "arn:aws:iam::${local.production_account_id}:oidc-provider/token.actions.githubusercontent.com"

  backend_ecr_repository_arn = "arn:aws:ecr:${local.primary_region}:${local.production_account_id}:repository/oiap-backend"
  backend_ecs_service_arn    = "arn:aws:ecs:${local.primary_region}:${local.production_account_id}:service/oiap-cluster/oiap-backend-task-service-9yujqa33"

  frontend_bucket_arn       = "arn:aws:s3:::oiap-frontend-543828674554"
  frontend_distribution_arn = "arn:aws:cloudfront::${local.production_account_id}:distribution/E34DYZI9KL86U2"

  # Existing secret ARNs from the inspected OIAP backend task configuration.
  # These references do not read or manage secret values or secret resources.
  openai_api_key_secret_arn  = "arn:aws:secretsmanager:ap-south-1:543828674554:secret:oiap/openai-api-key-bQapSf"
  rds_credentials_secret_arn = "arn:aws:secretsmanager:ap-south-1:543828674554:secret:rds!db-9109fc5a-c415-40de-a38a-f886e14c64b8-7pCosV"

  common_tags = {
    project     = local.project
    environment = local.environment
    managed_by  = "terraform"
  }
}
