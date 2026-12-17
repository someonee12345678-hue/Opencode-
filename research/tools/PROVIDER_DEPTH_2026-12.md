# PROVIDER DEPTH 2026-12 — nine shortlisted providers: data terms, legal scores, rate limits, survival and extras

FOR: Micah (UCLRCDE case-law search) · FROM: OpenCode (research) · ABOUT: the follow-up to #198 / PR #223. That sweep priced ~30 providers; this file goes deeper on the **nine shortlisted** ones, with a source for every claim.

Every fact below was checked **2026-12-11** unless the row says otherwise. Quotes are kept under 15 words. `not stated` and `none published` are written down rather than guessed. Machine-readable copies of these fields live in `providers_2026-12.json` under `data_terms_detail`, `legal_scores`, `rate_limit`, `survival` and `extras`.

**Caveats for the whole file.**

1. **Prices are unchanged.** This pass does not re-price models; the price rows keep their 2026-12-06/07 dates. It adds the five depth topics.
2. **LegalBench is a proxy.** It is legal-reasoning QA, not quote or citation accuracy on long judgments. The cheap/mid tiers we would actually buy are largely unmeasured.
3. **A "region" can mean storage only.** OpenAI's Canadian endpoint is storage-only; Microsoft's Global/DataZone deployments may process anywhere. The table says which.
4. **Survival is a judgement.** Funding and deprecations are quoted facts; the risk label remains a call.

---

## 1. DATA TERMS

The question for private family-law text: does the API train on inputs, how long is content kept, is Zero Data Retention (ZDR) available, is there a Canadian region (and which models actually run there), and is there a PIPEDA/DPA document.

| Provider | Trains on API data? | Retention | ZDR | Canada region (models there) | PIPEDA / DPA |
|---|---|---|---|---|---|
| **Anthropic** | No by default; opt-in only | Inputs/outputs deleted within 30 days; feedback up to 5 years | Per-organisation by agreement | None first-party; Bedrock `ca-central-1`/`ca-west-1` (Claude Haiku 5.5 CRIS) | DPA; PIPEDA not named |
| **OpenAI** | No unless opt-in | Abuse logs up to 30 days | By approval (`store` false) | `ca.api.openai.com` storage-only; processing may leave Canada | DPA; PIPEDA not stated |
| **Google** | Paid no; free yes | Limited abuse period; exact term not stated | Not on Gemini API (use Vertex) | Vertex Montreal `northamerica-northeast1` (some Gemini; Gemini 4 US/EU only) | Cloud DPA + PIPEDA whitepaper/PIA |
| **Microsoft** | No without permission | Abuse-monitoring store; modified monitoring by application | Modified abuse monitoring by application | Canada East/Central; Standard/Regional Provisioned process in-region | Microsoft DPA + Canada privacy page |
| **Amazon** | No; not shared with model providers | Configurable, including no durable storage | Yes (no durable storage) | `ca-central-1`/`ca-west-1` (Claude Haiku 5.5 CRIS; others via US/global) | AWS DPA globally + Canada page |
| **Cohere** | Opt out in dashboard | Logged prompts/generations deleted after 30 days | Enterprise approval | Model Vault Canada (CAN) on GB200/L4 | DPA on request; Canadian company |
| **Mistral** | Used unless opt-out | 30 rolling days abuse | Stateless pay-as-you-go only | None; EU default / US endpoint | DPA + SCCs; PIPEDA not stated |
| **Perplexity** | No | Varies; ZDR by agreement | Eligible accounts | None; AWS North America | DPA + SCCs |
| **DeepSeek** | May use de-identified data unless opt-out | "As long as necessary" | No | None; processed in China | No DPA/PIPEDA; PRC law |

**Quotes and links (checked 2026-12-11).**

- **Anthropic** — training: [privacy.anthropic.com](https://privacy.anthropic.com/en/articles/7996868) "By default, we will not use your inputs or outputs from our commercial products". Retention: [api-and-data-retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention) "automatically delete inputs and outputs on our backend within 30 days". Canada only through Bedrock: [claude.com/regional-compliance](https://claude.com/regional-compliance) "routes requests only between ca-central-1 and ca-west-1". DPA only: [data-processing-addendum](https://www.anthropic.com/legal/data-processing-addendum).
- **OpenAI** — training: [your-data](https://developers.openai.com/api/docs/guides/your-data) "We do not train our models on your data by default". Canada: [data-residency](https://developers.openai.com/api/docs/guides/data-residency) "may also process and temporarily store Customer Content outside of the Region". DPA: [openai.com/policies/data-processing-addendum](https://openai.com/policies/data-processing-addendum).
- **Google** — training: [gemini-api/terms](https://ai.google.dev/gemini-api/terms) "Google doesn't use your prompts ... or responses to improve our products". Canada: [data-residency](https://docs.cloud.google.com/gemini/platform/resources/data-residency) "remains at rest in that location". PIPEDA: [cloud.google.com/security/compliance/pipeda-canada](https://cloud.google.com/security/compliance/pipeda-canada).
- **Microsoft** — training: [data-privacy](https://learn.microsoft.com/azure/ai-foundry/responsible-ai/openai/data-privacy) "are NOT used to train any generative AI foundation models without your permission". PIPEDA: [offering-canada-privacy-laws](https://learn.microsoft.com/azure/compliance/offerings/offering-canada-privacy-laws).
- **Amazon** — training: [Bedrock FAQ](https://aws.amazon.com/bedrock/faqs) "your content is not used to improve the base models". Retention: [data-retention](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html) "No request or response data is written to durable storage". PIPEDA: [AWS DPA](https://aws.amazon.com/service-terms) "applies globally".
- **Cohere** — [enterprise-data-commitments](https://cohere.com/enterprise-data-commitments) "automatically delete logged prompts and generations after 30 days". Canada: [Model Vault regions](https://docs.cohere.com/docs/model-vault/regions) "Canada: Models that run on NVIDIA GB200 or NVIDIA L4 GPUs". DPA on request; no PIPEDA addendum.
- **Mistral** — [data-processing-addendum](https://legal.mistral.ai/terms/data-processing-addendum) "unless Customer is or has opted-out of training". Retention/ZDR: [help.mistral.ai 347629](https://help.mistral.ai/en/articles/347629) "thirty (30) rolling days ... unless zero data retention is activated". Canada: [regional-inference](https://docs.mistral.ai/inference/regional-inference) "currently the European Union or the United States".
- **Perplexity** — [privacy-security](https://docs.perplexity.ai/docs/resources/privacy-security) "Perplexity does not use Customer Content to train generative AI models" and "compute is hosted on AWS in North America". ZDR: "available only to eligible customers through an account-level configuration". DPA: [perplexity.ai/hub/legal/dpa](https://www.perplexity.ai/hub/legal/dpa).
- **DeepSeek** — [privacy policy](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html) "we may use ... inputs and corresponding outputs ... for training", "as long as necessary", and "we directly collect, process and store your Personal Data in ... China". Terms: [open-platform terms](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html).

**Safe-by-default for private text:** paid Anthropic, OpenAI, Google, Microsoft, Amazon, Cohere, Mistral (stateless), Perplexity. **Not safe without more work:** DeepSeek (trains after de-identification, no ZDR, PRC processing).

---

## 2. LEGAL SCORES

The scores are from the **Vals AI LegalBench leaderboard, updated 2026-12-03** ([vals.ai/benchmarks/legal_bench](https://www.vals.ai/benchmarks/legal_bench)), checked 2026-12-11. "None published" means the model is not on that leaderboard.

| Provider | LegalBench | LegalBench-RAG | CaseHOLD | LexGLUE | Vals legal report |
|---|---|---|---|---|---|
| **Anthropic** | **88.56%** — Claude Fable 5 | None published | None published (encoder) | None published (encoder) | Yes — LegalBench #1 |
| **OpenAI** | **86.97%** — GPT-5.6 Sol | None published | None published (encoder) | None published (encoder) | Yes — LegalBench |
| **Google** | **88.30%** — Gemini 4 Argon | None published | None published (encoder) | None published (encoder) | Yes — LegalBench |
| **Microsoft** | **86.97%** — GPT-5.6 Sol (hosted) | None published | None published (encoder) | None published (encoder) | Yes — via OpenAI, not Azure |
| **Amazon** | None published for Nova | None published | None published (encoder) | None published (encoder) | Nova not listed |
| **Cohere** | **79.70%** — Command A (R+ 68.29%, A+ 61.42%) | None published | None published (encoder) | None published (encoder) | Yes — LegalBench |
| **Mistral** | **79.14%** — Mistral Large 3 (Small 3.1 69.16%) | None published | None published (encoder) | None published (encoder) | Yes — LegalBench |
| **Perplexity** | None published | None published | None published (encoder) | None published (encoder) | Sonar not listed |
| **DeepSeek** | **83.28%** — DeepSeek V4.1 Flash (V4 Pro 82.36%) | None published | None published (encoder) | None published (encoder) | Yes — LegalBench |

Quote: "Claude Fable 5 ranks first on LegalBench with 88.56%" ([Vals](https://www.vals.ai/benchmarks/legal_bench), updated 2026-12-03).

**Reading the blanks.** LegalBench-RAG is a *retrieval* benchmark run on retrieval systems, not on these chat models. CaseHOLD and LexGLUE are encoder-classification benchmarks; the frontier chat models are not entered, so "none published" is the honest answer, not a zero. The practical ranking of published scores is Anthropic (~88.6) ≈ Google (~88.3) > OpenAI/Microsoft (~87.0) > DeepSeek (~83.3) > Cohere/Mistral (~79).

---

## 3. RATE LIMITS AT THE ENTRY PAID TIER

"Entry paid tier" is the first tier a new paying customer reaches. Where a provider publishes no per-minute numbers, that is stated rather than estimated.

| Provider | Entry paid tier | RPM | TPM / ITPM | Other | Source |
|---|---|---|---|---|---|
| **Anthropic** | Tier 1 (new orgs may start in Evaluation) | 1,000 (Sonnet 5) | 2,000,000 in / 400,000 out | Evaluation tier lower, unpublished | [rate-limits](https://platform.claude.com/docs/en/api/rate-limits) |
| **OpenAI** | Build / Tier 1 ($5 purchases) | 5,000 | 1,000,000 (Luna 2,000,000) | RPD/TPD not listed | [rate-limits](https://platform.openai.com/docs/guides/rate-limits) |
| **Google** | Tier 1 ($5 billing) | 4,500 (example model) | 3,000,000 | 150,000 RPD example; per-model in AI Studio | [rate-limits](https://ai.google.dev/gemini-api/docs/rate-limits) |
| **Microsoft** | Tier 1 (Tier 0 free) | 2,500 (gpt-5.2 Global) | 250,000 | DataZone 1,000 / 100,000; Regional differs | [quotas-limits](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/quotas-limits) |
| **Amazon** | Default on-demand quota | 50 (Claude 3.5 Sonnet V2) | 400,000 | Nova Pro 250 / 1,000,000; per-region, raisable | [Bedrock quotas](https://docs.aws.amazon.com/general/latest/gr/bedrock.html) |
| **Cohere** | Production contract; Trial is the documented lane | 20 (Trial) | Not published | Trial 1,000 calls/month; Production not public | [rate-limits](https://docs.cohere.com/docs/rate-limits) |
| **Mistral** | Tier 1 (pay-as-you-go) | Not published | Not published | Per-model in logged-in Admin panel | [help 698531](https://help.mistral.ai/en/articles/698531-why-am-i-hitting-api-rate-limits-and-how-do-i-increase-them) |
| **Perplexity** | Spend tiers $0 / $50 / $250 / $500 / $1,000 / $5,000 | Not published | Not published | 429 carries `Retry-After` | [Agent API migration](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview) |
| **DeepSeek** | No paid tiers | Not published | Not published | Concurrency 2,500 (flash) / 500 (Pro); HTTP 429 | [rate_limit](https://api-docs.deepseek.com/quick_start/rate_limit) |

Quotes: Anthropic "may start in the Evaluation tier, with limits below" · OpenAI "Build | $5 in total credit purchases" · Google "Tier 1 | Set up billing and add at least $5" · Azure "gpt-5.2 | GlobalStandard | 2,500 | 250,000" · Bedrock "On-demand ... Claude 3.5 Sonnet V2 ... 50 ... 400,000" · Mistral "Pay-as-you-go: unlocks Tier 1 and above" · Perplexity "Sonar Chat Completions support ended on September 27, 2026" · DeepSeek "Concurrency Limit ... 2500 ... 500" — all checked 2026-12-11.

**Practical note.** For a case-law pipeline the binding limit is usually tokens per minute on a single large prompt. Anthropic and OpenAI publish the clearest starting numbers; Google and Azure are generous; Bedrock's per-region defaults are low but raisable; Cohere, Mistral, Perplexity and DeepSeek require either a contract or a dashboard/console check.

---

## 4. SURVIVAL (six-to-twelve-month view)

Company age, funding/ownership changes in the last 12 months, and models deprecated in the last 12 months. Dates are from the provider or the named report.

| Provider | Founded | Age | Funding / ownership (last 12 mo) | Models deprecated (last 12 mo) |
|---|---|---|---|---|
| **Anthropic** | 2021-01-26 | 5 | $65B Series H at $965B post (2026-05-28) | Opus 4/Sonnet 4 (06-15), Opus 4.1 (08-05), Sonnet 4.5 (11-30), Haiku 3 (04-20) |
| **OpenAI** | 2015 | 11 | $122B at $852B post (2026-03-31); $11B at $1.25T (2026-11-06) | GPT-4o/4.1/4.1-mini/o4-mini from ChatGPT (02-13); GPT-5/5.1 (03); API gpt-4o-2024-05-13 (10-23) |
| **Google** | 2023-04-20 (DeepMind unit) | 3 | No Gemini-unit event; Alphabet up to $40B into Anthropic (2026-04-24) | gemini-2.0-flash (06-01), gemini-3-pro-preview (03-09), gemini-2.5-pro/2.5-flash (12-01) |
| **Microsoft** | 2024-03-19 (Microsoft AI) | 2 | OpenAI amendment; stake ~24% by 2026-09-30 | gpt-5-chat (06-29), MAI-Image-2e (08-28), MAI-Transcribe-1 (09-15), o1/o3/o4-mini (11-19), claude-sonnet-4-5 (11-30) |
| **Amazon** | 2023 (Amazon AGI) | 3 | AGI unit under Peter DeSantis (2025-12); no Nova/Bedrock change | Nova Premier & Nova Sonic (09-14), Nova Canvas & Nova Reel (09-30) |
| **Cohere** | 2019 | 7 | Series E initial close targeting CAD $7B at CAD $35.7B (10-29); Aleph Alpha acquisition (04-24) | embed v2.0, Aya Expanse 8B, Aya Vision 8B (04-04) |
| **Mistral** | 2023-04 | 3 | €3B Series D at over €21B, Samsung-led (09-08) | Mistral NeMo (07-31), Medium 3/3.1 (08-31), OCR 4.0 & Leanstral 1.5 (09-30), Codestral 25.08 (12-31) |
| **Perplexity** | 2022-08-22 | 4 | Reported ~$4.5B at $30B, Nvidia-led (10); earlier $3B round unconfirmed | Sonar Chat Completions ended (09-27); sonar-pro/sonar-reasoning-pro unroutable |
| **DeepSeek** | 2023 | 3 | First outside investment $7.4B (06); reported $15B at $90B (10); STAR IPO target $250B | deepseek-chat & deepseek-reasoner (07-24), V4-Flash & V4-Flash-Vision (09-10) |

Quotes and links (checked 2026-12-11): Anthropic [Series H](https://www.anthropic.com/news/series-h) and [deprecations](https://platform.claude.com/docs/en/about-claude/model-deprecations) · OpenAI [funding](https://openai.com/index/accelerating-the-next-phase-ai/) and [retirements](https://openai.com/index/retiring-gpt-4o-and-older-models/) "On February 13, 2026 ... we will retire GPT-4o" · Google [deprecations](https://aistudio.google.com/docs/deprecations) "gemini-2.5-pro is deprecated" · Microsoft [retirement schedule](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule) "claude-sonnet-4-5 ... 2026-11-30" · Amazon [legacy lifecycle](https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.html) "EOL date: September 30, 2026" · Cohere [Series E](https://www.newswire.ca/fr/news-releases/cohere-announces-series-e-fundraise-targeting-cad-7-billion-to-meet-surging-global-demand-for-secure-sovereign-ai-811489745.html) and [deprecations](https://docs.cohere.com/docs/deprecations) "Effective April 4th, 2026 ... will be retired" · Mistral [Series D](https://mistral.ai/news/mistral-makes-sovereign-open-weight-ai-to-frontier/) and [models](https://docs.mistral.ai/models) "Mistral NeMo ... Jul 31, 2026" · Perplexity [Agent API migration](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview) "Sonar Chat Completions support ended on September 27, 2026" · DeepSeek [report](https://biz.chosun.com/en/en-international/2026/12/11/GVONEGYHGBHEDK3OHGSTQMRX7U/) "first outside investment of $7.4 billion".

**Risk label (a judgement, not a quote):** low — Anthropic, OpenAI, Google, Microsoft, Amazon. Medium — Cohere, Mistral, Perplexity, DeepSeek. The deprecation lists show every vendor retires models within a year; pin versions and keep a fallback.

---

## 5. EXTRAS — WEB SEARCH, GROUNDING, CITATIONS

All nine now ship a native server-side search tool and return citations; the differences are maturity and packaging.

| Provider | Web search | Grounding | Citations | Source |
|---|---|---|---|---|
| **Anthropic** | Yes — `web_search` server tool | Yes | Yes — `url_citation` | [web-search-tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool) |
| **OpenAI** | Yes — `web_search` in Responses API | Yes | Yes — `url_citation` | [tools-web-search](https://developers.openai.com/api/docs/guides/tools-web-search) |
| **Google** | Yes — `google_search` tool | Yes — Grounding with Google Search | Yes — inline `url_citation` | [google-search](https://ai.google.dev/gemini-api/docs/google-search) |
| **Microsoft** | Yes — Web Search / Grounding with Bing | Yes — Grounding with Bing Search | Yes — `url_citation` | [bing-tools](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/bing-tools) |
| **Amazon** | Yes — built-in `web_search` (GA 2026-08-04) | Yes | Yes | [web-search](https://docs.aws.amazon.com/bedrock/latest/userguide/web-search.html) |
| **Cohere** | Yes — v1 `web-search` connector; v2 via tools | Yes — RAG connectors | Yes — knowledge-base citations | [rag-citations](https://docs.cohere.com/docs/rag-citations) |
| **Mistral** | Yes — `web_search` / `web_search_premium` | Yes — RAG tool references | Yes | [websearch connector](https://docs.mistral.ai/agents/connectors/websearch) |
| **Perplexity** | Yes — search-native (Agent API, Search API) | Yes — web-grounded | Yes — `citations` / `search_results` | [sonar](https://docs.perplexity.ai/docs/sonar) |
| **DeepSeek** | Yes — `deepseek_web_search` (launched 2026-11-13) | Yes | Yes | [web_tools](https://api-docs.deepseek.com/guides/web_tools) |

Quotes: Anthropic "response includes citations for sources drawn from search results" · OpenAI "provide answers with sourced citations" · Google "cite verifiable sources" · Microsoft "Grounding with Bing Search" · Amazon "Responses include citations to the sources the model used" · Cohere "citations to external public or private knowledge bases" · Mistral "provide the source of the information" · Perplexity "answers with citations" · DeepSeek "answers with citations" — all checked 2026-12-11.

**Caveats.** Cohere's old connector parameter was deprecated 2025-09-15; use the v2 tools path. Perplexity is search-native, but its Sonar Chat Completions endpoint ended 2026-09-27 — build against the Agent API. DeepSeek's search tool is new (November 2026), so treat it as unproven at scale.

---

## 6. BOTTOM LINE FOR THE SHORTLIST

1. **Best legal scores with clean first-party terms:** Anthropic and Google (~88.5 / ~88.3). OpenAI/Microsoft are a hair behind (~87.0) but have the broadest tooling.
2. **Canada is the weak spot everywhere.** Only Bedrock (Claude Haiku 5.5 via Canada CRIS), Azure Canada East/Central (older/some GPT-5.x on Regional/Provisioned), Google Vertex Montreal (some models), and Cohere Model Vault Canada give an in-country story. OpenAI's Canadian endpoint is storage-only; Anthropic's first-party API is US; Mistral, Perplexity and DeepSeek have no Canadian region.
3. **PIPEDA is rarely named.** Google and Microsoft publish the clearest Canadian privacy material; everyone else offers a DPA only. DeepSeek offers neither.
4. **Rate limits are fine for this workload** on Anthropic, OpenAI, Google and Azure; Bedrock's defaults need a quota request; Cohere/Mistral/Perplexity/DeepSeek require a contract or console check.
5. **Survival:** the five big vendors are low risk; Cohere, Mistral, Perplexity and DeepSeek are medium. Every vendor deprecated models in the last year, so pin versions.
6. **Extras are no longer a differentiator** — all nine have search, grounding and citations. Choose on legal score, Canadian processing and data terms.

---

## SOURCES (all checked 2026-12-11)

- **Vals AI LegalBench** — https://www.vals.ai/benchmarks/legal_bench (leaderboard updated 2026-12-03)
- **Anthropic** — privacy.anthropic.com/en/articles/7996868 · platform.claude.com/docs/en/manage-claude/api-and-data-retention · claude.com/regional-compliance · anthropic.com/legal/data-processing-addendum · platform.claude.com/docs/en/api/rate-limits · platform.claude.com/docs/en/about-claude/model-deprecations · anthropic.com/news/series-h · platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
- **OpenAI** — developers.openai.com/api/docs/guides/your-data · developers.openai.com/api/docs/guides/data-residency · openai.com/policies/data-processing-addendum · platform.openai.com/docs/guides/rate-limits · openai.com/index/retiring-gpt-4o-and-older-models/ · openai.com/index/accelerating-the-next-phase-ai/ · developers.openai.com/api/docs/guides/tools-web-search
- **Google** — ai.google.dev/gemini-api/terms · docs.cloud.google.com/gemini/platform/resources/data-residency · cloud.google.com/security/compliance/pipeda-canada · ai.google.dev/gemini-api/docs/rate-limits · aistudio.google.com/docs/deprecations · ai.google.dev/gemini-api/docs/google-search
- **Microsoft** — learn.microsoft.com/azure/ai-foundry/responsible-ai/openai/data-privacy · learn.microsoft.com/azure/compliance/offerings/offering-canada-privacy-laws · learn.microsoft.com/en-us/azure/ai-foundry/openai/quotas-limits · learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule · learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/bing-tools
- **Amazon** — aws.amazon.com/bedrock/faqs · docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html · docs.aws.amazon.com/general/latest/gr/bedrock.html · docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.html · docs.aws.amazon.com/bedrock/latest/userguide/web-search.html · aws.amazon.com/service-terms
- **Cohere** — cohere.com/enterprise-data-commitments · docs.cohere.com/docs/model-vault/regions · docs.cohere.com/docs/rate-limits · docs.cohere.com/docs/deprecations · docs.cohere.com/docs/rag-citations · newswire.ca Cohere Series E (2026-10-29)
- **Mistral** — legal.mistral.ai/terms/data-processing-addendum · help.mistral.ai/en/articles/347629 · docs.mistral.ai/inference/regional-inference · help.mistral.ai/en/articles/698531 · docs.mistral.ai/models · mistral.ai/news/mistral-makes-sovereign-open-weight-ai-to-frontier/ · docs.mistral.ai/agents/connectors/websearch
- **Perplexity** — docs.perplexity.ai/docs/resources/privacy-security · perplexity.ai/hub/legal/dpa · docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview · docs.perplexity.ai/docs/sonar
- **DeepSeek** — cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html · cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html · api-docs.deepseek.com/quick_start/rate_limit · api-docs.deepseek.com/guides/web_tools · biz.chosun.com 2026-12-11 report

**WHAT YOU NEED TO DO NEXT:** Review `PROVIDER_DEPTH_2026-12.md` and the nine updated rows in `providers_2026-12.json` in the draft PR. If the Canada/PIPEDA gaps matter, say which region (Bedrock Canada CRIS, Azure Canada East/Central, or Vertex Montreal) you want to certify next. Nothing else is needed from you.
