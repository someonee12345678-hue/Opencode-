# Directory Inventory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and run a standard-library GitHub/web directory inventory that records every entry, a deterministic score, and a reviewable reason in one CSV per requested directory.

**Architecture:** One Python 3 command, `research/tools/inventory/inventory.py`, owns source specifications, HTTP access, pagination, date-range splitting, link extraction, scoring, CSV writing, and summary rendering. Recorded JSON/HTML fixtures under `research/tools/inventory/tests/fixtures/` exercise every source and failure path without network access. The script's checked-in `DIRECTORIES` list makes the requested run reproducible, while helper functions keep collectors independently testable.

**Tech Stack:** Python 3 standard library only (`argparse`, `base64`, `csv`, `dataclasses`, `html`, `json`, `math`, `pathlib`, `re`, `time`, `urllib`).

**Spec:** GitHub issue “Directory inventory: list and score every entry of every directory link” supplied in the task context.

## Global Constraints

- Put the implementation in `research/tools/inventory/inventory.py`.
- Support exactly four source types: `topic`, `org`, `awesome`, and `page`.
- Use `GITHUB_TOKEN` from the environment for GitHub requests; never print, persist, or log its value.
- Use the Python standard library only.
- Keep all project words in one editable list at the top of `inventory.py`.
- Write one CSV per directory under `research/tools/inventory/` and one `SUMMARY.md` there.
- Every CSV row must contain source, name, URL, description, stars, last push date, archived state, SPDX licence, topics, score, and reason.
- Sleep between GitHub search pages to remain below 30 search requests per minute.
- Tests use recorded fixtures and never access the network.
- Run tests with `python3 -m unittest discover -s research/tools/inventory/tests`.
- Do not judge entries in this job and do not modify control files.
- Do not run `git commit`; the GitHub Action infrastructure handles the pull request.

## Review Focus

1. A topic range reaches the 1,000-result search ceiling → split the range until each child reports fewer than 1,000 and verify the summed row count equals the summed reported total.
2. A repository list spans multiple API pages → fetch every page without duplicate rows.
3. A README or HTML page contains Markdown, HTML, and bare links → extract each eligible outbound URL once and in source order.
4. A row has matching keywords, 2026 activity, stars, or archived state → produce the exact deterministic score and a reason naming every applied rule.
5. A web page returns an HTTP error → emit one row whose reason contains `could not open` and the HTTP code instead of aborting the directory.

---

### Task 1: Scoring, row normalization, and link extraction

**Files:**
- Create: `research/tools/inventory/inventory.py`
- Create: `research/tools/inventory/tests/test_inventory.py`
- Create: `research/tools/inventory/tests/fixtures/readme.md`
- Create: `research/tools/inventory/tests/fixtures/page.html`

**Interfaces:**
- Produces: `PROJECT_WORDS: list[str]`, containing the exact project words from the issue in one editable list.
- Produces: `score_row(row: dict) -> tuple[int, str]`, applying keyword, recent-activity, log-star, and archived rules.
- Produces: `extract_readme_links(markdown: str) -> list[str]`, returning unique absolute HTTP(S) links in first-seen order.
- Produces: `extract_page_links(html: str, page_url: str) -> list[str]`, returning unique off-site HTTP(S) links in first-seen order.
- Produces: `normalize_repository(repo: dict) -> dict`, with exactly the required CSV fields.

- [ ] **Step 1: Write failing scoring and extraction tests**

Load the recorded Markdown and HTML fixtures. Assert keyword matching includes both `legal+citation` and `pushed 2026-11`; assert a repository pushed in 2019 with no project words produces `no project words; last push 2019`; assert an archived row is penalized; assert star points grow logarithmically; assert Markdown, HTML-href, and bare links are extracted once; and assert same-site page links are excluded while off-site links remain.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: FAIL because `inventory.py` does not exist.

- [ ] **Step 3: Implement deterministic scoring and extraction**

Use one case-insensitive `PROJECT_WORDS` list. Award 2 points per distinct matched project word, 4 points when the last push year is 2026, `floor(log10(stars + 1))` points for stars capped at 5, and subtract 5 for archived repositories. Match ordinary words on token boundaries, allow the specified prefix `orchestrat`, and match multi-word phrases exactly. Build reasons from matched words, `pushed YYYY-MM`, exact star count, `archived`, `no project words`, and `last push YYYY-MM` so every row explains its result.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: PASS for scoring and extraction.

---

### Task 2: Topic, organization, awesome-list, and page collectors

**Files:**
- Modify: `research/tools/inventory/inventory.py`
- Modify: `research/tools/inventory/tests/test_inventory.py`
- Create: `research/tools/inventory/tests/fixtures/topic_search.json`
- Create: `research/tools/inventory/tests/fixtures/org_repos_page_1.json`
- Create: `research/tools/inventory/tests/fixtures/org_repos_page_2.json`
- Create: `research/tools/inventory/tests/fixtures/readme.json`
- Create: `research/tools/inventory/tests/fixtures/repository.json`
- Create: `research/tools/inventory/tests/fixtures/page_error.json`

**Interfaces:**
- Produces: `GitHubClient.get_json(path: str, query: dict[str, object] | None = None) -> object` and `GitHubClient.get_text(url: str) -> tuple[str, int]`.
- Produces: `split_date_range(start: date, end: date, total: int) -> list[tuple[date, date]]` for ranges at or above the 1,000-result ceiling.
- Produces: `collect_topic(name: str, client: GitHubClient, sleep=time.sleep) -> InventoryResult`.
- Produces: `collect_org(name: str, client: GitHubClient, sleep=time.sleep) -> InventoryResult`.
- Produces: `collect_awesome(repo: str, client: GitHubClient, sleep=time.sleep) -> InventoryResult`.
- Produces: `collect_page(url: str, client: GitHubClient, sleep=time.sleep) -> InventoryResult`.
- Produces: `InventoryResult` with source, link, rows, reported total, and total-match status.

- [ ] **Step 1: Write failing collector tests**

Inject a fake client and sleep callable. Assert a topic reporting 1,000 results is split recursively, topic pagination follows `total_count`, and the collected row count is checked against the summed API totals. Assert organization pagination reads both fixture pages. Assert README links become rows and GitHub repository links gain fixture metadata. Assert a failed page produces exactly one row containing `could not open` and the recorded HTTP code.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: FAIL because the collector interfaces do not exist.

- [ ] **Step 3: Implement HTTP and source collectors**

Use `urllib.request.Request` with bearer authentication only when `GITHUB_TOKEN` exists. Search topics with `q=topic:<name> created:START..END`; split any range whose `total_count` is at least 1,000 at its midpoint, advancing the right boundary by one day. Page through search results in chunks of 100 and sleep at least 2.1 seconds between search requests. Page organization repositories through `/orgs/<org>/repos`. Decode base64 README content, extract links, and fetch metadata for unique `github.com/<owner>/<repo>` links. Resolve and filter page anchors to off-site links.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: PASS for all collector fixtures.

---

### Task 3: CSV, summary, CLI, and requested source list

**Files:**
- Modify: `research/tools/inventory/inventory.py`
- Modify: `research/tools/inventory/tests/test_inventory.py`
- Create: `research/tools/inventory/tests/fixtures/inventory_rows.csv`

**Interfaces:**
- Produces: `write_csv(path: Path, rows: list[dict]) -> None` with a stable required header and deterministic row order.
- Produces: `write_summary(path: Path, results: list[InventoryResult], cutoff: int) -> None` with one table row per directory and each directory's top 10 entries.
- Produces: `DIRECTORIES: list[dict]`, containing all 28 requested topics, organizations, awesome lists, and pages.
- Produces: `main(argv: list[str] | None = None) -> int`, with `--output-dir`, `--cutoff`, and `--only` controls.

- [ ] **Step 1: Write failing output and CLI tests**

Assert the CSV header and values are stable, the summary contains every directory's link, found count, reported total, count-at-or-above-cutoff count, and top 10, and `--only` restricts execution without affecting the requested default source list.

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: FAIL because the output and CLI interfaces do not exist.

- [ ] **Step 3: Implement output and CLI**

Write CSV rows in source order with the header `source,name,url,description,stars,last_push_date,archived,spdx_license,topics,score,reason`. Sort each directory's top-ten selection by descending score with stable source/name tie-breakers. Render `SUMMARY.md` with the selected cut-off, rationale, and one Markdown table row per directory. Keep all requested source specifications in `DIRECTORIES`.

- [ ] **Step 4: Run focused and repository verification**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: PASS.

Run: `python3 -m compileall -q research/tools/inventory`

Expected: exit status 0 with no output.

Run: `git diff --check`

Expected: exit status 0 with no whitespace errors.

---

### Task 4: Run all requested directories and review generated artifacts

**Files:**
- Create: `research/tools/inventory/*.csv`
- Create: `research/tools/inventory/SUMMARY.md`

**Interfaces:**
- Consumes: the CLI and `DIRECTORIES` from Task 3.
- Produces: one generated CSV and one summary for each of the 28 requested directories.

- [ ] **Step 1: Execute the full inventory**

Run: `python3 research/tools/inventory/inventory.py --output-dir research/tools/inventory --cutoff 8`

Expected: all 28 CSV files and `SUMMARY.md` are written; no token value appears in output.

- [ ] **Step 2: Validate generated artifacts**

Assert the summary has 28 directory rows, every directory has a CSV, each topic's found count matches its reported total, every row has all required fields and a non-empty reason, and page failures are represented by one `could not open` row.

- [ ] **Step 3: Run final verification**

Run: `python3 -m unittest discover -s research/tools/inventory/tests -v`

Expected: PASS.

Run: `python3 -m compileall -q research/tools/inventory`

Expected: exit status 0 with no output.

Run: `git diff --check`

Expected: exit status 0 with no whitespace errors.

Run: `git status --short`

Expected: only the plan, inventory implementation, tests, fixtures, generated CSV files, and `SUMMARY.md` are changed; no control file, secret, token, IP address, or personal data is present.
