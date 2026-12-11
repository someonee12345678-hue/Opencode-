# Course notes C4b — Stanford CS336 Language Modeling from Scratch (Spring 2026), videos 10–18 of 18

FOR: Micah (UCLRCDE, APCCS, phone) · FROM: OpenCode (research) · DATE: 2026-12-11 · ISSUE: C4b (9 Dec course notes, queue position 2).

**Scope.** Videos 10–18 of the 18-video Spring 2026 playlist, in playlist order. Per the 9 Dec
narrowing, Muse already read this course (`COURSES_MUSE_CS336`) and left only title-level notes on
**Lectures 11, 12, 15, 16 and the Dan Fu guest lecture**, so those five are deep-read here from the
official PDF slides, the official executable trace source, or two independent public
transcript-derived note sets. **Lectures 10, 13, 14 and 17 were read in full by Muse**, so their
rows and sections stay short and say so. Free routes only: the official course site, the public
lecture repository, the public playlist and public notes. No sign-in, no paid key, no video
downloaded.

**Sources consulted.** Course page and schedule (<https://cs336.stanford.edu/>); the public lecture
repository (<https://github.com/stanford-cs336/lectures>) — `lecture_10.py`, `lecture_12.py`,
`lecture_13.py`, `lecture_14.py`, `lecture_17.py` (executable trace sources) and `lecture_11.pdf`,
`lecture_15.pdf`, `lecture_16.pdf` (extracted with a local PDF reader); the playlist
(<https://m.youtube.com/playlist?list=PLoROMvodv4rMqXOcazWaTUHhq-yembLCV>); and, for the guest
lecture only, the public transcript-derived notes at
<https://github.com/narain1/stanford-cs336-2026-notes> and
<https://az9713.github.io/cs336-language-modeling-notes/lecture-18.html>, reconciled with the
Together AI cache-aware-disaggregation report and the Parcae paper they cite. The playlist and the
schedule agree on this order. The course page lists a **Daniel Selsam** guest session as course
item 18, but there is no recording or material for it; the playlist's 18th video is the **Dan Fu**
guest lecture (course item 19). So videos 10–18 are course lectures 10–17 plus Dan Fu, exactly nine
videos. Every row below is one playlist video.

## Coverage

| No. | Video / source | What I read | Verdict |
| --- | --- | --- | --- |
| 10 | Inference | Full `lecture_10.py` trace source (Muse read it in full) | toolbox |
| 11 | Scaling laws (case study and details) | Full `lecture_11.pdf` slides (58 pages) | win |
| 12 | Evaluation | Full `lecture_12.py` trace source | win |
| 13 | Data (sources, datasets) | `lecture_13.py` (Muse read it in full) | toolbox |
| 14 | Data (filtering, deduplication, mixing, synthetic data) | `lecture_14.py` (Muse read it in full) | toolbox |
| 15 | Mid/post-training (SFT/RLHF) | Full `lecture_15.pdf` slides (65 pages) | win |
| 16 | Post-training — RLVR | Full `lecture_16.pdf` slides (61 pages) | win |
| 17 | Alignment — multimodality | `lecture_17.py` (Muse read it in full) | loser |
| 18 | Guest lecture: Dan Fu (inference systems, looped models) | Two public transcript-derived note sets + the primary reports they cite; no official slides or code exist | win |

## Top 5 ideas from this range

Ordered by impact on the open problems, best first. Each names the problem and the exact place it
plugs in.

1. **Cache-aware cold/warm routing and a per-artifact cache (P1, P3, P9).** Dan Fu's strongest
   serving lesson is that a request's cost is its **uncached** work, not its total length: a long
   prompt with a hot prefix is cheap, a short prompt with no cache is expensive. UCLRCDE re-reads
   the same judgment and re-derives the same quotes across questions, and re-fetches the same
   citations. Build `research/prototypes/caselaw_v0/cache.py` with
   `artifact_key(model, prompt_version, citation, judgment_sha)` and a small `get/set` store; wrap
   `step_read` so a repeat question on an unchanged judgment reuses the **verified quote spans**
   `(citation, char_start, char_end)` (not copied text), and wrap `step_keep` so a repeat query hash
   reuses the keep/drop decision. Add `estimate_uncached_tokens(ctx)` to `engine.py` and route the
   job to the fast or slow lane by that number, using the `predict_step_seconds()` predictor from
   the C4a file fitted from `StepLog`. Dan Fu's warning supplies the cache key: a changed model,
   tokenizer, prompt or adapter invalidates the entries. `prompts.read_prompt` already puts the
   stable rules and scenario before the variable judgment, which is the right prefix order; keep
   it. This is the most direct fix for #285: the 1–4-minute NVIDIA lane is spent only on genuinely
   new work.

2. **An output-health guard for the bots (P7, P8, P10).** Dan Fu's production failure signatures are
   the useful part: a rare bad token becomes the context for every later token, so autoregression
   turns one fault into a coherent wrong run — repeated tokens, a tool/JSON loop, or an
   ever-growing output. Add `research/prototypes/caselaw_v0/guard.py` and call it from
   `llm.py::LLMClient.call` on every response before accepting it: (a) repetition, as a 4-gram
   repeat ratio and repeated punctuation; (b) a tool/JSON loop, when the same tool name or the same
   key/value pair appears twice; (c) length, when output tokens exceed the step budget; (d) language
   drift, when the stopword ratio says the answer switched language; (e) the existing empty or
   truncated JSON check (`UC-P1`). Return a stable `UC-R2` "unhealthy output" code, mark the lane
   unhealthy and pause it rather than retrying blindly, and log the signal to `StepLog` and
   `research/architecture/LANE_LIMITS.md`. For the web-chat lanes this is the fix for the "same
   button / same tool again" loop, because the guard reads the visible action, not just the text.

3. **A rubric critic plus pairwise, length-debiased certification (P2, P5, P10).** Lecture 12's
   evidence is direct: WildBench gets reliable judging from a **checklist**, and AlpacaEval found
   LLM judges favour longer answers, so the metric had to be debiased; pairwise comparisons between
   similar responses give more signal than an absolute score. Change `prompts.critic_prompt` from
   one "unsupported" list to a short rubric with a per-item verdict: quote is an exact substring,
   citation exists in the supplied cases, each claim is carried by a quote, jurisdiction and date
   match, no invented fact. Score it in `engine.step_verify`. In
   `research/prototypes/certification/STANDARD_v0.md`, add (a) a pairwise A/B mode on the same seed
   item, (b) a length-controlled win rate and a reported answer length, and (c) a frozen rubric.
   Record the judge's provider and model so its bias is measurable, and keep the cross-company
   rule from `CAPABILITY_MAP_2026-12.md` §2.3. This directly raises P2 and makes P5 cheaper: a
   pairwise check is two calls, not a full re-certification run.

4. **Verifiable-reward sampling: best-of-K now, RLVR later (P5, P10, P12).** Lecture 16's GRPO is
   PPO without the value model: sample a group, score each sample, normalise the reward within the
   group, and update. Our domain is unusually friendly to this because the reward is exact and
   already in code: `verify.quote_in_text`, a citation present in `ctx.judgments`, a JSON object
   that parses, A2AJ query syntax, and a match to the declared legal test. Add
   `engine.evaluate_answer()` returning one scalar from those checks, then `best_of_k(step, k)` in
   `llm.py`: sample K cheap-lane candidates, verify, keep the best, and log the group mean and
   spread. Use it first as a **measurement** — best-of-8 tells certification whether a failure is a
   model limit or a sampling lottery, and it filters seed items the model already solves. Use the
   same reward later as the RLVR signal for Micah's own model: no reward model, no paid judge, and
   it optimises quote faithfulness rather than a style preference. Apply the Dr. GRPO length/std
   correction so a short correct answer is not penalised against a long one.

5. **Preference pairs from the writer/grader loop, then length-controlled DPO (P10, P12, P5).**
   Lecture 15 reduces DPO to "positive gradient on the chosen answer, negative on the rejected",
   with no reward model and no on-policy rollouts. The engine already manufactures such pairs for
   free: `step_answer` writes a draft, `step_verify` drops bad quotes and can trigger
   `step_answer` a second time, and the critic lists unsupported claims. Log every
   `(scenario, chosen, rejected, reason, critic_provider, model)` when the redo verifies and the
   first draft does not, or when two lanes disagree. Use the pairs two ways: (a) a free local
   evaluation, as preference accuracy of candidate models on our own distribution, and (b) DPO on
   Micah's own model. Take the lecture's warnings seriously: guard overoptimisation with a held-out
   pair set, keep a reference/KL anchor against mode collapse, and use length-normalised DPO
   (SimPO) because preference data has a strong length effect. Where: `engine.py` (log the pair) and
   a new training section in `research/models/OWN_MODEL_PLAN_2026-12.md`; the measurement hooks go
   in `CAPABILITY_MAP_2026-12.md` Part D.

**Verdict note.** The two deep-read theory lectures (11 and 16) and the two training lectures (15
and 16) all hand off shippable work; the evaluation lecture (12) gives the measurement discipline;
the Dan Fu guest lecture gives the best serving and reliability material in the whole range.
Lecture 10 is a strong toolbox and its draft/verify asymmetry is used in ideas 1 and 4. Lecture 17
is the only loser.

## Lecture sections

### Video 10 — Inference (Muse read it in full; short)

**What it teaches (2 lines).** Inference is the real workload: many repeated calls rather than one
training run, and it is **memory-bound** and dynamic. Prefill is compute-bound and parallel;
generation is bandwidth-bound and sequential, so the KV cache is the bottleneck. The lecture then
surveys GQA/MLA/CLA, local attention, quantisation, pruning/distillation, **speculative sampling**
(cheap draft, target verify, lossless), continuous batching and PagedAttention.

**Ideas (P1–P12).**
- **P1, P3, P9:** Use the prefill/decode asymmetry as a pipeline rule: checking is cheaper than
  generating. Let a cheap lane draft candidate queries, a keep list or quote spans, and let code or
  a stronger lane **verify** instead of regenerate. `verify.quote_in_text` already checks quote
  spans for free; `queries.valid_a2aj_syntax` checks query syntax.
- **P1, P9:** Order prompts so the stable part (rules + scenario for the five `read` calls) comes
  first, which is what `prompts.read_prompt` already does; any provider prefix cache can then reuse
  it.
- **P11:** The phone's 2.6 tokens/s is the decode regime: the KV cache is read every token. Size the
  phone context with `kv_bytes = 2 · layers · kv_heads · head_dim · ctx · bytes`, and prefer
  prefill-heavy night work (classify, tag, sort) over long generation.
- **P12:** On Micah's own server, vLLM/SGLang (continuous batching, PagedAttention) are the free
  serving route; 4-bit KV and GQA/MLA are the memory levers.

**New ideas Micah missed.** Separate **TTFT from throughput** when scheduling: an interactive
question wants a small prefill batch, while a night batch wants a large generation batch. APCCS
should route by the objective, not by a single "fast lane" label.

**Verdict: toolbox (Muse covered).** The draft/verify idea is carried into the top five.

### Video 11 — Scaling laws: case study and details (deep read) — win

**What it teaches (2 lines).** How real labs actually choose learning rate, batch size and
model/data ratio: MiniCPM uses muP and a warmup-stable-decay (WSD) schedule, DeepSeek fits LR/batch
from small runs and uses WSD, and both avoid the full cosine sweep. The lecture then explains muP
(keep activations and their updates order-one as width grows), its sensitivity to RMSNorm gains,
strong weight decay and exotic optimizers, and the newer isoflop/MoE recipes (LLaMA 3, Hunyuan,
Kimi K2, Minimax).

**Ideas (P1–P12).**
- **P12, P5:** Adopt WSD for any training Micah does. Train once with warmup → stable → decay, then
  branch or restart at the end of the stable phase to get several data-size points for a
  Chinchilla-style fit. That turns a sweep that cost `n²` into roughly one run plus short decays.
  Put the recipe in `research/models/OWN_MODEL_PLAN_2026-12.md`; the small-scale fit belongs beside
  `phone/llm/bench.py`.
- **P12:** Use muP init/LR scaling so hyperparameters transfer across widths. Keep the
  width/aspect ratio fixed while scaling; remove learnable RMSNorm gains and avoid strong weight
  decay, because the lecture names both as muP breakers.
- **P5:** "Assume the transformer is invariant to scale, then verify" is a measurement budget: fix
  most hyperparameters and sweep only the ones that are measured to matter (model, retrieval `k`,
  context budget, prompt version). That is the smaller grid in `CAPABILITY_MAP_2026-12.md` Part D
  and the config search for P3/P4.
- **P7:** When comparing lanes, hold compute and token budget constant. Otherwise a speed
  difference is confounded by scale, which is the lecture's repeated warning about scaling studies.

**New ideas Micah missed.** Scaling analysis is a **measurement plan, not a training run**: the WSD
branch points give a quality-vs-data curve from one model, which is exactly what a free-lane project
needs. Also, the lecture's muP failure under strong weight decay is a warning for fine-tuning a
small adapter: regularise lightly, or the adapters stop transferring.

**Verdict: win.** The WSD branch trick and the muP transfer rules are directly usable for P12 and
make the P3/P5 grid cheaper.

### Video 12 — Evaluation (deep read) — win

**What it teaches (2 lines).** There is no one true evaluation; choose the evaluation for the
decision you are making. The lecture walks through perplexity, exam benchmarks (MMLU/GPQA/HLE), chat
benchmarks (Arena/AlpacaEval/WildBench), agentic benchmarks (SWE-bench/Terminal-Bench/CyBench),
reasoning (ARC-AGI) and safety, then the traps: ecological validity, train-test contamination,
dataset quality, and whether you are evaluating a method, a model or an agent.

**Ideas (P1–P12).**
- **P2, P5, P10:** The rubric/checklist judge and the pairwise mode are promoted to the top five.
  Change `prompts.critic_prompt` to explicit checks, and add pairwise A/B plus length control to
  `research/prototypes/certification/STANDARD_v0.md`.
- **P5:** Name the object being certified. UCLRCDE is an **agent scaffold**, not a bare model, so a
  profile must record the engine version, prompt version and retrieval config as part of the
  measured unit. Add those fields to the profile schema in `CAPABILITY_MAP_2026-12.md` §6; without
  them a "model" score silently moves when the prompt changes.
- **P5:** Contamination is less of a risk because our fixtures are made up, but that is a strength
  to protect: keep the seed suite private, add **fresh** made-up items each certification round, and
  never train on the certification fixtures.
- **P4:** An agentic benchmark measures the scaffold plus the model, which is exactly the search
  pipeline: query writing, keep/drop and ranking are part of the score, not a nuisance. Score the
  whole pipeline, and keep a per-step breakdown in `StepLog`.
- **P10:** The lecture's agent-scaffold list (explicit todo, hierarchical delegation, persistent
  memory, context engineering) is a checklist for APCCS. Record which scaffold features a job used
  so a reliability change is attributable.

**New ideas Micah missed.** (a) **Pairwise beats absolute** when two models are close, and it is
cheaper than a new certification run. (b) **Report answer length with every win rate**, because
both human and LLM judges reward length. (c) **Use fresh evals**: regenerate made-up fixtures each
round to stop the engine overfitting to its own seed suite. (d) The benchmark should look like the
decision — a real family-law question, not an exam question — so build the seed items from the
question types users actually ask, with no real case data (P6).

**Verdict: win.** The rubric critic, pairwise mode and the model-versus-scaffold distinction are
ship-alone changes.

### Video 13 — Data: sources and datasets (Muse read it in full; short)

**What it teaches (2 lines).** Where training data comes from (Common Crawl, Wikipedia, GitHub,
arXiv, books), what the licences and court cases say, and how the major datasets were built (C4, The
Pile, Dolma, DCLM, Nemotron-CC, The Stack, CommonPile). The recurring point: data is the differentiator,
it is a long-tail human effort, and much of the pipeline is still heuristic.

**Ideas (P1–P12).**
- **P4:** Treat the source mix as a knob. `a2aj.search_params` fixes `dataset="BCCA,BCSC"`; measure
  `BCCA` versus `BCSC` versus both as a retrieval parameter, as the C4a scaling idea suggests for
  data composition.
- **P2, P5:** Add a **provenance record** for every fixture and every fetched case: source, date,
  licence and a content hash. It makes the certification auditable and supports the P6 privacy
  rule by showing that only public or made-up text was used.
- **P9:** The A2AJ index is the moat, not the model. Spend effort on coverage (which courts, which
  years) before spending it on a bigger free model.

**New ideas Micah missed.** A **coverage ledger** for A2AJ — per court and per year, how many
judgments and how deep the text — would tell the engine when a failure is a model failure and when
it is simply a gap in the corpus. That is a data-provenance idea the open-problem list does not
cover.

**Verdict: toolbox (Muse covered).**

### Video 14 — Data: filtering, deduplication, mixing, synthetic data (Muse read it in full; short)

**What it teaches (2 lines).** The processing pipeline: HTML→text, filtering with a target set
(language ID, quality, toxicity), exact and near deduplication (MinHash + LSH), and data mixing
(proportional, UniMax caps, regression-based mixing, simulated epoching). Then synthetic
post-training data: build environments and tasks, collect teacher responses, filter hard.

**Ideas (P1–P12).**
- **P4, P9:** Deduplicate before spending a fetch. `a2aj.parse_hits` deduplicates only by citation;
  add a cheap MinHash/LSH pass over snippets so five near-identical versions of one case do not
  consume the five-fetch budget (`a2aj.MAX_FETCH_REQUESTS`). This is the P4 "keep/drop" improvement
  the list does not yet name.
- **P4:** Filter snippets against a **target set** of on-point judgments (a small lexical or
  fastText-style score), and remember the lecture's warning that the best threshold is
  scale-dependent: a short run wants high precision, a long run can afford lower quality.
- **P5, P10:** Generate made-up seed and training items synthetically from public judgments, then
  filter by difficulty (keep what the current model fails). Do not use real case files (P6).
- **P9:** Compress logs by storing a template prefix and delta-encoding the rest, which is the
  data-version of the lecture's "remove boilerplate" rule.

**New ideas Micah missed.** Apply **simulated epoching** to retrieval: cap how many times the same
judgment can be fetched across a run so a scarce, high-scoring case cannot dominate five reads.
Also, treat prompt variants as "sources" and use regression-based mixing to choose the prompt
mixture at small scale instead of by hand.

**Verdict: toolbox (Muse covered).**

### Video 15 — Mid/post-training: SFT and RLHF (deep read) — win

**What it teaches (2 lines).** Post-training is imitation (SFT) followed by optimisation (RLHF):
what instruction data contains (style, length, detail, tool use, safety), why fine-tuning on tail
knowledge can cause hallucination, and how mid-training mixes instruction data into pre-training.
Then preference data, PPO and DPO, and the side effects: overoptimisation of the reward, mode
collapse and length bias.

**Ideas (P1–P12).**
- **P10, P12, P5:** The preference-pairs idea is promoted to the top five. Log `(chosen, rejected)`
  from the existing writer/grader/critic loop and use it for a local evaluation and for DPO on
  Micah's own model.
- **P2, P12:** Do not fine-tune facts into the model. Keep retrieval (A2AJ) for case law and use
  SFT only for format, style and refusal behaviour; the lecture's knowledge-extraction section is
  the evidence.
- **P10, P5:** Guard against overoptimisation: stop the writer/grader loop when the held-out score
  stops improving, not when the in-loop reward peaks; keep a reference model or KL anchor so the
  policy does not collapse; use length-normalised DPO because preference data favours length.
- **P9, P12:** A few hundred examples of the right behaviour (safety, format, citation) move a model
  a lot; the long tail benefits from more data. Do not scale data to fix a format problem.
- **P10:** AI feedback is near human agreement, but the annotator's identity shifts behaviour. Our
  "annotator" is a critic model, so record its provider and model and measure its bias.

**New ideas Micah missed.** (a) **The grader loop is a preference-data factory** — every corrected
answer is a free training pair, a use the open-problem list does not mention. (b) **Mid-training**
(mix instruction data into continued pre-training) is the free way to teach a small model a style
without catastrophic forgetting. (c) **Annotator provenance**: label each preference with which
critic produced it, or the own-model training will inherit one company's blind spot.

**Verdict: win.** DPO from existing pairs, the overoptimisation stop rule and length control are
concrete.

### Video 16 — Post-training 2: reinforcement learning from verifiable rewards (deep read) — win

**What it teaches (2 lines).** PPO is complicated and needs a value model; GRPO removes it and uses
a group-normalised reward, then variants fix its length and standard-deviation biases. The case
studies — DeepSeek R1, Kimi K1.5 and Qwen 3 — show the recipe: verifiable rewards, difficulty
filtering, curriculum, SFT distillation, length control, test-time scaling and, for code,
agentic RL.

**Ideas (P1–P12).**
- **P5, P10, P12:** Verifiable-reward sampling is promoted to the top five. `engine.evaluate_answer()`
  plus `best_of_k()` gives a free best-of-K selector now and an RLVR reward later, with no reward
  model.
- **P5:** Filter the seed suite by **difficulty**: keep items the current model fails at best-of-8,
  and drop items it already solves. That is the Kimi/Qwen recipe applied to certification, and it
  stops a high score that only measures saturation.
- **P12:** Use a curriculum (easy → hard) and sample in proportion to `1 - success_rate` when
  building training data, so compute goes to unsolved cases.
- **P9, P10:** Length control: reward a correct short answer over a correct long one, as Kimi does
  late in training, to cut tokens without cutting correctness.
- **P7, P10:** RL infrastructure is rollout-bound. Rollouts are inference; keep them on the cheap
  lane and batch uneven lengths, or the training loop inherits the 1–4-minute call problem.

**New ideas Micah missed.** (a) **Our task is a natural RLVR benchmark** because quote, citation
and format are exactly checkable — the open-problem list treats evaluation as a critic problem, but
it is also a reward problem. (b) **Expert models**: Qwen 3 Next trains separate web/UX/QA/SWE
experts and distils them; the same move is a small per-issue prompt/adapter library for UCLRCDE,
which is the C4a mixture-of-experts idea with a concrete training route. (c) **Unbiased GRPO** (the
Dr. GRPO fix) matters if we ever train: the naive group standard-deviation term upweights easy and
hard questions.

**Verdict: win.** Best-of-K and difficulty filtering are usable immediately; RLVR is the free route
for P12.

### Video 17 — Alignment: multimodality (Muse read it in full; short)

**What it teaches (2 lines).** How to put images, video and audio into a token model: CLIP/SigLIP
contrastive encoders, LLaVA/Qwen-VL projector stacks, AnyRes and MRoPE for resolution and position,
and Chameleon's fully discrete tokens for generation. The theme is that non-text modalities must be
turned into tokens, and comprehension versus generation want different encoders.

**Ideas (P1–P12).**
- **P1–P12:** Nothing direct for the text case-law pipeline or the bot router. The only adjacent
  use is future PDF/scan ingestion: AnyRes and OCR are the route if a public judgment arrives as an
  image, but A2AJ already supplies `unofficial_text_en`, so this is not a current problem.

**New ideas Micah missed.** None that beat the text route. A multimodal model in the loop would add
cost and a new failure surface (P1/P8) without improving quote faithfulness.

**Verdict: loser.** Image/video/audio modelling, no fit for the legal-text pipeline or bot routing.

### Video 18 — Guest lecture: Dan Fu, inference systems and looped models (deep read) — win

**What it teaches (2 lines).** Follow a request through a real serving system: routing, prefix-cache
lookup, prefill, decode, sampling and streaming. Prefill and decode are different regimes (compute-
bound versus bandwidth-bound), so the talk covers prefill/decode disaggregation, KV/prefix caching,
continuous batching, cache-aware cold/warm routing, megakernels and the rare production failures
that autoregression amplifies; then it turns to **looped/recurrent transformers** (Parcae), which
reuse a block to add depth without adding parameters, and to architecture–hardware–workload
co-design.

**Ideas (P1–P12).**
- **P1, P3, P9:** Cache-aware cold/warm routing and the per-artifact cache are the top idea. Route
  by uncached tokens, cache verified quote spans and keep decisions, and invalidate on a model or
  prompt change. `engine.py`, `a2aj.py` and a new `cache.py` are the places.
- **P7, P8, P10:** The output-health guard is the second idea. Repetition, tool/JSON loops, length
  blow-ups and language drift are the observable signatures; `llm.py` and a new `guard.py` are the
  places.
- **P1, P7:** Continuous batching is iteration-level scheduling: admit a new job whenever a slot
  frees, rather than waiting for a static batch to finish. For APCCS this belongs in the `runner/`
  job picker and the dispatch rules in `LANE_LIMITS.md`; for the web chats, keep one job per chat
  (P8) but admit at step boundaries.
- **P9:** The cache hierarchy (GPU → host → SSD) is the model for our artifact store: hot quotes in
  memory, warm judgments on disk, cold corpus re-fetchable. Copy-on-write at block level is the
  same as sharing a verified quote set across questions and only appending new spans.
- **P11, P12:** Looped/recurrent transformers trade unique parameters for repeated compute. On a
  16 GB phone that is attractive: fewer distinct weights means more room for KV cache, and a small
  recurrent block can stay resident. For Micah's own model, recurrence is an extra scaling axis —
  compare a fixed-depth baseline, a parameter-matched looped model and a FLOP-matched baseline
  before committing.
- **P10, P12:** Co-design: start from the deployment hardware's memory, bandwidth and formats, then
  choose GQA/MLA, low-precision KV and recurrence. On a server, vLLM/SGLang with 4-bit KV is the
  free first step; a megakernel is a later expert optimisation.

**New ideas Micah missed.** (a) **The cache key must include the model, tokenizer and prompt
version**, or a silent model switch (P8) serves stale quotes. (b) **Test rare paths**: unusual
judgment lengths, a missing paragraph marker, an empty search, a tool-call transition and a
truncated response — these are the production failures a happy-path suite never sees. (c) **Amdahl's
law**: optimising a step that is 20% of end-to-end time buys little; profile the whole run before
choosing a target (which is why `StepLog` matters). (d) **Looped models for the phone** are the most
interesting P11/P12 idea in the whole range, because they attack the parameter-memory wall instead
of the token-rate wall.

**Verdict: win.** The cache-aware router, the output-health guard and the looped-model direction are
all concrete and free.

---

**If you only do three things.**

1. Build the **cache-aware cold/warm router and artifact cache** (top idea 1): it is the most direct
   answer to the #285 timeouts and to repeated P9 spend, and it needs no new model.
2. Add the **output-health guard** (top idea 2): a small deterministic check that stops the bots
   from looping on a bad token, which is the P7/P8 failure mode in one place.
3. Turn the critic into a **rubric + pairwise judge** (top idea 3): it attacks P2 directly and makes
   P5 cheaper and less length-biased.

**WHAT YOU NEED TO DO NEXT:** Review the draft pull request and merge it if you accept the nine-row
coverage and the five top ideas — the two changes I would start with are the cache-aware router
(P1/P9) and the output-health guard (P7/P8). Nothing else is needed from you. This is a draft pull
request; you merge it.
