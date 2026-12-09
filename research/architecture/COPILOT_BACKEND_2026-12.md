# COPILOT BACKEND 2026-12 — GitHub Copilot as a back end for APCCS and the UCLRCDE critic

FOR: Micah · FROM: OpenCode (research) · ABOUT: issue #200 — every way software can drive Copilot, what the terms allow, what it costs (including whether a bigger context costs more), how long caches and memory live, context limits and summarization loss, data terms including Canada, rate limits, Copilot as a critic on non-code, the APCCS builder lane versus OpenCode, and a fit diagram.

Every fact below is linked and **date-checked 2026-12-09**. `VERIFIED` = the linked page said it on that date. `NOT FOUND` = the page did not publish it, so this file does not guess. Prices are USD.

**Corrections to existing repo notes.** `PROVIDER_SWEEP_2026-12.md` says "the Copilot SDK only embeds its own agent runtime." The SDK is actually a JSON-RPC client that drives the Copilot CLI; it is not a hosted model endpoint ([SDK/CLI compatibility](https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility), 2026-12-09). The rest of that note stands: there is no public plain-inference API, and GitHub Models is retired. This file is the #200 deep dive that supersedes the Copilot rows in the older tool sweeps.

---

## 0. Recommendation table (short answer)

| Question | Answer | Evidence |
|---|---|---|
| Can software drive Copilot? | Yes: CLI `-p`, SDK, coding agent, code review, and Actions agentic workflows. MCP supplies tools; GitHub Models is gone. | §1 |
| Can Micah's APCCS use it as a builder? | Yes, as an extra PR-gated lane on Micah's own seat, alongside OpenCode. Not as the default free lane. | §9 |
| Can UCLRCDE use it for other users? | No on Micah's seat. AUP §6 forbids reselling the Service. Use Microsoft Foundry/Azure tokens for a product. | §2, §9 |
| Does bigger context cost more per request? | Yes now: billing is per token in AI credits, with long-context tiers. The flat "one premium request" model is legacy annual billing only — but its multipliers and $0.04 overage are published. | §3 |
| Cheap? | Pro $10 gives 1,500 credits = $15 of usage ≈ 51 mixed UCLRCDE questions, or ~493 cheap-model questions. Business/Enterprise give 1× per seat. | §3 |
| Do caches/memory expire? | Caches and memory: yes. Caches lapse after inactivity ("just a few minutes" for some models). Memory defaults to 90 days (7–180 for repo facts). Spaces, repository indexes and custom instructions: no published expiry — they last until you delete or edit them. | §4 |
| Context + summarization loss? | A 1M-token extended context is published for named models (VS Code and Copilot CLI only). Compaction starts ~80%; "some detail is inevitably lost"; it is irreversible. Keep quotes outside the model. | §5 |
| Safe for private Canadian legal text? | Not by default. Copilot data is stored outside your region by default; Canada is not a data-residency region. | §6 |
| Rate limits? | They exist for fairness and abuse control; **numeric limits are NOT FOUND**. | §7 |
| Critic on non-code? | Code review reads any language but is code-tuned and excludes some file types. For legal quote-checking, use a plain model call, not code review. | §8 |
| Fit? | Diagram in §10. | §10 |

**One sentence:** Copilot is a usable second builder lane for Micah's own APCCS through the CLI/SDK, but it is not a compliant back end for a product for other people, and it is not the right tool for quote-by-quote legal criticism.

---

## 1. Every way software drives Copilot (item 1)

| Path | How software uses it | Inputs → outputs | Unattended? | Best for | Limits | Source |
|---|---|---|---|---|---|---|
| **Copilot CLI (non-interactive)** | `copilot -p "..."`; `--output-format json`; `--allow-tool`; `--no-ask-user`; `COPILOT_GITHUB_TOKEN` | prompt + flags on stdin → stdout text or JSONL | Yes; `--no-ask-user` and `--allow-tool` cut prompts | Scripts, CI, one-shot jobs, the APCCS builder lane | Needs a Copilot-authenticated token; spends credits; per-run flags | [CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference) |
| **Copilot SDK** | Library (Node/Python/Go/.NET/Java) that talks JSON-RPC to the CLI; custom tools/agents, streaming, BYOK `provider` | app messages/tool calls → JSON-RPC to local CLI → streamed events | Yes, inside a host app | Embedding an agent in an app | Drives the CLI, not a hosted model API; deny-by-default permissions | [SDK/CLI compatibility](https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility) |
| **Coding agent (cloud)** | Assign/mention an issue; it works in a sandbox or Actions and opens a PR | issue/PR comment/assignment → commits + PR | Yes (async, cloud) | Repo tasks, not tight loops | Max 59 minutes; one branch, one PR | [Copilot on GitHub](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |
| **Code review** | Request Copilot as a reviewer on a PR | PR diff or IDE selection → review comments | Yes on PRs (requested reviewer) | Diff review, second-bot verdicts | Code-tuned; model auto-selected; some files excluded | [Code review](https://docs.github.com/en/copilot/concepts/agents/code-review) |
| **Actions agentic workflows / automations** | Natural-language task files that run as Actions, or scheduled repo automations | task file or schedule → Actions run + commits/PR | Yes (event/schedule) | Scheduled triage / release work | Runs in Actions; same agent limits | [Copilot on GitHub](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |
| **MCP servers** | Supply tools/context to the agent | tool calls → tool results handed to the agent | N/A (supplies tools, not a driver) | Reading issue trackers, docs, services | Input to the agent, not a model endpoint | [Code review](https://docs.github.com/en/copilot/concepts/agents/code-review), [SDK](https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility) |
| **GitHub Models** | Old playground / catalog / inference API | — | — | — | **Retired 2026-07-30**; inference API and BYOK gone | [Changelog](https://github.blog/changelog/2026-07-30-github-models-is-now-retired/) |
| **Copilot Extensions** | Old GitHub App / chat surface | — | — | — | **NOT FOUND / not re-checked this pass** | — |
| **Azure AI Foundry (Microsoft Foundry)** | Not a Copilot surface; a separate hosted model/agent platform. Use it as the product-path alternative for other users | prompts/tools via the Foundry API or SDK → completions/tool results | Yes (hosted API) | Product back end for other users; not a Copilot seat | Separate paid Azure account; not Copilot billing or Copilot's AUP | [What is Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry) |

Notes:
- The CLI prints model output as JSONL with `--output-format json`; `-p` runs a prompt non-interactively ([CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference), 2026-12-09).
- `COPILOT_GITHUB_TOKEN` is the highest-precedence auth token ([CLI programmatic reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference), 2026-12-09).
- The SDK's `provider` config is BYOK support ([SDK/CLI compatibility](https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility), 2026-12-09).
- There is **no public plain Chat-Completions endpoint** on Copilot for a third-party product; the SDK talks to the local CLI over JSON-RPC ([SDK/CLI compatibility](https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility), 2026-12-09).
- **Azure AI Foundry (now Microsoft Foundry)** is listed in the issue but is **not** a way to drive Copilot; it is the separate paid model/agent platform used for the product path in §2 and §9 ([What is Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry), 2026-12-09).

---

## 2. What the terms allow (item 2)

| Rule | Text / effect | Source |
|---|---|---|
| No resale | Must not "reproduce, duplicate, copy, sell, resell or exploit any portion of the Service" without written permission | [AUP §6](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) |
| No bulk automation | Forbids "automated excessive bulk activity" and excessive automated load | [AUP §4](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies), [AUP §9](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) |
| Fair-share rate limits | Rate limits are for "fair access" and abuse protection | [Usage limits](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/usage-limits) |
| Individual training | Free/Pro/Pro+/Max interaction data may train models unless opted out | [GitHub blog](https://blog.github.com/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/), [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting) |
| Business/Enterprise | GitHub "does not use Copilot Business or Copilot Enterprise customer data to train" | [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting) |
| No external serving on Fable | Fable users "may not make the model endpoints or outputs available externally" | [Supported models](https://docs.github.com/en/copilot/reference/ai-models/supported-models) |

**Reading.** Driving Copilot CLI/SDK for *Micah's own* repos on *Micah's own seat* is ordinary use. Wrapping Micah's Copilot seat as the model back end of a service other people use is the case §6 forbids — "resell or exploit" — not a rate-limit question. The product path is a paid provider account (Microsoft Foundry/Azure, OpenAI, Anthropic, Google), not a seat.

---

## 3. Billing and "does bigger context cost more per request?" (item 3)

**Current model: usage-based AI credits.** "1 AI credit = $0.01 USD"; every interaction bills input, output, and cached tokens at the model's per-token rate ([Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), [Billing](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing), 2026-12-09). Code completions are not billed in credits ([Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), 2026-12-09). A flat per-request fee is not the current individual model; "request-based billing" survives only as a legacy path for existing annual Pro/Pro+ plans ([Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), 2026-12-09).

### 3a. Plan allowances

| Plan | Price / mo | Base credits | Flex | Total credits | Dollar value |
|---|---|---|---|---|---|
| Pro | $10 | 1,000 | 500 | 1,500 | $15 |
| Pro+ | $39 | 3,900 | 3,100 | 7,000 | $70 |
| Max | $100 | 10,000 | 10,000 | 20,000 | $200 |
| Business | $19/seat | — | — | 1,900 | $19 |
| Enterprise | $39/seat | — | — | 3,900 | $39 |
| Free / Student | Free | an allowance | — | **NOT FOUND (number)** | — |

Sources: [Billing allowance table](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing), [Plans](https://docs.github.com/en/copilot/get-started/plans), 2026-12-09. Base credits are used first, then flex ([Billing](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing), 2026-12-09). Credits reset monthly and do not carry over ([Billing](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing), 2026-12-09).

### 3b. Selected per-token rates (Copilot's own tables)

| Model | Threshold | Input /M | Cached /M | Output /M |
|---|---|---|---|---|
| Claude Haiku 5.5 | ≤100K | $0.10 | $0.01 | $0.50 |
| Claude Haiku 5.5 | >100K | $0.50 | $0.05 | $2.50 |
| Claude Sonnet 5.5 | — | $2.00 | $0.10 | $10.00 |
| Claude Opus 5.5 | — | $4.00 | $0.20 | $20.00 |
| GPT-6 Luna | ≤272K | $0.10 | $0.01 | $0.50 |
| GPT-6 Luna | >272K | $0.20 | $0.02 | $0.75 |
| GPT-6.1 Terra | ≤272K | $1.00 | $0.05 | $5.00 |
| GPT-6.2 Astra | ≤272K | $8.00 | $0.40 | $40.00 |
| Gemini 3.8 Flash | — | $0.75 | $0.075 | $3.75 |
| Gemini 4 Carbon | — | $4.00 | $0.20 | $20.00 |

Source: [Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), 2026-12-09. Long-context tiers are documented as "extended capabilities and longer context windows" and apply above the listed thresholds ([same page](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), 2026-12-09).

Two pricing caveats: (1) OpenAI's GPT-5.6 Luna/Sol and GPT-6/6.1/6.2 models **and all Anthropic models** also bill a separate **cache write** rate (GPT-6 Luna $0.125/M, Claude Haiku 5.5 $0.125/M, Claude Sonnet 5.5 $2.50/M) in addition to cached input; Google, xAI and Microsoft models publish no cache-write column. (2) Gemini 3.8 Flash's $0.75 input / $3.75 output is **promotional through 2026-12-31 only** ([same page](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing), 2026-12-09).

### 3c. The direct answer

**Yes — under current billing a bigger prompt costs more, and crossing a long-context threshold raises the rate for the whole request.** Example: a 216,000-token UCLRCDE question on Claude Haiku 5.5 is above 100K, so it prices at $0.50/$2.50, not $0.10/$0.50. The old "one premium request regardless of size" behaviour is the legacy request-based model, not today's individual billing.

### 3d. Cost of one UCLRCDE question on Copilot

Using the `CASELAW_COST_2026-12.md` reference volume — 216,000 input / 17,500 output tokens per question (`research/tools/CASELAW_COST_2026-12.md` §4a) — and Copilot's rates:

| Setup | Math | Cost |
|---|---|---|
| All GPT-6 Luna (≤272K) | 216k×$0.10 + 17.5k×$0.50 | **$0.0304** |
| All Claude Haiku 5.5 (>100K tier) | 216k×$0.50 + 17.5k×$2.50 | **$0.1518** |
| All Gemini 3.8 Flash | 216k×$0.75 + 17.5k×$3.75 | **$0.2276** |
| All Claude Sonnet 5.5 | 216k×$2.00 + 17.5k×$10 | **$0.6070** |
| **Mixed best-of-breed** (Haiku 5.5 steps 1/2/4; Gemini 3.8 Flash step 5 + 7; Opus 5.5 step 6) | per-step, as CASELAW_COST | **$0.2936** |

The mixed figure matches `CASELAW_COST_2026-12.md` to the cent on input/output list rates. It assumes uncached input: OpenAI GPT-6-family and every Anthropic model also bill a **cache write** that the reference cost does not add, so a cached-prefix run can differ (rates in the caveat under §3b). Also note Gemini 3.8 Flash's rate is promotional through 2026-12-31. **DeepSeek is not in Copilot's model list**, so the cost-first DeepSeek mix in `CASELAW_COST` cannot be reproduced here; GPT-6 Luna is Copilot's cheapest analogue.

### 3e. How many questions a plan buys

| Plan | Credits (= $, at $0.01/credit) | Mixed $0.2936 | Cheap $0.0304 | Haiku $0.1518 |
|---|---|---|---|---|
| Pro | 1,500 | ~51 | ~493 | ~99 |
| Pro+ | 7,000 | ~238 | ~2,303 | ~461 |
| Max | 20,000 | ~681 | ~6,579 | ~1,318 |
| Business | 1,900 | ~65 | ~625 | ~125 |
| Enterprise | 3,900 | ~133 | ~1,283 | ~257 |

The Credits column is **dollars of usage**, not question counts: 1 credit = $0.01, so Pro's 1,500 credits are $15.00 and buy ~51 mixed questions — not 1,500. Business/Enterprise credits are per seat. No LegalBench score is published for these 2026 models, so the cheap rows are a cost comparison, not an accuracy claim (`research/tools/CASELAW_COST_2026-12.md` §2).

### 3f. Legacy request-based billing (existing annual Pro/Pro+ only)

GitHub moved to usage-based billing on 2026-06-01. These figures apply **only** to Pro/Pro+ subscribers who stayed on an existing annual plan under the legacy premium-request model; they do not apply to current usage-based billing.

| Model | Premium-request multiplier |
|---|---:|
| Claude Haiku 4.5 | 0.33 |
| Claude Sonnet 4.6 | 9 |
| Claude Opus 4.8 | 27 |
| GPT-5.3-Codex | 6 |
| MAI-Code-1.1-Flash | 0.25 |
| MAI Code 2 | 1 |
| MAI Code 2 Flash | 0.33 |
| Copilot code review | 13 |

- Monthly allowance: Copilot **Pro 300 premium requests**, **Pro+ 1,500 premium requests**.
- Overage: additional requests cost **$0.04 each**; unused requests do not carry over.
- Auto model selection gets a 10% discount (for example, 1× bills at 0.9×).
- If Pro/Pro+ runs out, the included models continue for the rest of the month, subject to rate limiting.

Sources: [model multipliers for annual plans (legacy)](https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/model-multipliers-for-annual-plans), [requests in Copilot (legacy)](https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/copilot-requests), 2026-12-09.

---

## 4. Caching, memory, and retention expiry (item 4)

| Store | Lifetime / trigger | What resets it | Source |
|---|---|---|---|
| Prompt cache | Expires after inactivity; "for some models it can be just a few minutes" | Re-use before expiry; same model and settings | [Optimize usage](https://docs.github.com/en/copilot/tutorials/optimize-ai-usage) |
| Cache invalidation | Model switch, pause, reasoning/tool/MCP change | — | [Optimize usage](https://docs.github.com/en/copilot/tutorials/optimize-ai-usage) |
| Cached price | "cached tokens are typically billed at 10% of the normal input price" | — | [Optimize usage](https://docs.github.com/en/copilot/tutorials/optimize-ai-usage) |
| `/compact` and cache | "Compaction does not guarantee cache reuse" | — | [Optimize usage](https://docs.github.com/en/copilot/tutorials/optimize-ai-usage) |
| Copilot Memory (repo facts) | "The default expiry period is 90 days" | An upvote resets it; retrieval does not | [Memory](https://docs.github.com/en/copilot/concepts/prompting-and-context/copilot-memory) |
| Copilot Memory (config) | "any value between 7 and 180 days" | Org / enterprise setting | [Memory](https://docs.github.com/en/copilot/concepts/prompting-and-context/copilot-memory) |
| Memory in programmatic CLI | Off by default; `--enable-memory` per run | Flag | [Memory](https://docs.github.com/en/copilot/concepts/prompting-and-context/copilot-memory), [CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference) |
| Copilot Spaces / knowledge bases | No expiry published; sources "stay in sync as your project evolves" until you delete the space or remove a source | Deleting the space/source; sharing changes | [Spaces](https://docs.github.com/en/copilot/concepts/prompting-and-context/spaces) |
| Repository indexing / embeddings | Built automatically; updated "within seconds" of a new conversation; "no limit to how many repositories you can index"; no expiry published | Re-index on change; deleting the repo or excluding content | [Indexing repositories](https://docs.github.com/en/copilot/concepts/context/repository-indexing) |
| Custom instructions | Sent "with every chat message"; no expiry published — lasts until you edit or delete the file/setting | Edit/delete the file or setting | [Custom instructions](https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions) |
| Session/chat data, IDE/CLI | "GitHub doesn't keep prompts and suggestions by default" | — | [MS Learn: Copilot data](https://learn.microsoft.com/en-us/training/modules/introduction-prompt-engineering-with-github-copilot/4-github-copilot-data) |
| Session/chat data, GitHub.com/Mobile | "keeps them for up to 28 days by default" | — | [MS Learn](https://learn.microsoft.com/en-us/training/modules/introduction-prompt-engineering-with-github-copilot/4-github-copilot-data), [Copilot on GitHub](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |
| Cloud-sandbox session data | "retained for the life of the account" | Account deletion | [Copilot on GitHub](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |

**Reading Micah's cache observation.** The docs do not say the cache never expires; they say it expires after inactivity, sometimes in minutes. A warm shared prefix can look permanent because it is re-used quickly, but it is not a durable cache. Pin the model and leave reasoning/tools/MCP unchanged to keep hits; do not rely on a long pause staying cached. By contrast, Spaces, repository indexes and custom instructions have **no published expiry**: they persist until you delete/edit them or their source changes, which is why those can look like they "never expire."

---

## 5. Context window and summarization loss (item 5)

| Fact | Detail | Source |
|---|---|---|
| Window varies by model | "The context window has a fixed size" and "varies by model" | [Context management](https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management) |
| Compaction trigger (CLI) | ~80% of the window | [Context management](https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management) |
| Compaction loss | "some detail is inevitably lost" | [Context management](https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management) |
| Irreversible | "You can't reverse a completed compaction." | [Context management](https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management) |
| 95% behaviour | CLI pauses to finish compaction | [Context management](https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management) |
| Exact default (non-extended) window per model | **NOT FOUND** on the Copilot models page; only pricing thresholds (100K/200K/272K) and the opt-in 1M extended capability are published | [Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing) |
| Long-context tiers | Haiku 5.5 >100K; GPT >272K; Grok >200K | [Models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing) |
| 1M token extended context | Published; you choose "the extended (1 million token) context"; note it is "available in Visual Studio Code and Copilot CLI only" | [Supported models — extended capabilities](https://docs.github.com/en/copilot/reference/ai-models/supported-models#models-with-extended-capabilities) |
| Models with the 1M context | Claude Sonnet 4.6, Opus 4.8/5.5, Sonnet 5/5.5, Haiku 5.5, Fable 5/5.1/5.2; GPT-5.3-Codex, GPT-5.6 Luna/Sol, GPT-6 Astra/Luna/Sol, GPT-6.1 Sol/Terra, GPT-6.2 Astra/Sol; Kimi K3; MAI Code 2/2 Flash | [same](https://docs.github.com/en/copilot/reference/ai-models/supported-models#models-with-extended-capabilities) |

**Reading for legal work.** Compaction is a summary, not a lossless store. For UCLRCDE, do not put 5–10 judgments in one context and hope compaction keeps the quotes; send one judgment per call and keep the quote text in code, as `CASELAW_COST_2026-12.md` already recommends. A 1M-token extended context **is** published for the named models above, but it is opt-in and limited to VS Code and Copilot CLI; the default per-model windows are still not published, and crossing ~80% still triggers the lossy compaction described here.

---

## 6. Data terms and Canada residency (item 6)

| Question | Answer | Source |
|---|---|---|
| Do individual plans train on data? | From April 24, 2026, Free/Pro/Pro+/Max data "will be used to train ... unless they opt out" | [GitHub blog](https://blog.github.com/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/), [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting) |
| Business/Enterprise? | GitHub "does not use Copilot Business or Copilot Enterprise customer data to train" | [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting) |
| Opt-out | Personal Copilot settings toggle | [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting), [blog](https://blog.github.com/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/) |
| ZDR with providers | OpenAI and Anthropic generally ZDR; Fable models are the exception | [Model hosting](https://docs.github.com/en/copilot/reference/ai-models/model-hosting) |
| Data-residency regions | EU, Australia, US, Japan | [Data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/about-storage-of-your-data-with-data-residency) |
| Canada | **Not listed** | [Data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/about-storage-of-your-data-with-data-residency) |
| Copilot data location | "by default stored outside your region" | [Data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/about-storage-of-your-data-with-data-residency) |
| In-region Copilot option | "Restrict Copilot to data residency compliant models" policy | [Data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/about-storage-of-your-data-with-data-residency) |

**Reading.** For private Canadian family-law text, the safe-by-default lane is **not** an individual Copilot seat. Even Business/Enterprise does not put Canada in the residency list, and Copilot data is stored outside the region by default. Treat Copilot as safe only for public or made-up text, or after written controls; this matches `PROVIDER_SWEEP_2026-12.md` §8.

---

## 7. Rate limits (item 7)

GitHub documents *why* it rate-limits — capacity, high usage, fairness, abuse — and says to wait, check usage, or upgrade ([Usage limits](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/usage-limits), 2026-12-09). It does **not** publish numeric requests-per-minute or tokens-per-hour limits on that page. **Numeric Copilot rate limits: NOT FOUND.** For a runner, treat a 429/limit error as "back off and retry", not as a bug.

---

## 8. Copilot as a critic on non-code (item 8)

| Option | Can it critique legal/text? | Evidence |
|---|---|---|
| **Code review** | It "reviews code written in any language," but it is code-tuned, auto-selects its model, and excludes some files (lockfiles, logs, SVG) | [Code review](https://docs.github.com/en/copilot/concepts/agents/code-review) |
| **CLI `-p` with a strict prompt** | Yes, you can send any text and get a structured answer; this is a general agent run, not a dedicated critic | [CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference) |
| **Coding agent** | It can read repo files and open a PR, but it is built for code changes | [Copilot on GitHub](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) |
| **Plain model API** | Not available through Copilot; GitHub Models (the old inference API) is retired | [Changelog](https://github.blog/changelog/2026-07-30-github-models-is-now-retired/) |

**Reading.** Code review is the wrong tool for quote-by-quote legal verification: it is tuned for code and gives no per-quote guarantee. A CLI `-p` prompt that receives the quote and the source is closer, but it is still a general model call on Micah's seat. For UCLRCDE step 7, use a real model API on a paid provider (Microsoft Foundry/Azure or a direct vendor) so the check is reproducible and the data terms are known. There is **no published evaluation** of Copilot as a legal critic — `NOT FOUND`.

---

## 9. Copilot builder lane in APCCS versus OpenCode (item 9)

| Trait | OpenCode lane (today) | Copilot CLI/SDK lane (proposed) |
|---|---|---|
| Auth | Free API keys: NVIDIA, SambaNova, Groq, Zen | Micah's Copilot token (`COPILOT_GITHUB_TOKEN`) |
| Cost | Free tiers | AI credits; Pro ≈ $15 of usage for $10 |
| Models | Provider free-tier models | GPT-6, Claude 5.5, Gemini 4, Grok, Kimi |
| Interface | `opencode run` in CI | `copilot -p ... --output-format json`; SDK JSON-RPC |
| PR flow | Branch + draft PR | Same: branch + draft PR |
| Best role | Default, free, first | Quality/fallback lane; second-opinion builder |
| Main risk | Free-tier rate limits | Opaque rate limits, cache TTL, AUP, 59-minute cloud cap |

**Recommendation.** Keep the free OpenCode lane first. Add Copilot CLI as an opt-in **second builder lane** for jobs where Micah wants a stronger model or a GitHub-native PR, PR-gated the same way. Do not make it the default: it spends credits and has unpublished rate limits. Do not use Micah's seat to serve UCLRCDE users (AUP §6).

---

## 10. Fit diagram (item 10)

```text
APCCS issue
   |
   v
[OpenCode lane: NVIDIA -> SambaNova -> Groq -> Zen]   (free, default)
   |
   |  free lanes fail, or Micah wants a stronger model
   v
[Copilot CLI lane: copilot -p ... --output-format json]
   |  Micah's own seat; AI credits; single-tenant only (AUP §6)
   v
git branch + draft PR
   |
   v
second-bot review (Copilot code review, or another model lane)
   |
   v
Micah merges


UCLRCDE (other users, private legal text)
   |
   +--> builder/answer: paid provider API (Microsoft Foundry / Azure, OpenAI, Anthropic, Google)
   |
   +--> step-7 critic: a different paid model, not Micah's Copilot seat
   |
   +--> Copilot CLI only on public or made-up text, never client data
```

---

## Sources (all read 2026-12-09)

- Models and pricing — https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing
- Model multipliers, annual plans (legacy) — https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/model-multipliers-for-annual-plans
- Requests in Copilot (legacy) — https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/copilot-requests
- Plans — https://docs.github.com/en/copilot/get-started/plans
- Usage-based billing — https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing
- Usage limits — https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/usage-limits
- Copilot Spaces — https://docs.github.com/en/copilot/concepts/prompting-and-context/spaces
- Indexing repositories — https://docs.github.com/en/copilot/concepts/context/repository-indexing
- Custom instructions — https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions
- Microsoft Foundry — https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry
- Optimize AI usage (cache) — https://docs.github.com/en/copilot/tutorials/optimize-ai-usage
- CLI programmatic reference — https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-programmatic-reference
- SDK/CLI compatibility — https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility
- Supported models — https://docs.github.com/en/copilot/reference/ai-models/supported-models
- Model hosting — https://docs.github.com/en/copilot/reference/ai-models/model-hosting
- Code review — https://docs.github.com/en/copilot/concepts/agents/code-review
- Copilot on GitHub / coding agent — https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent
- Copilot Memory — https://docs.github.com/en/copilot/concepts/prompting-and-context/copilot-memory
- Context management — https://docs.github.com/en/copilot/concepts/prompting-and-context/context-management
- Acceptable Use Policies — https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies
- Data residency — https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/about-storage-of-your-data-with-data-residency
- Copilot training/data blog — https://blog.github.com/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/
- Microsoft Learn: Copilot data — https://learn.microsoft.com/en-us/training/modules/introduction-prompt-engineering-with-github-copilot/4-github-copilot-data
- GitHub Models retirement — https://github.blog/changelog/2026-07-30-github-models-is-now-retired/
- Internal: `research/tools/CASELAW_COST_2026-12.md`, `research/tools/PROVIDER_SWEEP_2026-12.md`

**NOT FOUND in this pass:** numeric rate limits; exact default (non-extended) context window per model inside Copilot; Copilot Free/Student credit allowance number; Business/Enterprise legacy premium-request allowances (the legacy page publishes Pro/Pro+ only); current status of Copilot Extensions; any published Copilot-as-legal-critic evaluation.

---

**WHAT YOU NEED TO DO NEXT:** Review this file in the draft PR. If you want Copilot as a builder lane, say whether it should be opt-in only (recommended) or tried before the free lanes. Nothing else is needed from you.
