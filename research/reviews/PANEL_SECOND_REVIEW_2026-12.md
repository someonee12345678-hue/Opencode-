**Self-review notice:** Copilot authored all six reviewed pull requests. This is a self-review; requirements were checked strictly against the closed job issues and owner rules, not inferred intent.

Reviewed the merged code on `main` at `99d7a5fdfbe1a2c326a5cdcc69d6eebba03af116` (merge of #619). Paths and line numbers below refer to `/home/runner/work/Opencode-/Opencode-`.

## PR #599 — Router, capability register, envelope, ledger (issue #598)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Validate `adapter/1`, required fields/version, and kid-safe lane selection. | **MET** | Envelope fields, version, UUIDs, privacy, payload size and timestamps are validated; kid envelopes must target the laptop and the router only selects laptop lanes explicitly marked kid-safe. `/home/runner/work/Opencode-/Opencode-/panel/envelope.py:26-70`; `/home/runner/work/Opencode-/Opencode-/panel/router.py:27-45`. |
| 2. Evidence-backed lane register; unknown cells remain unknown; required lanes off; Qwen paste-only. | **MET** | Unsupported code cells for Folder Agent, DeepSeek web, Qwen web and phone Qwen are now `unknown` (regression test at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_panel.py:48-67`). The capability map identifies Folder Agent and DeepSeek web code as unknown and limits OLMo evidence to its documented weak cells: `/home/runner/work/Opencode-/Opencode-/research/architecture/CAPABILITY_MAP_2026-12.md:56-70`. OpenCode, Gemini and DeepSeek are off; Qwen Paste is non-automatic and marked paste-only: `/home/runner/work/Opencode-/Opencode-/panel/register.json:37-118`. Muse is on for report/review only as explicitly required later by issue #614; that later requirement supersedes #598's initial Muse-off seed: `/home/runner/work/Opencode-/Opencode-/panel/register.json:155-163`. |
| 3. Skip off/unknown/weak lanes, take backups, report stalls, and use the shared cost/quality routing math. | **MET** | Eligibility rejects off/unknown/weak and privacy-ineligible lanes; retry/fallback logs failures and returns `stalled` when no candidate remains. Measured candidates call the shared `cascade_estimate` and start with the lowest-cost candidate; failed quality checks continue the cascade. `/home/runner/work/Opencode-/Opencode-/panel/router.py:27-45,91-101,104-105,164-186`; `/home/runner/work/Opencode-/Opencode-/panel/router.py:11-17`. A queued adapter result now remains queued rather than being reported as done; see PR #607. |
| 4. Append-only JSONL routing/failure ledger without task content. | **MET** | Appends decision metadata only, including event, lane, task kind, privacy, reason and next action. `/home/runner/work/Opencode-/Opencode-/panel/ledger.py:1-23`. |

## PR #607 — Adapter layer (issue #601)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Provide the common interface and OpenAI-compatible, GitHub issue, folder-drop and MCP adapters. | **MET** | Interface validates envelopes and logs fixed failure metadata: `/home/runner/work/Opencode-/Opencode-/panel/adapters/base.py:14-40`. Surface implementations: `/home/runner/work/Opencode-/Opencode-/panel/adapters/openai_http.py:22-57`; `/home/runner/work/Opencode-/Opencode-/panel/adapters/github_issue.py:6-22`; `/home/runner/work/Opencode-/Opencode-/panel/adapters/folder_drop.py:12-40`; `/home/runner/work/Opencode-/Opencode-/panel/adapters/mcp_client.py:6-19`. |
| 2. Enforce public-only GitHub issue handoff and bounded, plain folder handoffs. | **MET** | GitHub rejects non-public or unresolved-reference jobs; folder handoff validates the request against the configured character limit, writes it verbatim, and prevents conflicting replay. `/home/runner/work/Opencode-/Opencode-/panel/adapters/github_issue.py:11-22`; `/home/runner/work/Opencode-/Opencode-/panel/adapters/folder_drop.py:19-40`. |
| 3. Log adapter failures so the router can take over; asynchronous jobs must not appear complete. | **MET; defect fixed** | Adapter errors return `failed` and router fallback is exercised with fakes. A GitHub adapter's `queued` result had been wrapped as router `done`; the router now returns `queued` with the lane/result, and the controller retains that queue state. `/home/runner/work/Opencode-/Opencode-/panel/router.py:164-183`; regression tests: `/home/runner/work/Opencode-/Opencode-/panel/tests/test_panel.py:260-265` and `/home/runner/work/Opencode-/Opencode-/panel/tests/test_controller.py:183-189`. |
| 4. Explain how to add a surface and test adapters without network access. | **MET** | Instructions require routing through `Router`, safe/idempotent integrations and fake-backed tests; adapter tests use fake clients and callbacks. `/home/runner/work/Opencode-/Opencode-/panel/adapters/README.md:3-17,64-73`; `/home/runner/work/Opencode-/Opencode-/panel/tests/test_adapters.py:22-50,71-112`. |

## PR #609 — Controller service (issue #602)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Persist one queue and send jobs through the router. | **MET** | Private, single-writer SQLite state; submissions are validated and idempotent; `run_queue` routes queued jobs. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:62-113,119-143,213-265`. |
| 2. Send 30-second heartbeats and show unseen/silent nodes grey. | **MET** | Heartbeats are emitted immediately and every 30 seconds; signatures and monotonic counters are checked; unseen or silent nodes are grey. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:22-23,50-58,266-324`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_controller.py:75-91,104-115`. |
| 3. Hold destructive actions for verified owner approval; ordinary jobs do not wait. | **MET** | Destructive control jobs enter approval, and decisions require the injected verifier. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:24-31,119-160`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_controller.py:63-103`. |
| 4. Regenerate usage page from lane sources, otherwise say unknown. | **MET** | Each lane starts as unknown; only validated source readings replace it. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:346-362`; test at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_controller.py:158-165`. |
| 5. Show 24-hour stalls and alert when routing immediately stalls. | **MET; defect fixed** | Stale jobs/nodes enter `stalled()` at 24 hours. Previously a no-capable-lane routing result became blocked without an immediate notifier call; it now alerts on the first stalled transition and deduplicates repeat notices. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:168-184,213-271,332-344,372-378`; test at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_controller.py:167-181`. |
| 6. Run in background, restart the worker and keep state tidy without opening chats. | **MET** | Supervisor restarts its worker after exit; maintenance prunes terminal envelopes and rewrites usage state. `/home/runner/work/Opencode-/Opencode-/panel/controller.py:364-423`. |

## PR #610 — API and data contract (issue #606)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Provide nodes, queue, lanes, approvals, usage, stalled, logs and events endpoints. | **MET** | GET dispatch covers the requested data endpoints and `/v1/events`; schemas describe their responses. `/home/runner/work/Opencode-/Opencode-/panel/api.py:470-509`; `/home/runner/work/Opencode-/Opencode-/panel/api/openapi.yaml:16-179`. |
| 2. Serve OpenAPI schemas and fictional fixtures; keep child content out of the API. | **MET** | Contract and fixtures are present. Logs redact kid records; morning-report filters kid jobs and uses the redacted log path. `/home/runner/work/Opencode-/Opencode-/panel/api/openapi.yaml:239-515`; `/home/runner/work/Opencode-/Opencode-/panel/api.py:298-403`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_api.py:162-223,267-328,351-369`. |
| 3. Require a paired token for writes and bind to localhost by default. | **MET** | Approval writes use constant-time token comparison; the server defaults to loopback. `/home/runner/work/Opencode-/Opencode-/panel/api.py:511-545,582-585`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_api.py:55-68,112-148`. |
| 4. Emit SSE changes and enforce bounded log-tail/input validation. | **MET** | Snapshot changes notify subscribers, SSE is served, and request parameters are validated. `/home/runner/work/Opencode-/Opencode-/panel/api.py:136-155,470-493`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_api.py:81-110,237-252`. |

## PR #616 — Muse review fallback (issue #614)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Review order Codex → ChatGPT → Muse → owner; three-hour timeout; bind verdict to request/head/lane; no self-review or Muse fix round. | **MET** | Review order and timeout are explicit; verdicts must match request ID, head and lane; `_process_review` excludes the PR author and the fixer before selecting a reviewer. Muse failure requests a Codex fix, never a Muse fix. `/home/runner/work/Opencode-/Opencode-/phone/phone_runner.py:146-154,2212-2247,2483-2550,2600-2700`; tests at `/home/runner/work/Opencode-/Opencode-/phone/test_phone_runner.py:4664-4740`. |
| 2. Count Muse review requests as Muse work and notify once after three working hours without pickup. | **MET** | Review lane is recognized from the owner request; timeout uses working minutes and a keyed notice to avoid repeats. `/home/runner/work/Opencode-/Opencode-/tools/muse_feeder.py:216-230,553-581`; tests at `/home/runner/work/Opencode-/Opencode-/tools/test_muse_feeder.py:207-244`. |
| 3. Set Muse on for report only, all other capabilities unknown, non-automatic; ChatGPT backup Muse. | **MET** | `/home/runner/work/Opencode-/Opencode-/panel/register.json:26-33,155-163`; backup-chain test at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_panel.py:38-58`. |
| 4. Cover timeout handoff, valid Muse verdict, owner timeout and no Muse fix round. | **MET** | Focused tests cover these cases at `/home/runner/work/Opencode-/Opencode-/phone/test_phone_runner.py:4664-4740`. |

## PR #617 — Six screens and morning report (issue #615)

| Requirement | Finding | Evidence |
|---|---|---|
| 1. Add morning report using controller/ledger metadata; redact child records; include jobs, PRs, scrape results, failures and stalls. | **MET; defect fixed** | PR and scrape metadata had been permanently `null`. The GitHub adapter now records public PR number/time, and completed scrape jobs add only a reference/status event (never result content). The report deduplicates ledger events and filters kid privacy; unavailable ledger sources remain `null`. `/home/runner/work/Opencode-/Opencode-/panel/adapters/github_issue.py:18-33`; `/home/runner/work/Opencode-/Opencode-/panel/controller.py:254-270`; `/home/runner/work/Opencode-/Opencode-/panel/api.py:331-403`; `/home/runner/work/Opencode-/Opencode-/panel/api/openapi.yaml:239-275`; fixture `/home/runner/work/Opencode-/Opencode-/panel/api/fixtures/morning-report.json:1-38`; tests at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_api.py:267-328,343-369`. |
| 2. Build six tabs, read their endpoints, refresh live, and protect approval writes with the paired token. | **MET** | Six tabs are present; refresh selects live endpoints or fixtures; SSE and periodic refresh update the page; approval requests include the token. `/home/runner/work/Opencode-/Opencode-/panel/ui/index.html:16-42`; `/home/runner/work/Opencode-/Opencode-/panel/ui/app.js:3-7,43-60,108-162`. |
| 3. Phone-readable and served on Termux localhost; grey for unseen nodes. | **MET** | Viewport and wrapping layout support phone widths; API defaults to localhost; grey health is rendered distinctly. `/home/runner/work/Opencode-/Opencode-/panel/ui/index.html:4-8`; `/home/runner/work/Opencode-/Opencode-/panel/ui/theme.css:1-22`; `/home/runner/work/Opencode-/Opencode-/panel/ui/app.js:24-34`; `/home/runner/work/Opencode-/Opencode-/panel/api.py:548-565`. |
| 4. Keep neutral, system-font styling in one CSS file. | **MET** | All styling is in the single neutral system-font stylesheet. `/home/runner/work/Opencode-/Opencode-/panel/ui/theme.css:1-22`. |
| 5. Sample switch loads fixtures and disables writes. | **MET** | Sample mode loads the fixture route and disables approval writes; the server serves only the allowlisted fixtures. `/home/runner/work/Opencode-/Opencode-/panel/ui/app.js:43-45,108-120`; `/home/runner/work/Opencode-/Opencode-/panel/api.py:419-434`; test at `/home/runner/work/Opencode-/Opencode-/panel/tests/test_api.py:254-265`. |

## Cross-cutting owner rules checked across all six

- **Fallback and visibility:** router failures go to eligible backups; no eligible lane returns a logged stalled result and now triggers an immediate controller notice. ChatGPT review failures/timeouts advance to Muse; Muse timeout hands to the owner.
- **Child/privacy boundaries:** private jobs require references rather than inline payload; GitHub handoff accepts public jobs only. API responses omit job payloads, kid logs are redacted, and morning-report filtering excludes kid jobs. See `/home/runner/work/Opencode-/Opencode-/panel/controller.py:119-143`; `/home/runner/work/Opencode-/Opencode-/panel/adapters/github_issue.py:11-13`; `/home/runner/work/Opencode-/Opencode-/panel/api.py:298-403`.
- **Provider and lane policy:** OpenCode, Gemini and DeepSeek are off; router excludes Google for non-public jobs and DeepSeek for legal work. Qwen is manual/paste-only and is never automatically sent. `/home/runner/work/Opencode-/Opencode-/panel/register.json:37-118,145-163`; `/home/runner/work/Opencode-/Opencode-/panel/router.py:39-45`.
- **Public-repository hygiene:** no real case content or personal data was added; the changed source/tests use fictional values. The changed paths were secret-scanned before commit.

Validation: `python -m pytest panel/tests phone/test_phone_runner.py tools/test_muse_feeder.py -q` — **527 passed, 109 subtests passed**.

REVIEW VERDICT: PASS — PR #599
REVIEW VERDICT: PASS — PR #607
REVIEW VERDICT: PASS — PR #609
REVIEW VERDICT: PASS — PR #610
REVIEW VERDICT: PASS — PR #616
REVIEW VERDICT: PASS — PR #617
