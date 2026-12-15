# SOLUTIONS R28 — Did this change improve the product?

FOR: Micah · FROM: Codex · DATE checked: **2026-12-15** · ABOUT: evidence for UCLRCDE and APCCS. Research only. **All picks UNTESTED.**

**One-line answer.** Score the same unseen questions three ways. Candidate minus parent measures the change. Candidate minus a bare chat session measures the product claim. A fourth run with one component bypassed can explain a gain **only after** a test switch exists. Keep the two comparisons separate even when both favour the engine.

**Inputs and limits.** [R0](R0_inputs_2026-12.md), [R10](SOLUTIONS_R10_2026-12.md), [accuracy review](../RESEARCH_2026-12-02_accuracy-quality.md), G9/G10 and both supplied inventories. Neither named Python file is in this checkout. Current metrics and the signature below come from the brief. Verify the callers before implementation. HV references are cross-checks against available summaries and the brief. A complete HV01–HV96 catalogue was unavailable, so each proposed addition is a specific delta to verify before building.

## 1. The correlated picture (macro → micro)

|Owner question|Comparison|Evidence to retain|
|---|---|---|
|Does the engine help?|Same model with and without the whole system|Absolute scores, paired difference and uncertainty by task|
|Did this patch help?|Parent and candidate using the same frozen inputs|New wins, new losses, unchanged passes and unchanged misses|
|Why?|One controlled bypass at a time, once wired|Proof the intended branch ran and all other settings matched|
|Will it last?|Frozen routes over time and across context sizes|Daily exceptions and certified operating range|
|Was it worth it?|Total work per successful task at equal quality|Retries, latency, token distribution and failures|

Before running, declare one primary metric, minimum useful improvement, protected slices, sample size and stopping point. For example, require a gain above two percentage points in joint label-and-source accuracy. Count missing answers as failures. Pair by fixture ID, average repeats within each independent scenario and resample whole scenario families together for a 95% interval. Call improvement only when its lower end clears the target and guards pass. A wide interval means **inconclusive**. A hard safety breach blocks regardless of average. Show counts alongside percentages. Ten new wins and eight losses on 100 questions yield +2 points, with eight regressions to inspect.

## 2. Requirement-by-requirement picks

Letters refer to the shared source and maintenance register below. Each group selects one free design. Proposed thresholds are starting choices, never measured results.

### 1 · Gold-set scoring — A, copy the task contract

[Harness tasks](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/task_guide.md) separate dataset splits, answer extraction, metrics and task version. Give each synthetic UCLRCDE row an immutable ID, family, question, as-of date, acceptable label and permitted supporting source spans, including explicit insufficient-evidence cases. Score label, source and both on the same row. Report plain-code coverage and accuracy within that subset separately. For APCCS script overwrites, distractors and cross-case traps with expected current answers.

Split by family before tuning. Keep a small visible smoke set, development cases and a sealed release set outside public CI. Two reviewers resolve ambiguous keys. Hash the fixture, source snapshot and scorer separately. On source changes quarantine affected rows with a reason, retain the old snapshot and replay both builds on both editions. Review coverage monthly, replace exposed holdouts and report removed counts. This separates changed truth from changed performance beyond HV43/HV89.

### 2 · Switching a feature off — B, copy a local test option

**No on/off experiment exists today.** The brief identifies no switch reader. `ai_used` records an outcome. A dictionary alone changes nothing. [argparse](https://docs.python.org/3/library/argparse.html) supports explicit local options and defaults. Start with one offline runner option, no service, remote lookup or production configuration. Proposed pseudocode inside a test-only wrapper around the existing seam follows.

```python
# Proposed run_gold_set(db_path, gold, settings) boundary
engine_settings = dict(settings)
mode = engine_settings.pop("_bench_retrieval", "normal")
if mode not in ("normal", "shadow", "bypass"):
    raise ValueError("unknown benchmark mode")
# Resolve once before the loop, in the isolated benchmark process only.
retrieve = choose_test_adapter(mode)
# Pass only engine_settings and the bound adapter to the fixture runner.
```

The adapter and injection point still need building. Normal calls the existing retriever. Shadow runs the alternative on an isolated copy and discards its output. Bypass supplies an empty result **only in the sandbox**, allowing a different experimental answer. Shadow measures disagreement and time, never downstream accuracy impact. Production must reject reserved keys at ingress and never import the selector. No user text, model output or database value selects a mode. Use disposable databases, separate caches and unchanged source validation, access controls and abstention rules.

Cost per seam is one binding, a substitute, a branch counter and tests for default parity, invalid input, production rejection and isolation. Shadow adds one retrieval per question. Hardwired calls require extraction first. After wiring, compare retrieval against empty retrieval. Compression needs its own identity adapter. AI-free operation requires a defined deterministic fallback. Neither bypass creates bare chat. This adds causal isolation to HV82 replay.

### 3 · Regression over time — B, keep a paired ledger

Use [SQLite transactions](https://docs.python.org/3/library/sqlite3.html) on the phone. Store run ID, parent and candidate revisions, all three hashes, model revision, route, prompt and settings hashes, seed, date, arm, synthetic row ID, component scores and resource counts. Enforce unique run/arm/item/repeat keys. Commit complete runs atomically. Persist sanitized aggregates between ephemeral jobs and retain a fixed release reference alongside the moving parent. Plot both deltas to expose slow erosion beyond HV35/HV81.

A proposed build check exits nonzero on missing rows, mismatched manifests, any case leak, any lost mandatory pass or joint accuracy below a reviewed fixed floor (example 90%). Freeze floors outside candidate control. Show stale answers and recall separately with their own approved ceilings and floors. Replay a suspected stochastic loss on a prespecified confirmation set. Keep the result pending meanwhile. Never silently refresh the reference.

### 4 · Transcript judges — C, toolbox for ambiguous answers

[Ragas general-purpose metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/general_purpose/) support described rubric levels and multi-turn samples. Feed a permitted local instruction model a blinded transcript, reference and rubric. Map levels 1–2 to fail (wrong or unsupported), 3 to partial (correct but missing a required detail), 4–5 to pass (complete and supported). Require a quoted turn as evidence and verify it exists. Invalid output goes to review. An exact source failure always stands.

[Gavel-1 is N15](R0_inputs_2026-12.md). The addition is measuring the judge itself. [Research on reliability and validity](https://arxiv.org/abs/2606.19544) cautions against treating repeatability as correctness. Compare with two independently assigned, adjudicated human labels on unseen balanced examples. Publish a three-way confusion matrix, weighted kappa, false passes among human failures and intervals. Repeat with reversed presentation, verbose wrong answers and embedded instructions. Recalibrate each model or rubric revision. Keep advisory until the Owner accepts the observed error bounds. Never use the generator's own score as release proof.

### 5 · Canaries and drift — D, copy the exact paired test (N13, D5)

Draw a seeded, stratified sample of unseen synthetic probes per route, randomize order and values, and derive keys in plain code. Keep stable anchors plus rotating families. Compare each with its saved healthy answer score on identical inputs. Track timeouts separately and in end-to-end failure. Run a fixed local control to distinguish a broken scorer from route drift.

For independent matched questions count losses L and wins W. Under symmetric discordance use [binomtest](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html) with L successes in L+W trials, probability 0.5, one-sided greater. No discordance gives no signal. Eight losses and zero wins give 1/256 before adjustment. Use one draw per independent family. Predeclare a monthly budget, e.g. divide 0.05 by planned route-day checks. Require both adjusted significance and a material drop (example three points), then confirm on fresh probes before recertifying or suspending a route. Sparse evidence warrants more probes. Any leak triggers immediate review. This adds a false-alarm budget to R10.

### 6 · Tier accuracy curves — A, copy the task matrix (D1–D3)

For each model revision, quantization and route, build matched tasks at 1k, 2k, 4k and 8k input tokens up to the supported limit with output room reserved. Move the same decisive fact between start, middle and end. Vary distractors independently. Log actual tokenized lengths and truncation. Score joint correctness and worst position per tier. Show unsupported cells explicitly. Select the cheapest qualifying length on development data and lock the best reference per task across eligible models and lengths.

Interpret 5% as **relative**. A 92% best gives an 87.4% floor. On fresh held-out families require the paired lower confidence bound for candidate accuracy minus 0.95 times locked reference accuracy to reach zero in every required position, with simultaneous bounds across tested cells. Also enforce absolute safety floors. Report the fraction passing all k repeats (pass^k). Certify only tested lengths. A weak best cannot grant safety. This converts a length test into a deployment limit.

### 7 · Cost and tokens — E, copy request accounting (P9, N14)

Use [llama.cpp server usage and timings](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) or equivalent local counters. Sum prompt and generated tokens over every engine call including failed attempts, retries, summaries and verification. Record cached input separately without double counting. Separate evaluator overhead. Report mean per assigned task, p95 latency and total tokens divided by successful tasks (undefined if none). Compare like tokenizers and cold/warm caches separately. Missing usage is unknown. Free tokens still consume time and memory.

Beyond HV44/HV32, require the paired upper bound on token change below zero and a quality non-inferiority gate. For a literal no-loss claim require a lower bound of at least zero on quality change, plus no new leaks or stale answers. A pre-agreed tolerance only supports a bounded-loss claim. Never infer savings from prompt length alone.

### 8 · Baseline capture — E, run a fresh chat for each scenario

Use the same local [chat completion endpoint](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), weights, chat template, neutral system instruction, user request, allowed starting material, sampling settings and final answer limit. Bare gets no engine prompt, tools, memory service, retrieval, evaluator feedback or retry. For APCCS replay the same visible conversation in order, resetting between scenarios. For UCLRCDE give both the same user-supplied documents. Never reveal the key. Use a common external scorer with blinded arm names.

Randomize arm order, reset caches, record seeds and repeat counts, and save synthetic outputs privately for rescoring. If the engine alone accesses an index, label that comparison whole-product benefit. Add a separate equal-evidence chat arm with the exact retrieved passages to isolate reasoning. Report context overflow and refusals. If model parity is impossible, report a system comparison and withhold model-specific attribution. This supplies the missing counterfactual for HV43 and HV82.

## 3. How this sits on what already exists

[G9](../tools/TOOLS_G9_2026-12-09_evaluator-optimizer-a.md) keeps the best draft under bounded revision. [G10](../tools/TOOLS_G10_2026-12-09_evaluator-optimizer-b.md) protects held-out cases. Freeze the optimizer before measuring and charge all its calls. Langfuse, Phoenix, DeepEval, Inspect AI, Promptfoo, DSPy, XSTest, Reclaim Eval, Compaction Integrity, RULER, HV43 golden evals and HV82 failure-to-fix replay are **covered already**.

Every supplied topic snapshot row follows. No other topic, organization, awesome list or model collection was used. These are prior inventory entries, outside the picks.

|Snapshot|Entry|Disposition|
|---|---|---|
|[evaluator-optimiser](../tools/inventory/topic-evaluator-optimiser.csv) 1/1|[yasinemirkutlu44/AgenticAI_LLMOrchestration_CVChatbot](https://github.com/yasinemirkutlu44/AgenticAI_LLMOrchestration_CVChatbot) · MIT · pushed 2026-04-24|CV rewrite loop already covered by G9. No independent outcome measure.|
|[context-memory-benchmark](../tools/inventory/topic-context-memory-benchmark.csv) 1/1|[munch2u-a11y/FP-AMB](https://github.com/munch2u-a11y/FP-AMB) · MIT · pushed 2026-08-27|Overwrite and speaker traps inform group 1. Generate small synthetic families locally.|

## 4. Recommended builder job

First capture parent, candidate and bare outputs with a separate runner. Verify scorer parity against hand-marked rows before trusting the ledger. Then add a single isolated retrieval adapter and prove default parity. Expand to model sweeps only after repeat noise and free compute capacity are known.

## 5. Commit evidence and maturity

Latest commit returned by GitHub commit search ordered by committer date on the check date, UTC. Public 2026 commits establish 2026 activity. Exact push timestamps were independently available only for A and E in the [verified ledger](REPO_LEDGER_VERIFIED_2026-12.csv). Maturity is a practical assessment of the selected interface. No installation or inference performed.

|Key and official licence|Last commit|Maturity and free fit|
|---|---|---|
|A [EleutherAI/lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/LICENSE.md) · MIT|[2026-12-14](https://github.com/EleutherAI/lm-evaluation-harness/commit/9da15d3c8b63e9558c30623c84eded26d27d6fb2)|Stable task pattern. Reimplement as phone JSON fixtures.|
|B [CPython](https://github.com/python/cpython/blob/main/LICENSE) · Python-2.0|[2026-12-15](https://github.com/python/cpython/commit/1c2a5e44395bf169f8af8d6230e6b282ed1a3a1a)|Stable standard library on phone. Check SQLite availability, fall back to append-only JSON lines.|
|C [vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas/blob/main/LICENSE) · Apache-2.0|[2026-11-14](https://github.com/vibrantlabsai/ragas/commit/8c63f10d500c44efbf24fdb9e2920de2104c321c)|Alpha risk for changing metric APIs. Copy rubric only on free local hardware.|
|D [SciPy](https://github.com/scipy/scipy/blob/main/LICENSE.txt) · BSD-3-Clause|[2026-12-15](https://github.com/scipy/scipy/commit/4b9e859434fedb388fdb107caa849b9bb0c51f78)|Stable. Free server or sum binomial coefficients with Python integers.|
|E [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) · MIT|[2026-12-15](https://github.com/ggml-org/llama.cpp/commit/08c00f2becc85024ef5cb4d705e402bf9a65b0a0)|Stable local runner, pin the server build. Use a fitting quantization or free existing server.|

## 6. Constraints and honest risks

Runtime licences do not grant model or dataset rights. Record weight terms, quota and price at run time. Use approved no-charge local weights and authored fixtures. If capacity runs out, queue the remaining paired blocks and mark incomplete. Keep real data, credentials and transcripts out of public jobs. Exclude every DeepSeek route from legal material including synthetic examples. Never auto-enable Owner-only routes. Use no kid-profile traffic. Results describe the tested mix only.

## Paired quality checks by pick

|Pick|Baseline|Expected gain|Possible harm|Test to prove it|Status|
|---|---|---|---|---|---|
|1 A|Separate correctness totals|Catch right answer with wrong proof|Key drift|Swap sources while preserving labels and require joint score to fall|UNTESTED|
|2 B|Observed AI use|Isolate retrieval effect|Mode escapes tests|Reject production override, compare unchanged normal outputs and count zero bypass calls to real retrieval|UNTESTED|
|3 B|One run|Expose silent losses|Flaky blocks|Inject one mandatory loss plus a compensating win and require failure|UNTESTED|
|4 C|Uncalibrated verdict|Triage ambiguous turns|Confident false passes|Blind human comparison and order reversal against declared error budget|UNTESTED|
|5 D|Daily raw drop|Fewer false alarms|Slow detection|Replay healthy months and seeded drops, measure alarm rate and delay|UNTESTED|
|6 A|Advertised window|Cheapest reliable tier|Miss middle failures|Hide decisive facts centrally and require failing cells to lose certification|UNTESTED|
|7 E|Tokens per query|Verify net savings|Retries hide costs|Force an extra call and reconcile totals before paired quality test|UNTESTED|
|8 E|Engine alone|Quantify product lift|Unequal evidence|Run identical chat arms first, check for order effects, then compare engine on sealed tasks|UNTESTED|

## Recommended measuring routine

- **Every change** — Run offline synthetic gold and memory smoke cases on parent and candidate. Check manifests, mandatory passes, leaks, stale answers, recall and token accounting. Check switch isolation when available. Replay frozen chat output for scoring checks. Run fresh paired chat on affected model paths when available. Label missing live evidence pending.
- **Nightly** — Refresh the three arms on a rotating matched sample, run randomized route probes, repeat noisy failures, update history and check token tails. Sample blinded transcripts for judge disagreement. Recheck previously certified boundary lengths.
- **Only before release** — Freeze revisions, audit keys, open a fresh sealed split, run the full three-arm and equal-evidence comparisons, eligible bypasses, human judge calibration and the complete tier matrix. Publish denominators, intervals, guards, cost and unresolved losses. State separately whether the patch improved the parent and whether the product beat bare chat.
