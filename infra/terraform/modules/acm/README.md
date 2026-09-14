# ACM certificates boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** ACM certificate configuration and validation completion, including approved future OIAP TLS for `oiap.vora-technologies.com`; DNS records belong to DNS.
- **Proposed inputs:** Verified certificate ARN, domain/SANs, existing validation method, and DNS validation-record FQDNs.
- **Proposed outputs:** Validated certificate ARN.
- **Provider wiring:** Pass aws.us_east_1 as the default aws provider for CloudFront viewer certificates; use a separate primary-provider instance for regional ALB certificates.
- **Adoption constraints:** Do not request, replace, or import certificates in this phase. OIAP viewer TLS for `oiap.vora-technologies.com` is approved for future integration in `us-east-1`, but certificate existence/ARN must be checked to avoid duplication. The Hostinger export includes existing ACM validation CNAMEs; preserve their exact values and existing company-website validation/renewal behavior during migration. The existing company website certificate is `arn:aws:acm:us-east-1:543828674554:certificate/e6a21602-8365-4099-ab84-152c0e5de0e7`, covering `vora-technologies.com` and `www.vora-technologies.com`; it is ISSUED, DNS validated, renewable, and used by `EBAUYQN22BW07`. Do not modify or import it in bootstrap. Exact DNS validation records and OIAP's future certificate still need review. The current OIAP CloudFront hostname does not itself establish a custom ACM certificate.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
