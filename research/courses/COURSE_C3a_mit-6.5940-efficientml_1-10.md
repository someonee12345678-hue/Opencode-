# Course notes C3a — MIT 6.5940 EfficientML.ai / TinyML (Fall 2026), videos 1–10 + labs 0–5

FOR: Micah (UCLRCDE, APCCS, phone) · FROM: OpenCode (research) · DATE: 2026-12-10 · ISSUE: #294.

**Scope.** This is the first half of the 20-video Fall 2026 playlist — videos 1–10 — plus the
student lab repository (labs 0–5) as one extra row. Video 10 is MCUNet, already deep-read by
Muse, so its row stays short. Videos 1–9 were only at index level before; they are deep-read
here. Free routes only: official course site, the public playlist, the student labs, and
public lecture-note repos. No sign-up, no paid key, no video downloaded.

**Sources consulted.** Fall 2026 course page and schedule
(<https://hanlab.mit.edu/courses/2026-fall-65940>), the course home
(<https://efficientml.ai/>), the 20-video playlist
(<https://www.youtube.com/playlist?list=PLH7PIPKvCm38>), the student lab repo
(<https://github.com/Melody-Zhou/mit-6.5940-tinyml-fall2026>), and public detailed notes
(<https://github.com/afondiel/MIT-6.5940-Notes-Labs>, <https://github.com/erectbranch/MIT-Efficient-AI>).
The 2026 schedule, the repo's 20-note index, and the playlist all agree on this order.
"Chapter I / Chapter II" are framing slides with no separate video, so the 20 videos are the
20 numbered lectures.

## Coverage

| No. | Video / source | What I read | Verdict |
| --- | --- | --- | --- |
| 1 | Lecture 1 — Introduction | Full 2026 video transcript + 2026 slide list | toolbox |
| 2 | Lecture 2 — Basics of Deep Learning | Detailed public notes (afondiel) + 2026 slide list | toolbox |
| 3 | Lecture 3 — Pruning and Sparsity (Part I) | Detailed public notes + 2026 slide list | win |
| 4 | Lecture 4 — Pruning and Sparsity (Part II) | Detailed public notes + 2026 slide list | toolbox |
| 5 | Lecture 5 — Quantization (Part I) | Detailed public notes + 2026 slide list | win |
| 6 | Lecture 6 — Quantization (Part II) | Detailed public notes + 2026 slide list | win |
| 7 | Lecture 7 — Neural Architecture Search (Part I) | Detailed public notes + 2026 slide list | toolbox |
| 8 | Lecture 8 — Neural Architecture Search (Part II) | Detailed public notes + 2026 slide list | win |
| 9 | Lecture 9 — Knowledge Distillation | Detailed public notes + 2026 slide list | win |
| 10 | Lecture 10 — MCUNet | Muse already deep-read it; schedule + repo index only | toolbox (Muse covered) |
| 11 | Labs 0–5 (student repo) | Repo README, lab1 README, lab5 README + full lab 5 report | win |

## Top 5 ideas from this range

Ordered by impact on the open problems, best first. Each names the problem and the exact place
it plugs in.

1. **Compress the middle of long judgments before the `read` step (P3).** Lecture 6's KV-cache
   quantization and Lecture 1's sparse-attention example both say: you do not need every token.
   Build a `compress_context()` between `engine.py`'s fetch and `prompts.read_prompt` that keeps
   the attention sinks (first/last paragraphs), the sentences that contain issue terms, party
   names and dates, and drops the rest. This attacks lost-in-the-middle at the source and fits
   the existing `MAX_INPUT_CHARS = 20000` ceiling, instead of truncating the tail and losing
   the deciding passage. Pairs with the `key_passage_recall_by_position` bar in
   `research/prototypes/certification/STANDARD_v0.md`.

2. **Turn `StepLog` into a latency predictor and route by it (P1, P7, P11).** `engine.py` already
   logs provider, model, tokens in/out and seconds per step. Lecture 2 (latency vs throughput,
   memory-bound) and Lecture 8 (latency predictors in hardware-aware NAS) say to learn the cost
   from that history. Add `research/architecture/lane_cost.py` that fits a small table/regression
   from `(step, model, tokens_in, tokens_out)` to `seconds`, then use it to pre-size a job
   against `LANE_LIMITS.md` before dispatch. This is the direct fix for #285 timeouts: refuse or
   split a job that the predicted curve says will blow the lane's time cap.

3. **Distill the slow cross-company critic into a cheap first-pass scorer (P2, P5).** Lecture 9's
   distillation is the template: the teacher is the cross-company critic in `verify.py`; the
   student is a local/deterministic scorer that reproduces the critic's accept/reject on the
   cached cases. Run the student first, escalate only borderline quotes to the real critic. This
   cuts the expensive NVIDIA call volume while keeping the different-company guarantee on the
   cases that matter. Combine with a "near-miss" tier in `verify.quote_in_text` (Lecture 5's
   rounding-vs-clipping) so paraphrase and whitespace misses are logged separately.

4. **Redact before any model call, using SmoothQuant's "move the outlier" trick (P6).** Lecture 6's
   SmoothQuant moves activation outliers into weights to make quantization easy. The privacy
   analogue: move the sensitive identifiers out of the text and keep the legal reasoning. Add a
   redaction step in `engine.py` before `understand`/`read` that replaces names, addresses and
   dates with stable placeholders, then maps them back in `report.py`. This is the cheapest path
   to letting real case files through free lanes before encryption is decided.

5. **Set certification bars from a calibration set with an outlier-trimmed 5% rule (P5).** Lecture 5
   separates calibration (min-max, percentile, entropy, MSE) from the model. Apply it to
   `CAPABILITY_MAP_2026-12.md` §F: compute the "best" from a percentile-trimmed score
   distribution so one lucky outlier run cannot raise the bar unfairly, and keep the trimmed
   outliers as a separate stress set that must still clear the hard gate. `bar = max(0.95 ×
   best_trimmed, #229_hard_gate)` keeps the current 5% rule but makes it statistically honest.

**Verdict note.** No lecture in 1–9 is a true *loser*: even the framing lectures (1, 2) hand off a
concrete transfer, so they are marked toolbox rather than loser. The only near-loser is Lecture 10,
already covered by Muse, kept short as a toolbox handoff.

## Lecture sections

### Video 1 — Introduction

**What it teaches (2 lines).** The efficiency gap: model size grows faster than GPU memory, so
compression (pruning, quantization, NAS, distillation) is needed to fit models on laptops, phones
and MCUs. It previews token redundancy in attention, 4-bit weight-only quantization with a custom
inference engine, and the cost of chain-of-thought.

**Ideas (P1–P12).**
- **P9:** Token redundancy (SpAtten's "visual treat the film is almost perfect" → "film perfect")
  becomes a cheap pre-filter for what we send to free lanes. Implement a lexical salience filter in
  `queries.py` / before `prompts.read_prompt` that keeps only sentences carrying issue terms,
  party names and dates. Concrete: a `select_evidence(sentences, issues)` helper.
- **P1:** Chain-of-thought multiplies output tokens, which is exactly what times out a 2.6
  tokens/s lane. Add an "answer-only, JSON-first" switch to `prompts.read_prompt` /
  `prompts.answer_prompt`: if the previous run's tokens-out exceeded a threshold, drop the
  reasoning preamble.
- **P7:** Treat free-lane tokens/minute as the compute supply and budget each pipeline step against
  it, the same way the lecture budgets against GPU memory. This belongs in `LANE_LIMITS.md` as a
  per-step token budget, not only a per-job time cap.

**New ideas Micah missed.** The lecture frames efficiency as "less compute, fewer engineers, less
data" for the *same* accuracy. For us the analog is **automating the prompt/routing choices**:
every manual tuning knob (retrieval k, model per step, context budget) is a place to trade
engineer time for a measured rule. This motivates the pipeline search in Video 7.

**Verdict: toolbox.** Mostly framing and a token-pruning seed; nothing to ship this week by itself.

### Video 2 — Basics of Deep Learning

**What it teaches (2 lines).** The building blocks (FC, conv, grouped/depthwise conv, pooling,
norm, attention) and the efficiency metrics: MACs/FLOPs, parameters, model size, peak activations,
latency and throughput. The real bottleneck is often memory access, not FLOPs.

**Ideas (P1–P12).**
- **P3, P11:** "Peak activations" is the right lens for KV-cache memory. Add a
  `kv_cache_bytes(tokens, layers, heads, head_dim, bytes_per_elem)` helper to
  `research/prototypes/caselaw_v0/cost.py` to predict, before dispatch, whether a long judgment
  will hit a model's context or memory ceiling. Set `engine.py`'s per-read budget from that
  prediction instead of a flat 20,000 chars.
- **P5, P7:** Add the lecture's latency-vs-throughput split to the capability profile
  (`CAPABILITY_MAP_2026-12.md` §E): a step that runs once wants low latency; a batch of reads
  wants throughput. Record both from `StepLog` so routing is per-step, not per-model.
- **P11:** For the phone, the bottleneck is memory bandwidth, not arithmetic. Benchmark
  Qwen3-4B tokens/s against prompt length and batch size and store the curve in
  `LANE_LIMITS.md`; that curve, not the 2.6 tokens/s headline, should size night builds.

**New ideas Micah missed.** `MAX_INPUT_CHARS` is an input-length budget but the lecture separates
*storage* (parameters) from *activations* (runtime memory). For a fixed 16 GB phone, the phone can
hold a 4B model but runs out of memory on a large KV cache long before it runs out of weights;
the budget that matters is tokens × context, not model size.

**Verdict: toolbox.** Measurement scaffolding; feeds the latency predictor.

### Video 3 — Pruning and Sparsity (Part I)

**What it teaches (2 lines).** Pruning removes low-magnitude weights; iterate prune → fine-tune.
Unstructured pruning compresses storage but gives no speedup on dense hardware; structured pruning
(drop whole channels/rows) gives real speedup. Deep Compression layers pruning, quantization and
Huffman coding.

**Ideas (P1–P12).**
- **P4, P9:** Apply *structured* pruning to the hit list. In `engine.py`'s `keep` step, rank hits
  by a cheap lexical score and drop whole judgments to fit a per-question token budget, rather
  than sending all `MAX_KEEP = 5` deep and truncating later. Structured (whole-item) pruning maps
  to fewer API tokens and fewer fetches, which is the kind of speedup unstructured token trimming
  does not reliably give.
- **P4:** Add a **judgment cache keyed by citation** in `a2aj.py`. The lecture's key distinction is
  that pruning is *guaranteed* lossless for storage but *not* guaranteed faster. Caching is the
  guaranteed-storage win: repeat fetches of the same case become free, stretching the 5-fetch cap.
- **P5, P9:** Copy the "iterative prune + fine-tune" loop for prompts: remove one instruction at a
  time, re-run the certification seed suite, keep the cut only if the bars still pass. This makes
  prompt shortening safe. It matches `STANDARD_v0.md`'s rule that a prompt change is a new model.

**New ideas Micah missed.** The storage-vs-speedup distinction reframes our cost work: **cache
wins are guaranteed, model-behaviour wins are not.** Spend effort first on caches (judgments,
critic decisions, embeddings) and only then on prompt surgery.

**Verdict: win.** The citation cache and structured hit pruning are shippable now.

### Video 4 — Pruning and Sparsity (Part II)

**What it teaches (2 lines).** Better saliency with first-order Taylor (|∂L/∂w · w|), sparse
storage formats (CSR/EIE), the Lottery Ticket Hypothesis, dynamic sparse training, and
hardware-friendly block / 2:4 sparsity.

**Ideas (P1–P12).**
- **P4:** Use Taylor-style *marginal saliency* to rerank search hits: importance ≈
  relevance × novelty, where novelty = 1 − similarity to what is already kept. Add this as the
  reranker in `queries.py` / the `keep` step so the second and third hits add information instead
  of repeating the first. This is a direct quality gain under A2AJ's 5-fetch cap.
- **P9, P5:** The Lottery Ticket idea ("the winning subnetwork plus its original initialization")
  becomes a **"winning prompt"**: find the smallest instruction+example subset that still
  certifies, then restore the original wording each round so you are not testing a lucky rewrite.
- **P7:** Dynamic sparse training (prune a connection, grow a better one) maps to dynamic lane
  allocation: prune calls from the slow lane and grow them on the fast lane as measured latency
  shifts, instead of a fixed author/reviewer split.

**New ideas Micah missed.** 2:4 block sparsity is a *fixed budget pattern*. The same idea can cap
over-citation: require at most N citations per paragraph so the answer cannot sprawl and blow the
token budget. It is a cheap guard in `prompts.answer_prompt`.

**Verdict: toolbox.** The saliency reranker is worth prototyping; the rest is later.

### Video 5 — Quantization (Part I)

**What it teaches (2 lines).** Linear quantization with scale and zero point; clipping error vs
rounding error; calibration (min-max, percentile, entropy, MSE); symmetric vs asymmetric;
post-training quantization vs quantization-aware training.

**Ideas (P1–P12).**
- **P5:** Use a **calibration set** for certification. Before fixing a step's bar, run the made-up
  calibration items to estimate the score distribution, then set the bar from a percentile rather
  than a single run. Store it in `research/prototypes/certification/STANDARD_v0.md` and
  `CAPABILITY_MAP_2026-12.md` §F. This is the statistically honest version of the 5%-of-best rule.
- **P9, P3:** Replace the flat `MAX_INPUT_CHARS` cutoff with **percentile-based per-judgment
  truncation**: clip only the longest tail (the top 0.1%) so most judgments arrive whole, instead of
  a hard character wall that "clips" the deciding passage. Implement in the `read` path.
- **P2:** Mirror clipping-vs-rounding in quote checking. `verify.quote_in_text` already normalizes
  whitespace (rounding); add a separate near-miss tier (small edit distance) logged as a distinct
  code so a paraphrase is not confused with a whitespace miss.

**New ideas Micah missed.** Calibration needs only *unlabeled* data, and our made-up seed suite is
exactly that. We can calibrate output ranges (length, JSON validity, quote rate) on synthetic
judgments now, before any real case file, which also keeps us inside P6.

**Verdict: win.** The calibration-set bar and the near-miss tier are concrete and free.

### Video 6 — Quantization (Part II)

**What it teaches (2 lines).** Low-bit quantization fails on outliers; groupwise ranges, AWQ
(activation-aware weight scaling) and SmoothQuant (move activation outliers into weights) fix it;
the KV cache is the dominant LLM memory cost and can be quantized.

**Ideas (P1–P12).**
- **P3, P9:** KV-cache compression = context compression. Add `compress_context()` before
  `prompts.read_prompt`: keep attention sinks (first/last paragraphs), the high-salience sentences
  for this issue, and drop the rest. This is the single strongest fix for lost-in-the-middle and
  fits the `MAX_INPUT_CHARS` ceiling without blind tail truncation.
- **P6:** SmoothQuant for privacy: shift the "outlier" identifiers out of the text. Redact names,
  addresses and dates to stable placeholders in `engine.py` before any model call, and re-map them
  in `report.py`. Free lanes then see reasoning, not identity.
- **P9:** Groupwise ranges → per-issue context budgets. Allocate the 20k-character budget across
  issues instead of giving the first issue all of it, in `prompts.read_prompt`.
- **P1, P3:** Outlier tokens (very long judgments) are what trigger truncation. Chunk a long
  judgment into per-chunk extracts and map-reduce them, each chunk under the model's sweet spot,
  instead of one oversized call.

**New ideas Micah missed.** Attention sinks mean the **first few and last few** tokens carry
disproportionate weight; a "middle-only" compressor can therefore be aggressive in the middle with
little loss. That is a cheaper policy than a learned salience model and can ship as a heuristic.

**Verdict: win.** Context compression and redaction are the two highest-value changes in this range.

### Video 7 — Neural Architecture Search (Part I)

**What it teaches (2 lines).** NAS has three parts: search space, search strategy (RL, evolution,
DARTS), and performance estimation (weight sharing, hardware-aware reward). Cell-based spaces and
weight sharing make search affordable.

**Ideas (P1–P12).**
- **P5, P7, P9:** Treat the pipeline itself as the search object. Define a space of configs —
  model per step, prompt template, retrieval k, context budget — and evaluate each against the
  certification seed suite in a `research/tools/pipeline_search.py`. Weight-sharing's lesson is to
  reuse cached model outputs across configs so evaluation is cheap.
- **P1, P7:** Use a hardware-aware reward: score = accuracy − α × latency, so routing prefers a
  fast-enough model over a marginally more accurate slow one. Fold this into
  `CAPABILITY_MAP_2026-12.md` §F as a Pareto frontier over (score, seconds).
- **P9:** Cell-based search = a small library of reusable prompt blocks (understand, keep, read,
  answer) composed into pipelines, instead of searching whole pipelines from scratch.

**New ideas Micah missed.** The pipeline search makes the "which model fits which step" question
(P3) automated rather than hand-measured, and the cached-output trick is what keeps it free.

**Verdict: toolbox.** High value but a larger build; prototype after the latency predictor exists.

### Video 8 — Neural Architecture Search (Part II)

**What it teaches (2 lines).** Efficient NAS: once-for-all supernets, pruning-based search,
hardware-aware latency predictors, neural-hardware co-search, and zero-shot proxies that rank
architectures without training.

**Ideas (P1–P12).**
- **P1, P7:** Build the **latency predictor** from logged runs. `StepLog` already has
  `(provider, model, tokens_in, tokens_out, seconds)`; fit a compact model or table in
  `research/architecture/lane_cost.py` and pre-route jobs so a predicted overrun is split before
  dispatch. This is the operational fix for #285.
- **P5:** Zero-shot proxy pre-screen for certification: a 10-call smoke proxy (JSON-parse rate,
  quote-verbatim rate, response length) ranks candidate models before the 385-item run. Keep it
  explicitly labelled "smoke, not certification," matching `STANDARD_v0.md` §4.1.
- **P11:** Once-for-all for the phone: precompute a latency/size table for the phone's Qwen3-4B
  across prompt lengths and output lengths, then let the night scheduler pick only jobs whose
  predicted time fits the overnight window. (At 2.6 tokens/s, outputs must stay short.)
- **P8:** Use the same predictor as a **lane-health canary** for the web-chat bridge. If a
  DeepSeek/Qwen chat's measured round-trip or response shape deviates from its learned curve,
  a button moved or the model switched; mark that chat unhealthy and pause it instead of looping.
  Wire this into the Folder Agent's one-job-per-chat rule.

**New ideas Micah missed.** A latency predictor must be **per lane and per time of day**; a free
lane's speed depends on load, so a single number in `LANE_LIMITS.md` is wrong. Store a small curve
and update it from each run's `StepLog`.

**Verdict: win.** The latency predictor and zero-shot pre-screen are shippable and directly serve P1 and P5.

### Video 9 — Knowledge Distillation

**What it teaches (2 lines).** A small student mimics a large teacher using soft targets and
temperature, optionally matching intermediate features. Variants include data-free distillation
(generate synthetic inputs) and self-distillation (EMA teacher).

**Ideas (P1–P12).**
- **P2, P5:** **Distill the critic.** Use the cross-company critic as the teacher and train a small
  local scorer (or a deterministic rule model) to reproduce its verdicts on cached cases. Run the
  student first and escalate only borderline quotes to the real critic. Cuts slow NVIDIA calls while
  keeping the different-company gate where it matters. Wire the decision log through `verify.py`.
- **P6, P5:** Data-free distillation justifies the synthetic certification corpus: a generator
  produces made-up long judgments with planted key passages at start/middle/end, so we can train
  and test without any real case file. This is already the shape of `STANDARD_v0.md`'s seed suite.
- **P1, P10:** Self-distillation as **self-consistency**: sample the same free model twice and keep
  the answer that is stable, using the existing `MAX_REDOS = 1` as the vote budget. Cheaper than a
  bigger model and it surfaces low-confidence answers.
- **P3:** Feature distillation as an intermediate **outline**: for long judgments, first extract a
  structured outline (issues, facts, passages), then answer from the outline. The outline is the
  verifiable middle representation.
- **P4, P9:** Distill a **reranker**: let a strong model score a handful of hits, then train a
  cheap lexical scorer to imitate it, cutting model calls in `keep`.

**New ideas Micah missed.** The critic is expensive *because* it is a different company; distillation
lets us keep that independence only where it is load-bearing and replace the rest with a cheap
local model — an explicit, measurable trade instead of an all-or-nothing rule.

**Verdict: win.** Critic distillation, synthetic data and self-consistency all map cleanly onto existing code.

### Video 10 — MCUNet (TinyML on Microcontrollers)

**What it teaches (2 lines).** Co-design a tiny network (TinyNAS) with a tiny inference engine
(TinyEngine) so detection fits in a few hundred kilobytes of SRAM on microcontrollers, and scale
inference memory from hundreds of megabytes down to kilobytes.

**Ideas (P1–P12).**
- **P11, P12:** The co-design lesson is "the model and the runtime must be searched together." For
  Micah's own phone/server, pick the runtime and the quantized model as one pair (e.g. a 4-bit
  kernel matched to the phone's CPU) rather than optimizing either alone.
- **P12:** TinyNAS's memory-constrained search is the template for a future small local model whose
  first constraint is "fits the phone's RAM," not "best accuracy."

**Keep it short — Muse already covered this lecture.** The row above stays short per the issue;
Muse owns the deep read of Lecture 10.

**Verdict: toolbox (Muse covered).** Nothing new to add beyond co-design for P12.

### Labs 0–5 (student repository)

**What they teach (2 lines).** Lab 0 is a PyTorch/VGG-11 warm-up; lab 1 is GPU fundamentals
(roofline, MAC/FLOPs/I/O, profiling, kernel fusion, CUDA graphs, FlashAttention); lab 2 is pruning;
lab 3 is NAS/MCUNet; lab 4 is quantization on OPT-1.3B; lab 5 deploys a 7B model on a laptop via
TinyChatEngine with W4A8 GEMV. The student repo's lab 5 reports loop unrolling (2.20×),
multithreading (3.70×), SIMD (2.48×) and all combined (16.40×, 16.79 GOPs).

**Ideas (P1–P12).**
- **P1, P7:** Lab 1's roofline model classifies each step as compute- or memory-bound and profiles
  it on a timeline. Add a per-run timeline to `report.py` (the `StepLog` fields are already there)
  and classify each step, so a timeout can be read off as "memory-bound long read" rather than
  guessed. Concrete: a `report.timeline(run)` and a bound classifier in `lane_cost.py`.
- **P11, P7:** Lab 1's prefill-vs-decode split is a direct phone rule: prefill is relatively fast
  (~11 tokens/s measured) but decode is slow (~2.6 tokens/s). The `phone/` night scheduler should
  therefore assign **short-output** jobs (tagging, sorting, keep/drop) to the phone and leave
  generation to the cloud. This is a concrete, measured routing rule for `LANE_LIMITS.md`.
- **P11, P12:** Lab 5's TinyChatEngine is a working recipe for running a 4-bit 7B on CPU at 16× the
  reference speed. Prototype a local `tinykeep` / `tinyanswer` using the vendored
  `lab5/tinychat-tutorial` kernels to replace a free-lane step and cut latency and cost.
- **P9:** The lab's GOPs/`evaluate.sh` harness is a reproducible benchmark template. Copy it into
  `research/tools/` as a lane benchmark so the numbers in `LANE_LIMITS.md` are re-measurable on
  demand instead of hand-copied.
- **P5:** Lab 5's "reference → one optimization at a time → all techniques" discipline is exactly
  how certification bars should be raised: measure one change at a time, keep the run that passes.

**New ideas Micah missed.** The single most useful transfer is the **decode-is-memory-bound**
insight: for the phone, throughput is set by 4-bit weight bandwidth, so *quantizing more* (smaller
weights) helps more than a faster CPU. That reframes "how much work can the phone take" as a
bandwidth question, answerable today from lab 5's harness.

**Verdict: win.** The phone routing rule, timeline profiling and TinyChat prototype are all
concrete and free.

## What could not be opened

The raw 2026 slide PDFs and YouTube watch pages were not fetched directly (no video download);
the deep read used the public transcript for Lecture 1 and the detailed public lecture notes for
Lectures 2–9, cross-checked against the official 2026 schedule and the student repo's lab code.
Every lecture in the 1–10 range therefore has a source, and none is marked "could not open."
