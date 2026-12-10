# TOOLS G9a — Evaluator-optimizer pattern, part a (7 links): does it help UCLRCDE / APCCS?

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-10**. This is **group G9, part a** of the 14 evaluator-optimizer links Micah sent on 9 Dec. It covers the seven code/tutorial links; the two topic pages (evaluator-optimiser, agentic-patterns) are directories and belong to inventory #278. Every claim below comes from the README, notebook, source file or page named in the section, opened on **2026-12-10**. **Nothing was run:** no loop was built, no model was called, no cloud account was created and no paid key was used. Free lanes only. Each quoted snippet is under 15 words.

The judge is what **UCLRCDE** and **APCCS** already do:
- **UCLRCDE:** steps 1–7 (understand → searches → A2AJ search → keep/drop → quotes → answer → cross-company critic), tier certification (#192 / PR #229) and costs (`CASELAW_COST_2026-12.md`, PR #223).
- **APCCS:** second-bot review → **one fix round** → re-review → auto-merge (`phone/phone_runner.py`, #228/#265/#273), tier switching (#227) and the planned cost-capped child panel.

**One-line answer.** **Two wins, four keepers, one loser.** The code worth copying is **mcp-agent's `EvaluatorOptimizerLLM`** (typed rating, keep-the-best-response, hard refinement cap) and the **DeepSeek self-optimizing-plugin** (a *deterministic* evaluator plus a marked-region rewrite, so the writer cannot game the grader). The Anthropic notebook, the AWS accelerator and the Cloudflare demo are clean reference implementations of the same loop — take one idea from each. The Spring AI repo is a dormant, unlicensed tutorial and the Azure Logic Apps page is a course page; neither adds a runnable artifact we do not already have.

## Summary table

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| [anthropics/claude-cookbooks — evaluator_optimizer.ipynb](https://github.com/anthropics/claude-cookbooks/blob/main/patterns/agents/evaluator_optimizer.ipynb) | MIT reference notebook: generator + evaluator in a `while True` loop, `PASS/NEEDS_IMPROVEMENT/FAIL` XML, feedback memory | **TOOLBOX** | Copy the PASS gate and "reflect on prior attempts" memory into APCCS; do **not** copy the unbounded loop |
| [aws-samples/sample-agentic-value-accelerator — evaluator-optimizer](https://github.com/aws-samples/sample-agentic-value-accelerator/blob/main/platform/control_plane/templates/evaluator-optimizer/README.md) | Apache-2.0 template (Strands + LangGraph + Terraform) with a numeric 1–5 threshold and `max_iterations` | **TOOLBOX** | Copy the `threshold` + `max_iterations` + `criteria` API shape into the APCCS fix round |
| [cloudflare/ai — evaluator-optimiser](https://github.com/cloudflare/ai/blob/main/demos/evaluator-optimiser/README.md) | MIT Cloudflare Workflow demo: 8B model drafts and evaluates, 70B model rewrites **once** if needed | **TOOLBOX** | Copy the cheap-model/expensive-model split for UCLRCDE step 6 cost control |
| [deepseek-ai/deepseek-harness — discussion #4388](https://github.com/deepseek-ai/deepseek-harness/discussions/4388) | Self-optimizing plugin: solver → **deterministic** evaluator (tests) → optimizer rewrites a marked region in place | **WIN** | APCCS fix round and UCLRCDE step 7: make the grader deterministic and bound each edit |
| [BootcampToProd/spring-ai-evaluator-optimizer-workflow](https://github.com/BootcampToProd/spring-ai-evaluator-optimizer-workflow) | 1-star Spring AI / Gemini tutorial (Writer + Editor), dormant since June 2025, **no licence** | **LOSER** | Only the hard `80-word limit` rubric idea is worth noting |
| [lastmile-ai/mcp-agent — evaluator_optimizer.py](https://github.com/lastmile-ai/mcp-agent/blob/main/src/mcp_agent/workflows/evaluator_optimizer/evaluator_optimizer.py) | Apache-2.0 library class: typed `EvaluationResult`, `min_rating`, `max_refinements`, returns the **best** response | **WIN** | APCCS review loop and UCLRCDE step 7 critic wrapper |
| [azure.github.io/logicapps-labs — evaluator-optimizer](https://azure.github.io/logicapps-labs/docs/logicapps-ai-course/build_multi_agent_systems/evaluator-optimizer/) | Microsoft course page: two Logic Apps agents (writer + supervisor) in a nested-agent loop | **LOSER** | Keep only the "design for convergence" line; no code/licence to borrow |

**Competes or complements.** All seven implement the same loop we already run; they **compete with each other** as the one reference to copy, and they **complement** #229 and `TOOLS_E3_checks-review.md` by naming concrete stop rules, rubrics and anti-gaming tricks. None replaces the cross-company critic in UCLRCDE step 7 or the different-provider second bot in APCCS. They are not duplicates of anything already in `research/tools/` (searched: no prior evaluator-optimizer entry). They sit beside `TOOLS_G8` (Uber's eval/ablation harness) and #229 (per-tier certification bars).

---

## 1. Anthropic cookbook — `evaluator_optimizer.ipynb` — https://github.com/anthropics/claude-cookbooks/blob/main/patterns/agents/evaluator_optimizer.ipynb

**What it is and what it actually does.** A Jupyter notebook in Anthropic's official cookbooks repo (MIT, **56,038 stars**, 6,858 forks, last notebook edit 2025-11-28, repo pushed 2026-12-10). One `generate()` call writes a solution; one `evaluate()` call "provides evaluation and feedback in a loop"; the evaluator must reply `<evaluation>PASS...</evaluation>`. The evaluator prompt says: "You should be evaluating only and not attemping to solve the task." and "Only output \"PASS\" if all criteria are met". The generator is told to put its plan in `<thoughts>` and its output in `<response>`, and on each retry the loop passes "Previous attempts" plus the latest feedback. The sample task is a coding exercise judged on correctness, complexity and style. It calls `claude-sonnet-5-5` through `util.py` (`max_tokens=4096`).

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** a literal string match on `PASS`. There is **no numeric score and no iteration cap** — the Python is `while True`, so a lenient or stuck evaluator can loop forever.
- **Rubric:** a free-text evaluator prompt with three criteria for the sample; nothing structured beyond the three-value tag.
- **Rounds:** unbounded.
- **Cost:** no budget; every retry re-sends the growing "Previous attempts" list, so context and cost climb each round.
- **Critic independence:** weak — writer and critic are the **same model** (`claude-sonnet-5-5`), just different prompts.
- **Gaming:** the writer sees the full prior attempts and the feedback, and the grader is the same model family, so it is easy to please.

**Six checks.** Real job: yes, as the canonical teaching version of the loop we run; it is a reference, not a drop-in. Runs free/phone/Actions: the **idea** does; the notebook needs an `ANTHROPIC_API_KEY` (paid) — copy the pattern, do not run it. Verified: quotes above, official file, 2026-12-10. Licence: MIT. Stable: repo very alive, but this notebook has not changed since 2025-11-28. Adds: the concise `PASS/FAIL` gate and the explicit "reflect on previous attempts" memory — we have neither as a named step.

**Verdict: TOOLBOX.** Use it as the readable baseline. Copy the **structured PASS gate** and the **reflection-on-prior-attempts** prompt into the APCCS fix round and UCLRCDE step 7, but **add a hard cap** (we already have one fix round) and **keep the critic on a different provider** (our rule). Do not copy `while True`.

---

## 2. AWS — `sample-agentic-value-accelerator` evaluator-optimizer template — https://github.com/aws-samples/sample-agentic-value-accelerator/blob/main/platform/control_plane/templates/evaluator-optimizer/README.md

**What it is and what it actually does.** A template inside AWS's financial-services "agentic value accelerator" (Apache-2.0, **83 stars**, 26 forks, 50 open issues, created 2026-02-06, pushed 2026-11-07). It implements the pattern twice — **Strands SDK** and **LangGraph** — plus **Terraform** for AWS Bedrock **AgentCore**. The README states the loop "generates content and an evaluator agent scores it against criteria", and that feedback is incorporated "up to a configurable max iterations". The config table gives `MAX_ITERATIONS` default **3** and `QUALITY_THRESHOLD` default **4** on a 1–5 scale ("Score (1-5) required to stop iterating"). The API takes a `goal`, a `criteria` string, `max_iterations` and `threshold`, and returns `{"content", "score", "iterations"}`. Default model: Bedrock `claude-sonnet-4-5`.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** the cleanest of the seven — a **numeric threshold** plus a **hard max_iterations**, on top of a criteria string.
- **Rubric:** caller-supplied free-text `criteria`, scored 1–5. No typed sub-criteria.
- **Rounds:** capped at 3 by default.
- **Cost:** each round is a Bedrock call; no per-round budget. Terraform/AgentCore is a paid AWS deployment.
- **Critic independence:** evaluator is a separate agent, but the default is the **same model family** (Claude on Bedrock).
- **Gaming:** the evaluator only sees content + criteria; no deliberate anti-gaming beyond the threshold.

**Six checks.** Real job: yes — the exact `threshold`/`max_iterations`/`criteria` contract the APCCS fix round could adopt. Runs free/phone/Actions: not as deployed (needs AWS/Bedrock/Terraform); the **API shape and stop rule are copyable** to any free lane. Verified: quotes above, official README, 2026-12-10. Licence: Apache-2.0. Stable: young but active, 50 open issues. Adds: a **configurable numeric quality gate with a returned score and used-iteration count** — useful for logging *why* a loop stopped.

**Verdict: TOOLBOX.** Do not deploy it; copy the **`threshold` + `max_iterations` + `criteria` return shape** into the APCCS one-fix-round job and into a UCLRCDE step-7 retry, so each run logs `score` and `iterations`. Run the model on our free/different-provider lane, not Bedrock.

---

## 3. Cloudflare — `evaluator-optimiser` demo — https://github.com/cloudflare/ai/blob/main/demos/evaluator-optimiser/README.md

**What it is and what it actually does.** An MIT demo under `cloudflare/ai` (**1,241 stars**, 402 forks, 87 open issues). It is a **Cloudflare Workflow** (`WorkflowEntrypoint`) using Workers AI. The README says it will "generate, evaluate, and enhance text based on feedback" and names "Llama models". The source is more specific and more useful than the README: `smallModel = "@cf/meta/llama-3.1-8b-instruct"` drafts the first version **and** evaluates it; `bigModel = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"` does the rewrite. Crucially it is **not a loop** — if `needsRevision` is true it rewrites **once** and returns; otherwise it returns the draft. The evaluator returns `{feedback, needsRevision}` as typed JSON; the draft and rewrite are also typed JSON. Last change to this directory: 2026-07-15.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** a boolean `needsRevision` from the evaluator, plus the implicit **one-revision** ceiling.
- **Rubric:** only whatever the free-text `evaluate` prompt asks; no numeric score.
- **Rounds:** exactly **one** rewrite.
- **Cost control:** the best idea here — **8B for draft and evaluate, 70B only for the single rewrite**.
- **Critic independence:** none; the 8B model grades its own draft.
- **Gaming:** the writer sees the feedback and revises once; same model grades, so still gameable.

**Six checks.** Real job: yes — the cheap-model/expensive-model split maps directly onto UCLRCDE step 6 (answer from quotes) where a small model can draft and self-check and a larger one is spent only on the final rewrite. Runs free/phone/Actions: needs Cloudflare Workers AI (free tier exists, but it is still a hosted dependency); the **cost split is copyable anywhere**. Verified: quotes and model IDs above, official source, 2026-12-10. Licence: MIT. Stable: repo alive, this demo touched 2026-07-15. Adds: a concrete **small-drafts / big-rewrites-once** cost pattern and a typed boolean gate.

**Verdict: TOOLBOX.** Copy the **cheap draft+eval → expensive single rewrite** split into UCLRCDE step 6 and the APCCS fix round. It actually matches our one-fix-round design more closely than the "unbounded loop" demos. Do not adopt Cloudflare Workflows as a dependency.

---

## 4. DeepSeek Harness — discussion #4388, self-optimizing-plugin — https://github.com/deepseek-ai/deepseek-harness/discussions/4388

**What it is and what it actually does.** A community post (author `simfeng`, **24 Aug 2026**, 0 replies) in the very large `deepseek-ai/deepseek-harness` repo (**293,120 stars**, 36,849 forks, MIT, pushed 2026-12-05). It is a **runnable example** on a fork branch: "a solver completes a task, a deterministic evaluator judges it", and "the only role that calls the model" rewrites the solver's source, "until the evaluator passes". The loop is `solver → run_tests → not done → optimize → re-run → … → done`. Each optimize round spawns "a fresh one-shot subagent" that returns a new function body via `outputSchema`, and a **marked-region splice** writes back "only the lines between `<SOLVE_BODY_BEGIN>` / `<SOLVE_BODY_END>`". It ships four tasks (`to-snake-case`, `numeric-function`, `positional-repeat`, `number-to-words`), a keyless smoke test with a mock LLM, and scripts to run the loop and summarise the iteration trace. The author reports that "DeepSeek V4 Flash usually converges in one optimize round" and asks for ways to force visible multi-round behaviour (partial-failure disclosure, per-round edit budgets).

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** the evaluator is **deterministic tests** (`run_tests`) — pass/fail, not an LLM opinion. That is the single most important difference from our LLM critic.
- **Rubric:** executable tests, so it is objective and repeatable.
- **Rounds:** unbounded by default; the author explicitly wants **per-round edit budgets** to make iterations visible.
- **Cost control:** only the **optimizer** calls the model; the evaluator is free (tests).
- **Critic independence:** high — the grader is code, not the writer's sibling model.
- **Gaming:** strongest of the seven. A **marked-region splice** limits the blast radius, and deterministic tests cannot be sweet-talked. The writer cannot edit the test that grades it (the optimizer only rewrites the marked body).

**Six checks.** Real job: yes, and it is the best fit to **APCCS**, whose merge path already has deterministic checks (CI, tests, the `runner/auto_merge_gate.py`). Runs free/phone/Actions: yes — it is TypeScript, keyless-smoke-tested, and the evaluator is just `run_tests`; only the optimize round needs a model on our free lane. Verified: quotes above, official discussion + linked branch, 2026-12-10. Licence: repo MIT; the example lives on a feature branch, and the author says external PRs are not accepted yet. Stable: the host repo is huge and active, but this is an **example/discussion**, not a released plugin. Adds: **deterministic evaluator + single model role + marked-region rewrite + edit budget** — four anti-gaming levers we do not use.

**Verdict: WIN.** Plug it into **APCCS** as the shape of the fix round: let the *deterministic* CI/tests be the evaluator's pass/fail, let only the fixer call the model, and rewrite only the files/lines under review; add a **per-round edit budget** and a max-rounds cap. In **UCLRCDE step 7**, pair the cross-company LLM critic with deterministic checks (quote-span present? citation resolves? word budget?) so the writer cannot satisfy the critic by writing prose the grader likes. Do not vendor the branch; copy the pattern.

---

## 5. BootcampToProd — `spring-ai-evaluator-optimizer-workflow` — https://github.com/BootcampToProd/spring-ai-evaluator-optimizer-workflow

**What it is and what it actually does.** A Spring Boot / Spring AI demo that generates a professional email through a Writer + Editor loop using **Google Gemini**. The README promises "recursive improvement loops", "safety limits and comprehensive error handling", and a strict "80-word limit for conciseness". The deeper material is a blog post and a YouTube video. The repo has **1 star, 0 forks, 0 open issues, no licence**, was created **2025-06-19** and last pushed **2025-06-22** — about 18 months dormant as of this check. It needs a `GEMINI_API_KEY`.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** an unspecified safety limit in code (not documented as a number).
- **Rubric:** an Editor persona plus a hard word budget (80 words) — a concrete, checkable constraint.
- **Rounds:** recursive/unspecified; no published cap.
- **Cost:** Gemini API only; no budget logic.
- **Critic independence:** Writer and Editor are the same Gemini model with different personas.
- **Gaming:** a hard word count is not gameable for length, but nothing stops the writer pleasing the editor.

**Six checks.** Real job: weak — it is a teaching demo for email, not a reusable component. Runs free/phone/Actions: not as shipped (Java + Gemini key). Verified: quotes above, official README, 2026-12-10. Licence: **none** — borrow the idea, not the code. Stable: **dormant** (last push 2025-06-22), 1 star, no releases. Adds: only the **hard, measurable rubric** ("80-word limit") as an example of a checkable constraint.

**Verdict: LOSER.** It is a dormant, unlicensed tutorial with no artifact we can use. Keep one line: pair a soft LLM rubric with at least one **hard, measurable constraint** (word/length/citation count) so the loop cannot pass on vibes. That idea is already implicit in our certification bars (#229), so nothing is lost.

---

## 6. lastmile-ai/mcp-agent — `evaluator_optimizer.py` — https://github.com/lastmile-ai/mcp-agent/blob/main/src/mcp_agent/workflows/evaluator_optimizer/evaluator_optimizer.py

**What it is and what it actually does.** A full Apache-2.0 implementation of the pattern inside `mcp-agent` (**8,603 stars**, 908 forks, 215 open issues). The class docstring says it is where "one LLM generates responses while another provides evaluation and feedback". The evaluator returns a **typed `EvaluationResult`** with `rating` (`POOR/FAIR/GOOD/EXCELLENT`), `feedback`, `needs_improvement`, and `focus_areas`. It stops when `rating >= min_rating` (default **GOOD**) or `needs_improvement` is false, and is hard-capped by `max_refinements` (default **3**). Two details matter: it logs every attempt in `refinement_history`, and it **tracks the best response by enum ordering and returns `best_response`**, not the last one. It also wraps the workflow in a `@track_tokens` decorator and OpenTelemetry spans, and can wrap another workflow (Orchestrator/Router/Parallel) rather than just an agent.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** threshold on a **typed 4-level rating** plus `needs_improvement`, plus a hard `max_refinements`.
- **Rubric:** typed schema the evaluator must fill (rating, feedback, focus areas).
- **Rounds:** capped (default 3).
- **Cost control:** token tracking per agent; no hard dollar budget.
- **Critic independence:** configurable — the evaluator can be a separate `Agent`/`AugmentedLLM`, so a different provider is possible (it is not forced).
- **Gaming:** **keep-the-best-response** means a bad revision cannot undo a good earlier draft; `focus_areas` gives the next round a target. But a same-model evaluator is still gameable; it relies on us choosing a different critic model.

**Six checks.** Real job: yes — it is the most complete code we can copy for **APCCS** and **UCLRCDE step 7**. Runs free/phone/Actions: pure Python, so it runs anywhere; only the models cost. Verified: quotes and defaults above, official source, 2026-12-10. Licence: Apache-2.0. Stable: high stars but **last commit 2026-01-25 and latest release v0.0.21 from 2025-05-09** — maintained only lightly; pin a commit if vendored. Adds: **typed rating enum, keep-best-response, per-attempt history, token tracking, and wrap-another-workflow** — real improvements over a one-shot re-review.

**Verdict: WIN.** Copy the class's shape into the **APCCS** review→fix loop: typed `EvaluationResult {rating, feedback, needs_improvement, focus_areas}`, `min_rating`, `max_refinements`, and **return the best draft, not the last**. In **UCLRCDE step 7**, wrap the cross-company critic as this evaluator and keep the best-graded answer. Point the evaluator at a **different provider** and leave `max_refinements` at 1–3 to match our cost rules. Do not add `mcp-agent` as a runtime unless MCP is actually wanted.

---

## 7. Azure Logic Apps Labs — "Implement the evaluator-optimizer pattern" — https://azure.github.io/logicapps-labs/docs/logicapps-ai-course/build_multi_agent_systems/evaluator-optimizer/

**What it is and what it actually does.** A course page in Microsoft's Logic Apps Labs (© Microsoft 2026, no code licence shown). It teaches the pattern with two Logic Apps agents: a conversational **Writer Agent** that pulls from Azure Data Explorer via KQL, and an autonomous **Supervisor Agent** that "provide[s] feedback to the Writer Agent for revisions as needed" and repeats "until the report is polished". The content is step-by-step portal clicks (create agents, add actions, test with a payload), not a library. It ends with three generic best practices: "Keep feedback actionable", "Define quality gates", and "Design for convergence" — i.e. "Detect when further improvement is minimal".

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** none concrete in the page — it says "continue until a quality threshold or stopping condition is met" but does not implement a number or cap.
- **Rubric:** the Supervisor's system prompt (tone, flow, concise) — free text.
- **Rounds:** unbounded in the description.
- **Cost:** Azure subscription + Logic Apps + Azure Data Explorer; paid, no budget logic.
- **Critic independence:** a separate agent, but same platform/model family.
- **Gaming:** nothing specific; the writer sees feedback and revises.

**Six checks.** Real job: weak — it teaches a pattern we already run, on a platform we do not use. Runs free/phone/Actions: no (Azure only). Verified: quotes above, official page, 2026-12-10. Licence: docs page, no code licence. Stable: current docs, but it is a course module. Adds: one line — **explicit convergence detection** (stop when further improvement is minimal), which our hard cap approximates but does not measure.

**Verdict: LOSER.** No runnable artifact, no licence, Azure-specific, and the pattern we already have. Keep the **"stop when improvement is minimal"** idea as an optional extra guard on the APCCS fix round (e.g. do not spend a second round if the critic's rating did not move), but note our one-round cap already bounds the cost.

---

## What this group changes for the projects

- **APCCS:** adopt **mcp-agent's shape** (typed rating, keep-best, hard `max_refinements`) and the **DeepSeek deterministic-evaluator + marked-region + edit-budget** discipline. The upgrade is anti-gaming: the grader of record is CI/tests, the model only fixes the marked region, and the loop returns the best draft. Add the AWS `score`/`iterations` fields to the log so every fix round says why it stopped.
- **UCLRCDE:** in **step 7**, keep the cross-company critic but back it with deterministic checks (quote span present, citation resolves, word budget) and keep the **best** answer. Use the **Cloudflare small-draft / big-rewrite** split in **step 6** to cut cost. These do not change the #229 certification bars; they add the iteration mechanics around them.
- **Costs / #223:** none of these lowers the modelled bill until measured. The copyable savings are (a) one model role calls per round, (b) an 8B draft/eval with a 70B-only final rewrite, and (c) a hard round cap.
- **No new dependency:** none is installed. Four ideas are copied; nothing replaces OpenCode, the phone runner, or the different-company critic.

## Verification note

Every quote above is from the official page, notebook, source file or discussion linked beside it, checked on **2026-12-10**. Repo stars, forks, open issues, licence and last-push dates come from the GitHub REST API on the same date (the per-file last-commit date is used where the repo is broadly active). No source was run, no account created and no paid key used. A separate bot run will reopen every source; where a page has changed, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. The draft pull request is opened for you; review it and merge only if you agree. A separate bot run will re-open the sources and check every claim.
