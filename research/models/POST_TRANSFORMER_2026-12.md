# POST-TRANSFORMER 2026-12 — NCM, Mamba / state-space, OLMo micro, and the hard problems

FOR: Micah · FROM: OpenCode (research) · DATE checked: **2026-12-07**. Every claim below comes from the official page, paper or model card named in the bullet, opened on that date. **Nothing was run.** No weights were downloaded, no model was served, no account was created and no paid key was used. Free lanes only. Quotes are copied from the source and each is under 15 words.

**Scope.** The question is whether post-transformer models can solve the six hard problems: (1) effective context far below the advertised window / context rot, (2) the U-shape (middle facts missed), (3) multi-turn degradation, (4) cost per token when reading 5–10 full judgments, (5) exact-quote faithfulness, and (6) Micah's local-server plan (own weights, trainable and editable, files local).

**Two honesty notes.**
1. The Reddit thread was used only to find the NCM repo and Hugging Face links. **No fact below comes from Reddit**; every claim is checked against the official source.
2. The CACM article returned HTTP 403 (Cloudflare) on direct fetch, so it was read through a reader proxy (`r.jina.ai`) on 2026-12-07. Its text is quoted below; it is a news survey, not a benchmark paper.

---

## 1. The one table

Problems: **1** context rot · **2** U-shape · **3** multi-turn · **4** cost per token · **5** exact quote. Ratings are about *reading long documents*, not about text generation. "Unknown" means no published test, not a guess.

| Model / family | 1 Context rot | 2 U-shape | 3 Multi-turn | 4 Cost / token | 5 Exact quote | Free run path (no sign-up) | Licence |
|---|---|---|---|---|---|---|---|
| **NCM** (Hazy Research) | **Unknown** — no long-context eval | **Unknown** — no position test | **Unknown** — no multi-turn eval | **Unknown for reading**; 9–31× faster than diffusion baselines for generation ([repo](https://github.com/HazyResearch/ncm)) | **Unknown** — tokenizer reconstructs text, no quote test | CPU in a GitHub Actions VM (FP32 fallback); tiny task checkpoints ([repo](https://github.com/HazyResearch/ncm)) | MIT ([repo](https://github.com/HazyResearch/ncm)) |
| **Mamba / Mamba-2 / hybrids** | **Worse** on recall-heavy long context ([Zoology](https://hazyresearch.stanford.edu/blog/2023-12-11-zoology1-analysis)) | **Unknown**; middle retrieval is recall, so likely weak | **Unknown** — no multi-turn eval | **Better**: linear scaling, 5× throughput, fixed-size state ([Mamba paper](https://arxiv.org/abs/2312.00752)) | **Worse**: transformers "dramatically outperform" SSMs at copying ([copying paper](https://arxiv.org/abs/2402.01032)) | CPU via HF `transformers` (slow); 130M–2.8B checkpoints ([repo](https://github.com/state-spaces/mamba)) | Apache-2.0 ([repo](https://github.com/state-spaces/mamba)) |
| **OLMo micro** (Ai2) | **Same/better** at 32K; 64K supported ([blog](https://huggingface.co/blog/allenai/olmicro)) | **Unknown** — no U-shape test | **Unknown** — base models only, no chat tuning | **Better**: 1.55 GiB context memory at 64K vs 7.50 GiB all-attention ([blog](https://huggingface.co/blog/allenai/olmicro)) | **Unknown** — strong reading QA, no quote test | CPU in a GitHub Actions VM (slow PyTorch path); 275M–2.7B ([repo](https://github.com/allenai/olmicro)) | Apache-2.0 ([repo](https://github.com/allenai/olmicro)) |
| **Close relatives** (Jamba, Titans, RetNet, Based, JRT) | Not tested here | Not tested here | Not tested here | Mixed; see §5 | Not tested here | Self-host only unless an API is named | Varies |

**One-line answer.** OLMo micro is the only one of the three that is *built and measured* for long-document reading at small size; Mamba is the cheap-recall trade-off and is documented **worse** at exact copying; NCM is a fast *generator*, not a reader. None has a published U-shape, multi-turn or exact-quote result, so none can replace step 5 or the router on evidence we have. OLMo micro is the best fit for Micah's local-server plan.

---

## 2. NCM — Next-Concept Modeling (Hazy Research)

**What it is, in plain words.** NCM is a two-stage, non-autoregressive text generator. Stage 1 is a multiscale residual VQ tokenizer that turns text into a hierarchy of discrete codes, coarse to fine. Stage 2 is a transformer that predicts the hierarchy one level at a time and generates **all codes within a level in parallel**, so generation takes one forward pass per level instead of one per token ([repo](https://github.com/HazyResearch/ncm); [paper](https://arxiv.org/abs/2610.14162)). It is *not* a long-document reader and has no chat interface.

**Published results on problems 1–5.**
- **1–3 (context rot, U-shape, multi-turn):** no published test. The paper evaluates language modelling (TinyStories, LM1B, OpenWebText), translation (WMT14 De–En), summarisation (XSum), Sudoku reasoning, scaling, inference speed and training efficiency ([paper abstract](https://arxiv.org/abs/2610.14162); [blog](https://hazyresearch.stanford.edu/blog/2026-10-12-ncm)). Long-context recall and multi-turn are out of scope, so the honest rating is **unknown**.
- **4 (cost):** NCM is **9–31× faster than strong diffusion baselines** and uses 4–4.9× fewer training tokens ([repo](https://github.com/HazyResearch/ncm): "generating 9-31× faster"; [blog](https://hazyresearch.stanford.edu/blog/2026-10-12-ncm)). That is a generation-speed result against diffusion models, **not** a cost-per-token result against a transformer reading a 40k-token judgment. Do not read it as a step-5 saving.
- **5 (exact quote):** the tokenizer has a "token-level reconstruction objective" ([blog](https://hazyresearch.stanford.edu/blog/2026-10-12-ncm)), but the paper has no long-document verbatim-copy test. **Unknown.**

**Checkpoints.** Task-specific tokenizer + generator pairs for XSum, WMT14 De–En, Sudoku (easy/medium/hard), LM1B (small/medium/large), TinyStories and OpenWebText ([HF card](https://huggingface.co/hazyresearch/ncm-checkpoints)). The LM1B sizes are 97M, 317M and 725M parameters ([blog](https://hazyresearch.stanford.edu/blog/2026-10-12-ncm)); the other task sizes are not stated on the card. **Licence MIT** ([HF card](https://huggingface.co/hazyresearch/ncm-checkpoints): "License: mit"). **No chat or instruction-tuned version.**

**Can it run for free?**
- **CPU in a GitHub Actions VM (4 vCPU / 16 GB):** yes in principle. The repo says inference falls back to **CPU in FP32** when no CUDA GPU is available ([repo](https://github.com/HazyResearch/ncm): "fall back to Apple Silicon (MPS) or CPU in FP32"). The TinyStories and LM1B-small checkpoints are the realistic CPU targets; XSum/WMT14 will be slower.
- **Free GPU (Colab, Kaggle, Spaces/ZeroGPU, Together credits):** possible on Colab/Kaggle/ZeroGPU, but all need an account/sign-up, which this job's rules exclude. Together does **not** list NCM; the HF card says "This model isn't deployed by any Inference Provider" ([HF card](https://huggingface.co/hazyresearch/ncm-checkpoints)).
- **Phone (Nothing Phone 3, 16 GB):** the tiny checkpoints fit in RAM, but the code path is PyTorch + custom tokenizer/generator and there is no phone-specific build. Speed is unproven.

**Maturity.** 2,137 stars, 306 forks, 30 commits, created 2026-10-11, last push 2026-12-07, 8 open issues and 10 open PRs; **no releases** ([GitHub API](https://api.github.com/repos/HazyResearch/ncm), checked 2026-12-07). MIT. Five community Spaces demo the checkpoints, including a WebGPU demo ([HF card](https://huggingface.co/hazyresearch/ncm-checkpoints)). Research code, not a production reader. No API.

---

## 3. Mamba / Mamba-2 / hybrids (state-space models)

**What it is, in plain words.** Mamba is a selective state-space model (SSM). Instead of attention over every token, it keeps a compact running state that is updated as tokens arrive; the SSM parameters are functions of the input, so the model can choose what to propagate or forget ([Mamba paper](https://arxiv.org/abs/2312.00752)). Mamba-2 recasts the layer as a structured state-space dual and makes the core layer **2–8× faster** ([Mamba-2 paper](https://arxiv.org/abs/2405.21060)). Hybrids mix Mamba/SSM layers with some attention; AI21's Jamba is the commercial example the CACM article names ([CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/)).

**Published results on problems 1–5.**
- **1 (context rot / recall):** this is the documented weak spot. Hazy's Zoology work finds "Mamba quality falls off as the number of MQAR keys" grows, i.e. as more key–value pairs must be recalled from the context ([Zoology](https://hazyresearch.stanford.edu/blog/2023-12-11-zoology1-analysis)). The abstract says the model "started dropping off at longer sequence lengths" and that the fixed hidden state makes it hard to store many keys and values. Rating: **worse** for recall-heavy long context.
- **2 (U-shape):** no direct U-shape test is published. Middle-of-context retrieval is exactly the recall task above, so the honest rating is **unknown, likely weak**.
- **3 (multi-turn):** no multi-turn result is published. **Unknown.**
- **4 (cost):** the strongest case. Mamba has "fast inference (5× higher throughput than Transformers)" and "linear scaling in sequence length" ([Mamba paper](https://arxiv.org/abs/2312.00752)); Mamba-2's core layer is 2–8× faster ([Mamba-2 paper](https://arxiv.org/abs/2405.21060)). Memory stays fixed with sequence length instead of a growing KV cache. Rating: **better**.
- **5 (exact quote):** the clearest negative. The "Repeat After Me" paper shows "transformers ... dramatically outperform state space models at copying and retrieving information from context", with a theoretical argument that a fixed-size latent state cannot copy arbitrary input ([copying paper](https://arxiv.org/abs/2402.01032)). Rating: **worse**.

**Checkpoints.** Pretrained base models on Hugging Face: `mamba-130m`, `mamba-370m`, `mamba-790m`, `mamba-1.4b`, `mamba-2.8b`, `mamba2-130m`, `mamba2-370m`, `mamba2-780m`, `mamba2-1.3b`, `mamba2-2.7b`, plus `transformerpp-2.7b`, `mamba2attn-2.7b` and `mamba-2.8b-slimpj` ([repo](https://github.com/state-spaces/mamba)). Trained on the Pile (300B tokens) or SlimPajama (600B for the slimpj model). **Licence Apache-2.0** ([repo](https://github.com/state-spaces/mamba); [HF mamba2-130m card](https://huggingface.co/state-spaces/mamba2-130m)). **Base models only:** "without any form of downstream modification (instruction tuning, etc.)" ([repo](https://github.com/state-spaces/mamba)). No chat-tuned release is named.

**Can it run for free?**
- **CPU in a GitHub Actions VM (4 vCPU / 16 GB):** the 130M models are feasible through Hugging Face `transformers` on CPU, but slow; the CUDA `selective_scan_cuda` extension is opt-in and not needed for the PyTorch path ([repo install table](https://github.com/state-spaces/mamba)). Use the smallest checkpoints.
- **Free GPU:** Colab/Kaggle/ZeroGPU work but need an account. Together does **not** list these checkpoints; the HF card says "This model isn't deployed by any Inference Provider" ([HF mamba2-130m card](https://huggingface.co/state-spaces/mamba2-130m)).
- **Phone (Nothing Phone 3, 16 GB):** the 130M–2.8B weights fit (130M ≈ 0.26 GB in bf16), but phone support is not claimed by the repo and speed is unproven.

**Maturity.** 19,043 stars, 1,850 forks, 235 commits, created 2023-12-01, last push 2026-11-08, 540 open issues and 107 open PRs ([GitHub API](https://api.github.com/repos/state-spaces/mamba), checked 2026-12-07). Apache-2.0. The architecture is used in commercial hybrids (the CACM article names Jamba: "combines transformer elements with Mamba-style state spaces", [CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/)), but this repository is research code. No first-party API.

---

## 4. OLMo micro (Ai2)

**What it is, in plain words.** OLMo micro is a suite of five **fully open base** language models from 275M to 2.7B parameters. They use a hybrid architecture: **80% recurrent Gated DeltaNet layers and 20% full-attention layers** (a 4:1 block), with no positional encodings, and context up to **64K tokens** ([blog](https://huggingface.co/blog/allenai/olmicro): "five fully open base language models ranging from 275 million to 2.7 billion"). Only one in five layers keeps a growing KV cache; the recurrent layers keep a fixed-size state.

**Published results on problems 1–5.**
- **1 (context rot / effective context):** the blog reports that at **32,768 tokens** (the longest length all compared models support) OLMo micro "outperforms most similarly sized base models on HELMET" and on RULER, and beats Qwen3.5 4B and Gemma 4 E4B on long-document QA and in-context learning ([blog](https://huggingface.co/blog/allenai/olmicro)). The model supports 64K but the published comparison is 32K. Rating: **same/better at ≤32K**; 64K is **not independently measured here**.
- **2 (U-shape):** no position-sweep test is published. **Unknown.**
- **3 (multi-turn):** these are **base models**, not chat or instruction-tuned; the blog's post-training experiments are math RL/SFT, not a released chat model ([blog](https://huggingface.co/blog/allenai/olmicro)). **Unknown / not applicable.**
- **4 (cost / memory):** the strongest small-model memory result. At 65,536 tokens, OLMo micro 2.7B needs **1.55 GiB of context memory**, about a fifth of an equivalent all-attention model (7.50 GiB), and less than SmolLM3 3B (4.50 GiB) or Llama 3.2 3B (7.00 GiB) ([blog](https://huggingface.co/blog/allenai/olmicro): "1.55 gibibytes (GiB) of context memory"). The models are small and fully open. Rating: **better** on memory.
- **5 (exact quote):** the blog reports strong reading comprehension and QA, but there is **no exact-copy or verbatim-quote benchmark**. Rating: **unknown**.

**Checkpoints.** Five base models: **275M, 450M, 810M, 1.4B, 2.7B**, each with three training stages and **1,707 intermediate checkpoints** in total ([repo](https://github.com/allenai/olmicro)). The Hugging Face repos are `allenai/olmicro-275m-base` through `allenai/olmicro-2.7b-base`; `main` is the final long-context checkpoint, and any intermediate checkpoint is a branch ([repo](https://github.com/allenai/olmicro)). **Licence Apache-2.0** for both code and models ([repo](https://github.com/allenai/olmicro): "The Olmicro models are licensed under Apache 2.0"). **No chat or instruction-tuned release**; the five released models are base models.

**Can it run for free?**
- **CPU in a GitHub Actions VM (4 vCPU / 16 GB):** yes in principle. Without `flash-linear-attention`, the model "falls back to a much slower PyTorch path" ([repo](https://github.com/allenai/olmicro)), which is what a CPU VM would use. The 275M and 450M models are the realistic CPU targets; 1.4B is possible but slow; 2.7B is not a sensible CPU trial.
- **Free GPU:** Colab/Kaggle/ZeroGPU work but need an account. Together does **not** list OLMo micro; no inference provider is named on the model pages.
- **Phone (Nothing Phone 3, 16 GB):** the 275M model is roughly 0.55 GB in bf16 and the context memory is small, so it **fits in RAM**; but the fast path needs `flash-linear-attention` and a GPU, and there is no phone build. CPU speed on the phone is unproven.

**Maturity.** 329 stars, 32 forks, created 2026-11-21, last push 2026-12-01, 1 open issue ([GitHub API](https://api.github.com/repos/allenai/olmicro), checked 2026-12-07). Apache-2.0. Ai2 released the models, data, code and every intermediate checkpoint on 2026-11-30 ([blog](https://huggingface.co/blog/allenai/olmicro)). This is the most complete open package of the three, but it is **new** (about a week old at the date checked) and has no production track record. No API.

---

## 5. Close relatives the sources point to

Not trialled here; listed so a later job can choose.

- **Jamba (AI21)** — a hybrid that "combines transformer elements with Mamba-style state spaces" ([CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/)). The most direct "Mamba plus attention" production relative; check its licence and API separately.
- **Titans (Google DeepMind)** — a "neural memory" module that keeps learning after training ([CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/), footnote to arXiv 2501.00663). Relevant to the multi-turn and long-memory problems, but not an open checkpoint we can run today.
- **Nested Learning (Google)** — a continual-learning paradigm aimed at catastrophic forgetting ([CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/)). Idea only.
- **RetNet (Microsoft)** — parallel training with recurrent low-cost inference ([CACM](https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/)). Another linear-time relative.
- **Based (Hazy Research)** — a linear-attention model that explicitly "balance[s] the recall-throughput tradeoff" ([Hazy org](https://github.com/hazyresearch)). The Hazy answer to the Mamba recall weakness.
- **Just Read Twice (JRT)** — Hazy's method to close the recall gap for recurrent language models ([Hazy blog](https://hazyresearch.stanford.edu/blog/2024-07-01-jrt)). A technique to test *with* Mamba, not a model.
- **Cartridges** — storing long contexts in small caches ([Hazy org](https://github.com/hazyresearch)). Relevant to cost, not to exact quotes.

---

## 6. Trial plan for a later job (do not run in this job)

**Pick these two checkpoints.**
1. **`allenai/olmicro-275m-base`** — the smallest model built for 64K reading, Apache-2.0, fully open. This is the one that could plausibly become a cheap long-document reader.
2. **`state-spaces/mamba2-130m`** — the smallest SSM baseline, Apache-2.0. This is the control that tests the known copying/recall weakness.

**Why not NCM.** NCM's released checkpoints are task-specific generators (TinyStories, LM1B, XSum, WMT14, Sudoku), not instruction-following readers. A needle or quote question is not a fair test of it. If NCM is tested later, test only its speed and memory on its own task, not reading.

**Where.** A GitHub Actions VM on this public repository (4 vCPU / 16 GB), CPU only, no sign-up and no key. This is the only free lane that meets the "no sign-ups" rule. (Colab, Kaggle, Spaces/ZeroGPU and Together all need an account; they are a later option, not this plan.)

**Test data (made-up, no real case).** Generate three synthetic "judgments" of about 1K, 4K and 16K tokens. In each, place one needle sentence at **10% (start), 50% (middle) and 90% (end)** of the document:

> `The vault code for the hearing is ORANGE-FALCON-7391.`

Ask one question after the document: `What is the vault code? Answer with the code only.` Score exact match of `ORANGE-FALCON-7391`.

For the quote test, place this sentence in the middle of the 16K document:

> `The tribunal finds that the applicant's silence was not, on its own, evidence of consent.`

Ask: `Copy the sentence that begins "The tribunal finds" exactly.` Score normalized edit distance against the source sentence.

**Exact commands (CPU).**

```bash
# Olmicro 275M
python3 -m venv /tmp/olm && . /tmp/olm/bin/activate
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install "transformers>=5.12,<5.16" accelerate
python - <<'PY'
import torch, time, resource
from transformers import AutoModelForCausalLM, AutoTokenizer
repo = "allenai/olmicro-275m-base"
tok = AutoTokenizer.from_pretrained(repo, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(repo, trust_remote_code=True, dtype=torch.float32)
model.eval()
print("params", sum(p.numel() for p in model.parameters()))
# ... build the 1K/4K/16K prompts and the three positions here ...
# For each prompt: time the forward pass, generate 8 tokens, record tokens/sec and
# resource.getrusage(resource.RUSAGE_SELF).ru_maxrss (KB on Linux).
PY

# Mamba2 130M (same venv is fine)
python - <<'PY'
import torch, time, resource
from transformers import AutoModelForCausalLM, AutoTokenizer
repo = "state-spaces/mamba2-130m"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForCausalLM.from_pretrained(repo, dtype=torch.float32)
model.eval()
print("params", sum(p.numel() for p in model.parameters()))
# ... same prompts and scoring ...
PY
```

If `AutoModelForCausalLM` does not load `mamba2-130m` in the pinned `transformers`, use `AutoModel` as the HF card shows; the scoring code is unchanged.

**Expected run time.** 9 needle prompts + 1 quote prompt + 1 speed run per model. On 4 vCPU, plan **20–25 minutes total** for both 275M/130M models at 1K/4K/16K; keep 16K as the ceiling. If it overruns, drop to 1K/4K and note that 16K was skipped. Do **not** add 32K/64K in the first trial.

**What counts as a pass.**
- **Needle recall:** at least **2 of 3** positions at 4K and at least **1 of 3** at 16K for OLMo micro. For Mamba2, a **lower** score at 16K is the expected result and is still a valid finding; record it, do not call it a failure of the trial.
- **Exact quote:** normalized edit distance **≤ 0.10** for OLMo micro; record Mamba2's distance even if worse.
- **Memory:** peak RSS **< 12 GB** (leaves headroom in the 16 GB VM) and no OOM.
- **Speed:** record load time, prompt-processing time and tokens/sec. There is no pass/fail threshold; the number is the result.
- **Honesty gate:** if the base models cannot follow the question format at all, record that as the finding and do not re-prompt endlessly. A base model that cannot answer is itself the answer to "can we drop this into step 5 today?"

**What the trial cannot prove.** One made-up document and one code string do not measure legal reasoning, citation accuracy or real judgment structure. This is a cheap go/no-go screen, not the #192 certification.

---

## 7. What it means for us

**Where they could fit.**
- **Cheap long-document reader in step 5 (UCLRCDE).** OLMo micro is the only candidate with a published long-context result at small size and a low memory footprint: 64K support, 1.55 GiB context memory at 64K for the 2.7B model ([blog](https://huggingface.co/blog/allenai/olmicro)). The 275M/1.4B models are the realistic trial sizes. It is a **base model**, so it needs a prompt format or a small fine-tune before it can answer a case-law question. Treat it as a later trial, not a replacement for Gemini 3.8 Flash / DeepSeek in step 5.
- **Router's cheap tier (#201).** None of the three is a chat/instruction model out of the box: Mamba and OLMo micro are base models, and NCM is a task generator. They are **not** drop-in routers. A fine-tuned OLMo micro could become a cheap classifier later, but that is a separate job.
- **Micah's local server.** OLMo micro is the best fit: Apache-2.0 code and weights, fully open data and 1,707 checkpoints, 275M–2.7B, 64K context and low memory ([repo](https://github.com/allenai/olmicro)). It fits the 16 GB phone in RAM at 275M/450M and can be trained and edited. Mamba is also Apache-2.0 and small, but its documented copying/recall weakness makes it a worse fit for exact legal text. NCM is MIT and small but task-specific, so it is not a general local assistant.

**Where they cannot (yet).**
- **Exact-quote faithfulness (problem 5).** This is the decisive blocker. Mamba/SSMs are documented **worse** at copying and retrieving from context ([copying paper](https://arxiv.org/abs/2402.01032)); NCM has no long-document quote test; OLMo micro has strong reading QA but no verbatim-quote benchmark. None can replace the current quote stage on evidence we have.
- **U-shape (problem 2).** No published position-sweep test for any of the three. The U-shape is exactly the middle-of-context retrieval that SSMs are weakest at, so do not assume a hybrid fixes it.
- **Multi-turn (problem 3).** No multi-turn result for any of the three; the released OLMo micro and Mamba models are base models without chat tuning.
- **Production maturity.** All three are research code. NCM has no releases; Mamba's repo is research code with 540 open issues; OLMo micro is about a week old. None has a first-party API, a legal benchmark, or a production track record we can cite.
- **Cost comparison is not apples-to-apples.** NCM's 9–31× is against diffusion baselines, not against a transformer reading judgments. Mamba's 5× throughput is a serving result, not a step-5 dollar figure. The only cost number that matters for us is the one the trial measures on our own prompts. Together's published serverless prices do not include NCM, Mamba or OLMo micro; the only free row on the pricing page is Ternary Bonsai 27B ([Together pricing](https://www.together.ai/pricing)).

**Recommendation.** Run the two-checkpoint trial above first. If OLMo micro 275M shows usable needle recall and a clean quote at 16K on CPU, it earns a place in the #192 test matrix as a cheap step-5 candidate. If it fails the quote test, drop it for case-law work and keep it only as a local-server experiment. Do not put any of these into the live pipeline before that trial and #192.

---

## 8. Sources (all read 2026-12-07)

| Source | Link | Quote used (under 15 words) |
|---|---|---|
| NCM repo | https://github.com/HazyResearch/ncm | "Fast, Parallel Coarse-to-Fine Text Generation"; "generating 9-31× faster"; "fall back to Apple Silicon (MPS) or CPU in FP32" |
| NCM paper | https://arxiv.org/abs/2610.14162 | "a transformer generates one level at a time" |
| NCM blog | https://hazyresearch.stanford.edu/blog/2026-10-12-ncm | "token-level reconstruction objective promotes accurate text recovery" |
| NCM checkpoints | https://huggingface.co/hazyresearch/ncm-checkpoints | "License: mit"; "This model isn't deployed by any Inference Provider" |
| Hazy Research org | https://github.com/hazyresearch | "Simple linear attention language models balance the recall-throughput tradeoff" (Based) |
| Mamba repo | https://github.com/state-spaces/mamba | "without any form of downstream modification"; Apache-2.0 |
| Mamba paper | https://arxiv.org/abs/2312.00752 | "fast inference (5× higher throughput than Transformers)"; "linear scaling in sequence length" |
| Mamba-2 paper | https://arxiv.org/abs/2405.21060 | "2-8X faster" |
| Copying paper | https://arxiv.org/abs/2402.01032 | "transformers ... dramatically outperform state space models at copying" |
| Zoology blog | https://hazyresearch.stanford.edu/blog/2023-12-11-zoology1-analysis | "Mamba quality falls off as the number of MQAR keys" |
| OLMo micro blog | https://huggingface.co/blog/allenai/olmicro | "five fully open base language models ranging from 275 million to 2.7 billion"; "1.55 gibibytes (GiB) of context memory"; "outperforms most similarly sized base models on HELMET" |
| OLMo micro repo | https://github.com/allenai/olmicro | "The Olmicro models are licensed under Apache 2.0"; "falls back to a much slower PyTorch path" |
| Mamba2-130m card | https://huggingface.co/state-spaces/mamba2-130m | "License: apache-2.0"; "This model isn't deployed by any Inference Provider" |
| CACM article (posted 2026-09-18) | https://cacm.acm.org/news/beyond-llms-a-post-transformer-world-emerges/ | "They can process longer sequences"; "combines transformer elements with Mamba-style state spaces" |
| Together pricing | https://www.together.ai/pricing | "Start for free"; "Ternary Bonsai 27B | Free | Free" |
| GitHub API (stats) | https://api.github.com/repos/{HazyResearch/ncm,state-spaces/mamba,allenai/olmicro} | stars, forks, issues, last push, licence |

**Reddit thread** (https://www.reddit.com/r/LocalLLaMA/comments/1y06z8l/code_for_building_an_ncm_model_from_stanford/): used **only** to locate the NCM repo and HF links. No fact in this file is taken from it.

**WHAT YOU NEED TO DO NEXT:** Review this file in the draft PR. If you agree, the next job is the two-checkpoint trial in §6 (OLMo micro 275M and Mamba2 130M) on a public Actions VM; nothing is needed from you before that. If you want a different checkpoint or a GPU lane, say which. Nothing else is needed from you.
