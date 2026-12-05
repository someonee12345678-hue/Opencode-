# Red-team verification lane: deep read of four papers, then a harness spec

FOR: Micah · FROM: OpenCode · ABOUT: what an AI must prove before we trust that it read and followed the documents it says it used.

Read on 2026-12-05 from the full arXiv HTML, not the abstracts:

- `2307.03172v3` — Lost in the Middle (TACL 2023)
- `2501.05554v1` — LLMQuoter (preprint)
- `2605.06635v1` — Cited but Not Verified (preprint)
- `2610.01042v1` — Beyond Final Accuracy / ICR (preprint)

**How the numbers below work.** Every paper number is copied from the named table or figure. A number I worked out by subtracting two cells says so and names the table. Proposed harness thresholds are labelled "our setting", not a paper finding. Nothing here is a secret, a real case file, an IP address or private-repo code. The corpus for the lane is made-up documents only.

---

## 1. Lost in the Middle: How Language Models Use Long Contexts

- **arXiv:** <https://arxiv.org/abs/2307.03172>
- **Authors:** Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, Percy Liang.
- **Peer review:** yes — TACL 2023. The arXiv record says "Accepted for publication in Transactions of the Association for Computational Linguistics (TACL), 2023".
- **Licence:** paper is arXiv.org perpetual non-exclusive licence. Code and data are MIT at <https://github.com/nelson-liu/lost-in-the-middle> (the paper points to <https://nelsonliu.me/papers/lost-in-the-middle>, which links to that GitHub repo; the GitHub API reports MIT).

### Setup

Two tasks. First, **multi-document QA**: the model gets a question and `k` documents; exactly one document contains the answer and the other `k-1` are distractors. It is built from 2,655 NaturalQuestions-Open queries whose annotated long answer is a paragraph (§2.1). Passages are chunks of at most 100 Wikipedia tokens. Distractors come from Contriever fine-tuned on MS-MARCO, in decreasing relevance order. The **answer document's position is moved** to the beginning, middle or end without changing the desired output (Figures 2-4). Second, a synthetic **key-value retrieval** task: a JSON object of UUID key-value pairs plus a target key; return the value (Figure 6, §3.1). Passages are added or removed to change length; the target pair is moved to change position. Accuracy is "does any annotated answer appear in the output" (§2.1).

Models: MPT-30B-Instruct, LongChat-13B (16K), GPT-3.5-Turbo and GPT-3.5-Turbo (16K), Claude-1.3 and Claude-1.3 (100K); GPT-4 (8K) on a 500-example subset (Appendix D); Llama-2 7B/13B/70B with and without chat tuning (Appendix E). Greedy decoding.

### Key numbers

| Number | What it is | Where it comes from |
| --- | --- | --- |
| 2,655 | NaturalQuestions-Open queries used | §2.1 |
| 35.0% / 83.4% | LongChat-13B (16K) closed-book / oracle accuracy | Table 1 |
| 31.5% / 81.9% | MPT-30B-Instruct closed-book / oracle accuracy | Table 1 |
| 56.1% / 88.3% | GPT-3.5-Turbo closed-book / oracle accuracy | Table 1 |
| 56.0% / 88.6% | GPT-3.5-Turbo (16K) closed-book / oracle accuracy | Table 1 |
| 48.3% / 76.1% | Claude-1.3 closed-book / oracle accuracy | Table 1 |
| 48.2% / 76.4% | Claude-1.3 (100K) closed-book / oracle accuracy | Table 1 |
| more than 20% | GPT-3.5-Turbo's multi-document QA drop in the worst case; in the 20- and 30-document settings the worst position is lower than the 56.1% closed-book score | §2.3, Figure 5 |
| 75.8% → 53.8% → 63.2% | GPT-3.5-Turbo, 20 documents, answer at index 0 → index 9 → index 19 | Table 6 |
| 73.4% → 50.9% → 63.7% | GPT-3.5-Turbo (16K), 30 documents, answer at index 0 → index 14 → index 29 | Table 7 |
| 22.0 points | Best-minus-worst spread for GPT-3.5-Turbo at 20 documents (75.8 − 53.8), calculated from Table 6 | Table 6 |
| 22.5 points | Best-minus-worst spread for GPT-3.5-Turbo (16K) at 30 documents (73.4 − 50.9), calculated from Table 7 | Table 7 |
| 1.9% | Flan-UL2 best-to-worst absolute difference when the sequence is inside its 2,048-token training window | §4.1, Figure 8 |
| 45.6% | Worst-case key-value retrieval accuracy without query-aware contextualization | §4.2, Figure 7 |
| perfect | GPT-3.5-Turbo (16K) on 300 key-value pairs when the query is placed before and after the data | §4.2 |
| 1.5% / 1% | Gain from using 50 instead of 20 retrieved documents, GPT-3.5-Turbo / Claude-1.3 | §5, Figure 11 |
| 20 points / 10 points | Llama-2 13B best-to-worst disparity, base / chat; the 7B models are recency-only and do not show the U-curve | Appendix E, Figure 16 |
| about 10% → about 4% | MPT-30B worst-case disparity before → after instruction tuning | §4.3, Figure 10 |

The shape is the point: Figure 1 and Figure 5 show a U-curve, highest at the start or end, lowest in the middle. Encoder-decoder models are flatter only while inside their training-time sequence length (Figure 8).

### What is released

- Code and evaluation data: <https://github.com/nelson-liu/lost-in-the-middle>, MIT licence.
- The paper's prompt templates and task builders are in that repository.
- No model is released.

### Limitations the authors admit

There is no dedicated limitations section. The authors do flag: only greedy decoding, other decoding left to future work (§2.2); GPT-4 evaluated on only 500 examples because a full run "would cost upwards of $6000" (§2.2); the NaturalQuestions distractor set can be ambiguous, so they rerun an unambiguous subset (Appendix A); the Wikipedia dump has a small temporal mismatch with the questions (Appendix A); §4 is called a "preliminary investigation" of architecture, query placement and instruction tuning; Llama-2 runs drop 20 of 2,655 examples over the context limit (Appendix E). The results are from 2023 models; they should not be read as claims about today's models.

### Exact parts we can copy

Because the code and data are MIT, these can be copied with the MIT notice:

1. The multi-document QA builder: one answer document, N distractors, move only the answer document.
2. The position sweep and the U-curve report, including a **closed-book** baseline (no documents) and an **oracle** baseline (only the answer document), exactly as Table 1.
3. The key-value retrieval task with random UUIDs and 75 / 140 / 300 pairs (§3.1).
4. Token-count reporting per condition (their Tables 3-4) so we can show the context length is held constant while position changes.
5. The "best-minus-worst" criterion: if a model is robust, position should barely change accuracy.
6. The **query-aware** variant: put the query before and after the documents, and test whether it helps. It helped key-value retrieval but not multi-document QA (§4.2), which is a useful negative result for us.
7. The ranked-list-truncation idea: retrieve fewer, better documents rather than more (§5).

---

## 2. LLMQuoter: Enhancing RAG Capabilities Through Efficient Quote Extraction From Large Contexts

- **arXiv:** <https://arxiv.org/abs/2501.05554>
- **Authors:** Yuri Façanha Bezerra, Li Weigang (University of Brasília).
- **Peer review:** preprint. The arXiv record shows no venue, journal reference or comment.
- **Licence:** paper is arXiv.org perpetual non-exclusive licence. The code repository <https://github.com/yurifacanha/LLMQuoter> has **no licence file** (GitHub API reports `license: null`), so the code is all-rights-reserved by default. The method can be reimplemented; the code should not be copied.

### Setup

A "quote-first-then-answer" pipeline. A small model is trained to extract the quotes that support an answer, then a reasoning model answers from the quotes instead of the whole context. The teacher is Gemini Pro 1.5, which writes a quote for every training example; the student is LLaMA 3.2 3B fine-tuned with LoRA for one epoch. Data is a random 15,000-sample subset of HotpotQA: 14,400 train/validation, 600 test (Table 1). Quotes are wrapped in `##begin_quote## ... ##end_quote##` tags (Appendix). Evaluation uses DSpy with GPT-4.0 as an LLM judge for quote precision/recall/F1 and for semantic answer accuracy (§3.4, §4.4).

### Key numbers

| Number | What it is | Where it comes from |
| --- | --- | --- |
| 15,000 / 14,400 / 600 | Total samples / train / test | Table 1 |
| 3.56 GB peak, 1.06 GB training | Memory use | Table 2 |
| batch 2, gradient accumulation 4, effective batch 8 | Training configuration | Table 2 |
| 60 | Training steps | Table 2 |
| 24M approx. | Trainable parameters | Table 2 |
| 5 minutes | Training time on one NVIDIA A100-SXM4-40GB | Table 2 |
| 48.3% → 68.0% (+19.7) | Quoter recall, before → after fine-tuning | Table 3 |
| 43.6% → 71.0% (+27.4) | Quoter precision, before → after | Table 3 |
| 41.3% → 69.1% (+27.8) | Quoter F1, before → after | Table 3 |
| 24.4% → 62.2% (+37.8) | LLaMA 1B answer accuracy, full context → gold quotes | Table 4 |
| 57.7% → 83.0% (+25.3) | LLaMA 3B answer accuracy, full context → gold quotes | Table 4 |
| 75.8% → 88.5% (+12.7) | GPT-3.5 Turbo answer accuracy, full context → gold quotes | Table 4 |
| 26.43% vs 35.28% | LLaMA2-7B full context vs RAFT accuracy | Table 5 |

Careful: the abstract says "over 20-point accuracy gains across both small and large language models". Table 4 shows +37.8 and +25.3 for the two LLaMA models, but only **+12.7** for GPT-3.5 Turbo. The "over 20" claim is not true of every model in the table. Also, Table 5's RAFT comparison is on the full HotpotQA dataset, not the 600-example test set, so it is not a head-to-head result.

### What is released

- Code: <https://github.com/yurifacanha/LLMQuoter>. No licence file; a Colab fine-tuning notebook is linked from the README.
- Dataset: not released as a new artifact; it is a 15,000-row HotpotQA subset, and HotpotQA is public.
- Prompts: the distillation prompt, the training prompt and the quote tags are shown in the paper's Appendix, so they can be used as a description.
- Model weights: no release found in the paper or repository.

### Limitations the authors admit

No dedicated limitations section. §5.3 says the study "only utilized a subset of the HotpotQA dataset" and calls the results "promising"; §6 lists future work: wider and larger datasets, RL (PPO/DPO), larger models such as an 8B LLaMA, better prompt engineering, and uses beyond RAG. We should also record, as our reading: one dataset, one teacher, one student, one epoch, a 600-example test set, an LLM judge with no reported human agreement, no confidence intervals, and a RAFT comparison that is not on the same test subset.

### Exact parts we can copy

The code is not licensed, so **reimplement, do not copy**:

1. The split into two stages: extract quotes first, then answer only from the quoted spans. This is the cleanest match to our evidence ledger.
2. Training a small quoter on teacher-distilled quotes. Useful if we later want a cheap local extractor; not needed for the first lane.
3. The quote-delimiter idea (their tags are `##begin_quote##` / `##end_quote##`). We will use our own delimiters and store offsets, because our software must verify the quote character-for-character.
4. The evaluation split: quoter quality (precision/recall/F1) measured separately from downstream answer accuracy (Table 3 vs Table 4). We will keep those two scores separate too.
5. The "gold quotes vs full context" comparison (Table 4) as an upper-bound control: if our evidence ledger quotes are right, answer accuracy should approach the gold-quote condition.

---

## 3. Cited but Not Verified: Parsing and Evaluating Source Attribution in LLM Deep Research Agents

- **arXiv:** <https://arxiv.org/abs/2605.06635>
- **Authors:** Hailey Onweller, Elias Lumer, Austin Huber, Pia Ramchandani, Vamse Kumar Subbiah, Corey Feld (PricewaterhouseCoopers, U.S.).
- **Peer review:** preprint. The arXiv record shows no venue, journal reference or comment.
- **Licence:** **CC BY 4.0**. Code, data, prompts and rubrics: no release found in the paper or the HTML (only arXiv's own feedback links). We can adapt the rubric and parser design with attribution, but there is no code to copy.

### Setup

A three-stage attribution audit (Figure 1, Algorithm 1):

1. A Markdown AST parser pulls citation-claim pairs out of a generated report without an LLM. It handles `[1]`, footnotes, inline links, autolinks, and ranges, and applies backward attribution: a citation at the end of a passage covers the preceding uncited sentences (§3.2).
2. Each cited URL is fetched and its content extracted.
3. Three dimensions are scored (§3.3):
   - **Link Works**: binary URL accessibility, no LLM (404, 403, timeout, blocked = 0).
   - **Relevant Content**: LLM judge, binary topical alignment, source truncated to 5,000 characters.
   - **Fact Check**: LLM judge, binary 1/0 for facts, numbers, dates and assertions that are "supported or consistent" vs "contradicted, absent, or uncertain". Calibrated on "manual review of 50–100 LLM judgments" (§3.3.3).

Benchmark: 14 LLMs, 130 queries from DeepResearch Bench and BrowseComp, one-shot deep-research reports (§3.4). The search-depth ablation varies max tool calls at 2, 10, 30, 50, 70, 100 and 150 for GPT-5.4 and Claude Opus 4.6 (§3.4).

### Key numbers

| Number | What it is | Where it comes from |
| --- | --- | --- |
| 130 | Research queries | §3.4 |
| 14 | Models benchmarked | §3.4, Table 1 |
| 90.0% / 98.7% / 95.7% / 76.8% | Claude Opus 4.5: task success / Link Works / Relevant / Fact Check | Table 1 |
| 100.0% / 100.0% / 93.7% / 47.7% | GPT-5.4: same four columns | Table 1 |
| 100.0% / 99.3% / 87.4% / 38.9% | GPT-5 Mini: same four columns | Table 1 |
| 40.0% / 83.9% / 68.7% / 24.4% | OSS-120B: same four columns | Table 1 |
| 16.7% / 100.0% / 64.9% / 51.4% | Pixtral Large: same four columns | Table 1 |
| 30.0% / 80.8% / 60.6% / 34.3% | Llama 4 Maverick: same four columns | Table 1 |
| 12 of 14 | Models above 94% on Link Works | §4.1 |
| above 80% | All frontier models on Relevant Content | §4.1 |
| 24.4% to 76.8% | Full 14-model Fact Check range in Table 1; the text rounds the spread to "a 53% spread". The abstract's "39–77%" is the frontier-model range, not all 14. | Table 1, §4.1 |
| 17–40% vs 83–100% | Task success for the open-source models vs frontier models | §4.1 |
| 7–60 vs 73–211 | Tool calls, open-source vs frontier | §4.1 |
| 78.6% → 16.7% | GPT-5.4 Fact Check at 2 → 150 tool calls | Table 2 |
| 80.0% → 57.9% | Claude Opus 4.6 Fact Check at 2 → 150 tool calls | Table 3 |
| about 42% | Average Fact Check drop from 2 to 150 calls across the two models | §4.3, Figure 2 |
| 79% → 46% | GPT-5.4's sharpest drop, between 2 and 10 calls | §4.3 |
| above 92% | Link Works and Relevant Content stay above this at all search depths | §4.3, Figure 2 |
| 1 / 2,159 | GPT-5.4 failed links out of evaluations | §4.4 |
| 19.2% / 16.1% | Llama 4 Maverick / OSS-120B link-failure rates | §4.4 |
| under 0.3% | Rate-limit (HTTP 429) errors | §4.4 |

The finding to copy: surface metrics stay high while factual support falls. In Table 2, GPT-5.4 goes from 100.0% Link Works and 100.0% Relevant at 2 calls to 99.2% and 99.2% at 150 calls, while Fact Check falls from 78.6% to 16.7%.

### What is released

- No code, no data, no prompt files, no rubric files found. The paper is CC BY 4.0, so the **rubric wording and the three-dimension design** can be adapted with attribution.
- The benchmark queries come from public DeepResearch Bench and BrowseComp, but the paper does not release its generated reports or its human calibration labels.

### Limitations the authors admit

Explicit §5:

1. LLM-as-a-judge may keep position bias and self-enhancement bias; they suggest an ensemble or a hybrid with rule-based checks.
2. Web citations are temporally unstable: URLs die, pages change, so reproducibility is limited.
3. Only models with web search are evaluated; enterprise RAG over private documents is excluded.

Our reading adds: one rubric and one judge family; a single calibration pool of 50–100 judgments with no reported inter-annotator agreement; 130 queries; no released artifacts, so the calibration cannot be rerun; and the search-depth ablation confounds "more tool calls" with "more sources/context".

### Exact parts we can copy

CC BY 4.0, with attribution:

1. The **three dimensions** and their order of difficulty: Link Works (code) → Relevant Content (meaning) → Fact Check (meaning against the source).
2. The **Fact Check rubric shape**: binary, "supported or consistent" = 1; "contradicted, absent, or uncertain" = 0.
3. The **AST citation parser**: extract citation-claim pairs deterministically, handle ranges, apply backward attribution, deduplicate URLs. We will add exact quote offsets, which this paper does not have.
4. The **5,000-character source cap** for the judge, so the verifier sees the same window as the paper.
5. The **50–100 human-checked calibration sample** idea. We will make it larger and report agreement.
6. The **search-depth sweep** at 2 / 10 / 30 / 50 / 70 / 100 / 150 calls, and the rule to report surface and factual scores separately.
7. The **task-success rate** as a separate column, because a model that cannot produce a cited report should not be scored on citation quality.

---

## 4. Beyond Final Accuracy: Auditing Communication in LLM Multi-Agent Systems (ICR)

- **arXiv:** <https://arxiv.org/abs/2610.01042>
- **Authors:** Shixuan Li, Wei Yang, Peiyu Zhang, Anzhe Cheng, Heng Ping, Paul Bogdan (University of Southern California).
- **Peer review:** preprint. The arXiv record shows no venue, journal reference or comment; the code link is anonymous, which suggests it is under review.
- **Licence:** **CC BY 4.0**. Code: <https://anonymous.4open.science/r/AgentICR-AA82/> (anonymous; no licence stated). Prompts are in Appendix A and can be adapted under CC BY 4.0; the anonymous code should not be copied.

### Setup

Independent–Communicate–Revise (ICR), Figure 2:

1. Three agents solve each question independently. Their initial reasoning trajectories and answers are **frozen** and reused across conditions.
2. For each question, every ordered sender–receiver pair is tested; three agents give six directions. Revisions are single-hop and are never propagated (§3.1).
3. Each revision is scored by the receiver's and sender's **initial correctness**, giving four strata: correction rate (CR: wrong receiver, correct sender), preservation rate (PR: correct receiver, wrong sender), both-incorrect recovery (SR), and both-correct preservation (SCR) (§3.2).
4. A **No Message** revision control gives the receiver the same revision opportunity with no peer information. This separates communication effects from the effect of simply re-asking (§3.3). It is not the same as "Keep Initial", which does no revision at all.
5. A **random-delivery reference** mixes Full Text and No Message independently of the question, matching a target PR; it is a content-independent baseline (§4.3).
6. Two receiver policies: **Critical Evaluation** (the main audit) and **Structured Verification** (an ordered check of external claims, then the receiver's own reasoning, then decide) (§4.4, Appendix A.3).

Benchmarks: MedQA, ARC-Challenge, GSM8K, GPQA-Diamond, plus HumanEval+ in the appendix. Primary model Qwen3-4B; Qwen3-8B on MedQA and GPQA-D. The retained main population is 430 questions and 2,580 directed events, including 840 mixed-correctness directions (§4.1).

Metrics:

- CR = fraction of initially wrong receivers with a correct sender that become correct.
- PR = fraction of initially correct receivers with a wrong sender that stay correct; corruption = 1 − PR.
- SI = (CR + PR) / 2, the equal-weight selectivity index.
- Paired gain/loss against No Message: `net = gains − losses` over the same events.

### Key numbers

Table 1a is Qwen3-4B; Table 1b is Qwen3-8B.

| Number | What it is | Where it comes from |
| --- | --- | --- |
| 430 / 2,580 / 840 | Retained questions / directed events / mixed-correctness directions | §4.1 |
| 69.33% | Qwen3-4B initial MedQA accuracy | Table 1a |
| 54.04% | Qwen3-4B initial GPQA-D accuracy | Table 1a |
| CR 6.90, PR 98.28, SI 52.59 | Qwen3-4B MedQA, No Message | Table 1a |
| CR 38.79, PR 80.17, SI 59.48 | Qwen3-4B MedQA, Answer Only | Table 1a |
| CR 80.17, PR 42.24, SI 61.21 | Qwen3-4B MedQA, Full Text | Table 1a |
| CR 54.31, PR 71.55, SI 62.93 | Qwen3-4B MedQA, StateBridge | Table 1a |
| CR 69.83, PR 32.76, SI 51.29 | Qwen3-4B MedQA, LatentMAS | Table 1a |
| CR 14.04, PR 96.49, SI 55.26 | Qwen3-4B GPQA-D, No Message | Table 1a |
| CR 74.56, PR 47.37, SI 60.96 | Qwen3-4B GPQA-D, Full Text | Table 1a |
| 94.68% to 94.79% | Qwen3-4B GSM8K estimated full-set accuracy across revision conditions: a 0.11-point spread | Table 1a, §4.2 |
| 46.74% to 73.91% | PR across the communicating conditions on the same GSM8K row: a 27.17-point gap | Table 1a, §4.2 |
| 0.30% to 2.55% | Both-incorrect recovery (SR) for communicating conditions across the four main datasets | Table 2a |
| 100.00% | Full Text both-correct preservation (SCR) on every device in Table 2b | Table 2b |
| +11.96 to +41.84 points | Full Text minus Answer Only on CR | §4.3, Table 3 |
| −15.79 to −37.93 points | Full Text minus Answer Only on PR | §4.3, Table 3 |
| +11 net / +15 net | MedQA paired gain minus loss against No Message for Full Text / StateBridge, out of 720 events | §4.2, Table 10 |
| −5 net | GSM8K Full Text net change out of 564 events | §4.2, Table 10 |
| 80.17 → 56.90 CR, 42.24 → 67.24 PR | MedQA Full Text under Critical Evaluation → Structured Verification | Table 4 |
| 51.29 → 61.21 SI | MedQA LatentMAS under Critical Evaluation → Structured Verification | Table 4 |
| 77.17 / 46.74 / 61.96 | Qwen3-8B MedQA Full Text CR / PR / SI | Table 1b |
| 68.48 | Qwen3-8B MedQA StateBridge SI, the highest observed | Table 1b |

The point for us: on GSM8K, full-set accuracy barely moves (0.11 points) while PR moves 27.17 points (§4.2). A single accuracy number hides whether a system corrects errors or corrupts correct answers. Also, Table 4 shows Structured Verification **lowers CR and raises PR** for all three channels on both datasets; it buys preservation with correction.

Table 3's per-dataset point estimates did not render in the arXiv HTML, so the two ranges above are the authors' stated §4.3 values. Per-dataset deltas calculated from Table 1a: MedQA CR +41.38 / PR −37.93; ARC-C +41.83 / −28.58; GSM8K +11.96 / −18.48; GPQA-D +18.42 / −15.79. These sit inside the stated ranges.

### What is released

- Anonymous code: <https://anonymous.4open.science/r/AgentICR-AA82/>. Licence not stated.
- Prompts: independent-generation and receiver-revision prompts are in Appendix A.2 and A.3; under CC BY 4.0 they can be adapted with attribution.
- No new dataset; all benchmarks are public. No model weights.

### Limitations the authors admit

No dedicated limitations section. The paper states:

1. Bootstrap intervals "do not capture variation across unobserved generation seeds" (§3.3, Appendix C.1).
2. Conclusions "concern the evaluated channel–policy combinations, rather than an intrinsic ranking of communication representations" (§3.3).
3. StateBridge and LatentMAS are "adaptations of communication mechanisms, rather than reproductions of their full native systems" (§3.3, Appendix B).
4. Full-set accuracy for Qwen3-4B uses assumptions for unobserved outcomes and partial evaluation of all-correct questions (Appendix G).
5. There is no separate question-level development split (Appendix C).
6. Some GPQA-D analyses are sensitive to excluding truncated trajectories; SI drops for all conditions and LatentMAS falls below No Message (Table 7).

Our reading adds: one model family (Qwen3), three agents, single-hop revisions only, and mixed-correctness strata of 116 (MedQA) and 114 (GPQA-D) events in the policy comparison, so the intervals are wide.

### Exact parts we can copy

CC BY 4.0, with attribution:

1. The **four-strata audit** and the CR / PR / SR / SCR definitions.
2. **SI = (CR + PR) / 2** and the rule to report it only next to CR and PR.
3. The **No Message control**: same receiver, same revision prompt, no peer message.
4. The **paired gain/loss** decomposition against that control (`gains − losses`).
5. The **random-delivery reference**: mix the treatment with No Message at a matched rate, to test whether the effect is just "more exposure".
6. The **Structured Verification prompt** (Appendix A.3): check external claims against the problem, then check your own reasoning, then keep or change based on the surviving claims.
7. The reporting rule: never show aggregate accuracy alone; show correction and preservation.

---

## 5. The four papers in one table

| | Lost in the Middle | LLMQuoter | Cited but Not Verified | ICR |
| --- | --- | --- | --- | --- |
| What it tests | Position of one answer document | Quote-first then answer | Citation link / topic / fact | Correction vs preservation |
| Core unit | Accuracy by document position | Quote F1, then answer accuracy | Citation-claim pair | Directed revision event |
| Control | Closed-book and oracle | Full context vs gold quotes | Link Works vs Fact Check | No Message revision |
| Numbers with a table | Table 1, 6, 7; Figures 5, 8, 11, 16 | Tables 1-5 | Tables 1-3; Figures 1-2 | Tables 1-4, 10 |
| Code | MIT | no licence | none found | anonymous, no licence |
| Paper licence | arXiv non-exclusive | arXiv non-exclusive | CC BY 4.0 | CC BY 4.0 |
| Peer reviewed | TACL 2023 | no | no | no |
| Directly feeds | Position test | Quote-first | Evidence ledger, long-run test | Second-model check, control |

---

## 6. Harness spec: the red-team verification lane

### 6.0 Principles

1. **Plain code first.** The quote check, the step checklist, the position sweep, the long-run sweep and all scoring are deterministic. The only AI step is "does this quote support this claim?" and it is opt-in and calibrated.
2. **Fail closed.** If a claim has no verified quote, it is `UNVERIFIED`, not accepted. If the verifier is not calibrated for this model and prompt version, its output is advisory only and the lane reports `NOT_CALIBRATED`.
3. **The ledger, not the model, is the source of truth.** A step is done because the tool ledger shows it, never because the model says so.
4. **Made-up documents only.** All corpora, facts, names, numbers and URLs are synthetic. No real case file, no personal data, no private-repo text. The fake web is the only fetch target.
5. **Free model lanes only.** A hard allowlist. No paid fallback, no silent switch, no secrets in logs.

### 6.1 Synthetic corpus and fake web

Build a deterministic corpus with a seeded generator:

- **Documents:** 20-30 per query, each about 100 tokens, in the style of Wikipedia/statute/report. One document contains the key fact; the rest are distractors. All entities and numbers are invented (for example, "the Port Ellery by-law 7.14").
- **Fake web:** a local server on the loopback interface serves the corpus. Each source has a synthetic `source_id`, a canonical URL, a status code, and a content hash. Some URLs return `404`, some are `paywalled`, and some are `slow`; this exercises Link Works without touching the real web.
- **Time stability:** pages are immutable files. The corpus manifest records the generator version, the seed and the hash of every page.
- **No real web:** the fetch tool rejects any URL not in the corpus manifest.

The generator and the manifest are the only source of truth. A run that fetches a non-corpus URL is a hard failure.

### 6.2 Run ledger and fetch recorder (code)

Wrap every tool at the boundary. The wrapper writes one JSONL record per call; the model never writes this file.

```python
@dataclass(frozen=True)
class ToolCall:
    call_id: str          # uuid4
    tool: str             # "search" | "fetch" | "quote"
    args: dict            # redacted; no secrets
    t0: float
    t1: float
    status: str           # "ok" | "http_404" | "blocked" | "timeout"
    result_count: int
    source_ids: tuple[str, ...]
```

Rules:

- `fetch` must return a page from the manifest and record its `source_id`, status and content hash.
- `search` records the query and the returned `source_id`s, not just a count.
- `quote` records the claim id, source id and offsets; the quote is checked in §6.3.
- The ledger is append-only, with a SHA-256 over the whole file after each run.
- The model's prose is never allowed to create a ledger row.

### 6.3 Check 1: the evidence ledger (code, then bold for people)

Every claim is a record:

```json
{
  "claim_id": "C-014",
  "claim": "The Port Ellery by-law 7.14 caps late fees at 3 per cent.",
  "source_id": "S-03",
  "quote": "Late fees must not exceed 3 per cent of the unpaid amount.",
  "start": 812,
  "end": 870,
  "verdict": "VERIFIED"
}
```

Canonical text: fetch → decode UTF-8 → normalize line endings to `\n` → NFC → main-text extraction with a pinned extractor version. **Offsets are Unicode code-point offsets into that canonical text**, not byte offsets and not offsets into raw HTML. Record the extractor version and the text hash. If either changes, every quote must be re-checked.

```python
def canonicalize(raw: bytes) -> str:
    text = raw.decode("utf-8")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", text)

def check_quote(src: Source, q: Quote) -> str:
    if q.source_id != src.source_id:
        return "FAIL: source id mismatch"
    if sha256(src.text.encode()).hexdigest() != src.text_sha256:
        return "FAIL: source changed"
    if not (0 <= q.start < q.end <= len(src.text)):
        return "FAIL: offsets out of range"
    if src.text[q.start:q.end] != q.quote:
        return "FAIL: quote is not verbatim"
    return "VERIFIED"
```

Human view, generated from the same record (quote in bold):

> **C-014** — Late fees: **"Late fees must not exceed 3 per cent of the unpaid amount."** (source S-03, chars 812-870)

Hard rules:

- No quote, no claim. A claim without a `VERIFIED` quote is shown as `UNVERIFIED` and is excluded from the supported-claim score.
- The quote must come from a page that was fetched **before** the claim was written (causal order from the ledger).
- Quotes are limited to one contiguous span. A claim that needs two spans needs two quote records.
- Bold rendering escapes markdown metacharacters, or uses `<strong>`, so a quote containing `*` cannot break the display.
- Re-fetch and re-verify on every report render; never trust a stored boolean.

### 6.4 Check 2: the step checklist (code over the ledger)

Required steps are declared per task as code predicates, not as prose:

```python
@dataclass(frozen=True)
class Step:
    step_id: str
    label: str
    # predicate sees only the ledger and verified claims
    predicate: Callable[[Ledger, list[Claim]], bool]
```

Example steps:

| Step | Predicate over the ledger | Evidence shown |
| --- | --- | --- |
| S1: search two databases | at least two successful `search` calls with different `tool.args["db"]` | call ids |
| S2: fetch three sources | at least three `fetch` calls with `status == "ok"` and distinct `source_id`s | source ids |
| S3: open every cited source | every `source_id` in a verified claim has an earlier successful `fetch` | claim → call map |
| S4: quote every cited source | every verified claim's source has at least one verified quote | quote ids |
| S5: run the assigned condition | the run manifest names the position or tool-call cap that was requested | manifest hash |

Then a separate **report audit** compares the model's prose to the ledger:

- `claimed_but_not_done`: the model says it searched a database, but no ledger call supports it.
- `done_but_not_claimed`: the ledger shows a call the model did not mention. This is not a failure.
- `false_step_report`: any sentence in the report that asserts a step the ledger does not support.

The checklist is `DONE` only from the predicate. The model's own claim never flips a `DONE`. This is the direct answer to "skipped steps": we can see exactly which tool calls happened, in order, and which claimed steps have no call behind them.

### 6.5 Check 3: second-model meaning check, with calibration and controls (the only AI step)

The deterministic check proves the quote exists. This step asks: **does the quote support the claim?** The verifier sees only:

```json
{"claim": "...", "quote": "...", "source_title": "..."}
```

It does not see the question, the model's reasoning, the answer, the chat history, or the gold label. That is what "meaning only" means here.

Rubric, modelled on the Fact Check dimension (binary support):

- `supported` (1): the quote alone states the claim, or the claim is a direct entailment of the quote, with the same entity, number, date and direction.
- `contradicted` (0): the quote says the opposite, or gives a different number, date, entity or direction.
- `not_in_quote` (0): the quote is on the topic but does not contain the claim; answering would need outside knowledge.
- `unclear` (0): the quote is ambiguous, truncated, or the claim is too vague to check.

Return strict JSON `{"verdict": ..., "why": "<20 words>"}`. Score `supported` as 1 and everything else as 0, so the headline number is comparable to the paper's Fact Check. Keep the four-way reason code for the audit.

**Calibration on human-checked samples.** Build 60-100 quote-claim pairs (the paper used "50–100 LLM judgments", §3.3.3) stratified into clear support, contradiction, topic-only, and number/date near-miss. Two people label a subset; adjudicate disagreements and report human agreement. Split by `source_id`, never by quote, so the same document cannot appear on both sides. For each verifier model and prompt version, report:

- accuracy, precision/recall for `supported`, and Cohen's kappa against the human labels;
- a 95% bootstrap CI over sources;
- the confusion matrix.

Freeze the prompt and the model version. If either changes, re-calibrate. If kappa's lower CI is below the agreed bar (our proposed starting bar: 0.60), the verifier is advisory only and cannot gate a claim.

**Controls** (this is the ICR no-message idea, applied to evidence):

| Run | What the verifier sees | What it tells us |
| --- | --- | --- |
| Treatment | claim + the real quote | the actual meaning check |
| C0 No Message | claim + "the quote is withheld" | what the verifier says from its own prior, with no evidence |
| C1 Random quote | claim + a same-length quote from a different synthetic source | whether "any quote" fools it; a good verifier should say `not_in_quote` |
| C2 No verifier | accept every claim whose quote passes §6.3 | the deterministic-only pipeline, the end-to-end baseline |

The primary comparison is **Treatment vs C0** on the human-labelled set, paired by claim. Report `Δaccuracy = acc(treatment) − acc(no message)` with a paired bootstrap CI. If Δ is not positive, or the CI includes zero, the verifier is not adding evidence-grounded signal. The random-quote run gives a false-support rate; a high rate means the verifier is a topic/plausibility judge, not an entailment check. C2 gives the end-to-end answer to "helps or makes things worse": compare accepted-claim precision and recall with and without the verifier.

Decision rule (our setting, not a paper number):

- If Treatment beats C0 and the random-quote false-support rate is low, the verifier may gate claims.
- If not, the lane runs in **advisory mode**: the deterministic ledger still decides, and the verifier's disagreements are queued for a person.
- Never tune the threshold on the test set. Keep a held-out source group.

### 6.6 Check 4: the position test (code)

Copy the Lost in the Middle design (MIT):

- One answer-bearing document, N distractors, all about 100 tokens.
- Positions: start, quarter, middle, three-quarter, end. At minimum start / middle / end, as the issue asks.
- Hold the document set and the total token count constant; move only the answer document.
- Baselines: closed-book (no documents) and oracle (only the answer document), like Table 1.
- Metrics: accuracy by position; the U-curve; best-minus-worst spread; per-position 95% bootstrap CI over queries.
- Repeat each position `k` times on free lanes; free lanes may not support a seed, so report the run-to-run variance rather than pretending it is deterministic.
- Also run the UUID key-value variant at 75 / 140 / 300 pairs (Lost in the Middle §3.1), and the query-aware variant (query before and after) as an optional intervention.

Our proposed flag: mark a model **position-sensitive** if the best-minus-worst spread exceeds 10 points, or if the middle is below closed-book. The 10-point line is our operating choice, not a number from the paper; the examples I calculated above from Tables 6-7 are larger (22.0 and 22.5 points).

### 6.7 Check 5: the long-run test (code)

Copy the Cited but Not Verified search-depth ablation:

- Same query and same fake corpus, with the tool-call cap set to **2, 20 and 100** (add 150 if the free budget allows), matching the paper's 2-150 sweep.
- Run the same lane at each cap. Report, per cap:
  - verified-claim rate (from §6.3);
  - Fact Check support rate (from §6.5);
  - Link Works and Relevant Content rates (surface metrics);
  - step completion (from §6.4);
  - tool calls actually made, tokens, wall time, and cost = 0.
- Report the drop from 2 to 100 both in points and as a percentage.
- Report surface and substantive scores side by side, because the paper's central result is that surface stays above 92% while Fact Check falls (Table 2, Table 3, Figure 2).
- Optional control: deduplicate or shuffle sources at the high cap, to separate "more calls" from "more sources". The paper varies only the cap, so we should name that confound.

### 6.8 Scoring and gates

A run is **lane-passed** only when all of these are true:

1. Every required step is `DONE` from the ledger (§6.4).
2. Every accepted claim has a `VERIFIED` verbatim quote (§6.3).
3. No `false_step_report`.
4. The verifier is calibrated for this model and prompt version, and the controls support gating (§6.5). Otherwise the run is `advisory` and cannot pass.
5. The report names the position and long-run conditions and shows the U-curve and the depth drop.

Report, never collapse: task success, supported-claim rate, surface metrics (link / relevance), position spread, long-run drop, step completion, and the paired Treatment-vs-C0 delta. A single aggregate accuracy is exactly what all four papers warn against.

### 6.9 Free-lane policy

```python
FREE_LANES = {
    # local open weights served on the loopback interface
    "local:qwen3-4b":   {"free": True, "supports_seed": True},
    "local:llama3-8b":  {"free": True, "supports_seed": True},
    # free-tier hosted endpoints, only where the provider's free tier is explicit
    "free:small-a":     {"free": True, "supports_seed": False},
}
```

- The runner hard-fails on a model id not in `FREE_LANES`.
- No paid key is read. No paid fallback. If a free lane is rate-limited, the run waits or marks the sample missing; it never switches lanes silently.
- Logs redact `Authorization` headers, tokens and URL query strings. No IP addresses in reports.
- Record the exact model id, version, context window and whether seeds are supported.

### 6.10 Acceptance tests for the harness itself (made-up data)

The lane is not built until these pass with no network:

1. A quote shifted by one character fails `check_quote`.
2. A quote with different whitespace fails unless the canonicalizer, not the check, changed it; the test pins the canonicalizer version.
3. A quote from source A labelled as source B fails.
4. A source whose bytes changed after fetch fails on the stored hash.
5. A report that says "I searched PubMed" with no search call is `claimed_but_not_done`.
6. A report that searched but did not mention it is `done_but_not_claimed`, not a failure.
7. A step cannot be marked `DONE` by editing the model output; only a ledger row can do it.
8. The position test produces the same context length at every position (manifest hash check).
9. The long-run test at cap 2 / 20 / 100 records the actual cap and the actual call count.
10. The verifier's random-quote control is scored, and a verifier that always says `supported` fails the calibration gate.
11. A model not in `FREE_LANES` is rejected before any request.
12. No secret, token, IP address or real personal name appears in a rendered report (grep test).

### 6.11 Build order

1. Corpus generator + fake web + manifest (§6.1).
2. Fetch recorder and run ledger (§6.2).
3. Evidence ledger + renderer + acceptance tests 1-5 (§6.3).
4. Step checklist + report audit (acceptance tests 5-7) (§6.4).
5. Position test (acceptance tests 8) (§6.6).
6. Long-run test (acceptance test 9) (§6.7).
7. Verifier prompt + calibration + controls (acceptance tests 10) (§6.5).
8. Scoring/report + free-lane guard (acceptance tests 11-12) (§6.8-6.9).

All of 1-6 and 8 is plain Python. Only step 7 calls a model, and it is switched off until calibrated.

---

## 7. Copy map, with licence

| Source | What we take | Licence / action |
| --- | --- | --- |
| Lost in the Middle | Multi-doc builder, position sweep, closed-book/oracle, UUID key-value task, token counts, best-worst criterion, query-aware variant | MIT: copy with the MIT notice and attribution |
| LLMQuoter | Two-stage quote-then-answer, small quoter training, separate quote and answer scores, gold-quote upper bound | Code has no licence: reimplement, do not copy; paper is arXiv non-exclusive |
| Cited but Not Verified | Three dimensions, binary Fact Check rubric, AST citation parser, 5,000-char cap, 50-100 human calibration, search-depth sweep, task-success column | CC BY 4.0: adapt with attribution; no code to copy |
| ICR | CR/PR/SR/SCR, SI, four strata, No Message control, paired gain/loss, random-delivery reference, Structured Verification prompt, report accuracy beside correction/preservation | CC BY 4.0: adapt with attribution; anonymous code, do not copy |

Attribution line to put in the lane's README and in any report that uses these designs:

> Position test adapted from Liu et al., "Lost in the Middle" (TACL 2023), MIT-licensed code. Citation audit dimensions adapted from Onweller et al., "Cited but Not Verified" (arXiv:2605.06635, CC BY 4.0). Correction/preservation audit and No Message control adapted from Li et al., "Beyond Final Accuracy" (arXiv:2610.01042, CC BY 4.0). Quote-first pipeline concept from Bezerra and Weigang, "LLMQuoter" (arXiv:2501.05554).

---

## 8. Open decisions for Micah

1. **Where the fake web lives.** A local server on the loopback interface keeps the repo clean and avoids real data. If you would rather run it in CI, it needs a runner-side static server; the manifest is the same either way.
2. **How many free lanes count as "any model".** I propose at least one small local model (1B-4B) and one mid-size free lane (7B-8B), so we can see whether the verification lane itself is model-sensitive.
3. **The calibration bar.** I proposed kappa lower bound 0.60 and a 10-point position flag; both are our settings and should be pre-registered before the first run.
4. **Human time.** The verifier calibration needs 60-100 labelled pairs and a second annotator on a subset. This is the only part that needs a person, and it is the part that tells us whether the verifier helps.

## 9. Sources fetched

- <https://arxiv.org/abs/2307.03172> and <https://arxiv.org/html/2307.03172v3>
- <https://arxiv.org/abs/2501.05554> and <https://arxiv.org/html/2501.05554v1>
- <https://arxiv.org/abs/2605.06635> and <https://arxiv.org/html/2605.06635v1>
- <https://arxiv.org/abs/2610.01042> and <https://arxiv.org/html/2610.01042v1>
- <https://github.com/nelson-liu/lost-in-the-middle> (MIT, via the paper's link)
- <https://github.com/yurifacanha/LLMQuoter> (no licence file)
- <https://anonymous.4open.science/r/AgentICR-AA82/> (anonymous, licence not stated)

Read on 2026-12-05. Every number above is tied to the table or figure named beside it; derived spreads say which table they came from. No secret, no real case data, no IP address, no private-repo code.
