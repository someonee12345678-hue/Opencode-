# arXiv 2026, phase 2, topic 1, deep read batch 2: recency bias and lost context

FOR: Micah · FROM: OpenCode · ABOUT: six Topic 1 papers whose abstract cards said `deep-read candidate`.

Scope: for each paper I opened `https://arxiv.org/html/<id>` and read only the abstract, the introduction and the conclusion. I did not read methods, experiments, tables or appendices in detail. All six HTML pages opened. Where a model name, score or checkpoint was not in those three sections, I say so instead of guessing. Every test below is **UNTESTED** and uses made-up data only.

Question for every paper: what does it show that would help stop a bot from favouring the last message and losing earlier facts, rules or plans in a long chat or across a hand-off between bots?

---

## 1. Wait…what was I doing? A Case Analysis of How Compaction Methods Shape a Coding Agent's Continuity in Task and Metacognitive Stance

**arXiv:** 2611.38421 · **Code:** https://github.com/felixwoolford/pcc-replication-package

**Claim:** Compaction should be judged by goal-directed continuity, not only by whether facts survive or the task can still be finished. A decision crosses a compaction boundary in two ways: as an explicit statement (here written only in the agent's reasoning) and through its implicit consequences, the prose and actions that followed it. The authors' `transparent-compact-pi` (TC) keeps user messages and the agent's visible prose verbatim and in order, masks tool calls to a signature, drops tool outputs and reasoning, states which classes of content were removed, asks the agent to distinguish earlier claims from supporting evidence, and offers retrieval over the raw session including reasoning.

**Evidence:** One natural coding-agent case in the Pi harness, forked just before the first compaction and run 35 times per arm with Qwen3.8-27B. TC kept the pre-compaction direction 24/35 times, against 12/35 for pi-vcc and 13/35 for Pi's default summary. With compaction switched off the agent kept direction in 15/15 runs. Removing TC's agent-facing guidance did not significantly lower the kept rate (H4). Without access to earlier reasoning, TC still kept direction significantly more often than the alternatives (H5). On GPT-6.1 Terra, TC without reasoning kept direction in 14/20 runs against 0 for Pi's default. Runs that returned to the code with the plan already in mind kept direction in 86% of cases, against 44% for runs that read the same code without it.

**Limits:** One natural case, one coding task, 35 runs per arm, two models. TC is the authors' own design. The authors say a dedicated multi-case ablation is future work. It is not a legal task, not a general chat and not a bot-to-bot handoff. It measures direction, not every fact or rule. It also does not isolate a prompt-only fix from the harness changes.

**What it means for us:**
- **UCLRCDE:** The Prepare packet should carry a short, verbatim "case state" block: the earlier plan or decision, options already rejected, what is settled versus still open, and the next step. Label carried statements as earlier claims rather than verified facts, and say where the full source can be recovered. This is stronger than a flat fact summary because it preserves the agent's relationship to the facts.
- **APCCS:** This is the closest paper to a handoff. A handoff should pass both the explicit decision and the actions/prose that led to it, plus status labels and a recovery path. A summary alone can make a later bot reopen a doubt the earlier bot had already settled.

**Fix or technique:** TC (transparent-compact-pi), a mechanical compactor with compaction-state guidance and retrieval over the raw session. The replication package exists. A plain-code version is copyable: keep user and agent prose, mark removed classes, label claims versus evidence, expose recovery.

---

## 2. TurnFlow: Benchmarking User-State Reasoning in Multi-Turn LLM Agents via Scene-Guided User Simulation

**arXiv:** 2611.10412

**Claim:** Strong single-turn performance does not imply multi-turn reliability. A model must keep an evolving representation of user requirements and reconcile it before answering later requests. Failures include missing a changed constraint, missing a hidden conflict, or noticing a conflict but not enforcing it in the final response. TurnFlow combines a scene constructor, a reactive user simulator called BRIDGE, and a rubric-based response verifier, with 490 scenarios across five challenge types and nine domains.

**Evidence:** Nine evaluated LLMs reach overall pass rates of 42.86%–59.59% on 490 scenarios. Models do well on Stateful Multi-Constraint Following but are considerably less reliable on Scope Creep and Goal Shift. No model is best across all five categories. The five challenge types named in the read sections are Stateful Multi-Constraint Following, Scope Creep, Goal Shift, Constraint Collision and Preference Override. The read sections do not name the nine models or give per-model scores.

**Limits:** A controlled stress test, not a prevalence estimate. Scenario authoring relies on a single model family. A 100-scenario validity audit and a 40-trajectory human audit do not cover every item. BRIDGE uses controlled aims rather than a fully branching human policy. The required and forbidden criteria are authored conversational policies, not externally executable rules. It is not a legal task and does not test bot-to-bot handoff.

**What it means for us:**
- **UCLRCDE:** Evaluate the Prepare packet on requirement reconciliation, not just fact recall. A later question can push scope or shift the goal; the answer should still honour earlier constraints and say when the latest request is invalid under the accumulated state. Add required and forbidden outcome checks to the packet test.
- **APCCS:** Handoffs should be tested on scope creep and goal shift. A later bot may obey the newest message and drop earlier rules or limits. Keep an accumulated-requirements block and a "latest request versus standing constraints" check.

**Fix or technique:** TurnFlow (scene constructor + BRIDGE reactive simulator + response verifier). The conclusion says the evaluation code and dataset are released, but the read sections give no URL.

---

## 3. Query-Guided RoPE Modulation for Lost-in-the-Middle Mitigation in Long-Context LLMs

**arXiv:** 2611.09554 · **Code:** https://github.com/iZHpy/QGPM

**Claim:** Part of the lost-in-the-middle gap may come from the long-range decay of rotary position embedding (RoPE), which weakens the positional signal between distant tokens. QGPM is a training-free method that reads query relevance from the model's own attention heads, builds a broad relevance map for lower layers and a sharp map for upper layers, and advances low-relevance tokens by less than one position on fast-rotating planes. Slow-rotating planes keep the original layout. No token is deleted or reordered and no weight is updated.

**Evidence:** Experiments on NoLiMa and RULER at multiple context lengths show QGPM improves over base models and strong baselines, with the largest gains on retrieval tasks, and generalizes across backbones. The conclusion says it uses four backbones, but the abstract, introduction and conclusion do not name them. The read sections give no numeric scores.

**Limits:** Needs internal access to query/key vectors and the RoPE tables, so open-weight models only, not API-served models. It adds one plain prefill, which raises time to first token; decoding cost and KV-cache size are unchanged. Benchmarks are synthetic or question-answering, not multi-turn chat, rules or legal documents. It does not test recency of the last message or bot handoffs. The conclusion says a gap remains at the longest contexts.

**What it means for us:**
- **UCLRCDE:** Supports the idea that evidence buried in the middle of a long Prepare packet can be underused because of positional decay, and that moving or repeating answer-bearing spans closer to the query can help. QGPM itself is not a prompt trick; copy the placement principle into a plain packet test.
- **APCCS:** Supports placing live rules and handoff facts near the current turn instead of assuming an early block still controls the bot. The paper does not test rules or handoffs, so treat this as a mechanism hint.

**Fix or technique:** QGPM, query-guided positional modulation of RoPE. Code exists, but it needs model internals and a changed inference pass, not phone-core prompt work.

---

## 4. The Intrusion Pathway: How Non-Evidential Context Degrades Language Model Performance

**arXiv:** 2611.07778 · **Code:** https://github.com/dk4248/the-intrusion-pathway

**Claim:** Irrelevant context from an unrelated domain, or random off-distribution tokens, lowers answer accuracy even when it supplies no competing answer and shares no meaning with the query. The corruption follows an Intrusion Pathway: MLPs enrich both the query subject and the irrelevant tokens, parroting heads carry prefix content to the prediction position, and relational readers largely avoid unrelated sources. A sparse set of intrusion heads then promotes distractor-related content, while their reduced support for the correct answer comes mainly from weaker non-prefix contributions rather than direct suppression by the prefix.

**Evidence:** Five open-weight base models: Llama-3.1-8B, Mistral-7B-v0.1, Qwen2.5-7B, Pythia-6.9B and GPT-2 XL. Circuit analysis uses factual recall (LRE) and indirect object identification (IOI), with short and long irrelevant prefixes. Downstream evaluation covers four English benchmarks with controlled distractors. A mask-level knockout of about ten heads, roughly 1% of the model's attention heads, recovers 57% of the distractor-induced accuracy loss on average while largely preserving golden-context benefits. Oracle replacement of the corrupted last-token residual with its clean counterpart recovers 97.6% on average but needs a matched clean forward pass.

**Limits:** The main evaluation is four 7B-scale open-weight base models, plus GPT-2 XL for circuit diagnostics. Broader sizes, mixture-of-experts, encoder–decoder and multimodal systems are untested. Evaluation is English with controlled distractors; the authors say it does not establish robustness for code, multilingual prompts, multi-turn dialogue, mathematics beyond the evaluated GSM tasks, or adversarial and jailbreak-style inputs. The mask needs internal attention access and model-specific head selection. Recovery is partial, and the oracle is a diagnostic, not a deployable fix.

**What it means for us:**
- **UCLRCDE:** Irrelevant retrieved text can lower the gold answer without offering a rival answer. Keep the Prepare packet clean: mark or remove non-evidential passages, and add an answer-support check that the packet does not bury the correct fact under unrelated material.
- **APCCS:** Noisy tool output and unrelated handoff chatter can degrade the next bot even when it looks harmless. Strip non-evidential content before a handoff. The published fix is internal, so use the diagnosis and the cleaning rule, not the head mask.

**Fix or technique:** Intrusion-head masking and oracle residual patching. Training-free, but needs model internals and per-model head selection. Code exists.

---

## 5. ReConMem: A Graph-Based Dual Memory System for Repository-Oriented Conversations

**arXiv:** 2611.07759 · **Code:** https://github.com/CoconutTreeee/ReConMem

**Claim:** General-purpose memory systems do not coordinate conversational history with the structured entities it refers to. ReConMem keeps a semantic memory graph of distilled conversational memories and a structural memory graph of conversation-relevant code entities, links them with cross-graph relations, and recalls with code-draft-based query grounding, graph-adjacency expansion and hierarchical code compression. The conclusion argues that context management is not only compressing history that overflows the window: even when the full conversation fits, selective organisation and retrieval can improve results.

**Evidence:** Two repository-oriented conversational benchmarks, LoCoEval and CodeAssistBench. On LoCoEval, ReConMem improves overall Pass@1 over the strongest baseline by 7.917 and 7.292 percentage points on the single-hop and multi-hop subsets, with comparable context compression. On CodeAssistBench it reaches 27.61% Correct and 44.03% Partially Correct, beating Full History by 4.10 and 7.09 percentage points, and improves interaction quality. The read sections do not name the LoCoEval backbones.

**Limits:** Code and repository domain only. Two benchmarks, a limited set of backbones, and LLM-based evaluation. It needs graph construction, maintenance and code-draft grounding, so it is infrastructure, not a prompt-only change. It does not test legal documents, family law, rules or bot-to-bot handoff. The authors note that longer cross-session development and other repository evolution are not covered.

**What it means for us:**
- **UCLRCDE:** Keep a structured case graph that links facts, parties, dates, documents and earlier decisions, instead of a flat running summary. Retrieve with both the natural-language question and a draft of the desired output. A plain-code version is an entity/decision graph plus query grounding.
- **APCCS:** A handoff should carry both the conversational decisions and the structured entities they refer to (tasks, files, rules), with links, rather than a transcript summary alone. This directly supports preserving the relationship between intent and state across bots.

**Fix or technique:** ReConMem dual memory graph (semantic + structural) with joint recall and hierarchical compression. Code exists, but it is a memory service, not a phone-core prompt.

---

## 6. NINJA: A Navigator-Inspector Joint Architecture for Context-Efficient Issue Localization

**arXiv:** 2611.10027 · **Code:** https://github.com/wantbook-book/NINJA

**Claim:** Most agent-based issue localization uses one agent with a growing context, so past trajectories consume the budget and compress the reasoning space. NINJA splits work into a global navigator and independent inspectors: the navigator keeps the global search state, does file-level search and dispatches entry files; each inspector explores an assigned file region in its own context and returns suspicious locations; the navigator updates state and decides whether to continue or finish. A two-stage agentic fine-tuning recipe adds SFT warmup and then component-wise RL for inspectors and navigator.

**Evidence:** Experiments across multiple benchmarks and LLM backbones show NINJA beating competitive baselines. After fine-tuning, Qwen3-Coder-30B-A3B-Instruct surpasses the closed-source Claude-Haiku-4.5 on SWE-Bench-Lite and LocBench. The read sections give no numeric scores.

**Limits:** Issue localization only, on code repositories, and the best results need SFT plus RL. It is not a chat, legal or rules task. Independent inspector contexts stop accumulation, but they also mean earlier facts survive only if the navigator passes them; the paper does not test rule retention across handoffs. It does not test bot-to-bot handoff in a general assistant.

**What it means for us:**
- **UCLRCDE:** For long case work, split breadth (which documents or sections) from depth (reading one section), keep a global case state, and give each sub-task a fresh context with only the facts it needs. This is a handoff pattern as much as a retrieval pattern.
- **APCCS:** A navigator bot can hold the plan and standing rules and dispatch inspector bots with a bounded brief. The paper shows context isolation helps, but the navigator must re-inject earlier decisions and live rules into each fresh inspector or they are lost. That re-injection is exactly the failure we care about and is not tested here.

**Fix or technique:** NINJA navigator-inspector architecture. The code exists, and the architecture is copyable in plain code; the full fine-tuning pipeline is heavier.

---

## Winners and losers

### What the evidence supports

- **Carry the explicit decision and its consequences, not just facts.** The compaction case is the strongest direct evidence for our question: TC kept direction about twice as often as summary-only or another mechanical compactor, and the no-compaction reference was best. Status labels and a recovery path matter.
- **Keep a structured state that links intent to entities.** ReConMem shows gains from linking conversational memories to the structured code entities they refer to, and argues for organising even when the full history fits.
- **Isolate sub-contexts behind a global state.** NINJA shows that a navigator plus independent inspectors avoids one growing context and balances breadth with depth. The navigator is the place to hold rules and plans.
- **Place evidence near the query.** QGPM gives a positional-decay mechanism for why middle evidence is underused and shows gains on retrieval benchmarks by moving relevant evidence closer to the query without deleting tokens.
- **Remove non-evidential context.** The intrusion paper shows irrelevant text lowers answer support even with no competing answer, and that a sparse internal intervention can recover part of the loss.
- **Test requirement reconciliation, not only recall.** TurnFlow shows models can track explicit state yet fail on scope creep and goal shift, which is close to "the last message wins".

### What fails or is oversold

- **Summary-only compaction.** The compaction paper says a content-selected summary is a prediction about future needs and can shift what reads as settled; it underperformed TC and the no-compaction reference.
- **A single flat growing context.** NINJA argues it compresses the reasoning space and makes later decisions harder.
- **Query-agnostic deletion or compression.** QGPM argues that deleting low-importance tokens discards graded relevance, and the intrusion paper shows unrelated text hurts even without a competing answer.
- **Assuming long context is safe or free.** The intrusion paper finds damage from non-evidential context; QGPM finds long-range positional decay; TurnFlow finds multi-turn requirement failures.
- **Reporting only an aggregate multi-turn score.** TurnFlow finds category-specific strengths and no model best across all five categories.
- **Keeping conversation memory and structured state separate.** ReConMem's premise is that general memory systems fail to coordinate the two.
- **Assuming any of these six fixes bot-to-bot handoff.** None tests a general bot-to-bot handoff or a legal rule set. The compaction paper is closest to continuity, NINJA is closest to a multi-agent handoff, and both are coding-domain.

### Three things to test first (quality, not claims)

**1. Decision-and-status block in the UCLRCDE Prepare packet.**
- **Baseline:** the current Prepare packet, a flat summary of case facts.
- **With the feature:** the same packet plus a short "case state" block: the earlier plan or decision in its own words, options already rejected, what is settled versus open, the next step, and where the full source can be recovered. Place it near the question.
- **Test:** 40 made-up BC family-law questions across three sessions, with a mid-session context reset; measure plan continuity, fact recall, citation accuracy and p95 latency.
- **Pass line:** plan continuity up at least 15 percentage points, fact recall not down more than 3 points, zero new wrong citations, p95 under 2 seconds.
- **Possible harm:** a longer packet, a stale decision treated as current, a summary that contradicts the source, and extra tokens.
- **Status:** UNTESTED.

**2. Navigator-inspector handoff with rule re-injection for APCCS.**
- **Baseline:** one bot with the full transcript, or a handoff with a plain summary.
- **With the feature:** a navigator holds the global plan and standing rules; each inspector gets a bounded brief with the top three live rules and settled decisions re-injected, and returns only findings; the navigator reconciles.
- **Test:** 20 made-up multi-turn tasks with two handoffs, including one scope-creep turn and one goal-shift turn; measure rule violations, plan continuity, task completion and tokens.
- **Pass line:** rule violations down at least 25% relative, plan continuity up at least 15 points, task completion not down more than 5 points, tokens within the agreed budget.
- **Possible harm:** the brief omits a rule, an inspector over-trusts a stale plan, extra tokens, and a navigator bottleneck.
- **Status:** UNTESTED.

**3. Distractor stripping plus evidence-near-query in both projects.**
- **Baseline:** raw retrieved passages or tool output in the original order.
- **With the feature:** mark or remove non-evidential text, then repeat the answer-bearing spans near the question. This copies QGPM's placement principle, not its RoPE change.
- **Test:** 40 made-up questions with injected irrelevant passages from an unrelated domain and random tokens; measure answer accuracy, entity recall, citation accuracy and tokens.
- **Pass line:** answer accuracy up at least 10 points over raw, entity recall at least equal to raw, tokens not up more than 10%.
- **Possible harm:** removing a passage that was actually relevant, repetition inflating confidence, summary drift, and a position change breaking citations.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
