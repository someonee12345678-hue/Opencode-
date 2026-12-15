# SOLUTIONS R17 — free model providers: limits, fitting requests, fast failover (Muse-checked)

FOR: Micah · FROM: Muse (for-muse worker, issue #414) · DATE checked: **2026-12-12** · Map rows **S3, N23, N28** (#411). Inputs: #327 (repos pushed on/after 2026-01-01, licence gate, no paid picks, never invent a repo, public text only, one PR).

**What this is.** OpenCode made a first pass in PR #425. Per the note on #414, Muse checked its claims against the providers' own pages and the real repos, kept what held, and corrected the rest. **Headline: none of the 11 provider rows passed as written, and the joint failover claim in §2 does not hold for any of the three routers in full.** Three listed "free" routes no longer exist as free API access at all. Nothing was installed, run, signed into, or paid for; repo code was read as plain text only, so runtime behaviour (actual failover timing) is **NOT CHECKED** by execution for every repo.

## Kept vs changed from PR #425

- **Kept:** the structure (provider table → fitting/failover → zero-overage → three picks); the Gemini free-tier warning (correct in substance); the repo shortlist (all 9 repos exist); prompt-budget-router's zero-overage lock as a real mechanism; free-llm-api-hub as a dated catalogue.
- **Changed:** every provider row (stale models, unpublished limit figures presented as fact, paid/trial products labelled free, training terms understated); GitHub Models / Mistral / Hugging Face reclassified retired-or-paid; §2 mechanism claims made conditional and per-repo; ledger stars/licence corrected and all 9 examined repos ledgered (PR #425 ledgered only 5); seismograph removed from "endpoint health" (it is a drift observatory, not a catalogue).

## 1. Free LLM providers — corrected table (official pages read 2026-12-12)

RPM = requests/minute, TPM = tokens/minute, RPD = requests/day. **NOT CHECKED** = not stated on the provider's own page opened; do not publish a figure for it. "Public legal text" means published judgments/statutes, never case files or personal data (AGENTS.md rules 8–9 also apply: legal content never to DeepSeek-served models; Gemini free tier never receives case/personal/confidential data).

| Provider | Free access now | Limits (official) | Context | Training / legal-text terms | Verdict |
|---|---|---|---|---|---|
| **NVIDIA NIM** | Trial API catalog | RPM/TPM/RPD **NOT CHECKED** (not on opened pages; personal limit in signed-in dashboard) | Llama 3.3 70B 128k; Nemotron 3.5 Lightning up to 1M, max output 32,768 | Trial = prototyping/testing only, **no production**, no confidential/personal data. §3.3: inputs/outputs collected (unidentified) to improve products incl. AI models, no opt-out stated. Public legal text only within trial use | toolbox, caution |
| **Groq** | Free tier; gpt-oss-120b is the production free model (Llama 3.3 70B / 3.1 8B shut down for free tiers 2026-08-16) | Free RPM/TPM/RPD for gpt-oss-120b **NOT CHECKED** (rate-limits page returned 429 on open; developer-plan figures must not be quoted as free) | 131,072; max output 65,536 | Services Agreement §4.2 **prohibits training/fine-tuning on inputs/outputs** absent explicit permission; no default retention, ≤30-day abuse logs, ZDR available. Best legal-text terms in this table | **win** (terms), limits to re-read |
| **Google Gemini (AI Studio)** | Free tier ("Unpaid Services"); current free text models incl. Gemini 3.8 Flash (1.5 Flash gone) | RPM/TPM/RPD **NOT CHECKED — not published**; per-project, shown in AI Studio, not guaranteed | 3.8 Flash 1,048,576 in / 65,536 out | Free inputs **and responses** used to improve Google products/ML; human reviewers may read them; do not submit sensitive/confidential/personal info. Public legal text permitted, private never | toolbox, public text only |
| **OpenCode Zen (Console)** | Pay-as-you-go with a **limited-time** free subset (DeepSeek V4.1 Flash Free, MiMo-V2.6-Flash Free, Nemotron 3.5 Free); free chat models work **inside OpenCode only** (403 elsewhere) | RPM/TPM/RPD/context **NOT CHECKED** — none stated; terms reserve adjustable limits. Not "unlimited" | NOT CHECKED | Per-model: DeepSeek free zero-retention/no training (but legal content still barred by AGENTS.md rule 8); Nemotron free = NVIDIA trial terms (logged, improvement use); OpenCode terms reserve improvement use on unpaid accounts | toolbox, in-OpenCode only |
| **Cerebras** | **No permanent free tier**: $5 trial credits, 30 days, **after adding a verified payment method**; models now inkling-2-small, gpt-oss-120b, qwen-3.8-27b (Llamas deprecated) | Trial per model RPM 15/5/300; TPM uncached/total 30K/150K, 30K/90K, 150K/750K; no RPD published | 64K/256K, 65k/131k, 64k/128k (free/paid) | No right to train/fine-tune on Service Content; inputs/outputs not retained (usage-data caveats). Public legal text: no specific clause (NOT CHECKED) | loser as "free" (card required); terms good |
| **SambaNova** | Free Tier exists; current models gpt-oss-120b, MiniMax-M3.1-Flash, gemma-4-31B-it, GLM-5.3 — all **Preview, evaluation-only** | **20 RPD per model** (not 10,000); no TPM metric published; Free RPM/TPD **NOT CHECKED** (tab did not render); Developer Tier 60 RPM, 12,000 RPD | 128k–1M | Content use purpose-limited to providing the service; DPA bars training on Customer Personal Data; prompts/completions retained ≤30 days. Preview restriction applies | toolbox, tiny free quota |
| **OpenRouter `:free`** | Free model variants | **20 RPM; 50 RPD**, rising to 1,000 RPD after $10 credits bought; failed attempts count. TPM NOT CHECKED | Up to ~1.05M on current top free models | OpenRouter does not store prompts/responses unless opted in; **upstream providers may train/log** — use the training opt-out / ZDR routing controls. No legal-text ban stated | **win** with opt-out set |
| **GitHub Models** | **Retired 2026-07-30** — playground, catalog, inference API, BYOK all gone | n/a | n/a | n/a | **loser — remove** |
| **Cloudflare Workers AI** | Workers Free allocation | **300 RPM** text generation; **10,000 Neurons/day** free (resets 00:00 UTC); no TPM/RPD figure stated | NOT CHECKED on pages read | Training claim **NOT CHECKED** firsthand (official data page not opened); no legal-text ban on pages read | **win** (real free quota), terms to verify |
| **Mistral La Plateforme** | **Free mode has no API usage** — API requests fail HTTP 402 until prepaid credits/Pro | Public numeric limits NOT CHECKED (per-model TPM + requests/sec in admin panel only) | NOT CHECKED | Free mode: **"we may use your data (input and output) to train"** — opposite of PR #425; opt-out toggle exists | **loser as free API** |
| **Hugging Face Inference Providers** | Pay-as-you-go; **free users get no monthly credits** | RPM/TPM/RPD NOT CHECKED (none stated) | NOT CHECKED | Training by routed providers NOT CHECKED; no legal-text ban stated | **loser as free** |

Sources (read 2026-12-12): NVIDIA https://docs.api.nvidia.com/nim/reference/llm-apis · https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b/modelcard · Groq https://console.groq.com/docs/models · https://console.groq.com/docs/deprecations · https://console.groq.com/docs/legal/services-agreement · Gemini https://ai.google.dev/gemini-api/docs/pricing · https://ai.google.dev/gemini-api/docs/rate-limits · https://aistudio.google.com/docs/terms · OpenCode https://opencode.ai/docs/console/models/#free-models · https://opencode.ai/legal/terms-of-service · Cerebras https://inference-docs.cerebras.ai/models/overview · https://inference-docs.cerebras.ai/support/rate-limits · SambaNova https://docs.sambanova.ai/docs/en/models/rate-limits · OpenRouter https://openrouter.ai/collections/free-models · https://openrouter.ai/docs/guides/privacy/data-collection.md · GitHub https://docs.github.com/en/github-models · Cloudflare https://developers.cloudflare.com/workers-ai/platform/pricing · https://developers.cloudflare.com/workers-ai/platform/limits · Mistral https://docs.mistral.ai/admin/billing-usage/usage-limits · https://help.mistral.ai/en/articles/347617-do-you-use-my-user-data-to-train-your-artificial-intelligence-models · Hugging Face https://huggingface.co/docs/inference-providers/pricing

**Answer for N28 (legal research waiting):** routes whose official terms fit **public** legal text with spare free capacity: Groq (no-training contract, but free limits NOT CHECKED — re-read), OpenRouter `:free` with training opt-out (50 RPD), Cloudflare Workers AI (10,000 Neurons/day, training terms NOT CHECKED), SambaNova Free (20 RPD/model, Preview). NVIDIA trial and Gemini free use inputs for improvement — public text only, never case material. That is the spare-capacity picture; none is a production legal route on free terms.

## 2. Fitting requests, Retry-After, fast failover — what the repos actually do

PR #425 claimed LiteLLM + OmniRoute + Portkey jointly do TPM pre-flight fitting, exact Retry-After circuit-breaking, and sub-2-second failover. Checked against READMEs, licence files, and source (read as text, not run): **each mechanism is partial, opt-in, or absent, and no repo guarantees sub-2s failover.**

- **BerriAI/litellm** (MIT outside `litellm/enterprise/`; 65,000 stars, pushed 2026-12-12) — **win, high confidence.** Multi-provider proxy, fallback groups, per-deployment rpm/tpm. On 429 (official docs, read 2026-12-12: https://docs.litellm.ai/docs/router/learn/reliability): wait is **zero** while another healthy deployment exists; otherwise honours provider `Retry-After` up to 1 minute, else backoff 0.5s→8s + jitter; failing deployment cooled down for configured `cooldown_time` first, then Retry-After, then router default 5s. TPM is a routing input by default and a hard pre-call check only with `enforce_model_rate_limits`, and even then best-effort (checked before, tracked after) — **not** prompt-size pre-flight against remaining TPM. Lowest-TPM routing does skip deployments the input would overflow. No sub-2s guarantee ("8ms P95" is gateway latency).
- **cheaper-inference/OmniRoute** (MIT; 93,684 stars, pushed 2026-12-12) — **toolbox.** Quota-aware pre-flight exists (`cost.totalTokens > remaining` → skip) but is **opt-in** (`OMNIROUTE_QUOTA_AWARE_ROUTING=1`) and fails open unconfigured. 429 does not trip the provider circuit breaker (408/5xx only); connection cooldown 3–5s base exponential, Retry-After hints bucketed (60s / 3600s), not exact. README provider counts (477/296 free) already differ from its description (423/284) — verify before quoting.
- **Portkey-AI/gateway** (MIT; 13,508 stars, pushed 2026-11-20) — **toolbox.** Fallback chains confirmed; **no TPM pre-flight found**; Retry-After honoured only with opt-in `use_retry_after_header`, retrying the same target, capped/skipped at ≥60s; latency routing **not found** (weighted + conditional routing). "<1ms" is gateway overhead.
- **maneeshchaturvedi/resillm** (MIT; 3 stars, pushed 2026-12-02) — **copy idea.** Retries/fallback/circuit breaker/budget (`action_on_exceeded: reject`) confirmed; 429 backoff 100ms→10s, breaker 5/30s; but 120s request timeout means timeout failover is not seconds-scale, and it does **not** read upstream Retry-After (PR #425 Pick 1 claim unsupported).
- **AndrewTtofi/llm-gateway** (MIT; 3 stars, pushed 2026-12-07) — **copy idea.** Closest to the claim: 429/529 fail over "before the first token", a longer retry-after skips to the next target; first-token timeouts 30–60s, so timeout failover is not within seconds. No sub-2s guarantee.
- **pacocartones/free-llm-api-hub** (MIT data/tooling; 167 stars, pushed 2026-12-12) — **toolbox.** Dated catalogue ("95 providers, checked 11 Dec 2026"), no-card (37) and commercial-use (14) collections, machine-readable JSON. It tracks docs-verification freshness, **not** live endpoint health.
- **piperoll/seismograph** (tooling MIT, data CC BY 4.0; 4 stars, pushed 2026-12-12) — **copy idea, reclassified.** Behavioural-drift observatory with frozen probe battery and witnessed readings; not a free-model catalogue, no health tracking. Useful for D5 drift watch, not R17-5.

**Proven pattern to build (from the above, plain code first):** pre-flight token count vs each provider's per-minute budget before dispatch (OmniRoute's opt-in shape, made default and fail-closed); on 429, cool that provider for the exact Retry-After (LiteLLM's zero-wait-if-healthy-else-honour-Retry-After is the model) and fail over immediately to the next free provider; short first-token timeout (seconds, not 30–120s) so timeouts also fail over fast; never wait out a step's whole time limit (the N23 failure).

## 3. Zero-overage: a free id must never land on a paid path

- **boolybmc/prompt-budget-router** (MIT; 0 stars, pushed 2026-12-10) — **copy idea, high confidence on mechanism.** Real: parses `x-ratelimit-remaining-*`/`retry-after`; hard `ZERO_OVERAGE_LOCK` returns `429 BUDGET_DEFERRED_ZERO_OVERAGE`, "strictly skipping billable pools". PR #425's `X-Zero-Overage: true` header, `tier:free` tagging, and `429 Quota Exhausted` label are **not in the repo** (actual: config boolean `zero_overage_lock=True`, `is_free_tier` / `LLM_FREE_POOL`) — fine as our adaptation, not attributable to it.
- **Continuum-AI-Corp/OrcaRouter-Lite** (MIT; 4,336 stars, pushed 2026-12-08) — **copy idea.** Daily **dollar** budget per workspace/agent, alerts at 80%/100%, opt-in stop mode refusing with 429 at the limit. Not per-session token metering and no documented $0 mode; copy the pattern with limit $0 + stop mode on.
- **Rule for us:** fallback graph bounded to free-tagged pools only; when all free pools are cooled/exhausted, fail closed with an explicit error — never fall through to a paid key; free and paid credentials in separate rings so a free id cannot resolve to a paid deployment.

## 4. Ledger

All 9 repos examined are appended to `research/solutions/REPO_LEDGER_2026-12.csv` under batch `R17` with licence/pushed_at/stars as read 2026-12-12 (correcting PR #425's LiteLLM 23,400 stars and stale free-llm-api-hub row, and adding the 4 repos it named but did not ledger).

## 5. Three picks to build first

1. **S3 + N23 → apccs #419: free-pool router with exact Retry-After cooldown and immediate failover.** Plain-code wrapper (LiteLLM behaviour as spec, resillm/llm-gateway as idea sources): zero wait while a healthy free provider exists, honour Retry-After for the cooled one, seconds-scale first-token timeout. Kills the 429/timeout waits behind the 51 opencode-lane failures.
2. **N23 → apccs #419: pre-flight request fitter.** Count tokens before dispatch; if a request exceeds a provider's per-minute budget (the Groq "request too large" failure), route it to a provider that fits or split/summarise first — default-on and fail-closed, unlike OmniRoute's opt-in.
3. **S3 + N28: zero-overage lock + legal-safe free pool.** prompt-budget-router pattern (`ZERO_OVERAGE_LOCK`, fail closed) over a pool tagged by terms: Groq / OpenRouter-with-opt-out / Cloudflare / SambaNova for public legal text; NVIDIA-trial and Gemini-free public-text-only; DeepSeek-served and Gemini-free exclusions from AGENTS.md enforced in the tag set, so legal work stops waiting on two capped providers.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[AndrewTtofi/llm-gateway](https://github.com/AndrewTtofi/llm-gateway/commit/4f46c1bf5df726f551e25a67c848df7781195a16) | last commit: 2026-10-06 | stable | MIT | Independent local prototype
[BerriAI/litellm](https://github.com/BerriAI/litellm/commit/5aabfce462669f4f36083e80cee2a5e7b092822d) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[boolybmc/prompt-budget-router](https://github.com/boolybmc/prompt-budget-router/commit/382ef1ac7cf560851c268f469907e62fc13ef03e) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute/commit/0fb41d211dedc22ffb30fcd8a6b704435fcddcb7) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[Continuum-AI-Corp/OrcaRouter-Lite](https://github.com/Continuum-AI-Corp/OrcaRouter-Lite/commit/7fd7b05a52cc2bdc4e5f90e52e59e962b1c6498e) | last commit: 2026-12-04 | alpha | MIT | Independent local prototype
[maneeshchaturvedi/resillm](https://github.com/maneeshchaturvedi/resillm/commit/d36ae3ad98c6d444bc05327e974f07f605a4eb56) | last commit: 2026-12-02 | alpha | MIT | Independent local prototype
[pacocartones/free-llm-api-hub](https://github.com/pacocartones/free-llm-api-hub/commit/199b862dec6f80929b41cdd7b2bdf8db4706bb5e) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[piperoll/seismograph](https://github.com/piperoll/seismograph/commit/a66096d2b2f15dd8a7a76307a116ed66a70596a6) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[Portkey-AI/gateway](https://github.com/Portkey-AI/gateway/commit/669825cbe89ee51569918b8f78a9db486fd69dd4) | last commit: 2026-05-25 | stable | MIT | Independent local prototype

## Audit & tokens

- Checked firsthand 2026-12-12: 11 providers' official pages, 9 repos (README/licence/source as text), LiteLLM router docs. NOT CHECKED items are marked in place; the three needing a re-read before any figure is published are NVIDIA RPM, Groq gpt-oss-120b free limits, and SambaNova Free Tier RPM/TPD.
- Tokens: this Muse check used an **estimated 700,000 tokens** (main run + verification subagents; estimate). PR #425 states a running research total of about 18,450,000 against Micah's 200,000,000 cap; no programme ledger location has been given yet, so that total is recorded as stated, not verified.
- Recorded in AUDIT_LOG_MUSE. No paid APIs, secrets, personal or case data used.

WHAT YOU NEED TO DO NEXT: Nothing is needed from you.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Switch routes after a simulated outage

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
BerriAI/litellm | R17-2 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cheaper-inference/OmniRoute | R17-2 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Portkey-AI/gateway | R17-2 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover after a retryable error without repeating a completed job

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
maneeshchaturvedi/resillm | R17-3 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AndrewTtofi/llm-gateway | R17-3 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Fit all required facts within a fixed input limit

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
boolybmc/prompt-budget-router | R17-4 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Continuum-AI-Corp/OrcaRouter-Lite | R17-4 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Detect a stale provider listing

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
pacocartones/free-llm-api-hub | R17-5 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
piperoll/seismograph | R17-5 | Chat can propose steps from pasted text but cannot switch endpoints itself. | More correct completions | Duplicate requests | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Select a permitted fallback after a simulated quota failure

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA NIM | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Groq | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Google Gemini (AI Studio) | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OpenCode Zen (Console) | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Cerebras | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SambaNova | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OpenRouter `:free` | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GitHub Models | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Cloudflare Workers AI | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Mistral La Plateforme | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Hugging Face Inference Providers | R17-1 | Chat can propose steps from pasted text but cannot inspect live quotas. | More correct completions | Unexpected charges | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
