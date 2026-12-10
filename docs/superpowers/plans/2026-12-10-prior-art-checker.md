# Prior-art Checker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `tools/prior_art/` so a builder can search GitHub, npm, Hugging Face models and spaces, and Hacker News for prior art using only free official APIs.

**Architecture:** One Python 3 standard-library command, `tools/prior_art/check.py`, owns source request construction, response normalization, keyword scoring, caching, aggregation, and CLI rendering. `tools/prior_art/test_check.py` exercises the public behavior with saved JSON fixtures and injected HTTP responses, so tests never use the network. Each API is one source unit, including the two Hugging Face endpoints, so timeout/retry failures identify the exact endpoint that failed.

**Tech Stack:** Python 3 standard library only (`argparse`, `dataclasses`, `html`, `json`, `pathlib`, `re`, `time`, `urllib`).

**Spec:** GitHub issue #321 ("Prior-art checker for the control panel").

## Global Constraints

- CLI: `python3 tools/prior_art/check.py "<idea text>" [--json] [--limit 10]`.
- Use only GitHub repository search, npm registry search, Hugging Face models/spaces, and Hacker News Algolia.
- Use `GH_TOKEN` when present; otherwise GitHub requests are unauthenticated.
- Never print, persist, or log token values.
- Every request has a 10-second timeout and each source gets one retry.
- A failed source is reported and does not stop other sources.
- Cache successful source responses for 24 hours under `~/.cache/prior_art/`.
- Results are sorted by a 0–100 plain keyword-overlap score and limited to the requested count.
- Verdict is exactly one of `looks new`, `similar things exist`, or `this already exists`.
- Tests use saved fixture JSON for every source and perform no network access.
- Do not modify control files or add workflow files.

## Review Focus

1. A source times out or returns invalid JSON → the source appears in failed-source output while other sources still produce results.
2. `GH_TOKEN` is absent → GitHub still requests the public endpoint without an Authorization header.
3. A cached entry is older than 24 hours → the source is fetched again instead of reused.
4. An idea has no meaningful keywords → the checker returns a valid report with zero scores rather than raising.
5. The CLI is given a non-positive limit → it rejects the arguments before making any request.

---

### Task 1: Keyword scoring and fixture-backed source parsers

**Files:**
- Create: `tools/prior_art/check.py`
- Create: `tools/prior_art/test_check.py`
- Create: `tools/prior_art/fixtures/github_repositories.json`
- Create: `tools/prior_art/fixtures/npm_search.json`
- Create: `tools/prior_art/fixtures/huggingface_models.json`
- Create: `tools/prior_art/fixtures/huggingface_spaces.json`
- Create: `tools/prior_art/fixtures/hackernews_search.json`

**Interfaces:**
- Produces: `tokenize(text: str) -> set[str]` for case-insensitive meaningful keywords.
- Produces: `match_score(idea: str, name: str, description: str) -> int` returning a 0–100 percentage of idea keywords present in the result text.
- Produces: `parse_github(payload: dict) -> list[dict]`, `parse_npm(payload: dict) -> list[dict]`, `parse_huggingface_models(payload: list) -> list[dict]`, `parse_huggingface_spaces(payload: list) -> list[dict]`, and `parse_hackernews(payload: dict) -> list[dict]`.
- Every normalized result has `source`, `name`, `url`, `description`, and `last_updated`; source-specific `stars`, `likes`, or `points` appears only when supplied.

- [ ] **Step 1: Write failing parser and score tests**

Load each saved fixture and assert the normalized name, URL, description, update time, and source-specific metric. Assert `match_score("command line git checker", "git checker", "A command line tool") == 100`, an unrelated result scores zero, and every score is between 0 and 100.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: FAIL because `tools.prior_art.check` does not exist.

- [ ] **Step 3: Implement tokenization, scoring, and parsers**

Tokenize Unicode words with `re`, lowercase them, remove a fixed English stop-word set, and use unique sets. Score by `round(100 * matched_idea_keywords / total_idea_keywords)`, or zero when the idea has no keywords. Normalize each documented API field without requiring optional fields to exist.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: PASS for scoring and all five fixture parsers.

---

### Task 2: Requests, retry, authentication, and 24-hour cache

**Files:**
- Modify: `tools/prior_art/check.py`
- Modify: `tools/prior_art/test_check.py`

**Interfaces:**
- Consumes: the parsers from Task 1.
- Produces: `fetch_json(url: str, headers: dict[str, str], opener=None, timeout: int = 10) -> object`.
- Produces: `fetch_source(source: str, idea: str, opener=None, cache_dir: Path | None = None, now=None) -> list[dict]`.
- Produces: `source_url(source: str, idea: str) -> str` and `request_headers(source: str) -> dict[str, str]`.
- Cache filenames are SHA-256-derived and payloads contain only normalized results plus `cached_at`; the idea is not stored in the cache.

- [ ] **Step 1: Write failing network-policy tests**

Use an injected fake opener to assert the timeout is 10, a source is attempted twice after one failure, a present `GH_TOKEN` adds an Authorization header, an absent token adds none, a fresh cache suppresses a second request, and an expired cache triggers another request.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: FAIL because request and cache helpers do not exist.

- [ ] **Step 3: Implement requests and cache**

Use `urllib.request.Request` and `urllib.request.urlopen`, parse JSON with `json.loads`, retry each source once, and convert failures to a short source-safe error message. Read a cache entry only when `0 <= now - cached_at < 86400`; otherwise fetch and replace it. Write cache entries atomically beneath `~/.cache/prior_art/` by default.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: PASS for request construction, retry, authentication, and cache behavior.

---

### Task 3: Aggregation, verdict, CLI, and documentation

**Files:**
- Modify: `tools/prior_art/check.py`
- Modify: `tools/prior_art/test_check.py`
- Create: `tools/prior_art/README.md`

**Interfaces:**
- Produces: `search(idea: str, limit: int = 10, opener=None, cache_dir: Path | None = None, now=None) -> dict` with `idea`, `results`, `failed_sources`, `failures`, and `verdict` keys.
- Produces: `verdict_for(results: list[dict]) -> str` returning exactly one of the three required verdicts.
- Produces: `main(argv: list[str] | None = None) -> int`; JSON mode writes one JSON report, and text mode writes result lines, failed-source lines, and one `Verdict: ...` line.

- [ ] **Step 1: Write failing aggregation and CLI tests**

Inject a fake source provider or fake opener to assert score sorting, top-N limiting, failed-source isolation, verdict thresholds, JSON serialization, and rejection of a non-positive `--limit`.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: FAIL because aggregation and CLI helpers do not exist.

- [ ] **Step 3: Implement aggregation and CLI**

Search all source units independently, add scores, sort by descending score with stable source/name tie-breakers, truncate to `limit`, and derive the verdict from the top score (`80+` = `this already exists`, `50+` = `similar things exist`, otherwise `looks new`). Parse the idea as one or more positional words, support `--json`, and validate `--limit >= 1`.

- [ ] **Step 4: Add the README**

Document the one-line command, `--json`, `--limit`, source list, token behavior, retry/timeout behavior, cache location and age, and the offline test command.

- [ ] **Step 5: Run focused and repository verification**

Run: `python3 -m unittest tools.prior_art.test_check -v`

Expected: PASS.

Run: `python3 -m unittest discover -s tests`

Expected: PASS, or report the repository's pre-existing discovery failure by name.

Run: `python3 -m compileall -q tools/prior_art`

Expected: exit status 0 with no output.

Run: `git diff --check`

Expected: exit status 0 with no whitespace errors.

- [ ] **Step 6: Review the final diff**

Confirm only the planned prior-art files changed, no token or private data appears, fixtures are fictional, tests do not call the network, and all required CLI fields and verdicts are present.
