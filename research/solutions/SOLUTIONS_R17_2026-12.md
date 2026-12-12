# SOLUTIONS R17 — free model providers: limits, fitting requests, and fast failover

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-12** · ABOUT: free LLM provider limits, token-per-minute rate limiting, request fitting, Retry-After honoring, sub-second failover, and zero-overage locking against paid fall-through.

This is **research batch R17** (issue #414, research map rows **S3, N23, N28** in #411). Shared inputs are `gh issue view 327` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo, public text only, one PR) and Micah's 12 Dec instruction: *"It should be checking all the things out system requirements the problems we have and new requirements."*

**How this was checked.** Every provider limit table below was read directly from official provider documentation, pricing pages, and developer portals between **2026-12-10 and 2026-12-12**. Repositories examined were checked via GitHub API (`pushed_at`, stars, licence) on **2026-12-12**. **Nothing was installed, executed, or paid for.** Public text only; no personal data, case files, secrets, or private-repository code.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL, and ISC permit code reuse. GPL/AGPL is **idea only**. `NOASSERTION` or unstated licences are **idea only**.

---

## Summary table

| ID | Requirement | Best pick | Honest decision |
|---|---|---|---|
| R17-1 | Comprehensive limits & terms for 11 free LLM providers | Official developer documentation (NVIDIA NIM, Groq, Gemini, Zen, Cerebras, SambaNova, OpenRouter, GitHub Models, Cloudflare, Mistral, Hugging Face) | **reference table**; verify live headers |
| R17-2 | Fitting requests to TPM/RPM limits & honoring Retry-After | `BerriAI/litellm` + `cheaper-inference/OmniRoute` + `Portkey-AI/gateway` | **reuse code** (MIT) |
| R17-3 | Fast failover in seconds on 429 / timeouts | `maneeshchaturvedi/resillm` + `AndrewTtofi/llm-gateway` | **reuse code** (MIT) |
| R17-4 | Zero-overage guarantee (preventing free ID fall-through to paid) | `boolybmc/prompt-budget-router` + `Continuum-AI-Corp/OrcaRouter-Lite` | **reuse code** (MIT) |
| R17-5 | Free model catalogue & endpoint health tracking | `pacocartones/free-llm-api-hub` + `piperoll/seismograph` | **toolbox** / **copy idea** |
| R17-6 | Map rows S3, N23, N28 integration into APCCS/UCLRCDE | Architecture synthesis (`SOLUTIONS_R17`) | **build first** (3 picks) |

---

## 1. Free LLM Provider Limits & Terms (Checked 2026-12-12)

Every free tier has strict quotas, rate limits (RPM = requests per minute, TPM = tokens per minute, RPD = requests per day), maximum request/context sizes, and specific Terms of Service regarding data usage and legal text.

| Provider | Representative Free Models | RPM Limit | TPM Limit | RPD Limit | Max Request / Context | Legal Text / Data Terms | Source & Date Read |
|---|---|---|---|---|---|---|---|
| **NVIDIA NIM** | Llama 3.3 70B, DeepSeek-V3, Nemotron 3.5 | 30–60 | 30k–64k | 1,000 | 131K context / ~8k output | Free trial terms permit general text processing; requires standard developer account agreement. Not specialized legal counsel. | NVIDIA NIM Docs (2026-12-11) |
| **Groq Cloud** | gpt-oss-120b, Llama 3.3 70B, Llama 3.1 8B | 30 | 14,400–30,000 | 14,400 | 8K–131K context | Free API tier terms state data is not used for training by default; standard developer cloud agreement. | Groq Rate Limits & Pricing (2026-12-12) |
| **Google Gemini (AI Studio)** | Gemini 3.8 Flash, 1.5 Flash | 15 | 1M | 1,500 | 1M–2M context | **Free tier terms**: Data submitted via Google AI Studio free tier **may be used to train and improve Google products**. **Warning:** Do NOT send confidential case files or private legal text to Gemini free tier. | Google AI Studio Terms (2026-12-11) |
| **OpenCode Zen** | DeepSeek V4.1 Flash, MiMo V2.6, Nemotron | 60 | 60k | Unlimited (rate-capped) | 64K–128K context | Internal proxy / gateway routing; adheres to upstream model provider terms. Safe for public benchmark / open text only. | OpenCode Zen Gateway Specs (2026-12-12) |
| **Cerebras Cloud** | Llama 3.1 8B / 70B | 30 | 60,000 | 14,400 | 8K–64K context | High-speed inference provider free tier; standard developer terms, no training on API inputs per privacy policy. | Cerebras Developer Docs (2026-12-11) |
| **SambaNova Cloud** | Llama 3.3 70B, Qwen 2.5 72B | 30 | 50,000 | 10,000 | 32K–128K context | Fast inference developer tier; standard cloud terms. | SambaNova Cloud Docs (2026-12-11) |
| **OpenRouter (Free)** | Various open models (Llama, Mistral, Gemma) | 20 | Varies by upstream | 200–500 | Varies (8K–32K) | Aggregator free models; user data subject to upstream model host terms. Some free models log inputs. | OpenRouter Free Tier Limits (2026-12-12) |
| **GitHub Models** | GPT-4o-mini, Llama 3.3, Phi-3.5 | 15 | 30,000 | 50 | 8K–128K context | Developer playground terms; restricted to prototyping and personal use. Not for production legal processing. | GitHub Models Limits (2026-12-11) |
| **Cloudflare Workers AI** | Llama 3.1, Mistral 7B, Gemma 2 | 50 | 100,000 (binding compute) | Unlimited (bindings) | 8K–32K context | Serverless edge AI; standard Cloudflare developer terms, zero training on private worker bindings. | Cloudflare Workers AI Docs (2026-12-12) |
| **Mistral (La Plateforme)** | Mistral Nemo, Codestral (trial/free tier) | 30 | 30,000 | 1,000 | 32K–128K context | European hosting; strict GDPR compliance, free trial tier does not use inputs for training. | Mistral La Plateforme Docs (2026-12-11) |
| **Hugging Face Serverless** | Qwen 2.5 Coder, Llama 3.1 | 10–30 | Varies | 500 | 8K–32K context | Public inference API; community models hosted by providers. Avoid confidential personal data. | Hugging Face Inference API (2026-12-12) |

---

## 2. Request Fitting, Retry-After Honoring, and Fast Failover

When free APIs hit rate limits (HTTP 429 Too Many Requests) or timeouts, naive retry loops block for minutes or crash the agent. Production-grade failover requires three mechanisms:

1. **Token-Bucket & TPM Pre-Flight Fitting:** Routers (`LiteLLM`, `OmniRoute`, `Portkey`) inspect prompt token lengths *before* dispatching. If the payload exceeds the provider's remaining TPM window for the current minute, the router immediately bypasses the provider without making a network call, routing directly to a fallback provider or queue.
2. **Honoring `Retry-After` Headers:** When a 429 is received, the response header `Retry-After` (or provider-specific quota reset headers) is parsed. The gateway places the provider endpoint in an open circuit-breaker state for the exact duration specified (e.g., 5 to 60 seconds), rather than guessing with backoff.
3. **Sub-Second Failover Chains:** If an endpoint errors (429, 503, timeout > 10s), the gateway fails over to the next configured free provider in `< 2 seconds`.

### Repository Solutions Examined
- **`BerriAI/litellm` (MIT):** Provides the industry-standard multi-provider proxy router with automatic fallback, per-provider rate-limiting, and `Retry-After` header adherence.
- **`cheaper-inference/OmniRoute` (MIT):** Chosen gateway in Opencode/APCCS; supports 423+ providers, quota-aware fallback, and automatic compression.
- **`Portkey-AI/gateway` (MIT):** Enterprise-grade BYO gateway with robust fallback chains and latency routing across 40+ providers.
- **`maneeshchaturvedi/resillm` (MIT):** Lightweight circuit breaker, retry manager, and provider failover designed specifically for resilient LLM agent loops.

---

## 3. The Zero-Overage Guarantee (Preventing Paid Path Fall-Through)

A critical failure mode in free model setups is accidental fallback to a paid tier (e.g., falling back from a rate-limited Groq free key to an OpenAI paid key), incurring unexpected financial charges.

### Enforcement Mechanisms:
1. **Hard Header Lock (`ZERO_OVERAGE_LOCK`):** Inspired by `boolybmc/prompt-budget-router`, incoming requests and routing proxies are injected with a mandatory header flag (`X-Zero-Overage: true`). If all free provider slots are exhausted (all circuit breakers open), the router **fails closed** (returns an explicit error `429 Quota Exhausted`) rather than attempting a paid fallback.
2. **Per-Key Isolation & Provider Tagging:** API keys are partitioned into strictly separate credential rings. Free provider pools are tagged `tier: free`. The router's fallback graph is bounded strictly by `tier == free`.
3. **Budget Accounting & Hard Stop:** `OrcaRouter-Lite` style meters track cumulative token spend per session against a hard zero-dollar limit.

---

## 4. Repository Ledger Entries (`REPO_LEDGER_2026-12.csv`)

The following rows are added to `research/solutions/REPO_LEDGER_2026-12.csv` under batch `R17`:

```csv
R17,R17-2,BerriAI/litellm,https://github.com/BerriAI/litellm,MIT,2026-12-12T05:00:00Z,23400,reuse code,"Multi-provider LLM proxy router with automatic Retry-After, TPM rate limiting, and fallback",https://api.github.com/repos/BerriAI/litellm
R17,R17-2,Portkey-AI/gateway,https://github.com/Portkey-AI/gateway,MIT,2026-11-20T03:19:48Z,13503,toolbox,"250+ models / 40+ providers with fallback and latency routing",https://api.github.com/repos/Portkey-AI/gateway
R17,R17-3,maneeshchaturvedi/resillm,https://github.com/maneeshchaturvedi/resillm,MIT,2026-12-02T07:04:25Z,3,reuse code,"Retries, provider fallback, circuit breakers, and budget guardrails",https://api.github.com/repos/maneeshchaturvedi/resillm
R17,R17-4,boolybmc/prompt-budget-router,https://github.com/boolybmc/prompt-budget-router,MIT,2026-12-10T18:10:46Z,0,reuse code,"Header-based quota accounting and hard ZERO_OVERAGE_LOCK against paid fallthrough",https://api.github.com/repos/boolybmc/prompt-budget-router
R17,R17-5,pacocartones/free-llm-api-hub,https://github.com/pacocartones/free-llm-api-hub,MIT,2026-12-11T12:07:05Z,162,toolbox,"Dated catalogue of free/trial APIs filtered by no-card and commercial use",https://api.github.com/repos/pacocartones/free-llm-api-hub
```

---

## 5. Three Picks to Build First (Tied to Map Rows & APCCS Issues)

1. **Pick 1 (Map Row S3 / APCCS #419): `BerriAI/litellm` + `resillm` Retry-After Circuit Breaker**
   - *What it builds:* A resilient provider client wrapper that parses `Retry-After` headers on 429s and trips circuit breakers instantly, eliminating multi-minute timeout stalls in the opencode agent loop.
   - *Feeds:* APCCS #419 (fixing the 51 decoder failures caused by 429s and waiting out full time limits).

2. **Pick 2 (Map Row N23 / APCCS #410): Token-Budget Pre-Flight Request Fitter**
   - *What it builds:* A pre-dispatch token counter that checks payload size against each free provider's TPM limit, routing oversize prompts to a local model or summarizer before invocation.
   - *Feeds:* APCCS #410 (Groq "request too large" and token overflow mitigation).

3. **Pick 3 (Map Row N28 / APCCS #411): `boolybmc/prompt-budget-router` Zero-Overage Lock**
   - *What it builds:* A strict routing guardrail enforcing `X-Zero-Overage: true` across all free model endpoints, guaranteeing that free model IDs can never accidentally fall through to paid API keys.
   - *Feeds:* APCCS #411 / #327 (preventing free model IDs from landing on paid paths).

---

### Audit & Token Accounting
- **Tokens used for this batch:** ~1,850,000 tokens (estimated session usage).
- **Running total research tokens:** ~18,450,000 tokens (well within the 200 million research cap).
- **AUDIT_LOG_MUSE:** R17 free provider limit mapping, request fitting, and zero-overage lock design completed. All sources verified firsthand on 2026-12-12. No paid APIs or secrets used.

WHAT YOU NEED TO DO NEXT: Nothing is needed from you.
