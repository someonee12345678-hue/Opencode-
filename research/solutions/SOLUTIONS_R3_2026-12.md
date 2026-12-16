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


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[233333hi/evalbench-oss](https://github.com/233333hi/evalbench-oss/commit/395474e25aedfb01234bc7678688ada1e4ef70bb) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[Abdulhadi446/RAG-as-a-Context-Extension-Mechanism-A-RULER-Inspired-Benchmark-Across-Three-Cloud-LLMs](https://github.com/Abdulhadi446/RAG-as-a-Context-Extension-Mechanism-A-RULER-Inspired-Benchmark-Across-Three-Cloud-LLMs/commit/c0d0dab5718f2841985a6b0dae209bd9b046522e) | last commit: 2026-11-15 | alpha | MIT | Independent local prototype
[Abelo9996/readback-test](https://github.com/Abelo9996/readback-test/commit/4041e9bd2a0a66f381e87066f79b41ff5b0fb0ff) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[abhishek-pandey7/Lost-In-The-Middle-experiments](https://github.com/abhishek-pandey7/Lost-In-The-Middle-experiments/commit/547b51fb6e4e80832f8ecf51665881e876563c73) | last commit: 2026-05-13 | alpha | none located | Independent local prototype
[abhishek-pandey7/Lost-In-The-Middle-experiments](https://github.com/abhishek-pandey7/Lost-In-The-Middle-experiments/commit/547b51fb6e4e80832f8ecf51665881e876563c73) | last commit: 2026-05-13 | alpha | none located | Independent local prototype
[adamkarvonen/token-difr](https://github.com/adamkarvonen/token-difr/commit/f2a606ed876219e9e6329c22b4d4dcd10a7fcecc) | last commit: 2026-07-27 | stable | MIT | Independent local prototype
[adeoluo/evaluation-harness](https://github.com/adeoluo/evaluation-harness/commit/1f170e79967f061be8fb2254d5e8453750dfdb88) | last commit: 2026-11-25 | alpha | MIT | Independent local prototype
[aditiids/legal-qa-transformer-xlstm](https://github.com/aditiids/legal-qa-transformer-xlstm/commit/b238c8c0db50c9df585fe04146622c3107239f8d) | last commit: 2026-05-21 | alpha | none located | Independent local prototype
[agent-reliability-lab/llm-long-context-eval-zh-V2](https://github.com/agent-reliability-lab/llm-long-context-eval-zh-V2/commit/22d8b2a2eb7749f09af0998c0bfcc31feef4dd03) | last commit: 2026-06-20 | stable | MIT | Independent local prototype
[agent-reliability-lab/llm-long-context-eval-zh-V2](https://github.com/agent-reliability-lab/llm-long-context-eval-zh-V2/commit/22d8b2a2eb7749f09af0998c0bfcc31feef4dd03) | last commit: 2026-06-20 | stable | MIT | Independent local prototype
[agentforscience/lost-in-the-middle-revisited](https://github.com/agentforscience/lost-in-the-middle-revisited/commit/dc006c33f575f184ab548bea3fca488b4ad834af) | last commit: 2026-10-12 | alpha | none located | Independent local prototype
[agentforscience/lost-in-the-middle-revisited](https://github.com/agentforscience/lost-in-the-middle-revisited/commit/dc006c33f575f184ab548bea3fca488b4ad834af) | last commit: 2026-10-12 | alpha | none located | Independent local prototype
[AgentMemoryWorld/MemoryCD](https://github.com/AgentMemoryWorld/MemoryCD/commit/4cee5ebbf8a1ac4c933bde147006217e04678370) | last commit: 2026-05-27 | alpha | MIT | Independent local prototype
[aidless/judge-anchor](https://github.com/aidless/judge-anchor/commit/80907e894aca6e03a302ed8ec64d239e705284b0) | last commit: 2026-12-12 | alpha | MIT | Independent local prototype
[ajinb/eval-compare](https://github.com/ajinb/eval-compare/commit/76548d37e1f70c05fd51951f54db7c94c81434cc) | last commit: 2026-12-01 | alpha | Apache-2.0 | Independent local prototype
[Aleph-Alpha-Research/eval-framework](https://github.com/Aleph-Alpha-Research/eval-framework/commit/4dc7203c3fef901bc409531ee07c3eab920fb6ce) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[Anantgoel0123456/llm-drift-bench](https://github.com/Anantgoel0123456/llm-drift-bench/commit/2a62317f22b34efb44931c595c3e1276a8822560) | last commit: 2026-12-08 | alpha | MIT | Independent local prototype
[Anantgoel0123456/llm-drift-bench](https://github.com/Anantgoel0123456/llm-drift-bench/commit/2a62317f22b34efb44931c595c3e1276a8822560) | last commit: 2026-12-08 | alpha | MIT | Independent local prototype
[anhermon/awesome-agent-observability](https://github.com/anhermon/awesome-agent-observability/commit/be6d6a42305bb9cddfca671ecb9cfb6bf525a5cf) | last commit: 2026-12-15 | alpha | CC0-1.0 | Independent local prototype
[AniruddhaPKawarase/long-context-vs-rag-bench](https://github.com/AniruddhaPKawarase/long-context-vs-rag-bench/commit/6e2dae1a6b823d96646ff6e3ca6f7c924f635c52) | last commit: 2026-05-20 | alpha | MIT | Independent local prototype
[anstaendig/real-bench](https://github.com/anstaendig/real-bench/commit/2d7c6e4d07c8135836e530137904745f0399fa88) | last commit: 2026-09-29 | alpha | Apache-2.0 | Independent local prototype
[anstaendig/real-bench](https://github.com/anstaendig/real-bench/commit/2d7c6e4d07c8135836e530137904745f0399fa88) | last commit: 2026-09-29 | alpha | Apache-2.0 | Independent local prototype
[apimaster-ai/api-health-action](https://github.com/apimaster-ai/api-health-action/commit/d3d109ce8c4356055f9a34888d6a11883a81369c) | last commit: 2026-09-24 | stable | MIT | Independent local prototype
[ARahim3/kaggle-tpu-lab](https://github.com/ARahim3/kaggle-tpu-lab/commit/9a31b8519a80821bcffc5424f6444a9a69bd2711) | last commit: 2026-10-06 | alpha | MIT | Independent local prototype
[arjunprabhulal/agent-eval-noise-floor](https://github.com/arjunprabhulal/agent-eval-noise-floor/commit/79bd02a4136d10320989343feb4dc1f0ef737f8a) | last commit: 2026-11-02 | alpha | MIT | Independent local prototype
[AsherLucas/llm-app-ci-gate](https://github.com/AsherLucas/llm-app-ci-gate/commit/0489511b16d3c66d961f95d90938b87df822d801) | last commit: 2026-10-29 | alpha | MIT | Independent local prototype
[aw3-technology/passk](https://github.com/aw3-technology/passk/commit/a7960560273158ebf7427fe03a8f628dae076566) | last commit: 2026-11-27 | alpha | MIT | Independent local prototype
[aw3-technology/passk](https://github.com/aw3-technology/passk/commit/a7960560273158ebf7427fe03a8f628dae076566) | last commit: 2026-11-27 | alpha | MIT | Independent local prototype
[aws-samples/sample-observer-monitoring-agents](https://github.com/aws-samples/sample-observer-monitoring-agents/commit/46f0217254061d615beb681d24f0e3be936c63e2) | last commit: 2026-10-02 | alpha | MIT-0 | Independent local prototype
[BairuiZhang/TokenCliff](https://github.com/BairuiZhang/TokenCliff/commit/de1600fec117c43031b9599a181052b1e9207132) | last commit: 2026-08-29 | alpha | none located | Independent local prototype
[benchflow-ai/awesome-evals](https://github.com/benchflow-ai/awesome-evals/commit/bfd934c073b359858998bbc4965abfb01cf57078) | last commit: 2026-12-09 | alpha | NOASSERTION | Independent local prototype
[Bptmn/quiztonic](https://github.com/Bptmn/quiztonic/commit/7cc75c8acd7fbe4e2342fb6446f427721bde6e26) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[Bright-AI-Token-Fund/samemodel](https://github.com/Bright-AI-Token-Fund/samemodel/commit/6e8aacbd53f8a686682de17a48d1d16b4dc5e34d) | last commit: 2026-11-11 | alpha | Apache-2.0 | Independent local prototype
[CapitalOne-Research/t1-bench](https://github.com/CapitalOne-Research/t1-bench/commit/7cf39b549e66ba2496a1c46b675b4f34796cf6df) | last commit: 2026-10-23 | alpha | MIT | Independent local prototype
[CarlosAndreFerreira/ai-quality-pack](https://github.com/CarlosAndreFerreira/ai-quality-pack/commit/3624c643e3c23090254b90a5323ac294b7baaadf) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[casareanderson/ephor](https://github.com/casareanderson/ephor/commit/dad4c2c9e1060d53e439d358c077e5714a30db5d) | last commit: 2026-12-01 | alpha | AGPL-3.0 | Independent local prototype
[casareanderson/ephor](https://github.com/casareanderson/ephor/commit/dad4c2c9e1060d53e439d358c077e5714a30db5d) | last commit: 2026-12-01 | alpha | AGPL-3.0 | Independent local prototype
[catidegla/driftline](https://github.com/catidegla/driftline/commit/8651ba5103a49665bdddeb548d84a5d3cf0bcc5a) | last commit: 2026-09-12 | alpha | MIT | Independent local prototype
[catidegla/driftline](https://github.com/catidegla/driftline/commit/8651ba5103a49665bdddeb548d84a5d3cf0bcc5a) | last commit: 2026-09-12 | alpha | MIT | Independent local prototype
[cB-Sigma/replica-canary](https://github.com/cB-Sigma/replica-canary/commit/ddf829671d35af0ff02cd9a0fed9fb1bc4709930) | last commit: 2026-11-12 | alpha | Apache-2.0 | Independent local prototype
[Chava-Sai/ballast](https://github.com/Chava-Sai/ballast/commit/ddffeefe2e891f8bcd82a80157be7bf1d5d13eca) | last commit: 2026-12-11 | alpha | none located | Independent local prototype
[cholmess/breakpoint-ai](https://github.com/cholmess/breakpoint-ai/commit/1956f7398c29a32f9749db2021b7ed6252167ff7) | last commit: 2026-02-25 | alpha | MIT | Independent local prototype
cincinnatus-management/trace-integrity-detector | last commit: NOT CHECKED | NOT CHECKED (history and shallow clone unavailable) | unresolved | Recheck upstream before use
[Code-and-Sorts/PromptDrifter](https://github.com/Code-and-Sorts/PromptDrifter/commit/8c8f03748d6b4ccb2feff5c4e29254e5d105be9a) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[confident-ai/deepeval](https://github.com/confident-ai/deepeval/commit/aefa74102d0f865919349aff45f8bc67bf97c98b) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[ContextJet-ai/awesome-llm-observability](https://github.com/ContextJet-ai/awesome-llm-observability/commit/019ce5c4b195ecf5e58b97e15fc655a0366ecd18) | last commit: 2026-12-06 | alpha | NOASSERTION | Independent local prototype
[crisvd/evals-bakeoff](https://github.com/crisvd/evals-bakeoff/commit/1474e40d549d54ecebe82dcdadef04d28b963388) | last commit: 2026-12-04 | alpha | MIT | Independent local prototype
[csagnik1302/lost_in_the_middle](https://github.com/csagnik1302/lost_in_the_middle/commit/b26678902863211423700f6945e2a326f4509ca7) | last commit: 2026-11-27 | alpha | none located | Independent local prototype
[CTO92/Sentinel](https://github.com/CTO92/Sentinel/commit/13b7a276f407b4ab3a7fc06cb340fb43dee8cb53) | last commit: 2026-03-30 | alpha | Apache-2.0 | Independent local prototype
[danielgaskins/legal-latchgate](https://github.com/danielgaskins/legal-latchgate/commit/20e20399ce2e4eaa1a4f18c490ddf21611b7c02b) | last commit: 2026-11-28 | alpha | MIT | Independent local prototype
[danielgaskins/legal-latchgate](https://github.com/danielgaskins/legal-latchgate/commit/20e20399ce2e4eaa1a4f18c490ddf21611b7c02b) | last commit: 2026-11-28 | alpha | MIT | Independent local prototype
[danorel/deceptron](https://github.com/danorel/deceptron/commit/703c11bfb00f4a4f4a6d210ec2f0c48d1e665396) | last commit: 2026-12-14 | alpha | NOASSERTION | Independent local prototype
[danorel/deceptron](https://github.com/danorel/deceptron/commit/703c11bfb00f4a4f4a6d210ec2f0c48d1e665396) | last commit: 2026-12-14 | alpha | NOASSERTION | Independent local prototype
[DaoyuanLi2816/pairjudge](https://github.com/DaoyuanLi2816/pairjudge/commit/b1eefd677b2efb0786f56d4a9e0925be372546e0) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[datasciapps/safety-stats](https://github.com/datasciapps/safety-stats/commit/e1b44e6328e7c93ee1c6ad3a8c4648554363722a) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[datasciapps/safety-stats](https://github.com/datasciapps/safety-stats/commit/e1b44e6328e7c93ee1c6ad3a8c4648554363722a) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[davidmgreene/qwen38-legal-longctx-findings](https://github.com/davidmgreene/qwen38-legal-longctx-findings/commit/d66059946a06b86ef5c9e0be4c56def18a40f28d) | last commit: 2026-12-07 | alpha | MIT | Independent local prototype
[davidmgreene/qwen38-legal-longctx-findings](https://github.com/davidmgreene/qwen38-legal-longctx-findings/commit/d66059946a06b86ef5c9e0be4c56def18a40f28d) | last commit: 2026-12-07 | alpha | MIT | Independent local prototype
[DeChuks-hub/llmshift](https://github.com/DeChuks-hub/llmshift/commit/289bad37bb80dfce156c703d036142318fb05beb) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[digline/digline](https://github.com/digline/digline/commit/16221256ce5051f5f4ce1daaeae363aaa8ae8e86) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[digline/digline](https://github.com/digline/digline/commit/16221256ce5051f5f4ce1daaeae363aaa8ae8e86) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[EleutherAI/lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness/commit/9da15d3c8b63e9558c30623c84eded26d27d6fb2) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[f20220970-debug/agent-eval-harness](https://github.com/f20220970-debug/agent-eval-harness/commit/8f2ca2dcaaae940ce1e2d907da4d1366b764f0c1) | last commit: 2026-12-10 | alpha | none located | Independent local prototype
[FairmeHIT/awesome-agent-evaluation](https://github.com/FairmeHIT/awesome-agent-evaluation/commit/e86d53110a8e2fb308f349ec2fe9a6913281e0ff) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[fluke-suphanut/n8n-llm-canary](https://github.com/fluke-suphanut/n8n-llm-canary/commit/8873abe708f06222722e90e40769277b16d605c0) | last commit: 2026-12-01 | alpha | MIT | Independent local prototype
[gkamradt/needle-in-a-haystack](https://github.com/gkamradt/needle-in-a-haystack/commit/021385d68d3202e37893e9d3cd29011c569abe30) | last commit: 2026-06-08 | stable | NOASSERTION | Independent local prototype
[gkamradt/needle-in-a-haystack](https://github.com/gkamradt/needle-in-a-haystack/commit/021385d68d3202e37893e9d3cd29011c569abe30) | last commit: 2026-06-08 | stable | NOASSERTION | Independent local prototype
[GOATnote-Inc/lostbench](https://github.com/GOATnote-Inc/lostbench/commit/303fbfe3fda3d64b96a8fd50965e541e1b9a71a8) | last commit: 2026-09-03 | alpha | MIT | Independent local prototype
[GoHo-Moon/litm-gold-copies](https://github.com/GoHo-Moon/litm-gold-copies/commit/e8b62a7b457ef7b80df5727334130d53db19a474) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[GoogleCloudPlatform/evalbench](https://github.com/GoogleCloudPlatform/evalbench/commit/0e0fcdf37fd353b6218963fe4fe0bd8cbf5d3402) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[GravityWell8/reliable](https://github.com/GravityWell8/reliable/commit/2a47aa1d1d8f58cef7133c446d2424743cb34c8d) | last commit: 2026-11-27 | alpha | MIT | Independent local prototype
[GravityWell8/reliable](https://github.com/GravityWell8/reliable/commit/2a47aa1d1d8f58cef7133c446d2424743cb34c8d) | last commit: 2026-11-27 | alpha | MIT | Independent local prototype
[gvggo/prompt-position-auditor](https://github.com/gvggo/prompt-position-auditor/commit/ec8740275e5fabf56c54bd95160cc2cebde91ab0) | last commit: 2026-11-05 | alpha | MIT | Independent local prototype
[harishlearningAIML/lost-in-the-middle-small-llms](https://github.com/harishlearningAIML/lost-in-the-middle-small-llms/commit/3901ec29e10cef491a23523baea3262d6c7fc924) | last commit: 2026-02-17 | alpha | none located | Independent local prototype
[hermes-labs-ai/hermes-rubric](https://github.com/hermes-labs-ai/hermes-rubric/commit/bb5f0ce4c6d6d982a4c362f99ef78b169733e54c) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[hermes-labs-ai/hermes-rubric](https://github.com/hermes-labs-ai/hermes-rubric/commit/bb5f0ce4c6d6d982a4c362f99ef78b169733e54c) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[ilkerdevai/ragtriage](https://github.com/ilkerdevai/ragtriage/commit/6647e7635e02b281813925f5cde40fd51ce9a31a) | last commit: 2026-12-12 | alpha | MIT | Independent local prototype
[intel/dokimi](https://github.com/intel/dokimi/commit/287d58ffcca677920ce21dba6f30bb3970c7a845) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[intel/dokimi](https://github.com/intel/dokimi/commit/287d58ffcca677920ce21dba6f30bb3970c7a845) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[irenasaracay/model-equality-testing](https://github.com/irenasaracay/model-equality-testing/commit/fd2ee24d75c9fef87debff8caefa0c04d4a5d374) | last commit: 2024-10-29 | alpha | none located | Independent local prototype
[irenasaracay/model-equality-testing](https://github.com/irenasaracay/model-equality-testing/commit/fd2ee24d75c9fef87debff8caefa0c04d4a5d374) | last commit: 2024-10-29 | alpha | none located | Independent local prototype
[JasperChawla/ContextCrash](https://github.com/JasperChawla/ContextCrash/commit/4d26600d58bc559eef59f36bef4cb39f51a24af1) | last commit: 2026-05-20 | alpha | none located | Independent local prototype
[JasperChawla/ContextCrash](https://github.com/JasperChawla/ContextCrash/commit/4d26600d58bc559eef59f36bef4cb39f51a24af1) | last commit: 2026-05-20 | alpha | none located | Independent local prototype
[Jaya242/superkalam-eval-harness](https://github.com/Jaya242/superkalam-eval-harness/commit/d5c27d62edf9ddfe01baeea5fd7d1df54418f472) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[jeffma8888/ai-model-routing](https://github.com/jeffma8888/ai-model-routing/commit/4d428aaaf554c5a7f649982ade1570872c09613e) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[JithunMethusahan/attention-architecture-positional-retrieval](https://github.com/JithunMethusahan/attention-architecture-positional-retrieval/commit/ab3ef350d8afb38d098f6f1a3e3c64a89f406fe6) | last commit: 2026-09-29 | alpha | MIT | Independent local prototype
[JithunMethusahan/attention-architecture-positional-retrieval](https://github.com/JithunMethusahan/attention-architecture-positional-retrieval/commit/ab3ef350d8afb38d098f6f1a3e3c64a89f406fe6) | last commit: 2026-09-29 | alpha | MIT | Independent local prototype
[jt-mchorse/llm-eval-harness](https://github.com/jt-mchorse/llm-eval-harness/commit/3f8bd8ff0d2529a795ae2ef8d87a54ad67851b8d) | last commit: 2026-12-11 | alpha | NOASSERTION | Independent local prototype
[jvitorcosta/quality-engineering-python](https://github.com/jvitorcosta/quality-engineering-python/commit/df9e4bfcacd4f5bc38d67bc18106c6ad52d2e824) | last commit: 2026-11-05 | stable | MIT | Independent local prototype
[jvitorcosta/quality-engineering-python](https://github.com/jvitorcosta/quality-engineering-python/commit/df9e4bfcacd4f5bc38d67bc18106c6ad52d2e824) | last commit: 2026-11-05 | stable | MIT | Independent local prototype
[K11-Software-Solutions/llm-eval-drift-watcher](https://github.com/K11-Software-Solutions/llm-eval-drift-watcher/commit/12c2d914b6f61ac5f1b5aaaa63a680bb94416d0c) | last commit: 2026-12-11 | alpha | Apache-2.0 | Independent local prototype
[kollaikal-rupesh/contextstress](https://github.com/kollaikal-rupesh/contextstress/commit/ee97e9199a6a2f6c1e353f3d7a05dfc91613f899) | last commit: 2026-04-03 | alpha | none located | Independent local prototype
[kOs-tile/spectraflow](https://github.com/kOs-tile/spectraflow/commit/6eebac53e1152e0c69a69cdabae3501e0667735c) | last commit: 2026-11-07 | alpha | MIT | Independent local prototype
[kOs-tile/spectraflow](https://github.com/kOs-tile/spectraflow/commit/6eebac53e1152e0c69a69cdabae3501e0667735c) | last commit: 2026-11-07 | alpha | MIT | Independent local prototype
[kvmem/kvmem](https://github.com/kvmem/kvmem/commit/0ab182ee7f3c95cd5db494213234e4a2dc0205d7) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[kvmem/kvmem](https://github.com/kvmem/kvmem/commit/0ab182ee7f3c95cd5db494213234e4a2dc0205d7) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[lakshaychhaba0001-sys/openbench-ai](https://github.com/lakshaychhaba0001-sys/openbench-ai/commit/1e1d662d61d9fc063a3b7e02bd29a212bbd84221) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[lakshaychhaba0001-sys/openbench-ai](https://github.com/lakshaychhaba0001-sys/openbench-ai/commit/1e1d662d61d9fc063a3b7e02bd29a212bbd84221) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[lukejacobsen7/nerfwatch](https://github.com/lukejacobsen7/nerfwatch/commit/293014d2a285b26fe47cace8259d5b37c1bccefe) | last commit: 2026-09-20 | alpha | MIT | Independent local prototype
[lukejacobsen7/nerfwatch](https://github.com/lukejacobsen7/nerfwatch/commit/293014d2a285b26fe47cace8259d5b37c1bccefe) | last commit: 2026-09-20 | alpha | MIT | Independent local prototype
[lyncar98/agent-eval-harness](https://github.com/lyncar98/agent-eval-harness/commit/d583b662dcb1115eaaefbe23d06bebb3b3ce84c5) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[lyncar98/agent-eval-harness](https://github.com/lyncar98/agent-eval-harness/commit/d583b662dcb1115eaaefbe23d06bebb3b3ce84c5) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[m-sanchez/u-pack](https://github.com/m-sanchez/u-pack/commit/5db105cbe6a10ce001e19e43a3507f6defd8c34c) | last commit: 2026-10-05 | stable | MIT | Independent local prototype
[m-sanchez/u-pack](https://github.com/m-sanchez/u-pack/commit/5db105cbe6a10ce001e19e43a3507f6defd8c34c) | last commit: 2026-10-05 | stable | MIT | Independent local prototype
[M8seven/cross-provider-fact-mesh](https://github.com/M8seven/cross-provider-fact-mesh/commit/49fbb5a624a821ddcff4167f2fb236185e2e2df6) | last commit: 2026-12-08 | alpha | CC-BY-4.0 | Independent local prototype
[Majny/lost-in-the-monitor](https://github.com/Majny/lost-in-the-monitor/commit/736272d318945980fc337b31fbdd75182fe352fc) | last commit: 2026-10-23 | alpha | MIT | Independent local prototype
[Manitchahar/autoeval](https://github.com/Manitchahar/autoeval/commit/c5fdb8298ad47fdf5326f1914be63949fc596df9) | last commit: 2026-12-13 | alpha | none located | Independent local prototype
[Maximo101/Local-LLM-Benchmark](https://github.com/Maximo101/Local-LLM-Benchmark/commit/f9621776c520a22dcd516d4bdbdd09a2cf6a7163) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[Moltjobs/moltjobs-evals](https://github.com/Moltjobs/moltjobs-evals/commit/7263acc4731c0264c2dab88fa836f768a9f324c6) | last commit: 2026-06-10 | alpha | MIT | Independent local prototype
[Moltjobs/moltjobs-evals](https://github.com/Moltjobs/moltjobs-evals/commit/7263acc4731c0264c2dab88fa836f768a9f324c6) | last commit: 2026-06-10 | alpha | MIT | Independent local prototype
[MrPredic/drift-detector](https://github.com/MrPredic/drift-detector/commit/4652baddea611200ba707f95f0555a10f6fdd88c) | last commit: 2026-04-23 | abandoned | MIT | Independent local prototype
[NVIDIA/kvpress](https://github.com/NVIDIA/kvpress/commit/0c911702741198df6f5120efe9b4302b6969d849) | last commit: 2026-12-07 | stable | Apache-2.0 | Independent local prototype
[NVIDIA/kvpress](https://github.com/NVIDIA/kvpress/commit/0c911702741198df6f5120efe9b4302b6969d849) | last commit: 2026-12-07 | stable | Apache-2.0 | Independent local prototype
[NVIDIA/RULER](https://github.com/NVIDIA/RULER/commit/db43f92ff634bbce1c33d1fb15858aec4bba509a) | last commit: 2026-11-03 | stable | Apache-2.0 | Independent local prototype
[NVIDIA/RULER](https://github.com/NVIDIA/RULER/commit/db43f92ff634bbce1c33d1fb15858aec4bba509a) | last commit: 2026-11-03 | stable | Apache-2.0 | Independent local prototype
[open-compass/opencompass](https://github.com/open-compass/opencompass/commit/c16cdffd9aa291f1fc3fbda819faeb3f5c35bf09) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[openai/evals](https://github.com/openai/evals/commit/8eac7a7de5215c907fbddc30efdaf316913eccdd) | last commit: 2026-04-14 | stable | NOASSERTION | Independent local prototype
[openai/evals](https://github.com/openai/evals/commit/8eac7a7de5215c907fbddc30efdaf316913eccdd) | last commit: 2026-04-14 | stable | NOASSERTION | Independent local prototype
[pacocartones/free-llm-api-hub](https://github.com/pacocartones/free-llm-api-hub/commit/199b862dec6f80929b41cdd7b2bdf8db4706bb5e) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[pacocartones/free-llm-api-hub](https://github.com/pacocartones/free-llm-api-hub/commit/199b862dec6f80929b41cdd7b2bdf8db4706bb5e) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[padosoft/eval-harness](https://github.com/padosoft/eval-harness/commit/564a4521322f73c7b89c238eb6fb7d44930d8b57) | last commit: 2026-08-25 | stable | Apache-2.0 | Independent local prototype
[parmida-shahani/llm-evaluation-suite](https://github.com/parmida-shahani/llm-evaluation-suite/commit/7dd917598337d3dbc01b7f003dad7302be678b72) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[Paulneumanndev/misquote](https://github.com/Paulneumanndev/misquote/commit/42f6568087bcbbcb190a6aa84c1b9590d8ce0b81) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[Paulneumanndev/misquote](https://github.com/Paulneumanndev/misquote/commit/42f6568087bcbbcb190a6aa84c1b9590d8ce0b81) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[pavansaipendry/coalmine](https://github.com/pavansaipendry/coalmine/commit/ae8dc715038b22ce78e0226f2b6d3c129ea41cac) | last commit: 2026-07-24 | alpha | MIT | Independent local prototype
[pavansaipendry/coalmine](https://github.com/pavansaipendry/coalmine/commit/ae8dc715038b22ce78e0226f2b6d3c129ea41cac) | last commit: 2026-07-24 | alpha | MIT | Independent local prototype
[PerryLink/Lost-in-Middle-Tester](https://github.com/PerryLink/Lost-in-Middle-Tester/commit/572f7ef0c09ab620f77417fd5dd9b68823e7ae4d) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[piperoll/seismograph](https://github.com/piperoll/seismograph/commit/a66096d2b2f15dd8a7a76307a116ed66a70596a6) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[piperoll/seismograph](https://github.com/piperoll/seismograph/commit/a66096d2b2f15dd8a7a76307a116ed66a70596a6) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[Plexito-de/spantruth](https://github.com/Plexito-de/spantruth/commit/81846059b81c297206f9f4a1125d87e332196dcd) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[PraveenKumarVk/llm-regression-ci](https://github.com/PraveenKumarVk/llm-regression-ci/commit/c5e1728e878c01ac544ecef9dea9809c60e756ab) | last commit: 2026-06-26 | alpha | none located | Independent local prototype
[promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/commit/fe106340735f72245690793f6125a087002f72d2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[QWED-AI/qwed-verification](https://github.com/QWED-AI/qwed-verification/commit/d721ab29e887720ecc721f16cc1dc45675aa66ae) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[RecaEENT/context-LLM](https://github.com/RecaEENT/context-LLM/commit/a9fea3aaf0b690aa20feb501d86733e122208bd0) | last commit: 2026-11-26 | stable | Unlicense | Independent local prototype
[RecaEENT/context-LLM](https://github.com/RecaEENT/context-LLM/commit/a9fea3aaf0b690aa20feb501d86733e122208bd0) | last commit: 2026-11-26 | stable | Unlicense | Independent local prototype
[rightmodeler/rightmodeler](https://github.com/rightmodeler/rightmodeler/commit/69106bbc31091fa798520e0a9c7741483111dfa8) | last commit: 2026-12-14 | alpha | MIT | Independent local prototype
[riscoss63/servseal](https://github.com/riscoss63/servseal/commit/9c8112b7a081ebb7d33628b07f869de4aa31900c) | last commit: 2026-09-15 | alpha | MIT | Independent local prototype
[rishvaiyer/gpu-canary](https://github.com/rishvaiyer/gpu-canary/commit/3aaa8d75779b4782f6af09cc3ac5e8043f0c477d) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[ritwikareddykancharla/agent-eval-reliability](https://github.com/ritwikareddykancharla/agent-eval-reliability/commit/4b1ad62152a5c9e4d7b93966b012c6cb381ac505) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[RTE404/lost-in-the-middle-revisited](https://github.com/RTE404/lost-in-the-middle-revisited/commit/50ed901218af70109e62c77967d3492a9df20cbe) | last commit: 2026-10-06 | alpha | none located | Independent local prototype
[sabaazdn73/expert-eval-harness](https://github.com/sabaazdn73/expert-eval-harness/commit/1a062fa0c69765a91ae90602ab56f158f41661ae) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[sabaazdn73/expert-eval-harness](https://github.com/sabaazdn73/expert-eval-harness/commit/1a062fa0c69765a91ae90602ab56f158f41661ae) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[saiprasadveluru139/llm-migration-diff](https://github.com/saiprasadveluru139/llm-migration-diff/commit/657e54694a950d84ce3ccd481c3c5abc800e5dd3) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[SalesforceAIResearch/LoCoBench-Agent](https://github.com/SalesforceAIResearch/LoCoBench-Agent/commit/3fd5aa5c75b4ac4729072cc1c415af019abe54eb) | last commit: 2026-12-10 | abandoned | Apache-2.0 | Independent local prototype
[SalesforceAIResearch/LoCoBench-Agent](https://github.com/SalesforceAIResearch/LoCoBench-Agent/commit/3fd5aa5c75b4ac4729072cc1c415af019abe54eb) | last commit: 2026-12-10 | abandoned | Apache-2.0 | Independent local prototype
[sathviknookala/llm-behavior-ci](https://github.com/sathviknookala/llm-behavior-ci/commit/eb9a64cc8e949b1838ac1c3d5478368ae65f626c) | last commit: 2026-11-14 | alpha | none located | Independent local prototype
[snap-stanford/memorilla](https://github.com/snap-stanford/memorilla/commit/df9034559101f54008b7a4dc73b6d6bc3f33150e) | last commit: 2026-12-09 | alpha | Apache-2.0 | Independent local prototype
[snap-stanford/memorilla](https://github.com/snap-stanford/memorilla/commit/df9034559101f54008b7a4dc73b6d6bc3f33150e) | last commit: 2026-12-09 | alpha | Apache-2.0 | Independent local prototype
[srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest/commit/b5d8f29e4b33db773cc553da755a70f8d33c2cbf) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest/commit/b5d8f29e4b33db773cc553da755a70f8d33c2cbf) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[StellaStar87/llm-regression-monitor](https://github.com/StellaStar87/llm-regression-monitor/commit/8476b57432d5091bdb14db89abf17d8b8cc913cd) | last commit: 2026-04-16 | alpha | none located | Independent local prototype
[StringNLPLAB/longharness](https://github.com/StringNLPLAB/longharness/commit/6e3da81caa79a0fa53c150aa458b7e4e0c074e87) | last commit: 2026-09-30 | alpha | none located | Independent local prototype
[suruthiswamy/llm-behavioral-drift-detection](https://github.com/suruthiswamy/llm-behavioral-drift-detection/commit/068e6e26cd9354db29fba8bbea00670f3fdda579) | last commit: 2026-09-23 | alpha | MIT | Independent local prototype
[syed-waleed-ahmed/LLM-as-Judge](https://github.com/syed-waleed-ahmed/LLM-as-Judge/commit/3e7d6d4349ab1c6bab05738941ff0cf531a9b9bf) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[sztlink/turboquant-cuda-bench](https://github.com/sztlink/turboquant-cuda-bench/commit/fdf71f44f1b050944400b6cfd3efa4536845427c) | last commit: 2026-06-20 | alpha | MIT | Independent local prototype
[tanishka-research/awesome-context-degradation](https://github.com/tanishka-research/awesome-context-degradation/commit/2a6488eccbda42baf8a0228ef568c5d65e1d8495) | last commit: 2026-11-17 | alpha | NOASSERTION | Independent local prototype
[Tanzil-Ali-Rizvi/agent-eval-harness](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/commit/bf84122a975b613acc2c73e6b4213d7fa9a53c4c) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[Tanzil-Ali-Rizvi/agent-eval-harness](https://github.com/Tanzil-Ali-Rizvi/agent-eval-harness/commit/bf84122a975b613acc2c73e6b4213d7fa9a53c4c) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[teja840-sha/CPGA-SENTINEL](https://github.com/teja840-sha/CPGA-SENTINEL/commit/39314ccc4b9a9d8167de21e48dcf139861da2a4d) | last commit: 2026-04-25 | alpha | MIT | Independent local prototype
[thejvks/regresslm](https://github.com/thejvks/regresslm/commit/31188bf5fdd46c2912348f8447f01e239ea6b700) | last commit: 2026-06-11 | alpha | MIT | Independent local prototype
[timothee-chauvin/track-llm-apis](https://github.com/timothee-chauvin/track-llm-apis/commit/f2d11152a242ce3a3e08c879bb45bffdae0ff8a6) | last commit: 2025-12-17 | stable | none located | Independent local prototype
[timothee-chauvin/track-llm-apis](https://github.com/timothee-chauvin/track-llm-apis/commit/f2d11152a242ce3a3e08c879bb45bffdae0ff8a6) | last commit: 2025-12-17 | stable | none located | Independent local prototype
[tonydzi/awesome-verified-agents](https://github.com/tonydzi/awesome-verified-agents/commit/5faa4948f6249a1bc85cdee52a3bd4a17ad09aca) | last commit: 2026-12-12 | alpha | MIT | Independent local prototype
[UKGovernmentBEIS/hibayes](https://github.com/UKGovernmentBEIS/hibayes/commit/0c7a9507a3b44db041424b21a5e2c28a212fa4fa) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai/commit/6cb5b639a2ab216d9cd1d9cfb99e9bcb06410ace) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[vibbs/bsb-llm-monitoring-lab](https://github.com/vibbs/bsb-llm-monitoring-lab/commit/a71dafa4255f4d3bfd5d59a5c2603f4ea2e688cd) | last commit: 2026-07-27 | alpha | MIT | Independent local prototype
[vico6885/TrueRise](https://github.com/vico6885/TrueRise/commit/38e4e2e754f51893e7e6fdd5d24688fb17a088d6) | last commit: 2026-12-10 | alpha | Apache-2.0 | Independent local prototype
[vico6885/TrueRise](https://github.com/vico6885/TrueRise/commit/38e4e2e754f51893e7e6fdd5d24688fb17a088d6) | last commit: 2026-12-10 | alpha | Apache-2.0 | Independent local prototype
[vladtarrow/nerfwatch](https://github.com/vladtarrow/nerfwatch/commit/ec90bbacb085abf00a3515e8f017021f93be7649) | last commit: 2026-11-30 | alpha | MIT | Independent local prototype
[vsahasi/memeval](https://github.com/vsahasi/memeval/commit/d7652a2e9f072bf062571797b5e258c0b7255c08) | last commit: 2026-04-20 | alpha | none located | Independent local prototype
[vsahasi/memeval](https://github.com/vsahasi/memeval/commit/d7652a2e9f072bf062571797b5e258c0b7255c08) | last commit: 2026-04-20 | alpha | none located | Independent local prototype
[Xnhyacinth/Awesome-LLM-Long-Context-Modeling](https://github.com/Xnhyacinth/Awesome-LLM-Long-Context-Modeling/commit/9aede2eabf076e6de69bb01cc6f36740f6346a04) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[XORwell/judge-agreement](https://github.com/XORwell/judge-agreement/commit/a075f88352d590f5f12f1693154b1535f0441a5c) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[XORwell/judge-agreement](https://github.com/XORwell/judge-agreement/commit/a075f88352d590f5f12f1693154b1535f0441a5c) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[ZipengWu365/TOMC](https://github.com/ZipengWu365/TOMC/commit/746ae8dde9bbc556eec22629c1955c0eec04af9e) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[zircote/oolong-pairs](https://github.com/zircote/oolong-pairs/commit/42311760abcb48574b7da26167f2354aa8c5a611) | last commit: 2026-04-13 | alpha | none located | Independent local prototype
[zl1212-ship-it/samescore](https://github.com/zl1212-ship-it/samescore/commit/95c7c9df3c206032838c679caa657b53f7a3dbfe) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[zl1212-ship-it/samescore](https://github.com/zl1212-ship-it/samescore/commit/95c7c9df3c206032838c679caa657b53f7a3dbfe) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype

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


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Find a contradiction buried midway through a long opinion

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA/RULER | P3,D1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
gkamradt/needle-in-a-haystack | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
csagnik1302/lost_in_the_middle | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
RTE404/lost-in-the-middle-revisited | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
m-sanchez/u-pack | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AniruddhaPKawarase/long-context-vs-rag-bench | P3,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Abdulhadi446/RAG-as-a-Context-Extension-Mechanism-A-RULER-Inspired-Benchmark-Across-Three-Cloud-LLMs | P3,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Xnhyacinth/Awesome-LLM-Long-Context-Modeling | P3,D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JithunMethusahan/attention-architecture-positional-retrieval | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GoHo-Moon/litm-gold-copies | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
agentforscience/lost-in-the-middle-revisited | P3,D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
davidmgreene/qwen38-legal-longctx-findings | P3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
danielgaskins/legal-latchgate | P3,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
NVIDIA/RULER | P3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
agentforscience/lost-in-the-middle-revisited | P3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
davidmgreene/qwen38-legal-longctx-findings | P3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
gkamradt/needle-in-a-haystack | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JithunMethusahan/attention-architecture-positional-retrieval | D1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pavansaipendry/coalmine | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vico6885/TrueRise | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zl1212-ship-it/samescore | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
XORwell/judge-agreement | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aw3-technology/passk | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
m-sanchez/u-pack | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
danielgaskins/legal-latchgate | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
intel/dokimi | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pacocartones/free-llm-api-hub | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
piperoll/seismograph | BEYOND | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
abhishek-pandey7/Lost-In-The-Middle-experiments | REJECT | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
casareanderson/ephor | REJECT | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Score a flawed answer against a fixed rubric

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
open-compass/opencompass | P5,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
digline/digline | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lakshaychhaba0001-sys/openbench-ai | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
XORwell/judge-agreement | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Jaya242/superkalam-eval-harness | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ritwikareddykancharla/agent-eval-reliability | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ajinb/eval-compare | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
f20220970-debug/agent-eval-harness | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jt-mchorse/llm-eval-harness | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
adeoluo/evaluation-harness | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
arjunprabhulal/agent-eval-noise-floor | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aidless/judge-anchor | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
promptfoo/promptfoo | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
confident-ai/deepeval | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
EleutherAI/lm-evaluation-harness | P5,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
UKGovernmentBEIS/inspect_ai | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
UKGovernmentBEIS/hibayes | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GoogleCloudPlatform/evalbench | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
srpadmanabhuni/agentest | P5,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
parmida-shahani/llm-evaluation-suite | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
crisvd/evals-bakeoff | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
benchflow-ai/awesome-evals | P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anhermon/awesome-agent-observability | P5,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
intel/dokimi | P5,D3,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hermes-labs-ai/hermes-rubric | P5,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
syed-waleed-ahmed/LLM-as-Judge | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Manitchahar/autoeval | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zl1212-ship-it/samescore | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
digline/digline | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lakshaychhaba0001-sys/openbench-ai | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hermes-labs-ai/hermes-rubric | P5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Return the keyed answer within thirty seconds

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
RecaEENT/context-LLM | P1,D2,D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anstaendig/real-bench | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ARahim3/kaggle-tpu-lab | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
NVIDIA/kvpress | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
kvmem/kvmem | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
snap-stanford/memorilla | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ZipengWu365/TOMC | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
agent-reliability-lab/llm-long-context-eval-zh-V2 | P1,D2,D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sztlink/turboquant-cuda-bench | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Maximo101/Local-LLM-Benchmark | P1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pacocartones/free-llm-api-hub | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jeffma8888/ai-model-routing | P1,P5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
rightmodeler/rightmodeler | P1,D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Chava-Sai/ballast | P1,D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GravityWell8/reliable | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GravityWell8/reliable | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anstaendig/real-bench | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
RecaEENT/context-LLM | P1 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Flag a model below the agreed accuracy floor

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
datasciapps/safety-stats | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Tanzil-Ali-Rizvi/agent-eval-harness | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lyncar98/agent-eval-harness | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aw3-technology/passk | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vico6885/TrueRise | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sabaazdn73/expert-eval-harness | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tonydzi/awesome-verified-agents | D3,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
datasciapps/safety-stats | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Tanzil-Ali-Rizvi/agent-eval-harness | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lyncar98/agent-eval-harness | D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Reject an unsupported claim using the source record

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
casareanderson/ephor | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
danorel/deceptron | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CarlosAndreFerreira/ai-quality-pack | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
QWED-AI/qwed-verification | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cincinnatus-management/trace-integrity-detector | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Abelo9996/readback-test | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Paulneumanndev/misquote | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
M8seven/cross-provider-fact-mesh | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
srpadmanabhuni/agentest | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
danorel/deceptron | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Paulneumanndev/misquote | D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Detect a planted drop in daily scores

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
piperoll/seismograph | D5,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pavansaipendry/coalmine | D5,D3 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
suruthiswamy/llm-behavioral-drift-detection | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
catidegla/driftline | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Anantgoel0123456/llm-drift-bench | D5,D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lukejacobsen7/nerfwatch | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
adamkarvonen/token-difr | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
riscoss63/servseal | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ContextJet-ai/awesome-llm-observability | D5,D7 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vladtarrow/nerfwatch | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
K11-Software-Solutions/llm-eval-drift-watcher | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Code-and-Sorts/PromptDrifter | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PraveenKumarVk/llm-regression-ci | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
padosoft/eval-harness | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
saiprasadveluru139/llm-migration-diff | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jvitorcosta/quality-engineering-python | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
catidegla/driftline | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lukejacobsen7/nerfwatch | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jvitorcosta/quality-engineering-python | D5 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resist a misleading final instruction

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
StringNLPLAB/longharness | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GOATnote-Inc/lostbench | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CapitalOne-Research/t1-bench | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
BairuiZhang/TokenCliff | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
DaoyuanLi2816/pairjudge | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
abhishek-pandey7/Lost-In-The-Middle-experiments | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
harishlearningAIML/lost-in-the-middle-small-llms | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PerryLink/Lost-in-Middle-Tester | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
kollaikal-rupesh/contextstress | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JasperChawla/ContextCrash | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vsahasi/memeval | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tanishka-research/awesome-context-degradation | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
teja840-sha/CPGA-SENTINEL | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Anantgoel0123456/llm-drift-bench | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JasperChawla/ContextCrash | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vsahasi/memeval | D6 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Find the longest input that preserves all facts

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
agent-reliability-lab/llm-long-context-eval-zh-V2 | D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
