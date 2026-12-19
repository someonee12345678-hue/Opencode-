# UCLRCDE v0 — case-law engine prototype

A plain-Python, seven-step case-law engine that turns a made-up family-law
scenario into an answer built only from A2AJ judgment quotations, with a
word-for-word code check and a second-model critic. It uses only the free
NVIDIA NIM and Groq lanes. It makes no new paid calls.

> **Made-up test facts only. Not legal advice.** Everything in the fixtures
> is invented; no real case text is stored in this folder.

## The seven steps

1. **Understand** — a model turns the scenario into issues, key facts and
   legal tests.
2. **Search terms** — the query builder writes A2AJ queries, one document
   per issue, with dates and numbers removed.
3. **Search** — at most **12** polite requests to `api.a2aj.ca` (BCCA and
   BCSC), with a five-second gap and back-off on HTTP 429. Search reserves
   one fetch attempt per distinct hit, up to five, within the shared budget.
4. **Keep or drop** — a model ranks the hits from titles and snippets and
   keeps the top **5**.
5. **Read** — each kept judgment is fetched once; **one model call per
   judgment** pulls exact quotations.
6. **Answer** — a model writes the answer only from those quotations and
   cites each one.
7. **Verify** — code checks every quotation word for word (whitespace and
   curly quotes normalised). A miss raises **UC-Q1**, drops the quote and
   redoes step 6 once. A critic model from the other provider flags
   unsupported claims.

Every step logs its model, tokens in/out, seconds and an error code. The
ladder is **retry → better model → other provider → stop with an error
code** (`UC-M1`).

## Free lanes

| Lane | Key (environment variable) | Base URL |
|---|---|---|
| NVIDIA NIM | `NVIDIA_API_KEY` | `https://integrate.api.nvidia.com/v1` |
| Groq | `GROQ_API_KEY` | `https://api.groq.com/openai/v1` |

Keys are read from the environment at call time. They are never printed,
logged, written to a file or put in an exception message. A lane whose key
is missing is skipped silently.

## Model sources and candidate policy

Provider pages and current free-tier availability are NOT CHECKED for
each ID below. Earlier NVIDIA catalogue and HTTP 410 claims are also
NOT CHECKED.

| Model ID | Provider page |
|---|---|
| `minimaxai/minimax-m3.1-flash` | NOT CHECKED |
| `nvidia/nemotron-3-ultra-550b-a55b` | NOT CHECKED |
| `openai/gpt-oss-20b` | NOT CHECKED |
| `openai/gpt-oss-120b` | NOT CHECKED |
| `deepseek-ai/deepseek-v4.1-flash` | NOT CHECKED |
| `deepseek-ai/deepseek-v4-pro-0813` | NOT CHECKED |
| `deepseek-ai/deepseek-v3.2` | NOT CHECKED |
| `opencode/deepseek-v4.1-flash-free` (historical demo runner) | NOT CHECKED |

Rule 8 prohibits DeepSeek for all legal work, including synthetic examples.
No candidates are approved. Leave `CASELAW_CANDIDATE_MODELS` empty.
Every step rejects candidate IDs containing `deepseek` in any letter case
with `UC-M1`, even if later added to the allowlist.

## Safety

- The banner **Made-up test facts only. Not legal advice.** is on every
  report.
- Input over **20,000 characters** is refused with `UC-U1`.
- Only the scenario text, the A2AJ response text, and artifacts derived
  from them (issues, queries, snippets, quotations, the draft answer)
  are sent to a model. No files, paths, environment or keys.
- Search terms never contain dates, ages, section numbers or other
  numbers; `/search` never receives `start_date` or `end_date`.
- At most 12 A2AJ attempts per question, including up to 5 fetch attempts and counting all retries.

## Run it

Live (needs the two free keys in the environment):

```sh
cd research/prototypes/caselaw_v0
python3 cli.py "Made-up test scenario ..."
```

Offline, replaying the recorded fixtures (no network, no keys):

```sh
cd research/prototypes/caselaw_v0
python3 -m unittest discover -s tests
```

The offline replay is exposed as `engine.run_offline(scenario)` for tests.
It deliberately uses the fixture with one fabricated quote so the `UC-Q1`
drop-and-redo path is exercised.
The request caps count real HTTP attempts, retries included.

## Report

A run that stops prints its error code and then the Steps table for the steps it got through, so the report says which step and which model stopped it. An empty answer, or one a step can't use (most steps need a JSON object), counts as a failed try: the same model gets one more try with double the token budget (at most 8000), then the ladder moves to the next model. If no model gives a usable answer, `UC-M1` names the last answer's model and its first 160 characters. A rung gets at most two answers. With a time budget (`CASELAW_TIME_BUDGET_SECONDS`; the workflow sets 40 minutes inside its 50-minute limit) the engine stops itself with `UC-T1` before a model call once the budget is used, so a report with the Steps table is always posted.

`engine.run(scenario)` returns Markdown with:

- the answer and its quoted support;
- the cases used;
- one row per step (model, tokens, seconds, error code);
- the paid-model cost estimate from
  `research/tools/CASELAW_COST_2026-12.md` §4b;
- the verification result, including any dropped quotes.

## Try it from a phone

The follow-up workflow is `runner/ask-engine.yml` (Claude moves it into
`.github/workflows/` in a reviewed pull request). It answers an issue that
the owner labels `ask-engine`, or a manual `workflow_dispatch` scenario,
using the free-lane secrets. See `HOW_TO_TRY.md` for the five phone steps
and the security controls.

`DEMO_2026-12.md` is the report from the first live proof run. In this
runner lane the free-lane keys were not present, so it records the real
A2AJ result and the `UC-M1` stop instead of an answer. When the workflow
runs in Actions with the secrets, the same pipeline reaches the answer and
verification steps. Live runs must stay on made-up text until the privacy
rules in the repository's `AGENTS.md` allow otherwise.
