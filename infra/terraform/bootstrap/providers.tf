# Bootstrap is run by a separately approved operator identity, not application CD
# and not the limited state-access role being created here.
provider "aws" {
  region              = local.region
  allowed_account_ids = [local.account_id]

  default_tags {
    tags = local.common_tags
  }
}
