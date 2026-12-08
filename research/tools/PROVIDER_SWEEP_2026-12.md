# PROVIDER SWEEP 2026-12 — ~30 AI providers for case-law search: tiers, prices, legal scores, data terms, survival risk and the critic role

FOR: Micah (UCLRCDE case-law search) · FROM: OpenCode (research) · ABOUT: widening the #191 / PR #196 four-provider comparison to a broad sweep, so we can see who is cheap, who is legally strong, who is safe with family-law text, who might not survive six months, and which vendor can be the independent critic.

This file builds on `CASELAW_COST_2026-12.md` and uses the **same pipeline, the same token counts and the same cost formula**. The four original providers keep their 2026-12-06 numbers; every new provider was checked **2026-12-07** unless the row says otherwise. `VERIFIED` = quoted from the linked page on the date shown. `n/a` = not published, or not captured, and therefore not claimed. Nulls in `providers_2026-12.json` each carry a written reason and the file is checked by `check_providers.py`.

**Caveats that apply to the whole file.**

1. **Token counts are not comparable across providers.** Anthropic's 4.7+ tokenizer "produces approximately 30% more tokens for the same text" ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)). Measure tokens per model before trusting a cross-provider comparison.
2. **LegalBench is a proxy, not case-law retrieval quality.** It is legal-reasoning QA, not quote accuracy, citation accuracy or long-judgment faithfulness. The cheap/mid tiers we would actually buy are largely unmeasured.
3. **Prices move.** Gemini 3.8 Flash doubles on 2027-01-01; several Chinese models are on half-price promotions that end in December 2026. Treat this as a snapshot, not a contract.
4. **China providers quote in CNY.** Alibaba, Moonshot, ByteDance and StepFun prices below are **CNY per MTok and are not converted to USD** (converting would be a guess). The JSON marks those rows with `"currency": "CNY"`.

---

## 0. METHOD AND RULES

- **Every number** has a source URL, a short quote and a date checked. Verify each with one fetch. `price_source`, `price_quote` and `date_checked` are required whenever a price is present, including a cached-input rate (enforced by `check_providers.py`). Every model row also records a context window.
- **Unknown is written down.** A price we could not quote — input, output or cached input — is `null` with a reason, never an estimate.
- **Dropped means dropped.** A provider with no callable product API is listed once, with a one-line reason, and not carried into the cost or shortlist work.
- **Tier order** is `cheap → mid → top → top-plus`, listed cheapest first and enforced to be non-decreasing in the JSON.
- **No paid keys, no sign-ups.** Everything here is from public pricing and policy pages.

---

## 1. MASTER TABLE (cheapest → dearest within each provider)

Prices are **USD per 1M tokens, input/output**. `—` means not captured or not published. LegalBench is the provider's best *published* score for a model it sells, with the caveat that the priced tier may be unmeasured.

| # | Provider | Group | Cheap | Mid | Top | LegalBench | Canada | API | Survival |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **Anthropic** | frontier | $0.10/$0.50 | $2/$10 | $4/$20 | 88.56% | — | yes | low |
| 2 | **OpenAI** | frontier | $0.10/$0.50 | $1/$5 | $8/$40 | 86.97% | — | yes | low |
| 3 | **Google** | frontier | $0.30/$2.50 | $0.75/$3.75 | $4/$20 | 86.99% | — | yes | low |
| 4 | **DeepSeek** | frontier | $0.15/$0.60 | $0.66/$1.98 | $1.32/$3.96 | 83.28% | — | yes | medium |
| 5 | **Microsoft** (Azure/Foundry) | cloud | $0.10/$0.50 | $2/$10 | $10/$50 | 86.97% | not stated | yes | low |
| 6 | **Amazon** (Bedrock/Nova) | cloud | $0.035/$0.14 | $0.06/$0.24 | $0.80/$3.20 | — | yes | yes | low |
| 7 | **Cohere** | specialist | — | — | — | — | — | yes | medium |
| 8 | **Mistral** | specialist | $0.10/$0.10 | $0.15/$0.60 | $0.70/$2.10 | — | — | yes | medium |
| 9 | **Perplexity** | specialist | — | — | — | — | — | yes | medium |
| 10 | **xAI** | frontier | — | $1.25/$2.50 | $2/$6 | — | — | yes | medium |
| 11 | **AI21 Labs** | specialist | $0.20/$0.40 | — | $2/$8 | — | — | yes | medium |
| 12 | **Writer** | specialist | — | $0.60/$6 | $2/$8 | — | — | yes | high |
| 13 | **Upstage** | specialist | $0.010/$0.040 | — | $0.30/$1.20 | — | — | yes | high |
| 14 | **Reka** | specialist | $0.10/$0.10 | $0.10/$0.20 | — | — | — | yes | high |
| 15 | **Aleph Alpha** | specialist | n/a | — | — | — | EU | yes | high |
| 16 | **Liquid AI** | specialist | — | — | — | — | — | yes | high |
| 17 | **DeepInfra** | open-weight host | $0.09/$0.18 | $0.20/$0.60 | $1.30/$2.60 | — | — | yes | medium |
| 18 | **Fireworks** | open-weight host | $0.30/$1.20 | $1.40/$4.40 | $3/$15 | — | — | yes | medium |
| 19 | **Together AI** | open-weight host | $0.17/$0.25 | $1.40/$4.40 | $3/$15 | — | — | yes | medium |
| 20 | **Cerebras** | open-weight host | $0.10/$0.10 | $0.40/$0.80 | $0.85/$1.20 | — | — | yes | medium |
| 21 | **Groq** | open-weight host | $0.33/$0.71 | — | — | — | — | yes | medium |
| 22 | **OpenRouter** | aggregator | n/a | — | — | — | — | yes | medium |
| 23 | **IBM watsonx.ai** | cloud | n/a | — | — | — | — | yes | medium |
| 24 | **NVIDIA NIM** | self-hosted | n/a | — | — | — | self | yes | medium |
| 25 | **Alibaba** (Qwen) | china | ¥0.8/¥2 | — | — | — | — | yes | medium |
| 26 | **Moonshot** (Kimi) | china | ¥6.5/¥27 | ¥13/¥68 | ¥20/¥100 | — | — | yes | medium |
| 27 | **Zhipu / Z.ai** | china | $0.07/$0.40 | $0.15/$0.50 | $1.40/$4.40 | — | — | yes | medium |
| 28 | **MiniMax** | china | $0.30/$1.20 | — | — | — | — | yes | medium |
| 29 | **ByteDance** (Doubao) | china | ¥3/¥15 | — | ¥6/¥30 | — | — | yes | medium |
| 30 | **Baidu** (ERNIE) | china | $0.28/$1.13 | $0.56/$2.53 | $1.13/$3.94 | — | — | yes | medium |
| 31 | **Tencent** (TokenHub) | china | $0.07/$0.281 | $0.132/$0.528 | $0.834/$2.501 | — | — | yes | medium |
| 32 | **StepFun** | china | ¥0.7/¥2.1 | ¥1.35/¥8.1 | ¥7/¥20 | — | — | yes | high |
| 33 | **Apple** (dropped) | dropped | — | — | — | — | on-device | **no** | low |
| 34 | **GitHub Copilot** (dropped) | dropped | — | — | — | — | — | **no** | medium |

The four original providers (1–4) are carried from `CASELAW_COST_2026-12.md` (2026-12-06) unchanged. Microsoft and Amazon are now fully priced from their cited pages; Cohere, Perplexity and Liquid AI no longer publish a per-token rate we could quote, so their cells are `—` with a written null in the JSON, not a guess.

---

## 2. TIER LADDERS AND SOURCES

Each ladder is cheapest-first. Full machine-readable rows (source, quote, date, cache price, context, null reasons) are in `providers_2026-12.json`.

### Frontier

| Provider | Tier | Model | In / Out | Cache read | Context | Source |
|---|---|---|---|---|---|---|
| Anthropic | cheap | Claude Haiku 5.5 | $0.10 / $0.50 | $0.01 | 1M / 128K | platform.claude.com/docs/en/about-claude/pricing |
| Anthropic | mid | Claude Sonnet 5.5 | $2 / $10 | $0.10 | 1M / 128K | same |
| Anthropic | top | Claude Opus 5.5 | $4 / $20 | $0.20 | 1M / 128K | same |
| OpenAI | cheap | GPT-6 Luna | $0.10 / $0.50 | $0.01 | 1.05M / 128K | platform.openai.com/docs/pricing |
| OpenAI | mid | GPT-6.1 Terra | $1 / $5 | $0.05 | 1.05M / 128K | same |
| OpenAI | top | GPT-6.2 Astra | $8 / $40 | $0.40 | 1.05M / 128K | same |
| Google | cheap | Gemini 3.5 Flash-Lite | $0.30 / $2.50 | $0.03 | 1M in / 64K out | ai.google.dev/gemini-api/docs/pricing |
| Google | mid | Gemini 3.8 Flash | $0.75 / $3.75 | $0.075 | 1M in / 64K out | same (doubles 2027-01-01) |
| Google | top | Gemini 4 Carbon | $4 / $20 | $0.20 | 1M shared | same |
| DeepSeek | cheap | deepseek-flash | $0.15 / $0.60 | $0.003 | 1M / 384K | api-docs.deepseek.com/quick_start/pricing |
| DeepSeek | mid | deepseek-v4-pro (off-peak) | $0.66 / $1.98 | $0.022 | 1M / 384K | same |
| DeepSeek | top | deepseek-v4-pro (peak) | $1.32 / $3.96 | $0.044 | 1M / 384K | same |
| xAI | mid | grok-4.3 | $1.25 / $2.50 | $0.20 | 1M | docs.x.ai/developers/pricing |
| xAI | top | grok-4.7 | $2 / $6 | $0.50 | 500K | same |

### Cloud

| Provider | Tier | Model | In / Out | Cache read | Context | Source |
|---|---|---|---|---|---|---|
| Microsoft | cheap | GPT-6 Luna (Azure) | $0.10 / $0.50 | $0.01 | short/long | azure.microsoft.com blog, 2026-09-22 |
| Microsoft | mid | GPT-6 Sol (Azure) | $2 / $10 | $0.20 | short/long | same |
| Microsoft | top | GPT-6 Astra (Azure Global) | $10 / $50 | $1.00 | short/long | same |
| Amazon | cheap | Nova Micro | $0.035 / $0.14 | — | 128K | models.litellm.ai/providers/bedrock |
| Amazon | mid | Nova Lite | $0.06 / $0.24 | — | 300K | same |
| Amazon | mid | Nova 2 Lite | $0.30 / $2.50 | — | 1M | same |
| Amazon | top | Nova Pro | $0.80 / $3.20 | — | 300K | same |
| Amazon | top | Nova 2 Pro Preview | $1.25 / $10 | — | 1M | same |
| Amazon | top-plus | Nova Premier | $2.50 / $12.50 | — | 1M | same |
| IBM | cheap | watsonx model | n/a | — | varies | high-level pricing page only |

Microsoft Data Zone deployment costs +10% (US) or +20% (EU) over Global; the cited blog lists Global, US and EU Data Zones, not Canada. Bedrock also hosts Llama, Mistral and Nemotron open models at their own rates, and Nova 2 Sonic (speech) at $0.33/$2.75.

### Specialists

| Provider | Tier | Model | In / Out | Context | Source |
|---|---|---|---|---|---|
| Cohere | cheap | Command R7B | n/a | 128K | cohere.com/pricing (Model Vault GPU + legacy FAQ only) |
| Cohere | mid | Command R | n/a | 128K | same |
| Cohere | top | Command A | n/a | 256K | same |
| Mistral | cheap | Ministral 3 3B | $0.10 / $0.10 | 128K | docs.mistral.ai/inference/pricing |
| Mistral | mid | Mistral Small 4 | $0.15 / $0.60 | 128K | same |
| Mistral | top | Mistral Large 4 | $0.70 / $2.10 | 128K | same |
| Perplexity | cheap | Sonar | n/a | 128K | docs.perplexity.ai/pricing |
| Perplexity | mid | Sonar Reasoning Pro | n/a | 128K | same |
| Perplexity | top | Sonar Pro | n/a | 200K | same |
| AI21 | cheap | Jamba Mini 1.7 | $0.20 / $0.40 | 256K | models.litellm.ai/providers/ai21 |
| AI21 | top | Jamba Large 1.7 | $2 / $8 | 256K | same |
| Writer | mid | Palmyra X5 (deprecated 12-14) | $0.60 / $6 | 128K | dev.writer.com/home/pricing |
| Writer | top | Palmyra X6 | $2 / $8 | 1M | same |
| Upstage | cheap | Solar Mini 4.5 | $0.010 / $0.040 | 524K | console.upstage.ai/docs/models/solar-pro-4 |
| Upstage | top | Solar Pro 4 (list) | $0.30 / $1.20 | 512K | same (promo $0.15/$0.60) |
| Reka | cheap | Reka Edge | $0.10 / $0.10 | 16K | developer.reka.ai/pricing |
| Reka | mid | Reka Flash 3 | $0.10 / $0.20 | 66K | same |
| Aleph Alpha | cheap | Bienenelfe 1.1 | n/a | — | no public rate card; free on Opper |
| Liquid AI | cheap | LFM3-1.7B | n/a | 256K | liquid.ai/blog/lfm3 (2026-10-27) |
| Liquid AI | mid | LFM3-VL-2B | n/a | not stated | same |

Perplexity's pricing page now covers the Orchestrator, Agent, Search, Context, Embeddings and Decisions APIs and no longer lists Sonar per-token rates; the Orchestrator model rate card does not list Sonar either. Cohere's pricing page now shows Model Vault GPU pricing plus a legacy-model FAQ, so no current Command per-token rate is claimed.

### Open-weight hosts and aggregators

| Provider | Tier | Model | In / Out | Context | Source |
|---|---|---|---|---|---|
| DeepInfra | cheap | DeepSeek V4-Flash | $0.09 / $0.18 | 1024K | deepinfra.com/pricing |
| DeepInfra | mid | DeepSeek V4.1 Flash | $0.20 / $0.60 | 1024K | same |
| DeepInfra | top | DeepSeek V4-Pro | $1.30 / $2.60 | 1024K | same |
| Fireworks | cheap | DeepSeek V4.1 Flash | $0.30 / $1.20 | 1M | fireworks.ai/pricing |
| Fireworks | mid | GLM 5.3 | $1.40 / $4.40 | 200K | same |
| Fireworks | top | Kimi K3 | $3 / $15 | 256K | same |
| Together | cheap | Qwen3.5 9B | $0.17 / $0.25 | 128K | together.ai/pricing |
| Together | mid | GLM-5.3 | $1.40 / $4.40 | 200K | same |
| Together | top | Kimi K3 | $3 / $15 | 256K | same |
| Cerebras | cheap | Llama 3.1 8B | $0.10 / $0.10 | 128K | models.litellm.ai/providers/cerebras |
| Cerebras | mid | Qwen3 32B | $0.40 / $0.80 | 128K | same |
| Cerebras | top | Llama 3.3 70B | $0.85 / $1.20 | 128K | same |
| Groq | cheap | openai/gpt-oss-120b | $0.33 / $0.71 | 131,072 | console.groq.com/docs/models |
| OpenRouter | — | routed model | varies | varies | aggregator; 5.5% fee |
| NVIDIA NIM | — | self-hosted | $4,500/GPU/year | varies | no per-token price |

### China (CNY rows not converted)

| Provider | Tier | Model | In / Out | Source |
|---|---|---|---|---|
| Alibaba | cheap | qwen-plus | ¥0.8 / ¥2 | help.aliyun.com model-studio pricing |
| Moonshot | cheap | kimi-k2.6 | ¥6.5 / ¥27 | platform.moonshot.cn/docs/pricing/chat |
| Moonshot | mid | kimi-k3.1-pro | ¥13 / ¥68 | same |
| Moonshot | top | kimi-k3 | ¥20 / ¥100 | same |
| Zhipu | cheap | GLM-4.7-FlashX | $0.07 / $0.40 | docs.z.ai/guides/overview/pricing |
| Zhipu | mid | GLM-5.3-Flash | $0.15 / $0.50 | same |
| Zhipu | top | GLM-5.3 | $1.40 / $4.40 | same |
| MiniMax | cheap | M2.5 (deprecated) | $0.30 / $1.20 | minimax.io/platform |
| ByteDance | cheap | Doubao-Seed-2.1-turbo | ¥3 / ¥15 | volcengine.com/product/doubao |
| ByteDance | top | Doubao-Seed-2.1-pro | ¥6 / ¥30 | same |
| Baidu | cheap | ERNIE-5.5-Flash | $0.28 / $1.13 | intl.cloud.baidu.com Qianfan |
| Baidu | mid | ERNIE 5.1 | $0.56 / $2.53 | same |
| Baidu | top | ERNIE-Light-DT | $1.13 / $3.94 | same |
| Tencent | cheap | Hy4 Flash | $0.07 / $0.281 | limitdigest.com (citing TokenHub) |
| Tencent | mid | Hy3 | $0.132 / $0.528 | same |
| Tencent | top | Hy4 | $0.834 / $2.501 | same |
| StepFun | cheap | step-3.5-flash | ¥0.7 / ¥2.1 | platform.stepfun.com pricing |
| StepFun | mid | step-3.7-flash | ¥1.35 / ¥8.1 | same |
| StepFun | top | step-5 | ¥7 / ¥20 | same |

Moonshot's K2 series ends at the end of December 2026; MiniMax M2.5 is deprecated; Tencent Hy4 is half-price to 2026-12-31. These are survival/price risks, not stable rates.

---

## 3. SHORTLIST (8)

Chosen for a callable API, a plausible cheap-to-top ladder, and a mix of price and legal strength. This is the set worth certifying in #192, not a verdict.

| Provider | Why keep it | Main risk |
|---|---|---|
| **Anthropic** | strongest published LegalBench (88.56% Fable 5); clear cheap/mid/top ladder; 1M context | priced 5.5 tiers unmeasured; tokenizer inflates counts ~30% |
| **OpenAI** | best breadth; legal-tuned `gpt-6.2-astra-law` at same price; strong mid | GPT-6 tiers unmeasured; top tier is 8x the mid |
| **Google** | cheapest strong *mid* (Gemini 3.8 Flash, 86.99% LegalBench); 1M context | mid price doubles 2027-01-01; top Carbon unmeasured |
| **Microsoft** (Azure/Foundry) | low survival risk; enterprise data terms; OpenAI models; Global/US/EU Data Zones priced | Canada residency not stated in the cited Azure blog; LegalBench is OpenAI's, not an Azure-specific score |
| **Amazon** (Bedrock) | low risk; Canada region; ZDR; cheap Nova tiers up to Nova Premier; many open models | no LegalBench for Nova |
| **Cohere** | Canadian company; documented data commitments; Command A as a cheap independent critic | current per-token price not published; no LegalBench score; small trial limits |
| **Mistral** | cheap mid-tier; European option; ZDR available on stateless calls | no LegalBench; ZDR excludes agents/batch |
| **Perplexity** | live web search built in; ZDR; useful as a search/verification layer | per-token Sonar price no longer published; not a LegalBench model |

DeepSeek is the honourable cheap mention: 83.28% LegalBench at $0.15–$1.32 and a 1M window, but its open-platform training/retention terms are `NOT CHECKED`, so it is not on the safe-default list for private family-law text.

---

## 4. CRITIC ROLE (independent second-model check, step 7)

The critic must be a **different company** from the step-6 answer model, or the "double-check" is not independent.

| Step-6 answer model | Recommended critic | Why |
|---|---|---|
| OpenAI GPT-6.2 Astra | **Anthropic Opus 5.5** or **Google Gemini 4 Carbon** | different vendor, top-tier reasoning, published legal strength |
| Anthropic Opus 5.5 | **OpenAI GPT-6.2 Astra** or **Google Gemini 4 Carbon** | same logic, reversed |
| Google Gemini 4 Carbon | **Anthropic Opus 5.5** or **OpenAI GPT-6.2 Astra** | same logic, reversed |
| any of the above, on a budget | **Cohere Command A** | different vendor, documented data terms; current per-token price pending |
| any of the above, cheapest check | **Mistral Small 4** or **Gemini 3.8 Flash** | ~$0.15/$0.60 and ~$0.75/$3.75, different vendor |

**GitHub Copilot is not a valid critic.** It has **no public inference API** for a third-party product to call, the Copilot SDK only embeds its own agent runtime, and **GitHub Models was retired on 2026-07-30**. Its consumer Free/Pro plans also train on data unless you opt out. Do not design the pipeline around it. See §8.

---

## 5. COST PER RESEARCH QUESTION (shortlist)

Same formula and token sets as `CASELAW_COST_2026-12.md`: `(input × $/M + output × $/M) ÷ 1,000,000`.

- **Budget** — cheap tier every step (216k in / 17.5k out).
- **Balanced** — cheap for steps 1, 2, 4, 5; mid for step 6; code-only step 7 (206k in / 17k out).
- **Best** — cheap 1, 2, 4; mid 5 and 7; top 6 (216k in / 17.5k out).

| Provider | Budget | Balanced | Best |
|---|---|---|---|
| Anthropic | $0.0303 | $0.0814 | $0.5936 |
| OpenAI | $0.0303 | $0.0538 | $0.4636 |
| Google | $0.1085 | $0.1142 | $0.3048 |
| Mistral | $0.0233 | $0.0243 | $0.0521 |
| Amazon | $0.0100 | $0.0102 | $0.0349 |
| Microsoft | $0.0303 | $0.0814 | $0.7586 |
| Cohere | pending price | pending price | pending price |
| Perplexity | pending price | pending price | pending price |

**Reading.** Mistral (Best ~$0.05) and Amazon (Best ~$0.03) are the cheapest credible ladders. Microsoft's Best is now the most expensive (~$0.76) because its top Astra is $10/$50, though its Budget matches Anthropic. Anthropic and OpenAI are ~$0.46–$0.59 on Best because step 5 reads 175k tokens on a mid model and step 6 answers on a top model. Google's Balanced at ~$0.11 is the best value among the frontier three. Cohere and Perplexity are pending price: neither currently publishes a per-token rate we could quote. The mixed set-ups from the baseline still stand: quality-first ~$0.29, cost-first ~$0.16 per question.

Ranges widen 2–4x when step 5 is priced at its high end (400k in / 20k out) — see the baseline §4e. These are cents per question except the top-heavy set-ups.

---

## 6. DATA TERMS

For private or client family-law text, the question is: does the provider train on API data, and how long is it kept?

| Provider | Trains on API data? | Retention | Source |
|---|---|---|---|
| OpenAI | No unless opt-in | abuse logs up to 30 days; ZDR on approval | platform.openai.com/docs/guides/your-data |
| Google Gemini | Paid: no. Free: yes | see terms | ai.google.dev/gemini-api/terms |
| Anthropic | No for commercial by default | inputs/outputs deleted within 30 days except Files/ZDR | privacy.anthropic.com |
| Microsoft Azure | No; prompts not available to OpenAI | enterprise terms | Azure/OpenAI data docs |
| Amazon Bedrock | No; not shared with model providers | ZDR supported | repost.aws Bedrock data-use note |
| Cohere | Opt out in dashboard; 30-day deletion; private deployment sees no inputs | 30 days logged | cohere.com/enterprise-data-commitments |
| Mistral | ZDR only for pay-as-you-go stateless calls | not for Vibe/Chat/agents/batch | help.mistral.ai article 347612 |
| Perplexity | No; Sonar API ZDR | billing metadata only | docs.perplexity.ai/guides/privacy-security |
| DeepSeek | `NOT CHECKED` | `NOT CHECKED` | open-platform terms not extracted |
| GitHub Copilot | Free/Pro train unless opt out (Apr 2026); Business/Enterprise do not | per plan | docs.github.com Copilot model hosting |
| China providers | `NOT CHECKED` | `NOT CHECKED` | do not assume safe for private text |

**Safe-by-default for private legal text:** paid OpenAI, paid Google, paid Anthropic, Azure, Bedrock, Cohere, Mistral (stateless), Perplexity. **Do not** send private text to free tiers (Google free trains; Copilot Free/Pro train) and **do not assume** DeepSeek or the other China providers are safe until their terms are written down.

---

## 7. SURVIVAL RISK (six-month view)

A judgement call, not a quoted fact — label it as such.

| Risk | Providers | Reasoning |
|---|---|---|
| **low** | Anthropic, OpenAI, Google, Microsoft, Amazon | large revenue, enterprise contracts, model-plus-cloud |
| **medium** | DeepSeek, Cohere, Mistral, Perplexity, xAI, IBM, NVIDIA, the open-weight hosts, the China clouds | viable but dependent on one market, one product or promotions |
| **high** | Writer, Upstage, Reka, Aleph Alpha, Liquid AI, StepFun | small, specialist, or already deprecating models |

Micah's worry — "not sure who survives six months" — is best answered by **not betting the pipeline on one small vendor**. Use a frontier model for the final answer, and keep the critic and retrieval on a different, larger vendor.

---

## 8. DROPPED, WITH REASONS

| Provider | Reason |
|---|---|
| **Apple (Foundation Models)** | Native Swift API for on-device and Private Cloud Compute; **no third-party server/cloud inference API** a product can call. |
| **GitHub Copilot** | **No public inference API** for third-party products; the Copilot SDK (public preview) only embeds its own runtime ([setup docs](https://docs.github.com/en/copilot/how-tos/copilot-sdk/setup/choosing-a-setup-path)); **GitHub Models was retired on 2026-07-30** ([changelog](https://github.blog/changelog/2026-07-30-github-models-is-now-retired/), [docs](https://docs.github.com/en/github-models)); Free/Pro train by default. Useful as an editor, not as a pipeline model or critic. |

**Legal-AI research tools are not model APIs** and were not priced as providers: Alexi, Blue J (from $1,498/yr/user, AWS us-east-1), CoCounsel (Westlaw/Practical Law Canada), Lexis+ AI / Protégé, vLex Vincent (now Vincent by Clio), Harvey ("several hundred $/user/month"), Clio Manage (from $69 CAD/user/month; has an API, but practice management only). None publishes a per-token rate or a callable legal-research answer API in this sweep. They are competitors or complements, not building blocks.

---

## 9. RECOMMENDATION FOR #192

1. **Default to Balanced.** Google Balanced (~$0.11) or OpenAI Balanced (~$0.05) is cents per question; Anthropic Balanced (~$0.08) buys the strongest published legal score.
2. **Put a top model on step 6 only** (Opus 5.5 or GPT-6.2 Astra), and keep steps 1, 2, 4 cheap.
3. **Use a different vendor for the step-7 critic** (Anthropic ↔ OpenAI/Google, or Cohere Command A on a budget). Do **not** use GitHub Copilot.
4. **Measure tokens per model** before cross-provider arithmetic; Anthropic 4.7+ inflates counts ~30%.
5. **Certify the shortlist in #192**, not the whole sweep. The sweep is the menu; #192 is the taste test.
6. **Re-check in 30 days.** Gemini mid doubles January 1; Chinese promotions end in December; MiniMax and Moonshot are retiring models.

Until #192 reports, treat quality-first (~$0.29/question) as the working estimate and the LegalBench column as a shortlist, not a verdict.

---

## SOURCES (new providers read 2026-12-07 unless noted)

- OpenAI, Google, Anthropic, DeepSeek — see `CASELAW_COST_2026-12.md` (2026-12-06).
- Microsoft Foundry GPT-6 — azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/
- Amazon Bedrock/Nova — models.litellm.ai/providers/bedrock
- Cohere — cohere.com/pricing (Model Vault GPU pricing + legacy FAQ) ; cohere.com/enterprise-data-commitments
- Mistral — docs.mistral.ai/inference/pricing ; help.mistral.ai/en/articles/347612
- Perplexity — docs.perplexity.ai/pricing ; docs.perplexity.ai/docs/orchestrator/models ; docs.perplexity.ai/guides/privacy-security
- xAI — docs.x.ai/developers/pricing
- AI21 — models.litellm.ai/providers/ai21
- Writer — dev.writer.com/home/pricing
- Upstage — console.upstage.ai/docs/models/solar-pro-4
- Reka — developer.reka.ai/pricing
- Aleph Alpha — docs.aleph-alpha.com (no public rate card)
- Liquid AI — liquid.ai/blog/lfm3 (2026-10-27)
- DeepInfra — deepinfra.com/pricing
- Fireworks — fireworks.ai/pricing
- Together — together.ai/pricing
- Cerebras — models.litellm.ai/providers/cerebras
- Groq — console.groq.com/docs/models
- OpenRouter — openrouter.ai/pricing
- IBM watsonx — ibm.com/products/watsonx-ai (per-model table truncated)
- NVIDIA NIM — docs.api.nvidia.com/nim/docs/run-anywhere
- Alibaba — help.aliyun.com/zh/model-studio/model-pricing
- Moonshot — platform.moonshot.cn/docs/pricing/chat
- Zhipu — docs.z.ai/guides/overview/pricing
- MiniMax — minimax.io/platform
- ByteDance — volcengine.com/product/doubao
- Baidu — intl.cloud.baidu.com/en/doc/qianfan/s/Jm8r1826a-intl-en
- Tencent — limitdigest.com (citing TokenHub)
- StepFun — platform.stepfun.com/docs/zh/guides/pricing/details
- GitHub Copilot — docs.github.com/en/copilot/reference/ai-models/model-hosting ; docs.github.com/en/copilot/how-tos/copilot-sdk/setup/choosing-a-setup-path ; github.blog/changelog/2026-07-30-github-models-is-now-retired ; docs.github.com/en/github-models
- Legal AI pricing — oathlamp.ca (2026-11-01)

**WHAT YOU NEED TO DO NEXT:** Review this file and `providers_2026-12.json` in the draft PR, then tell #192 whether to certify the 8-provider shortlist with Balanced as the default. Nothing else is needed from you.
