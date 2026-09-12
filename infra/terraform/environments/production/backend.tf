terraform {
  # Partial configuration only. State storage must exist and be approved first.
  # For local validation, use init -backend=false (see ../../README.md).
  backend "s3" {}
}
