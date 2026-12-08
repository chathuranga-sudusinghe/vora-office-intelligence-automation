# OIAP records in the shared Route53 zone

The zone belongs to `vora-technologies/vora-platform-infrastructure`.
`data.aws_route53_zone.shared` reads the existing public zone by
`Z1007792W7LBWTJZI5W3`; no hosted-zone resource or import exists here.

Owns only `aws_route53_record.validation` (one ACM-generated OIAP CNAME) and
`aws_route53_record.frontend["A"]` / `["AAAA"]` (OIAP CloudFront aliases).
AAAA is conditional on the distribution's IPv6 configuration, currently enabled.
Alias targets come from CloudFront outputs, including its hosted-zone ID; they
must not use the shared parent-zone ID as the target-zone ID.

All records use `prevent_destroy` and `allow_overwrite=false`; alias target health
is false as required for CloudFront. Validation uses TTL 60. The validation record
is independent of the aliases, avoiding a certificate/CloudFront dependency cycle.
Keep it for ACM renewal. Existing-record conflicts require ownership review and
explicit adoption rather than overwriting. Root, www, NS, SOA, delegation, DNSSEC,
and portfolio website validation records are outside OIAP ownership.

See [custom-domain runbook](../../environments/production/CUSTOM_DOMAIN.md).
