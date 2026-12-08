# Mocked plan only: terraform test must never create AWS resources here.
mock_provider "aws" {}

run "oiap_bootstrap_safety" {
  command = plan

  assert {
    condition = (
      local.state_bucket_name == "vora-terraform-state-543828674554" &&
      local.production_key == "vora-oiap/production/terraform.tfstate" &&
      local.bootstrap_key == "vora-oiap/bootstrap/terraform.tfstate"
    )
    error_message = "External bucket and OIAP state keys must remain exact."
  }

  assert {
    condition = (
      aws_iam_role.terraform_production.name == "vora-oiap-terraform-production-role" &&
      local.common_tags == {
        project     = "vora-oiap"
        environment = "production"
        managed_by  = "terraform"
      } &&
      jsondecode(aws_iam_role.terraform_production.assume_role_policy).Statement[0].Action == "sts:AssumeRoleWithWebIdentity" &&
      jsondecode(aws_iam_role.terraform_production.assume_role_policy).Statement[0].Principal.Federated == "arn:aws:iam::543828674554:oidc-provider/token.actions.githubusercontent.com" &&
      jsondecode(aws_iam_role.terraform_production.assume_role_policy).Statement[0].Condition.StringEquals == {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "repo:chathuranga-sudusinghe@231587889/vora-office-intelligence-automation@1323163268:environment:terraform-production"
      }
    )
    error_message = "OIDC trust and OIAP ownership tags must remain exact."
  }

  assert {
    condition = jsondecode(aws_iam_role_policy.production_state.policy) == {
      Version = "2012-10-17"
      Statement = [
        {
          Sid       = "ListOnlyOIAPProductionPrefix"
          Effect    = "Allow"
          Action    = ["s3:ListBucket"]
          Resource  = "arn:aws:s3:::vora-terraform-state-543828674554"
          Condition = { StringLike = { "s3:prefix" = ["vora-oiap/production/*"] } }
        },
        {
          Sid      = "ReadWriteProductionState"
          Effect   = "Allow"
          Action   = ["s3:GetObject", "s3:PutObject"]
          Resource = "arn:aws:s3:::vora-terraform-state-543828674554/vora-oiap/production/terraform.tfstate"
        },
        {
          Sid      = "ManageProductionLock"
          Effect   = "Allow"
          Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
          Resource = "arn:aws:s3:::vora-terraform-state-543828674554/vora-oiap/production/terraform.tfstate.tflock"
        },
      ]
    }
    error_message = "Role policy must grant only OIAP production state and lock access."
  }

  assert {
    condition = (
      output.state_bucket_name == "vora-terraform-state-543828674554" &&
      output.production_backend_configuration.key == "vora-oiap/production/terraform.tfstate" &&
      output.production_backend_configuration.workspace_key_prefix == "vora-oiap/production/workspaces" &&
      output.bootstrap_remote_state_key == "vora-oiap/bootstrap/terraform.tfstate"
    )
    error_message = "Backend outputs must preserve OIAP state isolation."
  }
}
