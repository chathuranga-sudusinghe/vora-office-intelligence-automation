# Mocked plan only: no AWS credentials or AWS writes.
mock_provider "aws" {
  source          = "./tests/mocks"
  override_during = plan
}
mock_provider "aws" {
  alias           = "us_east_1"
  source          = "./tests/mocks"
  override_during = plan
}

run "custom_domain_dependency_wiring" {
  command = plan

  assert {
    condition     = output.frontend_url == "https://oiap.vora-technologies.com" && output.frontend_certificate_arn == "arn:aws:acm:us-east-1:543828674554:certificate/11111111-1111-1111-1111-111111111111"
    error_message = "Production must expose the exact OIAP URL and validated us-east-1 certificate."
  }
  assert {
    condition     = module.frontend.domain_name == "d2d2u4ttuwfwlz.cloudfront.net" && module.frontend.ipv6_enabled
    error_message = "Keep the existing CloudFront hostname and IPv6."
  }
}

# Terraform requires a resource override for declarative imports under mocks.
override_resource {
  target = module.frontend.aws_cloudfront_distribution.this
  values = {
    id             = "E34DYZI9KL86U2"
    domain_name    = "d2d2u4ttuwfwlz.cloudfront.net"
    hosted_zone_id = "Z2FDTNDATAQYW2"
  }
}
