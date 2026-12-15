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
   BCSC), with a five-second gap and back-off on HTTP 429.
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

## Candidate models (DeepSeek on NVIDIA)

NVIDIA Build also hosts DeepSeek as free endpoints on the same
`NVIDIA_API_KEY`: `deepseek-ai/deepseek-v4.1-flash`,
`deepseek-ai/deepseek-v4-pro-0813` and `deepseek-ai/deepseek-v3.2`. They
are **candidates to measure, not defaults**. A run uses one only when
`CASELAW_CANDIDATE_MODELS` names it for a step, as comma-separated
`step=model` pairs:

```sh
CASELAW_CANDIDATE_MODELS='answer=deepseek-ai/deepseek-v4.1-flash,critic=deepseek-ai/deepseek-v4-pro-0813'
```

A named candidate replaces the better model on the NVIDIA rung for that
step only; the rest of the ladder and the error codes do not change. An
unknown step or model name is refused before any call. Before the first
call to a candidate the engine asks NVIDIA `GET /v1/models`; if the model
is missing (or the check fails) it skips that candidate for the run, falls
back to the normal rung and says so in the report's Steps table.

The `runner/ask-engine.yml` workflow accepts the same list as the optional
`candidate_models` manual input (the owner moves it into place in a
reviewed pull request).

A candidate becomes a default only after the certification suite's
position test and drift baseline
(`research/prototypes/certification/suite/tools/position.py` and
`drift.py`) show it at least as good as the current rung.

## Safety

- The banner **Made-up test facts only. Not legal advice.** is on every
  report.
- Input over **20,000 characters** is refused with `UC-U1`.
- Only the scenario text, the A2AJ response text, and artifacts derived
  from them (issues, queries, snippets, quotations, the draft answer)
  are sent to a model. No files, paths, environment or keys.
- Search terms never contain dates, ages, section numbers or other
  numbers; `/search` never receives `start_date` or `end_date`.
- At most 12 searches and 5 judgment fetches per question.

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
