# UCLRCDE search-term builder — prototype

This prototype does one small job well: given a few made-up family-law
documents, it pulls out the legal tests, statutes, variants and key facts,
writes a native query for each source, auto-searches only where the source
allows it, and produces one Markdown report plus one JSON file.

It is **not** AI research, a scraper, a crawler, or legal advice. It does not
copy judgment text. It does not use a real case file.

## What it does

1. Reads every `.txt` file in `documents/`.
2. Pulls terms from each document. The default is a deterministic fallback.
   An optional AI lane can add terms, but every AI quote must be verbatim in
   the document before it is accepted.
3. Writes the same research idea in each source's own syntax:
   - **A2AJ**: `AND` / `OR` / `NOT`, parentheses, quotes, `*`, `NEAR/n`.
   - **bccourts.ca**: `AND` / `OR` / `NOT`, `w/n`, quotes, `*`, no parentheses.
   - **CanLII**: `AND` / `OR` / `NOT`, `/s`, `/p`, `/n`, quotes, `*`.
4. Builds 12 broad-to-narrow ideas per source, capped at 36 queries.
5. Auto-searches **A2AJ only**, with a 5-second gap between requests.
6. Gives **one-tap browser search links** for bccourts.ca and CanLII. The
   runner never calls those two sites.
7. Keeps or drops each result with a one-line reason. Kept results are ranked
   BCCA before BCSC; old BCSC results (before 2015) are dropped; non-BC courts
   and non-family topics are dropped.
8. Writes `report.md` and `report.json`.

## Quick start

From this folder:

```bash
python3 main.py
```

That is the offline run. It uses `fixtures/offline_results.json`, makes no
network call, and writes `example_output/report.md` and
`example_output/report.json`.

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

Use a different output folder:

```bash
python3 main.py --out /tmp/query-builder-out
```

## Live A2AJ run

Only A2AJ is called:

```bash
python3 main.py --live
```

The runner reads the documented `/search` fields from `query_writer.py` and
paces automatic requests. It never calls CanLII or bccourts.ca. A2AJ limits
are 1,000 requests/hour and 5,000 requests/day per IP; bulk work belongs on
HuggingFace.

## Optional AI lane

The prototype works with no AI. To add a term pull from an OpenAI-compatible
endpoint:

```bash
export OPENCODE_API_KEY="..."       # never commit this
python3 main.py \
  --ai \
  --ai-base-url https://opencode.ai/zen/v1 \
  --ai-model opencode/deepseek-v4-flash-free
```

Free lanes that have been used for this kind of work:

- OpenCode Zen free model (OpenCode's own free lane).
- NVIDIA NIM, base URL `https://integrate.api.nvidia.com/v1`.
- SambaNova Cloud, base URL `https://api.sambanova.ai/v1`.
- Groq, OpenAI-compatible base URL.
- A phone-local OpenAI-compatible server. Pass `--ai-key-env ""` when the
  local server needs no key.

Keys live only in environment variables or GitHub secrets. The code never
writes a key to a file and never prints one. If a key is missing, the run
stops with a plain message or falls back to the no-AI lane.

## Output

`report.md` has these sections:

1. Rules used.
2. Terms with the exact source sentence and character offset.
3. Queries, broad to narrow, with the mode and A2AJ fields.
4. Kept results, with the reason and source query.
5. Dropped results, with the reason. The cut is visible on purpose.
6. Tap-to-search links.
7. Automatic A2AJ runs.

`report.json` contains the same data as structured objects: rules, documents,
terms, queries, runs, kept and dropped.

The checked-in example uses fake fixture results and fake `example.invalid`
URLs. It is not a real search result.

## Files

| File | Job |
| --- | --- |
| `main.py` | Command line entry point; offline by default. |
| `documents.py` | Load documents, split sentences, verify quotes. |
| `extract_terms.py` | Deterministic term pull plus optional AI term pull. |
| `query_writer.py` | Per-source syntax and the 36-query plan. |
| `runner.py` | Source policy, tap links, pacing, 429 backoff, A2AJ fetch. |
| `relevance.py` | Keep/drop rules and one-line reasons. |
| `report.py` | Markdown report and JSON payload. |
| `ai_lane.py` | Optional OpenAI-compatible client. |
| `RULES.md` | Source quotes, links and decisions, checked 6 Dec 2026. |
| `documents/` | Three invented family-law documents. |
| `fixtures/offline_results.json` | Fake A2AJ responses for offline tests. |
| `tests/` | Stdlib `unittest` tests, no network. |

## Source rules in one line each

- **A2AJ**: automatic search allowed. Public API, no key, documented limits.
- **bccourts.ca**: tap-to-search only. No public API; POST form; Court blocks
  search-engine indexing; no permission for automated searches.
- **CanLII**: tap-to-search only; API not used. Terms prohibit systematic or
  programmatic downloading; the API is metadata-only and has no keyword search.

The full quotes and links are in `RULES.md`.

## Limits

- This is a prototype, not a product.
- A2AJ results are metadata, citation, snippet and URL only.
- The relevance cut is deliberately simple: court, date, family topic, and a
  query-term match. It is not a legal relevance judgment.
- The 2015 cutoff applies to BCSC only; older BCCA cases can still be kept.
- bccourts.ca has no GET query-string; the report gives the query to paste into
  **Full Text**.
- CanLII gets a normal browser search URL and is never called by code.
- No real names, case files, secrets or IP addresses belong in this folder.
