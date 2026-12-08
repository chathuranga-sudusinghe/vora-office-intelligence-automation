# OIAP viewer certificate

Owns `aws_acm_certificate.this` and `aws_acm_certificate_validation.this`.
Production passes `aws.us_east_1`, requests exactly `oiap.vora-technologies.com`
with RSA 2048 and DNS validation, and supplies DNS-owned validation FQDNs.
The output references the validation resource so CloudFront waits for ISSUED.
No wildcard, additional SAN, portfolio website certificate import, or regional ALB certificate.

The certificate uses `prevent_destroy` and `create_before_destroy`. Routine ACM
managed renewal preserves the ARN and requires keeping the validation CNAME.
Intentional replacement needs a separately reviewed lifecycle change; these guards
are not a replacement/rotation workflow. Removing an entire resource block also
removes its lifecycle protection.

See [custom-domain runbook](../../environments/production/CUSTOM_DOMAIN.md).
