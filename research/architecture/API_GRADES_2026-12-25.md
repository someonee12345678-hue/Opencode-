# Low-cost AI API grades for the router (25 Dec 2026)

Micah, 25 Dec 2026: "search all the low cost API I have and grade them based on ability and reliability and limits and possible need like harness ... So that we could put this into the router. It needs to know."

The best cheap coding lane is DeepSeek V4.1 Flash 1214 (non-legal only), with GLM-5.3 as the main lane for legal-engine code and as the reviewer of DeepSeek work. Every Hermes lane sits on one Oathbreaker key, so a second provider account is the biggest reliability gap. NVIDIA free and Groq free failed almost every agent job in Micah's own runs.

Every figure is tagged: **measured** (Micah's own runs), **sourced** (a page read on 25 Dec 2026, listed at the end) or **unknown**. Nothing is guessed. The router entries are in `panel/register.json` (all new lanes start `on: false`).

## Best lane per job

| Job | First choice | Backup on another account | Never |
|---|---|---|---|
| Non-legal coding, multi-file, test fixing | Oathbreaker DeepSeek V4.1 Flash 1214 | Oathbreaker GLM-5.3, then Codex | NVIDIA free, Groq free |
| Legal-engine (UCLRCDE) code | Oathbreaker GLM-5.3 | Codex, ChatGPT | any DeepSeek lane (Zen, Kado, Oathbreaker, web) |
| Review of another lane's work | a different maker: GLM reviews DeepSeek, DeepSeek or Kimi reviews GLM | Codex, Muse | the same maker as the author |
| Hardest bugs, architecture, second opinion | Oathbreaker Kimi K3.1 Pro (capped output) | GLM-5.4, ChatGPT | cheap Flash lanes |
| Small background jobs (sort, tag, short summary, routing check) | Oathbreaker GLM-5.3 Flash | Groq free under 3,000 prompt tokens; phone model overnight | agent loops on Groq |
| Research with sources (non-legal) | Kado DeepSeek | ChatGPT, Muse | Gemini free, Mistral free (they keep data) |
| Offline | phone local model, on demand only | none | always-on server |

## Grades for every lane

A is best, F is unusable. Coding and reliability grades say where they come from.

| Lane | Account | Coding | Tool calls | Reliability | Cost per million (in / out) | Terms fit | Legal work |
|---|---|---|---|---|---|---|---|
| Oathbreaker DeepSeek V4.1 Flash 1214 | Oathbreaker | A sourced | B sourced | unknown | $0.40 / $1.20 ($0.30 / $0.90 member; about $1 a day free for members) | C | never |
| Oathbreaker GLM-5.3 | Oathbreaker | B sourced | B sourced | unknown | $3.00 / $4.00 ($2.25 / $3.00 member) | B | code yes, answers need review |
| Oathbreaker GLM-5.4 | Oathbreaker | B sourced | unknown | unknown | $3.00 / $4.00 | B | code yes |
| Oathbreaker Kimi K3.1 Pro | Oathbreaker | B sourced, mixed outside tests | B sourced | unknown | $4.50 / $7.00 | B | code yes |
| Oathbreaker GLM-5.3 Flash (Hermes primary) | Oathbreaker | C sourced | unknown | unknown | $0.40 / $1.20 | B | code yes |
| Oathbreaker DeepSeek Fast (1017) | Oathbreaker | B sourced | unknown | unknown | $0.50 / $1.50 | C | never |
| Oathbreaker Qwen4-35B-A3B | Oathbreaker | unknown | unknown | unknown | $0.16 / $0.48 | owner decision | owner decision |
| Zen DeepSeek V4.1 Flash Free | OpenCode Zen | B measured | ok measured | B measured: 162 of 191 runs finished clean | free (OpenCode client only) | C | never |
| Kado DeepSeek | Kado | not for agents | unknown | B measured: 20 of 25 research runs | free | C research only | never |
| NVIDIA MiniMax M3.1 Flash | NVIDIA | F measured | unknown | F measured: 14 of 193 runs finished clean | free | D trial only | no |
| Groq gpt-oss-120b | Groq | F in agents | unknown | F measured: 0 of 139 runs | free | B | no |
| Gemini free (3.5 Flash-Lite) | Google | unknown | unknown | F measured: 9 of 9 hit the daily quota | free | F, trains on data | no |
| Phone local Qwen3-4B | phone | weak measured | unknown | on demand | free | A | yes, stays on phone |

Candidates with no key found in the repos (not owned):

| Lane | What it offers | Limits | Catch |
|---|---|---|---|
| Z.ai direct GLM-5.3 Flash | same model as Hermes primary | not published | $0.15 / $0.50; Coding Plan ($18 a month) bans non-coding use |
| Z.ai GLM-4.7-Flash | free | not published | ability unmeasured |
| Cerebras free | gpt-oss-120b, qwen-3.8-27b | 5 a minute, 30,000 tokens a minute, 1,000,000 a day | fits a 10,000-token prompt, unlike Groq |
| OpenRouter free | changing set of :free models | 20 a minute, 50 a day (1,000 after $10 of credit) | model mix changes |
| Cloudflare Workers AI | small models free | 10,000 neurons a day | big models need the paid plan |
| SambaNova | key reported in earlier notes | not published | never tested |
| Mistral Experiment | free | not published | requests may train Mistral's models |
| GitHub Models | none | none | retired 30 Jul 2026 |

## Lanes that share an account

One failure stops every lane on the same line.

- **Oathbreaker key and balance:** GLM-5.3, GLM-5.4, GLM-5.3 Flash, Kimi K3.1 Pro, both DeepSeek routes, Qwen4-35B, and all three Hermes lanes. On 25 Dec an invalid key (HTTP 401) stopped all three Hermes lanes at once.
- **OpenAI allowance:** Codex and ChatGPT.
- **DeepSeek models** sit behind Zen, Kado, Oathbreaker and the Folder Agent web chat. They are four accounts but one maker, so none of them reviews another's work.
- **Zen key:** the Zen lanes plus OpenCode's small helper model.

## What Micah's own runs showed

264 OpenCode job logs from 2 to 12 Dec 2026 (opencode.yml, 303 runs that did not skip).

| Lane | Attempts | Finished without error | Hit step time limit | Rate-limit errors | Median minutes |
|---|---|---|---|---|---|
| NVIDIA MiniMax M3.1 Flash | 193 | 14 (7%) | 150 | 138 runs saw 429; 4,864 429 replies | 35.2 |
| Zen DeepSeek V4.1 Flash Free | 191 | 162 (85%) | 10 | 4 runs hit the free cap | 6.2 |
| Groq gpt-oss-120b | 139 | 0 | 134 | 119 runs got 413 (over 8,000 tokens a minute); 131 hit the daily token cap | 15.2 |
| Gemini 3.5 Flash-Lite free | 9 | 0 | 1 | 9 hit the 250,000 input-token daily quota | n/a |

"Finished without error" means OpenCode exited cleanly. It is not a merge rate. The step results in GitHub's own records show "success" even for failed steps, because the workflow marks them continue-on-error, so the router must read the log or the PR, never the step colour.

## Harness each lane needs

| Lane | Prompt and size cap | Retries and pacing | What to check before trusting it | Known failure and fix |
|---|---|---|---|---|
| Any Oathbreaker lane | Hermes needs 64K context or more | 2 retries; on 429 wait for retry-after, then switch to a lane on another account | tests really ran; diff applies; output price includes reasoning tokens | 401 = key problem: pause every Oathbreaker lane and tell Micah. Models are abliterated (refusals removed), so the harness enforces the legal guard, approvals and command deny list itself |
| Kimi K3.1 Pro | cap output tokens | long timeouts (about 31 tokens a second) | same | very wordy; outside bug tests below vendor claims |
| DeepSeek lanes (all) | none extra | as above | legal-word check before sending | never legal text, real or made-up |
| Z.ai direct | none published | read the inner code of every 429 | same | 1113 no balance (pause), 1302 too fast (slow down), 1305 overloaded (retry later), 1308 or 1310 usage cap (wait for stated reset), 1309 plan expired (pause), 1313 fair-use limit (stop) |
| Groq free | under about 3,000 prompt tokens plus 1,000 output | 10 a minute, 100 a day, 200,000 tokens a day; honour retry-after | headers x-ratelimit-remaining-* | 413 means the single request is over the per-minute size: split it, never retry as is |
| NVIDIA free | short single prompts | one call at a time; about 40 a minute reported by other users | same | 429 storms and step time-outs; trial and research use only |
| Kado | under about 64,000 input tokens | 60 a minute, 5 at once, 1,000 a day | sources present; claims checked | switches to an overflow model after 200 requests a day; may add sponsored offers to context; not built for coding agents |
| Zen free | OpenCode client only | stop on "free usage limit" | same | can't be called from Hermes directly |
| Phone local model | 8K server; Hermes can't use it | on demand, then shut off | same | 2.6 tokens a second: sorting and short summaries only |

## Biggest gaps

- **One account behind Hermes.** A second provider for GLM (Z.ai direct) or a free one (Cerebras) would let the brain keep working when Oathbreaker fails.
- **No measured scores on Oathbreaker.** Every Oathbreaker grade comes from published benchmarks. A short fictional test set run on each lane would replace them with Micah's own numbers.
- **Rate limits unpublished** for Oathbreaker, Z.ai free models and SambaNova; the router keeps them "unknown" until a run measures them.
- **Oathbreaker terms on legal output:** the terms forbid relying on output for legal decisions about others without professional review. Building the engine's code is fine; answers for litigants need a review step.
- **Privacy terms not read** for Oathbreaker and Kado (their privacy pages were not opened).

## Sources (read 25 Dec 2026)

- Oathbreaker pricing: https://oathbreaker.ai/pricing
- Oathbreaker terms: https://oathbreaker.ai/terms
- Oathbreaker home (models, member allowance): https://oathbreaker.ai
- Z.ai pricing: https://docs.z.ai/guides/overview/pricing
- Z.ai error codes: https://docs.z.ai/api-reference/api-code
- Z.ai Coding Plan policy report: https://awesomeagents.ai/news/zai-coding-plan-bans-non-coding-use/
- GLM-5.3 benchmarks (from the Z.ai model card): https://www.mindstudio.ai/blog/glm-5-3-coding-benchmarks/
- GLM-5.3 Flash pricing and index: https://www.eesel.ai/blog/glm-5-3-flash-pricing
- Coding ranking, 24 Dec 2026: https://neurohive.io/en/guides/best-ai-for-coding/
- DeepSeek V4.1 Flash 1214: https://cryptobriefing.com/deepseek-v4-1-flash-coding-agent-index/
- Kimi K3.1 Pro: https://www.buildmvpfast.com/blog/kimi-k3-1-pro-open-model-coding-pricing-2026
- MiniMax M3.1 Flash model card: https://build.nvidia.com/minimaxai/minimax-m3.1-flash/modelcard
- NVIDIA trial FAQ: https://forums.developer.nvidia.com/t/nvidia-nim-faq/300317
- NVIDIA 40-a-minute report: https://forums.developer.nvidia.com/t/request-for-nvidia-build-api-rate-limit-increase-40-200-rpm-opencode-agentic-development/388544
- Groq rate limits: https://console.groq.com/docs/rate-limits
- OpenCode Zen models and privacy: https://opencode.ai/docs/en/zen/
- Kado listing: https://free-llm.com/provider/kado
- Cerebras rate limits: https://inference-docs.cerebras.ai/support/rate-limits
- OpenRouter limits: https://openrouter.ai/docs/api/reference/limits
- Free API comparison (OpenRouter blog): https://openrouter.ai/blog/tutorials/free-llm-apis-compared/
- SambaNova rate limits: https://docs.sambanova.ai/docs/en/models/rate-limits
- Cloudflare Workers AI pricing: https://developers.cloudflare.com/workers-ai/platform/pricing/
- Mistral Experiment plan: https://help.mistral.ai/en/articles/455206-how-can-i-try-the-api-for-free-with-the-experiment-plan
- Gemini free-tier data terms: https://dev.to/yangkai/gemini-api-free-tier-the-real-limits-and-the-data-catch-ji1
- GitHub Models retirement: https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models
- Micah's own runs: Opencode- Actions, workflow opencode.yml, 2-12 Dec 2026; deepseek-research.yml, 13-24 Dec 2026.
