# Course notes C3b — MIT 6.5940 EfficientML.ai / TinyML (Fall 2026), videos 11–20

FOR: Micah · FROM: OpenCode · DATE: 2026-12-10 · ABOUT: what lectures 11–20 of MIT 6.5940 ("TinyML and Efficient AI Computing", Song Han and Shang Yang) teach, and exactly where each usable idea plugs into UCLRCDE (P1–P6) or APCCS/phone (P7–P12).

**Range and source.** Courses you sent are directories, so this file covers every video in the range: the 20-video playlist `PLH7PIPKvCm38`, items **11 → 20** in playlist order. That is Lecture 11 through Lecture 19, with Lecture 19 split into Part I and Part II in the playlist (both videos are labelled "Lecture 19"), so exactly ten videos. Official schedule and slides: <https://hanlab.mit.edu/courses/2026-fall-65940>. Playlist: <https://www.youtube.com/playlist?list=PLH7PIPKvCm38>.

**How I read them.** YouTube's own caption track would not expose captions for these videos, so "transcript summary" below means the public YouTube Collector summary with time-coded chapter transcript (a public summary page, not a download). For Lecture 11 I also read the official 79-page slide PDF (`Lec11-TinyEngine.pdf`). No video was downloaded. Free routes only; no key, sign-up or paid API was used.

**What is new vs already read.** Muse already read this course (`COURSES_MUSE_MIT_6.5940`). Per the 9 Dec narrowing this file **deep-reads the four thin ones — Lecture 11, Lecture 18, Lecture 19 (Part I) and Lecture 19 (Part II)** — and keeps 12–15 short because Muse read them properly, and 16–17 short because they are image/diffusion topics with nothing for us. Nothing here is a secret, a real case file, an IP address or private-repo code.

---

## Coverage table (10 rows, playlist order)

| # | Lecture (playlist title) | What I read | Verdict |
|---|---|---|---|
| 11 | TinyEngine and Parallel Processing | Official slides (Lec11 PDF, 79 pp) + transcript summary | toolbox |
| 12 | Transformer and LLM | Transcript summary (YouTube Collector) — Muse read it properly | toolbox |
| 13 | LLM Deployment Techniques | Transcript summary — Muse read it properly | toolbox |
| 14 | LLM Post-Training | Transcript summary — Muse read it properly | toolbox |
| 15 | Long-Context LLM | Transcript summary — Muse read it properly | toolbox |
| 16 | Vision Transformer | Transcript summary — image topic | loser |
| 17 | Diffusion Model (Part I) | Transcript summary — image/video topic | loser |
| 18 | Diffusion Model (Part II) | Transcript summary, full chapter read (deep) | toolbox |
| 19 (Part I) | Distributed-Training (Part I) | Transcript summary, full chapter read (deep) | win |
| 19 (Part II) | Distributed-Training (Part II) | Transcript summary, full chapter read (deep) | win |

Two wins (the distributed-training pair, for scheduling and routing), six toolbox, two losers (the vision/diffusion-generation topics). The four deep-reads produced every top-5 idea below.

---

## Top 5 ideas from this range, best first

### 1. Pipeline the seven steps across lanes, with microbatches and stale-correction — P1, P7, P10
**From Lecture 19 (Part I) pipeline bubbles and Lecture 19 (Part II) delayed gradient averaging.**

Part I shows a four-stage pipeline at only **25% utilisation** because each stage idles waiting on the one before it; splitting a batch of 16 into microbatches of 4 lifts utilisation to **57%**. Part II then shows the latency fix: let a worker start the next step on slightly stale state (one-step delay) and **subtract the already-counted stale contribution** at the join, which held accuracy at ~89% for 5- and 10-step delays.

**Where it plugs in.** `research/architecture/LANE_LIMITS.md` (dispatch rules 1 and 3) and the job picker in `runner/`; and in the engine, `research/prototypes/caselaw_v0/engine.py` — start `step_read` (step 5) for judgment *k+1* while `step_answer` (step 6) waits on judgment *k*.
**What to build.** A small stage-queue scheduler that keeps on the order of 2–3 questions "in flight" across lanes, dispatches a question's next step the moment a lane frees, and sets the stagger from the measured p50 of the slowest stage (NVIDIA is 1–4 min a call per `LANE_LIMITS.md`). Add the Part II correction: if a re-run changed an earlier artifact, re-run only the downstream step that consumes it, not the whole chain.
**Why.** It turns the NVIDIA 1–4 min call from a blocking wait into overlapped work, which is exactly the P1 timeout problem, without adding retries (the retry ladder already caps at 20 chained steps ≈ 36% success). **Free:** all inside GitHub Actions; no new key.
**Caution.** This is for cloud/API lanes only. P8's "one job at a time per chat" still holds for the phone web chats; there the right shape is a pipeline, not parallelism.

### 2. A cost-model step router, the Alpa pattern — P3, P5, P7
**From Lecture 19 (Part II): Alpa searches distributed-training layouts with a model of compute + communication + resharding cost, matched hand-tuning on GPT-39B and beat a manual baseline by up to 8× on a 70B MoE.**

This is the blueprint for the unmeasured "which model fits which step" problem (P3) and "route by measured limits" (P7). `research/architecture/router_math.py` already has `expected_cascade(costs, qualities, reach_probs)`; extend it from a one-dimensional tier cascade to a **per-step layout search**: each step's (model, provider, max_tokens, context) is a choice, and Alpa's "reshard cost" is the token cost of reformatting one step's output for the next.
**Where.** `router_math.py` plus `CAPABILITY_MAP_2026-12.md` for the per-step quality floor and `LANE_LIMITS.md` for measured latency/rate caps.
**What to build.** `plan_layout(question_class, measured_profile)` returning the minimum expected-time layout that still clears the per-step quality floor; log the chosen layout per run so a price or latency change re-plans **without re-certifying** (same principle as `STANDARD_v0.md` §12).
**Free.** CPU-only search over the existing free lanes; the "cost" is seconds and $0, not dollars.

### 3. Bookend long judgments: put the answer-bearing text at the start and end — P3, P2
**From Lecture 18: Radial Attention uses a static diagonal-band mask because attention energy decays with spatial and temporal distance — near tokens get dense compute, far tokens sparse.**

The same decay is why models lose the middle of a long judgment (the P3 problem; also the lost-in-the-middle result Muse recorded in Lecture 15). Instead of fighting it, arrange the prompt around it.
**Where.** `prompts.py` `read_prompt` and the chunker in `engine.py` `step_read` (step 5).
**What to build.** Score judgment chunks against the issue text; order them **best chunk first, second-best chunk last, weakest in the middle** (bookends), so the two high-attention zones hold the answer and the quote instructions appear both before and after the text (query-aware contextualisation). Add a **middle probe** to certification: a synthetic question whose answer sits mid-document, run on each candidate writer for free.
**Why free / why high value.** It is a pure ordering change, no new model, and it targets the single biggest measured failure — in the lost-in-the-middle table a GPT-class model fell 75.8% → 53.8% just by moving the answer from position 0 to the middle.

### 4. Diversity-aware "keep" by semantic clustering — P4, P3, P9 (new idea Micah missed)
**From Lecture 18: Sparse VideoGen v2 clusters tokens by semantic similarity before selecting blocks; the share of useful computation rises from 28% (position-based) to over 86% (semantically clustered), and cached centroids update >70× faster.**

`engine.py` `step_keep` (step 4) keeps "the five best hits" from titles and snippets, i.e. it optimises **relevance only**. Cluster the five fetches by **coverage**, not just score.
**Where.** `engine.py` `step_keep` and `a2aj.py` `parse_hits`.
**What to build.** Fingerprint each hit snippet cheaply (hashed shingles, no model) or apply MMR (maximal marginal relevance) to penalise near-duplicates, then keep the best hit per cluster up to the 5-fetch cap in `a2aj.py` (`MAX_FETCH_REQUESTS = 5`). Step 5 then reads five *different* points instead of five versions of one point, so the same fetch budget buys more coverage and less duplicated step-5 spend (P9).
**New.** The P4 list is about writing, keep/drop and ranking; **diversity/coverage** is not on it, and it is the cheapest way to raise answer quality without more fetches.

### 5. A 1% probe canary for quote faithfulness — P5, P2
**From Lecture 18: Sparse VideoGen profiles about 1% of queries to choose its sparse pattern, costing roughly 3% overhead, and still holds quality at ~30% attention density.** A tiny sample estimates the whole.

**Where.** `engine.py` `step_verify` (step 7) / `verify.py`, and the nightly bench `phone/llm/bench.py` for the phone lane.
**What to build.** On a random ~1% of step-5 reads (or every Nth question), run the existing different-company critic against one planted quote error and one clean quote; record catch-rate and false-alarm rate into the certification log. If the sampled quote-match rate drops under the "5%-of-best" bar, trigger the halt-and-recover order in `CAPABILITY_MAP_2026-12.md` §8.3.
**Free.** ~1% extra calls on the free lanes and the cross-vendor critic we already require. It is a **monitor**, not a replacement for full certification.

---

## Lecture sections

### Lecture 11 — TinyEngine and Parallel Processing (deep read) — toolbox
**Teaches (2 lines).** How to run neural-network inference on microcontrollers by attacking data movement: loop order (i-j-k → i-k-j, ~12×), cache tiling (24 s → 1.2 s, ~20×), loop unrolling (~3×), SIMD, pthreads/OpenMP, CUDA + shared-memory tiles (~100×), Tensor Core MMA. Then convolution tricks: im2col vs implicit GEMM, in-place depthwise convolution (halves activation memory), NHWC vs NCHW layout choice, and Winograd (fewer multiplies for 3×3 filters). The engines are TinyEngine and TinyChatEngine.
**Ideas for us.**
- **P11 (phone):** decode at 2.6 tok/s on Qwen3-4B is almost certainly **memory-bandwidth-bound**, not FLOP-bound. Add a roofline row to `phone/llm/bench.py`: report tokens/s next to bytes-per-token (weights + KV cache) and the phone's effective bandwidth, so we know whether to shrink context/KV or chase a faster kernel. Compute `kv_bytes = 2 · layers · kv_heads · head_dim · ctx · bytes` and compare decode time to `kv_bytes / bandwidth`.
- **P12 (own server/model):** apply the lecture's "layout before arithmetic" rule when serving — fused kernels and a good layout from llama.cpp/TinyChatEngine first, a bigger GPU last. TinyChatEngine is the lecture's own free reference.
- **P9 (cost):** "implicit GEMM avoids materialising the duplicated im2col matrix" = do not materialise duplicate text; dedupe overlapping retrieved chunks before sending them.
**New idea Micah missed.** **Budget by bytes, not calls.** The lecture counts SRAM bytes as the real cost; add a per-run byte meter (prompt bytes in/out, log bytes) to the engine. It will expose waste the call-count budgets hide, such as re-sending the whole judgment on every retry.
**Verdict:** toolbox — the MCU kernels do not run in our stack, but the roofline/layout/bytes mindset does, and it feeds P11/P9 directly.

### Lecture 12 — Transformer and LLM (Muse read it properly; short) — toolbox
**Teaches (2 lines).** Self-attention, feed-forward, positional encoding and KV caching; the KV cache costs memory for decode speed (~160 GB in the lecture's 70B long-context example), and GQA shares K/V across query-head groups for ~8× smaller cache. RoPE plus position interpolation extends a pretrained window (LLaMA 2K → ~32K); also encoder vs decoder (BERT/GPT/T5/LLaMA), in-context learning, MoE and multimodal.
**One carry-over.** P3/P11 — use the GQA/KV-cache arithmetic here to size phone context, and position interpolation as the free route to longer phone context. Muse covered the lecture; not re-derived.
**Verdict:** toolbox.

### Lecture 13 — LLM Deployment Techniques (Muse read it properly; short) — toolbox
**Teaches (2 lines).** SmoothQuant (shift activation outliers into weights), AWQ (protect ~1% salient channels), QServe W4A8KV4 (~2–3× over TensorRT-LLM baselines), PagedAttention + continuous batching for KV memory, FlashAttention for lower memory traffic, and speculative decoding for lossless speedup.
**One carry-over.** P11/P12 — PagedAttention/continuous batching and 4-bit KV are exactly how one phone or small GPU serves several short jobs; a cheap draft model for speculative decoding is the free-ish way to lift the 2.6 tok/s. Muse covered it.
**Verdict:** toolbox.

### Lecture 14 — LLM Post-Training (Muse read it properly; short) — toolbox
**Teaches (2 lines).** SFT, then preference optimisation (RLHF/PPO/DPO/GRPO); parameter-efficient adaptation (LoRA, QLoRA, BitDelta); VILA/VILA-U multimodal; and RAG grounding.
**One carry-over.** P12 — **QLoRA** (4-bit frozen base + low-rank adapters) is the concrete free route to Micah's own trainable model on one consumer GPU; GRPO's within-group comparison is a cheaper self-grader skeleton for P5/P10. Muse covered it.
**Verdict:** toolbox.

### Lecture 15 — Long-Context LLM (Muse read it properly; short) — toolbox
**Teaches (2 lines).** Extending context (RoPE scaling, LongLoRA) and bounding its cost (StreamingLLM sinks + window, DuoAttention full vs streaming heads, Quest query-dependent page fetch at ~1% budget, LServe, Mamba/Jamba); Needle-in-a-Haystack and LongBench as position-sensitive tests.
**One carry-over (high value).** P3/P5 — Quest (fetch only query-matching pages) and DuoAttention are the strongest direct fit for long judgments, and Needle-in-a-Haystack is a **free position-sensitivity test** we should add to certification. It reinforces top ideas 3 and 5. Muse covered it; not re-derived.
**Verdict:** toolbox.

### Lecture 16 — Vision Transformer (image topic; short) — loser
**Teaches (2 lines).** Turning images into patch tokens, then window/linear/sparse attention for high-resolution perception; EfficientViT-SAM reports ~49× speedup at matched mask quality, plus token-based image generation.
**For us.** Nothing: it is vision perception and image generation. The linear-attention trick is already available for text via Lecture 15, so there is no new handle.
**Verdict:** loser — image-only, nothing for the legal-text pipeline or bot routing.

### Lecture 17 — Diffusion Model (Part I) (image/video topic; short) — loser
**Teaches (2 lines).** DDPM noising/denoising, classifier-free guidance, latent diffusion, Deep Compression Autoencoders (factor-64 latent compression), linear attention, and Sana/LongLive image/video generation.
**For us.** Nothing direct; DCAE's "compress into a far smaller latent" is only a metaphor for summarisation, and Lecture 18 has the better transferable patterns.
**Verdict:** loser — image/video generation, no text-pipeline fit.

### Lecture 18 — Diffusion Model (Part II) (deep read) — toolbox
**Teaches (2 lines).** Three ways to speed video-diffusion inference: **sparse attention** (Sparse VideoGen classifies spatial vs temporal heads, ~30% attention density; v2 semantic clustering lifts useful compute 28% → 86%; Radial Attention's static distance-decay mask targets O(L log L)), **low-bit quantization** (SVDQuant W4A4: ~3.6× smaller, >10× on an RTX 4090; Delta-DiT quantises activation deltas; QuantVideoGen compresses KV caches to 2 bits, 34 GB → 5 GB at PSNR 28.7), and **fewer steps** (AnyFlow flexible-step distillation). The engines are image/video-only; the four *patterns* transfer.
**Ideas for us.**
- **P3:** distance-decay attention → bookend long judgments (top idea 3).
- **P4:** semantic clustering → diversity-aware keep (top idea 4).
- **P5:** 1% profiling at ~3% overhead → 1% quote-faithfulness canary (top idea 5).
- **P11/P12:** QuantVideoGen's 2-bit KV cache is the concrete recipe that transfers straight to llama.cpp on the phone — `--cache-type-k q4_0 --cache-type-v q4_0` gives roughly the lecture's ~7× cache cut, i.e. ~7× longer context in the same RAM; SVDQuant's W4A4 is the recipe for a future image/video model on Micah's own server.
- **P9:** Delta-DiT stores a per-cube mean and quantises the residual → compress APCCS logs by storing a per-template prefix and delta-encoding the rest.
**New ideas Micah missed.** (a) **On-policy distillation** (AnyFlow stage 2 makes the student generate its own trajectories) → build step-5 validation items from the writer's **own past outputs**, not just gold fixtures, so the grader tests the distribution we actually serve (P5/P10). (b) **Cluster the kept case-law results** (from SVG v2) to catch near-duplicates — the new P4 handle above.
**Verdict:** toolbox — the specific engines do not run on text, but four patterns transfer; two (KV quantisation on the phone, the 1% probe) are win-grade even though the lecture as a whole is toolbox.

### Lecture 19 (Part I) — Distributed-Training (Part I) (deep read) — win
**Teaches (2 lines).** Why training is split across GPUs (a 175B model ≈ 3M GPU-hours ≈ 355 years on one), and the four axes: data, pipeline, tensor and sequence parallelism, coordinated by all-reduce (ring O(N) steps vs recursive-doubling O(log N)). Then ZeRO/FSDP shards the replicated training state (optimizer state → gradients → weights; ~5B parameters fit in 80 GB naively vs ~320B with ZeRO-3 across 64 GPUs), and pipeline microbatches lift utilisation 25% → 57%; Megatron-style tensor parallelism and ring attention for long sequences.
**Ideas for us.**
- **P7/P10 (top idea 1):** treat the seven-step job as a **pipeline across lanes**, microbatches = several questions in flight, and fill idle lane time. This is the scheduling blueprint for `LANE_LIMITS.md`.
- **P12:** with one GPU, ZeRO-1/2 (optimizer-state sharding/offload) plus QLoRA fits a 7B–8B fine-tune; FSDP is the free PyTorch route; multi-GPU is only needed beyond that.
- **P8:** the "all-to-all parallelism is limited by head count" lesson → do not fan one job across many chat lanes; a chat lane's real concurrency is 1, so keep it a pipeline.
**New idea Micah missed.** A **lane-utilisation meter** — record the fraction of each free lane's duty cycle that is actually busy. The current table records caps and failures but not idle time; pipeline scheduling should target those idle gaps. Pair it with "shard the cache, not the work": ZeRO's lesson that replicated state is the memory hog → shard the shared step cache/artifacts across runners instead of copying them into every job.
**Verdict:** win — pipeline + microbatch scheduling is usable now (P7/P10/P1), and ZeRO/QLoRA is the direct free route for P12.

### Lecture 19 (Part II) — Distributed-Training (Part II) (deep read) — win
**Teaches (2 lines).** Combining the axes into 2-D/3-D layouts (all-to-all within a 900 GB/s node, ring across 50 GB/s inter-node links) and letting **Alpa** search layouts with a compute + communication + resharding cost model (matched hand-tuning on GPT-39B, ~8× on a 70B MoE). Then cutting communication: gradient pruning with error feedback, **Deep Gradient Compression** (momentum correction + warm-up; 99.9% sparsity, ~597× gradient-size saving), PowerSGD low-rank, 1-bit/ternary/stochastic quantisation; and hiding latency with **delayed gradient averaging + stale correction** (~3×/2×/4× speedups; 8-node Raspberry Pi ~7.5×).
**Ideas for us.**
- **P3/P5/P7 (top idea 2):** Alpa's cost-model search → the per-step layout router over `router_math.expected_cascade`.
- **P1/P7 (top idea 1):** delayed averaging + stale correction → overlap the slow NVIDIA call and correct at the join.
- **P4/P9:** top-k gradient selection + error feedback → **top-k chunk retrieval with a carry-over queue**: send the top-k chunks now, keep the dropped-but-plausible ones, and re-inject them if the critic reports a missing point. Gradient quantisation → keep a low-bit fingerprint of every chunk so re-ranking is cheap.
- **P10:** PowerSGD warns that different workers' sparsity patterns become dense after all-reduce → when several lanes summarise one judgment, enforce a **shared summary skeleton** (same headings and order) so merged summaries do not duplicate and bloat.
**New ideas Micah missed.** (a) **Warm-up the bar, not just the model** — Deep Gradient Compression raises sparsity gradually; we should raise retrieval strictness/caps gradually over the first minutes of a run and relax if quality dips (a smooth version of P5 halt-and-recover). (b) **Momentum on escalation** — smooth the router's failure signal over the last 2–3 steps so one noisy bad quote does not escalate the whole question, directly damping the "fail over and over" loop in P7.
**Verdict:** win — the cost-model router and the overlap/stale-correction scheduler are both buildable now on the free lanes.

---

## If you only do three things

1. Build the **stage-queue + microbatch scheduler** (top idea 1): it is the least invasive fix for P1/P7 and needs no new model.
2. Add the **bookend ordering + middle probe** (top idea 3): a pure prompt change that attacks the best-measured long-judgment failure.
3. Extend `router_math.py` to a **per-step cost-model layout search** (top idea 2): it is the piece that turns P3's "unmeasured" into a re-plannable, certifiable choice.

WHAT YOU NEED TO DO NEXT: Nothing is needed from you. This is a draft pull request; you merge it.
