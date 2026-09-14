# Active partial S3 backend declaration for OIAP-specific bootstrap state.
# Supply the separately reviewed backend configuration during initialization;
# the shared S3 bucket must already exist and remains platform-owned.
terraform {
  backend "s3" {}
}
