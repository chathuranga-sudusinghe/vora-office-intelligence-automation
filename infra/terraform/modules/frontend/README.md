# CloudFront / S3 frontend boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** Existing asset bucket configuration, CloudFront distribution/origins/behaviors, and verified origin-access configuration.
- **Proposed inputs:** Existing bucket name and distribution ID; verified S3 access settings; approved future alias `oiap.vora-technologies.com` and a verified `us-east-1` viewer certificate ARN; existing ALB origin.
- **Proposed outputs:** Bucket name, distribution ID/domain and CloudFront hosted-zone ID for DNS aliases.
- **Provider wiring:** Primary AWS provider; accept the viewer certificate ARN from the us-east-1 ACM module.
- **Adoption constraints:** Retain oiap-frontend-543828674554 and E34DYZI9KL86U2. Preserve `/api/*` routing to ALB and `d2d2u4ttuwfwlz.cloudfront.net`. The approved future OIAP hostname integrates with this existing distribution; it does not require a new distribution or bucket. The company website at `vora-technologies.com` and `www.vora-technologies.com` uses a separate existing CloudFront distribution `EBAUYQN22BW07`, whose exact hostname has not been supplied. Preserve that website's DNS targets, certificates and service during migration; never substitute the OIAP distribution. Do not create/import resources or add aliases in this phase. CD owns uploaded objects and invalidations; do not manage build files with aws_s3_object or set force_destroy.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
