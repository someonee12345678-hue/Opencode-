# M15 — GitHub Copilot Auto routing: candidate for the controller, and design input for the kids' interface

Issue: Opencode- #477. Checked 2026-12-12 against official GitHub/Microsoft pages only; every claim below carries its link and that date. Search snippets were not used as evidence.

## Decision first (main feature)

**Copilot is not a lane today** (Micah has no Copilot Pro account, 12 Dec 2026), and nothing here needs buying. The useful part is the **routing pattern**, which our controller should copy in plain code:

1. A **preference tier** per job (Efficiency / Balance / Intelligence), not a fixed model.
2. A **pool** of lanes the tier may pick from, bounded by policy (plan/admin rules there; our hard rules here — never OpenCode, no Gemini lane, legal never to DeepSeek-served models, kid profile stays Qwen4).
3. **Per-job routing** using job complexity plus live lane health/meter readings, re-decided at natural boundaries (job start, failure, hand-off) — not mid-job, because switching models mid-session loses the prompt cache and costs more (https://docs.github.com/en/copilot/tutorials/optimize-ai-usage, checked 2026-12-12).
4. **Charge follows the lane actually used**, so the meter/ledger must record which lane ran, not which tier was asked for.

If Micah later buys a plan, Copilot slots in as one more lane behind the same router (§4); the router design does not change.

## 1. Plans and cost — what is free, what is not

Billing changed on 2026-06-01: premium requests/multipliers are legacy (only existing annual Pro/Pro+ subscribers who stayed on legacy billing); current billing is usage-based **GitHub AI Credits, 1 credit = $0.01 USD**, priced by the selected model's input/output/cached tokens. Completions/next-edit suggestions do not consume credits and are unlimited on paid plans. (https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/what-changed-with-billing and https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing, checked 2026-12-12.)

| Plan | Price/month | Included AI credits/month | Auto | Cloud agent | SDK |
|---|---|---|---|---|---|
| Free | $0 USD | allowance exists, amount NOT CHECKED (docs give no number) | Yes — **Auto only**, no manual model choice | CONFLICTED in GitHub's own docs (below) | free-tier CLI use mentioned, limited |
| Pro | $10 USD | 1,500 (1,000 base + 500 flex) | Yes | Yes | subscription route |
| Pro+ | $39 USD | 7,000 (3,900 + 3,100 flex) | Yes | Yes | subscription route |
| Max | $100 USD | 20,000 (10,000 + 10,000 flex) | Yes | Yes | subscription route |
| Business | $19 USD/seat | 1,900/user, shared pool; overage $0.01/credit | Yes | Yes, org policy | subscription route |
| Enterprise | $39 USD/seat | 3,900/user, shared pool; overage $0.01/credit | Yes | Yes, enterprise/org policy | subscription route |

Sources: https://github.com/features/copilot/plans ; https://docs.github.com/copilot/get-started/plans ; https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing (all checked 2026-12-12). **CAD prices: NOT CHECKED** — official pages opened show USD only; no conversion made.

**What Free alone allows:** $0, no credit card, individual developers only; 2,000 completions/month; entry-level models through Auto only; limited chat/agent usage (exact caps NOT CHECKED — not stated numerically); Copilot CLI + app included; Chat in IDEs/GitHub/mobile; IDE Chat skills not available on Free; no 10% Auto discount. (Plans pages above, checked 2026-12-12.)

**Cloud agent on Free is contradicted by GitHub's own docs:** the plans page says "Copilot in the cloud is available on all plans, including Copilot Free" (https://docs.github.com/copilot/get-started/plans), while the individual-policies page says "Copilot cloud agent is available for all paid Copilot plans" (https://docs.github.com/en/copilot/how-tos/manage-your-account/manage-policies). Both checked 2026-12-12. **Do not design around Free cloud agent**; verify against the account toggle if it ever matters. Paid plans: cloud agent yes, subject to policy.

**10% Auto discount: verified for paid plans only**, on model costs using Auto in Copilot Chat or the cloud agent; usage is still charged at the selected model's rate minus 10%. Whether CLI/app surfaces get it: NOT CHECKED (current Auto page names only Chat/cloud agent; a legacy-multiplier page lists more surfaces). (https://docs.github.com/en/copilot/concepts/models/auto-model-selection, checked 2026-12-12.) Do not confuse with Copilot Fusion's separate 30% discount through 2026-12-31 (https://docs.github.com/en/copilot/tutorials/optimize-ai-usage, checked 2026-12-12).

**SDK:** GitHub-authenticated use needs a Copilot subscription (free tier of the CLI, limited usage, is mentioned); **BYOK needs no Copilot subscription** (§4). A plan-by-plan SDK matrix is NOT CHECKED — no official page opened enumerates it. (https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate, checked 2026-12-12.)

## 2. How Auto routes — documented, and not documented

Documented (https://docs.github.com/en/copilot/concepts/models/auto-model-selection, checked 2026-12-12):

- **Two systems:** one tracks real-time system health/availability, another evaluates task complexity; together they route to the "optimal model". Caveat: task optimization is stated GA in Copilot Chat on GitHub.com; the page does not say every Auto surface uses both systems identically.
- **Tiers are preferences, not pools:** Efficiency (cost), Balance (cost/quality/latency), Intelligence (quality). The same models stay available in each tier; even Intelligence may send a simple prompt to a smaller model. Charged by the model actually selected, whatever the tier.
- **Pool bounded by policy:** Auto excludes models unavailable in the plan, excluded by admin policy, excluded by data-residency/FedRAMP policy, excluded evaluation models, and locally/network-installed picker models. Available models may change over time. (Also https://docs.github.com/en/copilot/reference/ai-models/supported-models, checked 2026-12-12.)
- **Re-routing points:** per prompt/task, "along natural cache boundaries and large drifts in conversation complexity" — i.e. it can pick different models across prompts in one conversation, deliberately not every turn; no doc says it switches mid-response. Manual model change mid-chat is separately allowed (https://docs.github.com/en/copilot/how-tos/use-ai-models/change-the-chat-model?tool=vscode, checked 2026-12-12), but switching invalidates the prompt cache (optimize-ai-usage page above).
- **Fallback:** GPT-5.3-Codex is the LTS fallback if no other models are available (supported-models page above).
- Where the cloud agent has no model picker, Auto is used automatically; picker availability is limited to specified entry points (https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/changing-the-ai-model, checked 2026-12-12).

**Not documented** in the pages opened: the complexity-scoring formula, classifier features or thresholds; health metrics or fallback order beyond the LTS fallback; numeric cost/quality/latency weights per tier; per-tier preferred-model lists; definitions of "large drift" / "natural cache boundary" trigger values; any guarantee a given prompt/tier selects a named model. **So the pattern is copyable, the scoring is not — we write our own, in the open, which suits us better anyway.**

### The pasted model list, checked

Catalogue/pricing presence is not proof of Auto-pool membership: the supported-models page's Auto/Fusion table rows were not in the fetched text, so **exact Auto-pool membership per model is NOT CHECKED**. Verified in the current catalogue/pricing and/or cloud-agent picker (checked 2026-12-12):

- **MAI Code 2 / MAI Code 2 Flash: verified** (GA; $0.50/$2.50 and $0.05/$0.25 per 1M input/output tokens), plus MAI-Code-1.1-Flash. https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing?format=full
- **Claude: verified, many versions** (Haiku 4.5/5.5, Sonnet 4/4.6/5/5.5, Opus 4.8/5.5, Fable 5/5.1/5.2); cloud picker lists only Opus 5.5, Sonnet 5.5, Haiku 4.5/5.5. https://docs.github.com/en/copilot/reference/ai-models/model-comparison
- **GPT-5/GPT-6: verified as specific variants, not plain "GPT-5"/"GPT-6"** (GPT-5.3-Codex, 5.4 nano, 5.6 Luna/Sol, GPT-6 Astra/Luna/Sol, 6.1 Sol/Terra, 6.2 Astra/Sol, 6.3 Astra). Pricing page above.
- **Gemini 3/4: verified as Gemini 3.8 Flash; Gemini 4 Argon/Carbon/Hydrogen/Neon.** Cloud-model page above.
- **Grok 4: verified as Grok 4.5/4.6/4.7**, no plain "Grok 4". Pricing page above.
- **Kimi K3: verified in catalogue/pricing** (GA, $3.00/$15.00 per 1M) **but not in the opened cloud-agent picker list**, and open-weight models including Kimi K3 are disabled by default for enterprise default-enablement. "Kimi K3 is in the Auto pool" is **NOT CHECKED / not established**.

Legacy multipliers (annual legacy billing only; do not apply to AI-credits billing): MAI Code 2 = 1x, MAI Code 2 Flash = 0.33x, Claude Opus 4.8 = 27x, Auto = 10% off the multiplier. https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/model-multipliers-for-annual-plans (checked 2026-12-12.)

### Steering cheap vs strong (if a plan is ever bought)

- Cheap: Auto + Efficiency; narrow, well-scoped prompts; regular reasoning/context by default; new session per unrelated task; subagents on cheaper models; plan strong, implement cheap. (Auto page + optimize-ai-usage page above.)
- Strong: Auto + Intelligence, or pin a powerful model in the picker and raise reasoning only for complex tasks (more reasoning/context = more credits).
- Predictable: pin the exact model. Auto only biases preference and charges by whatever it picks; admin policy restricting the pool is the other bound.

## 3. Routing design for our controller (copy the pattern, no Copilot)

Lanes today: **Codex** (builder, metered — Codex meter job #476), **Muse** (`for-muse` research/build), **ChatGPT by hand** (Micah pastes), **DeepSeek via Kado** (research third backup, apccs #445, never legal, never kid data), **local Qwen4** (last backup; the kids' model). Never OpenCode in any lane; no Gemini lane (Micah, 12 Dec 2026). Copilot joins only if a plan is bought (§4).

Router inputs, all plain and reviewable:

- **Job score:** kind (research / build / audit / wording), size (files or questions touched), risk (control files, legal, kid profile), failures so far on this job.
- **Lane score:** meter reading (Codex meter; Muse/DeepSeek token ledger), health (last success/failure, 429s), cost class (free / allowance / paid-per-token), policy fit (legal? kid? secrets?).

Rules table (preference tier → behaviour):

| Tier | When | Pick | Escalate when |
|---|---|---|---|
| Efficiency | small, routine, repeatable (one-file checks, wording, card checks) | cheapest healthy lane that policy allows (DeepSeek research-only; Muse small jobs) | 1 failure or NOT CHECKED on a load-bearing claim → Balance |
| Balance | default research/build | Muse for research/audit, Codex for build while its meter is above the stop lines | 2 failures, or meter below stop line → next lane in chain, same tier |
| Intelligence | architecture, whole-system checks, anything touching control files or legal design | strongest lane (Muse critic / ChatGPT-by-hand for build), human tap where rules require | never auto-downgrade; if the strong lane is out, queue and say so |

Hard bounds the router may never cross (our version of Auto's policy exclusions): legal content never to DeepSeek-served models; kid profile always Qwen4, never a cheaper substitute; owner-only models/adapters never in any route; no lane gets secrets/case/personal data beyond its rules; never OpenCode; no Gemini lane.

Where the meters plug in: the router reads the same ledger the Codex meter writes (#476: 5-hour 80% / weekly 90% stop lines) plus the research token ledger (200M stop) before picking; a lane below its stop line is treated as unavailable, exactly like Auto excluding an unhealthy model — the job moves at once instead of failing first. Every routing decision is logged with job score, lane scores, tier and lane chosen, so a wrong pick is auditable and the rules table can be tuned. Re-route only at job boundaries (start, failure, hand-off), never mid-job — the cache lesson from §2.

## 4. Copilot as a future lane (only if Micah buys a plan)

Where it sits: a **build/research lane between Codex and Muse** for GitHub-repo jobs, because it works natively on issues/PRs; it does not replace the router, it is picked by it. Two shapes:

**Cloud agent (GitHub-hosted).** Available on all paid plans; Pro/Pro+/Max enabled by default, Business/Enterprise admin-enabled; assignable in all repos except managed-user-account repos and where disabled. (https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-via-the-api, checked 2026-12-12.) Setup, one line each:

1. Buy a plan: https://github.com/features/copilot/plans
2. Check repository access: profile picture → Copilot settings → Cloud agent → Repository access (All / Only selected / No repositories); features page https://github.com/settings/copilot/features (exact Cloud-agent deep link NOT CHECKED — docs give the click path only; https://docs.github.com/en/copilot/how-tos/manage-your-account/manage-policies, checked 2026-12-12).
3. Optional repo settings: repo Settings → Copilot → Cloud agent (validation tools, workflow-approval policy). https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/configuring-agent-settings (checked 2026-12-12; direct URL template NOT CHECKED).
4. Assign by REST: `POST /repos/{owner}/{repo}/issues/{n}/assignees` with `copilot-swe-agent[bot]` and optional `agent_assignment` (target_repo, base_branch, custom_instructions, custom_agent, model); public preview; verify enablement via GraphQL `suggestedActors` first. (API page above.)
5. Or agent tasks API: `POST https://api.github.com/agents/repos/{owner}/{repo}/tasks`, only `prompt` required; **omit `model` for Auto** (do not send `"auto"`); user-to-server tokens only. ⚠️ The REST reference says this endpoint is Business/Enterprise only, narrower than the how-to's "all paid plans" — Pro/Pro+ access to it is **NOT CHECKED / contradicted** (https://docs.github.com/en/rest/agent-tasks/agent-tasks, checked 2026-12-12).
6. Review flow: Copilot opens a draft PR, requests review on finish; `@copilot` mentions for changes (write access only); **the requester's approval does not count** toward required approvals; Actions do not run until a write-access user clicks "Approve and run workflows" — keep that approval on; disabling it can give unreviewed code Actions secrets. (https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/review-copilot-output and configuring-agent-settings above, checked 2026-12-12.) Stuck sessions time out after 1 hour; unassign/reassign to retry; internet access is firewall-limited by default (troubleshoot page, checked 2026-12-12).

**SDK (embedded/local).** `microsoft/copilot-sdk`, generally available, MIT, Python/TypeScript/Go/.NET/Java/Rust. Session takes `model: "auto"`; auth via signed-in user, OAuth GitHub App user token / fine-grained PAT (classic PAT not supported), env vars, server-to-server org policy, or BYOK. (https://github.com/microsoft/copilot-sdk and https://github.com/microsoft/copilot-sdk/blob/main/docs/getting-started.md and …/docs/auth/authenticate.md, checked 2026-12-12.)

**Free path worth noting:** BYOK needs no Copilot subscription and supports OpenAI-compatible endpoints including local Ollama/Foundry Local (`baseUrl` required, `apiKey` optional locally; providers: OpenAI, Azure/Foundry, Anthropic, Gemini experimental, Ollama/vLLM/LiteLLM via OpenAI-compatible; key-based only, no Entra/managed identity). So the SDK harness could front our own local Qwen4 at $0 — a candidate shell for the controller, to be judged against building our own plain router (§3), which stays the default: fewer moving parts, no dependency. (https://github.com/microsoft/copilot-sdk/blob/main/docs/auth/byok.md, checked 2026-12-12.)

## 5. Kids' interface (design input only, no build)

Per-task routing for each kid profile should show **who is helping and why, in plain words** — e.g. "Qwen is helping with this one because it's a thinking-hard question" — never model jargon, tier names, token counts or costs. Rules:

- **Qwen4 stays the kids' model, always** — routing for a kid profile never substitutes a cheaper or different model; if Qwen4 is unavailable, the interface says the helper is resting and offers to wait or ask a grown-up, it does not silently switch.
- Show one helper at a time with a stable name/face per profile; a change of helper (if ever allowed by Micah) is announced before it happens, in words the child already knows.
- Hide: meters, credits, failures/retries, lane names, anything about other profiles. Explain, when asked "why": one short honest sentence about the kind of job, nothing about cost.
- The two profiles can differ in wording/reading level, never in which model serves them or in safety rules.
- A parent view (Micah only) shows the real routing log from §3; the kid view is a translation of it, not a separate system.

## NOT CHECKED (plainly)

- CAD pricing (official pages show USD only); exact Free AI-credit allowance and chat/agent caps; 10% Auto discount on CLI/app surfaces; exact Auto-pool membership per model (supported-models table rows not in fetched text); cloud agent on Free (GitHub docs conflict); agent-tasks API on Pro/Pro+ (docs conflict); exact deep links for Copilot-settings Cloud agent subpage and repo Copilot settings; this account's actual Copilot entitlement; any live assignment/task run; microsoft.ai MAI Code 2 posts (not needed — GitHub pricing/docs already verify the models).

## Map

Row N39 on #411 was already added as "🔄 this issue" per the issue text; this file is the M15 result for that row. Folds into N38/N38a (#411) and B1 #460 item M14.

AUDIT_LOG_MUSE line: 2026-12-12 Opencode- #477 M15 Copilot Auto routing research done; file research/muse/M15_COPILOT_AUTO_ROUTING_2026-12.md in draft PR (link in issue reply); tokens estimated in reply.
