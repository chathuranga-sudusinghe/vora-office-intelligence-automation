mock_provider "aws" {
  mock_data "aws_route53_zone" {
    defaults = {
      zone_id      = "Z1007792W7LBWTJZI5W3"
      name         = "vora-technologies.com."
      private_zone = false
    }
  }
}
variables {
  hosted_zone_id = "Z1007792W7LBWTJZI5W3"
  domain_name    = "oiap.vora-technologies.com"
  domain_validation_options = [{
    domain_name           = "oiap.vora-technologies.com"
    resource_record_name  = "_test.oiap.vora-technologies.com."
    resource_record_type  = "CNAME"
    resource_record_value = "_test.acm-validations.aws."
  }]
  distribution_domain_name    = "d2d2u4ttuwfwlz.cloudfront.net"
  distribution_hosted_zone_id = "Z2FDTNDATAQYW2"
  ipv6_enabled                = true
}
run "dual_stack_aliases_and_validation" {
  command = plan
  assert {
    condition     = data.aws_route53_zone.shared.private_zone == false && toset(keys(aws_route53_record.frontend)) == toset(["A", "AAAA"]) && alltrue([for r in aws_route53_record.frontend : r.name == var.domain_name && r.zone_id == var.hosted_zone_id && !r.allow_overwrite && one(r.alias).name == var.distribution_domain_name && one(r.alias).zone_id == var.distribution_hosted_zone_id && !one(r.alias).evaluate_target_health])
    error_message = "Both aliases must use only the existing OIAP distribution and shared zone, without overwrite or health evaluation."
  }
  assert {
    condition     = aws_route53_record.validation.zone_id == var.hosted_zone_id && aws_route53_record.validation.name == "_test.oiap.vora-technologies.com." && aws_route53_record.validation.type == "CNAME" && aws_route53_record.validation.records == toset(["_test.acm-validations.aws."]) && aws_route53_record.validation.ttl == 60 && !aws_route53_record.validation.allow_overwrite
    error_message = "Create only the certificate-supplied validation CNAME, without taking over existing records."
  }
}
run "ipv4_only_omits_aaaa" {
  command = plan
  variables { ipv6_enabled = false }
  assert {
    condition     = toset(keys(aws_route53_record.frontend)) == toset(["A"])
    error_message = "Do not publish AAAA when IPv6 is disabled."
  }
}
run "reject_wrong_zone" {
  command = plan
  override_data {
    target = data.aws_route53_zone.shared
    values = { name = "other.example.", private_zone = false }
  }
  expect_failures = [data.aws_route53_zone.shared]
}
run "reject_unrelated_validation" {
  command = plan
  variables {
    domain_validation_options = [{
      domain_name           = "www.vora-technologies.com"
      resource_record_name  = "_test.www.vora-technologies.com."
      resource_record_type  = "CNAME"
      resource_record_value = "_test.acm-validations.aws."
    }]
  }
  expect_failures = [aws_route53_record.validation]
}
