# ROUTER, SWARM AND DEGRADATION 2026-12 — automatic tier switching, one main channel, least tokens, and the math for when quality falls

FOR: Micah (UCLRCDE and APCCS, plus the child panel) · FROM: OpenCode (research) · ABOUT: how to start cheap and escalate only when the work needs it, how a swarm stays behind one cohesive main channel, how to get the best result for the fewest tokens, and the formulas that say when to compact, split, start fresh or escalate.

Every source below was **read on 2026-12-07**. Quotes are verbatim and under 15 words. Where a number is not published, this file says **NOT PUBLISHED** or **NOT FOUND** rather than guessing. "Measured" means the source published a number; "design" means this file proposes a rule that still has to be tested.

**Scope.** This is the design research for three features that go into **both** UCLRCDE and APCCS, plus the child panel: (1) automatic tier switching; (2) swarm/dispatch with one main channel; (3) degradation math. It ties the signals to issue **#192** (error codes and certified tiers). It does not invent #192's exact code names; it defines the interface #192 must expose. The runnable formulas are in `router_math.py`, tested by `test_router_math.py`.

**How to read this file.** The decision tables come first, then the formulas, then the evidence sections. A table always comes before the prose in each section. Nothing here calls a model or the network.

---

## 0. Decision tables

### 0.1 Which signal decides escalation

| Signal | What it measures | Reliability | Extra cost | Use it for | Main failure |
|---|---|---|---|---|---|
| Code checks (tests, schema/format, exact quote match, citation match) | Objective pass/fail against a rule | **Highest** when the check is deterministic and independent | Cheap or free | **First gate**: pass → stop; fail → escalate | A passing check can miss intent; checks can be gamed |
| Independent verifier / critic score | A second model's judgement against a rubric | **Medium–high** if the verifier is independent and calibrated | One extra call | Second gate when no deterministic check exists | Correlated blind spots; judge bias |
| Self-consistency (k samples, majority) | Agreement among sampled answers | **Medium**: strong on math/logic, weak on open-ended work | k calls | Confidence proxy; escalate on low agreement | Expensive; agreement can be confidently wrong |
| Model confidence (`P(True)`, logprobs) | The model's own probability it is right | **Low–medium**: calibrated only in the right format and task | Cheap | Tie-breaker only, never sole gate | Overconfidence; calibration does not transfer |
| Task-type classification up front | Predicted difficulty/category | **Medium**: good for stable categories | Cheap | Choose the **starting** tier | Distribution shift; misclassification |
| #192 certified tier | Measured pass rate per step on the certified task | **Highest for the certified task** | Offline | Hard floor and ceiling for that step | Only covers what was certified |

**Rule.** Start at the lowest certified tier that covers the task type. Escalate on a **failed code check**, then on a **low independent verifier score**, then on **low self-consistency**. Use confidence only as a tie-breaker. Use up-front classification to choose the starting tier, not to make the final decision.

### 0.2 Profile limits

| Profile | Allowed tiers | Daily budget | Task types that may escalate | Human OK required | Log |
|---|---|---|---|---|---|
| **Child** | Cheap only by default; mid only for checked homework | **Hard** small token and request budget | Tutoring, code check, homework help | **Top tier**, any over-budget spend, any new paid tool | Parent-visible log of every escalation, tier, tokens and reason |
| **Owner** | All certified tiers | Higher; warn at 80%, hard stop at 100% | All | Top tier above a set cost, or any budget override | Full audit log |
| **UCLRCDE end user** | The **certified minimum tier per step** | Per-case budget | Only steps whose certified tier is higher | Top tier when the step is not certified for it | Per-step certificate, tier, tokens, error codes |

### 0.3 When to swarm

| Condition | Use a swarm? | Pattern |
|---|---|---|
| Independent, parallel sub-questions; context exceeds one window; high task value | **Yes** | Orchestrator–workers with artifact references |
| Tightly coupled edits or decisions; shared evolving state | **No** | Single-threaded main channel |
| Simple fact-finding | **No** | One agent, a few tool calls (Anthropic's scaling rule: "3-10 tool calls") |
| Duplicate work likely because boundaries are vague | **Fix boundaries first** | Explicit task cards plus a lease |
| Task value cannot absorb roughly **15×** the single-agent token cost | **No** | One agent, or two workers at most |
| Clear verification exists and conflicts are cheap to resolve | **Yes, small** | Orchestrator + verifier + 2–4 workers |

### 0.4 Least tokens for the best result

| Technique | Published measured saving | Published quality effect | Where |
|---|---|---|---|
| Stable-prefix prompt caching | Cache reads at **0.1×**; OpenAI "discounted up to 95%"; 10 requests cost **2.15×** instead of 10× | **No change**: "no effect on output token generation" | Anthropic and OpenAI caching docs |
| Retrieval instead of stuffing | Focused prompt **~300 tokens** vs **~113k** full in LongMemEval | Focused prompts scored **significantly higher** across models | Chroma context-rot report |
| Compaction / summaries | **NOT PUBLISHED** as a percentage | "minimal performance degradation" with careful compaction | Anthropic context engineering |
| Trimming tool output | **NOT PUBLISHED** as a percentage | Less context rot; clears old results | Anthropic context editing |
| Structured output | **NOT PUBLISHED** as a token percentage; fewer parse retries | **Can reduce reasoning** under strict formats | Tam et al. 2024 |
| Context engineering (general) | **NOT PUBLISHED** as a single number | More signal per token | Anthropic context engineering |

### 0.5 Degradation actions

| Live trigger | Action |
|---|---|
| Context ≥ compact threshold **or** turns ≥ compact turns | **Compact**: summarise, keep decisions/open bugs/last files, clear old tool results |
| Context ≥ split threshold **or** turns ≥ split turns | **Split**: divide into sub-tasks with fresh contexts and artifact references |
| Context ≥ fresh threshold **or** turns ≥ fresh turns | **Fresh**: start a new context from a handoff summary; do not continue the same trace |
| Step reliability `p^n` below the task floor | **Add a verifier/checkpoint** before the next dependent step, or split the chain |
| CUSUM alarm or p-chart out of control | **Pause escalation**, roll back to the last certified tier, open an incident |
| Budget exhausted or reserved floor reached | **Stop**; return the best certified answer so far; ask the human |

### 0.6 What APCCS already has, and what is missing

| APCCS already has | Maps to | Missing for the design |
|---|---|---|
| Issues → PRs → logs | Blackboard / shared ledger, the main channel's record | An explicit **append-only ledger interface** with stable IDs |
| One-job-at-a-time queue | Serialised main channel; no concurrent writes to the same job | A **lease/claim** record and duplicate-work detection |
| Phone runner | Executor / worker host | A **context-pack schema** for workers and a **handoff-summary schema** |
| Labels and PR review | Gate before merge | A **merge gate** that only the main channel writes canonical state |
| Per-job logs | Trace | Per-swarm **token budget**, spawn cap, and conflict log |
| #192 certification (planned) | Certified tiers and error codes | A **router policy engine** that consumes certificates and SPC alarms |

---

## 1. Formulas the engine can compute live

These are implemented in `research/architecture/router_math.py`.

### 1.1 Cascade: expected cost and expected quality

For tiers `0..n-1` with cost `c_k`, quality `q_k`, and reach probability `P_k = P(reach tier k)`:

```
P_0 = 1
P_k = Π_{i<k} (1 - pass_i)                  # if tiers are independent
s_k = P_k - P_{k+1}, with P_n = 0           # probability the cascade stops at k
E[cost]    = Σ_k P_k · c_k
E[quality] = Σ_k s_k · q_k
E[latency] = Σ_k P_k · L_k
```

`pass_i` is the probability that tier `i` produces an answer good enough to stop. The helper `reach_from_pass()` in `router_math.py` builds `P_k` from per-tier pass probabilities. If the tiers are not independent, fit `P_k` directly from #192 run data instead of multiplying.

**Choosing thresholds on the frontier.** Let a router score `r(x)` decide escalation to the next tier when `r(x) < τ`. As `τ` rises, both cost and quality rise. Sweep `τ` over the validation set and keep only points that are not dominated:

- **Budget-constrained:** `τ* = argmax E[quality]` subject to `E[cost] ≤ B`.
- **Quality-constrained:** `τ* = argmin E[cost]` subject to `E[quality] ≥ Q`.
- **Knee:** the point with the largest drop in marginal cost per unit of quality.

Use a **certified lower bound** for `q_k`, not the vendor's claimed score. If #192 certifies a tier only for a task family, the router must not use that tier outside the family without a human OK.

### 1.2 Budget left and the escalation gate

```
tokens_left   = max(0, daily_token_budget   - used_tokens)
requests_left = max(0, daily_request_budget - used_requests)
exhausted     = (tokens_left == 0) or (requests_left == 0)
```

Escalate only when **all** of these hold:

```
tier ∈ allowed_tiers
task_type ∈ escalate_task_types
tokens_left ≥ projected_cost + reserve
tier ≠ top  OR  human_ok
```

`reserve` is one final-answer call plus a safety margin (design starting point: 10% of the daily budget). This is the formula the child profile uses to say "no" **before** a call is made, not after the budget is gone.

### 1.3 Step reliability and verification

For `n` dependent steps, each correct with probability `p`, and no verification:

```
P(all n correct) = p^n
```

Examples: `p=0.99, n=20` → `0.818`; `p=0.95, n=20` → `0.358`; `p=0.90, n=10` → `0.349`.

**Verification resets the exponent** by making blocks independent and retryable. For a block of `b` steps with a perfect verifier and up to `r` retries:

```
P(block succeeds) = 1 - (1 - p^b)^(r+1)
P(all blocks)     = (1 - (1 - p^b)^(r+1))^(n/b)
E[attempts/block] = 1 / p^b
```

With an imperfect verifier that catches a bad block with probability `v`, replace each retry's success chance by `v · p^b` and keep the undetected-failure term. The practical rule: **a verifier is worth it when `p^n` falls below the task floor and the verifier is cheaper than the expected cost of a wrong final answer.** Verification also raises cost by roughly `1/p^b` attempts per block, so it must be budgeted.

### 1.4 Compact / split / fresh

Let `u = context_tokens / effective_tokens` and `t = turns / max_turns`. The made-up per-model thresholds in `router_math.MODEL_THRESHOLDS` implement:

```
ok      if u < 0.5 and t < 0.3
compact if u ≥ 0.5 or t ≥ 0.3
split   if u ≥ 0.75 or t ≥ 0.6
fresh   if u ≥ 0.90 or t ≥ 1.0
```

The code uses absolute token and turn thresholds so the engine can call it without floating-point ratios. The numbers are **design values**, not measurements. Calibrate `effective_tokens` with RULER/NoLiMa and the turn limits with the multi-turn paper.

### 1.5 Swarm overhead and spawn cap

If one agent takes `T_1` and a swarm of `n` workers takes `T_1/n` plus coordination `c(n) = α(n-1)`:

```
S(n) = T_1 / (T_1/n + α(n-1))
E(n) = S(n)/n = 1 / (1 + n·α(n-1)/T_1)
n*   = sqrt(T_1 / α)          # fastest point when coordination is linear
```

Token cost is the same shape with `T` replaced by tokens: `cost(n) = n·w + merge + coordination`. **Spawn only when the value of the saved time outweighs the extra tokens.** Anthropic's measured prior is that a multi-agent system uses about **15×** the tokens of a chat, so the default spawn cap should be low until #192 measures the real overhead for our tasks.

### 1.6 Statistical process control (tie to #192)

**p-chart** for a failure rate with `n` trials per batch and baseline `p̄`:

```
UCL = p̄ + 3·sqrt(p̄(1-p̄)/n)
LCL = p̄ - 3·sqrt(p̄(1-p̄)/n)
```

**CUSUM** for small persistent drift:

```
S_hi(i) = max(0, S_hi(i-1) + x_i - μ0 - k)
S_lo(i) = max(0, S_lo(i-1) + μ0 - k - x_i)
alarm when S_hi(i) > h or S_lo(i) > h
k = δ·σ/2,  h ≈ 4 or 5
```

Here `x_i` is the failure rate for one #192 error class in batch `i`, `μ0` is the certified baseline, and `n` is the batch size. The p-chart catches large shifts; CUSUM catches small ones. **Certification sets `μ0` and the initial limits; live runs update them; an alarm triggers rollback and re-certification, not a silent tier change.**

---

## 2. Tier switching (router / cascade)

### 2.1 Prior art

| System | What it routes on | Published result | Verbatim quote | Date checked |
|---|---|---|---|---|
| **FrugalGPT** (Chen, Zaharia, Zou, 2023) | Learned LLM cascade | Match best single model with up to 98% cost cut; +4% accuracy at same cost | "match the performance of the best individual LLM"; "up to 98% cost reduction" | 2026-12-07 |
| **RouteLLM** (Ong et al., 2024) | Preference-trained strong/weak router | "over 2 times" cost cut in some cases, no quality loss | "reduces costs-by over 2 times in certain cases" | 2026-12-07 |
| **AutoMix** (Aggarwal et al., 2023/2024) | Self-verification + POMDP router | >50% cost cut for comparable performance | "reducing computational cost by over 50% for comparable performance" | 2026-12-07 |
| **Hybrid LLM** (Ding et al., ICLR 2024) | Predicted query difficulty and desired quality | Up to 40% fewer large-model calls | "up to 40% fewer calls to the large model" | 2026-12-07 |
| **RouterBench** (Hu et al., 2024) | Benchmark for routing systems | 405k+ inference outcomes; formal routing framework | "over 405k inference outcomes from representative LLMs" | 2026-12-07 |
| **Anthropic routing workflow** (2024) | Classify input, send to specialised follow-up | Design guidance, no single cost number | "Routing classifies an input and directs it to a specialized followup task" | 2026-12-07 |
| **Self-consistency** (Wang et al., 2022) | Agreement across sampled reasoning paths | GSM8K +17.9%, SVAMP +11.0% | "GSM8K (+17.9%)" | 2026-12-07 |
| **Kadavath et al.** (2022) | `P(True)` self-evaluation | Well-calibrated in the right format; struggles on new tasks | "well-calibrated on diverse multiple choice" | 2026-12-07 |

**Reading the prior art.** FrugalGPT and AutoMix show that a cheap-first cascade can cut cost by about half or more without losing quality. RouteLLM and Hybrid LLM show that a learned difficulty router can do the same with fewer large-model calls. RouterBench says the comparison must be on a fixed mix of queries, because a router that looks good on one distribution can lose on another. None of these papers certify a tier for a legal task; that is #192's job.

### 2.2 Which signals are reliable

| Signal | Evidence | Why it is reliable or not |
|---|---|---|
| **Code checks** | Deterministic tests and exact-match checks | Highest reliability because the check does not share the model's blind spot. Use first. |
| **Verifier / critic** | AutoMix uses "few-shot self-verification"; Anthropic recommends an evaluator-optimizer loop when criteria are clear | Good when the verifier is independent and the rubric is concrete. Can share blind spots with the generator. |
| **Self-consistency** | Self-consistency gains on arithmetic and commonsense; cost is k samples | Good confidence proxy on tasks with a unique answer. Weak on open-ended legal analysis where several answers are defensible. |
| **Confidence / `P(True)`** | Kadavath: calibrated in the right format, but "struggle with calibration of P(IK) on new tasks" | Useful as a tie-breaker. Do not make it the only gate. |
| **Task-type classification** | Anthropic routing workflow | Good for choosing the starting tier. A misclassified hard task still needs a code check or verifier to escape. |
| **Certified tier** | #192 | The only signal that is measured on **our** task. Use it as the floor/ceiling. |

### 2.3 The math, in plain words

A cascade is a sequence of increasingly expensive tiers. The cheap tier answers most queries; the expensive tier sees only the remainder. The two numbers that matter are **expected cost** and **expected quality**:

- Expected cost is the sum over tiers of "probability this tier is called" times "cost of this tier".
- Expected quality is the sum over tiers of "probability the cascade stops here" times "quality of this tier".

Both are in §1.1 and in `expected_cascade()`. To choose a threshold, sweep it over a validation set, plot cost against quality, and keep the non-dominated points. Pick the point that meets the budget or the quality floor. This is exactly the cost–quality frontier the issue asks for.

**Why not always start at the top?** Because the top tier costs more and, for low-function tasks, does not buy a measurable quality gain. The child panel is the clearest case: a low-function chat should never burn a top-tier call.

### 2.4 Tie to #192's error codes and certified tiers

#192 is the certification and process-control issue. The router should consume three things from it:

1. **A certified pass rate per tier per task family.** This is `pass_i` (or `P_k` directly) and the certified `q_k`. Do not use a vendor benchmark as a substitute.
2. **Error codes with a severity class.** The router needs to know whether a failure is **soft** (retry or escalate) or **hard** (stop and ask a human). A proposed interface, not a claim about #192's exact names:

| Proposed class | Examples | Router action |
|---|---|---|
| `FORMAT` | invalid JSON, missing field, wrong citation style | Retry at same tier, then escalate |
| `QUOTE_MATCH` | quote not found in the source | Escalate; never silently accept |
| `CITATION` | citation does not support the claim | Escalate to verifier/top tier; log |
| `TEST` | code test fails | Retry with the failure, then escalate |
| `REFUSAL` / `TIMEOUT` | no answer, rate limit, provider outage | Retry/fallback provider; do not count as quality |
| `SAFETY` / `POLICY` | unsafe or out-of-policy output | **Hard stop**; do not escalate silently |
| `BUDGET` | projected spend exceeds the profile | **Hard stop**; ask the human |

3. **SPC baselines.** Use `μ0` from certification, then watch live failure rates with the p-chart and CUSUM in §1.6. An alarm means the certified tier is drifting; roll back before the next escalation.

**Certified tiers are a hard constraint.** A tier that is certified for "extract a quote" is not automatically certified for "write the final legal conclusion". The router's allowed-tier set is the intersection of the profile's allowed tiers and the step's certified tiers.

---

## 3. Profiles and budgets

### 3.1 The three profiles

| Field | Child | Owner | UCLRCDE end user |
|---|---|---|---|
| Allowed tiers | Cheap; mid only for checked homework | All certified tiers | Certified minimum per step |
| Daily token budget | Hard, small | Higher, with 80% warning | Per-case |
| Daily request budget | Hard, small | Higher | Per-case |
| May escalate task types | Tutoring, code check, homework | All | Only steps whose certified tier is higher |
| Human OK | Top tier, over-budget, new paid tool | Top tier above a cost threshold, budget override | Top tier when the step is not certified |
| Log | Parent-visible: time, tier, tokens, reason, error code | Full audit log | Per-step certificate and cost |
| Default on budget exhaustion | Stop and show the parent | Stop and show the owner | Stop and return the certified partial answer |

### 3.2 Child profile (plain words)

- **Cheap tier for chat and low-function tasks.** The child should not be able to reach the top tier by asking again or by rephrasing.
- **Hard daily budget.** The budget check happens **before** the call, using `budget_left()` and the escalation gate in §1.2. Over-budget is a hard stop, not a warning.
- **No top tier without the parent's OK.** The approval is per request, expires, and is logged. A blanket "always allow" is not offered.
- **A log the parent can see.** One row per request: timestamp, task type, starting tier, escalations, tokens, cost, error codes, and the reason for each escalation. No secrets and no private case data.
- **A safe default.** If the budget or the approval is missing, answer at the cheap tier and say what was not attempted.

### 3.3 Owner profile

The owner gets all certified tiers, a higher budget, and a full log. The only hard gates are the per-request cost threshold, the budget override (which must be explicit), and the hard-stop error classes. The owner can see the same cost–quality frontier the router uses, so an override is an informed choice.

### 3.4 UCLRCDE end-user profile

The end user gets the **certified minimum tier per step**, not the cheapest tier and not the top tier. The certification run in #192 supplies the minimum. A step that is not certified cannot silently use an uncertified tier; it either uses the cheapest certified tier for the task family or asks for a human OK. The per-step certificate, the tier actually used, the token count, and the error codes go into the case log.

### 3.5 Budget math

Use `budget_left(profile, used_tokens, used_requests)` for the remaining budget, then apply the escalation gate in §1.2. Two extra rules keep the child profile honest:

- **Reserve before the final answer.** Do not spend the last 10% on an escalation that may leave no budget for the final answer.
- **Count retries.** A retry is a new request and new tokens. The gate uses the projected cost of **all** planned attempts, not one call.

---

## 4. Swarm / dispatch with one main channel

### 4.1 Patterns

| Pattern | What it is | Good for | Cost / risk |
|---|---|---|---|
| **Orchestrator–workers** | A lead agent decomposes, delegates, and synthesises | Breadth-first research; independent sub-questions | Anthropic measured ~15× tokens vs chat; coordination |
| **Blackboard / shared ledger** | Workers read and write a shared record; the main channel owns the canonical state | Issues → PRs → logs; long-running projects | Needs locking, leases and a clear write rule |
| **Hierarchical (nested) planners** | A planner spawns sub-planners, each with its own scope | Large nested projects | Deep nesting multiplies handoff loss |
| **Handoff summary** | A worker returns a short summary plus artifact references | Keeping the main context small | Summary can drop a decision that matters later |
| **Single-threaded linear agent** | One context, no parallel workers | Tightly coupled code and decisions | Context eventually overflows |

### 4.2 How the main channel stays the single source of truth

1. **Only the main channel writes canonical state.** Workers may write artifacts, but they do not update the plan, the issue, the PR, or the ledger of record.
2. **Each worker gets a context pack, not the whole project.** The pack contains: objective, constraints, the slice of inputs it needs, allowed tools, output schema, token budget, deadline, and the ID of the main-channel record. This is the "slice they need" the issue asks for.
3. **Workers return an artifact plus a summary plus references.** The main channel reads the summary and the references; it does not copy the worker's full trace into its own context.
4. **The main channel resolves conflicts.** If two workers disagree, the main channel (or a human) decides. Workers do not negotiate a consensus in a side channel.
5. **Leases prevent duplicate work.** A worker claims a task ID before starting; the claim expires. The main channel refuses a second claim on the same ID.
6. **Every handoff is logged.** The log records the task ID, the worker, the context pack hash, the artifact reference, the token count, and the result.

### 4.3 Conflicts, duplicate work, and when the swarm costs more

- **Conflicts.** Cognition's warning is direct: "Actions carry implicit decisions", and agents that cannot see each other's traces make conflicting assumptions. The fix is not more chatter; it is a shared context or a single-threaded main channel.
- **Duplicate work.** Anthropic's early system spawned "50 subagents for simple queries" and had subagents run the same searches. The fix was explicit task boundaries and effort scaling.
- **Coordination overhead.** Anthropic's measured prior is "multi-agent systems use about 15× more tokens than chats", and "token usage by itself explains 80% of the variance" in its browse benchmark. A swarm is not free; it buys breadth.
- **When not to swarm.** Tightly coupled coding tasks, shared mutable state, small fact-finding, and any task whose token estimate is under roughly 15× the single-agent estimate. Use the `n* = sqrt(T_1/α)` spawn cap from §1.5.
- **Failure taxonomy.** MAST found "14 unique modes, clustered into 3 categories": "system design issues, inter-agent misalignment, and task verification". The main-channel rules above target the middle category; the verifier and ledger target the third.

### 4.4 Mapping to APCCS, and what is missing

APCCS already has the raw materials for a blackboard: issues, PRs, logs, a one-job-at-a-time queue, and the phone runner. The mapping is:

- **Issues → PRs → logs** = the shared ledger. The main channel is the issue/PR thread plus the append-only log, not a private chat.
- **One-job-at-a-time queue** = the serialisation that prevents two writers from changing the same job. Keep it.
- **Phone runner** = the executor. It should receive a context pack and return an artifact, not hold the canonical state.

**Missing, in build order:**

1. A **context-pack schema** (objective, constraints, inputs, tools, output schema, budget, deadline, ledger ID).
2. A **handoff-summary schema** (what changed, what was decided, open questions, artifact references, next step).
3. An **artifact store with immutable references**, so the main channel can cite a worker's output without copying it.
4. An **append-only ledger** with a stable ID per job and per attempt.
5. **Leases and duplicate detection** on the queue.
6. A **merge gate** that rejects worker writes to canonical state.
7. A **per-swarm token budget and spawn cap**.
8. A **router policy engine** that reads #192 certificates and SPC alarms.

---

## 5. Least tokens for the best result

### 5.1 Measured savings and quality effects

| Technique | Measured saving | Quality effect | Source and quote |
|---|---|---|---|
| **Context engineering** | No single published percentage | More signal per token; less context rot | Anthropic: "finding the smallest possible set of high-signal tokens" |
| **Stable-prefix prompt caching** | Anthropic cache reads **0.1×** base; writes **1.25×** (5-minute); OpenAI "discounted up to 95%"; 10 requests with one write + nine reads cost **2.15×** vs **10×** | No change: "no effect on output token generation" | Anthropic caching; OpenAI caching |
| **Retrieval instead of stuffing** | LongMemEval focused prompt **~300 tokens** vs **~113k** full | Focused prompts scored **significantly higher** | Chroma context rot |
| **Compaction / summaries** | **NOT PUBLISHED** as a percentage | "minimal performance degradation" with careful compaction | Anthropic context engineering |
| **Trimming tool output** | **NOT PUBLISHED** as a percentage | Clears old results; less context rot; cache invalidates when cleared | Anthropic context editing |
| **Structured output** | **NOT PUBLISHED** as a token percentage; fewer parse retries | "significant decline in LLMs reasoning abilities under format restrictions" | Tam et al. 2024 |

### 5.2 Context engineering

The guiding principle is to find the **smallest set of high-signal tokens** that still produces the desired behaviour. In practice:

- Put stable instructions, tools and canonical examples first.
- Keep the system prompt specific but not a brittle if-else tree.
- Use a small set of canonical examples, not a laundry list of edge cases.
- Prefer just-in-time retrieval (file paths, queries, links) over pre-stuffing every document.

Anthropic: "finding the smallest possible set of high-signal tokens". No single percentage is published; measure the token count and the task score before and after.

### 5.3 Prompt caching with a stable prefix

Order the prompt so the reusable parts never move:

```
tools  →  system  →  canonical examples  →  retrieved context  →  user turn
```

The cache is a **prefix** cache: changing an earlier block invalidates everything after it. Anthropic documents "Cache read tokens are 0.1 times the base input tokens price" and "Cache write tokens with a 5-minute TTL are 1.25 times". OpenAI documents cached input "discounted up to 95%" and a 10-request example where "one write and nine full reads cost 2.15×" instead of 10×. Quality is unchanged because "Prompt caching has no effect on output token generation".

**Break-even.** With minimum cacheable length `M`, original prefix `L`, read multiplier `r`, write multiplier `w`, and `N` requests, the OpenAI docs give:

```
L_break-even = M · (r + (w - r)/N)
Expanding a shorter prefix to M is cheaper when L > L_break-even.
```

Use this before deciding to pad a short prefix up to the cache minimum. The child panel will often have short prompts, so caching may not pay until the same prefix is reused many times.

### 5.4 Retrieval instead of stuffing

Stuffing the whole corpus is the most expensive and least reliable option. Chroma's LongMemEval experiment compared a **focused** prompt of about **300 tokens** with the **full 113k token** input: the focused prompts scored significantly higher across model families. RAG itself set "the state-of-the-art on three open domain QA tasks" by combining parametric and non-parametric memory. The design rule: retrieve the smallest set of passages that answers the question, and keep the rest out of the context.

### 5.5 Compaction and summaries

Compaction is "taking a conversation nearing the context window limit, summarizing its contents" and starting a new window with the summary. Keep the decisions that are expensive to rediscover:

- architecture decisions;
- unresolved bugs and open questions;
- the last few files or sources actually used;
- the current plan and the next step.

Anthropic reports "minimal performance degradation" with careful compaction, but **no percentage saving is published**. Do not claim one. Measure tokens before and after and the task score on a held-out set.

### 5.6 Trimming tool output

Old tool results are usually the largest and least useful part of a long trace. Anthropic's context editing "clears tool results when conversation context grows beyond your configured threshold", keeping the most recent results. This is the lightest form of compaction. The catch: "Invalidates cached prompt prefixes when content is cleared", so clear enough tokens to make the cache rewrite worth it. Use a `clear_at_least` threshold, keep the last few tool results, and exclude results that are still being reasoned about.

### 5.7 Structured output

Structured output is right for **machine-consumed fields** (IDs, citations, verdicts, cost records) and wrong for the reasoning that produces them. Tam et al. found "significant decline in LLMs reasoning abilities under format restrictions" and that "stricter format constraints generally lead to greater performance degradation". So:

- Ask for free-form reasoning first, then a small structured envelope.
- Keep the schema minimal.
- Use structured output to remove parse retries, not to constrain the reasoning path.

**Measured token saving is NOT PUBLISHED**; the quality risk is published.

### 5.8 The least-token stack, in order

1. **Cache the stable prefix.** Biggest saving when the same tools/system/examples repeat.
2. **Retrieve, do not stuff.** Biggest saving when the corpus is large.
3. **Trim old tool output.** Cheap, safe, and frees context.
4. **Compact before the hard limit.** Preserve decisions, not chatter.
5. **Use structured output only at the boundary.** Keep reasoning free-form.
6. **Split or go fresh only when the above cannot keep the context small.** Splitting adds coordination cost; going fresh loses continuity.

---

## 6. Degradation math: when to compact, split, start fresh or escalate

### 6.1 Effective context is smaller than advertised

| Benchmark | What it measured | Published result | Quote |
|---|---|---|---|
| **RULER** (Hsieh et al., COLM 2024) | 13 tasks, 17 long-context models | Almost all models drop sharply with length; only half keep satisfactory performance at 32K | "almost all models exhibit large performance drops as the context length increases" |
| **NoLiMa** (Modarressi et al., ICML 2025) | Non-literal needle retrieval | At 32K, 11 models below 50% of their short-context baseline; GPT-4o 99.3% → 69.7% | "At 32K, for instance, 11 models drop below 50%" |
| **Chroma context rot** (Hong et al., 2025) | 18 models, length-only controlled tasks | Performance becomes "increasingly unreliable as input length grows", even on simple tasks | "performance grows increasingly unreliable as input length grows" |
| **Lost in the Middle** (Liu et al., TACL 2023) | Position of relevant information | Highest at the beginning or end; degrades in the middle | "performance is often highest when relevant information occurs at the beginning or end" |
| **LLMs Get Lost** (Laban et al., 2025) | Multi-turn vs single-turn | Average 39% drop; mainly a reliability loss, not an aptitude loss | "average drop of 39% across six generation tasks" |

**Engine rule.** Set `effective_tokens` from the point where the measured score falls below a chosen fraction (design starting point: 90%) of the short-context score. Do not use the advertised window. RULER's finding that only half of the models keep satisfactory performance at 32K is the reason the model profiles in `router_math.py` use `effective_tokens` well below the advertised number.

### 6.2 The U-shape position effect

Lost in the Middle found "performance is often highest when relevant information occurs at the beginning or end" and "significantly degrades when models must access relevant information in the middle". A simple design rule:

- Put the **task and constraints at the start**.
- Put the **most important retrieved passage at the start of the evidence block and repeat its key line at the end**.
- Do not bury the decisive quote in the middle of a 100k-token dump.
- When the middle is unavoidable, compact around it so the decisive material moves to an edge.

A usable weighting model is `w(pos) = 1 - γ·sin(π·pos)` with `pos ∈ [0,1]`, where `γ` is fit from the task's own position sweep. Use it to score retrieval order; do not treat it as a precise law.

### 6.3 Multi-turn degradation

The 39% average drop is not only "the model got dumber". The paper decomposes it into "a minor loss in aptitude and a significant increase in unreliability", and says "they get lost and do not recover". The engine rule:

- Track the turn count as a first-class threshold (the `compact_turns`, `split_turns`, `fresh_turns` values in `router_math.py`).
- At the compact threshold, re-anchor the task, constraints and decisions in a short summary.
- At the split threshold, start a sub-task with a clean context and a handoff summary.
- At the fresh threshold, do not continue the trace. Start fresh from the summary; the old trace is evidence, not context.
- If a wrong turn is detected (a failed check or verifier), **do not argue with the trace**; roll back to the last good checkpoint.

An optional exponential fit, `R(n) = R_0·(1-δ)^n`, can interpolate between measured points, but `δ` must be fitted per task. Do not assume the 39% figure is a per-turn constant.

### 6.4 Error compounding across agent steps

The baseline is `p^n` (§1.3). Verification resets the exponent by breaking the chain into blocks that can be retried. The practical thresholds:

| `p` | `n=5` | `n=10` | `n=20` | Recommended action |
|---|---|---|---|---|
| 0.99 | 0.951 | 0.904 | 0.818 | Checkpoint at 20 |
| 0.95 | 0.774 | 0.599 | 0.358 | Verify every 5–10 steps |
| 0.90 | 0.590 | 0.349 | 0.122 | Verify every 3–5 steps, or split |
| 0.80 | 0.328 | 0.107 | 0.012 | Do not run a long chain without a verifier |

Set a task floor (design starting point: 0.90 for a final answer, 0.99 for a legal conclusion) and insert a verifier/checkpoint whenever `p^n` would fall below it. Verification is not free: budget roughly `1/p^b` attempts per block.

### 6.5 Swarm size vs coordination cost

Use the `S(n)` and `E(n)` formulas in §1.5. The spawn cap is `n* = sqrt(T_1/α)`, where `α` is the per-worker coordination cost. For tokens, replace `T_1` with the single-agent token estimate. Because Anthropic measured about 15× tokens for multi-agent systems, the default is:

- **1 agent** for simple fact-finding and tightly coupled work.
- **2–4 workers** for independent sub-questions with clear boundaries and a verifier.
- **More than 10 workers** only for breadth-first, high-value work with a measured coordination cost and a token budget that can absorb it.

### 6.6 Live thresholds and SPC

The engine should compute these on every turn:

| Check | Formula | Action |
|---|---|---|
| Context filling | `context_tokens / effective_tokens` | `compact` at 0.5, `split` at 0.75, `fresh` at 0.9 |
| Turns | `turns / max_turns` | `compact` at 0.3, `split` at 0.6, `fresh` at 1.0 |
| Step reliability | `p^n` | Insert verifier/checkpoint below the task floor |
| Failure rate drift | p-chart UCL/LCL | Investigate a single large shift |
| Small persistent drift | CUSUM `S_hi` / `S_lo` | Roll back and re-certify |
| Budget | `budget_left` + projected cost + reserve | Stop before the call |

**Tie to #192.** #192's certification sets the baseline failure rate `μ0` and the certified quality `q_k`. The live p-chart and CUSUM watch the same error classes after deployment. An alarm is a signal to **stop escalating and re-certify**, not a reason to try a higher tier. This is how the engine "has the math to calculate before things start to degrade": it uses the certified baseline, the current failure rate, the step reliability, the context fill and the turn count together.

---

## 7. Implementation notes

### 7.1 `router_math.py`

| Function | Purpose |
|---|---|
| `expected_cascade(costs, qualities, reach_probs)` | Returns expected cost, expected quality and stop probabilities for a cascade policy |
| `reach_from_pass(pass_probs)` | Builds reach probabilities from per-tier pass probabilities |
| `budget_left(profile, used_tokens, used_requests)` | Returns tokens left, requests left and an exhausted flag |
| `step_reliability(p, n)` | Returns `p**n` for dependent steps |
| `context_action(context_tokens, turns, model="mid")` | Returns `ok`, `compact`, `split` or `fresh` from made-up per-model thresholds |

Run the tests with:

```
python3 -m unittest discover -s research/architecture -p 'test_*.py' -v
```

The module uses only the standard library, makes no network calls and calls no model.

### 7.2 What is made up and must be calibrated

- `MODEL_THRESHOLDS` (advertised, effective, compact, split, fresh tokens and turns) are **design values**. Calibrate `effective_tokens` with RULER/NoLiMa on the actual models, and calibrate the turn thresholds with the multi-turn paper on the actual tasks.
- The child budget numbers are placeholders. The shape of the rule (hard cap, pre-call check, parent approval, visible log) is the design; the numbers are a policy decision.
- The #192 error-code classes in §2.4 are a **proposed interface**, not a claim about the exact codes in #192.

### 7.3 What to test in #192

1. Measure `pass_i` and `q_k` per tier per task family, not per vendor benchmark.
2. Measure tokens per model, because tokenizers differ.
3. Run the cost–quality sweep on a fixed query mix (RouterBench's lesson).
4. Measure the real coordination overhead of a 2–4 worker swarm before allowing a larger one.
5. Fit the p-chart/CUSUM baseline `μ0` on the certified run, then replay a live trace to check the alarm rate.

---

## Sources (all read 2026-12-07)

| Source | URL | Verbatim quote (under 15 words) | Date checked |
|---|---|---|---|
| FrugalGPT (arXiv 2305.05176) | https://arxiv.org/abs/2305.05176 | "match the performance of the best individual LLM" | 2026-12-07 |
| RouteLLM (arXiv 2406.18665) | https://arxiv.org/abs/2406.18665 | "reduces costs-by over 2 times in certain cases" | 2026-12-07 |
| AutoMix (arXiv 2310.12963) | https://arxiv.org/abs/2310.12963 | "reducing computational cost by over 50% for comparable performance" | 2026-12-07 |
| Hybrid LLM (arXiv 2404.14618) | https://arxiv.org/abs/2404.14618 | "up to 40% fewer calls to the large model" | 2026-12-07 |
| RouterBench (arXiv 2403.12031) | https://arxiv.org/abs/2403.12031 | "over 405k inference outcomes from representative LLMs" | 2026-12-07 |
| Self-Consistency (arXiv 2203.11171) | https://arxiv.org/abs/2203.11171 | "GSM8K (+17.9%)" | 2026-12-07 |
| Language Models (Mostly) Know What They Know (arXiv 2207.05221) | https://arxiv.org/abs/2207.05221 | "well-calibrated on diverse multiple choice" | 2026-12-07 |
| Anthropic, multi-agent research system | https://www.anthropic.com/engineering/multi-agent-research-system | "multi-agent systems use about 15× more tokens than chats" | 2026-12-07 |
| Anthropic, multi-agent research system (variance) | https://www.anthropic.com/engineering/multi-agent-research-system | "token usage by itself explains 80% of the variance" | 2026-12-07 |
| Cognition, Don't Build Multi-Agents | https://cognition.ai/blog/dont-build-multi-agents | "Share context, and share full agent traces" | 2026-12-07 |
| Cognition, Don't Build Multi-Agents (decisions) | https://cognition.ai/blog/dont-build-multi-agents | "Actions carry implicit decisions" | 2026-12-07 |
| Anthropic, effective context engineering | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | "finding the smallest possible set of high-signal tokens" | 2026-12-07 |
| Anthropic, effective context engineering (compaction) | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | "taking a conversation nearing the context window limit, summarizing its contents" | 2026-12-07 |
| Anthropic, prompt caching | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | "Cache read tokens are 0.1 times the base input tokens price" | 2026-12-07 |
| Anthropic, prompt caching (writes) | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | "Cache write tokens with a 5-minute TTL are 1.25 times" | 2026-12-07 |
| Anthropic, prompt caching (quality) | https://platform.claude.com/docs/en/build-with-claude/prompt-caching | "Prompt caching has no effect on output token generation" | 2026-12-07 |
| OpenAI, prompt caching | https://platform.openai.com/docs/guides/prompt-caching | "discounted up to 95%" | 2026-12-07 |
| OpenAI, prompt caching (10 requests) | https://platform.openai.com/docs/guides/prompt-caching | "one write and nine full reads cost 2.15×" | 2026-12-07 |
| OpenAI, prompt caching (hit rate) | https://platform.openai.com/docs/guides/prompt-caching | "token cache-hit rate >90%" | 2026-12-07 |
| Anthropic, context editing | https://platform.claude.com/docs/en/build-with-claude/context-editing | "clears tool results when conversation context grows beyond your configured threshold" | 2026-12-07 |
| Anthropic, context editing (cache) | https://platform.claude.com/docs/en/build-with-claude/context-editing | "Invalidates cached prompt prefixes when content is cleared" | 2026-12-07 |
| RAG (arXiv 2005.11401) | https://arxiv.org/abs/2005.11401 | "set the state-of-the-art on three open domain QA tasks" | 2026-12-07 |
| Chroma, Context Rot | https://research.trychroma.com/context-rot | "performance grows increasingly unreliable as input length grows" | 2026-12-07 |
| Chroma, Context Rot (LongMemEval) | https://research.trychroma.com/context-rot | "Focused prompts average to ~300 tokens" | 2026-12-07 |
| RULER (arXiv 2404.06654) | https://arxiv.org/abs/2404.06654 | "almost all models exhibit large performance drops as the context length increases" | 2026-12-07 |
| NoLiMa (arXiv 2502.05167) | https://arxiv.org/abs/2502.05167 | "At 32K, for instance, 11 models drop below 50%" | 2026-12-07 |
| Lost in the Middle (arXiv 2307.03172) | https://arxiv.org/abs/2307.03172 | "performance is often highest when relevant information occurs at the beginning or end" | 2026-12-07 |
| LLMs Get Lost in Multi-Turn Conversation (arXiv 2505.06120) | https://arxiv.org/abs/2505.06120 | "average drop of 39% across six generation tasks" | 2026-12-07 |
| Why Do Multi-Agent LLM Systems Fail? (arXiv 2503.13657) | https://arxiv.org/abs/2503.13657 | "14 unique modes, clustered into 3 categories" | 2026-12-07 |
| Anthropic, building effective agents | https://www.anthropic.com/engineering/building-effective-agents | "potential for compounding errors" | 2026-12-07 |
| Let Me Speak Freely? (arXiv 2408.02442) | https://arxiv.org/abs/2408.02442 | "significant decline in LLMs reasoning abilities under format restrictions" | 2026-12-07 |
| NIST/SEMATECH, p-chart | https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc332.htm | "based on the binomial distribution" | 2026-12-07 |
| NIST/SEMATECH, CUSUM | https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc323.htm | "more efficient in detecting small shifts in the mean of a process" | 2026-12-07 |

**WHAT YOU NEED TO DO NEXT:** Nothing is needed from you. The draft pull request is opened for Micah to review.
