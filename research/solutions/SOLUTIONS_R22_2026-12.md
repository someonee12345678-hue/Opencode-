# R22 · Who may act, what happened and how to recover

[R22 · #419](https://github.com/someonee12345678-hue/Opencode-/issues/419) · [Research map](https://github.com/someonee12345678-hue/Opencode-/issues/411) · **13 December 2026 UTC** is the read date for every linked source and repository below.

**Enforce the rule at the action boundary.** A model can explain a policy. A runtime can reject a forbidden operation before it happens and produce a receipt. Use one trusted policy revision for the phone, worker and independent review.

The ratings estimate what each option adds to plain ChatGPT, Claude, Gemini or DeepSeek on the same public task. A **win** adds a check or action chat cannot perform alone. **Toolbox** means useful with limits. **Loser** means unsuitable here. High or medium rates the evidence for that judgment. No head-to-head model test or paid call was run.

## N33 · Tool rules before execution

| Source and fit | What it actually controls | Safe translation |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/permissions) · partial, toolbox/high | Deny, ask, allow, in that order. Per-tool settings can narrow the action. | Treat protected paths and secret access as absolute denials. Verify tool and resource in the worker. |
| [OpenCode](https://opencode.ai/docs/permissions/) · historical, loser/high | V2 uses ordered permissions with the last match winning. V1 field names differ. | A broad later exception can reverse a block. Keep only a migration test. This lane stays disabled. |
| [Codex](https://developers.openai.com/codex/rules/) · partial, win/high | Command prefix rules use forbidden, prompt and allow. The most restrictive match wins. Sandbox boundaries remain distinct. | Map command rules separately from filesystem and network controls. Disabling prompts does not authorize an ask. |
| [OpenHands](https://docs.openhands.dev/sdk/guides/security) · partial, toolbox/medium | Conversation confirmation policies include AlwaysConfirm and NeverConfirm. A risk analyzer can classify actions. | Conversation-wide approval cannot express every per-resource rule. Do not give a model final authority. |

Store trusted version, role, action, resource class, data class, decision, reason and expiry. Apply explicit prohibitions first, then the narrowest valid grant. Unrecognized tools fail closed. Public source reading can be allowed. New external writes require a scoped grant. Main pushes, secret reads and protected edits by a bot are blocked. Ask creates a single pending card and the worker continues unrelated work. A decision binds to job, action and revision. Changing any of them invalidates it. Compare rendered and effective settings after upgrades. Test path aliases, conflicting rules, an expired grant and a worker with no approval UI. See [apccs #422](https://github.com/someonee12345678-hue/apccs/issues/422) and [secure use of Actions](https://docs.github.com/en/actions/reference/security/secure-use).

## N33 · Trace a bad merge

1. Start with the merge SHA. Join PR head and base, run ID and attempt, test receipt, actor type, initiating identity, worker, policy version, review decision, merge actor, timestamp and subsequent main check. Keep hashes of evidence and a link to the protected original. The public report needs no names or message text.
2. A self-reported trailer or shared login is weak evidence. Return **unknown** unless it matches an independently fetched run, immutable revision and authenticated actor. Separate author, approver and merger. A [personal security log](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/reviewing-your-security-log) covers 90 days. An [organization log](https://docs.github.com/en/organizations/keeping-your-organization-secure/managing-security-settings-for-your-organization/reviewing-the-audit-log-for-your-organization) covers 180 days and needs owner access. This personal repository cannot rely on the latter. PR events and Actions records are the free baseline. **Win/high**, laptop or runner.
3. [SSH signing](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification) binds a commit to a registered signing key. gitsign uses short-lived identity and transparency infrastructure. Neither proves a human tapped merge. A shared signer cannot distinguish workers. [Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) and [SLSA provenance](https://slsa.dev/spec/v1.2/provenance) bind a build to its inputs and identity. An in-toto step record can connect materials to products. Verify expected repository, workflow, ref and digest. Avoid private metadata in a public transparency log. **Toolbox/high**, use separate controlled signers only if already provisioned.
4. Append ordered, redacted records with the previous digest. Anchor the day’s digest in a separately protected location. Test that replacing an old row breaks verification and that missing evidence stays unknown. A writer able to rewrite both log and anchor defeats the design. See [#423](https://github.com/someonee12345678-hue/apccs/issues/423).

## N30 · Triage without silently losing findings

| Decision | Evidence and free use | Guardrail |
|---|---|---|
| Inventory · meets | [Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/about-dependabot-alerts) identify vulnerable dependency versions and available fixes. [OSV-Scanner](https://google.github.io/osv-scanner/usage/scan-source) has Go call analysis and experimental Rust support. **Win/high** on runner. | Missing permissions, unsupported language and a failed scan are **unknown**. Keep transitive and build dependencies visible. |
| Reachability · partial | [govulncheck](https://pkg.go.dev/golang.org/x/vuln/cmd/govulncheck) narrows Go findings using the application call graph. This does not settle Python reachability. [Semgrep Supply Chain](https://semgrep.dev/docs/semgrep-supply-chain/overview) distinguishes reachable, unreachable and unanalysed findings for supported rules. | [Semgrep pricing](https://semgrep.dev/pricing) lists a free edition for up to ten contributors and paid tiers. Verify rule entitlement before use. The CLI licence alone grants no hosted feature. **Toolbox/medium**. |
| Fix or defer | Escalate a credibly exposed credential immediately. Prioritize reachable code with a supported fix. For an impossible version match, record exact manifest, advisory and evidence. | Make deferrals reversible with owner, expiry and a rescan on lockfile, environment or advisory change. Never auto-close a finding just because no call was seen. **Win/high** over chat-only prioritization. |

### A leak is a separate incident

[The original issue](https://github.com/someonee12345678-hue/apccs/issues/421) reported protection off. GitHub describes [automatic public secret scanning](https://docs.github.com/en/code-security/secret-scanning/introduction/about-secret-scanning) and [push protection](https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection). The [repository response](https://api.github.com/repos/someonee12345678-hue/Opencode-) did not expose effective settings here. **NOT CHECKED** for this repository. Keep protection and alerts under owner review. Use harmless fixtures for tests.

Follow [GitHub remediation guidance](https://docs.github.com/en/code-security/secret-scanning/working-with-secret-scanning-and-push-protection/remediating-a-leaked-secret). Disable the affected lane and revoke the exposed credential promptly through its issuer. Notify the owner at once. Route eligible work only through a clean, already authorized fallback. Where none exists, checkpoint and hold. The owner provisions a scoped replacement through secret storage. Restart consumers, confirm a minimal authorized operation succeeds, confirm the old grant is inactive and audit use since exposure. Remove exposed copies and review retention separately. A history edit cannot revoke a credential. Never send the value to a bot or retry it through a fallback.

## Repository evidence

Each row links to the project and the material checked. Dates in the table are GitHub push dates. The [ledger](../solutions/REPO_LEDGER_2026-12.csv) records the full timestamps and API requests. A push shows activity. Support may still be limited. No release means no published release returned.

| Need | Project · licence | Pushed · stars | Release | Evidence | Decision · added value over chat · reason |
|---|---|---|---|---|---|
| N30 | [google/osv-scanner](https://github.com/google/osv-scanner) · [Apache-2.0](https://github.com/google/osv-scanner/blob/main/LICENSE) | 2026-12-12 · 11,765 | [v2.7.1](https://github.com/google/osv-scanner/releases/tag/v2.7.1) | [README](https://github.com/google/osv-scanner/blob/main/README.md) · [`430e768d`](https://github.com/google/osv-scanner/commit/430e768dd0f01b7e6be839b95a4299d7ecd07ebd) [command.go](https://github.com/google/osv-scanner/blob/430e768dd0f01b7e6be839b95a4299d7ecd07ebd/cmd/osv-scanner/scan/source/command.go), [configuration.md](https://github.com/google/osv-scanner/blob/430e768dd0f01b7e6be839b95a4299d7ecd07ebd/docs/configuration.md) | Toolbox · win/high. Inventory and supported call analysis on a separate runner. Verify language support. |
| N30 | [golang/vuln](https://github.com/golang/vuln) · [BSD-3-Clause](https://github.com/golang/vuln/blob/master/LICENSE) | 2026-12-10 · 538 | [v1.1.4](https://github.com/golang/vuln/releases/tag/v1.1.4) | [README](https://github.com/golang/vuln/blob/master/README.md) · [`039e9e7f`](https://github.com/golang/vuln/commit/039e9e7ff8de846d324f0c5d818718b35cb10194) [run.go](https://github.com/golang/vuln/blob/039e9e7ff8de846d324f0c5d818718b35cb10194/internal/scan/run.go) | Toolbox · win/high. Prioritize called Go symbols. Does not cover the Python builder. |
| N33 | [sigstore/gitsign](https://github.com/sigstore/gitsign) · [Apache-2.0](https://github.com/sigstore/gitsign/blob/main/LICENSE) | 2026-12-12 · 1,142 | [v0.18.0](https://github.com/sigstore/gitsign/releases/tag/v0.18.0) | [README](https://github.com/sigstore/gitsign/blob/main/README.md) · [`d30817eb`](https://github.com/sigstore/gitsign/commit/d30817ebdb8298fefb8278990920e635859a6b25) [sign.go](https://github.com/sigstore/gitsign/blob/d30817ebdb8298fefb8278990920e635859a6b25/internal/commands/root/sign.go) | Toolbox · toolbox/medium. Keyless signing can identify a workload. Public log disclosure and identity setup need review. |
| N33 | [in-toto/in-toto](https://github.com/in-toto/in-toto) · [Apache-2.0](https://github.com/in-toto/in-toto/blob/develop/LICENSE) | 2026-08-27 · 1,065 | [v3.1.0](https://github.com/in-toto/in-toto/releases/tag/v3.1.0) | [README](https://github.com/in-toto/in-toto/blob/develop/README.md) · [`e352b43a`](https://github.com/in-toto/in-toto/commit/e352b43ad7cb8915d84c36d791aa61346152a0a3) [runlib.py](https://github.com/in-toto/in-toto/blob/e352b43ad7cb8915d84c36d791aa61346152a0a3/in_toto/runlib.py) | Copy idea · win/medium. Record materials and products for each step. Require an independent verifier. |
| N30 | [semgrep/semgrep](https://github.com/semgrep/semgrep) · [LGPL-2.1](https://github.com/semgrep/semgrep/blob/develop/LICENSE) | 2026-12-11 · 18,318 | [v1.189.0](https://github.com/semgrep/semgrep/releases/tag/v1.189.0) | [README](https://github.com/semgrep/semgrep/blob/develop/README.md) · [`b4c8eefe`](https://github.com/semgrep/semgrep/commit/b4c8eefe0266a513f5e159ea8bd9ab8a9e7f8fef) [run_scan.py](https://github.com/semgrep/semgrep/blob/b4c8eefe0266a513f5e159ea8bd9ab8a9e7f8fef/cli/src/semgrep/run_scan.py) | Toolbox · toolbox/medium. Separate LGPL CLI and rule licences from paid service features. Check reachability coverage. |

## Beyond what was asked

A weekly fake incident should produce one trace, one prompt alert and no diagnostic values, even if the backup fails and the first run repeats.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[golang/vuln](https://github.com/golang/vuln/commit/039e9e7ff8de846d324f0c5d818718b35cb10194) | last commit: 2026-12-10 | stable | BSD-3-Clause | Independent local prototype
[google/osv-scanner](https://github.com/google/osv-scanner/commit/189c07e5c1a6ba0d5587d7ff43e3f31acfb99812) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[in-toto/in-toto](https://github.com/in-toto/in-toto/commit/e352b43ad7cb8915d84c36d791aa61346152a0a3) | last commit: 2026-08-27 | stable | NOASSERTION | Independent local prototype
[semgrep/semgrep](https://github.com/semgrep/semgrep/commit/b4c8eefe0266a513f5e159ea8bd9ab8a9e7f8fef) | last commit: 2026-12-10 | stable | LGPL-2.1 | Independent local prototype
[sigstore/gitsign](https://github.com/sigstore/gitsign/commit/d30817ebdb8298fefb8278990920e635859a6b25) | last commit: 2026-12-07 | stable | NOASSERTION | Independent local prototype

## Build first

1. **N33 → [#422](https://github.com/someonee12345678-hue/apccs/issues/422).** Test the live deny rule against a contradictory worker configuration.
2. **N33 → [#423](https://github.com/someonee12345678-hue/apccs/issues/423).** Reconstruct a synthetic red merge with distinct author and merger. Reject a forged marker.
3. **N30 and N10 → [#421](https://github.com/someonee12345678-hue/apccs/issues/421).** Exercise the leak and backup drill before automating vulnerability dismissals.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Flag an outdated dependency against a test advisory

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
google/osv-scanner | N30 | Chat can propose steps from pasted text but cannot enforce permissions. | More correct completions | Excess prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
golang/vuln | N30 | Chat can propose steps from pasted text but cannot enforce permissions. | More correct completions | Excess prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
semgrep/semgrep | N30 | Chat can propose steps from pasted text but cannot enforce permissions. | More correct completions | Excess prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Identify a changed build artifact from its provenance

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
sigstore/gitsign | N33 | Chat can propose steps from pasted text but cannot enforce permissions. | More correct completions | Excess prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
in-toto/in-toto | N33 | Chat can propose steps from pasted text but cannot enforce permissions. | More correct completions | Excess prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
