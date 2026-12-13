# B9 P4 — Phone/laptop open-source scrapers & crawlers (2026-12)

Checked 2026-12-12. Every cited repo page was opened firsthand that day.
No third-party code was run or installed. Public pages only; no keys,
no personal data, no login/paywall bypass anywhere in this design.

## Scope — three parts kept separate

1. Builder-bot control panel: Copilot tiers main lane; research only here.
2. Brain: offline Qwen4 on kids' Windows laptop, with a self-updating
   index (M12) — this file designs the **feed into** M12, not M12 itself.
3. Phone night-time assistant: Qwen4 on Nothing Phone (3), Micah only —
   the scraper runs here overnight, laptop takes browser-heavy overflow.

## Bottom line

- **Win (phone): plain Python — httpx + Trafilatura**, wrapped in Micah's
  own polite queue. Lightest install, best page-to-text, JSON/Markdown out,
  sitemap/feed discovery built in. Phone fit 5/5.
- **Toolbox: Scrapy** (structured multi-page crawls, phone 4/5),
  **Colly** (single Go binary cross-compiled for arm64, phone 4/5),
  **Mozilla Readability + jsdom** (Node alternative extractor, phone 4/5),
  **Crawlee HTTP mode** (Node queues, phone 3/5).
- **Loser on phone / toolbox on laptop: Playwright, Crawl4AI, Firecrawl**
  — all need real browser binaries and/or Docker stacks that Android/
  Termux cannot practically host. They are the laptop JS-rendering lane.
- Vs a plain chatbot browsing: the win is not extraction quality, it is
  **repeatability** — same URLs nightly, robots/rate rules enforced in
  code, hashes/diffs feeding M12, no per-page model tokens. Confidence:
  high on licences/features, medium on Termux installs (not device-tested).

## Politeness rules (apply to every tool, enforced in the wrapper)

- Fetch and obey robots.txt per host (cache ≤24h); 5xx on robots.txt =
  treat site as disallowed; honour Crawl-delay even though RFC 9309
  doesn't standardise it. https://www.rfc-editor.org/rfc/rfc9309.html
  (via search, 2026-12-12)
- One concurrent request per domain, ≥2–5s delay, jitter; back off on
  429/503 and honour Retry-After; stop a host after repeated errors.
- Honest User-Agent naming the crawler + contact; no fingerprint spoofing,
  no stealth/undetected modes, no proxy rotation to evade blocks.
  (Several tools advertise these — deliberately not used.)
- Terms check per source before adding it to the allowlist; robots.txt is
  a convention, not permission — terms/copyright still apply. Prefer
  official APIs/feeds/sitemaps over scraping whenever they exist.
- Cache with ETag/Last-Modified; only re-extract changed pages; cap pages
  per host per night; public pages only, never behind login.

## Tool by tool (phone fit /5)

### 1. httpx + Trafilatura — WIN, phone 5/5
- httpx: BSD-3-Clause, Python HTTP client, sync+async, HTTP/2, strict
  timeouts. https://github.com/encode/httpx (2026-12-12)
- Trafilatura: Apache-2.0 (pre-1.8 was GPLv3+ — pin current), Python
  package+CLI, crawling/discovery (sitemaps, RSS/Atom/JSON feeds, dedupe),
  main-text+metadata extraction, output TXT/Markdown/CSV/JSON/XML,
  "efficient and polite processing of download queues", crawl-delay
  handling in its focused crawler. https://github.com/adbar/trafilatura
  (2026-12-12)
- BeautifulSoup as alternate parser: licence NOT CHECKED firsthand
  (search results conflict MIT vs BSD) — Trafilatura covers the need, so
  BS4 is optional; verify licence before shipping it.
- Termux fit: pure-Python-leaning; lxml dependency is the main native
  risk. Blocker solution: Termux `python-lxml` package, or fall back to
  Readability/jsdom, or extract on laptop from phone-fetched HTML.
- Robots: Trafilatura provides the pieces; wrapper must still enforce
  the rules above — do not assume defaults.
- Verdict: **win**, confidence high (features), medium (lxml on device).

### 2. Scrapy — TOOLBOX, phone 4/5, laptop 5/5
- BSD-3-Clause, Python 3.11+, maintained by Zyte + contributors,
  structured spiders/pipelines/feed exports (JSON Lines etc.).
  https://github.com/scrapy/scrapy (2026-12-12)
- Robots trap: framework default `ROBOTSTXT_OBEY=False`; generated
  projects turn it on with 1 req/domain + 1s delay (dated secondary
  reports, 2026-12-12). Solution: set ROBOTSTXT_OBEY=True,
  AUTOTHROTTLE on, DOWNLOAD_DELAY≥2 explicitly; never run bare scripts.
- Termux fit: Twisted/native deps heavier than httpx stack; plausible,
  NOT CHECKED. Best when a source needs real crawl logic (pagination,
  structured fields) rather than article text.
- Verdict: **toolbox**, confidence high.

### 3. Colly (Go) — TOOLBOX, phone 4/5
- Apache-2.0 (not MIT, despite listicles), Go framework: per-domain
  delay/concurrency limits, caching, cookies, robots.txt support.
  https://github.com/gocolly/colly (2026-12-12)
- Robots default is disputed in secondary reports — solution: set
  `IgnoreRobotsTxt=false` explicitly and test against a local fixture.
- Phone fit: compile on laptop to a static arm64 binary, copy to phone;
  no interpreter/deps overnight. Cost: writing/maintaining Go, and
  extraction-to-Markdown is DIY (pair with Trafilatura on laptop, or
  emit HTML+metadata for M12 to process).
- Verdict: **toolbox** (best if Python deps fail on device), confidence
  medium-high.

### 4. Mozilla Readability + jsdom — TOOLBOX, phone 4/5
- Apache-2.0, Firefox Reader View extractor; npm `@mozilla/readability`,
  Node usage via jsdom with scripts/resources disabled by default
  (keep them disabled — security note in README).
  https://github.com/mozilla/readability (2026-12-12)
- Gives title/byline/textContent; no crawler, no robots, no Markdown —
  wrapper supplies fetch (Node fetch/undici), politeness, conversion.
- Use when the night stack is already Node (e.g. Qwen Code lane) or
  Trafilatura's lxml fails in Termux.
- Verdict: **toolbox**, confidence high.

### 5. Crawlee (Node, HTTP mode) — TOOLBOX, phone 3/5
- Apache-2.0, Node ≥22.15, HTTP (Cheerio/JSDOM) + Playwright/Puppeteer
  crawlers, persistent request queue, retries, dataset storage; Python
  edition also exists. https://github.com/apify/crawlee (2026-12-12)
- Robots is opt-in (`respectRobotsTxtFile`) — solution: turn it on;
  ignore its human-like fingerprint/proxy features per politeness rules.
  Paid flag: Apify platform is the paid hosted route; library is free.
- Phone fit: HTTP mode plausible in Termux Node; browser mode is not.
  Heavier than httpx+Trafilatura for the same article-text job.
- Verdict: **toolbox** (queue/dataset pattern worth copying), conf. high.

### 6. Playwright — LOSER phone 1/5, TOOLBOX laptop 5/5
- Apache-2.0, Microsoft; drives Chromium/Firefox/WebKit, Linux/macOS/
  Windows only in its support matrix — no Android host support; browser
  binaries are large desktop builds. https://github.com/microsoft/playwright
  (2026-12-12)
- Role: laptop lane for JS-rendered pages the phone queue flags as
  "needs rendering" (empty/JS-shell HTML). Output HTML/text returns to
  the same M12 feed format.
- Verdict: **loser (phone) / toolbox (laptop)**, confidence high.

### 7. Crawl4AI — LOSER phone 1/5, TOOLBOX laptop 4/5
- Apache-2.0 **plus an attribution requirement** in LICENSE (flag: credit
  in README/About); Python+Playwright Chromium, clean/fit Markdown,
  CSS/XPath/LLM extraction, deep crawl, Docker server; v0.9.6 20 Nov 2026
  per README. https://github.com/unclecode/crawl4ai (2026-12-12)
- Robots off by default (`check_robots_txt=False`, secondary reports) —
  solution: enable it; disable stealth/undetected modes.
  Paid flag: Crawl4AI Cloud; self-host library is the free route.
- Phone fit: Playwright browser + setup scripts assume desktop Linux/
  Docker — not Termux. Laptop: fastest path to LLM-ready Markdown.
- Verdict: **loser (phone) / toolbox (laptop)**, confidence high.

### 8. Firecrawl — LOSER phone 1/5, TOOLBOX laptop 3/5 (licence flag)
- **AGPL-3.0 server** (SDKs MIT) — flag: modifying + network-serving
  triggers source-sharing; unmodified self-use is the safe route.
  Self-host = Docker Compose stack (API, Playwright, Redis, RabbitMQ,
  PostgreSQL); cloud adds search/anti-bot. https://github.com/firecrawl/firecrawl
  (2026-12-12)
- Overkill for a nightly allowlist; only worth it if M12 later needs a
  scrape/crawl/map API other tools call. Paid flag: cloud credits.
- Verdict: **loser (phone) / toolbox (laptop, AGPL-aware)**, conf. high.

## Feeding M12 (brain's self-updating index)

Nightly phone run emits one JSONL file per run; laptop/brain ingests it.
Proposed record (plain, reviewable):
`{url, canonical_url, fetched_at, http_status, etag, last_modified,
title, author, published, text_md, content_hash, robots: allow|deny,
crawl_delay, source_id, terms_note, needs_render: bool}`
- Dedupe by canonical_url + content_hash; unchanged hash = no re-index.
- Tombstones: 404/410 or robots newly disallowing → mark removed in M12,
  keep hash/history, drop text if terms require.
- Chunking/embeddings happen on the laptop brain, never on the phone;
  phone stores raw JSONL + logs only (storage/thermal friendly).
- Provenance: every chunk in M12 keeps url + fetched_at + hash, so the
  brain can cite and expire stale pages. M12 schema itself NOT CHECKED —
  this is a proposed feed contract, to align when M12 is specified.

## Blockers → solutions (summary)
- JS-only pages → phone flags `needs_render`, laptop Playwright/Crawl4AI
  queue processes them; first try RSS/sitemap/API/official export.
- Native deps in Termux (lxml/Twisted) → Termux packages, Readability
  fallback, Colly static binary, or fetch-on-phone/extract-on-laptop.
- Android background killing → wake-lock, unrestricted battery, tmux,
  resumable queue with per-URL state; a killed night resumes, not restarts.
- Robots/terms risk → allowlist + wrapper-enforced politeness above;
  defaults of Scrapy/Crawlee/Crawl4AI/Colly are never trusted as-is.
- Licence flags → Firecrawl AGPL, Crawl4AI attribution, Trafilatura
  pin ≥1.8 Apache-2.0, BS4 licence verify before use. None dropped for
  price/licence; free self-host routes named for each paid option.
- Site blocks/429 → slow down or drop the source; no stealth, proxies,
  or fingerprint evasion — that is a stop signal, not a puzzle.

## NOT CHECKED
- On-device Termux installs (httpx/Trafilatura lxml, Scrapy/Twisted,
  Crawlee Node version) and Colly arm64 binary execution on the phone.
- BeautifulSoup licence firsthand (conflicting secondary claims).
- M12's actual index schema/API (feed above is a proposal).
- Nothing Phone (3) thermals/storage for all-night crawling; per-site
  terms for any specific source (allowlist review still required).

## Sources (opened firsthand 2026-12-12 unless noted)
1. https://github.com/encode/httpx
2. https://github.com/adbar/trafilatura
3. https://github.com/scrapy/scrapy
4. https://github.com/gocolly/colly
5. https://github.com/mozilla/readability
6. https://github.com/apify/crawlee
7. https://github.com/microsoft/playwright
8. https://github.com/unclecode/crawl4ai
9. https://github.com/firecrawl/firecrawl
Plus RFC 9309 and dated secondary reports via search for robots-default
behaviour (Scrapy/Crawlee/Crawl4AI/Colly) — flagged as secondary above.
