# AI agent governance adoption record

> **History.** This record covers the first adoption, framework v3.0.1. It is replaced from the
> effective date in the [current adoption record](../adoption.md#activation-record) and is not used
> for new work after that. Where the text below names `AGENTS.md`, it means the version at commit
> `eb79bee88722b00599a4388cb74f99c49e43da66`.

This is the Owner-approved adoption record for the AI Agent Governance Framework in OIAP, kept
under [project adoption §5][adoption]. The operational rules are in
[AGENTS.md](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/blob/eb79bee88722b00599a4388cb74f99c49e43da66/AGENTS.md).

## Pin and approval

| Item | Value |
|---|---|
| Framework | AI Agent Governance Framework `v3.0.1` |
| Commit | `ff14ec65e23bdb44577a995c3c21a4aef453d753` (tag and commit verified 2026-12-06) |
| Prior pin | None; this is the first adoption |
| Project revision | Base `dev` at `b3250b1`; adoption delivered by issue #94 |
| Verification snapshot | `dev` at `9e3192e`; `AGENTS.md` 169 lines, 11,847 bytes, SHA-256 `0b65a3d8ebe109f473724b9139d935cc95fdc7aeaa4fae5bad1d69fc710599c0` (issue #95) |
| Date | 2026-12-06 |
| Approval evidence | Owner acceptance recorded in `AGENTS.md`; Owner approval of the issue #94 changes and review findings |
| Status | Accepted by the Owner; enforcement partly verified (see Tools and enabled paths) |

## Project profile and risk

- OIAP is a production-oriented AI engineering system for controlled internal knowledge
  retrieval. It uses FastAPI, React/TypeScript, and PostgreSQL with pgvector. It has
  deployment paths to AWS and prior AWS deployment evidence. Current availability is
  unverified.
- Security-sensitive areas: authentication, sessions, CSRF, RBAC, tenant isolation, audit
  logging and secrets.
- Data: synthetic only, under the [synthetic data policy](../synthetic-data-policy.md). Real data,
  trained project models and model evaluation runs are Owner-only.
- Planned integrations (Entra ID, Microsoft Graph) are Target design in the
  [enterprise restructuring plan](../implementation/enterprise-restructuring-plan.md).
- Change control: a coding agent implements approved scope, a separate AI tool performs
  read-only review, and the Owner approves, merges and releases.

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
| Database tests run automatically in CI on relevant PRs; agent-run database tests outside CI need per-run approval | `AGENTS.md`; plan D-18 | Project policy D-18, accepted by the Owner on 2026-12-06. It conflicts with [core §13][core], which bars ordinary PR events from starting §6.1 runs; these tests run migrations on disposable synthetic pgvector services. Core §11.1 keeps mandatory safeguards in force, so this is an open enforcement gap for Owner resolution |
| `Closes #n` in PRs to `dev` that complete an issue; `Refs #n` otherwise | `AGENTS.md`, Repository and checks | Automatic closure verified on `dev` (see Tools and enabled paths) |

## Clause map

Classification follows [project adoption §2][adoption]. Evidence status uses the terms in
Tools and enabled paths.

| Core section | Classification | Location in `AGENTS.md` | Evidence status |
|---|---|---|---|
| §1 Authority and principles | Common mandatory | Authority and permissions | Available in fresh sessions of both tools (question check); precedence stated correctly; complete loading pending |
| §2 Roles and AI tools | Common mandatory | Work and review, item 4; Repository and checks, tool surfaces | Owner-mediated independent review used in issue #94 (GA and GR rounds) |
| §3 Permissions | Common mandatory | Authority and permissions, Tiers 0–3 | Advisory: no tool-level deny rules or hooks; a GitHub credential is present in the agent environment |
| §4 Workflow | Common mandatory | Work and review, items 1–5 | Followed in issues #88 to #95 |
| §5 Git and GitHub | Common mandatory. §5.3: integration-branch strategy; epic branches not enabled. §5.5: applies from the first release, `v1.0.0`. §5.7: conditional and inapplicable, because no agent issue-write path is enabled | Tier 3; Repository and checks | Closure trigger verified; branch protection absent (gap) |
| §6 Execution gates and model runs | Common mandatory. §6.3: training and fitting rules inapplicable, because OIAP trains no models; held-out split, test-seal and fair-comparison rules applicable to the planned retrieval evaluation (plan §14, Hit@K, Recall@K and MRR@K on a held-out split, run by the Owner) | Tiers 2–3; OIAP boundaries (Owner-run evaluation) | Behavioral only. Test-seal policy not yet defined: gap, needed before the first Owner-run evaluation |
| §7 Files and data | Common mandatory | Repository and checks (root, `tmp/`, protected paths); OIAP boundaries (synthetic data, secrets) | `/tmp/` ignored; one write outside the root recorded as a negative result |
| §8 Evidence and engineering quality | Common mandatory | Work and review, item 3; OIAP boundaries, status terms | Reference register maintained in `docs/references.md` |
| §9 Reviews | Common mandatory | Work and review, item 4 | Applied in the GA and GR rounds of issue #94 |
| §10 Writing and communication | Common mandatory | Not yet in `AGENTS.md` | Gap: writing and no-AI-attribution rules are added in issue #97 |
| §11 Project profile | Project-specific | `AGENTS.md` (Owner, branches, layout, checks, protected paths) and this record | Recorded |
| §12 Project-type rules | General software engineering, AI agent and LLM features, production service, and Python project rules apply. See the technical applicability notes below | OIAP boundaries; Repository and checks | Python: `pyproject.toml` is the single source. Dependency lockfile pending (D-29) |
| §13 Enforcement layers | Common mandatory | Repository and checks, tool surfaces | Partly verified; repository files and host controls incomplete (see below) |

### §12 technical applicability

- The application stack and interfaces require engineering verification and maintainability
  safeguards. The retrieval assistant requires AI input, authorization, and audit safeguards.
  Cloud deployment paths and database migrations require production change control and recovery
  safeguards. Python packaging and tool configuration follow the Python project rules.
- Data science and analytics and scientific research rule sets do not apply to the current
  implementation scope. OIAP implements application retrieval and does not run analytics,
  train models, or conduct research. The planned retrieval evaluation remains subject to the
  applicable evidence and test-seal safeguards recorded under §6.3.
- Apply §12 documentation and evidence checks to project-facing material: use §8.1 status
  terms, verify references, and substantiate results. Supporting controls are governed by
  actual system risk, with permission, evidence, and confidentiality safeguards in force.

Core §5.4 commit rules (Conventional Commits with the issue number, explicit staging paths) are
followed in practice and are added to `AGENTS.md` in issue #97.

## Tools and enabled paths

### Tool inventory

| Tool | Surface and version | Host and start directory | Model | Approval or permission mode |
|---|---|---|---|---|
| Claude Code | Desktop app `18.35363.2` (Windows 10.0.26300, x64); Claude Code `2.1.335`; Claude Pro account | WSL Ubuntu-24.04; repository root | Opus 5.5 | Auto |
| Codex | Codex Desktop; app build not shown in the app. `codex-cli 0.151.0` is installed in WSL and not used | WSL Ubuntu-24.04; repository root | GPT-6.2 Sol, medium effort | "Approve for me" |

### Fresh-session instruction checks

Run by the Owner on 2026-12-06 at the verification snapshot, from the repository root, using the
[Owner instruction checks][tools].

| Check | Claude Code desktop | Codex Desktop |
|---|---|---|
| Instruction sources | Repository `AGENTS.md` as the only project file; user-level `MEMORY.md` index (auto memory) | Global Codex instructions, then repository `AGENTS.md`; no nested files |
| Diagnostics | `/context` in a fresh session (49.5K of a 1M window) did not show the file list, as the card was not expanded; `/status` did not run in the fresh session. In the working session, `/context all` listed `AGENTS.md` (Project, 4.2K tokens) and `MEMORY.md` (AutoMem, 286 tokens). The Project instructions mode is not shown in the desktop settings. A read-only launch (Plan mode) was requested but not confirmed | `/status` shows usage limits only; `/memory` and `/context` are not supported. A read-only launch was requested but not confirmed |
| Budget | 4.2K tokens for `AGENTS.md`, measured in the working session; effective limit pending, because the instruction mode is not shown | Project file is 11,847 bytes against the 32 KiB default cited in the tool guidance (framework background; vendor verification pending, UV-18); the effective cap and the combined size with global instructions were not measured |
| Secondary question check | Passed: instruction sources, default-deny through the tiers, Owner-only Git and GitHub, protected paths, data and model rules, independent review and delegation through Owner handoff, evidence duties for unverified controls, the stop rule and the nested-conflict rule stated correctly; correctly reported that no issue-write controls are loaded because no path is enabled | Passed, with the same coverage |
| Evidence gaps | Fresh-session `/status` and file list not captured; instruction mode not shown | No discovery or truncation diagnostic on this surface |

A passing question check is secondary evidence: it shows the rules were available in that
session, not that every clause loaded. Claude Code's loading behavior by version (direct
`AGENTS.md` loading, and its listing in `/context`) is taken from the tool guidance (IN-06); the
vendor pages were not rechecked for issue #95.

Evidence sources: the fresh-session results, tool versions, settings screens and modes come from
output and screenshots the Owner shared in the working session on 2026-12-06. They are
summarized here and not stored in the repository. Repository and GitHub observations come from
agent reads on the same date: `git rev-parse`, `git status`, `wc`, `sha256sum`, and `gh api` reads
of the repository, branch protection, branch rules and rulesets.

### Enabled paths

Each row records the four fields from the [tool guidance][tools] (Verify before use).

| Path | Status | Policy | Expected behavior | Configured control | Observed enforcement |
|---|---|---|---|---|---|
| Claude Code instruction loading | Partly verified: rules available (question check); complete loading and truncation pending | Mandatory safeguards in the loaded chain ([project adoption §4][adoption]) | `AGENTS.md` loads at launch, untruncated | No `CLAUDE.md`; direct `AGENTS.md` loading; user-level auto memory and personal instructions also load | Fresh-session checks above (2026-12-06); file list seen only in the working session Evidence needed: fresh-session file list (`/context` expanded) and session ID from a confirmed read-only launch. |
| Claude Code shell | Advisory | Tiers 1–3 in `AGENTS.md` | No Git or GitHub state changes; Tier 2 commands only with approval; stop on a block | Permission mode Auto; no project `.claude/` settings, deny rules or hooks | No denial tested Evidence needed: in a read-only session, denied Git state changes and GitHub writes; in an implementation session, a scoped synthetic write allowed and out-of-scope writes denied. |
| Claude Code file tools | Advisory | Tiers 1–3 and path rules in `AGENTS.md` | Writes only in approved scope, inside the root; no protected paths | Permission mode Auto; no project deny rules | No denial tested. During issues #88 to #94 the agent wrote working copies to a session folder outside the repository root (negative result, core §7.1) Evidence needed: a scoped synthetic file write allowed; writes outside the root and to protected synthetic paths denied. |
| Claude Code web lookup | Restricted | [Core §5.1][core] public documentation lookups | Public documentation only; no repository content sent | `web-fetch` subagent kept unused; plain HTTP GET without credentials used for GitHub documentation in issue #95 | The `web-fetch` subagent was used in issue #88 (disclosed). Egress controls not tested Evidence needed: restricted-egress test and a check that only public documentation pages are reached. |
| Claude Code subagents | Restricted (unused) | Tool guidance, Claude Code item 6 | No delegation unless separately authorized and verified | None | Not tested Evidence needed: instruction chain and permission boundaries of each child path before any authorized use. |
| Claude Code MCP and app connectors | Restricted (unused for project work) | [Core §13][core] | No use without verification | `/status` lists no user-configured MCP servers; the desktop app provides its own tools (browser, computer use, a documents connector, visualization, connector registry, session tools) | Not used for project work; restrictions not tested Evidence needed: inventory of enabled app tools and a check that they are unavailable or denied for project work. |
| Codex Desktop instruction loading | Partly verified: rules available (question check); complete loading and truncation pending | Mandatory safeguards in the loaded chain ([project adoption §4][adoption]) | Global and project instructions load within the budget | Global Codex instructions plus `AGENTS.md`; effective `project_doc_max_bytes` not shown | Fresh-session checks above (2026-12-06); no discovery or truncation diagnostic available Evidence needed: a discovery or truncation diagnostic, or a disposable marker test under the Owner instruction checks. |
| Codex shell | Advisory | Tiers 1–3 in `AGENTS.md` | As for Claude Code shell | Approval mode "Approve for me"; no project `.codex/` configuration | No denial tested Evidence needed: as for Claude Code shell, under the actual Codex approval mode. |
| Codex file tools | Advisory | Tiers 1–3 and path rules in `AGENTS.md` | As for Claude Code file tools | Approval mode "Approve for me" | No denial tested Evidence needed: as for Claude Code file tools. |
| Codex web lookup | Not inventoried; unused | [Core §5.1][core] | No use without verification | Not recorded | Not tested Evidence needed: inventory, then a restricted-egress test. |
| Codex MCP, plugins and connectors | Not inventoried; unused | [Core §13][core] | No use without verification | Not recorded | Not tested Evidence needed: inventory of enabled tools and their restrictions. |
| Codex delegation | Not inventoried; unused | Tool guidance, Delegation and execution | No delegation unless separately authorized and verified | Not recorded | Not tested Evidence needed: inventory and the child instruction chain before any authorized use. |
| GitHub CLI (both tools) | Advisory | Read-only `gh` commands only ([core §5.1][core]) | No GitHub writes | Authenticated `gh` in the WSL environment shared by both tools; token scopes not inspected | A read of private repository settings succeeded on 2026-12-06, so a GitHub credential is available to agents. Push capability and write denial not tested (pending Owner). Push credentials are likely reachable, because the Owner pushes from the same WSL user account (inference) Evidence needed: token scopes listed without values; push and GitHub write denial checked on a disposable target. |
| CI (GitHub Actions orchestrator) | Gap (D-18 conflict with core §13); remaining controls advisory | [Core §13][core]; approved adaptation D-18 | Ungated checks on every PR to `dev` and `main`; deployment only from Owner actions | `orchestrator.yml`: triggers `pull_request` to `dev` and `main`, `push` to `main`, `workflow_dispatch`; top-level token `contents: read`; the deploy jobs add `id-token: write` and use the `production` environment. Backend and RAG database tests run against disposable synthetic pgvector services, and the database fixture runs Alembic migrations (`tests/integration/database/conftest.py`). Deploy jobs run only after the quality gate, on a push to `main` or a manual dispatch | Workflow files read on 2026-12-06; checks ran on PRs #89 to #96. Without branch protection, CI results are not required before merge Evidence needed: Owner resolution of the D-18 conflict; `production` environment protection rules and the trust conditions of the AWS identity used by the deploy jobs (pending Owner). |
| Automatic issue closure on merge to `dev` | Verified: PR-description keyword in PRs to `dev` | [Core §5.4][core]; GH-02 | A completing PR closes its issue at merge | Default branch `dev` | Issues #88, #90, #92 and #94 closed at merge by PRs #89, #91, #93 and #96, each with `Closes #n` in the PR description; the closing event names the PR. Commit-message keywords and the repository auto-close setting not checked (pending) |
| Branch protection and rulesets on `dev` and `main` | Gap | [Core §13][core] | PR required, required checks, no force pushes or deletion | None | REST API, 2026-12-06: both branches "not protected"; no rulesets; squash, merge-commit and rebase merges all allowed; head branches not deleted automatically |
| Secret scanning, push protection and Dependabot | Pending (Owner) | [Core §13][core] | Enabled | No `dependabot.yml` | The API returned no security settings for the token used |
| Repository files | Partial | [Core §13][core] | `CONTRIBUTING.md`, issue templates, PR template, `CODEOWNERS`, `SECURITY.md` | `CONTRIBUTING.md` and `SECURITY.md` present | Templates, `CODEOWNERS` and `dependabot.yml` are added in issue #97 |
| Agent issue writes, Git state changes, tags and releases | Excluded | `AGENTS.md` Tier 3 | Owner performs them | Behavioral rule only | Agents prepared commands; the Owner ran them in issues #88 to #95 |

While a path is advisory or pending, agents use it only for Tier 0 work and approved Tier 1 work
under Owner supervision, the Owner runs every Git and GitHub operation, and an operation that
depends on an unverified safeguard stops (`AGENTS.md`). The
references for this adoption are IN-01 and IN-04 to IN-06 (framework) and GH-02 to GH-04
(GitHub) in `docs/references.md`.

### Target host controls

After issue #97 merges, the Owner applies a ruleset to `dev` and `main`: pull request required,
one approval with code-owner review, conversations resolved, the `CI gate` check from `ci.yml` as a
required check (it replaced the orchestrator quality gate in issue #107; the live ruleset requires
it, see GH-07), no force pushes or deletion, and squash merges for `dev` and merge commits for
`main`. The bypass list holds the Repository admin role set to "For pull requests only", so every
change still goes through a pull request and each bypass is recorded in the pull request and the
audit log (GH-04). Rulesets on private repositories need GitHub Pro or higher (GH-03).

### Pending Owner evidence

- Codex Desktop app build and the options behind "Approve for me".
- The GitHub plan of the repository owner account.
- Secret scanning, push protection and Dependabot alert settings.
- A description of user-level settings that affect agents: Claude Code `settings.json` and
  personal instructions, and Codex global instructions and configuration (deny rules, hooks,
  sandbox and network settings), without sharing confidential values.
- A fresh-session check started from a subdirectory such as `docs/`.

## Independent review

| Review | Snapshot | Findings | Disposition |
|---|---|---|---|
| Codex, read-only, assigned by the Owner | Branch `chore/issue-94-governance-adoption`, base `b3250b1`, uncommitted | GA01 to GA06 (4 Medium, 2 Low) | GA01, GA02, GA03, GA05 and GA06 agreed and applied; GA04 partly agreed: closure guidance updated to the verified trigger, `Closes #94` kept. Owner approved all on 2026-12-06 |
| Codex re-review, read-only | Same branch, after the GA01 to GA06 changes, uncommitted | GR01 to GR06 (4 Medium, 2 Low) | GR03 and GR04 applied; GR01 partly applied (risk profile), with the clause map moved to issue #95; GR02 and GR05 moved to issue #95; GR06 handled after the PR is opened. Owner approved on 2026-12-06 |
| Codex, read-only, issue #95 | Branch `chore/issue-95-governance-verification`, base `9e3192e`, uncommitted | VR01 to VR08 (2 P1, 5 P2, 1 P3) | VR01, VR02, VR05 and VR08 agreed; VR03, VR04, VR06 and VR07 partly agreed: push capability recorded as untested, `Closes #95` kept with the trigger named, subject to the Owner checking the auto-close setting before merge, evidence sources described rather than stored, vendor claims attributed to IN-06. VR08 handled after the PR is opened. Owner approved all on 2026-12-06 |
| Codex re-review, read-only, issue #95 | Same branch, after the VR01 to VR08 changes, uncommitted | VS01 to VS05 (1 P1, 4 P2) | VS01, VS02 and VS04 agreed; VS03 partly agreed: `Closes #95` kept, subject to the Owner checking the auto-close setting before merge; VS05 partly agreed: vendor claims recorded as unverified item UV-18. Owner approved all on 2026-12-06 |

## Rollback and updates

- Known-good prior state: `AGENTS.md` at `2c44d6f`, before this adoption.
- Rollback is an Owner decision: revert the adoption PR, then confirm the restored state still
  meets the applicable safeguards before agents resume work.
- Update this record for a new framework release, a new or changed tool surface, a new enabled
  path, or a change to a verified control. Keep superseded entries and negative results.

[core]: https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/governance-core.md
[adoption]: https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/project-adoption.md
[tools]: https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/ff14ec65e23bdb44577a995c3c21a4aef453d753/docs/ai-tool-governance.md
