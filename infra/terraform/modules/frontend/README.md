# OIAP CloudFront distribution

Owns only `aws_cloudfront_distribution.this`, adopting `E34DYZI9KL86U2` through
production's declarative import. Live configuration was read on 2026-09-16.
The S3 bucket, OAC `EZR17VR17QRS7`, managed cache policies, and ALB are references;
this module does not create/import their resources or manage frontend objects.

Preserves the two exact origins, default S3 behavior, `/api/*` ALB behavior,
methods, cache and origin-request policy IDs, HTTP-only ALB connection, timeouts,
compression, HTTP/2, IPv6, root object, price class, and absent custom errors,
logging, WAF, edge functions, origin groups, and geographical restrictions.
The AWS provider represents OAC-backed S3 origins without an `s3_origin_config`
block; adding an empty OAI block would introduce unnecessary origin drift.
The API's S3 read timeout of 30 is not configurable in provider 6.64.0's S3 block.

Adds the exact OIAP alias, validated ACM certificate, SNI-only TLSv1.2_2021,
and the production provider's three standard tags; preserves `Name=oiap-frontend`.
`prevent_destroy` protects the distribution. No `ignore_changes` is introduced.

See [custom-domain runbook](../../environments/production/CUSTOM_DOMAIN.md).
