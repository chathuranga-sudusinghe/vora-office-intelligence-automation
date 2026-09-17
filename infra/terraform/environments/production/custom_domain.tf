locals {
  frontend_domain_name = "oiap.vora-technologies.com"
}

module "acm" {
  source                  = "../../modules/acm"
  providers               = { aws = aws.us_east_1 }
  domain_name             = local.frontend_domain_name
  validation_record_fqdns = module.dns.validation_record_fqdns
}

module "frontend" {
  source                    = "../../modules/frontend"
  providers                 = { aws = aws }
  domain_name               = local.frontend_domain_name
  validated_certificate_arn = module.acm.validated_certificate_arn
}

module "dns" {
  source                      = "../../modules/dns"
  providers                   = { aws = aws }
  hosted_zone_id              = "Z1007792W7LBWTJZI5W3"
  domain_name                 = local.frontend_domain_name
  domain_validation_options   = module.acm.domain_validation_options
  distribution_domain_name    = module.frontend.domain_name
  distribution_hosted_zone_id = module.frontend.hosted_zone_id
  ipv6_enabled                = module.frontend.ipv6_enabled
}

# Declarative adoption: plan reads the existing distribution; only an approved
# apply records the import. Never create another distribution for this domain.
import {
  to = module.frontend.aws_cloudfront_distribution.this
  id = "E34DYZI9KL86U2"
}

output "frontend_url" {
  value = "https://${local.frontend_domain_name}"
}
output "frontend_certificate_arn" {
  value = module.acm.validated_certificate_arn
}
