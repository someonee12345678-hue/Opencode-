# PHONE LOCAL CODER 2026-12 — Qwen4-35B-A3B vs the best small Qwen on a Nothing Phone (3), fastest runtime, overnight coding

FOR: Micah · FROM: OpenCode (research) · DATE checked: **2026-12-10**. Every figure below is quoted from the source named beside it, or is labelled **estimate** and shown with the arithmetic. **Nothing was run and no weights were downloaded in this job.** No account, paid key, secret or real case text was used. Quotes are copied from the source and each is under 15 words.

**Scope.** The question is whether **Qwen4** can run on the Nothing Phone (3) to do coding overnight, and if not, which Qwen can, on which runtime, at what speed, and with which install path. The device floor is fixed: **Snapdragon 8s Gen 4 (SM8735), Adreno 825 GPU, 16 GB LPDDR5X, 512 GB UFS 4.0** ([GSMArena](https://www.gsmarena.com/nothing_phone_(3)_5g-13969.php); [Notebookcheck](https://www.notebookcheck.net/Nothing-Phone-3-smartphone-review-Top-class-hardware-combined-with-unrivaled-design-and-secondary-display.1096614.0.html)). The only on-phone number we own is **Qwen3-4B at 2.6 tok/s** (CPU, llama.cpp in Termux, issue #314).

**Two honesty notes.**
1. Vendor numbers in this report are for the **Snapdragon 8 Elite / 8 Elite Gen 5**, not the 8s Gen 4. They are not this phone's measured speed. The 8s Gen 4 sits below the 8 Elite, so treat vendor NPU figures as a ceiling, not a promise.
2. The issue says Qwen4-35B-A3B has "about 3.8B active". The model card says "35B with 3B activated" ([HF card](https://huggingface.co/Qwen/Qwen4-35B-A3B)). Both are below 4B active; the difference does not change the phone verdict, so this report uses the card's "3B activated" and notes the issue's figure.

---

## 0. The one-line answer

**Qwen4-35B-A3B does not belong on this phone.** Its smallest usable files are **21–24 GB** before context, because the Mixture-of-Experts saves compute, not resident memory; a 1-bit build might load in 16 GB but would be a slow, low-quality experiment, not an overnight coder. **The realistic phone coder is Qwen3.5-4B (fast) or Qwen3.5-9B (better quality)**, served by **llama.cpp CPU in Termux** with **`-t 4`**, at roughly **7–12 tok/s** for the 4B and **4–8 tok/s** for the 9B on this chip class. That already beats the 2.6 tok/s baseline; the biggest single win is using four big cores, not eight threads.

---

## 1. Which Qwen4 can run locally?

### 1.1 What Qwen4 ships as

| Model | Status | Size / active | Context | Licence | Notes |
|---|---|---|---|---|---|
| **Qwen4-35B-A3B** | Shipped **2026-12-04**, open weights | **35B total / 3B activated**, plus **20B n-gram** and **2B MTP** | **1,048,576** native | **Apache-2.0** | The first open Qwen4. Hybrid Gated DeltaNet + sparse attention; 256 experts, 8 routed + 1 shared per token; vision encoder. |
| **Qwen4-Max** | API-only | 2.4T total / 71B active | 1M | Proprietary | No weights. |
| Qwen4-Flash / Plus / 27B | Announced, not shipped | — | — | — | No open weights found. |
| **Qwen4-Coder** | **Does not exist** | — | — | — | The coding line is Qwen-Coder / Qwen3.5, not Qwen4-Coder. |

Sources: [Qwen4-35B-A3B HF card](https://huggingface.co/Qwen/Qwen4-35B-A3B) — "35B with 3B activated", "Context Length: 1,048,576 natively"; [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4), updated 2026-12-04; [prior repo research](research/tools/QWEN_DEEPSEEK_2026-12.md), checked 2026-12-09.

**There is no smaller open Qwen4 today.** The open release is only the 35B-A3B tier. The realistic phone targets are therefore **Qwen3.5-4B** and **Qwen3.5-9B** (both Apache-2.0, 262,144-token native context, hybrid Gated DeltaNet + gated attention) ([Qwen3.5-4B card](https://huggingface.co/Qwen/Qwen3.5-4B)).

### 1.2 The smallest usable Qwen4 files, and why size ≠ active parameters

GGUF builds exist from Unsloth and bartowski. Unsloth splits the model into two shards: weights plus an **engram / n-gram table** that is meant to live on SSD ([Unsloth guide](https://unsloth.ai/docs/models/qwen4) — "Engram offloads to SSD"). The smallest shards:

| Quant | Repository | Total size | Resident part (approx) | Engram part |
|---|---|---|---|---|
| **UD-IQ1_S** | `unsloth/Qwen4-35B-A3B-GGUF` | **21.27 GB** | ~9.8 GB | 11.5 GB |
| UD-IQ1_M | same | 22.35 GB | ~10.9 GB | 11.5 GB |
| UD-IQ2_XXS | same | 23.40 GB | ~11.9 GB | 11.5 GB |
| UD-IQ2_M | same | 26.61 GB | ~15.1 GB | 11.5 GB |
| UD-Q4_K_M | same | 35.18 GB | ~23.7 GB | 11.5 GB |
| **IQ4_XS** | `bartowski/Qwen4-35B-A3B-GGUF` | **32.23 GB** | — | — |
| Q4_K_M | bartowski | 37.31 GB | — | — |

Sources: [Unsloth GGUF repo](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF); [bartowski GGUF repo](https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF); shard split from [learnwebcraft](https://learnwebcraft.com/blog/qwen-4-35b-a3b-local-hardware-guide), 2026-12-07.

**Unsloth's own RAM table** (assuming the engram is on SSD) says: 1-bit **10–11 GB**, 2-bit **12–16 GB**, 3-bit **17–19 GB**, 4-bit **21–25 GB** ([Unsloth guide](https://unsloth.ai/docs/models/qwen4)). So on a 16 GB phone:

- **1-bit (UD-IQ1_S) is the only build with a chance.** Resident weights ≈ 9.8 GB and the engram on flash. But Android and other apps take several GB of the 16 GB, the file is split, and 1-bit quality is poor. This is a science experiment, not a coder.
- **2-bit is at or above the edge.** 12–16 GB resident, plus context and Android, will usually OOM or thrash.
- **3-bit and up do not fit.** They need 17 GB or more before the OS.

**Does mmap + active experts rescue it?** No, not for speed. `mmap` lets the OS page weights from UFS on demand, and the MoE only *computes* with the active experts. But every token routes to different experts, so the phone reads scattered expert pages from flash on every step. The active-parameter count (3B) is a **compute** saving, not a **memory** saving: every expert weight still has to be stored, and the expert table is the bulk of the file. On a phone SSD this is a latency problem the phone cannot hide.

**Expected speed (estimate, not measured):** with no published phone result for Qwen4-35B-A3B, and a file 4–8× larger than the 4B model that already runs at single-digit tok/s, the honest estimate is **well under 1–2 tok/s**, dropping further as flash pages thrash. Confidence: **low**. There is **no published on-device Qwen4-35B-A3B tok/s on any phone** (`NOT FOUND`).

**Verdict:** Qwen4-35B-A3B is a desktop/mini-PC model (24–32 GB class). On a 16 GB phone it is not viable for overnight coding.

### 1.3 The realistic Qwen phone coders

| Model | File (Unsloth Q4_K_M) | Size | Parameters | Context | Licence | Coding evidence |
|---|---|---|---|---|---|---|
| **Qwen3.5-4B** | `Qwen3.5-4B-Q4_K_M.gguf` | **2.74 GB** | 4B dense hybrid | 262,144 | Apache-2.0 | LiveCodeBench v6 **55.8**; MMLU-Pro 79.1; BFCL-V4 50.3 |
| **Qwen3.5-9B** | `Qwen3.5-9B-Q4_K_M.gguf` | **5.68 GB** | 9B dense hybrid | 262,144 | Apache-2.0 | LiveCodeBench v6 **65.6**; MMLU-Pro 82.5; BFCL-V4 66.1 |
| Qwen3.5-2B | `Qwen3.5-2B-Q4_K_M.gguf` | ~1.2 GB | 2B dense hybrid | 262,144 | Apache-2.0 | fastest; weakest coder |

Sources: [Unsloth Qwen3.5-4B GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF); [Unsloth Qwen3.5-9B GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF); benchmark table from the [Qwen3.5-4B card](https://huggingface.co/Qwen/Qwen3.5-4B) (same table lists the 9B column). Sizes are from the Hugging Face file listings, checked 2026-12-10.

**Why these fit where Qwen4 does not:** they are dense 4B/9B models, so the file size and the compute size are the same. A 2.74 GB or 5.68 GB mmap on a 16 GB phone leaves ample room for the OS and a 4K context. Qwen3.5 also keeps the KV cache small — only one layer in four uses attention that grows with context — which is why the 4K step is cheap on this class ([Qwen3.5-4B card](https://huggingface.co/Qwen/Qwen3.5-4B)).

**Which to pick:** **Qwen3.5-9B** if you want the best coding quality that still fits; **Qwen3.5-4B** if you want the faster loop and more overnight iterations. Start with 4B, measure, then try 9B on the same script.

### 1.4 The device floor and the 2.6 tok/s baseline

- Chipset: **Qualcomm SM8735 Snapdragon 8s Gen 4 (4 nm)**; CPU 1×3.21 GHz Cortex-X4 + 3×3.0 GHz A720 + 2×2.8 GHz A720 + 2×2.0 GHz A720; GPU **Adreno 825** ([GSMArena](https://www.gsmarena.com/nothing_phone_(3)_5g-13969.php)).
- Memory/storage: **16 GB LPDDR5X / 512 GB UFS 4.0** on the top SKU ([GSMArena](https://www.gsmarena.com/nothing_phone_(3)_5g-13969.php); [Notebookcheck](https://www.notebookcheck.net/Nothing-Phone-3-smartphone-review-Top-class-hardware-combined-with-unrivaled-design-and-secondary-display.1096614.0.html)).
- Thermals: the review calls out **"strong heating under load"** as a con ([Notebookcheck](https://www.notebookcheck.net/Nothing-Phone-3-smartphone-review-Top-class-hardware-combined-with-unrivaled-design-and-secondary-display.1096614.0.html)). Plan for sustained throttling.
- Baseline: **Qwen3-4B at 2.6 tok/s** (issue #314, CPU llama.cpp in Termux).

**The 2.6 tok/s is beatable by configuration alone.** A measured log on a POCO F7 with the **same Snapdragon 8s Gen 4** reports Qwen3-4B Q4_K_M at **5.7 tok/s with 8 threads** and **10.9 tok/s with 4 threads** — a **92 % decode improvement** just by not scheduling work on the four efficiency cores ([Medium: 8s Gen 4 as a 32K LLM server](https://medium.com/@v.fiedietsov/a-snapdragon-8s-gen-4-phone-as-a-32k-context-llm-server-complete-benchmark-log-3de10cf23fe0), 2026-10-14). The same log warns that the Vulkan package can silently fall back to **llvmpipe**, so a "GPU" number may really be CPU. Recommendation: **`-t 4`**, and verify the backend, not just the label.

---

## 2. Fastest runtime on this chip

### 2.1 Runtime comparison

| Runtime | Backend on this phone | Runs in Termux (headless)? | Published throughput (device) | Verdict for this phone |
|---|---|---|---|---|
| **llama.cpp CPU** | CPU (NEON/i8mm/KleidiAI) | **Yes**, `pkg install llama-cpp` | 4B Q4_K_M: **5.7 → 10.9 tok/s** (8→4 threads) on a same-chip POCO F7; 3B Q4_0 Hexagon example; Qwen3.5-4B **16.0 tok/s** on 8 Elite | **Best headless default.** Use `-t 4`. |
| **llama.cpp OpenCL** | Adreno GPU | **Yes, custom build** (vendor OpenCL driver) | Qwen2.5-Coder-1.5B Q4_0: **44.8 tg/s** on Adreno 830; 7B Q4_K_M: **6.6 tg/s**; 1.7B Q8_0: 20.2 vs 13.1 CPU on Adreno 740 | Real prefill win; decode not always. **Adreno 825 is not in the verified list.** |
| **llama.cpp Hexagon** | Hexagon NPU (HTP) | **No on-device build**; cross-compile + `adb push` | Llama-3.2-1B Q4_0: **51.5 tg/s**; 3B runs in one NPU session; 20B via multi-session | Fast in principle, but needs a host toolchain, ADB, and an HTP build for this chip. |
| **MNN (MNN Chat)** | CPU; OpenCL; Hexagon (3.6.1) | **No** — Android app; app serves an API | Claims **8.6× prefill / 2.3× decode** vs llama.cpp on Android; Qwen3.5-4B MNN **19.0 tok/s** on 8 Elite Gen 5 | Fastest CPU engine, but it is an **app**, not a Termux daemon. |
| **Qualcomm GenieX / QNN** | Hexagon NPU (QAIRT), GPU, CPU | **No documented Termux CLI**; Android = Kotlin/Java SDK | Qwen3-1.7B **27.9 tok/s** on SM8850; Qwen3-8B **22.1 tok/s** on X2 Elite at 512; issue cites Qwen3-1.7B 36–48, Qwen3.5-2B ~38 on 8 Elite | Peak NPU speed, but **no AI Hub bundle for SM8735** and Android is app-first. |
| **LiteRT-LM** | GPU/NPU via LiteRT | **No** — Android Kotlin/JVM, `.litertlm` | Qwen3.5-4B NPU/GPU numbers are low in independent tests | Google app runtime; not a Termux server. |
| **MLC LLM** | OpenCL GPU (compiled) | **No** — Android app, compile-per-target | Qwen2.5-1.5B GPU ~29.9 tok/s (8 Elite class) | GPU path; support uneven; not headless. |
| **Nexa SDK** | — | — | — | **Renamed to GenieX** ([Qualcomm](https://www.qualcomm.com/developer/blog/2026/06/geniex-developer-preview): "formerly NexaSDK"). |

Sources: [llama.cpp OPENCL.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/OPENCL.md) (verified Adreno 750/810/830/840); [llama.cpp Snapdragon README](https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/snapdragon/README.md) (CPU, Adreno OpenCL, Hexagon HTP; `adb push`); [llama-adreno measured report](https://github.com/paragon83114/llama-adreno) and [discussion #23736](https://github.com/ggml-org/llama.cpp/discussions/23736); [MNN Chat README](https://github.com/alibaba/MNN/blob/master/apps/Android/MnnLlmChat/README.md); [MNN 3.6.2](https://github.com/alibaba/MNN/releases); [GenieX README](https://github.com/qualcomm/GenieX); [AI Hub Qwen3-1.7B](https://aihub.qualcomm.com/models/qwen3_1_7b) and [Qwen3-8B](https://aihub.qualcomm.com/models/qwen3_8b); [LiteRT-LM Android](https://developers.google.com/edge/litert-lm/android); [MLC Android](https://llm.mlc.ai/docs/deploy/android); [TheStage benchmark](https://app.thestage.ai/blog/Android-SDK:-the-fastest-LLM-runtime-for-Snapdragon?id=24), 2026-11-04.

### 2.2 The two important hardware gaps

1. **Adreno 825 is not in llama.cpp's verified list.** The OpenCL docs list Adreno **750, 810, 830, 840**; the 8s Gen 4's **825** is absent ([OPENCL.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/backend/OPENCL.md)). It may still work through OpenCL 3.0, but it is unverified, and the same class of phone already shows the **llvmpipe trap** — a silent CPU fallback that looks like a GPU result ([llama-adreno](https://github.com/paragon83114/llama-adreno); [Medium log](https://medium.com/@v.fiedietsov/a-snapdragon-8s-gen-4-phone-as-a-32k-context-llm-server-complete-benchmark-log-3de10cf23fe0)).
2. **Qualcomm AI Hub does not list the SM8735.** Qwen3-1.7B is supported on **8 Elite for Galaxy, 8 Elite Gen 5 for Galaxy, X Elite, X Plus, X2 Elite** — not the 8s Gen 4 ([AI Hub](https://aihub.qualcomm.com/models/qwen3_1_7b)). The issue's 36–48 tok/s is an **8 Elite** figure, not this phone's. So the NPU lane has **no precompiled bundle** for this exact chip today.

### 2.3 Expected speed at 512 and 4K context (this phone)

These are **estimates**, scaled from measured same-class data; the only measured phone number we have is 2.6 tok/s.

| Option | 512 ctx (decode) | 4K ctx (decode) | 4K prefill | Confidence |
|---|---|---|---|---|
| Qwen3.5-4B, llama.cpp CPU, `-t 4` | **~9–12 tok/s** | **~7–10 tok/s** | ~15–40 s for 4K | Medium (same-chip 10.9 tok/s 4B anchor) |
| Qwen3.5-9B, llama.cpp CPU, `-t 4` | **~5–8 tok/s** | **~4–6 tok/s** | ~30–70 s for 4K | Medium-low |
| Qwen3.5-2B, llama.cpp CPU, `-t 4` | ~20–28 tok/s | ~15–22 tok/s | ~8–20 s for 4K | Low-medium |
| Qwen3.5-4B, llama.cpp OpenCL (Adreno 825) | unverified; decode ≈ CPU or 1.2–1.5× | same | **much faster prefill** (GPU) | Low (825 unverified) |
| Qwen3.5-4B, MNN app | ~10–12 tok/s | ~8–10 tok/s | fast | Low-medium (app, not Termux) |
| Qwen3.5-2B, GenieX/QNN NPU | 38 tok/s is **8 Elite**, not 8s Gen 4; **N/A** here | — | — | Low (no bundle) |
| Qwen4-35B-A3B, 1-bit, llama.cpp | **<1–2 tok/s** (flash-bound) | lower | minutes | Low |

Anchors: TheStage lists Qwen3.5-4B **16.0 tok/s** and 9B **9.6 tok/s** with llama.cpp on a Snapdragon 8 Elite (v79), and **17.6 / 10.4** on 8 Elite Gen 5 (v81) ([TheStage](https://app.thestage.ai/blog/Android-SDK:-the-fastest-LLM-runtime-for-Snapdragon?id=24)). The 8s Gen 4 is a step below those chips, so the table scales them down. The same-chip POCO F7 log gives **10.9 tok/s** for a 4B at 4 threads, which is the strongest single anchor for the 4B row ([Medium](https://medium.com/@v.fiedietsov/a-snapdragon-8s-gen-4-phone-as-a-32k-context-llm-server-complete-benchmark-log-3de10cf23fe0)).

**Prefill is the real 4K cost, not decode.** The same log notes "the long-context bottleneck has moved from memory to prefill wall time" and recommends designing around **prompt caching**. The llama-adreno report measures a **240× prefill speedup** on repeated system prompts with a warm cache (`--cache-ram 1024`), and warm-boot KV restore ([llama-adreno](https://github.com/paragon83114/llama-adreno)). For an overnight agent that reuses a system prompt, this matters more than raw decode.

### 2.4 Which runtime to actually use

- **Headless Termux daemon:** **llama.cpp CPU**. It is the only requested runtime that is a normal Termux package, starts without an app, and serves `llama-server` on loopback. Use **`-t 4`**, an **8192** context (enough for 4K prompts plus output), and `--jinja`.
- **Optional GPU experiment:** **llama.cpp OpenCL** built on-device with the vendor `libOpenCL.so`, using **Q4_0** (the OpenCL path prefers Q4_0/Q6_K/F16). Expect a big prefill win and an uncertain decode win on Adreno 825. Verify `clinfo` shows `QUALCOMM`, not `llvmpipe`.
- **Do not build the overnight plan on NPU/app runtimes.** MNN Chat, GenieX/QNN, LiteRT-LM and MLC LLM are **app/SDK** paths. They can be fast, but Android may kill a background app, they do not have a documented Termux CLI on this device, and AI Hub has no SM8735 bundle.

---

## 3. Coding use overnight

### 3.1 Serve a local OpenAI-compatible endpoint in Termux

`llama-server` (from `pkg install llama-cpp`) is an OpenAI-compatible HTTP server. Keep it on **loopback only**:

```bash
llama-server -m ~/llm-models/Qwen3.5-4B-Q4_K_M.gguf \
  --host 127.0.0.1 --port 8080 \
  -c 8192 -t 4 -ngl 0 --jinja
```

- Endpoint: `http://127.0.0.1:8080/v1` — the standard `/v1/chat/completions` and `/v1/completions` routes.
- **Do not bind every interface.** Loopback is enough for a local agent and keeps the model off the LAN.
- Model alias: any name works; clients send `"model": "local"`.
- MNN Chat can also expose an OpenAI/Anthropic-compatible API **while the app runs** ([MNN API doc](https://github.com/alibaba/MNN/blob/master/apps/Android/MnnLlmChat/docs/api_access_from_pc.md)), and GenieX has `geniex serve` on `127.0.0.1:18181/v1` ([GenieX README](https://github.com/qualcomm/GenieX)) — but both are app/host paths, not a Termux daemon. Use llama-server for the unattended night job.

### 3.2 Keep it alive with the screen off

- **Android:** Settings → Apps → Termux → Battery → **Unrestricted**. Without this, Android stops Termux in the background and the run dies mid-task.
- **Wake lock:** `termux-wake-lock` at start, `termux-wake-unlock` at the end (the benchmark script does both).
- **Charging:** run plugged in. The phone has a **5150 mAh** battery and **65 W** wired charging (`15 W` wireless) ([GSMArena](https://www.gsmarena.com/nothing_phone_(3)_5g-13969.php)). Do not rely on battery for an 8-hour run.
- **Wi-Fi:** the model is local; Wi-Fi is only needed for the initial download. Do the download on Wi-Fi, then the night run can be offline.
- **Thermals:** the phone is reported to heat strongly under load ([Notebookcheck](https://www.notebookcheck.net/Nothing-Phone-3-smartphone-review-Top-class-hardware-combined-with-unrivaled-design-and-secondary-display.1096614.0.html)). Set the phone on a hard surface, case off, and check battery temperature via `termux-api` or `/sys/class/power_supply/battery/temp`. **Stop or pause above ~45 °C** (sysfs temp `450`, tenths of °C). Expect sustained throughput below the burst numbers.
- **Logs:** append to a dated file; rotate or stop when the log exceeds ~10 MB. The script below writes `~/phone-coder-bench/bench-<timestamp>.log`.
- **Shutdown:** stop on low battery if not charging, or on over-temperature, so the phone is not cooked by morning.

### 3.3 Connect a coding agent

- **OpenCode local provider:** add an OpenAI-compatible provider with `baseURL: "http://127.0.0.1:8080/v1"`, `apiKey: "EMPTY"` (a dummy; llama-server ignores it), and the model alias. Do not put a real key in any file.
- **aider:** `aider --openai-api-base http://127.0.0.1:8080/v1 --openai-api-key EMPTY --model openai/local`.
- **nanobot / other agents:** point their OpenAI-compatible client at the same loopback base URL.
- **Caveat:** the 4B has weak tool calling (BFCL-V4 **50.3** vs 66.1 for the 9B) ([Qwen3.5-4B card](https://huggingface.co/Qwen/Qwen3.5-4B)). Prefer a simple edit-test loop (aider-style) over a long autonomous tool loop, and keep the context small.

### 3.4 Realistic task size per night

Arithmetic, not a promise:

- At **~10 tok/s** sustained for 8 hours = **~288k generated tokens** if it never waited. Real agents spend most time on prefill, tool calls, test runs and throttling, so assume **20–40 % duty** → **~60k–115k output tokens**.
- At **~6 tok/s** (9B) → **~35k–70k output tokens**.
- A small coding task (one function + tests + docstring) is a few hundred to ~2k tokens of output. So a realistic night is **a handful of small functions/tests, one small module, or a few bug fixes with tests** — not a multi-file feature and not an autonomous repo agent.
- With **prompt caching**, repetitive turns are much cheaper; without it, each 4K turn costs a 15–40 s prefill. Keep the system prompt stable and the context tight.
- **Qwen4-35B-A3B at <1–2 tok/s:** even a few hundred tokens takes minutes to tens of minutes, and the 4K prefill is brutal. It cannot do a night of coding on this phone.

---

## 4. Exact install and benchmark commands (one Termux script)

This is the script referenced in the issue: it installs, downloads, serves on loopback, runs a **made-up** coding prompt at ~512 and ~4096 tokens, prints tok/s, and appends to a log. Two modes: **`cpu`** (default; llama.cpp package + Qwen3.5-4B Q4_K_M) and **`gpu`** (build llama.cpp with OpenCL + Qwen3.5-4B Q4_0). It is resumable, uses no credentials, prints no LAN address, and stops the server on exit.

```bash
#!/data/data/com.termux/files/usr/bin/bash
# phone-coder-bench.sh — install, download, serve and benchmark a Qwen coder in Termux.
# Usage: bash phone-coder-bench.sh [cpu|gpu]
# Loopback only. No keys, no LAN address printed. Appends to a dated log.
set -euo pipefail

MODE="${1:-cpu}"
case "$MODE" in
  cpu|gpu) ;;
  *) echo "usage: bash $0 [cpu|gpu]" >&2; exit 2 ;;
esac

WORK="$HOME/phone-coder-bench"
MODELS="$HOME/llm-models"
LOG="$WORK/bench-$(date +%Y%m%d-%H%M%S).log"
HOST="127.0.0.1"
PORT="8080"
REPO="unsloth/Qwen3.5-4B-GGUF"

if [ "$MODE" = "cpu" ]; then
  MODEL_FILE="Qwen3.5-4B-Q4_K_M.gguf"
  NGL="0"
else
  MODEL_FILE="Qwen3.5-4B-Q4_0.gguf"
  NGL="99"
fi
MODEL_URL="https://huggingface.co/$REPO/resolve/main/$MODEL_FILE"
MODEL_PATH="$MODELS/$MODEL_FILE"

mkdir -p "$WORK" "$MODELS"
exec > >(tee -a "$LOG") 2>&1

echo "== phone-coder-bench $(date -u +%FT%TZ) mode=$MODE =="

if ! command -v pkg >/dev/null 2>&1; then
  echo "pkg not found: run this inside Termux on the phone." >&2
  exit 1
fi

if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock || true; fi

SERVER_PID=""
cleanup() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  if command -v termux-wake-unlock >/dev/null 2>&1; then termux-wake-unlock || true; fi
}
trap cleanup EXIT INT TERM

echo "Installing base packages ..."
pkg install -y curl coreutils python >/dev/null

if [ "$MODE" = "cpu" ]; then
  pkg install -y llama-cpp >/dev/null
  LLAMA_SERVER="$(command -v llama-server || true)"
else
  pkg install -y cmake clang git opencl-headers ocl-icd clinfo >/dev/null
  BUILD="$WORK/llama.cpp"
  [ -d "$BUILD" ] || git clone --depth 1 https://github.com/ggml-org/llama.cpp "$BUILD"
  cmake -S "$BUILD" -B "$BUILD/build" \
    -DGGML_OPENCL=ON -DLLAMA_CURL=OFF -DGGML_CCACHE=OFF \
    -DCMAKE_BUILD_TYPE=Release >/dev/null
  cmake --build "$BUILD/build" --target llama-server -- -j2 >/dev/null
  LLAMA_SERVER="$BUILD/build/bin/llama-server"
  export LD_LIBRARY_PATH="/vendor/lib64:$PREFIX/lib:${LD_LIBRARY_PATH:-}"
  if ! clinfo 2>/dev/null | grep -q 'QUALCOMM'; then
    echo "WARNING: Qualcomm OpenCL not visible; the GPU path may fall back to llvmpipe." >&2
  fi
fi

if [ -z "${LLAMA_SERVER:-}" ] || [ ! -x "$LLAMA_SERVER" ]; then
  echo "llama-server not found after install." >&2
  exit 1
fi

if [ ! -f "$MODEL_PATH" ]; then
  echo "Downloading $MODEL_FILE ..."
  curl -fL --retry 3 --retry-delay 2 -C - -o "$MODEL_PATH.part" "$MODEL_URL"
  mv "$MODEL_PATH.part" "$MODEL_PATH"
fi
echo "Model: $MODEL_PATH ($(wc -c <"$MODEL_PATH") bytes)"

"$LLAMA_SERVER" -m "$MODEL_PATH" --host "$HOST" --port "$PORT" \
  -c 8192 -t 4 -ngl "$NGL" --jinja >"$WORK/server.log" 2>&1 &
SERVER_PID=$!
echo "Server pid $SERVER_PID on loopback port $PORT; waiting for health ..."

READY="no"
for _ in $(seq 1 120); do
  if curl -fsS "http://$HOST:$PORT/health" >/dev/null 2>&1; then READY="yes"; break; fi
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "Server exited early; last 40 log lines:" >&2
    tail -n 40 "$WORK/server.log" >&2 || true
    exit 1
  fi
  sleep 2
done
if [ "$READY" != "yes" ]; then
  echo "Server did not become healthy in time; last 40 log lines:" >&2
  tail -n 40 "$WORK/server.log" >&2 || true
  exit 1
fi

python3 - "$HOST" "$PORT" <<'PY'
import json, sys, time, urllib.request

host, port = sys.argv[1], int(sys.argv[2])
base = f"http://{host}:{port}"

TASK = ("Write a Python function chunk_by_size(items, size) that yields lists of "
        "at most size items. Return a short explanation and the code.")
FILLER = ("The quick brown fox jumps over the lazy dog while the tiny robot "
          "sorts paper abstracts on a quiet desk. ")

def post(path, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.loads(r.read().decode())

def count_tokens(text):
    try:
        tokens = post("/tokenize", {"content": text}).get("tokens", [])
        return len(tokens) if isinstance(tokens, list) else int(tokens)
    except Exception:
        return max(1, len(text.split()))

def build(target):
    block = TASK + "\n\n" + FILLER * 8
    text = TASK
    while count_tokens(text) < target:
        text = block + "\n\n" + text
    return text

def num(value):
    return f"{value:.2f}" if isinstance(value, (int, float)) else "n/a"

for target in (512, 4096):
    prompt = build(target)
    prompt_tokens = count_tokens(prompt)
    body = {
        "model": "local",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 96,
        "temperature": 0.0,
        "stream": False,
    }
    start = time.time()
    try:
        out = post("/v1/chat/completions", body)
    except Exception as exc:
        print(f"context~{target}: request failed: {exc}")
        continue
    elapsed = time.time() - start
    timings = out.get("timings", {})
    usage = out.get("usage", {})
    print(
        f"context~{target} (prompt_tokens={prompt_tokens}): "
        f"prompt {num(timings.get('prompt_per_second'))} tok/s, "
        f"generate {num(timings.get('predicted_per_second'))} tok/s, "
        f"completion_tokens={usage.get('completion_tokens')}, "
        f"wall={elapsed:.1f}s"
    )
PY

echo "== done $(date -u +%FT%TZ) =="
echo "Log: $LOG"
```

**How to run it (on the phone, not in CI):**

```bash
# CPU path (recommended first run)
bash phone-coder-bench.sh cpu

# Optional Adreno OpenCL experiment (Q4_0; may fall back to CPU)
bash phone-coder-bench.sh gpu
```

**What the log gives you:** one line per context size with prompt and generation tok/s taken from llama-server's own `timings`, plus completion token count and wall time, for the same made-up coding prompt at ~512 and ~4096 tokens. The model stays loaded, so the second measurement is not a cold load.

**Safety notes.** Downloads are resumable (`curl -C -`). The server listens on `127.0.0.1` only. The script starts `termux-wake-lock` and releases it on exit via a trap. It does not print a LAN address and does not need a key. If the server dies, the trap still releases the wake lock; the server log is kept for diagnosis.

---

## 5. Verdict table

| Option | Model file | Size | Expected tok/s @512 / @4K | Fits 16 GB? | Headless Termux? | Coding quality | How sure |
|---|---|---|---|---|---|---|---|
| **Qwen3.5-4B, llama.cpp CPU `-t 4`** | `Qwen3.5-4B-Q4_K_M.gguf` | **2.74 GB** | **~9–12 / ~7–10** | **Yes** | **Yes** | Good for size (LCB v6 55.8) | **Medium** |
| **Qwen3.5-9B, llama.cpp CPU `-t 4`** | `Qwen3.5-9B-Q4_K_M.gguf` | **5.68 GB** | **~5–8 / ~4–6** | **Yes** | **Yes** | **Best realistic** (LCB v6 65.6) | Medium-low |
| Qwen3.5-4B, llama.cpp OpenCL (Adreno 825) | `Qwen3.5-4B-Q4_0.gguf` | 2.58 GB | unverified; decode ≈ CPU, prefill much faster | Yes | Yes (custom build) | Good | **Low** (825 not verified) |
| Qwen3.5-4B, MNN Chat app | MNN build (~2.8 GB) | ~2.8 GB | ~10–12 / ~8–10 (est) | Yes | **No** (app API) | Good | Low-medium |
| Qwen3.5-2B, GenieX/QNN NPU | AI Hub bundle | ~1.5–3 GB | 38 @512 is **8 Elite**, not this chip; **N/A** | Yes | **No** | Fair | Low (no SM8735 bundle) |
| **Qwen4-35B-A3B, 1-bit, llama.cpp** | `UD-IQ1_S` (2 parts) | **21.27 GB** | **<1–2** (est) | Borderline (1-bit only) | Yes, but unusable | Strong model, unusable speed | **Low** |
| Qwen4-35B-A3B, 2-bit | `UD-IQ2_XXS` | 23.40 GB | ~1–2 (est) | Usually **no** (12–16 GB + OS) | Yes, but unusable | Strong model, unusable speed | Low |
| Qwen3.5-4B, LiteRT-LM / MLC app | `.litertlm` / compiled | varies | app-only | Yes | **No** | Good | Low |

**Bottom line.** The phone-coder answer in 2026-12 is **Qwen3.5-9B for quality, Qwen3.5-4B for speed, on llama.cpp CPU in Termux with `-t 4`**. Qwen4-35B-A3B is a 24–32 GB class model; it does not fit this phone for useful work, and no runtime makes up for the missing memory.

---

## 6. What is measured, what is estimated, what is missing

**Measured / published (cited above):** Qwen4-35B-A3B parameters, licence, context; GGUF file sizes; Unsloth RAM tiers; Nothing Phone (3) chipset/RAM/storage/thermals; same-chip POCO F7 4B 5.7→10.9 tok/s; Adreno 830/740 OpenCL numbers; Hexagon 1B/3B/20B examples; AI Hub supported-chip list; GenieX/MNN/LiteRT-MLC platform shape; Qwen3.5-4B/9B coding benchmarks.

**Estimates (labelled):** all this-phone tok/s rows except the 2.6 baseline; Qwen4 phone speed; 4K prefill times; nightly token volume.

**`NOT FOUND` / open gaps:**
- No published on-device Qwen4-35B-A3B tok/s on any phone.
- No llama.cpp OpenCL verification for **Adreno 825**.
- No Qualcomm AI Hub GenieX/QNN bundle for **Snapdragon 8s Gen 4 (SM8735)**.
- No official Termux/headless CLI for MNN, GenieX, LiteRT-LM or MLC LLM.
- No official Nothing Phone (3) sustained-LLM thermal-throttle numbers.
- No measured Qwen3.5-9B tok/s on the 8s Gen 4.

**Total confidence.** **Medium** on the recommendation (Qwen3.5-4B/9B + llama.cpp CPU `-t 4`), **high** that Qwen4-35B-A3B does not fit 16 GB for useful work, **low** on the exact NPU and Adreno 825 speeds. The benchmark script is how to replace the estimates with this phone's own numbers.

---

## 7. WHAT YOU NEED TO DO NEXT

1. On the phone, in Termux, run the CPU benchmark first: `bash phone-coder-bench.sh cpu`. It downloads Qwen3.5-4B Q4_K_M (~2.7 GB) and prints tok/s at ~512 and ~4096 for a made-up coding prompt.
2. Plug the phone in, set Termux battery to **Unrestricted**, and check the log at `~/phone-coder-bench/`. If 4B is ≥8 tok/s, try `Qwen3.5-9B-Q4_K_M` on the same script for better code.
3. Only if you want to chase the GPU: run `bash phone-coder-bench.sh gpu` and confirm `clinfo` shows `QUALCOMM`, not `llvmpipe`. Treat the result as experimental on Adreno 825.
4. Do **not** download Qwen4-35B-A3B for the phone; it needs 21–24 GB and will not run usefully in 16 GB.
5. Send me the two log lines (512 and 4K, 4B and 9B) so the estimates in this report can be replaced with measured numbers.
