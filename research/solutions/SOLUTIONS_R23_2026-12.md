# R23 · Sort failures before assigning another worker

[R23 · #420](https://github.com/someonee12345678-hue/Opencode-/issues/420) · [Research map](https://github.com/someonee12345678-hue/Opencode-/issues/411) · **13 December 2026 UTC** is the read date for every linked source and repository below.

**Count one incident once.** A retry can produce a second log without producing a new cause. Separate what failed, what the job needed, and whether the agent accomplished the task. Keep expensive judges off startup failures.

The ratings estimate what each option adds to plain ChatGPT, Claude, Gemini or DeepSeek on the same public task. A **win** adds a check or action chat cannot perform alone. **Toolbox** means useful with limits. **Loser** means unsuitable here. High or medium rates the evidence for that judgment. No head-to-head model test or paid call was run.

## N21 · A cheap classification pipeline

| Evidence | What to take | Local decision |
|---|---|---|
| [MAST](https://arxiv.org/abs/2503.13657) | Fourteen modes grouped under system design, inter-agent misalignment and task verification. These are agent behaviors. | Map a missing requirement to design, contradictory handoff to coordination and untested completion to verification. **Toolbox/high**. |
| [CI study of unrelated failures](https://link.springer.com/article/10.1007/s10664-026-10874-8) | Across 77,354 failures in seven projects the authors distinguish failures unrelated to the patch. Their analysis includes 371 unrelated failures. | Compare the same test on base and head before blaming the builder. A red base, a flaky repeat and a regression need different responses. **Win/high**. |
| [GitHub troubleshooting](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows) and [run logs](https://docs.github.com/en/actions/monitoring-and-troubleshooting-workflows/monitoring-workflows/using-workflow-run-logs) | Job creation, runner environment, billing, individual steps and diagnostics provide observable evidence. | Start with status and job count, then failed step and sanitized message. A skipped workflow needs a separate reason. **Win/high**. |
| Jenkins Build Failure Analyzer | Known patterns and cause metadata are reusable as a design. | Use ordered standard-library patterns and dated fixtures. No Jenkins deployment needed. **Toolbox/high**. |
| [SWE-bench](https://arxiv.org/abs/2310.06770) and [HarnessTax](https://arxiv.org/abs/2612.05657) | Issue-level executable outcomes and harness-sensitive cost answer different questions. | Preserve failing and passing tests, total tokens including repairs and attempts per success. A model score cannot replace the outcome. **Toolbox/medium**. |

### Reproducible week and escalation

Use the [B6 week](../muse/B6_AUDITS_AND_REVIEWS_2026-12-12.md#failed-runs) as a fixture. There were 24 sparse import failures, two revert failures and 39 empty failed PR test runs. They require three different fixes. Do not train on an assumption that every empty run needs a code change.

1. Ingest repository, run ID, attempt, workflow revision, event, job count, failing step, timing, worker class, result and redacted error code. Without job evidence use startup, approval, cancellation, empty or unknown. With jobs, classify policy or permission, authentication, missing dependency, oversize, quota, timeout, infrastructure, assertion or wrong outcome. Keep secondary tags. Store evidence pointers and rule version.
2. Deduplicate delivery by run and attempt. Group repeats by repository, workflow, step and normalized cause, excluding timestamps and identifiers. Count distinct failed jobs or heads, not identical log lines or repeated deliveries. A case that waits for a quota reset should not burn three retries.
3. First failure gets the cheapest eligible recovery. Retry once only for a transient failure. At the third independent occurrence within seven days, upsert one escalation with examples, first and last seen, responsible check and safe fallback. Do not issue the same unchanged task again. Alert immediately on a stalled lane, evidence of disclosure or red main, without waiting for three.
4. Reclassify the entire week with the final rules. Keep unknown and disagreements visible. On synthetic or redacted public traces only, let a small local classifier suggest among remaining categories with an abstain option. Calibrate on separately labeled examples by task kind, publish missed failures, false alarms and coverage, and never use a session grader to invent a log cause. Test duplicate event, two retries of one run, three distinct failures and resolution followed by recurrence.

## N20 · Is this job ready?

[GitHub runner labels](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/use-in-a-workflow) require a runner to match all selected capabilities. [Hosted images](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) constrain installed tools and resources. The [existing needs check](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_job_fit.py#L75-L200) and [scan](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_fit_scan.py#L246-L287) need an actual scheduled invocation. [R12](SOLUTIONS_R12_2026-12.md) reproduces a second failure. Eleven of sixteen job-fit tests errored when the model inventory existed beside apccs in a different format. All sixteen passed in the isolated export.

Three tools check different parts of the decision. **skill-preflight** compares script behavior with declared privileges before installation. **Shipgate** binds changes in observed capabilities to the revision and records gaps. **capability-router** checks remaining service capacity before ranking candidates. Apply them in that order as design ideas, then run a minimal tool check on the selected worker. A valid declaration alone cannot prove working capacity.

| Job and fixture | Decision before assignment | Fit versus chat |
|---|---|---|
| Installed tools, eligible model, adequate context and no protected writes | READY. Attach exact acceptance commands. Unknown optional measurement stays unknown. | Win/high, no model needed |
| Oversized prompt or missing harness with a permitted installer | SETUP. Split or prepare in isolation, then run the check again. | Win/high, laptop or runner |
| Network needed on an offline worker or below-floor measured capability | GAP for this worker. Recheck the next approved free worker, preserving the same restrictions. | Win/high, dispatcher |
| Required owner grant absent | OWNER. Ask for the named permission only. If the inventory was unreadable report NOT CHECKED and probe safely before any privileged operation. | Win/high, phone receives one card |

## N15 · What Gavel-1 can grade

The [10 December announcement](https://grafana.com/blog/introducing-gavel-1/) identifies the 27B model as a Grafana Cloud private preview. Exclude it from free routes. The [publisher collection](https://huggingface.co/collections/grafanalabs/gavel-1-6b06a4fbe8d0a1af253a26f7), [model listing](https://huggingface.co/api/models?author=grafanalabs&search=gavel) and two cards identify the open checkpoints. The figures below come from those cards. At a pass probability of at least 0.5, false passes remain a practical problem.

| Model | Weights and reference environment | Reported held-out results | Decision |
|---|---|---|---|
| [grafanalabs/gavel-1-flash](https://huggingface.co/grafanalabs/gavel-1-flash) | Apache 2.0, 4.67B including vision encoder, marketed as 5B. BF16, Python 3.12+, 24 GB CUDA GPU. | JudgeBench 64.2. Passed 27% of bad sessions, failed 9% of good ones. Accepted 13 of 42 superficially complete answers. | **Toolbox/high** for ranking on existing compatible hardware. No paid hosting. |
| [grafanalabs/gavel-1-nano](https://huggingface.co/grafanalabs/gavel-1-nano) | Apache 2.0, 2.21B including vision encoder. BF16 with FP32 readout, Python 3.12+, 12 GB CUDA GPU. | JudgeBench 37.7. Passed 45% of bad sessions, failed 17% of good ones. Accepted 31 of those 42. | **Loser/high** as a gate. At most a shadow experiment on an existing GPU. |

Both read one session of requests, answers, calls and results up to 32,768 text tokens. They output fail, partial and pass probabilities without prose, evidence spans or a reason. The score is good sessions passed minus bad sessions passed, in percentage points. The 538-session synthetic test set is internal. These are publisher results, not reproduced here. Free weights do not establish free hosted inference. Neither reference configuration fits a standard CPU Actions job or a verified phone/laptop setup. Model execution **NOT CHECKED**. Start with zero-model evidence tests. A Gavel adapter could rank reviews, but it cannot provide the item list expected by [the current judge interface](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_donecheck.py#L235-L281).

## Repository evidence

Each row links to the project and the material checked. Dates in the table are GitHub push dates. The [ledger](../solutions/REPO_LEDGER_2026-12.csv) records the full timestamps and API requests. A push shows activity. Support may still be limited. No release means no published release returned.

| Need | Project · licence | Pushed · stars | Release | Evidence | Decision · added value over chat · reason |
|---|---|---|---|---|---|
| N21 | [jenkinsci/build-failure-analyzer-plugin](https://github.com/jenkinsci/build-failure-analyzer-plugin) · [MIT](https://github.com/jenkinsci/build-failure-analyzer-plugin/blob/master/LICENSE) | 2026-08-09 · 79 | [3.889.vda_d3b_30435fc](https://github.com/jenkinsci/build-failure-analyzer-plugin/releases/tag/3.889.vda_d3b_30435fc) | [README](https://github.com/jenkinsci/build-failure-analyzer-plugin/blob/master/README.md) · [`dad3b304`](https://github.com/jenkinsci/build-failure-analyzer-plugin/commit/dad3b30435fc99e351dc814fb66c876f928f25da) [FailureCause.java](https://github.com/jenkinsci/build-failure-analyzer-plugin/blob/dad3b30435fc99e351dc814fb66c876f928f25da/src/main/java/com/sonyericsson/jenkins/plugins/bfa/model/FailureCause.java) | Copy idea · toolbox/high. Use named patterns and evidence groups in the existing processor. |
| N15 | [bigcode-project/bigcode-evaluation-harness](https://github.com/bigcode-project/bigcode-evaluation-harness) · [Apache-2.0](https://github.com/bigcode-project/bigcode-evaluation-harness/blob/main/LICENSE) | 2025-07-22 · 1,063 | [v0.1.0](https://github.com/bigcode-project/bigcode-evaluation-harness/releases/tag/v0.1.0) | [README](https://github.com/bigcode-project/bigcode-evaluation-harness/blob/main/README.md) · [`8fc5bae6`](https://github.com/bigcode-project/bigcode-evaluation-harness/commit/8fc5bae6479c4fbbb28c3f8b644f6a15b3f3b5bd) [evaluator.py](https://github.com/bigcode-project/bigcode-evaluation-harness/blob/8fc5bae6479c4fbbb28c3f8b644f6a15b3f3b5bd/bigcode_eval/evaluator.py) | Reject · loser/high. Pre-2026 background. Code generation evaluation is a different job from grading a session. |
| N20 | [yashere69/skill-preflight](https://github.com/yashere69/skill-preflight) · [MIT](https://github.com/yashere69/skill-preflight/blob/main/LICENSE) | 2026-11-17 · 0 | [v0.3.1](https://github.com/yashere69/skill-preflight/releases/tag/v0.3.1) | [README](https://github.com/yashere69/skill-preflight/blob/main/README.md) · [`dbdc7197`](https://github.com/yashere69/skill-preflight/commit/dbdc71971c1b39ab570cbac230a6422a0aa3efa0) [SKILL.md](https://github.com/yashere69/skill-preflight/blob/dbdc71971c1b39ab570cbac230a6422a0aa3efa0/examples/skills/csv-summary/SKILL.md), [summarise.py](https://github.com/yashere69/skill-preflight/blob/dbdc71971c1b39ab570cbac230a6422a0aa3efa0/examples/skills/csv-summary/scripts/summarise.py), [capabilities.py](https://github.com/yashere69/skill-preflight/blob/dbdc71971c1b39ab570cbac230a6422a0aa3efa0/src/skill_preflight/capabilities.py), [model.py](https://github.com/yashere69/skill-preflight/blob/dbdc71971c1b39ab570cbac230a6422a0aa3efa0/src/skill_preflight/model.py) | Copy idea · win/high. Check observed capabilities against the task and declared tools before dispatch. Static evidence needs a live tool probe. |
| N20 | [ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate) · [Apache-2.0](https://github.com/ThreeMoonsLab/agents-shipgate/blob/main/LICENSE) | 2026-12-13 · 87 | [v1.3.0](https://github.com/ThreeMoonsLab/agents-shipgate/releases/tag/v1.3.0) | [README](https://github.com/ThreeMoonsLab/agents-shipgate/blob/main/README.md) · [`f588282c`](https://github.com/ThreeMoonsLab/agents-shipgate/commit/f588282c31faf33a463b5e5a5b2160659377f702) [attestation-schema.v0.4.json](https://github.com/ThreeMoonsLab/agents-shipgate/blob/f588282c31faf33a463b5e5a5b2160659377f702/docs/attestation-schema.v0.4.json), [capability_attestation.py](https://github.com/ThreeMoonsLab/agents-shipgate/blob/f588282c31faf33a463b5e5a5b2160659377f702/src/agents_shipgate/core/capability_attestation.py) | Copy idea · win/high. Preserve gaps in measured capability coverage and invalidate stale evidence after a change. |
| N20 | [impactaky/capability-router](https://github.com/impactaky/capability-router) · [MIT](https://github.com/impactaky/capability-router/blob/main/LICENSE) | 2026-10-19 · 0 | No release | [README](https://github.com/impactaky/capability-router/blob/main/README.md) · [`abd13719`](https://github.com/impactaky/capability-router/commit/abd13719a28d6c5e7051105d9bbb6495cfedb8ef) [check-routing.md](https://github.com/impactaky/capability-router/blob/abd13719a28d6c5e7051105d9bbb6495cfedb8ef/docs/check-routing.md), [availability.py](https://github.com/impactaky/capability-router/blob/abd13719a28d6c5e7051105d9bbb6495cfedb8ef/src/capability_router/availability.py), [scoring.py](https://github.com/impactaky/capability-router/blob/abd13719a28d6c5e7051105d9bbb6495cfedb8ef/src/capability_router/scoring.py) | Copy idea · win/high. Filter exhausted services before ranking. Never relax route restrictions when capacity runs out. |

## Beyond what was asked

Compare causes before and after a change using failures per 100 eligible runs. A quiet week with no dispatched jobs is missing coverage. Show the denominator and the count never started.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[bigcode-project/bigcode-evaluation-harness](https://github.com/bigcode-project/bigcode-evaluation-harness/commit/8fc5bae6479c4fbbb28c3f8b644f6a15b3f3b5bd) | last commit: 2025-07-22 | alpha | Apache-2.0 | Independent local prototype
[impactaky/capability-router](https://github.com/impactaky/capability-router/commit/abd13719a28d6c5e7051105d9bbb6495cfedb8ef) | last commit: 2026-10-19 | alpha | MIT | Independent local prototype
[jenkinsci/build-failure-analyzer-plugin](https://github.com/jenkinsci/build-failure-analyzer-plugin/commit/dad3b30435fc99e351dc814fb66c876f928f25da) | last commit: 2026-08-08 | stable | MIT | Independent local prototype
[ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate/commit/f588282c31faf33a463b5e5a5b2160659377f702) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[yashere69/skill-preflight](https://github.com/yashere69/skill-preflight/commit/dbdc71971c1b39ab570cbac230a6422a0aa3efa0) | last commit: 2026-11-17 | alpha | MIT | Independent local prototype

## Build first

1. **N20 → [#399](https://github.com/someonee12345678-hue/apccs/issues/399) and [#416](https://github.com/someonee12345678-hue/apccs/issues/416).** Test the real launch path with a fake missing tool and an eligible backup.
2. **N21 → [#398](https://github.com/someonee12345678-hue/apccs/issues/398).** Persist the repeat key and prove that the third independent failure creates one escalation.
3. **N15 and N21 → [#420](https://github.com/someonee12345678-hue/apccs/issues/420) and [#372](https://github.com/someonee12345678-hue/apccs/issues/372).** Add rule-based weekly replay and a human-labeled shadow set before any grader can affect a decision.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Assign a failed job to the right repair path

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
jenkinsci/build-failure-analyzer-plugin | N21 | Chat can propose steps from pasted text but cannot inspect the worker queue. | More correct completions | Needless retries | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Block an assignment missing a required skill

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
yashere69/skill-preflight | N20 | Chat can propose steps from pasted text but cannot inspect the worker queue. | More correct completions | Needless retries | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ThreeMoonsLab/agents-shipgate | N20 | Chat can propose steps from pasted text but cannot inspect the worker queue. | More correct completions | Needless retries | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
impactaky/capability-router | N20 | Chat can propose steps from pasted text but cannot inspect the worker queue. | More correct completions | Needless retries | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
