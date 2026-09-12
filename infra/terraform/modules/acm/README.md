# ACM certificates boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** ACM certificate configuration and validation completion, including approved future OIAP TLS for `oiap.vora-technologies.com`; DNS records belong to DNS.
- **Proposed inputs:** Verified certificate ARN, domain/SANs, existing validation method, and DNS validation-record FQDNs.
- **Proposed outputs:** Validated certificate ARN.
- **Provider wiring:** Pass aws.us_east_1 as the default aws provider for CloudFront viewer certificates; use a separate primary-provider instance for regional ALB certificates.
- **Adoption constraints:** Do not request, replace, or import certificates in this phase. OIAP viewer TLS for `oiap.vora-technologies.com` is approved for future integration in `us-east-1`, but certificate existence/ARN must be checked to avoid duplication. The Hostinger export includes existing ACM validation CNAMEs; preserve their exact values and existing company-website validation/renewal behavior during migration. Existing certificate ARNs/SANs remain to be inventoried. The current OIAP CloudFront hostname does not itself establish a custom ACM certificate.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
