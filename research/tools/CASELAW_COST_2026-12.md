# CASELAW COST 2026-12 — Prices, legal quality, usable context, data terms, and the cost of one research question

FOR: Micah (UCLRCDE case-law search) · FROM: OpenCode (research) · ABOUT: what each paid model costs, how good it is at legal work, how much context it really uses, what the provider does with the data, and the cost of one research question at **Budget / Balanced / Best**.

Every price below is quoted from the provider's own pricing page and **date-checked 2026-12-06**. Where a number is not published, this file says so; it does not guess. `VERIFIED` = quoted from the linked page on the date shown. `NOT CHECKED` = not found, or not quoted, and therefore not claimed.

**Two caveats that apply to the whole file.**

1. **Token counts are not comparable across providers.** Claude 4.7 and later (so Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable 5.x) use a newer tokenizer that "produces approximately 30% more tokens for the same text" ([Anthropic pricing page](https://platform.claude.com/docs/en/about-claude/pricing)). The token estimates below are generic. If you measure the *same* text on an Anthropic 4.7+ model, expect roughly 30% more tokens and therefore ~30% higher Anthropic cost than the table shows. Measure tokens per model before trusting a comparison.
2. **LegalBench is a proxy, not case-law retrieval quality.** The scores in §2 are legal-reasoning QA scores. They say nothing directly about quote accuracy, citation accuracy, or long-judgment reading. §2b covers long context separately, and the #192 certification (§7) is what must actually test the pipeline.

---

## 1. PRICE TABLE (quoted, 2026-12-06)

All prices in **USD per 1 million tokens (MTok)**. "Cache read" is the price to read a cached prompt prefix. "Batch" is the discount for asynchronous batch processing. Context is input window / maximum output.

### Anthropic — [platform.claude.com/docs/en/about-claude/pricing](https://platform.claude.com/docs/en/about-claude/pricing)

| Model | Tier we use it for | Input | Output | Cache read | 5m cache write | 1h cache write | Batch | Context / max out | Date checked |
|---|---|---|---|---|---|---|---|---|---|
| Claude Fable 5.2 | top-plus | $8 | $40 | $0.20 | $10 | $16 | 50% | 1M / 128K | 2026-12-06 |
| Claude Fable 5.1 | top-plus | $10 | $50 | $0.25 | $12.50 | $20 | 50% | 1M / 128K | 2026-12-06 |
| Claude Fable 5 | top | $10 | $50 | $1.00 | $12.50 | $20 | 50% | 1M / 128K | 2026-12-06 |
| **Claude Opus 5.5** | **top** | **$4** | **$20** | **$0.20** | **$5** | **$8** | **50%** | **1M / 128K** | 2026-12-06 |
| Claude Opus 5 | top | $5 | $25 | $0.50 | $6.25 | $10 | 50% | 1M / 128K | 2026-12-06 |
| **Claude Sonnet 5.5** | **mid** | **$2** | **$10** | **$0.10** | **$2.50** | **$4** | **50%** | **1M / 128K** | 2026-12-06 |
| **Claude Haiku 5.5** (prompt ≤100k tokens) | **cheap** | **$0.10** | **$0.50** | **$0.01** | **$0.125** | **$0.20** | **50%** | **1M / 128K** | 2026-12-06 |
| Claude Haiku 5.5 (prompt >100k tokens) | cheap, long prompt | $0.50 | $2.50 | $0.05 | $0.625 | $1.00 | 50% | 1M / 128K | 2026-12-06 |
| Claude Haiku 4.5 | cheap, older | $1 | $5 | $0.10 | $1.25 | $2.00 | 50% | NOT CHECKED | 2026-12-06 |

- Cache reads are **0.05x** base for Opus 5.5 and Sonnet 5.5, **0.025x** for Fable 5.2/5.1, **0.1x** for Haiku 5.5 and older models. 5-minute writes are **1.25x**, 1-hour writes **2x** ([same page](https://platform.claude.com/docs/en/about-claude/pricing)).
- **Haiku 5.5 long-prompt trap:** the price is set per *request*. A request over 100,000 prompt tokens pays 5x, even if part of the prompt is a cache hit. Keep step-5 calls to **one judgment per request** to stay under 100k.
- Fast mode (lower latency, up to 2.5x output tokens/sec) is available but costs more: Opus 5.5 $8/$40, Fable 5.2 $16/$80. It does **not** work with the Batch API.

### OpenAI — [platform.openai.com/docs/pricing](https://platform.openai.com/docs/pricing)

Short context = ≤272K input tokens; long context = >272K. Standard prices (long-context price in parentheses).

| Model | Tier we use it for | Input | Output | Cached input | 30m write / 12h write | Batch | Context / max out | Date checked |
|---|---|---|---|---|---|---|---|---|
| **gpt-6.2-astra** | **top** | **$8** ($16) | **$40** ($60) | **$0.40** | $10 / $20 | **50%** | **1.05M / 128K** | 2026-12-06 |
| gpt-6.2-sol | mid-plus | $2 ($4) | $10 ($15) | $0.10 | $2.50 / $5 | 50% | 1.05M / 128K | 2026-12-06 |
| **gpt-6.1-terra** | **mid** | **$1** ($2) | **$5** ($7.50) | **$0.05** | $1.25 / $2.50 | **50%** | **1.05M / 128K** | 2026-12-06 |
| **gpt-6-luna** | **cheap** | **$0.10** ($0.20) | **$0.50** ($0.75) | **$0.01** | $0.125 / $0.25 | **50%** | **1.05M / 128K** | 2026-12-06 |
| gpt-5.6-sol | mid-plus, older | $5 ($10) | $30 ($45) | $0.50 | $6.25 / $12.50 | 50% | NOT CHECKED | 2026-12-06 |
| gpt-5.5 | older | $5 ($10) | $30 ($45) | $0.50 | — | 50% | NOT CHECKED | 2026-12-06 |

- **Legal-tuned configurations exist at the same price.** The pricing page lists `gpt-6.2-astra-law` at $8/$40 short and $16/$60 long (batch $4/$20), and `gpt-6-astra-law` at $10/$50, "promotional pricing … at least through December 31, 2026" ([pricing page](https://platform.openai.com/docs/pricing)). **No LegalBench score is published for either law configuration** — `NOT CHECKED`. This is a candidate to add to #192.
- Background/2-hour/8-hour discounted completion windows exist (30% / 40% off) but are **not usable for instant answers**; do not include them in the live product.
- The models page states 1.05M context and 128K max output for GPT-6.2 Astra/Sol, GPT-6.1 Terra and GPT-6 Luna ([platform.openai.com/docs/models](https://platform.openai.com/docs/models)).

### Google — [ai.google.dev/gemini-api/docs/pricing](https://ai.google.dev/gemini-api/docs/pricing)

| Model | Tier we use it for | Input | Output | Caching | Batch | Context / max out | Date checked |
|---|---|---|---|---|---|---|---|
| **Gemini 4 Carbon** | **top** | **$4** | **$20** | explicit caching, paid tier | **50%** | 1M shared | 2026-12-06 |
| Gemini 4 Neon | top | $3 | $15 | explicit caching, paid tier | 50% | 1M shared | 2026-12-06 |
| Gemini 4 Hydrogen | mid-plus | $1.50 | $7.50 | explicit caching, paid tier | 50% | 1M shared | 2026-12-06 |
| **Gemini 3.8 Flash** | **mid** | **$0.75**¹ | **$3.75**¹ | explicit caching, paid tier | **50%** | 1M in / 64K out | 2026-12-06 |
| Gemini 3.6 Flash | mid, older | $0.75¹ | $3.75¹ | explicit caching, paid tier | 50% | 1M in / 64K out | 2026-12-06 |
| **Gemini 3.5 Flash-Lite** | **cheap** | **$0.30** | **$2.50** | explicit caching, paid tier | **50%** | 1M in / 64K out | 2026-12-06 |

¹ Gemini 3.8 Flash and 3.6 Flash are $0.75/$3.75 **through 2026-12-31 only**; from 2027-01-01 they double to $1.50/$7.50. This report is priced at the current rate and flags the change.
Gemini 4 family: 1M tokens shared across input, thinking and output. Earlier Gemini 3 and 2.5 models: separate 1M input and 64K output budgets ([long-context doc](https://ai.google.dev/gemini-api/docs/long-context)). Explicit context caching is on the paid tier only; the free tier is used to improve Google's products (see §3).

### DeepSeek — [api-docs.deepseek.com/quick_start/pricing](https://api-docs.deepseek.com/quick_start/pricing)

Off-peak / peak. Off-peak is half of peak. Peak hours are **01:00–04:00 and 06:00–10:00 UTC, Monday–Friday**, excluding Chinese public holidays; all other hours, weekends and Chinese holidays are off-peak.

| Model (version) | Tier we use it for | Input (cache miss) | Output | Cache hit | Batch | Context / max out | Date checked |
|---|---|---|---|---|---|---|---|
| **deepseek-flash** (DeepSeek-V4.1-Flash-1017) | **cheap** | **$0.15 / $0.30** | **$0.60 / $1.20** | **$0.003 / $0.006** | none; off-peak = 50% | 1M / 384K | 2026-12-06 |
| **deepseek-v4-pro** (DeepSeek-V4-Pro-0813) | **top** | **$0.66 / $1.32** | **$1.98 / $3.96** | **$0.022 / $0.044** | none; off-peak = 50% | 1M / 384K | 2026-12-06 |

DeepSeek has only two models, so "mid" and "top" both map to V4-Pro; the setups below use V4-Pro at off-peak for "mid". Search API and Fetch API are $0.75 per 1,000 successful requests, but server-side search/fetch triggered *by the model* has not been billed separately since 2026-11-18; the returned content is billed as normal tokens ([same page](https://api-docs.deepseek.com/quick_start/pricing)).

---

## 2. LEGAL QUALITY EVIDENCE

Source: Vals AI LegalBench leaderboard, [vals.ai/benchmarks/legal_bench](https://www.vals.ai/benchmarks/legal_bench), **page updated 2026-10-13** (read 2026-12-06). Percentages are the leaderboard's displayed scores; "price" is the price the leaderboard displays, which in one case differs from the current pricing page (footnoted).

| Rank | Model | LegalBench | Leaderboard price | Note |
|---|---|---|---|---|
| 1 | Claude Fable 5 | 88.56% | $10 / $50 | current top |
| 2 | Claude Fable 5.1 | 88.51% | not captured | top-plus |
| 3 | Gemini 4 Argon | 88.30% | $2 / $10 | **deprecated; routes to Gemini 4 Carbon on 2026-12-15** |
| 5 | Gemini 3.1 Pro Preview (02/26) | 87.40% | not captured | older preview |
| 6 | Gemini 3.7 Flash | 87.26% | not captured | older Flash |
| 8 | **Gemini 3.8 Flash** | **86.99%** | **$0.75 / $3.75**¹ | current mid |
| 9 | Claude Opus 5 | 86.97% | $5 / $25 | current-ish top |
| 10 | **GPT-5.6 Sol** | **86.97%** | **$4 / $20**² | older mid-plus |
| 12 | Gemini 3.6 Flash | 86.70% | not captured | older Flash |
| 13 | GPT 5.5 | 86.52% | not captured | older |
| 17 | GPT 5.4 (xhigh) | 86.04% | not captured | older |
| 18 | GPT 5 | 86.02% | not captured | older |
| 22 | Claude Opus 4.6 (Thinking) | 85.30% | not captured | older |

Additional scores reported on the same leaderboard (not all ranked in the excerpt above): GPT-5.6 Terra 85.11%, Gemini 3.5 Flash Lite 84.07%, Claude Sonnet 4.5 Thinking 84.08%, Claude Sonnet 5 83.92%, Claude Opus 4.8 83.57%, DeepSeek V4.1 Flash 83.28%, DeepSeek V4 Pro-0813 82.36%, Claude Sonnet 4.6 82.12%, Claude Haiku 4.5 Thinking 81.24%, GPT 5 Mini 81.77%, GPT 5 Nano 50.13%.

¹ Leaderboard price matches the current Gemini 3.8 Flash price until 2026-12-31; it doubles on 2027-01-01.
² The leaderboard shows $4/$20 for GPT-5.6 Sol; the current pricing page shows **$5/$30** (short) / $10/$45 (long). Treat the current page as authoritative.

**Models with no published LegalBench number (state plainly, do not infer):** Claude Haiku 5.5, Claude Sonnet 5.5, Claude Opus 5.5, GPT-6.2 Astra, GPT-6.2 Sol, GPT-6.1 Terra, GPT-6 Luna, Gemini 4 Carbon, Gemini 4 Neon, Gemini 4 Hydrogen, `gpt-6.2-astra-law`, `gpt-6-astra-law`. The leaderboard notes Gemini 4 Carbon has no score. These are exactly the models this report prices, so **the cheap and mid tiers we might use are largely unmeasured on LegalBench** — #192 must fill that gap.

**What the evidence does and does not say.** It says the frontier tier clusters around 86–89% and the value tier (Gemini 3.8 Flash, DeepSeek V4) lands around 82–87%. It does **not** say a cheaper model is accurate enough for case-law work: LegalBench is not quote accuracy, not citation accuracy, and not long-judgment faithfulness.

---

## 2b. USABLE / EFFECTIVE CONTEXT

Long-context benchmarks that predate the 2026 frontier models are the only public numbers, and they consistently show *effective* context far below the advertised window. Quote the numbers, then say plainly where they do not exist.

**RULER** ([arXiv 2404.06654](https://arxiv.org/abs/2404.06654), Table 3): only Gemini-1.5-Pro, GPT-4 and open models are tested; ~half of the 17 models degrade at **32K**. No 2026 frontier model is covered — `NOT CHECKED` for our models.

**NoLiMa** ([arXiv 2502.05167v3](https://arxiv.org/abs/2502.05167); [github.com/adobe-research/NoLiMa](https://github.com/adobe-research/NoLiMa)): effective length collapses well before the advertised window:

| Model | Advertised context | Effective context (NoLiMa) |
|---|---|---|
| GPT-4.1 | 1M | 16K |
| GPT-4o | 128K | 8K |
| Claude 3.5 Sonnet | 200K | 4K |
| Gemini 1.5 Pro | 2M | 2K |
| Llama 3.3 70B | 128K | 2K |

No current-2026 model appears — `NOT CHECKED` for our models.

**HELMET** ([princeton-nlp.github.io/HELMET](https://princeton-nlp.github.io/HELMET), ICLR 2025): 59 long-context models, but the newest is Gemma 3 12B (March 2025). `NOT CHECKED` for 2026 models.

**LongBench v2** ([arXiv 2412.15204](https://arxiv.org/abs/2412.15204)): 25 results, mostly self-reported, including Claude Opus 4.5 64.4% and DeepSeek V3 48.7%. **Fiction.LiveBench** ([fiction.live/bench](https://fiction.live/bench)): GPT 5 97.2%, DeepSeek V3.2 Exp 83.3%. These are the closest public long-context numbers to the current generation, but neither is case-law specific.

**Third-party 2026 scoreboards** (e.g. alatirok on MRCR v2/RULER/LongBench v2; contracollective on Gemini 3.5 Pro vs Claude Opus 5) exist, but they are `NOT CHECKED` and one table is explicitly labelled "numbers illustrative." Do not treat them as vendor results.

**Vendor guidance (quoted, 2026-12-06):**
- **Anthropic** ([context windows](https://platform.claude.com/docs/en/build-with-claude/context-windows)): warns about "context rot," recommends compaction; Claude 4.6+ (except Haiku 5.5) include the full 1M window at standard pricing; Haiku 5.5 is 1M but charges more above 100k.
- **OpenAI** ([pricing](https://platform.openai.com/docs/pricing)): 272K is the short/long boundary; above it the same model charges roughly double. Models page: 1.05M context, 128K max output for the GPT-6 family.
- **Google** ([long context](https://ai.google.dev/gemini-api/docs/long-context)): Gemini 4 shares 1M across input, thinking and output; earlier Gemini 3/2.5 keep separate 1M input and 64K output budgets.
- **DeepSeek** ([pricing](https://api-docs.deepseek.com/quick_start/pricing)): 1M context, 384K max output.

**Practical reading for UCLRCDE:** the pipeline reads 5–10 full judgments of 15–40k tokens each (75k–400k total). Every provider's *advertised* window covers that, but the public effective-context numbers say not to trust a single giant call. Read **one judgment per request** (keeps Haiku 5.5 under 100k and keeps each call inside the measured-effective range) and quote-check per judgment.

---

## 3. DATA TERMS (matters for future family-law documents)

Quoted from each provider's own policy, date checked 2026-12-06.

| Provider | Training on API data by default? | Retention | Quote / source |
|---|---|---|---|
| **OpenAI** | **No** — "we do not use data submitted to the API to train or improve our models unless you explicitly opt in" (since 2023-03-01) | abuse-monitoring logs up to **30 days** by default; zero-data-retention / modified monitoring available with approval | [platform.openai.com/docs/guides/your-data](https://platform.openai.com/docs/guides/your-data) |
| **Google Gemini API** | **Free tier: yes** — content is used to improve Google's products. **Paid tier: no.** Paid tier required in EEA/CH/UK. | not quoted here; see terms | [ai.google.dev/gemini-api/terms](https://ai.google.dev/gemini-api/terms) (effective 2026-03-23) |
| **Anthropic** | **No** for commercial products by default | API inputs/outputs auto-deleted within **30 days**, except Files API and zero-data-retention agreements | [privacy.anthropic.com/en/articles/7996866](https://privacy.anthropic.com/en/articles/7996866), [7996868](https://privacy.anthropic.com/en/articles/7996868) (2026-08-18) |
| **DeepSeek** | **`NOT CHECKED`** — on the open platform the developer is the controller; the consumer privacy policy (2026-02-10) does not cover open-platform processing; the Open Platform ToS (released 2026-04-22, effective 2026-04-29) was not fully extracted for training/retention terms | `NOT CHECKED` | [consumer policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html); [Open Platform ToS](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html) |

**Consequence:** for private or client family-law text, the safe-by-default lanes are **paid** OpenAI, **paid** Google (paid tier only), and **paid** Anthropic. **Do not send private legal text to the Gemini free tier** (it trains on the data) and **do not assume DeepSeek is safe** until its retention/training terms are read and written down. Free-lane prototyping (NVIDIA, Groq, Zen, etc.) stays on public or made-up text only, as `PROVIDERS.md` already says.

---

## 4. COST PER RESEARCH QUESTION

### 4a. Token estimates (checked and corrected)

The issue's estimates are per step, but two were ambiguous. Corrected to totals per question:

| Step | Model tier | Input tokens | Output tokens | Note |
|---|---|---|---|---|
| 1. Understand question/doc | cheap | 3,000–5,000 | 1,000 | as given |
| 2. Write searches | cheap | 2,000 | 1,000 | as given |
| 3. Run searches (A2AJ, CanLII, bcitator) | — | 0 | 0 | no model tokens |
| 4. Rank ~50 results | cheap | 10,000 | 2,000 | as given |
| 5. Read 5–10 full judgments, pull quotes | mid (long context) | **75,000–400,000** (5–10 × 15–40k) | **5,000–20,000** (5–10 × 1–2k) | **corrected: the issue's "15–40k / 1–2k" is per judgment, not per step** |
| 6. Final answer from quotes only | top | 10,000–20,000 | 2,000–3,000 | as given |
| 7. Verify (code quote match) | — | 0 | 0 | code match |
| 7. Verify (second-model check, Best only) | mid | ~10,000 | ~500 | as given |

Reference (midpoint) used below: step 5 = 7 judgments × 25k in / 1.5k out = **175,000 in / 10,500 out**; steps 1,2,4,6,7 = 41,000 in / 7,000 out. Total ≈ **216,000 in / 17,500 out** per question.

### 4b. Tiers used in the arithmetic

| Provider | Cheap | Mid | Top |
|---|---|---|---|
| Anthropic | Haiku 5.5 $0.10/$0.50 | Sonnet 5.5 $2/$10 | Opus 5.5 $4/$20 |
| OpenAI | GPT-6 Luna $0.10/$0.50 | GPT-6.1 Terra $1/$5 | GPT-6.2 Astra $8/$40 |
| Google | Gemini 3.5 Flash-Lite $0.30/$2.50 | Gemini 3.8 Flash $0.75/$3.75 | Gemini 4 Carbon $4/$20 |
| DeepSeek | deepseek-flash $0.15/$0.60 (off-peak) | deepseek-v4-pro $0.66/$1.98 (off-peak) | deepseek-v4-pro (same; peak $1.32/$3.96) |

### 4c. The three set-ups

- **Budget** — cheapest tier every step; step 7 is code-quote-match only (0 tokens).
- **Balanced** — cheap tier for steps 1, 2, 4, 5; mid tier for step 6; step 7 code-only.
- **Best** — cheap tier for 1, 2, 4; mid for 5; top for 6; second-model check in 7 (a different mid model from step 6's top model).

### 4d. Worked arithmetic (Best, Anthropic)

Formula: `(input_tokens × $/M + output_tokens × $/M) ÷ 1,000,000`.

- Step 1: (4,000 × $0.10 + 1,000 × $0.50)/1e6 = **$0.00090**
- Step 2: (2,000 × $0.10 + 1,000 × $0.50)/1e6 = **$0.00070**
- Step 3: **$0**
- Step 4: (10,000 × $0.10 + 2,000 × $0.50)/1e6 = **$0.00200**
- Step 5: (175,000 × $2 + 10,500 × $10)/1e6 = 0.350 + 0.105 = **$0.45500**
- Step 6: (15,000 × $4 + 2,500 × $20)/1e6 = 0.060 + 0.050 = **$0.11000**
- Step 7: (10,000 × $2 + 500 × $10)/1e6 = 0.020 + 0.005 = **$0.02500**
- **Total = $0.59360 per question**

Same method for the other providers gives the step-5 line: OpenAI Best (Terra) = 0.175 + 0.0525 = $0.2275; Google Best (Flash 3.8) = 0.13125 + 0.039375 = $0.170625; DeepSeek Best (V4-Pro off-peak) = 0.1155 + 0.02079 = $0.13629.

### 4e. Results per research question (USD)

| Provider | Budget | Balanced | Best |
|---|---|---|---|
| Anthropic | $0.0291 | $0.0814 | $0.5936 |
| OpenAI | $0.0291 | $0.0538 | $0.4636 |
| Google | $0.1043 | $0.1142 | $0.3048 |
| DeepSeek (off-peak) | $0.0411 | $0.0522 | $0.1577 |
| **Mixed best-of-breed** | — | — | **$0.2936** |
| **Mixed cost-first** | — | — | **$0.1565** |

**Ranges** (step 5 at its low 75k/5k and high 400k/20k):

| Provider / set-up | Low | Mid | High |
|---|---|---|---|
| Anthropic Budget | $0.0163 | $0.0291 | $0.0564 |
| Anthropic Balanced | $0.0686 | $0.0814 | $0.1086 |
| Anthropic Best | $0.3386 | $0.5936 | $1.1386 |
| OpenAI Budget | $0.0163 | $0.0291 | $0.0564 |
| OpenAI Balanced | $0.0411 | $0.0538 | $0.0811 |
| OpenAI Best | $0.3361 | $0.4636 | $0.7361 |
| Google Budget | $0.0606 | $0.1043 | $0.1956 |
| Google Balanced | $0.0704 | $0.1142 | $0.2054 |
| Google Best | $0.2092 | $0.3048 | $0.5092 |
| DeepSeek Budget | $0.0228 | $0.0411 | $0.0805 |
| DeepSeek Balanced | $0.0339 | $0.0522 | $0.0916 |
| DeepSeek Best | $0.0809 | $0.1577 | $0.3251 |
| Mixed quality-first | $0.1980 | $0.2936 | $0.4980 |
| Mixed cost-first | $0.0796 | $0.1565 | $0.3238 |

**Mixed best-of-breed** = Haiku 5.5 for steps 1/2/4, Gemini 3.8 Flash for step 5 and the step-7 check, Opus 5.5 for step 6. **Mixed cost-first** = Haiku 5.5 for 1/2/4, DeepSeek V4-Pro for 5/6, deepseek-flash for the check. The quality-first mix is ~2x the cost-first mix but puts a stronger model on the final answer.

**Reading.** Every set-up is cents per question except Anthropic Best (~$0.59) and OpenAI Best (~$0.46), driven almost entirely by step 5 reading 175k tokens on a mid/top model. The cheapest credible path is **Google Balanced at ~$0.11** or **DeepSeek Balanced at ~$0.05**. The quality-first mix at ~$0.29 is likely the best value for real case-law work — but #192 must decide, because the cheap/mid models have no LegalBench score.

---

## 5. WHERE PROMPT CACHING AND BATCHING CUT COST

**Prompt caching** pays when the same long text is sent more than once (a repeated system prompt, or the same judgment re-read across related questions).

- **Anthropic**: cache read is 0.05x base on Opus 5.5/Sonnet 5.5 and 0.1x on Haiku 5.5. A 5-minute write costs 1.25x and is already worth it after **one** cache read; a 1-hour write costs 2x and pays off after **two** reads ([pricing page](https://platform.claude.com/docs/en/about-claude/pricing)). Example: 175k tokens on Sonnet 5.5, one write then one read = $0.4375 + $0.0175 = **$0.455**, versus two uncached reads at $0.35 each = $0.70.
- **OpenAI**: cached input is up to 95% off (Astra $0.40 vs $8; Terra $0.05 vs $1; Luna $0.01 vs $0.10 is 90% off); cache writes are $10/$20 per MTok (30m/12h) on Astra. Caching is on by default for supported models.
- **Google**: explicit context caching is on the **paid** tier only; Batch API is **50%** off ([pricing](https://ai.google.dev/gemini-api/docs/pricing)).
- **DeepSeek**: disk cache hits are ~2–3% of the miss price ($0.003 vs $0.15 for Flash; $0.022 vs $0.66 for V4-Pro), plus the automatic **50% off-peak** discount.

**Batching** is 50% off at Anthropic, OpenAI and Google. It is **not** usable for the live product (the issue requires instant answers), but it **is** usable for #192 certification runs, which are offline. DeepSeek has no batch discount; its off-peak window is the equivalent (~50% off).

**Practical rule:** cache the shared system prompt and any judgment that will be re-read; batch only certification/eval traffic; keep step-5 requests one-judgment-per-call.

---

## 6. TIER PRICE RATIOS PER PROVIDER

| Provider | Cheap → Mid (input / output) | Mid → Top (input / output) | Cheap → Top (input / output) |
|---|---|---|---|
| Anthropic | 20x / 20x | 2x / 2x | 40x / 40x |
| OpenAI | 10x / 10x | 8x / 8x | 80x / 80x |
| Google | 2.5x / 1.5x | 5.3x / 5.3x | 13.3x / 8x |
| DeepSeek (off-peak) | 4.4x / 3.3x | 1x / 1x (same model) | 8.8x / 6.6x (off-peak → V4-Pro peak) |

**What the ratios mean.** Anthropic and OpenAI price the jump from cheap to top steeply (40x and 80x); Google's Flash is only 2.5x/1.5x over Flash-Lite, so the mid tier is the obvious default there, and the jump to Carbon is 5.3x. OpenAI's mid-to-top jump (8x) is the most punishing, which is why OpenAI Best is expensive on step 6. DeepSeek's only real tier jump is Flash → V4-Pro (~4x); time-of-day then adds another 2x.

---

## 7. RECOMMENDATION FOR CERTIFICATION TESTING (#192)

Use **Balanced as the production default** and **Best only for step 6 (final answer)** plus step 5 when judgments are long. Do not pay top-tier prices for steps 1, 2 or 4 — they are classification/ranking, not legal reasoning.

Concrete starting set for #192 (test, do not assume):

| Step | Recommended model | Why |
|---|---|---|
| 1, 2, 4 | Haiku 5.5 or GPT-6 Luna | cheapest; no legal-reasoning load |
| 5 (read judgments) | Gemini 3.8 Flash or GPT-6.1 Terra | long context at low cost; Gemini 3.8 Flash has a published 86.99% LegalBench |
| 6 (final answer) | Opus 5.5 or GPT-6.2 Astra (or `gpt-6.2-astra-law`) | top-tier legal reasoning; Astra-law is same price and untested |
| 7 (verify) | a different mid model from step 6's family | independent check |

Test matrix for #192:
1. **Balanced vs Best per provider** on a made-up gold set — does the top tier buy measurable accuracy, or only cost?
2. **Fill the LegalBench gap** for Haiku 5.5, Sonnet 5.5, Opus 5.5, GPT-6.2 Astra/Sol, GPT-6.1 Terra, GPT-6 Luna, Gemini 4 Carbon/Neon/Hydrogen.
3. **Add `gpt-6.2-astra-law`** as a variant of Astra (same price, no published score).
4. **Measure tokens per model**, not assumed tokens, because the Anthropic 4.7+ tokenizer inflates counts ~30%.
5. **Run batch for eval traffic** (50% off) and off-peak for DeepSeek; never batch the live product.
6. **Keep step-5 requests one-judgment-per-call** so Haiku 5.5 stays under the 100k threshold and every call stays inside the empirically useful context range.

Until #192 reports, treat the mixed quality-first set-up (~$0.29/question) as the working estimate and the LegalBench scores in §2 as a shortlist, not a verdict.

---

## SOURCES (all read 2026-12-06)

- Anthropic pricing — https://platform.claude.com/docs/en/about-claude/pricing
- Anthropic context windows — https://platform.claude.com/docs/en/about-claude/context-windows
- Anthropic privacy (retention) — https://privacy.anthropic.com/en/articles/7996866 ; https://privacy.anthropic.com/en/articles/7996868
- OpenAI pricing — https://platform.openai.com/docs/pricing
- OpenAI models — https://platform.openai.com/docs/models
- OpenAI data usage — https://platform.openai.com/docs/guides/your-data
- Google Gemini pricing — https://ai.google.dev/gemini-api/docs/pricing
- Google Gemini long context — https://ai.google.dev/gemini-api/docs/long-context
- Google Gemini API terms — https://ai.google.dev/gemini-api/terms
- DeepSeek pricing — https://api-docs.deepseek.com/quick_start/pricing
- DeepSeek consumer privacy policy — https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html
- DeepSeek Open Platform ToS — https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html
- Vals AI LegalBench — https://www.vals.ai/benchmarks/legal_bench (updated 2026-10-13)
- RULER — https://arxiv.org/abs/2404.06654
- NoLiMa — https://arxiv.org/abs/2502.05167 ; https://github.com/adobe-research/NoLiMa
- HELMET — https://princeton-nlp.github.io/HELMET
- LongBench v2 — https://arxiv.org/abs/2412.15204
- Fiction.LiveBench — https://fiction.live/bench

**WHAT YOU NEED TO DO NEXT:** Review this file in the draft PR, then tell #192 which of the three set-ups to certify first (Balanced is the recommended default). Nothing else is needed from you.
