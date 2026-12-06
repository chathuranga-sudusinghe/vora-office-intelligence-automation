# AI agent governance adoption record

This is the Owner-approved adoption record for the AI Agent Governance Framework in OIAP, kept
under [project adoption §5][adoption]. The operational rules are in [AGENTS.md](../../AGENTS.md).

## Pin and approval

| Item | Value |
|---|---|
| Framework | AI Agent Governance Framework `v3.0.1` |
| Commit | `ff14ec65e23bdb44577a995c3c21a4aef453d753` (tag and commit verified 2026-12-06) |
| Prior pin | None; this is the first adoption |
| Project revision | Base `dev` at `b3250b1`; adoption delivered by issue #94 |
| Date | 2026-12-06 |
| Approval evidence | Owner acceptance recorded in `AGENTS.md`; Owner approval of the issue #94 changes and review findings |
| Status | Accepted by the Owner; enforcement verification pending (see Tools and enabled paths) |

## Project profile and risk

- FastAPI backend, React/TypeScript frontend, PostgreSQL with pgvector, deployed on AWS.
- Security-sensitive areas: authentication, sessions, CSRF, RBAC, tenant isolation, audit
  logging and secrets.
- Data: synthetic only, under the [synthetic data policy](../synthetic-data-policy.md). Real data,
  trained project models and model evaluation runs are Owner-only.
- Planned integrations (Entra ID, Microsoft Graph) are Target design in the
  [enterprise restructuring plan](../implementation/enterprise-restructuring-plan.md).

## Risk profile

Selected profiles (tool guidance, Risk profiles): **Standard engineering** and **Production**,
because deployment paths to AWS exist. **Sensitive data** applies from the real-content gate (RC)
in the restructuring plan; until then only synthetic data is used. Mandatory safeguards apply
under every profile.

## Approved adaptations

| Adaptation | Where | Reason |
|---|---|---|
| Review-handling comparison table with round-specific approval | `AGENTS.md`, Work and review item 4 | Applies [core §9][core] to Owner-handed reviews |
| Root `tmp/` with ignore, path and deletion checks; drafts in chat | `AGENTS.md`, Repository and checks | Applies [core §7.1][core] |
| Database tests run automatically in CI on relevant PRs; agent-run database tests outside CI need per-run approval | `AGENTS.md`; plan D-18 | Disposable synthetic CI databases |
| `Closes #n` in PRs to `dev` that complete an issue; `Refs #n` otherwise | `AGENTS.md`, Repository and checks | Automatic closure verified on `dev` (see Tools and enabled paths) |

Clause map: pending, tracked in issue #95.

## Tools and enabled paths

| Path | Status | Evidence or reason |
|---|---|---|
| Codex Desktop (coding and independent review) | Pending | Version, fresh-session instruction discovery, instruction budget, sandbox and connector coverage not yet recorded |
| Claude Code, desktop app (coding and independent review) | Pending | Version, fresh-session instruction discovery, instruction budget, sandbox and connector coverage not yet recorded |
| Automatic issue closure on merge to `dev` | Verified for PRs to `dev` | Default branch `dev`; issues #88, #90 and #92 closed by PRs #89, #91 and #93 at merge (2026-12-06) |
| GitHub branch protection and required reviews | Pending | Settings not inspected |
| Agent issue writes, Git state changes, tags and releases | Excluded | Owner-only under `AGENTS.md` Tier 3 |
| Agent delegation to subagents | Pending | Receiving agents' instruction chains and permission boundaries not verified |

While a path is pending, agents use it only for the approved task under Owner supervision, and an
operation that depends on an unverified safeguard stops (`AGENTS.md`). Per-path verification is
tracked in issue #95. By Owner decision, the references for this adoption (core §8.5) are
added to `docs/references.md` in issue #95; IN-01 records the pin.

## Independent review

| Review | Snapshot | Findings | Disposition |
|---|---|---|---|
| Codex, read-only, assigned by the Owner | Branch `chore/issue-94-governance-adoption`, base `b3250b1`, uncommitted | GA01 to GA06 (4 Medium, 2 Low) | GA01, GA02, GA03, GA05 and GA06 agreed and applied; GA04 partly agreed: closure guidance updated to the verified trigger, `Closes #94` kept. Owner approved all on 2026-12-06 |
| Codex re-review, read-only | Same branch, after the GA01 to GA06 changes, uncommitted | GR01 to GR06 (4 Medium, 2 Low) | GR03 and GR04 applied; GR01 partly applied (risk profile), with the clause map moved to issue #95; GR02 and GR05 moved to issue #95; GR06 handled after the PR is opened. Owner approved on 2026-12-06 |

## Rollback and updates

- Known-good prior state: `AGENTS.md` at `2c44d6f`, before this adoption.
- Rollback is an Owner decision: revert the adoption PR, then confirm the restored state still
  meets the applicable safeguards before agents resume work.
- Update this record for a new framework release, a new or changed tool surface, a new enabled
  path, or a change to a verified control. Keep superseded entries and negative results.

[core]: https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/governance-core.md
[adoption]: https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/project-adoption.md
