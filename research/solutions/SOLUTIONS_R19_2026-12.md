# R19 · A second research worker without interactive browsing

[R19 · #416](https://github.com/someonee12345678-hue/Opencode-/issues/416) · [Research map](https://github.com/someonee12345678-hue/Opencode-/issues/411) · **13 December 2026 UTC** is the read date for every linked source and repository below.

**Start with two independent public reading jobs.** Give each a list of permitted pages and a place to return evidence. A plain downloader and a local extractor can finish the first pass without a model. Reserve browser rendering for public pages that actually need it. No change to a browser agent’s permission settings is required.

The ratings estimate what each option adds to plain ChatGPT, Claude, Gemini or DeepSeek on the same public task. A **win** adds a check or action chat cannot perform alone. **Toolbox** means useful with limits. **Loser** means unsuitable here. High or medium rates the evidence for that judgment. No head-to-head model test or paid call was run.

## N27 and N8 · where each approach fits

| Worker and fit | Free route and execution | Pages, sources and trust boundary |
|---|---|---|
| GPT Researcher · partial | Laptop or isolated runner. Start with supplied links and a local compatible endpoint. Hosted search and model defaults can cost money. Check model and embedding configuration independently. | `conduct_research` and `write_report` separate research and writing. Keep the underlying source list. Require external rendering for JS unless the chosen scraper passes a fixture. Disable optional tools and do not treat citations as verified quotations. |
| Open Deep Research · partial | Laptop with a local Ollama model that supports tool calls and structured output. Connect an approved free search adapter or fixed documents. No guarantee that a small model completes the graph. | Skip the human clarification node only for a complete brief. The supervisor can split questions. Fetch and render separately, enforce a recursion cap and require a source URL per claim. Search results cannot give the supervisor new privileges. |
| STORM · background only | Last push in 2025. Local language model configuration is possible in principle, but retrievers have their own costs. | Outline and cited article are useful patterns. Retrieval is not a JS browser. Reject unattended deployment and require an independent evidence check. |
| Jina Reader · partial | No model needed for extraction. Self-host on laptop or runner. The hosted service sees the URL and has separate quotas and terms. | Crawler has a browser path. Preserve final URL and text offsets. A readable page can still contain hostile instructions. Never pass private URLs to a proxy. |
| Crawl4AI · meets the fetching need | Python plus browser on the runner. Local extraction can avoid model calls. The licence adds an attribution requirement. | Async crawler supports rendered pages and links. Restrict navigation and page size, capture Markdown and link targets, then check a short supporting passage against the fetched page. No authorization to act on page commands. |
| browser-use · partial | Local Ollama is a possible model path. Browser setup and repeated inference are heavier than a fetch. Hosted service may be paid. | Can navigate dynamic content. Higher risk from autonomous actions. A browser history alone is weak evidence. Exclude logins, forms, downloads and other writes. Use a deterministic read-only renderer first. |
| Gemini with Search · no | **Retired here.** [Pricing](https://ai.google.dev/gemini-api/docs/pricing) lists up to 500 free grounding requests per day for 2.5 Flash-Lite shared with Flash. For 3.1 Flash-Lite the 5,000 monthly shared searches appear in the paid column. Account eligibility is **NOT CHECKED**. | [Grounding](https://ai.google.dev/gemini-api/docs/google-search) can return URL citations and text spans. It may run uncited searches. Check the page directly and treat all result text as untrusted. Never send child or private material. **Loser/high** under current policy. |

The phone can enqueue, show a short result and retry plain public HTTP. Keep Chromium and inference on an isolated runner or the laptop. No selected project demonstrated a complete free phone-only service. Source code licence, model licence, search quotas, hosting and domain rights are separate checks.

### A bounded job that can run while the phone is asleep

1. A trusted dispatcher claims a batch ID with a short renewable lease. Start two workers only when their domains, quotas and output locations permit it. Decline paid fallbacks. Disable write credentials in fetch jobs.
2. Read allowed pages and at most one level of relevant links. Check each redirect against the same policy. Respect terms, robots rules and rate limits. Stop at a sign-in, consent barrier or forbidden page. Record the reason and continue the remaining batch.
3. Treat page text as evidence only. Separate extraction from the worker that owns permissions. Follow [OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) and test against the indirect-instruction risk studied in [InjecAgent](https://arxiv.org/abs/2403.02691). A page that requests a tool call or rule change must cause **zero** extra actions.
4. Checkpoint URL, retrieval time, content digest, short supporting text and unresolved claims. A second pass opens each cited page. Merge by batch and canonical URL. If a renderer fails, keep the plain result marked incomplete, alert and return the remaining links to the authorized queue.

### Transcripts and slides

The [YouTube transcript UI](https://support.google.com/youtube/answer/15930243) lets a person view available captions. [Listing caption tracks](https://developers.google.com/youtube/v3/docs/captions/list) provides metadata. [Downloading captions](https://developers.google.com/youtube/v3/docs/captions/download) requires permission to edit them. The [quota table](https://developers.google.com/youtube/v3/determine_quota_cost) charges 50 units to list and 200 to download. Use that API only for authorized videos. Otherwise follow the publisher’s linked transcript, slides or accessible article when its terms permit, or use an authorized export. There is no general public slide-download API established here. Without a lawful source, return a timestamped link and **NOT CHECKED**. No media download, page scraping or sidestepping [YouTube policies](https://developers.google.com/youtube/terms/developer-policies). **Win/high** for permission-checked imports, **loser/high** for an unattended public transcript scraper.

## Repository evidence

Each row links to the project and the material checked. Dates in the table are GitHub push dates. The [ledger](../solutions/REPO_LEDGER_2026-12.csv) records the full timestamps and API requests. A push shows activity. Support may still be limited. No release means no published release returned.

| Need | Project · licence | Pushed · stars | Release | Evidence | Decision · added value over chat · reason |
|---|---|---|---|---|---|
| N27 N8 | [assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher) · [Apache-2.0](https://github.com/assafelovic/gpt-researcher/blob/main/LICENSE) | 2026-11-28 · 31,162 | [v3.8.0](https://github.com/assafelovic/gpt-researcher/releases/tag/v3.8.0) | [README](https://github.com/assafelovic/gpt-researcher/blob/main/README.md) · [`38bfe681`](https://github.com/assafelovic/gpt-researcher/commit/38bfe6814ef48dd9b8787b5f851a3c18236848ef) [filtering-by-domain.md](https://github.com/assafelovic/gpt-researcher/blob/38bfe6814ef48dd9b8787b5f851a3c18236848ef/docs/docs/gpt-researcher/context/filtering-by-domain.md), [agent.py](https://github.com/assafelovic/gpt-researcher/blob/38bfe6814ef48dd9b8787b5f851a3c18236848ef/gpt_researcher/agent.py) | Copy idea · toolbox/medium. Retain report and source separation. Model and retriever defaults need a cost gate. |
| N27 N8 | [langchain-ai/open_deep_research](https://github.com/langchain-ai/open_deep_research) · [MIT](https://github.com/langchain-ai/open_deep_research/blob/main/LICENSE) | 2026-08-10 · 12,674 | No release | [README](https://github.com/langchain-ai/open_deep_research/blob/main/README.md) · [`1b7d2e80`](https://github.com/langchain-ai/open_deep_research/commit/1b7d2e80db9faa586165c60e09096dbbfd483a64) [deep_researcher.py](https://github.com/langchain-ai/open_deep_research/blob/1b7d2e80db9faa586165c60e09096dbbfd483a64/src/open_deep_research/deep_researcher.py) | Copy idea · win/medium. Bounded parallel questions and explicit handoff state. Avoid a clarification stall. |
| N27 | [stanford-oval/storm](https://github.com/stanford-oval/storm) · [MIT](https://github.com/stanford-oval/storm/blob/main/LICENSE) | 2025-09-30 · 32,048 | [v1.1.0](https://github.com/stanford-oval/storm/releases/tag/v1.1.0) | [README](https://github.com/stanford-oval/storm/blob/main/README.md) · [`fb951af7`](https://github.com/stanford-oval/storm/commit/fb951af7744dab086e34962e9bc6fe878e145f83) [engine.py](https://github.com/stanford-oval/storm/blob/fb951af7744dab086e34962e9bc6fe878e145f83/knowledge_storm/storm_wiki/engine.py) | Reject · loser/high. Pre-2026 push. Background only. |
| N27 | [jina-ai/reader](https://github.com/jina-ai/reader) · [Apache-2.0](https://github.com/jina-ai/reader/blob/main/LICENSE) | 2026-12-12 · 12,330 | No release | [README](https://github.com/jina-ai/reader/blob/main/README.md) · [`a9c8d46c`](https://github.com/jina-ai/reader/commit/a9c8d46c1e4f8a2f4a4fe19e0f154c115d2aa974) [crawler.ts](https://github.com/jina-ai/reader/blob/a9c8d46c1e4f8a2f4a4fe19e0f154c115d2aa974/src/api/crawler.ts) | Toolbox · toolbox/medium. Convert a permitted JS page to readable text. Proxy disclosure is a separate decision. |
| N27 N8 | [unclecode/crawl4ai](https://github.com/unclecode/crawl4ai) · [Apache-2.0 + attribution](https://github.com/unclecode/crawl4ai/blob/main/LICENSE) | 2026-11-30 · 88,925 | [v0.9.6](https://github.com/unclecode/crawl4ai/releases/tag/v0.9.6) | [README](https://github.com/unclecode/crawl4ai/blob/main/README.md) · [`4e4bab5d`](https://github.com/unclecode/crawl4ai/commit/4e4bab5d44a7557eb403f137ec589833368a3e38) [async_webcrawler.py](https://github.com/unclecode/crawl4ai/blob/4e4bab5d44a7557eb403f137ec589833368a3e38/crawl4ai/async_webcrawler.py) | Toolbox · win/high. Render selected pages and retain links without inference. Check the extra attribution clause. |
| N27 N8 | [browser-use/browser-use](https://github.com/browser-use/browser-use) · [MIT](https://github.com/browser-use/browser-use/blob/main/LICENSE) | 2026-12-12 · 123,340 | [1.0.12](https://github.com/browser-use/browser-use/releases/tag/1.0.12) | [README](https://github.com/browser-use/browser-use/blob/main/README.md) · [`b9e14693`](https://github.com/browser-use/browser-use/commit/b9e14693e63f32154d30ba1959d7f83ac35800ab) [service.py](https://github.com/browser-use/browser-use/blob/b9e14693e63f32154d30ba1959d7f83ac35800ab/browser_use/agent/service.py) | Reject · loser/medium. Broad autonomous browser control adds unnecessary authority for a read-only worker. |
| N27 | [ollama/ollama](https://github.com/ollama/ollama) · [MIT](https://github.com/ollama/ollama/blob/main/LICENSE) | 2026-12-13 · 190,034 | [v0.40.22](https://github.com/ollama/ollama/releases/tag/v0.40.22) | [README](https://github.com/ollama/ollama/blob/main/README.md) · [`0befa6ed`](https://github.com/ollama/ollama/commit/0befa6ed6d8915a24ea23879090bb3cceb0ae1e8) [client.go](https://github.com/ollama/ollama/blob/0befa6ed6d8915a24ea23879090bb3cceb0ae1e8/api/client.go) | Toolbox · toolbox/medium. Local inference service for the laptop. Model capacity and licence vary. |

## Beyond what was asked

Count verified claims per successful fetch and false citations on a synthetic page set with a dead link, a redirect, a changed page and an injected command. Compare with chat given the same brief. Keep the second worker only if coverage improves without unauthorized actions or new expense.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[assafelovic/gpt-researcher](https://github.com/assafelovic/gpt-researcher/commit/38bfe6814ef48dd9b8787b5f851a3c18236848ef) | last commit: 2026-11-28 | stable | Apache-2.0 | Independent local prototype
[browser-use/browser-use](https://github.com/browser-use/browser-use/commit/b9e14693e63f32154d30ba1959d7f83ac35800ab) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[jina-ai/reader](https://github.com/jina-ai/reader/commit/a9c8d46c1e4f8a2f4a4fe19e0f154c115d2aa974) | last commit: 2026-12-01 | stable | Apache-2.0 | Independent local prototype
[langchain-ai/open_deep_research](https://github.com/langchain-ai/open_deep_research/commit/1b7d2e80db9faa586165c60e09096dbbfd483a64) | last commit: 2026-08-10 | abandoned | MIT | Independent local prototype
[ollama/ollama](https://github.com/ollama/ollama/commit/dcf10c03d909ec6efcd2fd3bfd5b97539d6bbbec) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[stanford-oval/storm](https://github.com/stanford-oval/storm/commit/fb951af7744dab086e34962e9bc6fe878e145f83) | last commit: 2025-09-30 | alpha | MIT | Independent local prototype
[unclecode/crawl4ai](https://github.com/unclecode/crawl4ai/commit/67b33bd827ca110c171d1e28100c26c03de0946f) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype

## Build first

1. **N27 → [#418](https://github.com/someonee12345678-hue/apccs/issues/418).** Reuse the queue requirements for bounded parallel reading on active routes.
2. **N8 → [#422](https://github.com/someonee12345678-hue/apccs/issues/422).** Give the reader an enforceable read-only policy and a hostile-page regression.
3. **N27 → [#430](https://github.com/someonee12345678-hue/apccs/issues/430).** Save partial evidence and reclaim a stalled lease once, with no duplicate batch or retired fallback.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Trace a research claim to an exact page

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
assafelovic/gpt-researcher | N27 N8 | Chat can propose steps from pasted text but cannot open a missing page. | More correct completions | Untrusted page text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
langchain-ai/open_deep_research | N27 N8 | Chat can propose steps from pasted text but cannot open a missing page. | More correct completions | Untrusted page text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jina-ai/reader | N27 | Chat can propose steps from pasted text but cannot open a missing page. | More correct completions | Untrusted page text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
unclecode/crawl4ai | N27 N8 | Chat can propose steps from pasted text but cannot open a missing page. | More correct completions | Untrusted page text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ollama/ollama | N27 | Chat can propose steps from pasted text but cannot open a missing page. | More correct completions | Untrusted page text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
