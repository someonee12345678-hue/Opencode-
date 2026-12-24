# B15 context-mode trial — licence checked, trial run, adapter added (off)

Bundle B15, part `context` (issue #685). Date: 2026-12-24.
Verdict: **GREEN — context-mode cuts the bytes placed into an agent's
context by 97–99.8% on all three sample jobs, with no answer changed.
The adapter is added behind a config flag that is off by default.**

## Licence check (done firsthand)

`mksglu/context-mode` is licensed under the **Elastic License 2.0 (ELv2)**
(read from the repository's LICENSE file, SHA
`15259beb88afda1c8790d41cdf948c9e0e4f211d`).

What ELv2 grants: use, copy, distribute, make available, and prepare
derivative works, royalty-free. What it limits:

- the software may not be provided to third parties as a hosted or
  managed service giving access to a substantial set of its features;
- licence-key functionality may not be circumvented, and licensing or
  copyright notices may not be removed or obscured.

The use proposed in #685 — run the plugin locally for our own agents,
and optionally add an adapter that invokes it as an external local tool
behind an off-by-default config flag, without vendoring its code — is
inside the grant and outside the hosted-service limitation. **The
licence allows this use.** The separate hosted "Context Mode Gateway"
service is not part of this trial and was not used.

## Go-ahead and install

The first run of this part stopped before installing anything (the
project's install document had failed a safety check on fetched
content). On 2026-12-24 the owner gave the plain go-ahead in main chat:
"Install context-mode and run the trial."

Installed: `context-mode` **2.2.24** from npm into a scratch directory
outside this repository (`~/workspace/context_mode_trial/`). Nothing
was installed into the repo tree; no `node_modules` or package files
are committed. Node v24.22.1 (the package requires Node ≥ 24.15.0).
The trial drove the real MCP server (`context-mode server --agent
codex`, project directory = this repo's root) over stdio and called
its own tools: `ctx_execute`, `ctx_index`, `ctx_search`.

## Method

Each job ran twice. **Without** context-mode, the agent must read the
whole file, log or document into its context, so the cost is the full
byte count of that content (for job 3, once per question, the re-read
pattern this part exists to cut). **With** context-mode, the cost is
the bytes of the tool results that actually come back to the agent.
Tokens are estimated at 4 bytes per token, the project's own published
estimate. Every with-arm answer was checked against a ground truth
produced outside the trial (grep / direct log inspection).

## Results

| # | Job | Without | With | Saved | Answer changed? |
|---|-----|---------|------|-------|-----------------|
| 1 | Every `503` return path in `panel/api.py` (2,045 lines, 91,614 B) | 91,614 B ≈ 22,904 tok | 1,183 B ≈ 296 tok | **98.7%** | No — 20 of 20 line numbers match the grep ground truth exactly |
| 2 | Failing tests + counts from one full panel + factory test-run log (785 lines, 81,610 B) | 81,610 B ≈ 20,403 tok | 201 B ≈ 50 tok | **99.8%** | No — the 1 failing test and both suite counts match the log exactly |
| 3 | Three factual questions on `research/solutions/SOLUTIONS_R16_2026-12.md` (81,378 B) | 244,134 B ≈ 61,034 tok (3 full re-reads) | 6,829 B ≈ 1,707 tok (112 B index reply + 6,717 B search results) | **97.2%** | No — all three facts present and correct in the search results |

Totals: **417,358 B ≈ 104,340 tokens without; 8,213 B ≈ 2,053 tokens
with — 98.0% fewer bytes in context, and no result changed.**

Per job:

1. **503 paths.** `ctx_execute` ran a short Python scan over
   `panel/api.py` (passed as a file, so the file itself never entered
   context) and printed the 20 matching lines: 1,183 B back for a
   91,614 B file. The line-number set is identical to `grep -n 503`.
2. **Test log.** The log is a genuine full verbose run of both done-bar
   suites (`pytest factory/core/tests -v` then
   `pytest phone/node panel/tests -v`). Disclosure: these suites are
   timing-flaky — unloaded quiet runs were green and produced only a
   1,590 B summary log, so the trial log was produced under CPU
   contention, which surfaced one real timing failure
   (`phone/node/test_coding.py::test_timeout_stops_process_group`,
   a 1-second-timeout test; suite counts 330 passed, then 1 failed /
   386 passed / 4 skipped). The 19 `test_scraper.py` failures from the
   earlier B15 baseline did not reproduce in this session; the failure
   that did surface is the same timing class in the same suite.
   `ctx_execute` over the log printed the failing test and both suite
   summaries: 201 B back for an 81,610 B log, matching the log exactly.
3. **Document questions.** `ctx_index` stored the R16 document
   (33 chunks), then one `ctx_search` call with three queries:
   the sqlite-vec example's returned rows (rows 3 and 1, distance
   0.0707 — present), the local controller's context size (4096-token —
   present), and the supervisor's default worker count (2–4 workers
   with a verifier — present). Even against the generous baseline of
   reading the document only once (81,378 B), the with-arm saves
   91.6%.

## Adapter (added, off by default)

Because the numbers show it helps, this branch adds:

- `factory/core/factory/adapters/context_mode.py` — a small
  standard-library MCP stdio client (`ContextModeAdapter` with
  `execute`, `index`, `search`, `query_document`, plus
  `context_mode_from_config`). It invokes the installed external
  `context-mode` command; none of context-mode's code is vendored.
- A `context_mode` section in `factory/core/config.json` with
  `"enabled": false`. `context_mode_from_config` returns None while
  the flag is off, and nothing else in the factory calls the adapter —
  no lane uses it until the owner turns it on by hand.
- `factory/core/tests/test_context_mode_adapter.py` — 11 tests
  (off-by-default behaviour, shipped config stays off, command
  validation, and a stub-MCP-server round trip). No test needs the
  real tool, Node, or the network.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you. PR #690 stays a draft for your review;
context-mode stays off in the factory until you turn it on.
