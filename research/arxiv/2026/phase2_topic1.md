# arXiv 2026, phase 2, topic 1: recency bias and lost context

FOR: Micah · FROM: OpenCode · ABOUT: the top 6 Topic 1 papers in `research/arxiv/2026/shortlist.md`.

Scope: this run used a smaller reading set after the first attempt ran out of time. For each paper I read the arXiv HTML page at `https://arxiv.org/html/<id>` and only the abstract, introduction and conclusion. I did not read methods, experiments, tables or appendices in detail. All six HTML pages opened. Where a model name, score or checkpoint was not in those three sections, I say so instead of guessing. Every test below is **UNTESTED**.

---

## 1. Beyond Compressing Everything: Contrastive Memory Learning for Selective Context Compression (CoMem)

**arXiv:** 2611.16384 · **Code:** https://github.com/scar-on/CoMem

**Claim:** Context compression should be query-guided, not query-agnostic. CoMem learns memory slots conditioned on both the document and the query, using contrastive compressor learning with same-context hard negatives and bidirectional attention among memory slots.

**Evidence:** Four question-answering benchmarks and RULER-NIAH. The intro says CoMem can beat the original context on LLM-as-judge at "4 compression" on several benchmarks and remains competitive at "64 compression". The abstract, introduction and conclusion do not name the base models or give per-benchmark score tables.

**Limits:** This is soft-token compression that needs a trained compressor; it is not a prompt-only technique. It compresses one document for one query, not a stream of user turns, bot handoffs or rules. The judge is an LLM. Training and GPU inference are not phone-core compatible, and the read sections do not show a multi-turn chat test.

**What it means for us:**
- **UCLRCDE:** Supports making the Prepare packet query-conditioned: select and keep facts that answer the current question instead of compressing the file uniformly. It suggests ordering evidence around the query and not treating all sections equally. Copy the selection principle into plain code; do not copy the soft-token model. A query-specific key-facts block or short relevance summary is the testable plain-text version.
- **APCCS:** Supports compressing tool output or history differently for the next action. It does not test rules, handoffs or bot memory.

**Fix or technique:** CoMem, a query-guided selective compressor with contrastive learning and bidirectional memory slots. Code exists, but it is a training pipeline, not a phone feature. Treat it as an idea source unless a helper-lane model is available.

---

## 2. From Dilution to Alignment: Understanding and Mitigating Long-Context Safety Degradation (SALSA)

**arXiv:** 2612.01078

**Claim:** Long-context safety degrades through two coupled mechanisms: attention to the risky query is diluted as context grows, and safety perception in MLP layers declines. SALSA combines response-level safety judgment training (SA-GSPO) with in-reasoning segment summaries distilled into a prompt-free policy (SS-OPSD), plus an EMA anchor on benign samples.

**Evidence:** The analysis uses safety-vector projection on the LongSafety dataset. The conclusion says SALSA also improves robustness to Many-shot Jailbreaking while keeping general capability and over-refusal largely stable. The abstract, introduction and conclusion give no numeric safety rates or model names; those are in sections not read this run.

**Limits:** This is safety-refusal alignment, not factual recall, citation accuracy or recency of user facts. It needs policy training and self-distillation, not a prompt-only fix. The read sections name only LongSafety and Many-shot Jailbreaking, with no legal, customer-support or multi-bot handoff evaluation. No code link is in the shortlist.

**What it means for us:**
- **UCLRCDE:** Supports the warning that a long packet can dilute the key fact. The useful plain-code idea is a segment summary that restates answer-critical facts near the decision point, not the RL machinery. Because the paper trains the behavior, test a prompt-time summary before claiming it works.
- **APCCS:** Rules buried in a long chat can lose force. Repeating a short rules summary at each handoff is plausible, but this paper measures safety refusal, not rule-following.

**Fix or technique:** SALSA (SA-GSPO + SS-OPSD + EMA anchor). Requires fine-tuning; not a drop-in inference fix.

---

## 3. Tools Need Not Speak in Text: Latent Context Compression for Agents (Coca-Cola)

**arXiv:** 2611.06500 · **Code:** https://github.com/THU-Agent/Coca-cola

**Claim:** Agents should not have to read raw tool output as text. Coca-Cola compresses tool observations into continuous latent tokens injected into the agent's embedding space, and uses action-preserving training so the next-action distribution stays close under full and compressed observations.

**Evidence:** Web-search agents on four QA benchmarks and two model families. Token consumption falls 70.01%–89.24% and end-to-end runtime falls 24.45%–55.97%, while task performance improves; the intro says it gets the best EM and F1 in six of eight model-dataset settings. Tool observations reach 96.7% of context by Step 4. The base model names are not in the read sections.

**Limits:** Requires a trained compressor and access to the agent's embedding space. It is not a text-prompt technique and not phone-core compatible. It tests web-search ReAct agents only, not multi-turn bot handoffs, rules or legal documents.

**What it means for us:**
- **UCLRCDE:** Strong evidence that tool or retrieval output can crowd out task-relevant text. Supports keeping a compact, decision-relevant extract instead of pasting raw results. Latent tokens are not available in a plain-text phone core, so copy the test, not the model: does compression keep the fact needed for the next step?
- **APCCS:** Supports compressing tool output at a bot handoff while preserving what the next bot needs to act. Does not test rules or handoff protocols.

**Fix or technique:** Coca-Cola, latent tool-observation compression with action-preserving training. Code exists, but it needs model-internal access and training.

---

## 4. Anchored and Aging: A Deep Dive into What Attention Sinks Do in Next-Scale Visual Autoregression

**arXiv:** 2612.01437 · **Code:** https://github.com/g1239/DeepSink

**Claim:** In next-scale visual autoregression, attention sinks are not idle outlets. Early sinks are anchored to the model's own grid but still carry image content; later sinks are aging caches that shift step by step from synthesizing new content to referencing what the image already contains.

**Evidence:** All 512 heads of Infinity-2B. The intro reports that the two earliest scales hold 65–69% of all sink mass at the final step, most current-scale sinks come from layers 0–7, and most early-sink mass comes from layers 24–31. Frozen caches are followed from 4x4 to 24x24. The paper measures image-quality metrics, not a text benchmark.

**Limits:** This is image generation, one model family, and an internal attention analysis. It is not a text LLM chat study and says nothing directly about prompt ordering, multi-turn text, legal facts or bot rules. Transfer to our projects is analogical only.

**What it means for us:**
- **UCLRCDE:** Weak direct support. The analogy is that early context can be an anchor rather than dead weight, and old context may become reference rather than active instruction. That is consistent with keeping a stable case frame or instructions early, but it is not evidence for text packets; do not treat it as proof.
- **APCCS:** Same weak analogy: early rules may anchor behavior, while old handoff text may be treated as reference. Suggests re-stating live rules near the end instead of assuming the opening prompt still controls the bot, but this needs a text test.

**Fix or technique:** An analysis lens for next-scale attention sinks. The code is a research tool, not a product fix.

---

## 5. How Does Soft Context Compression Adapt to New Knowledge? Test-Time Refinement on Top of Supervised Training

**arXiv:** 2612.00825 · **Code:** https://github.com/Yuchi017/soft-compression-new-knowledge

**Claim:** Soft context compressors that look good on Wikipedia QA lose answer-critical entities on new or unfamiliar information. Label-free test-time refinement of each passage's stored vectors, using the generator's reconstruction loss, recovers part of that gap and transfers to published compressors.

**Evidence:** Three kinds of new information: knowledge updates, new events and unfamiliar web sources, tested on NQ-Swap, Swap, Update, Fresh and Web QA. PISCO trails its raw-passage reader by 22–28 points and xRAG by more than 50 points. Four times more familiar-data training gains 6–12 points. Refinement adds 2.1–6.8 points at every training scale; 1k new-data questions plus refinement matches 5–10k; 10–20 gradient steps recover 17–57% of the gap. Two backbones are used, but their names are not in the read sections.

**Limits:** The analysis uses the gold passage. Multi-hop questions over several new passages are untested. Longer runs and branches are single runs, though the main regimes use three seeds. Refined vectors still stay below the raw passage. The study uses 8 vectors per 128-token passage and calls this not a deployable system. Gradient analysis is on one model. Refinement needs gradient steps, so it is not phone-core friendly.

**What it means for us:**
- **UCLRCDE:** Strong support for not over-compressing retrieved passages: keep entities, dates, amounts and answer-bearing spans. A plain-code implication is an entity-preserving packet or summary, plus a check that every answer-critical entity from the source survives. The refinement loop itself needs gradients; copy the diagnosis and the entity check.
- **APCCS:** Compressed handoffs are likely to drop names and rules, and the paper notes that a model can answer from memory over a source. Supports a handoff check that key entities and rules are still present after compression.

**Fix or technique:** Test-time refinement of stored passage vectors with reconstruction loss. Code exists, but it needs a frozen generator and gradients.

---

## 6. ZenMargin: Margin-Refined Two-Limb FP4 Attention for Long-Context Language Models

**arXiv:** 2611.39144 · **Code:** https://github.com/wrencanfly/ZenMargin

**Claim:** Long-context 4-bit attention need not keep an FP16 KV backup. ZenMargin smooths keys with causal centering and a Hadamard transform, splits each KV pair into a primary 4-bit tensor and a residual 4-bit tensor under a shared scale, and uses an online score-margin gate to refine only near-peak blocks.

**Evidence:** Six open LLMs on one RTX 5090 up to 128K context. It reaches 867–967 TFLOPS on real activations (4.0–4.4x FlashAttention-2 and 1.5–1.6x SageAttention2++), reads only the primary limb for 95–99% of blocks, cuts KV-cache memory 44% below BF16, and lifts 32-layer serving throughput 2.1–2.9x over FlashInfer BF16. Without retraining it matches BF16 accuracy on full 13-task RULER up to 67.6K and on LongBench. Models named in the read sections include Qwen2.5-7B, Nanbeige-3B, Llama-3.1-8B, Phi-4-mini and DeepSeek-R1-Distill-Llama-8B.

**Limits:** Hardware-specific (SM120 / RTX 5090) and not a prompt-level recency technique. It has no multi-turn, rule-following or legal task. At 8K the 16-stage local window dominates, and it stores more KV bytes than FP8 and than 1-limb XQA. Kernels target one consumer GPU. The conclusion also reports a teacher-forced exact-match gap to BF16 and leaves large-scale Long-CoT reasoning accuracy for future work.

**What it means for us:**
- **UCLRCDE:** No direct support for the Prepare packet. It matters only if the helper lane later serves long context on this hardware. It does show that careful quantization need not destroy retrieval fidelity, but it does not test packet order, repetition or lost facts.
- **APCCS:** Infrastructure only; no evidence about bot handoffs or rules.

**Fix or technique:** ZenMargin two-limb NVFP4 attention and ZenMargin-Cache. Code exists, but it is CUDA-kernel work, not a phone feature.

---

## Winners and losers

### What the evidence supports

- **Query-conditioned selection over compressing everything.** CoMem's central argument and the new-information study both point the same way: what to keep depends on the question, and uniform compression loses answer-critical detail.
- **Entity-preserving compression.** The test-time refinement paper is the clearest evidence here: compressors lose the entities a correct answer needs, especially on updated or unfamiliar material. Keep named entities, dates, amounts and answer-bearing spans.
- **Action-preserving compression of tool output.** Coca-Cola shows large token and runtime savings for web-search agents, but only with a trained latent compressor.
- **Segment summaries that restate key information near the decision.** SALSA's SS-OPSD supports the mechanism, and the paper shows it works after training. The inference-time, prompt-only version is not tested by SALSA and remains a hypothesis for us.
- **Careful low-bit attention with retrieval-aware gating.** ZenMargin supports this at the serving layer, on one GPU family, for retrieval benchmarks. It says nothing about context order or recency.
- **Early-context anchoring.** The next-scale visual paper supports this only as an analogy. It is not evidence about text prompts.

### What fails or is oversold

- **Query-agnostic "compress everything".** CoMem argues against it, and the new-information paper shows the damage on unfamiliar material.
- **Text summarization or token pruning as a complete answer.** Coca-Cola says text-level compression has an inherent ratio limit; the refinement paper shows compressors still lose entities even when they look good on Wikipedia QA.
- **Assuming a long context is free or safe.** SALSA finds safety degradation as input length grows even with benign context; CoMem lists distractors and diluted attention as costs.
- **Treating attention sinks as idle outlets.** The visual paper says they are not idle; importing LLM sink fixes into next-scale models is said to mislead.
- **Uniform 4-bit attention or proxy selective FP16.** ZenMargin says uniform FP4 degrades retrieval and proxy FP16 fallback forces a full-precision KV cache.
- **Assuming any of these papers fixes multi-turn recency bias.** None of the six tests a long multi-turn chat, bot handoff or rule-following setting. The strongest direct evidence is about single-query document/tool compression, not "the last message wins".

### Three things to test first (quality, not claims)

**1. Query-first packet order plus key-facts restatement (UCLRCDE).**
- **Baseline:** the current Prepare packet, one clean packet, no query-specific reordering.
- **With the feature:** the same packet, but the question and the top answer-bearing spans (entity, date, amount) are placed last and repeated in a five-line key-facts block.
- **Test:** 40 made-up BC family-law questions; measure answer accuracy, entity recall, citation accuracy and p95 latency.
- **Pass line:** +10 percentage points in answer accuracy or entity recall, zero new wrong citations, p95 under 2 seconds.
- **Possible harm:** longer packet, repetition, token cost, and a summary that contradicts the source.
- **Status:** UNTESTED.

**2. Segment summary plus live-rule refresh at APCCS handoff.**
- **Baseline:** the current handoff transcript.
- **With the feature:** a short summary of earlier decisions and rules at each handoff, plus the top three live rules repeated at the end.
- **Test:** 20 made-up multi-turn bot tasks with two handoffs; measure rule violations, task completion, contradiction rate and tokens.
- **Pass line:** rule violations down at least 25% relative, task completion not down more than 5 points, token cost within the agreed budget.
- **Possible harm:** summary drift, an omitted rule, extra tokens, and bots treating stale text as current.
- **Status:** UNTESTED.

**3. Compression stress test: raw vs summary vs entity-preserving packet.**
- **Baseline:** raw retrieved passages.
- **With the feature:** first an aggressive text summary, then an entity-preserving compression that must retain named entities, dates, amounts and answer-bearing spans.
- **Test:** 40 made-up questions, including updated and unfamiliar facts; measure entity recall, answer accuracy, citation accuracy and token count.
- **Pass line:** entity recall at least 95% of raw, answer accuracy within 5 points of raw, tokens down at least 30%.
- **Possible harm:** false confidence in a lossy summary, and a model answering from memory instead of the packet.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
