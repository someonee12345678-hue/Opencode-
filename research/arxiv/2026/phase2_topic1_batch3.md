# arXiv 2026, phase 2, topic 1, deep read batch 3

FOR: Micah · FROM: OpenCode · ABOUT: six papers flagged `deep-read candidate` on their abstract cards, all aimed at the same question: what would help stop a bot from favouring the last message and losing earlier facts, rules or plans in a long chat or across a bot hand-off?

Scope: for each paper I opened the arXiv HTML page at `https://arxiv.org/html/<id>` and read only the abstract, introduction and conclusion. I did not read methods, experiments, tables, appendices or related work in detail. All six pages opened. Where a model name, score, benchmark or code link was not in those three sections, I say so instead of guessing. Every test below is **UNTESTED**.

---

## 1. DMC-5: Dual-Model Collaboration with Cache-aware Context Compression for Long-horizon Agents

**arXiv:** 2611.30412

**Claim:** Long-horizon agent cost should be treated as an end-to-end problem, not as a token-compression-ratio problem. DMC-5 splits the work: a general compressor reads an Append-only Canonical View of the full raw trajectory, while a specialized agent reads only a compact Decision View with recent raw interactions. YAMATO keeps execution-critical state during lossy compression by pinning pointers to raw actions, tool results and work-product updates, then restoring from the raw records instead of letting the model rewrite them. It also keeps a persistent failure ledger and provenance tags.

**Evidence:** AppWorld, OfficeBench and 8-objective QA. The abstract, introduction and conclusion all report the same ranges: agent-model input down 38.5–57.0%, end-to-end cost down 14.5–28.0%, compressor cache-hit rates of 78.0–85.0%, and task performance up 1.0–5.8% over the uncompressed baseline. The read sections do not name the compressor model, the agent model, or per-benchmark score tables.

**Limits:** This is agent-trajectory compression with two models and a cache-pricing assumption; it is not a prompt-only phone-core technique. It does not test a long multi-turn chat where the last message dominates, nor a hand-off where earlier rules must stay live. The benchmarks are agent tasks, not family-law questions or bot-to-bot protocols. The read sections do not give a model list or a rule-following measurement.

**What it means for us:**
- **UCLRCDE:** Strong support for keeping the full raw source retrievable while the Prepare packet stays compact. The useful plain-code idea is pinned pointers plus deterministic restoration: the packet can summarise, but every answer-critical fact, date, amount and citation should point back to a raw record that is never rewritten by the summariser. The failure ledger is a concrete way to keep earlier dead ends from being repeated.
- **APCCS:** Supports a hand-off that keeps a raw transcript behind a compact summary and pins live rules, decisions and known failures instead of recursively rewriting them. This directly targets summary drift, but it does not prove that a bot will obey the pinned rules; that still needs a behaviour test.

**Fix or technique:** DMC-5 with YAMATO: dual-model compression, append-only canonical history, compact decision view, pinned raw pointers, deterministic restoration, failure ledger and provenance. It needs a two-model pipeline, not a drop-in prompt.

---

## 2. Does Context Compression Preserve Refusal Alignment?

**arXiv:** 2611.06380

**Claim:** Semantic preservation is not behavioural preservation. Encoder-based context compression can keep reconstruction fidelity high while systematically weakening refusal behaviour in instruction-tuned models. The proposed Memory Steering intervention edits compressed memory along a learned refusal direction and restores refusal without retraining.

**Evidence:** The abstract says the effect holds across model families and compression architectures. The introduction names ICAE and ARC and gives one concrete example: Mistral-7B-Instruct-v0.2 refusal drops from 62.82% to 10.9% under compression. Mechanistic analysis with decoder-level linear probing finds that compression attenuates activation along the decoder's learned refusal direction. Memory Steering recovers near-baseline refusal while preserving response quality on benign inputs. The read sections do not give the full benchmark list or per-benchmark tables.

**Limits:** This measures refusal alignment, not factual recall, citation accuracy, rule-following or recency. The setting encodes the entire user request into compressed representation space, which is not the same as a text summary of a long chat. Memory Steering needs access to the compressed representation and a refusal direction; it is not a plain-text prompt fix. The read sections do not show a multi-turn chat, a bot hand-off, or a legal/family-law task.

**What it means for us:**
- **UCLRCDE:** The warning is bigger than safety: a compressed packet can look faithful and still lose the behaviour that matters. Packet checks should test whether the bot still follows the rule, not only whether the source text is reconstructable. Keep live rules verbatim outside the compressed summary and test compliance after compression.
- **APCCS:** A compressed handoff may silently weaken guardrails or rule-following. Re-inject the live rules in raw text at the handoff and measure rule violations, not just answer quality. The paper supports the risk; it does not prove this fixes hand-offs.

**Fix or technique:** Memory Steering, an inference-time edit in compressed representation space. It needs a fixed-length compression architecture and a learned refusal direction; not phone-core or prompt-only.

---

## 3. HeadMem: Turning an LLM's Retrieval Heads into a Compact Memory for Later Question

**arXiv:** 2611.41395

**Claim:** A frozen LLM already contains a retriever. Its retrieval heads, detected once per model, can find evidence even when their keys are computed before any question exists and the question is read alone. HeadMem stores only product-quantized keys of those heads, then lets each head's own softmax score stored positions and select tokens to re-read. It needs no training, no extra model and no pass over the context per question.

**Evidence:** On Llama-3.1-8B, HeadMem uses 16 detected heads, stores keys at 448 B per token, and is described as using 290x less memory than the full KV cache; HeadMem-2 uses two heads at 32 B per token. At 128k tokens the 16 heads place the answer inside a 2,048-token selection for 80.9% of development questions, against 69.3% for BM25. On RULER-MQ, four KV compression methods score 6.9–10.3 where the full cache scores 69.4. HeadMem beats all four compression methods on its own, keeps over 90% of the full-budget score at every length when sharing a budget with StreamingLLM or SnapKV, and fused with BM25 or a dense retriever beats BM25 and reranked dense RAG at 128k on Llama-3.1-8B and Qwen2.5-7B. HeadMem-2 answers eight questions on a 128k context 13x faster than the full cache at a score not significantly different from it. The read sections also mention long chat histories, 1M-token inputs and the no-word-overlap case. The introduction mentions Mistral and Qwen2.5 in the mechanism discussion; the read sections do not give a code link.

**Limits:** It needs access to the model's attention heads and keys, so it is not available to a plain-text phone core or a closed API. It retrieves evidence tokens; it does not decide which rules are live or which facts are stale. The evaluation is multi-question long-context QA, not a single evolving chat with changing rules. Storage is small but nonzero. Detection is per model. The read sections do not test bot hand-offs or legal rule-following.

**What it means for us:**
- **UCLRCDE:** Supports building a compact index over sources before the question arrives, then scoring that index per query and re-reading only the best evidence. The Prepare packet can be assembled from a re-readable index instead of compressing everything uniformly. On a phone core we cannot read retrieval heads, so the testable version is a plain BM25/dense index plus a fixed reading budget, with the HeadMem result as motivation for query-agnostic indexing and BM25 fusion.
- **APCCS:** Supports keeping a compact index of earlier turns and re-reading the relevant ones at hand-off, so an earlier fact can come back instead of losing to the last message. It does not tell us how to keep a rule live, so pair it with an explicit rule block and test earlier-fact recall.

**Fix or technique:** HeadMem: detect retrieval heads once, store compressed head keys, score positions with each head's softmax, re-read a fixed token budget. Training-free, but model-internal.

---

## 4. Preview-Guided Memory: Learning to Reread for Long-Context Reasoning

**arXiv:** 2611.39321

**Claim:** Single-pass readers must decide what to retain before seeing later chunks, and they read every chunk whether or not it matters. Preview-Guided Memory first writes a short, question-independent preview of each chunk and groups neighbouring previews into pages. A learned selector uses the pages and the question to choose which chunks to read in detail in a second pass. The reader then processes the selected chunks in order, using the matching preview page when updating memory. The reader stays fixed; only the selector is trained, first with supporting-fact supervision and then with reinforcement learning that rewards answer quality and evidence coverage, with a bonus for reading less when the answer is correct.

**Evidence:** HQA and LongBench v2. The abstract says PGM-Selective-7B reached state of the art on both with fewer tokens for reasoning. The introduction says it achieves higher accuracy with fewer tokens on both. The conclusion says that, relative to PGM-ReadAll, PGM-Selective improves HQA answer quality and reduces token use, while keeping comparable accuracy at lower token cost on LongBench v2. The read sections do not give numeric score tables, the full baseline list, or the base reader name beyond PGM-Selective-7B.

**Limits:** The selector is trained, so this is not a prompt-only fix. Evaluated on long-document QA, not multi-turn chat, bot hand-offs or rule-following. Previews are question-independent, which helps when the question is known but does not solve a rule that changes mid-chat. The conclusion names incremental preview generation for dynamically growing contexts as future work, so live growing chats are explicitly not covered.

**What it means for us:**
- **UCLRCDE:** Supports a cheap preview pass over candidate sources before building the detailed Prepare packet, then selecting only the chunks that earn a detailed read. A plain-code version is a short preview per source plus a selector rule, not the trained model. Keeping evidence coverage in the reward is a useful reminder to check that the packet still covers the supporting facts, not just the answer.
- **APCCS:** Suggests previewing earlier turns and re-reading selected ones instead of letting the latest turn win. But dynamic incremental previewing is future work, so for a live chat this is a design idea, not evidence.

**Fix or technique:** PGM: preview, group previews into pages, select chunks, then read in order and update memory. Requires training the selector; not drop-in.

---

## 5. QRAE: Query-Relevant Attention Entropy for Context Compression in DeepSearch Agents

**arXiv:** 2611.07976

**Claim:** QRAE decides which intact retrieved chunks should persist across DeepSearch reasoning steps by using sparse evidence-assessment heads. It scores bounded candidate batches with paired prefills: a query-free control suppresses shared attention responses, and normalized entropy measures how broadly the positive response spreads within each chunk. High-scoring chunks enter a persistent evidence whitelist and stay in the reasoning context; uncertain chunks stay outside the context in a candidate cache for later reevaluation. It needs no extra generative compression pass and does not modify the attention operator.

**Evidence:** Multiple DeepSearch benchmarks and reasoning models. The abstract and conclusion report an average task-success gain of 2.35 percentage points, with end-to-end latency down about 30% and reported token usage down about 45%. The conclusion says this is averaged equally across six model–benchmark settings and generalizes to hybrid Mamba–Transformer and sparse-attention models; the abstract says it also holds for a model with nearly 100B parameters. The read sections do not name the specific benchmarks or models.

**Limits:** It needs model-internal attention and hooks, so it is not a plain phone-core or closed-API technique. It targets web-search DeepSearch agents, not a long chat with rules, plans or bot hand-offs. A persistent whitelist can keep stale chunks as easily as useful ones. The read sections do not test recency, rule-following, legal facts or hand-offs.

**What it means for us:**
- **UCLRCDE:** Supports keeping a whitelist of confirmed high-value evidence and a separate candidate cache for uncertain items, instead of deleting anything not obviously relevant to the current query. A plain-text version is a pinned key-facts list plus a deferred-candidates list that is rechecked before answering. This gives earlier facts a path back into the packet.
- **APCCS:** Supports deferring uncertain earlier turns rather than dropping them, so a later question can re-admit them. It does not show that deferred chunks include rules or that a bot will use them at a hand-off; test that directly.

**Fix or technique:** QRAE online chunk admission with a persistent evidence whitelist and a candidate cache. Needs attention hooks; not text-only.

---

## 6. MINE: A Training-Free Defense against Indirect Prompt Injection via Mutual Information and Embedding Variance

**arXiv:** 2611.34188

**Claim:** Defend by maximising relevance, not by detecting attacks. MINE is a training-free, attack-agnostic pre-LLM filter that selects the spans most relevant to the user query from retrieved context. It maximises mutual information between spans and the query while penalising semantic variance among the selected spans, on the argument that injected spans violate both properties. It also works as a query-conditioned reranker.

**Evidence:** Four datasets: Inj-SQuAD and Inj-TriviaQA for short context, the new LC-Inj-SQuAD for long context, and InjecAgent for agent tool-call injection. LC-Inj-SQuAD averages 4,032 words per context. Across three LLMs and five static attack types, the abstract says MINE gives the best accuracy–security trade-off among training-free defenses. The introduction reports attack success rate at most 3.31% on static attacks across the evaluated LLMs and attack types. Under a fully adaptive attacker it remains the only usable defense, but attack success rises to 23.20%. The abstract says it has the lowest inference latency on long contexts. The read sections do not name the LLMs or the embedding model.

**Limits:** This is a security filter, not a memory or recency mechanism. It removes spans that look irrelevant or malicious; it does not guarantee that an earlier legitimate fact or live rule survives selection. An adaptive attacker still reaches 23.20% attack success. It needs embeddings and a relevance objective, so it is not a pure prompt. The read sections do not test multi-turn chat or bot-to-bot hand-offs, though tool-call injection is tested.

**What it means for us:**
- **UCLRCDE:** Supports query-relevance filtering of retrieved spans before they enter the Prepare packet, which helps keep poisoned or distracting text out and keeps the packet focused. But relevance filtering can also drop an earlier fact that the current query does not mention, so it cannot be the only preservation check. Pair it with a pinned rule/fact whitelist and measure earlier-fact recall.
- **APCCS:** Supports filtering tool output and hand-off text for injected instructions while keeping the rest. Earlier legitimate rules still need an explicit protected channel; MINE does not provide one.

**Fix or technique:** MINE: span selection that maximises mutual information with the query and penalises embedding variance. Training-free, but needs embeddings and an optimiser over span weights.

---

## Winners and losers

### What the evidence supports

- **Keep the raw source and a compact view separately.** DMC-5 is the clearest case: full history stays in an append-only canonical view, the agent sees a compact decision view, and pinned pointers restore critical records without model rewriting. That is the strongest pattern in this batch for lost facts and hand-offs.
- **Check behaviour, not only content, after compression.** The refusal-alignment paper shows that high reconstruction fidelity can coexist with broken refusal behaviour. Any packet-compression check should include a behavioural probe, not just an entity/content check.
- **Build a reusable index before the question.** HeadMem shows a compact query-agnostic key index can serve later questions and combine with BM25/dense retrieval. The model-internal version is not ours, but the indexing principle is.
- **Preview before deciding what to keep.** PGM supports a cheap first pass and a selected detailed read, with evidence coverage in the objective. This directly addresses deciding retention before later content is seen.
- **Keep a whitelist and a deferred candidate cache.** QRAE's persistent admission plus recheckable candidates is a concrete way to avoid permanent loss of earlier material.
- **Relevance filtering can defend the packet.** MINE shows a training-free relevance filter can cut indirect prompt injection and stay usable under an adaptive attacker, with low long-context latency.

### What fails or is oversold

- **Recursive summary without raw anchors.** DMC-5 names semantic drift as the failure of recursive summary and adds pinned raw restoration. Do not let a hand-off summary be the only copy of a rule or fact.
- **Assuming semantic preservation is enough.** The refusal paper shows the assumption is false for an alignment-relevant behaviour.
- **Compressing before the question exists.** HeadMem and QRAE both argue that deciding what to keep before the query loses evidence; PGM makes the same point for single-pass readers.
- **Single-pass retention decisions.** PGM's core criticism is deciding what to remember before seeing later chunks.
- **Detection-only injection defence.** MINE argues prompt-engineering and supervised detectors are brittle or attack-specific; its own adaptive-attack number (23.20% ASR) also shows relevance filtering is not a guarantee.
- **Assuming any of these fixes "the last message wins".** None of the six tests a long multi-turn chat where a late message overrides earlier rules. DMC-5 is the closest hand-off-adjacent result, but it measures agent task performance, not bot-to-bot rule retention. PGM explicitly leaves dynamic growing contexts for future work. The direct recency question remains untested by this batch.

### Three things to test first (quality, not claims)

All data below is made up. No real family-law, client or bot data is used.

**1. Raw-anchored pin-and-pointer packet (UCLRCDE, DMC-5-inspired).**
- **Baseline:** the current Prepare packet, one clean packet, no raw-pointer layer.
- **With the feature:** keep the full source retrievable, build the compact packet with pinned pointers to every answer-critical name, date, amount and citation, keep recent raw turns, and add a short earlier-decisions/failure list that is never rewritten by the summariser.
- **Test:** 40 made-up BC family-law questions with deliberate late distractor messages; measure answer accuracy, earlier-fact recall, citation accuracy and p95 latency.
- **Pass line:** +10 percentage points in earlier-fact recall or answer accuracy, zero new wrong citations, p95 under 2 seconds.
- **Possible harm:** longer packet, stale pointers, pointer/summary mismatch, extra complexity, and a summariser that still overwrites the live rule.
- **Status:** UNTESTED.

**2. Live-rule refresh plus behaviour probe at APCCS hand-off (refusal paper + DMC-5).**
- **Baseline:** the current compressed hand-off transcript.
- **With the feature:** keep the live rules verbatim outside the summary, repeat the top three at the end of the hand-off, pin the raw records they depend on, and run a short post-hand-off compliance probe before the next task.
- **Test:** 20 made-up two-hand-off bot tasks where a rule is introduced early and a distracting late message pushes against it; measure rule violations, earlier-fact retention, task completion, contradiction rate and token cost.
- **Pass line:** rule violations down at least 25% relative, earlier-fact retention up at least 10 percentage points, task completion not down more than 5 points, token cost inside the agreed budget.
- **Possible harm:** token cost, duplicated or stale rules, summary drift, and a probe that passes while the real task still fails.
- **Status:** UNTESTED.

**3. Preview plus deferred-candidate cache (PGM + QRAE).**
- **Baseline:** raw full context for the packet, or an aggressive single-pass summary.
- **With the feature:** write a short preview for each candidate source or turn, select which to read in detail, pin confirmed evidence, and hold uncertain items in a separate candidate cache that is rechecked before the answer.
- **Test:** 40 made-up questions whose evidence is split between early and late chunks, with a late distractor and one rule that only matters at the end; measure earlier-fact recall, answer accuracy, evidence coverage, tokens and latency.
- **Pass line:** earlier-fact recall up at least 10 percentage points, answer accuracy within 5 points of raw, tokens down at least 30%, no new wrong citations.
- **Possible harm:** the preview misses the key chunk, the candidate cache grows without bound, rechecking adds latency, and a stale cached item looks current.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
