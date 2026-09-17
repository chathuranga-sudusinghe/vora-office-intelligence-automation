terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "hosted_zone_id" {
  type = string
}
variable "domain_name" {
  type = string
}
variable "domain_validation_options" {
  type = set(object({
    domain_name           = string
    resource_record_name  = string
    resource_record_type  = string
    resource_record_value = string
  }))
}
variable "distribution_domain_name" {
  type = string
}
variable "distribution_hosted_zone_id" {
  type = string
}
variable "ipv6_enabled" {
  type = bool
}

# The zone belongs to vora-platform-infrastructure; OIAP never manages it.
data "aws_route53_zone" "shared" {
  zone_id      = var.hosted_zone_id
  private_zone = false
  lifecycle {
    postcondition {
      condition     = trimsuffix(self.name, ".") == "vora-technologies.com" && !self.private_zone
      error_message = "OIAP must use the existing public vora-technologies.com zone."
    }
  }
}

# One exact certificate name gives one validation record, even on the first plan.
resource "aws_route53_record" "validation" {
  zone_id         = data.aws_route53_zone.shared.zone_id
  name            = one(var.domain_validation_options).resource_record_name
  type            = one(var.domain_validation_options).resource_record_type
  records         = [one(var.domain_validation_options).resource_record_value]
  ttl             = 60
  allow_overwrite = false

  lifecycle {
    prevent_destroy = true
    precondition {
      condition     = one(var.domain_validation_options).domain_name == var.domain_name
      error_message = "Only the OIAP certificate validation record may be managed."
    }
  }
}

resource "aws_route53_record" "frontend" {
  for_each        = toset(var.ipv6_enabled ? ["A", "AAAA"] : ["A"])
  zone_id         = data.aws_route53_zone.shared.zone_id
  name            = var.domain_name
  type            = each.key
  allow_overwrite = false

  alias {
    name                   = var.distribution_domain_name
    zone_id                = var.distribution_hosted_zone_id
    evaluate_target_health = false
  }

  lifecycle {
    prevent_destroy = true
  }
}

output "validation_record_fqdns" {
  value = [aws_route53_record.validation.fqdn]
}
