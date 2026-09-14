# DNS / Route 53 boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** Approved future Route 53 authority for `vora-technologies.com`, company-website and application records, and ACM DNS validation records. Hostinger retains domain registration only after cutover; it is still authoritative today.
- **Proposed inputs:** Full Hostinger zone export with exact root/`www` website targets and ACM validation CNAMEs; verified existing zone ID or a separately approved new-zone decision; certificate validation options; distinct company-website and OIAP CloudFront targets.
- **Proposed outputs:** Zone ID and validation-record FQDNs.
- **Provider wiring:** Primary AWS provider (Route 53 is global).
- **Adoption constraints:** Do not create a zone, import records, or change nameservers in this phase. Check for an existing zone to avoid duplicates. Preserve `vora-technologies.com` and `www.vora-technologies.com` on the existing company website distribution, `EBAUYQN22BW07`, whose hostname still needs inventory; never redirect them to OIAP. Retain exported ACM validation CNAMEs and verify all exported records before a separately approved delegation change. Coordinate shared company-zone ownership, DNSSEC/delegation, propagation monitoring and rollback. Future `oiap.vora-technologies.com` targets the existing OIAP distribution. ACM must not also own the same DNS records.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
