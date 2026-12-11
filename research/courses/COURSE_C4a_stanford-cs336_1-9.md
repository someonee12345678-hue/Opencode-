# Course notes C4a — Stanford CS336 Language Modeling from Scratch (Spring 2026), videos 1–9 of 18

FOR: Micah (UCLRCDE, APCCS, phone) · FROM: OpenCode (research) · DATE: 2026-12-11 · ISSUE: #296.

**Scope.** Videos 1–9 of the 18-video Spring 2026 playlist. Per the 9 Dec narrowing, Muse already
read this course (`COURSES_MUSE_CS336`) and left only title-level notes on **Lectures 2, 3, 5, 6 and
9**, so those five are deep-read here from the official trace code or PDF slides. **Lectures 1, 4, 7
and 8 had transcripts**, so their rows stay short and say Muse covered them. Free routes only: the
official course site, the public lecture repository and the public playlist. No sign-in, no paid key,
no video downloaded.

**Sources consulted.** Spring 2026 course page and schedule
(<https://cs336.stanford.edu/>); the public lecture repository
(<https://github.com/stanford-cs336/lectures>) — `lecture_01.py`, `lecture_02.py`, `lecture_06.py`
(the executable trace sources, including `lecture_07.py`) and `lecture_03.pdf`,
`lecture_04.pdf`, `lecture_05.pdf`, `lecture_08.pdf`, `lecture_09.pdf`; and the playlist
(<https://m.youtube.com/playlist?list=PLoROMvodv4rMqXOcazWaTUHhq-yembLCV>). The schedule and the
playlist agree on this order. The trace viewer (`/lectures/?trace=lecture_XX`) is a JavaScript shell
that returns no static text, so the same `lecture_XX.py` files were read from the repository instead
— that is the source the trace renders. Lecture 7's PDF link on the schedule returns 404, so it was
read from `lecture_07.py`, which matches the same lecture.

## Coverage

| No. | Video / source | What I read | Verdict |
| --- | --- | --- | --- |
| 1 | Overview, tokenization | Course schedule + `lecture_01.py` (Muse covered the transcript) | toolbox |
| 2 | PyTorch (einops), resource accounting (FLOPs, memory, arithmetic intensity) | Full `lecture_02.py` trace source | win |
| 3 | Architectures, hyperparameters | Full `lecture_03.pdf` slides (67 pages) | win |
| 4 | Attention alternatives and mixture of experts | `lecture_04.pdf` (Muse covered the transcript) | toolbox |
| 5 | GPUs, TPUs | Full `lecture_05.pdf` slides (55 pages) | win |
| 6 | Kernels, Triton | Full `lecture_06.py` trace source | win |
| 7 | Parallelism basics | `lecture_07.py` (Muse covered the transcript) | toolbox |
| 8 | Parallelism | `lecture_08.pdf` (Muse covered the transcript) | toolbox |
| 9 | Scaling laws | Full `lecture_09.pdf` slides (57 pages) | win |

## Top 5 ideas from this range

Ordered by impact on the open problems, best first. Each names the problem and the exact place it
plugs in.

1. **Checkpoint the `Context` after every step and resume from it (P1, P5, P10).** The parallelism
   lectures' rule is "recompute, store, or communicate" (Lecture 7), and activation checkpointing
   (Lecture 2) is the same bet: save a cheap checkpoint instead of losing expensive work. Today
   `engine.run()` builds `Context` in memory and a timeout on a 1–4-minute NVIDIA call throws the
   whole run away. Build `save_checkpoint(ctx, path)` and `load_checkpoint(path)` in `engine.py`,
   call the save after each of the seven `step_*` functions, and have the runner pass a job path so
   a retry resumes at the last completed step. This is the most direct fix for #285: a slow lane
   costs one step, not the run. It also makes the halt-and-recover path in
   `research/prototypes/certification/STANDARD_v0.md` §7 real instead of a design note.

2. **Pre-dispatch cost and time predictor from the roofline (P1, P7, P11, P12).** Lecture 2 gives
   the 6·N·D training rule and the memory ledger; Lecture 5 says prefill is compute-bound and decode
   is memory-bound. For our lanes the decode term is what times out: 2.6 tokens/s on the phone, and
   a slow free lane that spends most of its wall-clock producing output. Add
   `predict_step_seconds(step, model, tokens_in, tokens_out, cache_hit)` to
   `research/prototypes/caselaw_v0/cost.py`, fit it from `StepLog` (which already records provider,
   model, tokens in/out and seconds), and make `engine.run()` refuse or split a job whose predicted
   total exceeds the lane's cap in `research/architecture/LANE_LIMITS.md`. Size output tokens first:
   an answer-only JSON call is far cheaper than chain-of-thought on a 2.6 tokens/s lane.

3. **A streaming, bounded top-k scanner for long judgments (P3, P9).** Lecture 5's FlashAttention
   online-softmax trick is an exact algorithm for "scan a long stream once, keep the best items,
   never hold the whole thing": keep a running max and rescale as each tile arrives. Long judgments
   fail today because `MAX_INPUT_CHARS = 20000` truncates the tail and loses the deciding passage in
   the middle. Add `research/prototypes/caselaw_v0/scan.py` with
   `scan_long_judgment(text, issues, k)` that walks overlapping chunks, scores sentences for issue
   terms / parties / dates, and maintains the top-k passages per issue with the online update. Feed
   that bounded set to `prompts.read_prompt` instead of the raw judgment. It is cheaper than sending
   the whole document, it cannot lose the middle by construction if the chunk stride overlaps, and
   it pairs with the `key_passage_recall_by_position` bar already in `STANDARD_v0.md`.

4. **An expert (mixture-of-experts) prompt and step router (P3, P4, P9, P10).** Lecture 4's MoE
   lesson is "same FLOPs, more parameters": route each input to a few specialised experts instead of
   one giant generalist. Our `prompts.py` has one `understand_prompt`, `read_prompt` and
   `answer_prompt` for every kind of family-law question. Build a small expert library — custody,
   support, property, procedure, evidence — each a short, sharp prompt, and a cheap router in
   `step_understand` that picks the top two by issue terms. The router itself can be lexical first
   (free), then measured. This raises specialisation without raising the per-call token budget, and
   it gives the capability map a second axis: which expert, not only which model.

5. **Fit scaling curves to choose pipeline configs and find the knee (P3, P4, P5).** Lecture 9's
   method is: run a few small points, fit a power law, predict the large point, and watch for a
   critical batch size past which more input stops helping. Apply it to the pipeline: run a small
   grid of `(model, retrieval_k, context_budget, prompt_version)` against the seed suite, fit
   score-vs-cost in `research/tools/pipeline_search.py`, and pick the best predicted config instead
   of hand-tuning. The "critical batch size" becomes a **critical retrieval k** and a **critical
   context length** for `step_keep` / `step_read`: past the knee, extra hits and extra context only
   add latency. Report the curve in `CAPABILITY_MAP_2026-12.md` §F so "which model fits which step"
   is predicted from small runs, not guessed.

**Verdict note.** No deep-read lecture in 1–9 is a loser. Lectures 2, 3, 5, 6 and 9 all hand off at
least one shippable change; Lectures 1, 4, 7 and 8 are short here because Muse already covered them,
but Lecture 4's MoE idea and Lecture 8's checkpointing still reach the top five.

## Lecture sections

### Video 1 — Overview, tokenization

**What it teaches (2 lines).** Why the course exists: build a language model end to end so the
abstractions are not leaky, with the "bitter lesson" read correctly — algorithms that scale win, and
accuracy = efficiency × resources. Then tokenization: bytes → BPE vocabulary, with vocabulary size
traded against sequence length and embedding cost.

**Ideas (P1–P12).**
- **P1, P9:** `MAX_INPUT_CHARS` is measured in characters, but the lanes charge and time in tokens,
  and legal text tokenizes unevenly (citations, section numbers, French/English). Add a token-count
  budget next to the character cap in `engine.py` and use the real tokenizer for the lane, so the
  predictor in idea 2 above is not fooled by a char-to-token ratio that varies per document.
- **P5:** "accuracy = efficiency × resources" is the certification argument in one line: a cheaper
  model that clears the same bar is strictly better. Make the certified minimum in
  `STANDARD_v0.md` prefer the cheapest tier that passes, not the strongest tier available.

**New ideas Micah missed.** The tokenizer is a **domain vocabulary** decision. A2AJ's search index
and the free models do not share our vocabulary; a query built from words the index does not contain
is wasted (P4). Derive the query lexicon from actual A2AJ judgments rather than from the model's
phrasing.

**Verdict: toolbox (Muse covered).** Token budgeting is a support change for the predictor, not a
ship-alone idea.

### Video 2 — PyTorch (einops), resource accounting

**What it teaches (2 lines).** Everything is tensors — data, parameters, gradients, optimizer state,
activations — and every tensor has a dtype and a memory cost; einops makes the dimension bookkeeping
explicit. The accounting tools are FLOPs (6·N·D per training step), MFU, arithmetic intensity and
the roofline (compute-bound matmuls vs memory-bound elementwise work), then gradient accumulation
and activation checkpointing as memory-for-compute trades.

**Ideas (P1–P12).**
- **P1, P9, P11:** Build the pre-dispatch predictor from this lecture's ledger. Inference is not
  training: prefill is a big matmul (compute-bound) and decode is matrix-vector (memory-bound), so
  output tokens dominate wall-clock on a slow lane. Add `predict_step_seconds()` to
  `cost.py` with separate prompt and output terms, fit from `StepLog`, and enforce it against
  `LANE_LIMITS.md` before dispatch. On the phone, this is the same curve that decides which night
  jobs fit.
- **P1, P5:** Activation checkpointing is the template for resuming. `engine.run()` should write the
  `Context` (understanding, queries, hits, kept, quotes, answer attempts) to a checkpoint after each
  step, and a retry should load it. A timeout then costs one step, not the run (#285).
- **P9:** Mixed precision (bf16 bulk, fp32 where stability matters) maps to **tiered models**: a
  cheap lane does extraction and routing, the strong cross-company critic does the load-bearing
  verdict. Put the tier choice in `models.ladder`, not in a hand edit.
- **P12:** Use 6·N·D to size any training Micah does on his own server. It answers "how many tokens
  per day" before a GPU is bought, and it is the same arithmetic whether the model trains for a day
  or a week.

**New ideas Micah missed.** The lecture warns that the memory upper bound "does not account for
activations". Our cost estimate has the same blind spot: it does not account for **retries**. A
JSON-invalid answer that costs a redo is 2–3× the quoted cost. Add a measured `retry_multiplier` to
`cost.estimate()` so a lane that fails format often is priced honestly, not by its happy-path tokens.

**Verdict: win.** The predictor, the checkpoint and the retry multiplier are concrete and free.

### Video 3 — Architectures, hyperparameters

**What it teaches (2 lines).** A survey of what modern LMs actually share: non-residual pre-norm,
RMSNorm, gated FFNs (SwiGLU/GeGLU), RoPE, `d_ff ≈ 4·d_model` (8/3 for GLUs), head-dim × heads ≈
`d_model`, and conservative aspect ratios. Then the stability tricks (z-loss, QK norm, logit
soft-capping) and attention-cost variants (GQA/MQA, sparse/sliding-window attention).

**Ideas (P1–P12).**
- **P3:** Pre-norm exists to keep the residual path clean. Give the prompt a residual path: in
  `prompts.read_prompt`, put the question and the issue list **both before and after** the long
  judgment, not only at the top. The model then re-reads the question at the end, which is the
  cheapest defence against losing the middle.
- **P4:** GQA/MQA cut key/value heads for a small quality hit. Do the same to retrieval: give the
  top hit the full text, and the remaining hits a compressed snippet plus targeted excerpt in
  `step_read`, instead of five full judgments. This stretches the 5-fetch cap and cuts latency.
- **P4:** QK norm normalises query and key before attention. Normalise before search: canonicalise
  citation strings and query terms in `queries.sanitize` (case, punctuation, "R. v." vs "R v",
  section numbers) so the same case matches under different citation styles.
- **P1:** z-loss and logit soft-capping keep exponentials from blowing up. Cap the dangerous thing
  on our side: set a hard `max_tokens` and ask for JSON first in `prompts.answer_prompt`, so a lane
  cannot spend its whole time budget on preamble.
- **P2, P5:** Newer models drop dropout and rely on weight decay, and decoding is where
  irreproducibility enters. Pin temperature 0 and a fixed seed for every certification call, and
  record decoding settings in the certification record, so a "model" means the same thing twice.
- **P3, P9:** Interleaved full and sliding-window attention is "mostly cheap, periodically full".
  Interleave reads: snippet-only for most hits, full text every Nth hit or for the top-ranked one.
- **P4:** Vocabulary size is a domain decision (monolingual 30–50k, multilingual 100–250k). Build
  the A2AJ query lexicon from legal terms actually in the corpus, not from general English.

**New ideas Micah missed.** "Not all parameters are equal" (embedding parameters scale differently)
has a token analogue: **not all tokens are equal**. Court headers, page numbers, "[1]", style of
cause and repeated citations are the embedding-like boilerplate of a judgment. Strip them before
budgeting and before scoring passages. That is a free, deterministic compression that helps P3 and
P9 at once. Also, the lecture's T5 outlier (64× `d_ff`) shows conservative defaults are not law — so
test a radical context budget on the seed suite rather than assuming 20k is right.

**Verdict: win.** The residual prompt and the interleaved reads are small edits with measurable
gains.

### Video 4 — Attention alternatives and mixture of experts

**What it teaches (2 lines).** Linear attention reorders `QKᵀV` to `Q(KᵀV)`, giving a parallel
training form and a serial recurrent inference form; gating and delta rules extend it, and hybrids
mix mostly-linear layers with periodic full attention. Mixture of experts replaces one FFN with many
and routes each token to a few, so parameters grow without FLOPs growing.

**Ideas (P1–P12).**
- **P3, P4, P9, P10:** The MoE idea is the strong one and is promoted to the top five: a library of
  specialised family-law prompts with a cheap router, instead of one general prompt for every case.
  Wire it through `prompts.py` and `engine.step_understand`.
- **P9:** Linear attention's duality says a state can be built in parallel and served serially. Build
  a per-judgment index once (issues, parties, dates, key passages) and answer repeated questions
  from that state, instead of re-reading the judgment each time. This is a cache with a legal shape,
  not a generic prompt cache.
- **P3:** Sparse attention uses a lightweight indexer to pick which tokens to attend to. That is the
  same move as the streaming scanner in idea 3: a cheap lexical indexer chooses passages before the
  model sees anything.

**New ideas Micah missed.** The hybrid ratio (7 linear : 1 full) is a budget policy: spend the
expensive full read on a small, chosen fraction. Our five-fetch cap should be spent the same way —
one full read, four cheap ones — rather than uniformly.

**Verdict: toolbox (Muse covered).** Kept short, but the MoE router is carried into the top five.

### Video 5 — GPUs, TPUs

**What it teaches (2 lines).** GPU/TPU anatomy: SMs, warps, the memory hierarchy (registers →
shared/L1 → L2 → HBM), SIMT execution, and why performance is dominated by data movement. The
performance tricks are low precision, operator fusion, recomputation, coalescing and tiling, and the
lecture ends by deriving FlashAttention from online softmax plus tiling.

**Ideas (P1–P12).**
- **P3, P9:** FlashAttention's online softmax is the best structural match in the whole range. Build
  `scan_long_judgment()` in `scan.py`: stream overlapping chunks with a bounded top-k per issue,
  updating a running best the way online softmax updates a running max and rescales the sum. This
  replaces blind truncation in the `step_read` path and cannot lose the middle.
- **P1, P7:** Operator fusion is "do several cheap ops in one trip to memory". Fuse pipeline steps:
  `step_understand` and `step_queries` can be one call that returns issues, key facts and queries
  together, and `step_keep` can return the ranked keep list in the same call that summarises hits.
  Fewer round trips is exactly what a slow, rate-capped lane needs.
- **P9, P2:** Recomputation means "do not store what you can cheaply rebuild". Store quotes as
  `(citation, char_start, char_end)` in `StepLog` and the report, not as copied text; re-slice the
  cached judgment when displaying or verifying. Logs shrink, and `verify.quote_in_text` keeps its
  exact substring guarantee.
- **P1, P9:** Memory coalescing is "combine many small accesses into one transaction". Add a batched
  critic that verifies several quotes in one call instead of one call per quote. The trade is
  explicit: fewer calls, slightly larger prompt.
- **P7:** Wave quantization is idle hardware in the last partial wave. Schedule the queue in
  capacity-sized waves so the runner does not leave a lane half-idle with a straggler.
- **P11:** Decode is memory-bound: the phone's 2.6 tokens/s generation against 11 tokens/s prompt
  processing is the roofline in one line. Night builds should be **prefill-heavy** (classify,
  tag, sort many cards) and generation-light, not long free-text jobs.
- **P1, P5:** Low precision is tiered fidelity: a cheap draft pass, then a strong verification pass
  only where the draft is uncertain.

**New ideas Micah missed.** The roofline says the fastest win is not a better model but **less data
movement**. For us that means the pipeline should move the *smallest sufficient* text between
steps: offsets instead of quotes, snippets instead of judgments, indexes instead of documents. That
is a design rule for the whole engine, not one optimisation.

**Verdict: win.** The streaming scanner and step fusion are shippable now.

### Video 6 — Kernels, Triton

**What it teaches (2 lines).** Benchmark to get end-to-end time, profile to see where it goes; then
write kernels with the hardware in mind — warps and control divergence, register occupancy, bank
conflicts, HBM coalescing, block occupancy and tiling. Triton's programming model is "think in
thread blocks: read to shared memory, fuse work, write back".

**Ideas (P1–P7, P8, P11).**
- **P1, P7:** Adopt the recipe literally for the engine: profile first, change one thing, profile
  again. Add `profile_report(logs)` to `report.py` that groups `StepLog` by step and shows seconds,
  tokens in/out and retries, so the #285 timeout is traced to the actual slow step instead of
  guessed at.
- **P1:** Warm-up is real. The first call to a free lane is often slower (cold start, compilation,
  queueing). Record `cold` separately in `StepLog`, and never classify a lane as slow from its first
  call. Warm a lane before a timed certification run.
- **P5:** Benchmarks run multiple trials because one timing is noise. Certification should do the
  same: run each seed item 3 times and use the median for the bar, with a separate worst-case gate.
  This is a small change to `STANDARD_v0.md` that makes the pass/fail stable.
- **P8:** The profiler reports the **actual** CUDA kernel name, which is how you catch a silent
  substitution. Capture the served model id from each response and compare it to the requested one;
  if the chat silently switched models, mark it unhealthy and pause it rather than looping.
- **P11:** Occupancy is the phone's batch-size question: enough parallel work to fill the compute,
  not so much that memory overflows. Measure the phone's batch curve and store it in
  `LANE_LIMITS.md` instead of a single tokens/s number.

**New ideas Micah missed.** Benchmarking "how time scales with dimension" (roughly flat, then cubic)
is the missing measurement for P3: we should plot engine latency **against judgment length** and
against output length, and route on that curve. A single average latency hides the long-judgment
cliff that causes the timeouts.

**Verdict: win.** Profiling, warm/cold split and multi-trial certification are cheap and immediate.

### Video 7 — Parallelism basics

**What it teaches (2 lines).** The communication hierarchy (shared memory → HBM → NVLink →
Infiniband/Ethernet) and the collective primitives: broadcast, scatter, gather, reduce, all-gather,
reduce-scatter, all-reduce and all-to-all. Then the three parallelisation strategies — data
(batch), tensor (width) and pipeline (depth) — each trading communication for memory or speed.

**Ideas (P1–P12).**
- **P5, P10:** Data parallelism is the same model on different shards. Run the same seed question on
  two different-provider lanes and compare: this is a free second opinion and a lane-health check.
  Aggregate by agreement, and treat disagreement as a signal to escalate, not to pick a winner
  silently.
- **P7, P10:** Pipeline parallelism splits depth into stages and suffers **bubbles** when one stage
  is slow. The engine's seven steps are a pipeline; the slow stage is the NVIDIA critic. Fix the
  bubble by adding capacity at the bottleneck (a cheap pre-filter before the critic) rather than
  speeding up every stage.
- **P9:** "Recompute, store, or communicate" is a decision table for every piece of state: re-fetch a
  judgment (recompute), cache it (store), or pass it between steps (communicate). Write the choice
  per artifact in the engine so the same case is not fetched twice.
- **P7:** Tensor parallelism needs a fast interconnect; it is the wrong model for tightly-coupled
  steps on a slow free lane. Keep a whole step on one lane; only split work that is genuinely
  independent (per-issue reads).

**New ideas Micah missed.** All-to-all for MoEs is the plumbing behind the expert router: each
"expert" gets the cases it is responsible for. That is a clean way to think about routing many
scanned judgments to a few prompt experts without duplicating the whole corpus.

**Verdict: toolbox (Muse covered).** Kept short.

### Video 8 — Parallelism

**What it teaches (2 lines).** Networking for LLM training (NVLink, InfiniBand, RDMA/RoCE), the
collective libraries (NCCL, `torch.distributed`), and the full parallel menu: DDP, ZeRO/FSDP,
tensor and pipeline parallelism, plus what a large training run looks like. The recurring lesson is
that communication, not arithmetic, is the bottleneck, and that state can be recomputed, stored or
moved.

**Ideas (P1–P12).**
- **P1, P5, P10:** Checkpointing is promoted to the top five. Large runs save state so a failure
  does not restart from zero; the engine should do the same after every step.
- **P1, P7:** Overlap communication with computation. While the slow model call is in flight, fetch
  the next judgment or prepare the next prompt; do not sit idle waiting. An async producer/consumer
  around `step_read` hides much of the 1–4-minute NVIDIA latency.
- **P7, P8:** Lane affinity: keep a job on one provider because every cross-provider handoff loses
  context and adds a queue. Cross lanes only for independent work (review, second opinion), not for
  consecutive steps of one answer.
- **P5, P10:** All-reduce is the aggregation primitive. Use it for a provider ensemble: gather each
  lane's verdict and reduce to a consensus, with the disagreement rate stored as a quality signal.

**New ideas Micah missed.** ZeRO's "shard the optimizer state" has a cheap analogue in the runner:
shard the **queue**, not the model. Each lane keeps its own bounded work queue and pulls only jobs
that fit its measured limits, so a slow lane cannot starve a fast one.

**Verdict: toolbox (Muse covered; checkpointing promoted).**

### Video 9 — Scaling laws

**What it teaches (2 lines).** Loss falls as a power law in data, parameters and compute, so a few
small runs can predict a large one: the lecture covers the theory (estimation error, intrinsic
dimension), the Kaplan/Chinchilla fits, architecture/optimizer/a depth scaling, critical batch size
and muP. It also warns that train-optimal is not deploy-optimal — when inference dominates, you
over-train — and that scaling laws break if applied blindly.

**Ideas (P1–P12).**
- **P3, P4, P5:** Build the scaling-law fitter. Run a small grid of `(model, retrieval_k,
  context_budget, prompt_version)` on the seed suite, fit score vs cost in
  `research/tools/pipeline_search.py`, and choose the predicted-best config. Report the fit, with
  confidence, in `CAPABILITY_MAP_2026-12.md` §F so the "which model fits which step" question (P3)
  is answered by prediction rather than by full runs.
- **P4:** Critical batch size becomes **critical retrieval k** and **critical context length**: sweep
  k = 1…5 and a few context budgets, find the knee where extra input stops improving the score, and
  set `MAX_KEEP` / the read budget at the knee. This turns the flat `MAX_KEEP = 5` and
  `MAX_INPUT_CHARS = 20000` into measured choices.
- **P4:** Data composition changes the offset, not the slope. A2AJ has multiple court datasets
  (`BCCA`, `BCSC`, …); treat the source mix as a knob and measure its offset, instead of assuming one
  mix is best.
- **P5:** Small models predict large ones. Use a 10-call smoke proxy (JSON-parse rate, quote-verbatim
  rate, length) to rank candidate models before the 385-item certification, labelled clearly as
  "smoke, not certification" per `STANDARD_v0.md`.
- **P9:** Train-optimal is not deploy-optimal. If the same judgment or issue is queried repeatedly,
  spend the upfront cost once (cache, precomputed index) to cut repeated inference. That is the same
  over-training logic applied to serving.
- **P1:** The lecture's warning that scaling laws break is a guardrail: re-fit on our own seed
  distribution and treat a prediction outside the fitted range as unknown, not as a promise.

**New ideas Micah missed.** "Not all parameters are equal" (embeddings behave differently) tells us
to fit the quality law on **informative tokens** — facts, issues, key passages — and treat
boilerplate as a separate offset, not as signal. This is the scaling-law version of the
strip-the-headers win from Lecture 3, and it makes both the predictor and the certification bar more
honest.

**Verdict: win.** The config fitter and the critical-k knee are the measurement backbone for P3, P4
and P5.
