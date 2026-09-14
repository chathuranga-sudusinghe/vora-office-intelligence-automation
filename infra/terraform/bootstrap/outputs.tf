output "state_bucket_name" {
  description = "Name of the externally managed shared Vora state bucket."
  value       = local.state_bucket_name
}

output "terraform_production_role_arn" {
  description = "Dedicated OIAP role restricted to production state and lock access."
  value       = aws_iam_role.terraform_production.arn
}

output "production_backend_configuration" {
  description = "Non-secret OIAP production backend settings."
  value = {
    bucket               = local.state_bucket_name
    key                  = local.production_key
    region               = local.region
    allowed_account_ids  = [local.account_id]
    encrypt              = true
    use_lockfile         = true
    workspace_key_prefix = local.production_workspace_prefix
  }
}

output "bootstrap_remote_state_key" {
  description = "Project-specific state key for this OIAP bootstrap root; the production role cannot access it."
  value       = local.bootstrap_key
}
