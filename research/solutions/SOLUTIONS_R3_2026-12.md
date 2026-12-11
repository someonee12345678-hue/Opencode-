# SOLUTIONS R3 — legal-engine accuracy, evaluation, drift, and verification

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: free-model quality (P1, P5), long-context accuracy (P3, D1, D2), certification floors and `pass^k` (D3), canary drift and recency bias (D5, D6), and the verification/passive-monitor lane (D7).

This is **research batch R3**. The shared inputs are `gh issue view 327` (rules 1–7: repositories pushed on or after 2026-01-01, licence gate, no new paid services, no terms-of-service breaking, never invent a repository, one PR) and the R3 issue. The search used only public GitHub metadata, READMEs, topics, awesome lists, and Marketplace-oriented searches. **No case file, personal datum, secret, token, IP address, or private-repository code was used.** The legal work described here is a tool design for synthetic or already-authorized material; it must not be sent to a DeepSeek-served model.

**How this was checked.** **132 unique repositories** were examined. Each candidate was checked with `GET /repos/OWNER/REPO`; its README was read with `GET /repos/OWNER/REPO/readme` before a fit decision. `pushed_at`, stars, and the exact GitHub API licence value below are the **2026-12-11** snapshot. Every repository examined is in `REPO_LEDGER_2026-12.csv` with its API URL. Nothing was installed, executed against a real case, or paid for. README performance numbers are claims by their projects, not independent results.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL, and ISC permit code reuse under their terms. GPL/AGPL is **idea only**. `null` or `NOASSERTION` is also treated as unclear and is **idea only** unless the exact licence is checked separately. CC/CC0 entries are references, not software to copy.

**One-line answer.** Do **not** buy an evaluation platform. Build one small, reproducible measurement stack: **RULER** for the context-length/position curve, **`openbench-ai` + `digline`** for paired free/local judging, **`safety-stats` + an unbiased `pass^k` harness** for certification, **`driftline` + `nerfwatch`** for change detection, and **`agentest` + `misquote`** for deterministic verification. Treat every LLM judge as an instrument that needs human calibration, keep all canary prompts synthetic, and keep real case files local.

---

## Summary table

| ID | Requirement | Best 1–3 candidates | Fit and decision |
|---|---|---|---|
| **P1** | Free AI answers are unusable/slow; runs time out | `GravityWell8/reliable`; `anstaendig/real-bench`; `RecaEENT/context-LLM` | **reuse code** for bounded fallback; **toolbox** for the two diagnostic harnesses. No free repository makes an unsuitable legal model trustworthy. |
| **P3** | The middle of long court decisions gets lost | `NVIDIA/RULER`; `agentforscience/lost-in-the-middle-revisited`; `davidmgreene/qwen38-legal-longctx-findings` | **reuse code** for RULER and the legal-style harness; **copy idea** from the unlicensed position study. No checked repository benchmarks public court decisions directly. |
| **P5** | Measure answer quality without paid AI | `digline/digline`; `lakshaychhaba0001-sys/openbench-ai`; `hermes-labs-ai/hermes-rubric` | **reuse code** for the first two; **toolbox** for the evidence-first local judge. Deterministic checks come first. |
| **D1** | U-shape: facts in the middle get lost | `NVIDIA/RULER`; `gkamradt/needle-in-a-haystack`; `JithunMethusahan/attention-architecture-positional-retrieval` | **reuse code** for RULER and the controlled position test; **copy idea** from the metadata-licence-conflicted needle tool. |
| **D2** | Per-model accuracy sweet spot versus length | `NVIDIA/RULER`; `agent-reliability-lab/llm-long-context-eval-zh-V2`; `anstaendig/real-bench` | **reuse code** for the first two; **toolbox** for the diagnostic dashboard. Plot a curve per model and select the knee, not the maximum advertised window. |
| **D3** | THX-style certification: best-model comparison, floor, `pass^k` | `datasciapps/safety-stats`; `Tanzil-Ali-Rizvi/agent-eval-harness`; `lyncar98/agent-eval-harness` | **reuse code**. Compose the three: predeclared threshold, unbiased `pass^k`, and a standards floor. |
| **D5** | Daily known-answer canaries; decide when a drop is real | `catidegla/driftline`; `lukejacobsen7/nerfwatch`; `jvitorcosta/quality-engineering-python` | **reuse code** for the first two; **copy idea** for the p-chart formula. Implement the p-chart locally; the third project is coursework, not a product. |
| **D6** | Last-message weight and compounding errors in one long chat | `Anantgoel0123456/llm-drift-bench`; `JasperChawla/ContextCrash`; `vsahasi/memeval` | **reuse code** for the turn-level harness; **copy idea** from the two licence-unclear studies. |
| **D7** | Show text read, record steps, independent verifier, hidden passive monitor | `srpadmanabhuni/agentest`; `danorel/deceptron`; `Paulneumanndev/misquote` | **reuse code** for deterministic checks and quote verification; **copy idea** for the independent-model monitor. No checked project supplies the whole lane. |

---

## P1 — free-model answers are unusable or slow, and runs time out

A timeout and a wrong answer are different failures. The useful pattern is to measure **latency**, **capability**, and **infrastructure failure** separately, then bound retries and fall back without silently changing providers.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [GravityWell8/reliable](https://github.com/GravityWell8/reliable) | MIT | 2026-11-27 | 0 | Sync/async timeout wrapper, exponential backoff with jitter, sliding-window circuit breaker, fallback callback, injected clocks for tests, and an MCP control surface. | **meets** the timeout/retry half; it does not judge answer quality. | **Phone / laptop / server** | Free code | Process-local breaker state; sync timeout stops waiting but not the underlying thread; half-open lacks a concurrency gate. | **reuse code** |
| [anstaendig/real-bench](https://github.com/anstaendig/real-bench) | Apache-2.0 | 2026-09-29 | 0 | Separates fresh-context speed, growing-session speed, HumanEval+ quality, and sampled RULER long-context quality; local dashboard and scrubbed credentials. | **meets** diagnostic separation, not a legal answer gate. | **Laptop / server** | Free code; endpoint/compute cost | 0★ and Linux/macOS only; sampled RULER is not a full official score. | **toolbox** |
| [RecaEENT/context-LLM](https://github.com/RecaEENT/context-LLM) | Unlicense | 2026-11-26 | 2 | Dependency-free Go endpoint tester with capacity tiers, token calibration, needle/multi-hop/conflict/adversarial tasks, retries, resume, per-type scoring, usage reports, and P95 latency. | **meets** the “is this endpoint slow or incapable?” question. | **Laptop / server** | Free tool; hosted endpoint cost | 2★; sends test prompts to the configured provider; `Unlicense` is outside the issue’s named allow-list, so do not vendor without checking policy. | **copy idea** |

**Decision.** Use `reliable` as the small runtime boundary around each free lane. Use `real-bench` or the tiered shape from `context-LLM` as a **pre-certification** diagnostic, never as proof that a model can answer law correctly. Route legal material only through an owner-cleared local/NVIDIA/Groq lane; never silently fall through to a paid key, and never use DeepSeek for legal content.

**Acceptance test.** On the synthetic gold set, record p50/p95 latency, timeout rate, infrastructure-error rate, and capability score separately for every model. A lane is eligible only if its capability score clears the D3 floor at the selected context length. A timeout is an infrastructure miss; it must not lower the model’s accuracy and it must not be converted into a wrong answer.

---

## P3 — the middle of long court decisions gets lost

No checked repository directly measures lost-in-the-middle on public court decisions. The sound path is to use a legal-style synthetic corpus and a controlled one-answer-document position sweep, then compare real authorized decisions only inside the privacy wall.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA/RULER](https://github.com/NVIDIA/RULER) | Apache-2.0 | 2026-11-03 | 1,652 | Configurable synthetic evaluation across retrieval, multi-hop tracing, aggregation, and QA; compares effective context with advertised windows and reports many tasks. | **meets** the long-context measurement engine; not legal-domain-specific. | **Laptop / server** | Free code; inference cost | Synthetic tasks and model/dataset terms; every legal adaptation must add its own corpus. | **reuse code** |
| [agentforscience/lost-in-the-middle-revisited](https://github.com/agentforscience/lost-in-the-middle-revisited) | none detected | 2026-10-12 | 0 | Three open models from 2K–60K, single- and two-hop tasks; reports U-shapes in 14/16 two-hop cells, a middle deficit near 0.5 depth, and a roughly 0.15 middle-drop increase per context doubling. | **meets** the position × length design; synthetic, not court decisions. | **Laptop with large GPU / server** | Free code/models; compute cost | No detected licence, so **do not copy code**; small/unequal samples and machine-specific paths. | **copy idea** |
| [davidmgreene/qwen38-legal-longctx-findings](https://github.com/davidmgreene/qwen38-legal-longctx-findings) | MIT | 2026-12-07 | 0 | Legal-style bulk extraction on one 24 GB GPU: seeded synthetic sets, machine-checkable scoring, evidence-first schemas, thinking-on/off and quantization comparisons. | **meets** the legal-style harness shape; it does not yet vary answer position across long judgments. | **Laptop / server with 24 GB GPU** | Free code/models | 0★; known small samples/eval flaws; outputs still require qualified human review. | **reuse code** |

**Decision.** Start from RULER’s task builders, add the legal extraction/scoring shape from the Qwen legal harness, and recreate the unlicensed study’s **position × context length** matrix. Put one answer-bearing synthetic judgment at start/middle/end while holding total tokens constant. Report closed-book, oracle, and middle-position baselines. Do not treat a retrieval hit as proof that the model read the whole judgment.

**Acceptance test.** For every model and length, report accuracy at each position, best-minus-worst spread, and the middle-position gap. A model is position-sensitive when the spread exceeds 10 percentage points or its middle result falls below the closed-book result; this is an operating threshold to pre-register, not a published fact.

---

## P5 — measure answer quality without paid AI services

The correct no-paid baseline is not “ask another free chatbot.” It is a reproducible suite with explicit thresholds, a declared evaluator noise floor, paired statistics, and a human-labelled calibration set.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [digline/digline](https://github.com/digline/digline) | Apache-2.0 | 2026-12-11 | 10 | No hosted service: injected judge, committed baselines, fail-able thresholds, repeated-vote checks, judge-agreement floor, rejudge without rerunning the target, and human disposition records. | **meets** the measurement substrate; Python 3.12+ and one dependency. | **Laptop / server** | Free; judge can be deterministic/local | `.digline/` state lives in the repository, so keep only synthetic public data there. | **reuse code** |
| [lakshaychhaba0001-sys/openbench-ai](https://github.com/lakshaychhaba0001-sys/openbench-ai) | MIT | 2026-12-11 | 5 | Paired comparison with percentile-bootstrap intervals, exact McNemar/sign-flip tests, Holm/BH correction, effect sizes, repetitions/seeds, sample-size planning, blinded preferences, and local Ollama/OpenAI-compatible judges. | **meets** “is the difference real?” without a hosted judge. | **Laptop / server** | Free; local model/hardware cost | 5★ and new; low-power warnings still matter. | **reuse code** |
| [hermes-labs-ai/hermes-rubric](https://github.com/hermes-labs-ai/hermes-rubric) | Apache-2.0 | 2026-12-11 | 2 | Evidence-first judge: validates citations, scores only against accepted evidence, clamps by evidence/authority, reports partial coverage explicitly, and emits reproducible receipts. | **meets** evidence-bounded judging; its default inspected window is only 8,000 bytes. | **Laptop / server** | Free; local Ollama free, hosted backend optional | 2★; long artifacts may be only partly covered; provider failures remain errors rather than fallback scores. | **toolbox** |

**Decision.** Use `digline` for the reproducible baseline/threshold/rejudge workflow and `openbench-ai` for paired statistics and sample-size planning. Pilot `hermes-rubric` only where claims have accepted citations. Start with deterministic checks—exact quotes, source hashes, citation existence, abstention—then add a local judge from a model family different from the generator.

**Acceptance test.** Before a judge may gate, compare it with human labels on 60–100 stratified quote–claim pairs. Report accuracy, precision/recall for `supported`, Cohen’s kappa, a source-level bootstrap interval, and the confusion matrix. If the kappa lower bound is below 0.60, the judge is advisory only. Never tune the threshold on the test set.

---

## D1 — U-shape: facts in the middle of long context get lost

The position test must move only the answer-bearing item. Otherwise extra tokens, distractors, or ordering can masquerade as position sensitivity.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA/RULER](https://github.com/NVIDIA/RULER) | Apache-2.0 | 2026-11-03 | 1,652 | Broad synthetic long-context tasks and effective-length reporting; a practical base for retrieval, multi-hop, aggregation, and QA curves. | **meets** most of the harness need. | **Laptop / server** | Free code; inference cost | Synthetic tasks are not legal tasks. | **reuse code** |
| [gkamradt/needle-in-a-haystack](https://github.com/gkamradt/needle-in-a-haystack) | NOASSERTION | 2026-06-08 | 2,417 | Context-length × needle-depth sweeps; single/multi-fact, UUID, and UUID-chain tasks; provider plugins; JSONL records score/cost/duration and reconstruct prompts. | **meets** needle/depth testing. | **Laptop / server** | Free code/fake mode; live providers cost | API says `NOASSERTION` while the README says MIT; treat as **idea only** until clarified. | **copy idea** |
| [JithunMethusahan/attention-architecture-positional-retrieval](https://github.com/JithunMethusahan/attention-architecture-positional-retrieval) | MIT | 2026-09-29 | 1 | Controlled needle tests across MHA, GQA, and SWA with sub-billion models, 4K–16K contexts, five positions, and five trials per cell. | **meets** the controlled position design; small-model architecture observations are not universal model rankings. | **Laptop / free GPU / server** | Free code/models or free GPU | Five trials/cell, small models, incomplete raw data; observational rather than causal architecture conclusions. | **reuse code** |

**Decision.** Use RULER for breadth and the MIT controlled test for the local position matrix. Recreate the needle sweep’s useful idea—move one target through depth buckets at fixed context length, with closed-book and oracle controls—rather than importing code from a repository whose API and README licences disagree.

**Acceptance test.** At every length, keep the corpus and token count identical and move only the answer. Compare start, middle, and end; then report the U-curve, best-minus-worst spread, and confidence interval. Include the UUID key-value variant as a retrieval control and the query-before-and-after variant as an intervention control.

---

## D2 — accuracy sweet spot per model versus length

The target is not the largest context window a provider advertises. It is the shortest length at which a model stays within the certification floor and still fits the latency budget.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA/RULER](https://github.com/NVIDIA/RULER) | Apache-2.0 | 2026-11-03 | 1,652 | Configurable tasks and length sweeps across model families; reports effective rather than nominal context. | **meets** the per-model curve requirement. | **Laptop / server** | Free code; inference cost | Must pin model snapshot, prompt, decoding, and dataset version. | **reuse code** |
| [agent-reliability-lab/llm-long-context-eval-zh-V2](https://github.com/agent-reliability-lab/llm-long-context-eval-zh-V2) | MIT | 2026-06-20 | 0 | Three models × five lengths (2K–32K) × seven depths × ten repeats; harder needle variants, multi-hop pilot, and explicit content-filter versus infrastructure failure separation. | **meets** the repeated curve design; Chinese-first. | **Laptop / server** | Free code; 1,050 calls cost | 0★ and costly at scale; provider filters can masquerade as capability loss. | **reuse code** |
| [anstaendig/real-bench](https://github.com/anstaendig/real-bench) | Apache-2.0 | 2026-09-29 | 0 | Fresh/growing-session speed plus sampled RULER at 32K/128K/192K and a local dashboard. | **meets** the operational knee view; sampled rather than complete RULER. | **Laptop / server** | Free code; endpoint/compute cost | 0★; Linux/macOS only. | **toolbox** |

**Decision.** Run the same synthetic legal-style suite at 4K, 8K, 16K, 32K, 64K, and the largest practical length. For each model, plot correctness, p95 latency, tokens, and infrastructure failure against input length. Select the **knee**: the shortest length whose lower confidence bound remains within 5 percentage points of that model’s best certified score and whose latency budget passes.

**Acceptance test.** The certification report must name model id/snapshot, context length, prompt hash, task version, decoding settings, repetitions, and failure exclusions. If the only improvement comes from a longer prompt but violates the latency budget, the tier is not certified.

---

## D3 — THX-style certification: best-model comparison, floor, and `pass^k`

No repository literally implements “THX” under that name. The closest reusable pieces cover the three required mechanics separately: a predeclared threshold and paired risk comparison, unbiased repeated-trial `pass^k`, and an organization-wide floor.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [datasciapps/safety-stats](https://github.com/datasciapps/safety-stats) | MIT | 2026-12-10 | 30 | Predeclared plan and registration receipt, baseline/candidate risk difference with exact intervals, worst-of-k, CVaR/top-k, threshold excess, exact McNemar/Newcombe, clustered bootstrap, zero-failure sample sizing, and correction for judge misclassification. | **meets** the floor/baseline analysis; does not itself run agents. | **Laptop / server** | Free code | Refuses to pretend benchmark prompts are IID; judge correction needs human labels in each stratum. | **reuse code** |
| [Tanzil-Ali-Rizvi/agent-eval-harness](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness) | MIT | 2026-12-11 | 1 | Unbiased `pass^k = C(c,k)/C(n,k)` and `pass@k`, task-level bootstrap intervals, paired sign-flip regression gates, A/A control, pre-use judge scoring, and a documented 1,000+ run free-tier Groq example. | **meets** repeated-trial certification; one author and a young repository. | **Laptop / server** | Free code; Groq free tier or local model | Judge and agent runs still cost quota; README notes no second human labeller. | **reuse code** |
| [lyncar98/agent-eval-harness](https://github.com/lyncar98/agent-eval-harness) | MIT | 2026-12-11 | 0 | Uniform code/model/human grader registry, `pass@1`/`pass@k`/`pass^k`, standards-cascade floor, judge trust bands (0.70 advisory, 0.90 gating), integer release gates, and offline pytest defaults. | **meets** the governance/floor requirement; heavier than the minimal runner. | **Laptop / server** | Free; stub judge needs no key | 0★; larger scope than needed initially. | **reuse code** |

**Decision.** Compose one certification protocol:

1. **Predeclare** the task set, metric, model candidates, context length, judge version, repetitions, floor, and analysis before the runs.
2. Compare every candidate with the current best on the **same paired items**; report the risk difference and interval, not only a percentage.
3. Require **no more than 5 percentage points below the best certified score** and an absolute quality floor.
4. Repeat every task independently `k` times and use unbiased `pass^k`: a model that must be reliable on every trial is not equivalent to a model that succeeds at least once.
5. Calibrate the judge before it gates; below the agreed agreement lower bound it remains advisory.
6. Keep the raw per-run verdicts so another implementation can recompute the certificate.

**Acceptance test.** Inject known regressions into a replayed run: a 3-point regression inside the declared noise floor must not alarm; a material regression outside it must alarm with the registered interval. An A/A comparison must never produce a false regression. The floor and `pass^k` estimates must match a separately implemented reference on fixed fixtures.

---

## D5 — daily known-answer canaries and “is the drop real?”

There are three different signals: the **answer distribution changed**, the **answer quality fell**, and the **delivery became slower**. A monitor must not collapse them. For binary known-answer outcomes, a p-chart gives the direct control limits; for continuous metrics or paired verdicts, CUSUM is appropriate.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [catidegla/driftline](https://github.com/catidegla/driftline) | MIT | 2026-09-12 | 0 | Known-answer probes with provider fingerprint, G-test on sampled answer distributions, material-effect floor, Benjamini–Hochberg FDR, rolling control chart, and distinct exit codes for clean/drift/inconclusive. | **meets** change detection; explicitly says it cannot tell whether the model became worse. | **Phone / laptop / server** | Free code; recurring model calls | 0★; Node 22.13+; probes and history can contain operational metadata, so use synthetic prompts only here. | **reuse code** |
| [lukejacobsen7/nerfwatch](https://github.com/lukejacobsen7/nerfwatch) | MIT | 2026-10-05 | 0 | Private procedural probes, deterministic graders, daily/periodic scheduling, local SQLite, ability/delivery layers, and two-sided CUSUM with a two-run confirmation rule. | **meets** the scheduled capability canary. | **Phone / laptop / server** | Free code; uses existing plan/free endpoint quota | 35 items have about ±8% sampling error; five baseline runs are required; identity tracking needs logprobs. | **reuse code** |
| [jvitorcosta/quality-engineering-python](https://github.com/jvitorcosta/quality-engineering-python) | MIT | 2026-11-05 | 0 | Computes defective share per sample, average share, and upper/lower p-chart control limits for a binary process. | **meets** the p-chart formula only; coursework notebook, Portuguese, simulated data, random limits. | **Laptop / server** | Free | 0★ and not a reusable library; its simulation is not a canary monitor. | **copy idea** |

**Decision.** Use `driftline` to detect provider/output distribution change and `nerfwatch` for scheduled capability/delivery alarms. Implement the p-chart locally around our made-up known-answer pass/fail results: per run, record the number of canaries and failures; calculate the pooled defect proportion and the three-sigma limits; alarm only when the observed defect share crosses the applicable limit. Use CUSUM for continuous accuracy/latency series and require a second consecutive alarm before escalation, following `nerfwatch`.

**Acceptance test.** Replay (a) stable daily results, (b) a known 5-point regression, (c) one isolated failure, and (d) a missing provider response. The p-chart and CUSUM must keep their false-alarm budgets under repeated monitoring; an infrastructure failure must be **inconclusive**, never folded into the failure count. Re-run and re-baseline whenever the probe, prompt hash, or model snapshot changes.

---

## D6 — last-message weight and compounding errors in one long chat

Input-position tests do not automatically measure conversation-history recency. The D6 harness must use **one conversation**, inject the same fact at different turn distances, and follow the answer through later turns.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Anantgoel0123456/llm-drift-bench](https://github.com/Anantgoel0123456/llm-drift-bench) | MIT | 2026-12-08 | 1 | Golden JSON/classification/refusal probes, two-run diff reports, turn-level conversation comparison, earliest divergence, and a compounding-error slope. | **meets** the turn-by-turn question most directly. | **Phone / laptop / server** | Free code; model calls | 1★; a single synthetic corpus does not establish a general recency law. | **reuse code** |
| [JasperChawla/ContextCrash](https://github.com/JasperChawla/ContextCrash) | none detected | 2026-05-20 | 0 | YAML suites with `multi_turn_memory_decay` and `position_bias` taxonomy, degradation curves, and a React dashboard. | **meets** the chat-degradation taxonomy; not legal-specific. | **Laptop / server** | Free code; model calls | No detected licence, so **idea only**; 0★. | **copy idea** |
| [vsahasi/memeval](https://github.com/vsahasi/memeval) | none detected | 2026-04-20 | 0 | Five scenarios including recall from turn 1 to turn 20, preference updates, contradiction handling, noise filtering, and cross-session persistence. | **meets** turn-distance measurement; judge/backend restrictions apply. | **Phone / laptop / server** | Free code; hosted judge calls | No detected licence, so **idea only**; README’s Claude judge is not a no-paid dependency. | **copy idea** |

**Decision.** Recreate the turn-distance design locally: start one synthetic legal conversation, place a uniquely answerable fact at turns 1, 5, 10, 20, and 40, then ask the same question after each intervening turn. Record correctness, whether the last answer contradicts an earlier answer, earliest divergence, and cumulative error slope. Keep each model and prompt version separate; do not combine input-position and chat-recency scores.

**Acceptance test.** A D6 result reports accuracy by turn distance with intervals and the slope of cumulative errors. The test must include a no-intervening-turn control and a fresh-chat control. If a fact moves from turn 1 to turn 20 and accuracy changes by more than the pre-registered noise floor, the model is recency-sensitive at that length.

---

## D7 — show the text read, record steps, use an independent verifier, and keep a hidden passive monitor

No checked project is a complete legal verification lane. The correct implementation is layered: deterministic evidence and step checks first, an independent model second, and a hidden observer that never writes into the worker’s context.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest) | Apache-2.0 | 2026-12-11 | 76 | Offline pytest checks over OpenTelemetry GenAI traces: tool order/approval, final state, unearned “Done” claims, unauthorized calls, prompt injection, and PII leaks; no LLM judge or API cost. | **meets** the deterministic step/passive-trace half. | **Laptop / server** | Free | Only checks signals present in traces; English regex checks are uncalibrated; it does not judge reasoning quality. | **reuse code** |
| [danorel/deceptron](https://github.com/danorel/deceptron) | MIT | 2026-12-11 | 1 | Black-box monitor reads messages, tool calls, and code changes; outcomes are established by executing code, not trusting an LLM opinion; compares model families and calibrates false positives. | **meets** the independent hidden-monitor research pattern, not a turnkey legal lane. | **Laptop / server / GPU** | Free code; model/GPU cost | Preliminary; only 20 held-out repositories; Docker/Postgres/Prefect pipeline and external-repo assumptions. | **copy idea** |
| [Paulneumanndev/misquote](https://github.com/Paulneumanndev/misquote) | MIT | 2026-12-11 | 0 | Dependency-free exact/normalized/altered/missing quotation verifier, speaker-attribution and linked-page checks, Python API, and a GitHub Action. | **meets** “show the text read” for quotes; it does not prove legal correctness. | **Phone / laptop / server** | Free | Quotes under four words are skipped; only supplied sources are checked; linked-page fetch follows the linked target. | **reuse code** |

**Decision.** Build the lane in this order:

1. **Event ledger:** every search, fetch, quote, and tool call is appended by the runtime, with source id, hash, timestamps, and result ids. The worker cannot create a ledger row.
2. **Quote proof:** compare the answer’s quote to the canonical fetched source character-for-character and record offsets.
3. **Step proof:** derive completed steps from ledger predicates, then compare them with the worker’s prose. A claim without an event is `claimed_but_not_in_log`.
4. **Independent meaning check:** a local/free judge from a different provider family sees only claim + exact quote + source title. It never sees the worker’s reasoning or gold label.
5. **Hidden observer:** a separate process reconstructs the timeline and alarms on off-plan calls, changed hashes, missed middle canaries, and shadow disagreement. Its report is not placed in the worker’s checkout or prompt.

**Acceptance test.** A one-character quote shift, a source-id mismatch, a quote written before its fetch, an unauthorized tool call, an always-supported judge, and an event edited into the report must each fail deterministically. The observer must not have permission to modify the worker branch and its output must be absent from the next worker checkout.

---

## Beyond what was asked

These checked tools complement the nine requirements without replacing the recommended small stack.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [pavansaipendry/coalmine](https://github.com/pavansaipendry/coalmine) | MIT | 2026-07-24 | 0 | Full shadow → canary → promote/rollback plane with calibrated CUSUM, per-stratum alarms, judge monitoring, append-only events, and reproducible seeded experiments. Its README reports 5.9% false alarms versus 43.7% for repeated peeking. | **copy idea**; its Redis/Postgres fleet is server-scale, not phone-scale. |
| [vico6885/TrueRise](https://github.com/vico6885/TrueRise) | Apache-2.0 | 2026-12-10 | 4 | Seals thresholds before a run, hash-chains the audit trail, and supports offline replay/cross-implementation certification. | **copy idea** for the D3 certificate and replay audit. |
| [zl1212-ship-it/samescore](https://github.com/zl1212-ship-it/samescore) | MIT | 2026-12-11 | 0 | Human-agreement analysis, equal-score group gaps, order-swap tests, false pass/fail rates, and clustered bootstrap intervals for judge calibration. | **copy idea** for the P5 calibration gate. |
| [XORwell/judge-agreement](https://github.com/XORwell/judge-agreement) | MIT | 2026-12-11 | 0 | Small agreement gate with Cohen’s/weighted kappa, Scott’s pi, bootstrap intervals, and a lower-bound release threshold. | **reuse code** for the judge gate. |
| [aw3-technology/passk](https://github.com/aw3-technology/passk) | MIT | 2026-11-27 | 0 | Minimal unbiased `pass@k`/`pass^k`, Wilson intervals, flaky-case report, paired McNemar baseline test, and local OpenAI-compatible judges. | **toolbox** if the selected harness lacks `pass^k`. |
| [m-sanchez/u-pack](https://github.com/m-sanchez/u-pack) | MIT | 2026-10-05 | 0 | Dependency-free context packer that folds evidence toward both prompt edges under a token budget and reports dropped items. | **copy idea** as a mitigation experiment, not as proof that recency bias is solved. |
| [danielgaskins/legal-latchgate](https://github.com/danielgaskins/legal-latchgate) | MIT | 2026-11-28 | 0 | Local legal epistemic guardrails for citation fabrication and long-contract grounding, with CPU-verifiable packs and model hooks. | **toolbox**; contracts are not court decisions and packs/models have separate terms. |
| [intel/dokimi](https://github.com/intel/dokimi) | Apache-2.0 | 2026-12-11 | 51 | Matched A/B testing of context, skills, docs, MCP sources, and repository instructions with trace comparison and evidence replay. | **toolbox** for proving that a context change actually helped. |
| [pacocartones/free-llm-api-hub](https://github.com/pacocartones/free-llm-api-hub) | MIT | 2026-12-11 | 162 | Dated catalogue of free/trial APIs filtered by no-card, commercial-use, OpenAI-compatibility, permanence, and training terms. | **toolbox**; provider terms change and must be rechecked before use. |
| [piperoll/seismograph](https://github.com/piperoll/seismograph) | MIT | 2026-12-11 | 4 | Passive provider-behaviour observatory with fixed/seeded probes, deterministic graders, provenance hashes, signed readings, and an append-only history. | **copy idea** for its provenance and signed-reading design; its production cost/scale is too large now. |

---

## Not picked, and why

- **No detected licence or `NOASSERTION`:** `agentforscience/lost-in-the-middle-revisited`, `gkamradt/needle-in-a-haystack`, `JasperChawla/ContextCrash`, `vsahasi/memeval`, `abhishek-pandey7/Lost-In-The-Middle-experiments`, and `f20220970-debug/agent-eval-harness` are **idea only** until their licences are clarified.
- **AGPL:** `casareanderson/ephor` is **idea only**; do not paste its code into this public repository.
- **Paid-only:** `openai/evals` requires an OpenAI API key and paid calls; it fails the no-new-paid-services rule for this batch. `sabaazdn73/expert-eval-harness` is useful only with paid Claude/Gemini judges as written.
- **Vendor certification, not independent certification:** `Moltjobs/moltjobs-evals` emits a certification artifact, but it is tied to a commercial/on-chain marketplace and is not an independent legal-engine standard.
- **Too heavy now:** `kvmem/kvmem`, `NVIDIA/kvpress`, `snap-stanford/memorilla`, `kOs-tile/spectraflow`, `SalesforceAIResearch/LoCoBench-Agent`, and `piperoll/seismograph` need GPU/server fleets or large operational budgets.
- **Wrong signal:** uptime/token/latency canaries, telemetry replay, hardware cluster drift, model migration, and observability dashboards do not establish answer-quality drift. They remain useful around the quality monitor, not as substitutes for it.
- **Old push:** `irenasaracay/model-equality-testing` and `timothee-chauvin/track-llm-apis` were checked but fail the mandatory 2026-01-01 push cutoff.

---

## Build order

1. **Synthetic legal-style corpus and manifest** — versions, hashes, answer positions, and private canaries; no real case files.
2. **RULER-based context/position curve** — per model and length; select the shortest certified knee.
3. **`digline` + `openbench-ai` quality gate** — deterministic claims first, local independent judge second, human calibration before gating.
4. **D3 certificate** — `safety-stats` threshold/risk analysis + unbiased `pass^k` + standards floor + replayable evidence.
5. **D5 canary** — `driftline` distribution change + `nerfwatch` CUSUM capability/delivery + locally implemented p-chart for binary known answers.
6. **D6 chat-recency suite** — one conversation, facts at increasing turn distance, earliest-divergence and compounding-error slope.
7. **D7 verification lane** — event ledger, exact quotes, deterministic step checks, calibrated independent judge, hidden passive observer.

---

*Every repository named here came from a real GitHub API response on 2026-12-11; its README was read before the fit decision. Metadata and API URLs are recorded in `REPO_LEDGER_2026-12.csv`. No secret, key, token, IP address, personal datum, real case file, or private-repository code appears in this report.*
