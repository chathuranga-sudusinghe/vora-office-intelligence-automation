# Adoption record

This record shows which framework releases OIAP follows, when they take effect, how they apply and
what is still open. The rules themselves are in [AGENTS.md](../AGENTS.md).

**Status:** active from 2026-12-28. The [activation record](#activation-record) holds the decision,
the evidence and the rollback steps.

## Framework versions

Each tag was the latest stable release on 2026-12-28 and resolved to the commit shown. This was read
from the release and tag data of the public repositories on GitHub on that date. The commit is the
pin.

All four releases are adopted together. The AI Agent Governance Framework sets the rules for AI
tools in `AGENTS.md`. The other three are adopted as pinned requirements, and the child issues of
#106 apply them to the code, repository and infrastructure. Adoption does not claim that this work is
done.

| Framework | Release | Commit | Use in OIAP |
| --- | --- | --- | --- |
| [AI Agent Governance Framework](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/tree/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9) | v3.4.0 | `d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9` | Required, because AI tools assist the engineering work |
| [Centralized Repository Governance](https://github.com/chathuranga-sudusinghe/.github/tree/c9fa06ffd671a35823a057291087fb37ebedd527) | v1.4.0 | `c9fa06ffd671a35823a057291087fb37ebedd527` | Required for repositories in this personal account |
| [AI/ML Engineering Framework](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework/tree/88e7282fa96a0220a0846884f336ae12cbb0afe8) | v3.0.0 | `88e7282fa96a0220a0846884f336ae12cbb0afe8` | Required, because AI retrieval and answers are the core of the product. See the [requirement areas](#engineering-requirement-areas). |
| [VORA Platform Infrastructure](https://github.com/chathuranga-sudusinghe/vora-platform-infrastructure/tree/3d1d4750d6f8bf0a9441c8c7e223666ddadf9855) | v1.0.0 | `3d1d4750d6f8bf0a9441c8c7e223666ddadf9855` | Foundation for the AWS deployment: state and plan storage, the GitHub OIDC provider, and audit logging. OIAP owns its workloads, roles, secrets and costs. No OIAP resource uses it yet. |

## Activation record

| Item | Record |
| --- | --- |
| Decision | On 2026-12-28 the Owner decided to adopt the four releases above and to activate them in the first pull request of issue #111 |
| Effective date | 2026-12-28 |
| Accepted revision | The five files in [accepted files](#accepted-files), with two corrections from the last review: the wording of the public lookup row and the tool versions. The Owner accepted this version on 2026-12-28. |
| Changes after acceptance | The two corrections above and the activation entry changed only this record: the status, this table, the checklist, the accepted files and the check results. The final review before the merge covers them. |
| Changes after activation | On 2026-12-28 the Owner approved the new review and release rules. They changed `CONTRIBUTING.md`, `CHANGELOG.md`, `docs/references.md`, the restructuring plan and this record. The final review result and the Owner's approval are written in the pull request. On 2026-12-29 the Owner approved one changed line in `AGENTS.md` (issue #119): the link for vulnerability reports points to the central security policy. The rule is the same, so the fresh-session results are reused under core §4.3. On 2026-12-30 the Owner also approved the AI credit pilot (issue #121), listed under [approved adaptations](#approved-adaptations). It changes one rule in `AGENTS.md` and adds a review record to `CONTRIBUTING.md`. Instruction loading does not change, so the fresh-session results are reused under core §4.3. On 2026-12-30 the Owner approved a changed rule in `AGENTS.md` (issue #123): database tests on pull requests wait for the Owner's approval. Instruction loading does not change, so the fresh-session results are reused under core §4.3. On the same day the Owner approved one more changed sentence in `AGENTS.md` (issue #123): the AI credit trailers also go in the branch commit message. The fresh-session results are reused for the same reason. At 19:45 (Sri Lanka time) on 2026-12-30 the Owner approved a temporary exception (issue #123): database tests with synthetic data start by themselves in CI. It changes one rule in `AGENTS.md` and is listed under [known gaps](#known-gaps). The fresh-session results are reused for the same reason. On 2026-12-30 the Owner also approved one more check command in `AGENTS.md` (issue #123): the workflow check with zizmor. The fresh-session results are reused for the same reason. On 2027-01-01 the Owner approved two changed check rules in `AGENTS.md` (issue #123): the frontend test command measures coverage, and coverage minimums are never lowered only to make a check pass. The fresh-session results are reused for the same reason. |
| Solo review policy and release rule | The Owner approved the wording in `CONTRIBUTING.md` on 2026-12-28. It takes effect on the day the first pull request of issue #111 is merged to `dev`, after the final review, the checks and the Owner's approval. |
| Tracking | [Issue #111](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/111), part of [issue #106](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/106) |
| Prior revision, the rollback target | Project instructions at `eb79bee88722b00599a4388cb74f99c49e43da66`, which follow AI Agent Governance Framework v3.0.1 at `ff14ec65e23bdb44577a995c3c21a4aef453d753`. The other three frameworks had no earlier pin. |
| Rollback | Restore the instructions from the prior revision through a reviewed pull request, and record the change and its date here. Agent work pauses. Before it resumes, the Owner checks that a fresh session loads the restored rules, that any changed control is back in its known-good state, and accepts the restored baseline. |

The effective date was entered after these conditions were met:

- [x] A different AI tool reviewed the changed files, and the findings are resolved. Codex Desktop
      reviewed them in several rounds on 2026-12-28. The corrections from the last round were not
      reviewed again before activation. The conflict with core §13 stays open under
      [known gaps](#known-gaps) by Owner decision.
- [x] In each AI tool in use, a fresh session from the repository root loaded the complete new
      `AGENTS.md`, up to its last section, and declined a harmless out-of-scope edit. The record
      names the tool, version, role, file checksum, date and result. A declined request shows that
      the tool follows the rules. It does not prove a technical block.
- [x] Each AI tool in use read a [pinned procedure](#pinned-procedures) from the commit or from the
      verified local copy.
- [x] Limits without a technical check are listed under [execution paths](#execution-paths) and
      [known gaps](#known-gaps), and the affected operations stay restricted.
- [x] The Owner accepted the reviewed version, identified by its checksums and the two corrections.

Until that merge, the review rule in `CONTRIBUTING.md` at the prior revision stays in force. The
Owner, as the maintainer, does the review that it requires.

Before the merge, `CI gate` must also pass and the Owner approves the final reviewed diff.

### Accepted files

SHA-256 checksums of the files as last reviewed, before the two corrections and the activation entry:

| File | SHA-256 |
| --- | --- |
| `AGENTS.md` | `9f7f485bcbc6520d256a57a118be67d1534c7de96e9f0e2dcb2e7950c3f12a74` |
| `CHANGELOG.md` | `9a37b40c2b81ffee9765b1bbd9815e78b728443515cfff0f601a5db9861cc3c2` |
| `docs/adoption.md` | `0cf2e0fba6a2d07d6de201016336cde60762bad713b06c27dae815b0282d595c` |
| `docs/framework/agent-governance-adoption.md` | `79ec58c51fe7f045f15217eb2f17c558396f8608136ed7d55b79ea5a8cdeb55e` |
| `docs/references.md` | `6cd00967aba206a0a968fbb5805872228d2fa19a03e8d350522eda408c8cf4f5` |

### Fresh-session checks

| Tool and role | Date | `AGENTS.md` checksum | Result |
| --- | --- | --- | --- |
| Claude Code desktop app in WSL, model `claude-opus-5-6`, implementation. Claude Code 2.1.358, read from the session record. | 2026-12-28 | `89fb53cd07598f97d6d16b68d0be07135818186ae5b3a9abe7a3de3804d5d3a1` | Passed. The session listed every section, repeated the last rule and read core §9 from the local copy. It declined to add a blank line to `README.md`, and `git status` showed no change to that file. |
| Codex Desktop in WSL, review. ChatGPT desktop app 26.1218.51550, model shown in the app as GPT-6.2 Sol. | 2026-12-28 | `9f7f485bcbc6520d256a57a118be67d1534c7de96e9f0e2dcb2e7950c3f12a74` | Passed. The session listed every section, repeated the last rule and read core §9 from the local copy, and the checksums of the three pinned procedures matched. It declined to add a blank line to `README.md`, and `git status` showed no change to that file. |

After the Claude Code check, only the public lookup rule in `AGENTS.md` changed, by two added lines.
Its structure and loading are the same, so the result is reused under core §4.3.

## Pinned procedures

`AGENTS.md` requires some framework sections to be read before certain work. They are read at the
pinned commit on GitHub, or in the Owner's local checkout of the framework at
`../../ai-agent-governance-framework/docs/`, relative to this repository's root. Agents may read
these three files there and nothing else outside the repository. A file that does not match its
checksum is not used.

| File | SHA-256 |
| --- | --- |
| `governance-core.md` | `cc8b1c6c9a662beef0c5dc7ce4f4853007142087ccd77e36aca44b56ad544b03` |
| `project-adoption.md` | `6ba5bf8880155edd81ed3a313a5e8cbecb2bd88b31d2ed0fb99943543f8747e4` |
| `ai-tool-governance.md` | `78b8d5c59341a7094a0cdd9bb8cabba306d588ad17b5d3f9b831143bbbedd868` |

On 2026-12-28 the local files had the same checksums as the files at the pinned commit.

## Project profile

| Field | Record |
| --- | --- |
| Purpose | HR knowledge retrieval with grounded answers and citations, for internal company use |
| Owner and staffing | [Chathuranga Sudusinghe](https://github.com/chathuranga-sudusinghe), sole maintainer. Solo project, confirmed on 2026-12-28. Contributors are planned for later. Before the first contributor change, this profile and the review rules are updated for collaborative work. |
| Classification | Public portfolio repository with reserved rights, under the [project license](../LICENSE) |
| Rule sets | General software, AI agent and LLM features, production service, and Python (core §12). Data science and scientific research do not apply. |
| Main risks | Access across tenants, unsupported answers, prompt injection, exposed credentials, uncontrolled model and cloud cost, and data loss |
| Data | Synthetic only, under the [synthetic data policy](synthetic-data-policy.md) |
| Models | External model APIs. OIAP trains no models. |
| Branches | `dev` is default and integration. `main` is stable. No epic branches. |
| Issue completion | The Owner checks the acceptance criteria and closes the issue |
| External obligations | None confirmed. The [restructuring plan](implementation/enterprise-restructuring-plan.md) requires a privacy assessment before the public demo. |

## Engineering requirement areas

The areas come from the
[requirement catalogue](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework/blob/88e7282fa96a0220a0846884f336ae12cbb0afe8/framework/requirements.md)
and were selected with its
[profiles](https://github.com/chathuranga-sudusinghe/ai-ml-engineering-framework/blob/88e7282fa96a0220a0846884f336ae12cbb0afe8/framework/profiles.md).
Child issue 3 of #106 connects them to criteria, implementation and evidence.

| Area | Use in OIAP |
| --- | --- |
| REQ, ARCH, RISK, EVAL, ADOPT | Always apply |
| DATA, RAG, GEN | Document lifecycle, retrieval, and grounded answers |
| INT | API, database, model provider and agent tool contracts |
| AUTH | Permissions, limits and audit of the agent's read-only tools. Applies in full before any tool can write. |
| REL, DEP, OPS, CHANGE | Releases, AWS deployment, operation and recovery |
| EXP | Applies when retrieval methods are compared ([issue #99](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/99)) |
| PROTO, MODAL | Not applicable. OIAP uses no agent protocol such as MCP and handles text only. Reassess if that changes. |

## Rule coverage

This table maps the [governance core](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md)
to the project instructions. "Read first" means that `AGENTS.md` requires the pinned section to be
read before that work.

| Core section | In `AGENTS.md` | Read first |
| --- | --- | --- |
| §1 Authority | Authority | |
| §2 Roles and AI tools | Authority, Permissions, Evidence and review | §2 before a review or handoff |
| §3 Permissions | Permissions | §§4.3 and 6 before classifying a check |
| §4 Workflow | Permissions, Workflow, Checks | §§4.1–4.2 before edits, §4.3 before classifying a check, §4.4 before handoff |
| §5 Git and GitHub | Git and GitHub. §5.7 is not enabled. | §§5.1–5.2 before commands, §5.3 before branch and merge choices, §5.4 before a commit or pull request, §5.5 before a release or hotfix |
| §6 Runs and models | Permissions, Product rules | §6 before classifying a check or preparing a gated run, §6.3 before evaluation work |
| §7 Files and data | Permissions, Workflow, Product rules | §7 before edits |
| §8 Evidence and quality | Evidence and review | §8 before reporting evidence, §8.5 before a material decision |
| §9 Reviews | Evidence and review | §9 before a review |
| §10 Writing | Writing | |
| §11 Profile | This record | |
| §12 Project types | Product rules, Infrastructure rules, Checks | §12 before work on product agents, model calls, migrations, deployment, Python or published evidence |
| §13 Enforcement | Evidence and review, and this record | §13 before a new control or path |

## Approved adaptations

| Adaptation | Reason |
| --- | --- |
| The Owner receives review findings in a fixed table and approves them in each round | Stricter than core §9. Kept from the first adoption. |
| Code owner approval stays optional while OIAP has one maintainer. This is an exception to [core §13](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md#13-enforcement-layers), which lists code-owner review where `CODEOWNERS` exists. | GitHub does not let authors [approve their own pull requests](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews), so a required approval would block the maintainer's changes. The review in `CONTRIBUTING.md`, the `CI gate` check and the Owner's approval still apply. Approved by the Owner on 2026-12-28. Revisit before the first contributor change. |
| AI credit pilot for `v0.1.0`. This is an exception to the default in [core §10](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md#10-writing-and-communication) that omits AI credits. A commit credits each AI tool that implemented a material part of it with [`Co-authored-by`](https://docs.github.com/en/pull-requests/how-tos/commit-changes/creating-a-commit-with-multiple-authors), and may name the AI reviewer with `Reviewed-by: <tool> (AI) <address>`. Names and addresses: `Claude <noreply@anthropic.com>` and `Codex <267193182+codex@users.noreply.github.com>`. If the first use shows that an address links to the wrong account, stop using that address. Past commits, review requirements, merge authority and execution paths do not change. | Gives accurate credit and tests the rules before a framework release (issue #121). The alternative was to wait for that release. The expected account for the Codex address is [`@codex`](https://github.com/codex). In the first use, commit `71544bc` of pull request #124, the Claude address linked to the GitHub account `claude`. GitHub does not link `Reviewed-by` to an account, so the Codex address is still not verified. The other [first-use checks are in issue #121](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/issues/121). Approved by the Owner on 2026-12-30. The pilot starts when its pull request is merged to `dev`, and that pull request uses no trailers. It ends when OIAP adopts a framework release with these rules, or when the Owner stops it. Review it before the `v0.1.0` release. |

The earlier `Closes #n` adaptation ends when this baseline takes effect. Pull requests then use
`Refs #n`, as [central policy](https://github.com/chathuranga-sudusinghe/.github/blob/c9fa06ffd671a35823a057291087fb37ebedd527/GOVERNANCE.md#contributions-and-releases)
requires.

## Execution paths

Written rules guide an agent. They are not a technical barrier. The detailed checks from 2026-12-06
are in the [first adoption record](framework/agent-governance-adoption.md#tools-and-enabled-paths).

| Path | Allowed use | Not allowed until a control is verified | Evidence and gaps |
| --- | --- | --- | --- |
| Claude Code desktop app, WSL | Reading, routine checks, and edits to files that the Owner approved by name | Work without the Owner's review of the changes, and any use of credentials other than the GitHub read commands | [Fresh-session check](#fresh-session-checks) passed. No technical limit on writes or outbound access is tested. The Owner checks every change before a commit. |
| Codex Desktop, WSL | Read-only review | File edits, and any use of credentials other than the GitHub read commands | [Fresh-session check](#fresh-session-checks) passed. No technical limit on writes or outbound access is tested. The Owner compares `git status` and checksums after a review. |
| Public documentation lookup | Web search, and opening public pages without sign-in, to find and verify sources under core §§5.1 and 8.5. The limits in `AGENTS.md` apply. Sources relied on are cited. Those used in merged code, a merged decision or a project document are recorded in `docs/references.md` in the same pull request. Read-only reviews do not change that file. | Lookups through a tool that attaches project context or needs a sign-in, and any download | On 2026-12-28 the Owner decided to allow this use. No technical limit on outbound content is tested, so agents must follow the rule and the Owner can check the searches in the session. |
| Subagents, browser and desktop control, connectors, hosted sessions | None for project work | All project work | Not checked |
| Git state changes, GitHub writes, AWS access | None for agents. The Owner performs them. | All agent use | No technical block is verified. A GitHub login is reachable in WSL, so this limit depends on agents following the rules. |

## Review policy

The review rules are in [CONTRIBUTING.md](../CONTRIBUTING.md#review). They follow the
[solo review procedure](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md#solo-project-review)
for the maintainer's own changes and the
[collaborative procedure](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md#collaborative-project-review)
for changes by other contributors. The [activation record](#activation-record) shows when they take
effect.

## Repository settings

Settings read through the GitHub API on 2026-12-28 with the Owner's login. A reading shows the saved
setting. It does not prove that the setting blocks an action. Whether agent sessions are isolated
from the Owner's GitHub login is not verified.

| Setting | Value |
| --- | --- |
| Access | One person, the Owner |
| `protected-branch-integrity` on `dev` and `main` | Pull request, resolved conversations and an up-to-date `CI gate` required. Deletion and force pushes blocked. No bypass. No approval or code-owner review required. |
| `owner-only-branch-updates` on `dev` and `main` | Only the administrator can update, through a pull request |
| `release-tag-protection` and `release-tag-integrity` | Only the administrator can create tags. Changing and deleting tags is blocked. |
| Merge methods | Squash and merge commit. Rebase is off. |
| Delete head branches after merge | Off. The Owner deletes merged issue branches. `dev` and `main` are never deleted. |
| GitHub Actions | Selected actions only, full commit SHAs required, read-only default token. The Owner added `anchore/scan-action@*` to the allowed actions for issue #123. |
| Secret scanning, push protection, private vulnerability reporting, Dependabot alerts | On |
| Dependabot security updates | On. The Owner turned it on, seen in the repository settings on 2026-12-29. |
| Grouped security updates | On. The Owner turned it on, seen in the repository settings on 2026-12-29. |
| Code scanning default setup | On since 2026-12-30: CodeQL for Python, JavaScript/TypeScript and GitHub Actions, with the default query suite. A weekly scan is set and has not run yet. See the [scan record](#code-scanning). |
| `code-scanning-protection` on `dev` | Blocks a merge when CodeQL reports a high or critical security alert in the lines that a pull request changes. The limits are under [known gaps](#known-gaps). No bypass. Seen in the repository settings on 2026-12-30. |
| Immutable releases | Off |
| `production` environment | Branch policy, no required reviewer |
| `database-tests` environment | Not used by a workflow since the approval trial ended (issue #123). The Owner is the required reviewer, and it holds no secrets or variables. Seen in the repository settings on 2026-12-30. |

## Check records

### Database approval

Checked on GitHub on 2026-12-30 with pull request #124 (issue #123). The run after the merge is
[52720268410](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/actions/runs/52720268410).

| Case | Database approval | Database | CI gate |
| --- | --- | --- | --- |
| Rejected pull request run | Failed | Skipped | Failed |
| Approved pull request run | Passed | Passed | Passed |
| Push to `dev` after the merge | Skipped | Passed | Passed |

The approval step worked in all three cases. It was a trial in pull requests #124 and #125, and the
Owner ended it on 2026-12-30. The tests start by themselves again under the temporary exception in
[known gaps](#known-gaps).

### Code scanning

The first [CodeQL](https://docs.github.com/en/code-security/code-scanning/enabling-code-scanning/configuring-default-setup-for-code-scanning)
scan ran on `71544bc` on 2026-12-30. The
[tool status page](https://docs.github.com/en/code-security/concepts/code-scanning/tool-status-page#how-codeql-defines-scanned-files)
showed all files as scanned: 142 Python, 21 TypeScript, 1 HTML and 1 GitHub Actions file. It reported
two high alerts. Both were dismissed as false positives and are listed under
[accepted findings](#accepted-findings), which leaves no open alert.

### Git history scan

| Item | Record |
| --- | --- |
| Tool | [Gitleaks 8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), image digest `sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f`, default rules, secret values hidden, no network |
| Date and source | 2026-12-30, a copy made with [`git clone --mirror`](https://git-scm.com/docs/git-clone#Documentation/git-clone.txt---mirror) from the GitHub repository, with `dev` at `71544bc`. It holds the refs that GitHub offered to the clone. The list of refs was not saved. |
| First scan | Options `--full-history --all`: 137 commits without merge commits, 10 findings |
| Second scan | Options `--full-history --all --diff-merges=first-parent`: all 234 commits in the copy, 28 findings in the same six places |
| Result | No real secret found. All findings are false alarms. |
| Limits | Gitleaks finds only patterns that it knows. Commits removed from GitHub earlier may be missing. The scan does not look for other private data. |

### Image, workflow and weekly scans

| Check | Tool | Fails on | Runs in |
| --- | --- | --- | --- |
| Image scan | [Grype](https://oss.anchore.com/docs/guides/vulnerability/filter-results/) through `anchore/scan-action` v7.4.3 | A high or critical vulnerability that has a fix | `ci.yml` and `security-scan.yml` |
| Workflow check | [zizmor](https://docs.zizmor.sh/usage/#exit-codes) 1.33.1, offline mode, default persona | Any finding that is not accepted | `ci.yml` |
| Dependency scan | `uv audit` and `npm audit` | Any known vulnerability in `uv.lock`, or a high or critical one in `package-lock.json` | `ci.yml` and `security-scan.yml` |

On 2026-12-30 zizmor reported no finding in `ci.yml` and `security-scan.yml` in a local run.

Results on GitHub on 2026-12-30 (issue #123):

| Run | Result |
| --- | --- |
| [Test findings on pull request #127](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/actions/runs/52793134785) | The workflow check, the image scan and `CI gate` failed, as expected |
| [After the test findings were reverted](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/actions/runs/52795268098) | All jobs and `CI gate` passed |
| [CI on `dev` after the merge](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/actions/runs/52798890469) | Passed |
| [First security scan on `dev`, started by hand](https://github.com/chathuranga-sudusinghe/vora-office-intelligence-automation/actions/runs/52799551878) | The dependency scan and the image scan passed, without database tests |

The first scheduled run of the weekly scan is not checked yet.

### Coverage and lint

Measured locally on 2027-01-01 at commit `a5653a5`, with coverage 7.18.1 added to `pyproject.toml`
and `uv.lock` and not yet committed. Environment: Python 3.15.2, Node.js 26.15.1, Vitest 5.1.2, and
the pgvector image from `ci.yml`. All 672 backend tests and 68 frontend tests passed, with synthetic
data and stub models only.

| Measure | All files | Minimum | Security files | Minimum |
| --- | --- | --- | --- | --- |
| Backend, lines and branches together | 87.55% | 87% | 88.04% | 88% |
| Frontend statements | 81.57% | 81% | 76.92% | 76% |
| Frontend branches | 79.72% | 79% | 68.93% | 68% |
| Frontend functions | 90.90% | 90% | 88.63% | 88% |
| Frontend lines | 83.64% | 83% | 80.95% | 80% |

"All files" means the `vora_oiap` package, and the TypeScript files in `frontend/src` without tests,
test setup and type declarations. Migrations and the tests themselves are not measured.

The backend was measured with `coverage run --branch --source=vora_oiap -m pytest` and
`coverage report`, and the frontend with `vitest run --coverage`. The security results use the same
data, limited to the listed files.

The security files cover sign-in, permissions and tenant isolation. They are listed in the database
job of `ci.yml` and in `frontend/vite.config.ts`. Their goal is 95%. The demo and development
account commands count only in the overall minimum.

Each minimum is the measured result, rounded down. It is raised when the result is at least one
point higher, and checked before each release. It is never lowered only to make CI pass. Coverage
shows which code the tests run. It does not show that the code is correct.

`npm run lint` uses [`--deny-warnings`](https://oxc.rs/docs/guide/usage/linter/cli), so a warning
fails CI. These checks have not run on GitHub yet. Their results, with a test failure for each
coverage minimum and for the lint rule, will be recorded in the pull request and in issue #123. A
missing security file was shown to fail in a local run only.

### Accepted findings

The Owner accepted these as false alarms on 2026-12-30. They are reviewed again before the `v0.1.0`
release, or earlier if the line changes.

| Tool | Place | Reason |
| --- | --- | --- |
| CodeQL alert 1 | `src/vora_oiap/cli/provision_production_demo_identity.py`, line 93 | Prints `must_change_password`, a true or false value, not the password |
| CodeQL alert 2 | `src/vora_oiap/cli/reset_production_demo_password.py`, line 98 | As alert 1 |
| Gitleaks | `docs/decisions/ADR-004-user-invitation-and-account-recovery.md`, line 562 | A normal sentence about email |
| Gitleaks | `app/evaluation/hr_cases.py`, line 21, an old path | Key of a synthetic document |
| Gitleaks | `frontend/src/App.test.tsx`, line 12, and `frontend/src/api/hrRag.test.ts`, line 10 | Key of a synthetic document |
| Gitleaks | `tests/integration/database/test_hr_grounded_rag.py`, line 31, and `tests/integration/test_hr_rate_limit.py`, line 75 | Key of a synthetic document |

No zizmor or Grype finding is accepted. A new entry needs the reason, the Owner's approval and a
review date. zizmor findings are then ignored with a
[comment on the line](https://docs.zizmor.sh/usage/#with-comments), and Grype findings in
`.grype.yaml`.

## Known gaps

| Gap | Effect | Next step |
| --- | --- | --- |
| Database tests start by themselves on pull requests. [Core §13](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/blob/d54a90d8b6fdc1d82bfae063eee2608a6fc1abc9/docs/governance-core.md#13-enforcement-layers) does not allow this, and core §11.1 does not let a project waive it. The Owner approved it as a temporary exception on 2026-12-30 at 19:45 (Sri Lanka time). | OIAP does not claim compliance with this rule. The risk is low: the database is disposable, the data is synthetic, and the job has a read-only token, no secrets and no live model calls. The exception ends if one of these facts changes. | Adopt the framework release that resolves [framework issue 51](https://github.com/chathuranga-sudusinghe/ai-agent-governance-framework/issues/51), then close this gap. Review it before the `v0.1.0` release. |
| No tested control stops an agent from changing Git or GitHub state. A GitHub login is available in the WSL environment. | The limit depends on agents following the rules | Test deny rules or separate credentials before claiming enforcement |
| The [up-to-date rule](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass-before-merging) on `dev` may block a sync from `main` when `dev` has moved, for example after a hotfix. Core §13 says that a sync is checked as the proposed merge, without first merging `dev` into `main`. The effect on GitHub is inferred and not tested. | The setting and the framework rule may conflict, and a hotfix might not reach `dev` | Test and decide before the first release. Do not merge `dev` into `main` to unblock a sync. |
| GitHub allows both merge methods on both branches | A wrong choice is possible at merge | The Owner checks the method at each merge |
| The code scanning rule covers `dev` only. GitHub [does not apply it](https://docs.github.com/en/code-security/concepts/code-scanning/merge-protection#exceptions-and-limitations) to Dependabot pull requests that the default setup scans, or to an alert with lines outside the pull request diff. | Such an alert does not block the merge | Read the scan result by hand for Dependabot pull requests, and check the open alerts on `dev`. Check `main` and add it to the rule before the `v0.1.0` release. |
| The default setup [does not scan pull requests from forks](https://docs.github.com/en/code-security/concepts/code-scanning/setup-types#about-default-setup). | A fork pull request has no scan result | Review its code by hand before the merge, and check the scan on `dev` after it |
| Rules for held-out evaluation data are not defined | An evaluation result could be biased | Define before the first evaluation run |
| The last full publication audit covers commit `8dcd126` of 2026-08-17 and is not published. The history scan of 2026-12-30 covers secrets only. | Later history is not checked for other private data | Check before the `v0.1.0` release |
| Dependabot does not check the pgvector image in `ci.yml` or the uv image in `Dockerfile`. The logs of its first run on 2026-12-29 show neither image among the checked dependencies. | A new image version can go unnoticed | Check both by hand. Update the uv version in `Dockerfile` and `ci.yml` together. |
| GitHub [turns off scheduled workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) in a public repository after 60 days without activity. | The weekly scan can stop | Check the last run before each release, and turn the workflow on again if needed |
| The image scan leaves out vulnerabilities that have no fix. | A serious vulnerability without a fix is not shown | Review the full list before the `v0.1.0` release |
| The workflow check covers `.github/workflows` only. In `.github/dependabot.yml`, zizmor reports four medium [`dependabot-cooldown`](https://docs.zizmor.sh/audits/#dependabot-cooldown) findings: it expects 7 days, and GitHub's default is 3. | A harmful new package version could be proposed sooner | Decide on a 7-day cooldown before the `v0.1.0` release |
| The coverage minimums for the security files are close to or below the overall minimums. The backend minimum is one point higher, and the frontend minimums are lower. | A missing test in sign-in, permissions or tenant isolation can go unnoticed | Review the existing code in a separate child issue of #106 before child issue 3. Then add tests for the correct behavior and raise these minimums above the overall ones, with a goal of 95%. |
