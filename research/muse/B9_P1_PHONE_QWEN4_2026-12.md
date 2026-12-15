# B9 P1 — Qwen4 on Micah's Nothing Phone (3): what actually fits

Date: 2026-12-12. Scope: part 3 only — the phone night-time assistant for Micah
himself (coding + web scraper overnight). This is **not** the builder-bot
control panel (part 1, Copilot tiers / routing spec only) and **not** the
kids' offline laptop brain (part 2). The phone may not run the same way as
the laptop, and on the evidence below, it cannot run the same model either.

## Plain answer first

**Qwen4 exists, but no Qwen4 build fits this phone — not at half its
limits, and not at its full limits either.** The only open-weight Qwen4
model released so far is far too big for 12/16 GB of phone RAM. Anything
that does fit is **not Qwen4**, and is labelled that way below. No cheaper
or different model has been silently substituted.

## 1. Does "Qwen4" actually exist? Yes — verified firsthand

- The official Hugging Face repo `Qwen/Qwen4-35B-A3B` exists and contains
  real weights: 35B parameters with 3B activated per token, **plus** a 20B
  n-gram embedding table and a 2B multi-token-prediction head, native
  context 1,048,576 tokens, vision encoder included, updated 2026-12-07.
  It says the architecture is supported by llama.cpp, Ollama, Unsloth,
  mlx-vlm and LiteRT-LM.
  [huggingface.co/Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B?inference_api=true&inference_provider=primeintellect)
  (accessed 2026-12-12)
- The official GitHub repo `QwenLM/Qwen4` also exists — issue #15 there is
  a detailed benchmark/bug report against Qwen4-35B-A3B dated 2026-12-04.
  [github.com/QwenLM/Qwen4/issues/15](https://github.com/QwenLM/Qwen4/issues/15)
  (accessed 2026-12-12)
- Qwen4-Max is the flagship named on the model card, served via API/chat;
  no open weights for it were found. No small Qwen4 (no 4B/8B-class phone
  size) was found in the official places checked. If Qwen later ships a
  small Qwen4, this file's verdict should be re-run — that is the clean
  solution to the blocker, not a workaround model pretending to be Qwen4.
- NOT CHECKED: qwenlm.github.io — no Qwen4 page surfaced in search;
  existence was settled instead from the two official sources above.

## 2. The phone, verified firsthand

Nothing Phone (3): Snapdragon 8s Gen 4 (SM8735, 4 nm), CPU 1×3.21 GHz
Cortex-X4 + 3×3.0 + 2×2.8 + 2×2.0 GHz Cortex-A720, **Adreno 825 GPU**,
**12 GB RAM / 256 GB storage or 16 GB RAM / 512 GB storage**, battery
5,150 mAh (global) / 5,500 mAh (India), 65 W wired charging, Android 15.
[GSMArena-type spec page — gsm-arena.com](https://gsm-arena.com/mobiles/5282/nothing-phone-3)
(accessed 2026-12-12; used because nothing.tech's own spec page did not
surface in search — NOT CHECKED: nothing.tech official specs)

Chip maker confirms the AI parts: Hexagon NPU (scalar/vector/tensor
accelerators, INT4/INT8), Adreno GPU with OpenCL 2.0 FP and Vulkan 1.3,
LPDDR5x memory. Qualcomm publishes **no TOPS number** in this brief, so
none is quoted here.
[qualcomm.com Snapdragon 8s Gen 4 product brief (PDF)](https://www.qualcomm.com/content/dam/qcomm-martech/dm-assets/documents/Product-Brief-Snapdragon-8s-Gen-4.pdf)
(accessed 2026-12-12)

**Half-limits budget used in this file:** about 6 GB RAM (12 GB model) or
8 GB (16 GB model) for model + context cache + runtime, about 4 CPU
threads, screen off, plugged in. Android and other apps keep the rest.

## 3. Why Qwen4-35B-A3B does not fit — the arithmetic

"3B active" sounds phone-sized. It is not: **all** 35B of experts plus the
20B n-gram table must be stored and reachable; only the compute per token
is small. Real GGUF file sizes (both shards summed, exact sizes from the
repo): smallest I-quant IQ2_XS **25.68 GB**, UD-IQ2_M 26.61 GB, Q2_K
28.14 GB, Q4_K_M **36.60 GB**, BF16 112.81 GB. The n-gram table is its own
shard (11.52 GB at IQ4_NL in Unsloth-style builds) and can be memory-mapped
from storage, but the main shard alone at Q4_K_M is about 23.7 GB, and even
a 1-bit-class main shard found in search was about 9.75 GB before the
table, context cache, and runtime.
[huggingface.co/SolsticeAI/Qwen4-35B-A3B-GGUF](https://huggingface.co/SolsticeAI/Qwen4-35B-A3B-GGUF)
(accessed 2026-12-12)

Against a 6–8 GB half-limit budget (12–16 GB total), every Qwen4 quant is
roughly **3–6× too big**. Streaming experts/table from flash (mmap/lazy
load) is the only theoretical path, and on a phone that means constant
flash reads per token: expect crawling speed, heat, and Android killing
the process under memory pressure. No firsthand phone run of Qwen4 was
found, so no Qwen4 tokens/sec figure is claimed — inventing one would be
exactly the failure this item exists to prevent.
NOT CHECKED: Qwen4 on any phone (no source found); Qwen4 heat/battery on
this phone (cannot be measured for a model that does not fit).

**Blocker solutions, in order:** (1) wait for / watch for a small official
Qwen4 and re-check; (2) run Qwen4-35B-A3B where it fits (laptop/desktop,
part 2's territory if that machine has the RAM — not checked here) and let
the phone call it over home Wi-Fi overnight, which keeps "Qwen4" true but
makes the phone a remote control, not the brain; (3) use a fitting
non-Qwen4 model on the phone, labelled as such (section 5). Option 2 is
the only one that is both Qwen4 and usable at night soon.

## 4. Runtimes compared (for whatever model does fit)

| Runtime | Route | GPU/NPU on this phone | Verdict |
|---|---|---|---|
| llama.cpp | Termux package, or own app via JNI | CPU first; OpenCL Adreno backend exists but its verified list found in search named Adreno 750/830, **not 825** — NOT CHECKED for 825 | **Win** — only runtime with day-one Qwen4 architecture support named on the official card, GGUF quants ready, scriptable for overnight work |
| MLC LLM | Own Android app (Kotlin SDK, MLC Chat) | Adreno via OpenCL/Vulkan, compiled per model | Toolbox — good GPU path for supported small models, but each model needs compiling/packaging; no Qwen4 support found |
| ExecuTorch | Own Android app | Hexagon NPU / Adreno via Qualcomm QNN delegate | Toolbox — real NPU route, but heavy build chain (QNN SDK, NDK, AOT compile) and whether SM8735 is in its supported-chip list is NOT CHECKED |
| LiteRT-LM / others | App | Varies | Toolbox — named as Qwen4-supporting on the official card, but no phone-size Qwen4 exists for it to run; not checked further |

Sources: llama.cpp support claim from the official model card above.
MLC LLM: Android Kotlin SDK, 4-bit models on phones, model families listed
include Qwen2 (2024 post; newer coverage NOT CHECKED).
[blog.mlc.ai](https://blog.mlc.ai/2024/06/07/universal-LLM-deployment-engine-with-ML-compilation.html)
(accessed 2026-12-12)
ExecuTorch: QNN backend delegates to Hexagon and Adreno; needs Qualcomm
QNN SDK (free download, licence terms NOT CHECKED — flag, not a rejection)
and Android NDK; verified examples are older chips (SM8450/SM8550).
[docs.pytorch.org ExecuTorch Qualcomm backend](https://docs.pytorch.org/executorch/stable/_sources/backends-qualcomm.md.txt)
(accessed 2026-12-12)

**Termux vs app:** Termux wins for Micah's overnight use — scriptable,
schedulable (see P2), no app to build, llama.cpp installs as a package.
An app (MLC/ExecuTorch) wins only if GPU/NPU speed turns out to matter
more than scriptability, at the cost of building and maintaining an APK.
Plain chatbots (ChatGPT/DeepSeek/Claude/Muse apps) beat every local
option on raw quality and speed while credits/connectivity last; the
phone model's win is offline, private, free-per-token, and still working
when cloud credits run out. That is a toolbox win, not a quality win.

## 5. What would fit — clearly NOT Qwen4

For scale only, so the gap is concrete: Qwen3-4B (not Qwen4) Q4_K_M GGUF
is **2.50 GB**, Q5_K_M 2.89 GB, Q6_K 3.31 GB, Q8_0 4.28 GB — all inside
the half-limit budget with room for an 8k context cache.
[huggingface.co/bartowski/Qwen_Qwen3-4B-GGUF](https://huggingface.co/bartowski/Qwen_Qwen3-4B-GGUF)
(accessed 2026-12-12)
A measured phone run of that class (Galaxy S25 Ultra, 12 GB, Termux +
llama.cpp, Qwen3-4B-Instruct-2507 Q4_K_M, 2026-09-19) got **15.6 tok/s**
with 4 threads when Termux was on screen, collapsing to 0.25–0.7 tok/s
when Android pushed it to throttled background cores — the single most
important speed lesson for overnight design (see P2). That phone's chip is
stronger than the 8s Gen 4, so treat 15 tok/s as a ceiling reference, not
a promise for the Nothing Phone (3); a planning figure of roughly
8–13 tok/s for a 4B Q4 model at half limits is an **estimate**, labelled
as such, until measured on Micah's actual handset.
[cntlaser.com Termux Pocket LLM](https://www.cntlaser.com/guides/termux-pocket-llm/)
(accessed 2026-12-12; outside the preferred source list — a measured
field guide, used for the speed trap, noted here)

Quantisation guidance at half limits: Q4_K_M is the sweet spot (file
2.5 GB for 4B class); Q5/Q6 if the 16 GB model and short context; below
Q4 quality drops faster than size. Context 4k–8k overnight; long context
eats the RAM budget via cache, not weights.

Heat/battery at half limits: no firsthand Nothing Phone (3) LLM thermal
measurement found — NOT CHECKED. Planning rules instead: plugged in
always (P2), 4 threads not 8, screen off, case off / hard surface if it
runs warm, stop conditions on battery temperature via Termux:API (P2),
and chunk work so a thermal throttle slows a chunk, not the night.
Sustained all-night full-tilt inference on any phone will throttle; half
limits is the right instinct and should be enforced in settings, not hope.

## 6. Verdicts vs plain chatbots (ChatGPT / DeepSeek / Claude / Muse)

- **Qwen4-35B-A3B on this phone: loser** (does not fit at all).
  Confidence: high — file sizes vs RAM is arithmetic, checked firsthand.
- **Qwen4 via laptop over Wi-Fi, phone as controller: toolbox.**
  Confidence: medium — depends on part 2's machine, not checked here.
- **Fitting non-Qwen4 4B-class model in Termux + llama.cpp: toolbox**
  (offline/private/free overnight worker; weaker than cloud chatbots).
  Confidence: medium-high on fit, medium on speed until measured on-device.
- **MLC LLM / ExecuTorch app route: toolbox** for later if GPU/NPU speed
  is needed. Confidence: medium; SM8735/Adreno 825 support NOT CHECKED.

Licence/price flags: Qwen4-35B-A3B weights are Apache 2.0 per the model
card ecosystem (free, including commercial); Qwen4-Max API is paid —
flagged, not used. llama.cpp/MLC/ExecuTorch are free/open; Qualcomm QNN
SDK is a free download under Qualcomm terms (NOT CHECKED in detail).
Nothing here was dropped for price.

## NOT CHECKED list (P1)

- nothing.tech official Phone (3) specs (spec page did not surface;
  GSMArena-type page used and noted).
- qwenlm.github.io Qwen4 page (existence settled via HF + GitHub instead).
- Any small official Qwen4 size; Qwen4-Max open weights (none found).
- llama.cpp OpenCL on Adreno 825 specifically; ExecuTorch QNN on SM8735.
- Qwen4 tokens/sec, heat, battery on any phone (no source; model too big).
- Micah's exact variant (12 GB or 16 GB) — budget given for both.
