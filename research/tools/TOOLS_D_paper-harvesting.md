# TOOLS D — Free paper-harvesting sources and tools (2026-12-04)

FOR: Micah's APCCS and UCLRCDE research pipeline
DATE READ: 2026-12-04
SCOPE: free ways to find, filter and store papers beyond arXiv, plus a GitHub-tool survey for the harvesting lane. Sources are the projects' own docs, API pages and terms pages read on 2026-12-04.

**How to read this.** Part 1 records what each source's official page says about access, limits, fields and terms. Part 2 records GitHub metadata from the GitHub REST API and README checks on 2026-12-04; no tool was installed, run on the phone, run in Termux or run in GitHub Actions. Part 3 is the cost plan. A missing number is written as "not found" or "not verified", never guessed. Stars and push dates move; re-check before depending on them. Prices and terms of service are never reasons to reject a source or tool here: they are flagged, and the verdict is about usefulness.

**Pages that did not open as expected.** DBLP's official API/FAQ pages returned an Anubis proof-of-work challenge ("Making sure you're not a bot!") on every host tried, so DBLP's coverage, limits and terms are **not verified today**. Europe PMC's official developers/help pages returned Cloudflare 403, so its exact numeric rate limit is **not verified today**. CanLII's guide and terms pages returned 403; only CanLII's official GitHub API document and the API's 401 response were readable. Semantic Scholar's live API returned HTTP 429, so its fields are from the product page, not a live sample. CORE's API docs page is JavaScript-rendered and returned no extractable text; CORE's services and terms pages were readable.

---

# Part 1 — Sources beyond arXiv

## 1. Semantic Scholar (S2)

**What it is.** A scholarly search layer over 214M papers, 2.49B citations and 79M authors, with abstracts, citation counts, open-access PDF links and TLDR summaries. The free API is at `https://api.semanticscholar.org/graph/v1`; the product page is `https://www.semanticscholar.org/product/api` and the API license is `https://www.semanticscholar.org/product/api/license` (last updated 2023-05-17).

**Free access and limits.** Free, and an API key is optional. The product page says the unauthenticated pool is shared at 1,000 requests/second across all unauthenticated users, while an introductory free key is 1 request/second. A live keyless sample returned **HTTP 429**, so the practical keyless lane is shared and can be unavailable at peak. Key signup is on the product page.

**What it returns.** Paper metadata, abstracts, `citationCount`, `referenceCount`, `openAccessPdf`, `tldr`, authors and venues. It is the easiest free source for citation counts and citation context, not for bulk full texts. Freshness is continuous; the license governs reuse and bulk access. **Fit:** good enrichment layer for ranking and literature maps; use a key, cache results, and do not hammer it.

## 2. OpenAlex

**What it is.** A free, open catalog of scholarly works, authors, institutions, sources and concepts at `https://api.openalex.org`; docs at `https://docs.openalex.org`. Data is CC0.

**Free access and limits.** No key is needed for casual use. The rate-limit page says keyless access runs at 10 requests/second, and a free key raises that to 30 requests/second. The newer budget model is the important part: keyless callers share a **$0.10/day budget per IP**, a free key gets **$1/day**, and the budget resets at midnight UTC. A free key is required for cursor paging beyond the first page. A live call confirmed the shared keyless budget and a sample `cost_usd` of 0.001. Check `https://help.openalex.org/access/pricing/` and its example-costs page before a large run.

**What it returns.** Titles, abstracts via `abstract_inverted_index`, `cited_by_count`, `open_access`, authors, institutions, concepts, references, and filters for dates, venues, OA status and citation counts. PyAlex converts the inverted abstract to plain text. **Fit:** the best free metadata and citation filter for a first pass; the budget, not the request rate, is the thing to watch.

## 3. Crossref

**What it is.** The DOI registration agency's public metadata API at `https://api.crossref.org`; docs at `https://www.crossref.org/documentation/retrieve-metadata/rest-api/` and access rules at `.../access-and-authentication/`.

**Free access and limits.** Free and keyless. Use the "polite pool" by adding a `mailto` contact. The access page lists a public pool of 5 requests/second, a higher polite pool, and a tighter limit on filter queries (1 request/second, concurrency 1). Metadata is mostly public domain; abstracts, when deposited, may remain publisher-copyrighted. The live DOI `10.1128/mbio.01735-25` returned an abstract, `is-referenced-by-count: 0` and two links including a PDF.

**What it returns.** DOI metadata, title, authors, container, dates, abstract when deposited, reference/citation counts, and links to the publisher/full text. Crossref does not host the full text. **Fit:** reliable DOI resolution and publisher metadata; use it to verify and deduplicate, not as a full-text source. Deposits are continuous but abstract coverage varies by publisher.

## 4. Hugging Face Papers

**What it is.** The daily/weekly/monthly trending paper board at `https://huggingface.co/papers`, with a JSON endpoint at `https://huggingface.co/api/daily_papers` (verified 200 on 2026-12-04). It is built on arXiv IDs and is the replacement for the old Papers with Code front page.

**Free access and limits.** Free and keyless. Hugging Face Hub rate limits (`https://huggingface.co/docs/hub/rate-limits`) are 500 API requests per 5 minutes for anonymous callers and 1,000 for a free account; the docs page also lists 100/200 page limits. The endpoint's freshness is daily: sample records carried `submittedOnDailyAt: 2026-12-04`.

**What it returns.** `paper.id`, `authors`, `publishedAt`, `submittedOnDailyAt`, `title`, `summary`, `ai_summary`, `ai_keywords`, `ai_summary_model`, `upvotes`, `discussionId`, `projectPage`, `githubRepo`, `organization`, plus `numComments` and `submittedBy`. It does **not** return the abstract or citation counts, and the summary is short (about 1,216 characters in the sample). **Fit:** a free human/trend signal for what is hot this week; pair it with arXiv or OpenAlex for the abstract and citations.

## 5. OpenReview

**What it is.** The conference-review platform and API v2 at `https://api2.openreview.net`; docs at `https://docs.openreview.net/reference/api-v2` and `.../best-practices-for-api-scripts`.

**Free access and limits.** Free, but a token/login is needed for most useful reads; a client with only a base URL fails. No numeric published rate limit was found. The best-practices page says use one script at a time, honor `429` with `Retry-After`, and use the `get_all_*` helpers instead of hand-paging.

**What it returns.** Notes with title, abstract, PDF, venue, authors, reviews and decision metadata. It does **not** provide citation counts. **Fit:** essential for unpublished/conference submissions and reviews, especially before a paper appears in a journal index; not a general citation source.

## 6. ACL Anthology

**What it is.** The complete NLP/CL archive at `https://aclanthology.org`, with FAQ/API notes at `https://aclanthology.org/faq/api/`. The site reports 139,624 papers, 149,736 authors, 3,564 volumes, 548 venues and 75 years.

**Free access and limits.** No key and no REST API. The official path is the `acl-org/acl-anthology` GitHub repository: `data/xml` for volume XML and `data/json/people.json` for authors; PDFs are on the Anthology servers. A Python helper is installable with `pip install acl-anthology`. The site says the build read on 2026-12-04 was built 2026-12-03. Per-paper XML paths returned 404; the volume-level XML worked (`data/xml/2024.acl.xml`, 2.29 MB, with `<abstract>` present).

**What it returns.** Volume XML with titles, authors, abstracts, pages, DOIs/URLs and PDF links; no citation counts. Licenses are CC BY-NC-SA 3.0 for pre-2016 material and CC BY 4.0 for 2016 onward. **Fit:** the correct free source for ACL/EMNLP/NAACL work; parse volume XML, not per-paper URLs.

## 7. CORE

**What it is.** A full-text aggregator at `https://core.ac.uk`, with API information at `https://core.ac.uk/services/api` and terms at `https://core.ac.uk/terms`. The services page reports 57M full texts, 452M searchable records, 16K data providers and 150 countries.

**Free access and limits.** The services page calls the API free and says registration is not required (a key improves performance). The terms page is stricter: a licence is needed for the API and other datasets, and many individual or public-research users may be eligible for a free licence; downloadable datasets are not offered to individuals. The rate is **one batch request or five single requests per 10 seconds**. A keyless v3 search returned **HTTP 429**, so plan for a key and backoff.

**What it returns.** Metadata plus full text where the repository has it; abstracts and full texts are "expressive content" under conditional access, while factual metadata is meant to be openly reusable. Citation counts are **not stated** on the pages read. **Fit:** a last-resort free full-text source for repository papers; resolve the licence question before production use.

## 8. Europe PMC

**What it is.** A biomedical/life-sciences literature service with a REST API at `https://www.ebi.ac.uk/europepmc/webservices/rest/search`, plus OAI-PMH, SOAP and FTP access. The public site is `https://europepmc.org`.

**Free access and limits.** Free and keyless. The official developers page returned **Cloudflare 403** from this runner, so the exact rate number is not verified here. A Europe PMC team reply on the official Google group says the limit is applied per IP; the often-quoted 10 requests/second (500/minute) was not contradicted there, but treat it as **unconfirmed** until the docs page opens.

**What it returns.** A live `resultType=core` sample returned `id`, `source`, `pmid`, `doi`, `title`, `isOpenAccess`, `hasPDF`, `fullTextIdList`, `citedByCount` and an `abstractText` (1,508 characters in the sample). The "cancer" query had 5,677,562 hits, showing real biomedical coverage. Copyright stays with the publisher/record. **Fit:** the best free lane for biomedical and life-science papers, including citation counts and OA full-text links.

## 9. DBLP

**What it is.** A computer-science bibliography at `https://dblp.org`, useful for venue and author coverage in CS.

**Free access and limits.** **Not verified today.** The official API/FAQ page and the `dblp.org`, `dblp.uni-trier.de` and `dblp.dagstuhl.de` hosts all returned an Anubis proof-of-work challenge instead of the API documentation. No coverage, rate limit, field list or license is stated here because guessing would be worse than a gap.

**What it returns.** **Not verified today.** **Fit:** if the challenge can be passed by a browser, DBLP is a good CS venue/author check; do not design around it until someone can read the official API page and record its terms.

## 10. SSRN

**What it is.** A large social-science and law preprint repository at `https://www.ssrn.com`, reporting 1.5M+ full-text papers, 1.9M authors, 300M downloads, 47M references and 2M citations across 69 disciplines.

**Free access and limits.** No public API was found or documented on the page read. The terms reserve rights and restrict text/data mining and AI training; scraping is not an authorized harvesting method. **Do not** treat SSRN as an API source. For UCLRCDE it is still a high-value discovery signal (law and social science), so use manual/authorized access and link to the SSRN page rather than bulk-copying.

**What it returns.** Abstracts and full text on the website, plus per-paper metrics; no documented machine interface. **Fit:** manual discovery and citation chasing for law/social science, not automation.

## 11. CanLII

**What it is.** The Canadian Legal Information Institute's case-law and legislation service at `https://www.canlii.org`, with an authorized read-only REST API. The official API document is `https://github.com/canlii/API_documentation/blob/master/EN.md`.

**Free access and limits.** An API key is required; apply through CanLII's feedback form. The guide and terms pages returned **403** here, so the terms text and any rate limit are **not verified**. The API base `https://api.canlii.org/v1/` returns `401 UNAUTHORIZED` without a key. The official GitHub document lists `caseBrowse/{language}/`, `caseBrowse/{language}/{databaseId}/` with `offset` and `resultCount` (max 10,000), `legislationBrowse`, and `caseCitator` metadata types `citedCases`, `citingCases` and `citedLegislations`; dates support `publishedBefore/After` and `changedBefore/After`, and CanLII recommends a two-day lag to get all current documents. Language is `en` or `fr`.

**What it returns.** Metadata about the CanLII collection plus a citation graph; the full text stays on CanLII. **Fit:** the right free/authorized source for the UCLRCDE Canadian case-law lane; get the key, read the current terms, and cache politely.

## 12. Papers with Code (retired as a separate source)

`https://paperswithcode.com/` now returns **HTTP 302** to `https://huggingface.co/papers/trending` (200). The old papers-with-code site is no longer an independent source; use the Hugging Face Papers section above. Recorded here so the pipeline does not keep a dead link.

---

# Part 2 — GitHub tools

**How this was checked.** Candidate discovery used `gh search repos` sorted by stars and pushed date, then `gh repo view` for stars, last push and license, then a README grep for headless install, provider names and AI use. Metadata is as of **2026-12-04**. "Headless" means a documented CLI/API path that could run in GitHub Actions; "Termux" is marked yes only when the project is pure Python or documents Android/Linux-arm use. No tool was installed or run.

| # | Tool | Stars | Last push | License | Headless (Actions / Termux) | Free AI it can use | Verdict |
|---|------|-------|-----------|---------|------------------------------|--------------------|---------|
| 1 | `lukasschwab/arxiv.py` | 1,569 | 2026-11-14 | MIT | Yes / Yes | None built in; feeds any LLM | WINNER — simplest arXiv API client |
| 2 | `J535D165/pyalex` | 436 | 2026-10-05 | MIT | Yes / Yes | None built in; feeds any LLM | WINNER — clean OpenAlex client |
| 3 | `danielnsilva/semanticscholar` | 485 | 2026-08-01 | MIT | Yes / Yes | None built in; feeds any LLM | WINNER — best S2 wrapper |
| 4 | `jannisborn/paperscraper` | 548 | 2026-10-14 | MIT | Yes / Likely | None built in; feeds any LLM | WINNER — multi-source metadata + PDFs |
| 5 | `Future-House/paper-qa` (PaperQA2) | 9,735 | 2026-11-30 | Apache-2.0 | Yes / Unknown | Any LiteLLM provider (Gemini, Groq, NVIDIA NIM, Ollama) | WINNER — local RAG over PDFs |
| 6 | `assafelovic/gpt-researcher` | 31,053 | 2026-11-28 | Apache-2.0 | Yes / Unknown | OpenAI-compatible base URL (Groq, NVIDIA NIM, Gemini-compatible endpoints) | IDEA — broad web reports, token-heavy |
| 7 | `stanford-oval/storm` | 32,007 | 2025-09-30 | MIT | Yes / Unknown | Any LiteLLM provider | IDEA — good writer, stale and not a harvester |
| 8 | `unclecode/crawl4ai` | 88,467 | 2026-11-30 | Apache-2.0 | Yes / Unknown | LLM extraction via LiteLLM/OpenAI-compatible | WINNER — last-resort headless scraper |
| 9 | `scholarly-python-package/scholarly` | 1,890 | 2026-03-24 | Unlicense | Yes / Yes | None built in | LOSER — Google Scholar blocks scraping |
| 10 | `docling-project/docling` | 71,420 | 2026-12-03 | MIT | Yes / Unknown | No LLM required; optional VLM | WINNER — CPU-friendly PDF to structured text |
| 11 | `datalab-to/marker` | 41,178 | 2026-12-04 | Apache-2.0 | Yes / Unknown | Gemini free tier, Ollama, OpenAI-compatible | WINNER — fast PDF to Markdown/JSON |
| 12 | `jonatasgrosman/findpapers` | 432 | 2026-08-18 | MIT | Yes / Yes | None built in | WINNER — multi-source search + dedupe |
| 13 | `bytedance/pasa` | 1,673 | 2025-05-27 | Apache-2.0 | Yes / No | Local Qwen2.5-7B or GPT-4o; no free-key path | IDEA — good crawl+select design, too heavy |
| 14 | `openreview/openreview-py` | 275 | 2026-12-04 | MIT | Yes / Yes | None built in | WINNER — official OpenReview client |
| 15 | `LearningCircuit/local-deep-research` | 9,730 | 2026-12-04 | MIT | Yes / No | Ollama or any OpenAI-compatible endpoint | IDEA — strong local stack, too heavy for this lane |

## 1. `lukasschwab/arxiv.py` — WINNER

A small pure-Python client for the official arXiv API. It handles the query, paging and result objects, so the pipeline does not re-implement arXiv's parsing; MIT license and active (pushed 2026-11-14). It has no AI and no API key, runs headless in Actions and should run in Termux. **Fit:** the default arXiv harvest client. **Caveat:** the arXiv API terms still apply (1 request/3 seconds, one connection), so throttle outside the library.

## 2. `J535D165/pyalex` — WINNER

A Python client for OpenAlex with filters, search, paging and a helper that turns `abstract_inverted_index` into plain text. It is MIT, active (2026-10-05), pure Python, and has no AI. **Fit:** the default OpenAlex client for date/venue/citation filters and dedupe. **Caveat:** OpenAlex's 2026 budget model means a free key and cursor paging matter; watch the daily budget, not only requests/second.

## 3. `danielnsilva/semanticscholar` — WINNER

A Python wrapper for the Semantic Scholar Graph API. It gives typed paper/author objects and the documented enrichment fields (abstract, citation count, open-access PDF), is MIT, and is active (2026-08-01). It has no AI and no key of its own. **Fit:** citation enrichment and citation chasing after the first pass. **Caveat:** the free key is 1 request/second and the keyless pool is shared; a live call got 429, so cache aggressively and back off.

## 4. `jannisborn/paperscraper` — WINNER

A Python package that searches PubMed, arXiv, medRxiv and bioRxiv, saves metadata and can fetch PDFs; it also has citation-count helpers. MIT, active (2026-10-14), no AI, and a normal pip install. **Fit:** a single interface for biomedical/preprint metadata before AI triage. **Caveat:** sources have different licenses and rate rules; keep the per-source attribution and do not assume every PDF is redistributable.

## 5. `Future-House/paper-qa` (PaperQA2) — WINNER

A retrieval-augmented question-answering system over local PDFs, with a CLI and a Python API. It uses LiteLLM, so it can point at free Gemini, Groq, NVIDIA NIM or a local Ollama model; Apache-2.0, active (2026-11-30), and headless via pip. **Fit:** the "ask questions across the downloaded library" step, not the discovery step. **Caveat:** it pulls embedding/model dependencies and its quality depends on a good PDF set; run it on a small shortlist, not the whole firehose.

## 6. `assafelovic/gpt-researcher` — IDEA

An autonomous web-research agent that writes a cited report, with a CLI and Docker. Apache-2.0, very active (2026-11-28), and it supports an OpenAI-compatible `OPENAI_BASE_URL`, so free Groq/NVIDIA NIM endpoints are possible; Gemini is documented for generated images. **Fit:** narrative reports over a small set of public sources, not bulk paper harvesting. **Caveat:** token-heavy, web-search oriented, and the README's default path expects paid keys plus Tavily; adopt the "plan → search → cite" loop only after the cheap filters have produced a shortlist.

## 7. `stanford-oval/storm` (STORM) — IDEA

STORM is a writing system that researches a topic and produces a Wikipedia-style article with citations. MIT and LiteLLM-based, so free providers can be used. **Fit:** turning a shortlist into a readable briefing. **Caveat:** last push 2025-09-30 (about 14 months stale), it is a writer rather than a harvester, and it can spend a lot of tokens; do not put it in the weekly ingestion path.

## 8. `unclecode/crawl4ai` (Crawl4AI) — WINNER

Crawl4AI is a headless browser/HTML-to-Markdown scraper built on Playwright/Chromium, with optional LLM extraction through LiteLLM/OpenAI-compatible endpoints. Apache-2.0, very active (2026-11-30), and it is the strongest free option here for pages that have no API. **Fit:** last-resort fetching of public abstract/landing pages and PDFs, with caching. **Caveat:** scraping is the fallback, not the plan; respect robots.txt and site terms, and budget Chromium install time in Actions. Termux is not documented, so treat phone use as unknown.

## 9. `scholarly-python-package/scholarly` — LOSER

A Python library that scrapes Google Scholar profiles and search results, with a CLI. Unlicense, pushed 2026-03-24, pure Python. It has no official API or key, and Google Scholar actively blocks automated access. **Fit:** only for a one-off manual author check. **Caveat:** unreliable and terms-risky; it should not be a pipeline dependency. Use OpenAlex, Semantic Scholar or Crossref for the same fields where possible.

## 10. `docling-project/docling` — WINNER

A document converter that turns PDFs, DOCX, HTML and more into structured Markdown/JSON, with table and layout handling. MIT, very active (2026-12-03), pip-installable, and it runs on CPU; no LLM is required. **Fit:** converting the downloaded PDFs into text that the research library and any LLM can read. **Caveat:** the install is heavy (PyTorch and model files), so cache the environment and run it only on the shortlist; Termux is not documented.

## 11. `datalab-to/marker` — WINNER

A fast PDF-to-Markdown/JSON converter, with optional LLM assistance for harder layouts. Apache-2.0, pushed 2026-12-04, pip-installable, and it supports Gemini free tier, Ollama and OpenAI-compatible endpoints. **Fit:** a faster, lighter alternative to Docling when the PDFs are mostly text. **Caveat:** the model weights may have separate terms from the code; check them before redistributing outputs, and keep the heavy conversion off the phone.

## 12. `jonatasgrosman/findpapers` — WINNER

A Python package that searches multiple academic sources (arXiv, PubMed, IEEE, ACM, Scopus, Web of Science and others depending on keys), deduplicates results and applies filters such as date, citations and open access. MIT, active (2026-08-18), pure Python, no AI. **Fit:** exactly the "one search across sources, then dedupe" layer, with a free core when no paid source keys are configured. **Caveat:** some connectors need paid/API keys; use it for the free sources and keep the output schema ours.

## 13. `bytedance/pasa` — IDEA

The PaSa paper-search agent: a crawler model and a selector model that expand queries, crawl citations and choose relevant papers. Apache-2.0, pushed 2025-05-27. It ships Qwen2.5-7B crawler/selector weights and also documents a GPT-4o path, so the free route needs a GPU or a paid model. **Fit:** copy the "crawl citations, then select" design. **Caveat:** stale, heavy, and not a fit for a free Actions/phone lane as-is.

## 14. `openreview/openreview-py` — WINNER

The official Python client for OpenReview. MIT, pushed 2026-12-04, pure Python, and headless. It handles authentication, notes, invitations and PDF downloads. **Fit:** the OpenReview part of conference coverage, including abstracts and reviews. **Caveat:** it needs login for most useful calls, and OpenReview is not a citation index; pair it with OpenAlex/S2.

## 15. `LearningCircuit/local-deep-research` — IDEA

A local deep-research application with a web UI, Docker and many provider options, including Ollama and OpenAI-compatible endpoints. MIT, pushed 2026-12-04. **Fit:** a self-hosted research workbench if a desktop/VPS appears. **Caveat:** it is a server/UI stack, not a phone or lightweight Actions tool; the useful idea is its source-library and follow-up-question loop, not the deployment.

---

# Part 3 — Cheapest reliable plan (about 15 lines)

1. Start with free APIs, never scrapers: OpenAlex (free key), Crossref (polite `mailto`), arXiv (1 request/3 seconds), Semantic Scholar (free key), Europe PMC, then OpenReview/ACL/CORE/CanLII for their niches.
2. Use a fixed date window and keyword/boolean filters at the API, not in the LLM; store the exact query and run date with every batch.
3. Apply cheap quality filters before any AI: minimum citation count, venue allowlist, open-access flag, language, and a title/abstract length check.
4. Deduplicate by DOI, arXiv ID and normalized title hash; keep a seen-IDs ledger so a weekly run never re-summarizes the same paper.
5. Do not use AI for discovery; use it only on the filtered shortlist, and send many abstracts per request (about 100 abstracts fits a 1M-token context).
6. The Gemini free tier is reported at about 20 requests/day for Flash, so batch abstracts and keep a free fallback chain (Groq, NVIDIA NIM, Ollama) instead of one provider.
7. Re-check that Gemini free-tier number in the console before relying on it; the issue's figure is a report, not a live-verified quota.
8. Convert only shortlisted PDFs with Docling or Marker on CPU; cache the text so a re-run costs nothing.
9. Store each paper as a card with a stable ID, source, DOI/arXiv ID, license, retrieval date, abstract and shortlist reason.
10. Keep `research/library/status.csv` as the tier ledger (`unread` → `abstract` → `deep` → `skip`) and validate cards with `research/library/tools/check_cards.py`.
11. Run the weekly job on new papers only (date filter plus the seen-IDs ledger); no full backfill after the first run.
12. Put the schedule in GitHub Actions at a quiet hour, e.g. Monday 06:00 UTC, with retries and a hard cap on API calls per source.
13. Budget: $0 for the free APIs and $0 for AI while the free tiers hold; the real cost is Actions minutes, which depend on the repo's plan (this repo is private per AGENTS.md, so do not assume public-repo minutes).
14. Flag, do not silently accept, any source whose terms restrict text/data mining (SSRN, CanLII, CORE) and any tool whose model weights have separate terms (Marker).
15. Success check: a weekly run adds only new, deduplicated, licensed papers, costs no paid API calls, and every card passes `check_cards.py`.
