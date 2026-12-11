# TOOLS G10b — Evaluator-optimizer pattern, part b (5 links): does it help UCLRCDE / APCCS?

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11**. This is **group G10, part b** of the 14 evaluator-optimizer links Micah sent on 9 Dec. It covers the five remaining links. The two topic pages (evaluator-optimiser, agentic-patterns) are directories and belong to inventory #278. Every claim below comes from the README, source file or page named in the section, opened on **2026-12-11**. **Nothing was run:** no loop was built, no model was called, no account was created and no paid key was used. Free lanes only. Each quoted snippet is under 15 words.

The judge is what **UCLRCDE** and **APCCS** already do:
- **UCLRCDE:** steps 1–7 (understand → searches → A2AJ search → keep/drop → quotes → answer → cross-company critic), tier certification (#192 / PR #229) and costs (`CASELAW_COST_2026-12.md`, PR #223).
- **APCCS:** second-bot review → **one fix round** → re-review → auto-merge (`phone/phone_runner.py`, #228/#265/#273), tier switching (#227) and the planned cost-capped child panel.

**One-line answer.** **Three wins, one toolbox, one loser.** The keepers are Future AGI's **held-out "Epoch" gate** (a fix that breaks a passing case is rejected, and the winner is proved on cases it never saw), the Apache-2.0 **`agent-opt` offline prompt optimizer** (six real algorithms, any model, any metric), and the MIT **`agentic-handbook`** runnable example (rubric gate **0.85**, cap **4**, a score-climb ledger and a keyless mock provider) plus its judge-bias and hard-budget-cap chapters. The awesome-copilot `agentic-eval` skill is a useful starter but adds no anti-gaming over G9a. The Anshu LangGraph repo is a 0-star, unlicensed joke-loop tutorial that duplicates the Anthropic notebook.

## Summary table

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| [futureagi.com](https://futureagi.com/) | Hosted + self-hostable platform: trace → evaluate → simulate → optimize → guard; Apache-2.0 core, `ee/` enterprise, free cloud tier | **WIN** | UCLRCDE #229: copy the **held-out regression gate**; APCCS: a fix must not break a passing case, and use the budget controls for the child panel |
| [future-agi/agent-opt](https://github.com/future-agi/agent-opt) | Apache-2.0 Python SDK, **six prompt-optimization algorithms**, LiteLLM for any model, any metric; **archived 2026-09-29** | **WIN** | UCLRCDE step 6/7 and APCCS review-prompt tuning, scored against the #229 fixtures; pin or fork because it is archived |
| [awesome-copilot — agentic-eval](https://awesome-copilot.github.com/skill/agentic-eval/) | MIT GitHub Copilot skill (6 KB): reflection, evaluator-optimizer, test-driven reflection; rubric and convergence checklist | **TOOLBOX** | Install as an **APCCS** builder skill; copy the iteration cap / convergence / log-history checklist into step 7 and #229 |
| [Anshu-17/…-with-LangGraph](https://github.com/Anshu-17/Agentic-AI-Design-Patters-and-Workflows-with-LangGraph) | 0-star, unlicensed tutorial; `Evaluator_Optimizer.py` is a Gemini joke writer/grader in a LangGraph loop | **LOSER** | Only the typed `Feedback` schema plus an explicit conditional edge is worth noting; G9a already has better |
| [robinjose911/agentic-handbook](https://github.com/robinjose911/agentic-handbook) | MIT, 19-chapter playbook, 16 templates, **5 runnable offline examples**; evaluator-optimizer with a 0.85 rubric gate and a 4-round cap | **WIN** | UCLRCDE #229 and step 7: rubric gate, score-climb ledger, mock fixtures, judge-bias defenses; APCCS: pre-execution budget cap and the L0–L4 autonomy ladder (#227) |

**Competes or complements.** Future AGI and `agent-opt` are the **platform and the SDK from the same vendor**: the platform runs the loop, `agent-opt` is the `optimize` step, and the same six algorithms appear in both. They **complement** #229 and PR #223 (held-out gate, prompt tuning, spend caps) and the planned child panel (#227); they **compete with** our own certification harness only if adopted wholesale. The handbook **complements** #229 and the cost file with a concrete, keyless reference implementation. The awesome-copilot skill **duplicates** the loop already covered in G9a but is a ready-to-install skill. The Anshu repo **duplicates** the Anthropic notebook from G9a with less licence and less quality. None replaces the cross-company critic in step 7 or the different-provider second bot in APCCS. Searched `research/tools/`: no prior entry for any of these five; G9a covered the other seven links.

---

## 1. Future AGI — https://futureagi.com/

**What it is and what it actually does.** A hosted and self-hostable platform for the whole agent-improvement loop. The homepage's own stages are **Simulations → Agents → Evaluate → Optimize → Monitor**, and the README calls it "**the infrastructure for self-improving AI agents**". The loop is: trace every run; **Evaluate** scores each run and says why it passed or failed; **Simulate** replays failures with simulated users; **Improve** searches for a fix; **Protect** ships it behind a gateway and guardrails. The core is Apache-2.0 and self-hostable with Docker Compose ("2 vCPUs and 4 GB"), while `ee/` directories are under a separate enterprise licence. The repo has **2,351 stars**, 749 forks, 2,013 open issues, was created 2026-04-23 and was pushed 2026-12-11.

The evaluator side is concrete: the homepage shows **Factuality**, **Relevance**, **Safety**, **Completeness** and an **Overall** score per run; the pricing page lists heuristic evals, code evals, LLM-as-judge and "**7 agentic eval agents (error localizer, RAG, tool, prompt)**". The optimize side is the interesting part:

- **Epoch** "**tries fixes as full runs and keeps the winner**"; "**a fix that breaks a passing case is rejected**"; and "**it proves the result on cases it never saw while searching**". The README's alt text names the "**held-back pass rate**".
- **Prompt optimization** improves a prompt on a dataset with "**GEPA, ProTeGi, PromptWizard, Bayesian search, meta-prompting or random search**", comparing every trial with a diff.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** Epoch is a **held-out gate plus reject-on-regression**, not a single LLM verdict. Prompt optimization stops on a metric over a dataset, with trial comparison.
- **Rubric:** a large metric library (the sibling SDK lists 50+), LLM-as-judge (managed **Turing** models or BYOK), code evals and seven agentic eval agents. The dimensions are named, so a run says *why* it failed.
- **Rounds:** Epoch searches candidate versions and keeps the winner; it is not an unbounded writer-revise loop. Prompt optimization runs a fixed number of trials/epochs.
- **Cost:** the free tier is genuinely free and needs no card: "**No credit card required**", 50 GB tracing, 2K AI credits/month, 100K gateway requests/month, and "**Most teams pay nothing.**" There are "**hard spending caps that pause ingestion**", plus caching, routing and per-key budgets. Epoch itself "**need an Enterprise license key**" on a self-hosted install (README).
- **Critic independence:** BYOK lets the judge be a different provider; the platform does not force a different company, so we would point it at ours. The seven agentic eval agents are separate evaluators.
- **Gaming:** the strongest of the five. The evaluator sees **held-back cases**, a fix that breaks a passing case is rejected, and the winning diff is reviewed before shipping. The writer cannot simply please the grader because the grader tests cases it did not train on.

**Six checks.** Real job: yes — **#229** is exactly a held-out, regression-gated certification harness, and the APCCS one-fix-round could adopt "reject if it breaks a passing case". Runs free/phone/Actions: the **idea** runs anywhere; the platform is not a phone app (2 vCPU / 4 GB self-host, or the free cloud tier). The no-sign-up rule means self-host the Apache-2.0 core or copy the rule; Epoch on self-host is enterprise-gated. Licence: Apache-2.0 core, `ee/` enterprise — borrow the idea freely. Stable: very active, though 2,013 open issues is busy. Adds: **held-out regression gating, prompt optimization, spend caps and a named eval rubric** — none of which we have as a coupled loop.

**Verdict: WIN.** Plug the **Epoch rule** into **UCLRCDE #229**: every candidate answer or prompt change must be proved on a **held-out** slice, and a change that lowers a previously passing tier is rejected. Plug the same rule into the **APCCS fix round**: after the one fix, re-run the passing cases, not just the failing one. Use the platform's free/self-host eval and budget controls only if #229 needs a UI; otherwise copy the rule and use `agent-opt` (next link) for the free code path. Do not migrate the pipeline to a hosted product.

---

## 2. future-agi/agent-opt — https://github.com/future-agi/agent-opt

**What it is and what it actually does.** An Apache-2.0 Python library for **offline prompt optimization**. The README's headline is "**Close the loop: six prompt-optimization algorithms, any LLM, any metric.**" It is not a runtime writer/critic loop; it takes a dataset, a metric and one or more seed prompts, and "**returns a prompt that beats the one you wrote**". It has **73 stars**, 9 forks, 0 open issues, was created 2025-09-23, last committed 2026-04-27, and the repository banner says it "**was archived by the owner on Sep 29, 2026**".

The six algorithms are real, not labels: "**Random Search, Bayesian (Optuna), ProTeGi (textual gradients), Meta-Prompt, PromptWizard (mutate-critique-refine), and GEPA (evolutionary Pareto)**". The model layer is "**LiteLLM under the hood**", so OpenAI, Anthropic, Gemini, Groq, local models and self-hosted providers "**all just work**". Scoring is "**BLEU, ROUGE, embedding similarity, LLM-as-judge**", 50+ `ai-evaluation` metrics, or a custom metric. Each optimizer takes knobs such as `n_trials`, `num_rounds`, `mutate_rounds`, `refine_iterations`, `beam_size`, and ships "**Early-stopping config**". The roadmap lists "**Cost-aware optimization budgets**" as *coming up*, not shipped.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** a score target plus the algorithm's trial/round budget; early stopping is shipped. There is no runtime PASS/FAIL gate — this is offline tuning.
- **Rubric:** a `BaseMetric` or LLM-as-judge with a `grading_criteria` string; the caller owns the metric, so a hard rubric can be code (exact match, BLEU) or a judge.
- **Rounds:** algorithm-specific: `n_trials` for Bayesian/random, `num_rounds` for Meta-Prompt, `mutate_rounds` + `refine_iterations` for PromptWizard, `beam_size` for ProTeGi.
- **Cost:** teacher and inference calls per trial; no hard dollar cap in the shipped code, and cost-aware budgets are still on the roadmap. Early stopping is the current cost lever.
- **Critic independence:** the judge model is configurable, so a different provider is possible; the *prompt writer* is a teacher model and the *graded object* is the prompt, not the final answer.
- **Gaming:** optimizing on a fixed dataset can overfit; the defence is a held-out split, which ties directly to #229. The metric is explicit, so "vibes" cannot pass.

**Six checks.** Real job: yes — it gives us a repeatable way to tune the **step 6 answer prompt** and the **step 7 critic prompt** against our own certification fixtures, instead of hand-editing. Runs free/phone/Actions: pure Python, pip-installable, and LiteLLM can point at a free or local model; no account. Verified: quotes above, official README, 2026-12-11. Licence: Apache-2.0. Stable: **archived/frozen** (last commit 2026-04-27), so pin a commit or fork; it is not alpha, it is done. Adds: **systematic offline prompt optimization with a typed metric and a real algorithm choice** — we do not have this; we only have a runtime fix round.

**Verdict: WIN.** Use it as a **one-off tuning tool**, not a runtime dependency. Plug it into **UCLRCDE step 6/7**: take the #229 seed fixtures, define the metric as the certification bar (groundedness, quote-span present, citation resolves), give it the current step-6 and step-7 prompts, and let **ProTeGi** or **PromptWizard** propose a better prompt. Use **LiteLLM** against our free/local lane (Gemini free, DeepSeek free, or a local Qwen). The same run tunes the **APCCS** review/fix prompt against the review rubric. Keep a holdout so the winning prompt is not just fitted to the tuning set. Because the repo is archived, fork or pin it; do not expect updates.

---

## 3. awesome-copilot — `agentic-eval` skill — https://awesome-copilot.github.com/skill/agentic-eval/

**What it is and what it actually does.** A **GitHub Copilot skill** in the very large `github/awesome-copilot` collection (**42,019 stars**, 5,535 forks, 101 open issues, MIT, pushed 2026-12-11). It is a single **6 KB `SKILL.md`**, last changed **2026-01-19**, installable with "**gh skills install github/awesome-copilot agentic-eval**". It describes itself as "**Patterns and techniques for evaluating and improving AI agent outputs**" and gives three code patterns: **Basic Reflection** (same model critiques itself), **Evaluator-Optimizer** (separate generate/evaluate/optimize methods with `score_threshold=0.8` and `max_iterations=3`), and **Code-Specific Reflection** (generate pytest tests, run them, fix). It then lists three evaluation strategies — outcome-based, LLM-as-judge, and weighted rubric — and a setup/implementation/safety checklist.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** a score threshold (`overall_score >= 0.8`) or all-PASS; the best-practice table adds "**Set max iterations (3-5) to prevent infinite loops**" and "**Stop if output score isn't improving between iterations**".
- **Rubric:** a weighted JSON rubric, e.g. accuracy 0.4, clarity 0.3, completeness 0.3; the model returns a score per dimension.
- **Rounds:** default 3, recommended 3–5.
- **Cost:** no budget logic; every round is another LLM call.
- **Critic independence:** weak — Pattern 1 is explicitly self-critique, and the examples use the same `llm` for writer and critic. Nothing forces a different provider.
- **Gaming:** structured JSON and a convergence check help, but there is no held-out set, no deterministic check and no different-company critic, so a writer can still learn to please the grader.

**Six checks.** Real job: yes as a starter skill — it names the same loop we run and gives a checklist; it does not replace the **deterministic CI** that grades APCCS merges. Runs free/phone/Actions: yes, it is just a Markdown skill; the code samples need an LLM, but the checklist does not. Verified: quotes above, official skill page and raw `SKILL.md`, 2026-12-11. Licence: MIT (repo). Stable: active repo; the skill itself is unchanged since 2026-01-19. Adds: a **ready-to-install skill file** and a compact **convergence/logging checklist**; it adds no new anti-gaming mechanism beyond G9a.

**Verdict: TOOLBOX.** Install it into the **APCCS builder skill pack** (the `AGENTS.md`/Superpowers layer from G8) as a starter, and copy its **iteration cap 3–5, convergence check and log-history checklist** into the **UCLRCDE step 7** prompt and #229. Do **not** use its same-model reflection as the grader of record: keep the different-company critic and the deterministic checks. It duplicates G9a's Anthropic/mcp-agent material, so it is a convenience, not a new capability.

---

## 4. Anshu-17 — `Agentic-AI-Design-Patters-and-Workflows-with-LangGraph` — https://github.com/Anshu-17/Agentic-AI-Design-Patters-and-Workflows-with-LangGraph

**What it is and what it actually does.** A personal tutorial repo that re-implements the LangChain/Anthropic "building effective agents" patterns in LangGraph. It has **0 stars, 0 forks, 0 open issues, no licence**, 9 commits, created 2026-02-15 and last pushed 2026-02-23. `Evaluator_Optimizer.py` is a **joke generator**: a Gemini `gemini-2.5-flash-lite` call writes a joke, a Pydantic `Feedback` model grades it `"funny"` or `"not funny"` with a `feedback` string, and a LangGraph conditional edge sends a "not funny" joke back to the generator. The evaluator is the same model as the writer; the loop has **no iteration cap**.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** the literal grade `"funny"`; no numeric threshold and no max rounds.
- **Rubric:** a two-value label plus free-text feedback — a toy rubric.
- **Rounds:** unbounded in the graph (the conditional edge can loop forever).
- **Cost:** one Gemini key; no budget.
- **Critic independence:** none — one model writes and grades.
- **Gaming:** easy; the writer sees the feedback and the grader is its sibling.

**Six checks.** Real job: no — nothing in UCLRCDE or APCCS needs a joke loop. Runs free/phone/Actions: the idea is portable, but the code needs a Google key and is a tutorial. Verified: source above, official repo, 2026-12-11. Licence: **none** — borrow the idea, not the code. Stable: tiny and stale (last push 2026-02-23). Adds: only the **typed `Feedback` schema plus an explicit graph edge**, which the Anthropic notebook (G9a #1) and mcp-agent (G9a #6) already cover better.

**Verdict: LOSER.** It is an unlicensed, 0-star tutorial with no cap and no independent critic, and it duplicates G9a. Keep one line: a **typed `Feedback` schema and an explicit conditional edge** make the loop inspectable in LangGraph — but we already have typed `EvaluationResult` in mcp-agent, so there is nothing to adopt. Do not copy the code (no licence).

---

## 5. robinjose911 — `agentic-handbook` — https://github.com/robinjose911/agentic-handbook

**What it is and what it actually does.** An MIT-licensed, vendor-neutral playbook: "**The CPTO's playbook for agentic AI**", with 19 chapters, 16 templates, 15 Mermaid diagrams and "**five runnable reference examples**". It uses a seven-surface mnemonic (**AGENTIC**: Autonomy, Goals, Evaluation, Networks, Trust, Identity, Cost) and a five-rung autonomy ladder (L0 suggest-only → L4 self-directed) mapped to EU AI Act risk classes. The repo is small — **1 star, 1 fork, 0 open issues**, 8 commits, created 2026-06-24, last pushed 2026-07-08 — but the examples actually run **offline against a mock provider** with "**no API key, no network**".

The evaluator-optimizer example is directly on-theme. It is a **bounded workflow**, not an open agent: generate → critique against a rubric → revise, "**looping until a rubric gate is met**". The evaluator "**scores the draft 0–1 against a rubric**" and returns a one-line critique; the loop is "**capped at 4 iterations**". The receipt records a "**rubric score climbs 0.55 -> 0.72 -> 0.88**" and crosses the "**gate of 0.85 on the third pass**". It commits `trace.jsonl`, `eval-report.json` and a machine-checked `receipt.json`, and the tests assert the gate actually stops the loop and the score is monotonically non-decreasing. "**The score-climb ledger is the point**."

Two chapters matter as much as the example:
- **Chapter 13, Evaluations:** LLM-as-judge has "**length bias**", "**position bias**" and "**sycophancy**"; the defences are to "**pair the judge with code-based assertions**", calibrate against humans, and "**use multiple independent judges for high-stakes verdicts**".
- **Chapter 15, Cost stack:** a "**hard USD/token/step limit enforced before each step**", and "**treat a cost-cap breach as an incident, not a line item**"; prompt caching, semantic caching and routing are the three saving layers.

**Stop rules / rubrics / rounds / cost / independence / gaming.**
- **Stop rule:** a **rubric score >= gate (0.85)** plus a **hard 4-iteration cap**; the tests also require the score to be non-decreasing, a convergence guard.
- **Rubric:** a structured 0–1 score with a one-line critique; the template (`eval-plan-template`) extends this to a golden set and a pass gate.
- **Rounds:** bounded at 4 in the example.
- **Cost:** the example is offline and free (mock provider); the cost chapter supplies the **pre-execution hard cap** and the caching/routing stack.
- **Critic independence:** generate and evaluate are separate calls; the example can use any model, but it does not force a different provider. The *design* supports a different judge; we must enforce it.
- **Gaming:** the **score-climb ledger + rubric gate + tests** make a fake improvement visible; chapter 13's judge-bias list and code assertions are the anti-gaming rules. It does not itself use a held-out set, so pair it with Future AGI's rule.

**Six checks.** Real job: yes — it gives a concrete, keyless **#229**-style harness and a **step 7** rubric design. Runs free/phone/Actions: yes; the examples are deterministic and offline, so they run in CI with no key. Verified: quotes above, official README, chapter 03, chapter 13, chapter 15 and the example README, 2026-12-11. Licence: MIT — copy it and keep the notice. Stable: **tiny and young** (1 star, last push 2026-07-08); treat the prose as a template, verify volatile figures (it labels them "as of June 2026"). Adds: **a rubric gate with a hard cap, a score-climb ledger, deterministic mock fixtures, judge-bias defenses and a hard budget cap** — a compact version of the pieces #229 and the APCCS child panel still need.

**Verdict: WIN.** Plug the **rubric gate + score-climb ledger + mock fixtures** into **UCLRCDE #229**: each certification run should record the per-iteration score, stop only at the bar or the cap, and assert the score actually improved. Add the chapter-13 defences to **step 7**: code assertions plus multiple independent judges for high-stakes answers, and keep the cross-company critic. For **APCCS**, copy the **pre-execution hard budget cap** ("cost-cap breach = incident") into the child panel and the one-fix-round, and use the **L0–L4 autonomy ladder** to label #227's tier switching. Because the repo is tiny, copy the pattern into our suite; do not depend on it as a maintained package.

---

## What this group changes for the projects

- **APCCS:** adopt the **held-out "no regression" rule** from Future AGI — after the one fix, re-run the previously passing cases and reject a fix that breaks one. Use the handbook's **pre-execution budget cap** and "cost breach = incident" for the child panel, and its **L0–L4 ladder** to label tier switching (#227). Install the **agentic-eval** skill as a starter, but keep the different-company critic and deterministic CI as the grader of record.
- **UCLRCDE:** #229 gains a **held-out gate, a score-climb ledger, keyless mock fixtures and judge-bias defences** (length/position/sycophancy; code assertions; multiple judges). Step 7 keeps the cross-company critic but backs it with code checks and a held-out slice. Use **`agent-opt`** to tune the step-6/7 prompts against the #229 fixtures, with a holdout.
- **Costs / #223:** the copyable savings are the handbook's prompt-cache → semantic-cache → routing order and its **hard per-step cap**, plus Future AGI's **spend budgets**. None of this is a measured bill reduction until we run it; `agent-opt`'s cost-aware budgets are still roadmap, not shipped.
- **No new dependency:** `agent-opt` is pinned/forked, not a runtime install; no platform migration, no sign-up and no paid key. The skill is a Markdown file; the handbook is copied, not vendored.

## Verification note

Every quote above is from the official page, README, chapter, source file or example linked beside it, checked on **2026-12-11**. Stars, forks, open issues, licence, archive status and last-push dates come from the GitHub REST API on the same date. The awesome-copilot skill's last-updated date is the file's commit date (2026-01-19) shown on the skill page. No source was run, no account created and no paid key used. A separate bot run will reopen every source; where a page has changed, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. The draft pull request is opened for you; review it and merge only if you agree. A separate bot run will re-open the sources and check every claim.
