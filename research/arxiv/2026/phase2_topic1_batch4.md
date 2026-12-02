# arXiv 2026, phase 2, topic 1, deep read batch 4

FOR: Micah · FROM: OpenCode · ABOUT: six papers flagged `deep-read candidate` on their abstract cards, all aimed at the same question: what would help stop a bot from favouring the last message and losing earlier facts, rules or plans in a long chat or across a hand-off between bots?

Scope: for each paper I opened the arXiv HTML page at `https://arxiv.org/html/<id>` and read only the abstract, introduction and conclusion. I did not read methods, experiments, tables, appendices or related work in detail. All six pages opened. Where a model name, score, benchmark or code link was not in those three sections, I say so instead of guessing. Every test below is **UNTESTED**.

---

## 1. Revisiting LLMs as Context Engineers

**arXiv:** 2611.30494

**Claim:** Automatic context engineering by the model itself is not a reliable win. The paper calls this family LLM context engineering (LCE): the model draws instructions or experiences from offline trials and writes them into the prompt or metadata instead of changing weights. It builds a benchmark with different reasoning patterns and asks when and how LCE actually helps. Its finding is that no LCE method beats a simple baseline on every task, and that the gains are tied to how diverse the reasoning failures are, not to how clever the context-writing method is.

**Evidence:** The abstract says LCE methods are compared with different LLM families at 8B size and that there is no single winner for all tasks, even against simple baselines such as chain-of-thought. It reports that performance gains of LCEs are negatively correlated with the diversity of failure modes (`r = -0.5`, `p <= 0.05`) across all datasets and models. The introduction names MIPROv2, GEPA, TF-GRPO and ACE as LCE methods, and names DeepSeek-V3.1-671B, Qwen3-8B and GPT-4.1-mini only as models used in those methods' original evaluations. The conclusion says scaling parameters or generations does not reliably improve LCE effectiveness, that extracted experiences show no consistent reduction in failure-mode diversity over training iterations, and that converting training rollouts into experiences can discard useful information. One mechanism is supported: improved instruction adherence explains some of the success of LCEs, rather than better reasoning.

**Limits:** This studies model-written instructions distilled from offline trials, not hand-written rules, a live multi-turn chat or a bot-to-bot hand-off. It does not measure recency or whether an earlier rule survives a late message. The correlation is across datasets and models, not a causal test for our setting. The read sections do not give per-task score tables or the full model list for the 8B comparison. The conclusion says how to improve LCEs is still open.

**What it means for us:**
- **UCLRCDE:** Do not assume that letting the model write its own rules or case notes improves the Prepare packet. Test any auto-written context against a plain chain-of-thought or verbatim-rule baseline, and keep the raw rule and raw source verbatim because the paper says distillation can discard useful information. Treat "looks well organized" as different from "followed the rule".
- **APCCS:** A hand-off summary produced by the model should not be trusted just because it is an LLM-written experience. Keep live rules verbatim outside the distilled text, and measure adherence separately from reasoning. Since no single method wins, choose per task and keep a regression test.

**Fix or technique:** LCE methods such as MIPROv2, GEPA, TF-GRPO and ACE, which write context from offline trials. The paper's useful output is a caution and an evaluation protocol, not a drop-in technique.

---

## 2. Post-Training Agents for Long-Document Reasoning

**arXiv:** 2611.30090

**Claim:** Professional documents are a long-context workload that needle-style retrieval benchmarks do not capture, because evidence is spread across a long mixed-modality document and the agent must hold scope, exclusions, definitions and visual encodings steady while it reasons. The authors post-train an open-weight model at its full context window on expert tasks with atomic rubrics, and argue that long-context agent evaluation should report accuracy together with the tokens and turns spent. The trajectory evidence is the part relevant to us: training replaces blind retry loops with one up-front check of all sources and extends verification from "the file exists" to "what the file contains".

**Evidence:** The abstract reports, for a ten-domain collection, a median source length of 27 pages (mean 48.8, maximum 873), a third of tasks resting mainly on charts, drawings and maps, and 70.9% requiring two or more reasoning hops. The model is Kimi-K2.7, trained on 1,465 expert-authored tasks with rank-32 adapters: one round of privileged-context on-policy self-distillation, then two rounds of rubric-reward reinforcement learning. Smoothed reward rises from 0.37 to 0.67. On the 100-task GDP.pdf holdout at a 262,144-token window, strict pass rises from 11.0% to 24.5% after the second round, with gains up to 240K input tokens, while mean generated tokens stay flat at 9,803 to 9,733. GPT-5.6 Sol's leaderboard strict pass is 30.7% at 3,422 measured tokens. On 220 out-of-domain GDPval tasks the mean rubric reward rises from 0.571 to 0.746 after the third round, zero-credit tasks fall from 54 to 10, and messages per task fall 18%, from 70.9 to 58.2. The conclusion adds that a paired trajectory replaced a context-thrashing retry loop, described in the abstract as roughly 110 messages with the same statute re-extracted sixteen times, with one up-front check of all sources and a fallback rule, and that the model held a question's scope across pages and modalities after two rounds.

**Limits:** This is post-training, not a prompt-only or phone-core technique, and it uses an open-weight model at a very large context window. It measures professional-document rubric pass, tokens and turns, not a long chat where a late message overrides an earlier rule, and not a bot-to-bot hand-off. The trajectory improvements are qualitative in the read sections. The read sections do not show that a frozen model or a small phone model would copy the same behaviour. The frontier reference is still more accurate at roughly a third of the tokens and under half the turns.

**What it means for us:**
- **UCLRCDE:** Copy the plan, not the training: one up-front check that covers all sources and verifies their content before answering, plus a fallback rule, plus a budget that is measured in tokens and turns as well as accuracy. That is a direct defence against a bot that grabs the latest source and answers before checking the earlier one. Also keep the scope/exclusion list explicit, because the paper says scope held across the long document was part of the gain.
- **APCCS:** At a hand-off, the receiving bot should do a single coverage pass over the packet and the live sources before acting, and should verify contents rather than just hand-off file names. Track messages and turns per task, because a retry loop can look busy while losing the earlier plan. The paper supports the pattern but does not prove it works without training.

**Fix or technique:** Full-context post-training of Kimi-K2.7 with rank-32 adapters, privileged-context on-policy self-distillation and rubric-reward RL. The copyable part is the trajectory policy: up-front all-source check, content verification, fallback rule, and accuracy reported with tokens and turns.

---

## 3. ASCENT: Scale-Complementary External State for Frozen Long-Context Language Models

**arXiv:** 2611.10175

**Claim:** External memory should be treated as a separate axis from reader size. The paper defines scale complementarity: the absolute gain from external state increases when reader capacity and a compact state budget are scaled together. ASCENT keeps every language model frozen and adds a target-blind causal writer that converts the pre-query stream into nested typed state, plus a bounded query-conditioned readout that exposes only query-relevant entries to the reader. Under log loss, the value of a nested refinement is its target-relevant conditional information. The state budget grows while its ratio to model storage falls.

**Evidence:** On official 16K BABILong, Qwen2.5 accuracy gains are 10.50, 78.88 and 82.63 percentage points at 0.5B, 1.5B and 3B parameters, with both adjacent directional contrasts significant after family-wise correction. At 7B, Foundation accuracy is 33.25% while four-slot ASCENT answers every question, capping the accuracy gain at 66.75 points; the 3B-to-7B accuracy increment is -15.88 points [-20.55, -11.20]. The paper therefore says the accuracy claim is established from 0.5B to 3B, while the 7B conclusion rests on the non-saturated negative-log-likelihood factorial. That factorial gives co-scaled NLL gains of 0.388, 2.099 and 7.406 nats at 1.5B, 3B and 7B. Five public 7B-8B readers obtain 66.75-85.63 point gains, and ASCENT exceeds task-trained retrieval checkpoints at the two larger shared scales. The introduction says official RULER and BABILong tasks are included, and the conclusion says the increasing-gain pattern reproduces across model families, tasks and context lengths.

**Limits:** The reader is frozen, but the writer, typed state and readout are a full pipeline, not a prompt. The state schema is specific and the read sections do not show it ported to a chat transcript, a rule list or a bot hand-off. Accuracy gains are established only to 3B; at 7B the accuracy result saturates and is negative from 3B to 7B, while the positive claim moves to a log-loss factorial. That is a warning: more external state does not automatically help a larger reader on exact-answer tasks. The benchmarks are synthetic or QA-style, not legal documents, multi-turn recency or rule compliance. The read sections give no code link.

**What it means for us:**
- **UCLRCDE:** Supports a persistent, typed, append-only state written before the question and read selectively per query, instead of rebuilding memory from the latest turn. The plain-code version is a typed key-facts store (person, date, amount, rule, decision, status) plus a bounded relevance readout into the Prepare packet. But measure the gain at the model size we actually use: the paper's own 7B accuracy result shows the benefit can saturate or reverse.
- **APCCS:** A hand-off should carry typed state and let the receiver read only the entries relevant to the next action, rather than forwarding one flat summary. This gives earlier facts a durable home. It does not show that a small receiving bot will use the state, and it does not test rule compliance, so pair it with an explicit rule block and a behaviour test.

**Fix or technique:** ASCENT: frozen reader plus target-blind causal writer, nested typed state, and bounded query-conditioned readout. It is a system with a writer and a schema, not a text-only trick; the relevant idea for us is typed persistent state with a bounded readout.

---

## 4. Auditing and Adapting kNNGuard for Long-Context Prompts

**arXiv:** 2611.27084

**Claim:** Training-free activation guardrails that work on short inputs degrade on long inputs, and the paper separates three causes: the distribution of last-token hidden states drifts as sequence length grows, the default sentence encoder hard-truncates at 256 tokens, and compressing a multi-thousand-token document into one final-token vector dilutes a localized unsafe statement or a single contradictory sentence. The fixes are a Length-Routed Dual Bank, a long-context embedding model, and Strided Window Pooling over intermediate token positions. The lesson is that scoring one end-of-sequence vector is the wrong way to check a long prompt.

**Evidence:** kNNGuard scores prompts against a reference bank of 50 examples per class using last-token LLM hidden states (LE) and `all-MiniLM-L6-v2` sentence embeddings, fused into FE. The abstract reports that averaged across Qwen3.5-4B and Gemma-4-E4B-it, LE AUROC falls from 0.742 (0.777 and 0.706) to 0.554 (0.587 and 0.521) on Aegis-2.0 content-harm moderation, and from 0.994 (0.995 and 0.992) to 0.556 (0.598 and 0.513) on HaluBench RAG hallucination detection. Dual-bank routing and strided window pooling raise long-context LE from 0.554 to 0.828 (+0.274) and FE from 0.721 to 0.886 (+0.164) on content moderation, with no latency overhead from bank routing. On HaluBench, sentence-embedding kNN stays near random at about 0.46-0.56 AUROC across lengths, while length-matched LE recovers medium-length detection at 0.853 but remains limited on over-1000-token passages at 0.607. The conclusion gives the deployment rules: dual bank by default, strided window pooling for long content moderation, and disable embedding-kNN for RAG hallucination detection.

**Limits:** This classifies prompts for content harm and RAG hallucination; it does not generate answers, keep memory, or test whether a rule is followed. AUROC is not answer accuracy or citation correctness. It needs hidden-state access, so it is not a plain phone-core or closed-API method. It covers two 4B open-weight families and two benchmarks up to 6.5K tokens. The read sections do not test multi-turn chat, bot hand-offs or legal/family-law content, and they do not test recency. The long-passage hallucination result is still weak at 0.607.

**What it means for us:**
- **UCLRCDE:** The direct lesson is about checking, not generating. If we build a check that an earlier fact or answer-critical span survives in a long packet, do not score a single end-of-packet embedding. Score across fixed windows or chunk positions and match the reference examples to the packet's length. The paper's "single-vector signal dilution" is exactly the failure mode that lets a buried earlier fact look absent, or lets a buried contradiction look safe.
- **APCCS:** A hand-off checker that uses one vector for the whole transcript can miss a rule or citation buried in the middle. Use window-level scoring and length-matched control examples. The paper supports the measurement design; it does not show that this preserves rules in a hand-off.

**Fix or technique:** Length-Routed Dual Bank, long-context embeddings (`Qwen3-Embedding-0.6B`) and Strided Window Pooling with Top-2 Mean aggregation. Needs model activations, so only the measurement principle transfers to plain code.

---

## 5. A Comparative Reproducibility Study of Jev and Leading Reranking Models

**arXiv:** 2611.37664 · **Code:** https://github.com/alirezamirrokni/JevRerank

**Claim:** How you ask a model to rank matters more than the model family. The paper maps three relevance paradigms onto Jev, a non-generative decision model that returns calibrated probabilities over typed answer spaces without generating text: pointwise binary, pointwise graded (`Score`), and list-based selection (`Choice`). Pointwise graded scoring is effective and cheap. List-based selection fails badly when passages have a long-tail distribution, for both Jev and generative models, because the listwise paradigm is vulnerable to lost-in-the-middle effects and context-window overflow.

**Evidence:** Fourteen datasets across TREC DL web passage search, BEIR domain-specific retrieval and BRIGHT reasoning-intensive retrieval, with three relevance paradigms reproduced and mapped to Jev's typed primitives. Jev's pointwise graded mode is reported as comparable to GPT-4o-mini while giving up to a 28x speedup and an 80% cost reduction. The abstract and conclusion say list-based selection fails catastrophically on datasets with long-tail passage distributions for both Jev and generative models. The introduction ties that failure to lost-in-the-middle and long-tail distributions, and the conclusion ties it to context-window overflows. The evaluation reranks a BM25 top-100 candidate list. The read sections do not give per-dataset score tables for every baseline.

**Limits:** This is document reranking, not chat memory, rule retention or a bot hand-off. It does not measure earlier-fact recall or rule compliance. The "lost-in-the-middle" point is named but not tested on a multi-turn conversation. Jev is a closed, versioned API with undisclosed architecture and training data; the authors cannot fully rule out test contamination. Results are for BM25 top-100 candidates only, and generative prompts were adapted rather than translated one-to-one. The read sections do not show that pointwise scoring fixes recency bias in a chat.

**What it means for us:**
- **UCLRCDE:** Prefer pointwise, independent scoring of each candidate source or fact, then a deterministic sort or pin, over one "choose the best from this long list" call. A listwise selector over a long packet is exactly the setup the paper says can drop middle items and overflow. This is a plain-code change: score every candidate, keep all above a threshold, and protect the earlier-fact list from being crowded out.
- **APCCS:** Do not ask the receiving bot to pick which earlier rules matter from one long list in a single shot. Expose and score each rule or fact separately, pin the live ones, and let the receiver read them in a fixed order. The paper supports the listwise failure; it does not prove this fixes hand-offs.

**Fix or technique:** Jev typed primitives, especially pointwise graded `Score`, versus list-based `Choice`. The copyable idea is pointwise independent scoring plus a deterministic order, not the closed model.

---

## 6. S2LMR: Supervised Sequential Long-Context Multi-Step Retriever

**arXiv:** 2611.28995

**Claim:** Supervised retrievers fall behind on multi-step long-context retrieval not because supervision is weak, but because training is misaligned with inference in three ways: training negatives are easy unrelated passages while test distractors come from the same context, later hops are trained on the model's own noisy retrieval prefixes, and the scorer ignores where a candidate sits relative to the passages already retrieved. S2LMR is a supervised bi-encoder with same-context negatives, gold-prefix next-evidence supervision, and history-adaptive relative positions, using a single shared Transformer and an explicit textual state that evolves across hops.

**Evidence:** On long-context reasoning, multi-hop QA and needle-in-a-haystack tasks with contexts from 4K to 10M tokens, the abstract says S2LMR performs comparably to state-of-the-art methods and substantially better than prior supervised retrievers. The introduction says it matches or outperforms the RL-based Q-RAG and substantially outperforms Beam Retriever; on BabiLong QA3 it keeps fact EM above 0.95 up to 10M tokens while Beam Retriever reaches only 0.2-0.3. Training takes about 2 hours on a single A6000, with peak performance in 1.4 GPU hours and completion in 2.25 hours, against 3 hours and 54.4 hours for Q-RAG and more than 400 GPU hours for Beam Retriever. The conclusion says the gap was misalignment, not weak supervision, and names heterogeneous retrieval corpora as future work.

**Limits:** This is a trained retriever over long documents, not a chat memory, rule tracker or hand-off protocol. It retrieves evidence; it does not decide which rules are live or which facts are stale. Same-context negatives require access to the whole context. It does not test recency, plan retention or legal rule-following. The read sections do not show a multi-turn conversation or a bot-to-bot hand-off. The explicit textual state is internal to the retriever's hops, not a hand-off packet.

**What it means for us:**
- **UCLRCDE:** Supports multi-step packet building with an explicit running state: what has already been retrieved and what is still missing. Score a candidate relative to that state and to the current hop, not by a position-agnostic rule, and use distractors from the same document as hard negatives in tests. That directly attacks the case where the latest retrieved chunk wins and an earlier relevant chunk is never revisited.
- **APCCS:** At a hand-off, retrieval should be relative to the accumulated state, not from a flat list of all turns, and the earlier turn should be a hard distractor, not an easy irrelevant one. The paper supports the retrieval design, but it is a training pipeline, so only the state-relative, same-context principles are directly usable.

**Fix or technique:** S2LMR: same-context negatives, gold-prefix next-evidence supervision, history-adaptive relative positions, one shared Transformer encoder and an explicit evolving textual state. Requires training; copy the design principles, not the model.

---

## Winners and losers

### What the evidence supports

- **Pointwise scoring beats one long list.** Jev is the strongest direct case in this batch: pointwise graded scoring stays effective and cheap, while list-based selection fails on long-tail passages and overflows. For a bot, this means score each candidate fact or rule on its own instead of asking one call to choose from everything.
- **Do not judge a long packet by one final vector.** kNNGuard shows that length drift, truncation and single-vector dilution hide buried content, and that windowed, length-matched scoring recovers much of it. This is a concrete measurement fix for "the earlier fact is still there but the checker says no".
- **Persistent, typed external state is a real memory axis.** ASCENT's target-blind writer and bounded readout support keeping state across turns rather than rebuilding it from the latest message. But its own 7B result is a caution that more state does not always help a larger reader on exact answers.
- **An up-front all-source check beats a retry loop.** The long-document agent paper reports replacing a context-thrashing loop, roughly 110 messages and the same statute re-extracted sixteen times, with one up-front check and a fallback rule, while holding scope across pages and modalities.
- **Exploit the right negative and the right position.** S2LMR shows that same-context distractors and history-relative position matter for multi-step retrieval, which maps to re-reading earlier turns relative to what is already known instead of letting the newest turn dominate.
- **Treat model-written context as a hypothesis, not an upgrade.** LCE's benchmark finds no universal winner over chain-of-thought, gains that shrink as failure modes diversify, and distillation that can discard useful information. Instruction adherence, not reasoning, explains part of the apparent gain.

### What fails or is oversold

- **Listwise selection over long context.** Jev says this fails catastrophically for both the decision model and generative models when the passage distribution is long-tailed, and ties it to lost-in-the-middle and context overflow.
- **A single end-of-sequence representation as a long-prompt check.** kNNGuard traces the drop to hidden-state drift, hard 256-token truncation and signal dilution; even its best long-passage RAG result is only 0.607 AUROC.
- **Assuming an LLM-written rulebook or experience set is better.** LCE finds no consistent gain over chain-of-thought, weaker gains when failures are diverse, and information loss when rollouts are converted into experiences.
- **Assuming more external state always helps.** ASCENT's accuracy gain is established from 0.5B to 3B; at 7B the accuracy increment from 3B to 7B is -15.88 points, and the positive 7B claim moves to a log-loss factorial.
- **Assuming a retry loop is progress.** The long-document agent paper describes a loop of roughly 110 messages that re-extracted the same statute sixteen times before training replaced it with one up-front check.
- **Assuming any of these fixes "the last message wins".** None of the six tests a long multi-turn chat where a late message overrides an earlier rule, and none tests bot-to-bot rule retention across a hand-off. Jev names lost-in-the-middle but measures reranking; kNNGuard measures guardrail AUROC; ASCENT measures synthetic/QA accuracy; the long-document agent measures rubric pass. The direct recency question is still untested by this batch.

### Three things to test first (quality, not claims)

All data below is made up. No real family-law, client or bot data is used.

**1. Pointwise fact-and-rule retention versus one listwise selector (Jev + kNNGuard).**
- **Baseline:** one listwise prompt over all earlier turns asking the model to pick which facts and rules still matter.
- **With the feature:** score every earlier fact/rule independently against the current turn, keep all above a fixed threshold, pin the live rules in a fixed order, and check presence with window-level (not single-vector) scoring over the packet.
- **Test:** 40 made-up long chats and two-bot hand-offs, each with an early rule or fact and a late distractor that pushes against it; measure earlier-fact recall, rule violations, citation accuracy, tokens and p95 latency.
- **Pass line:** earlier-fact recall up at least 10 percentage points or rule violations down at least 25% relative, zero new wrong citations, p95 within the agreed budget.
- **Possible harm:** more scoring calls and latency, pointwise scores that miss interactions between facts, threshold tuning, and a pinned rule that is stale.
- **Status:** UNTESTED.

**2. Persistent typed state plus one up-front coverage check (ASCENT + long-document agent).**
- **Baseline:** the current summary or Prepare packet rebuilt from the most recent turns, with no typed state and no coverage step.
- **With the feature:** an append-only typed state for people, dates, amounts, rules, decisions and status; a bounded query-conditioned readout into the packet; and a single up-front check that covers all sources and verifies their contents, plus a fallback rule.
- **Test:** 30 made-up hand-offs and long chats where a rule or amount is introduced early and a late message tries to override it; measure earlier-fact recall, scope/rule adherence, tokens and turns per task.
- **Pass line:** earlier-fact recall up at least 10 percentage points, zero rule regressions, tokens up no more than 20%, turns not worse than baseline.
- **Possible harm:** state bloat, stale typed entries, duplication with the summary, extra check cost, and the ASCENT 7B warning that a larger reader may not extract more value from the state.
- **Status:** UNTESTED.

**3. Verbatim hand-written rules versus model-distilled context (LCE + S2LMR).**
- **Baseline:** a model-written rule/experience block distilled from earlier failures, used as the hand-off context.
- **With the feature:** the same context plus a verbatim hand-written rule block pinned outside the distilled text, and same-context hard negatives plus history-relative scoring when re-reading earlier turns.
- **Test:** 40 made-up tasks where the model-written rules are produced from deliberately diverse failures; measure instruction adherence, earlier-fact recall, reasoning accuracy and rule violations.
- **Pass line:** distilled-plus-verbatim is not worse than verbatim alone on any rule violation, and beats the plain chain-of-thought baseline by at least 5 percentage points on adherence or recall; otherwise keep verbatim only.
- **Possible harm:** longer context, distilled text that contradicts or overwrites a live rule, adherence that looks better while reasoning gets worse, and extra retrieval complexity.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
