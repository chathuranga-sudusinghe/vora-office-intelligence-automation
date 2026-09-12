# IAM boundary

Design placeholder only: no Terraform resources or active module call.

- **Future ownership:** Only explicitly assigned existing roles/policies and their attachments; no OIDC trust repair in this phase.
- **Proposed inputs:** Verified role/policy names and ARNs, complete trust/policy documents, shared ownership and dependency inventory.
- **Proposed outputs:** Execution/task-role and policy ARNs needed by other modules.
- **Provider wiring:** Primary AWS provider (IAM is global).
- **Adoption constraints:** Retain oiap-github-actions-deploy-role without editing it. A Terraform execution identity is a separate approval decision. Avoid competing ownership of inline/managed policy attachments; do not broaden permissions or import shared identities by assumption.

Input/output names and resource addresses are deliberately not declared until
live inventory and ownership are approved. Modules will declare required provider
sources and receive configured providers from the production root. They must not
configure credentials or own remote-state storage. Apply the root naming/tagging
conventions without renaming imported resources. See [foundation guide](../../README.md).
