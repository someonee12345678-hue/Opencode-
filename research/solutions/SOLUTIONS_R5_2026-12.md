# SOLUTIONS R5 — phone, laptop, own server, and the car

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: running models on the Nothing Phone 3 (Snapdragon 8s Gen 4, 16 GB), on the Windows Dell 5420 (i7-1165G7, 16 GB), on a home server, and getting the Folder Agent and the Corolla app off fragile web automation — plus the Termux and offline-CI gaps.

This is **research batch R5**. Inputs: `gh issue view 327` (rules 1–7: repos pushed on or after 2026-01-01; licence gate; no paid/subscription picks; no ToS-breaking; phone-first; never invent a repo; one PR). Scope from this issue: **P8, P11, P12, N4, N5**, and the phone/laptop/server extras named in the title.

**How this was checked.** Every repository below was opened through the GitHub REST API on 2026-12-11 (`https://api.github.com/repos/<owner>/<repo>` for metadata, `/readme` for claims, `/license` where the licence was non-standard). `pushed_at`, stars and licence are that day's values. **Nothing was installed, run, downloaded or paid for** — this is README/API evidence only, not a benchmark. Every API URL is in `REPO_LEDGER_2026-12.csv`.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC allow `reuse code`. GPL/AGPL is flagged and stays `copy idea` unless isolated as a separate program. No licence, FSL/source-available, or CC-BY-NC tools are `copy idea` only — never paste their code. A custom licence (Open WebUI) is treated as source-available, not reusable code.

**One-line answer.** For the phone take **Helldez/BigMoeOnEdge** (Apache-2.0) on top of **ggml-org/llama.cpp** (MIT), with **mybigday/llama.rn** and **Mobile-Artificial-Intelligence/maid** as the app/front-end route and **orailnoor/termux-llm** for a one-script Termux server. For the laptop, **llama.cpp** Vulkan/SYCL is the practical Intel-iGPU route, with **naranor/openvino-gpu-llm-server** as the OpenVINO fallback. For the server, serve with **ollama**/**LocalAI** and train cheap adapters with **unsloth**/PEFT. For the Folder Agent, replace web-chat automation with a local OpenAI-compatible server plus **LibreChat**. For Termux, add **python/tzdata**, `termux-wake-lock` and **Termux:Boot**. For the Corolla, reuse **eltonvs/kotlin-obd-api** and borrow the UX from **Foadsf/OpenOBD**.

## Summary table

| ID | Need | Best pick(s) | Honest decision |
|---|---|---|---|
| P11-MoE | Qwen-class MoE larger than RAM on Android | `Helldez/BigMoeOnEdge` on `ggml-org/llama.cpp` | **reuse code** (Apache-2.0 + MIT) |
| P11-NPU | Snapdragon NPU / Adreno inference | `mybigday/llama.rn`, `Helldez/BigMoeOnEdge`; `YawLabs/snapdragon-genie-server` as reference | **reuse code** (MIT/Apache); Genie server `toolbox` (Windows ARM) |
| P11-Termux | llama.cpp front-ends and servers for Termux | `orailnoor/termux-llm`, `sanatani-hackers/Llama.cpp-termux`, `Mobile-Artificial-Intelligence/maid` | **reuse code** (all MIT) |
| P11-iGPU | Windows Intel iGPU inference | `ggml-org/llama.cpp` (Vulkan/SYCL) + `naranor/openvino-gpu-llm-server` | **reuse code** + `toolbox`; `intel/ipex-llm` **reject** (archived) |
| P8 | API/local replacement for Folder Agent web-chat automation | `ollama/ollama`, `mudler/LocalAI`, `LibreChat-AI/LibreChat` | **reuse code** (MIT); web-chat automation **reject** |
| P12 | Own server + cheap LoRA fine-tuning | `unslothai/unsloth`, `huggingface/peft`, `hiyouga/LlamaFactory`; `predibase/lorax` to serve | **reuse code** (all Apache-2.0) |
| N4 | CI sandbox has no network | `astral-sh/uv` lockfile + offline cache/wheelhouse | `toolbox` (Apache-2.0) |
| N5 | Termux gaps: zoneinfo, interface curl, Doze | `python/tzdata`, `termux/termux-api`, `termux/termux-boot` | **reuse code** for tzdata; wake-lock/boot are installs (`toolbox`) |
| OBD | Open-source OBD-II reader for the 1997 Corolla | `eltonvs/kotlin-obd-api`; `Foadsf/OpenOBD` as UX model | **reuse code** (Apache-2.0); GPL app `copy idea` |

---

## P11-MoE — MoE expert streaming on Android (Qwen4-35B-A3B, 16 GB)

Qwen4-35B-A3B does not fit in 16 GB of RAM as a whole, so the engine must keep the always-used weights hot and stream the rest of the experts from flash. This is exactly what BigMoeOnEdge was built for.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Helldez/BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) | Apache-2.0 | 2026-12-10 | 1,528 | "Run Mixture-of-Experts models larger than your device's memory": keeps shared weights plus hot experts resident and reads cold experts from flash on demand; built on llama.cpp; explicitly shows a 12 GB Android phone running Qwen3.6-35B-A3B with a 4.2 GiB expert cache (Hexagon NPU reads prompt, CPU writes answer); CPU/iGPU/NPU/GPU across Android, iOS, Windows, Linux. | **meets** — the exact expert-streaming requirement and the exact phone class. | Phone / laptop / server | Free (Apache-2.0), local weights | Very young and fast-moving; must verify our Qwen4 GGUF and 8s Gen 4 build; README claims need our own tok/s test | **reuse code** |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT | 2026-12-11 | 138,695 | The upstream C/C++ inference engine and `llama-server`; BigMoeOnEdge is a fork/extension of it, and the issue already names llama.cpp b13016 with Hexagon built. | **meets** — base engine, API server, Android NDK build, Hexagon backend. | Phone / laptop / server | Free | Upstream moves daily; upstreaming our patches costs work | **reuse code** |
| [Jimesarrice/Qwen4-Android-Stream](https://github.com/Jimesarrice/Qwen4-Android-Stream) | NOASSERTION (no standard licence detected) | 2026-12-09 | 7 | An Android arm64 native server that streams Qwen4-35B-A3B over an OpenAI-compatible `127.0.0.1:18766/v1/chat/completions` SSE endpoint, with measured 5.8–7.3 tok/s on SM8850, expert-prefetch experiments, and a phone APK prototype. | **meets** — almost the same target as ours, with real phone measurements. | Phone (arm64) | Free, but licence unclear | **No licence → idea only**; do not paste code. Very new, one author, Chinese-only docs | **copy idea** |

**Recommendation.** Build the phone engine from **BigMoeOnEdge** and contribute/follow upstream **llama.cpp**; both are permissive. Treat **Qwen4-Android-Stream** as a measurement and design reference only (prefetch-adaptive idea, OpenAI-compatible localhost server, short-context warning) because it carries no usable licence. Do not promise 8 tok/s until we reproduce it on the Nothing Phone 3 with our own GGUF.

---

## P11-NPU — Snapdragon NPU / Adreno inference

The 8s Gen 4 has a Hexagon NPU and Adreno GPU, but Android app packaging (JNI, NNAPI/QNN, Vulkan/Turnip) is the hard part. The candidates split into "app that uses the NPU", "server that uses the NPU", and "setup guide for the Adreno driver".

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [mybigday/llama.rn](https://github.com/mybigday/llama.rn) | MIT | 2026-12-11 | 1,085 | React Native binding of llama.cpp with **Hexagon NPU (Android, experimental)**, Metal on iOS, multimodal, tool calls, grammar sampling, parallel slots; ships prebuilt Android `jniLibs`. | **meets** — gives the Folder Agent a maintained way to call an on-device model with NPU/GPU acceleration. | Phone (Android/iOS app) | Free | Hexagon path labelled experimental; New Architecture required in v0.10+ | **reuse code** |
| [Helldez/BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge) | Apache-2.0 | 2026-12-10 | 1,528 | Same project as above; its phone demo puts the prompt on the Hexagon NPU and decode on CPU while experts stream from flash. | **meets** — concrete NPU-on-Android design. | Phone | Free | Same maturity risk as P11-MoE | **reuse code** |
| [YawLabs/snapdragon-genie-server](https://github.com/YawLabs/snapdragon-genie-server) | Apache-2.0 | 2026-09-24 | 2 | A measured log + reference server keeping a w4a16 Genie bundle resident on a Hexagon NPU and serving OpenAI **and** Anthropic APIs with streaming, tools and context eviction; documents QNN/ONNX Runtime findings (e.g. `"poll": true` costing up to 36% decode). | **partial** — measured on Snapdragon X Elite Windows ARM, not an Android phone; findings are portable, server is a reference. | Windows ARM laptop (not our phone) | Free | Single machine, sample size 1–3; not an Android app | **toolbox** |
| [xororz/local-dream](https://github.com/xororz/local-dream) | NOASSERTION | 2026-12-02 | 4,325 | Android Stable Diffusion with Snapdragon NPU acceleration (Hexagon v68+ / 8 Gen 3+), CPU/GPU fallback. | **no for LLM** — image generation, but proves the NPU packaging route. | Phone | Free | No detected standard licence → idea only; wrong model class | **copy idea** |

**Recommendation.** Use **llama.rn** for the Folder Agent app and **BigMoeOnEdge** for the big-MoE worker; both permissive. Keep **YawLabs/snapdragon-genie-server** as the reference for QNN/Genie bundle tuning (it is Windows-ARM, so it informs the laptop and the NPU approach, not the phone build). **local-dream** is only useful as evidence that Android NPU packaging is possible.

---

## P11-Termux — llama.cpp front-ends and servers for Termux

The phone needs a server on `127.0.0.1` (OpenAI-compatible, so OmniRoute and the Folder Agent can use it) and a way to start it without a laptop.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [orailnoor/termux-llm](https://github.com/orailnoor/termux-llm) | MIT | 2026-04-14 | 101 | One-script Termux installer that builds/runs `llama-server` against GGUF files in `/sdcard/AI_Models`, serving a chat UI **and** an OpenAI API on `127.0.0.1:8080`, fully offline after setup. | **meets** — exactly the "llama.cpp server for Termux" requirement. | Phone (Termux) | Free | Small project; script must be pinned and audited before running | **reuse code** |
| [sanatani-hackers/Llama.cpp-termux](https://github.com/sanatani-hackers/Llama.cpp-termux) | MIT | 2026-11-09 | 15 | Installer/guide that profiles the phone, installs Turnip (Mesa) Vulkan drivers to bypass Adreno limits, and runs GGUF or BitNet models via a llama.cpp fork. | **meets** — the Adreno/Vulkan driver gap the raw READMEs skip. | Phone (Snapdragon, no root) | Free | Tested on Snapdragon 7 Gen 3, not 8s Gen 4; forks a third-party llama.cpp | **reuse code** |
| [Mobile-Artificial-Intelligence/maid](https://github.com/Mobile-Artificial-Intelligence/maid) | MIT | 2026-10-29 | 2,798 | React Native Android app for local llama.cpp GGUF models plus remote providers (Ollama, OpenAI, LiteLLM and others); model download, parameters, chat import/export. | **meets** — a real, maintained front-end to copy or reuse. | Phone (Android) | Free | App-shaped; we would fork, not embed | **reuse code** |
| [Cyclenerd/android-llm-server](https://github.com/Cyclenerd/android-llm-server) | Apache-2.0 | 2026-12-07 | 36 | Turns an old Android phone into a local AI server with an OpenAI-compatible API, powered by Google LiteRT; foreground service; local-network access. | **partial** — LiteRT/Gemma path rather than GGUF/llama.cpp, but a clean "phone as server" reference. | Phone (Android 16+, modern GPU) | Free | Requires Android 16+ and a recent GPU; not llama.cpp | **toolbox** |
| [woaiys3/android-local-llm-openai-api-server](https://github.com/woaiys3/android-local-llm-openai-api-server) | MIT | 2026-10-06 | 17 | One-tap Android app running llama.cpp GGUF with a **foreground service** and an OpenAI-compatible API (`/v1/models`, `/v1/chat/completions`, SSE), localhost or LAN, API-key auth. | **meets** — small and directly reusable; also demonstrates the Doze fix (foreground service). | Phone (Android) | Free | Chinese-only docs; young | **reuse code** |

**Recommendation.** Package **orailnoor/termux-llm** as the pinned server install, with **sanatani-hackers/Llama.cpp-termux**'s Turnip/Adreno steps where Vulkan is needed. For a native app, **maid** is the best maintained front-end to fork and **woaiys3** is the smallest MIT reference for a foreground-service OpenAI server. **Cyclenerd** is a fallback if we ever want LiteRT instead of llama.cpp.

---

## P11-iGPU — Windows Intel iGPU inference (Dell 5420, i7-1165G7, Iris Xe)

The laptop has 16 GB shared between CPU and Iris Xe. The realistic paths are llama.cpp's Vulkan or SYCL backend, or OpenVINO.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT | 2026-12-11 | 138,695 | Upstream engine with Vulkan and SYCL backends and `llama-server`; the practical way to offload layers to an Intel iGPU today. | **meets** — Vulkan/SYCL on Iris Xe, same server API as the phone. | Laptop (Windows/Linux) | Free | SYCL needs Intel oneAPI runtime; Vulkan is simpler but slower | **reuse code** |
| [naranor/openvino-gpu-llm-server](https://github.com/naranor/openvino-gpu-llm-server) | MIT | 2026-07-06 | 1 | An OpenAI-compatible server for Intel **integrated** GPUs using OpenVINO GenAI + oneAPI Level Zero; documents bypassing the ~4 GB aperture to use all shared RAM, and why INT8/FP16 beats INT4 on Gen 9.5 (UHD 620). | **partial** — tuned for UHD 620 on Linux; Iris Xe is newer, but the Level Zero / INT8 findings help. | Laptop (Linux; Windows OpenVINO differs) | Free | Single author, 1★; Linux-focused | **toolbox** |
| [Oaklight/openvino-meteor-lake-ai-inference](https://github.com/Oaklight/openvino-meteor-lake-ai-inference) | MIT | 2026-10-18 | 1 | Benchmark/setup scripts for OpenVINO and llama.cpp SYCL on an Intel Arc iGPU (Meteor Lake), covering embedding, rerank and LLM generation. | **partial** — newer iGPU than ours, Linux, but a useful recipe/benchmark. | Laptop (Linux) | Free | Benchmark repo, not a server; 1★ | **toolbox** |
| [intel/ipex-llm](https://github.com/intel/ipex-llm) | Apache-2.0 | 2026-01-28 | 8,847 | Intel's LLM acceleration for Intel GPU/NPU/CPU, with portable llama.cpp/Ollama zips. | **no** — the README now says **ARCHIVED**, unsupported, and "known security issues"; do not adopt. | Laptop/server | Free | Archived + security warning | **reject** |

**Recommendation.** Start with **llama.cpp** Vulkan (lowest setup) and switch to SYCL if throughput matters; both are MIT. Keep **naranor** and **Oaklight** as OpenVINO references only. **Reject ipex-llm** despite its stars: archived and flagged insecure.

---

## P8 — Replace Folder Agent web-chat automation with an API/local backend

Driving DeepSeek/Qwen web chats is fragile and violates their terms (issue #327 rule 4: no web-chat automation of AI sites). The replacement is a local OpenAI-compatible server plus a normal chat UI, so the app calls a stable API instead of scraping a website.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [ollama/ollama](https://github.com/ollama/ollama) | MIT | 2026-12-11 | 189,895 | Local model runner with an OpenAI-compatible API, model pulling, and desktop/server installers. | **meets** — the simplest local backend the Folder Agent can call. | Phone/server/laptop | Free (local); cloud options exist but are not required | Very large project; default API surface changes | **reuse code** |
| [mudler/LocalAI](https://github.com/mudler/LocalAI) | MIT | 2026-12-11 | 50,803 | OpenAI **and** Anthropic-compatible local server for text/image/audio/video, 80+ backends, agents, projects, MCP, distributed mode; runs on CPU or GPU. | **meets** — drop-in replacement that also covers embeddings and speech. | Server/laptop (CPU or GPU) | Free | Heavier than Ollama; fast-moving | **reuse code** |
| [LibreChat-AI/LibreChat](https://github.com/LibreChat-AI/LibreChat) | MIT | 2026-12-11 | 48,087 | Self-hosted multi-provider chat UI (OpenAI-compatible, local endpoints, agents, tools, file handling). | **meets** — a maintained UI to replace the fragile web-chat screen. | Server (web UI on phone browser) | Free | Node/Mongo stack to run; multi-user auth needs care | **reuse code** |
| [open-webui/open-webui](https://github.com/open-webui/open-webui) | Custom "Open WebUI License" (BSD-3 base + branding clause; not OSI) | 2026-12-10 | 160,774 | Fully offline self-hosted AI platform over Ollama/OpenAI-compatible APIs, agents, documents. | **partial** — excellent UI, but the licence is source-available, not reusable code. | Server | Free to self-host | Custom licence/branding restriction; do not vendor code | **copy idea** |
| [chatboxai/chatbox](https://github.com/chatboxai/chatbox) | GPL-3.0 | 2026-12-06 | 42,710 | Desktop chat client for many APIs and local models, Windows/macOS/Linux. | **partial** — good end-user client, but GPL and desktop-first. | Laptop (Windows) | Free | GPL-3.0 → isolate or idea only | **copy idea** |

**Recommendation.** Stand up **Ollama** (or **LocalAI** when we need embeddings/speech) behind a local OpenAI-compatible endpoint and point the Folder Agent at it; put **LibreChat** in front for humans. That removes web-chat automation entirely. Keep Open WebUI as a UI idea, not vendored code (custom licence), and Chatbox as a GPL desktop client option. **Reject** any web-chat/scraping bridge.

---

## P12 — Own server and cheap LoRA / fine-tuning on a home server

The WorkBC "retrainable open model" idea needs an adapter workflow that runs on one consumer GPU (or a rented-free tier), not a cluster. All four picks are Apache-2.0.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [unslothai/unsloth](https://github.com/unslothai/unsloth) | Apache-2.0 | 2026-12-11 | 83,226 | Fast LoRA/QLoRA fine-tuning and a desktop app to run/train models; memory-efficient on a single consumer GPU. | **meets** — the cheapest realistic path to a retrainable adapter at home. | Server/laptop with NVIDIA GPU (CUDA-first) | Free | CUDA/GPU required in practice; not phone | **reuse code** |
| [huggingface/peft](https://github.com/huggingface/peft) | Apache-2.0 | 2026-12-10 | 21,984 | The standard parameter-efficient fine-tuning library (LoRA, QLoRA, adapters) integrated with Transformers/Accelerate. | **meets** — the library layer under our own trainer; portable across hardware. | Server (and any PyTorch device) | Free | Not a turnkey app; we write the loop | **reuse code** |
| [hiyouga/LlamaFactory](https://github.com/hiyouga/LlamaFactory) | Apache-2.0 | 2026-12-08 | 76,490 | Unified fine-tuning for 100+ models with a web UI/CLI, LoRA/QLoRA/full, export and evaluation. | **meets** — a turnkey home-server trainer when Unsloth's GPU path is awkward. | Server/laptop | Free | Heavy dependencies; config-heavy | **reuse code** |
| [predibase/lorax](https://github.com/predibase/lorax) | Apache-2.0 | 2026-05-28 | 3,828 | Multi-LoRA inference server that hosts thousands of adapters on one GPU and routes per request. | **partial** — serving many adapters is beyond one home model, but useful when we A/B several LoRAs. | Server with GPU | Free/self-host | Needs GPU; slower release cadence | **toolbox** |

**Recommendation.** Train with **unsloth** (fast, low memory) or **peft** (portable, library-level), keep **LlamaFactory** as the no-code fallback, and only add **lorax** if we need to serve several adapters at once. None is a paid service. Note: a home server without an NVIDIA GPU makes LoRA slow; the fallback is a free notebook tier, not a subscription.

---

## N4 — Codex CI sandbox has no network

The fix is not a model; it is reproducible, pre-fetched dependencies. Lock files plus a prepopulated cache let an offline job install without reaching the network.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [astral-sh/uv](https://github.com/astral-sh/uv) | Apache-2.0 | 2026-12-11 | 93,177 | Fast Python package/project manager with lockfiles, a global cache and offline install from a pre-populated cache or wheelhouse. | **meets** — commit `uv.lock`, warm the cache in a networked step, then run the CI task with `--offline`. | Laptop/server/CI | Free | Rust binary; needs a cache-seeding step | **toolbox** |

**Recommendation.** Use **uv** (Apache-2.0) as the reference pattern: lock dependencies, populate a wheelhouse/cache in an online prep job, and run the no-network task against it. The same idea applies to npm (`npm ci --offline` with a cache) and Go (`GOMODCACHE`), so no additional repo is needed.

---

## N5 — Termux environment gaps (zoneinfo, interface-bound curl, Doze)

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [python/tzdata](https://github.com/python/tzdata) | Apache-2.0 | 2026-12-07 | 129 | IANA time-zone database packaged for Python when the system has no `/usr/share/zoneinfo` (PEP 615); exactly the Termux `zoneinfo` gap. | **meets** — `pip install tzdata` or set `PYTHONTZPATH`; no root, no network at runtime. | Phone (Termux)/server | Free | Data-only package; must pin version | **reuse code** |
| [termux/termux-api](https://github.com/termux/termux-api) | No licence detected | 2026-12-07 | 4,816 | Exposes Android APIs to the shell, including `termux-wake-lock`/`termux-wake-unlock` — the supported way to keep a Termux service alive through Doze. | **meets** — the Doze keep-alive mechanism, not a repo to vendor. | Phone (Termux + companion APK) | Free | No licence → install/use, do not paste code; needs the API APK | **toolbox** |
| [termux/termux-boot](https://github.com/termux/termux-boot) | No licence detected | 2026-01-20 | 1,906 | Runs scripts at boot (`~/.termux/boot/`), so the llama-server/service comes back after a reboot. | **meets** — pairs with the wake lock for "always up". | Phone (Termux) | Free | No licence → install/use only; same-signing requirement | **toolbox** |
| [termux/termux-packages](https://github.com/termux/termux-packages) | Mixed (each patch carries its package's licence) | 2026-12-11 | 17,549 | The Termux package build tree; the source of the `tzdata` and related packages, and the place to check what is available offline. | **partial** — not a drop-in fix, but the authoritative package source. | Phone (Termux) | Free | Mixed licences; huge repo | **toolbox** |

**Recommendation.** Install `tzdata` via **python/tzdata** for Python (Apache-2.0), use `pkg install tzdata` from **termux-packages** for the system, wrap the long-running server with `termux-wake-lock` (**termux-api**) and restart it from **Termux:Boot**. For interface-bound `curl`, use curl's built-in `--interface <iface>`/`--interface <ip>` (no extra repo); bind the server to that interface or `127.0.0.1` deliberately. (termux-services was checked but last pushed **2024-04-27**, so it is background only, not a pick.)

---

## OBD — Open-source OBD-II Android readers for the 1997 Corolla

A 1997 Corolla sold in an OBD-II market is normally OBD-II and commonly speaks **ISO 9141-2 (K-line)**; a cheap ELM327 adapter plus a protocol scan (try each protocol until the car answers) is the right first step. The Corolla app should be a thin Kotlin app over a maintained library, not a new protocol stack.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [eltonvs/kotlin-obd-api](https://github.com/eltonvs/kotlin-obd-api) | Apache-2.0 | 2026-11-06 | 242 | Lightweight, connection-agnostic Kotlin OBD-II/ELM327 library: live PIDs, DTCs (current/pending/permanent), VIN, monitor status, AT commands; takes any `InputStream`/`OutputStream`. | **meets** — the reusable core for a Corolla app over Bluetooth/Wi-Fi/USB. | Phone (Android/Kotlin) | Free | We provide the transport and UI | **reuse code** |
| [Foadsf/OpenOBD](https://github.com/Foadsf/OpenOBD) | GPL-3.0 | 2026-11-01 | 39 | Minimal, no-network Android app for ELM327 BLE: live gauges, stored/pending/permanent codes, freeze frame, readiness, VIN/CAL IDs, adapter check, service schedule, terminal; **CI fails any build that adds `INTERNET`**. | **meets on behaviour** — the best model for the Corolla UX and privacy stance. | Phone (Android) | Free | **GPL-3.0 → copy idea, do not paste code** | **copy idea** |
| [Wal33D/OBD-Droid](https://github.com/Wal33D/OBD-Droid) | MIT | 2026-11-27 | 35 | Full-stack Android diagnostics: ECU scan, custom PIDs, HUD, CSV/GPS logging, VIN decode, recalls, AI copilot. | **partial** — much more than the Corolla needs; the AI copilot pulls a paid API. | Phone (Android) | Core free; copilot needs paid OpenAI | Feature-heavy; check telemetry | **toolbox** |
| [ETSoftwareStudio/obd-scanner-android](https://github.com/ETSoftwareStudio/obd-scanner-android) | Apache-2.0 | 2026-12-05 | 10 | Canonical sample integrating `kotlin-obd-api` with Jetpack Compose, Hilt, DataStore, BLE/Bluetooth SPP discovery, live PIDs, VIN/DTC, tests, lint. | **meets** — the reference architecture to copy for a maintainable Corolla app. | Phone (Android) | Free | Sample app, not a product | **reuse code** |
| [zakwakian/obd2-reader](https://github.com/zakwakian/obd2-reader) | MIT | 2026-12-11 | 9 | Free offline ELM327 Android app: live data, plain-English trouble codes, driving score, Android Auto screen, demo mode. | **partial** — good UX reference, thin on protocol detail. | Phone (Android 8+) | Free | Small project | **toolbox** |
| [shahriarnat/Open-Car-Diag](https://github.com/shahriarnat/Open-Car-Diag) | MIT | 2026-12-09 | 14 | Offline ELM327 Android app with live data, DTCs, readiness, PDF report and maintenance schedule; protocol search; explicitly early and not yet tested on a real car. | **partial** — useful structure; unproven. | Phone (Android) | Free | Early development, untested on real vehicles | **toolbox** |
| [Ircama/ELM327-emulator](https://github.com/Ircama/ELM327-emulator) | CC-BY-NC-SA-4.0 | 2026-09-17 | 718 | Python ELM327/ECU emulator with a Toyota scenario, K-line/ISO 9141-2 and ISO-TP/UDS support; lets us test the Corolla app with no car. | **meets as a test tool** — ideal for CI/demo, especially the Toyota scenario. | Laptop/server (test only) | Free, non-commercial | **Non-commercial licence → idea only**; do not vendor into a shipped app | **copy idea** |

**Recommendation.** Reuse **eltonvs/kotlin-obd-api** (Apache-2.0) and copy the architecture of **ETSoftwareStudio/obd-scanner-android** (Apache-2.0). Take the UX and the "no `INTERNET` permission" rule from **Foadsf/OpenOBD** as an idea only (GPL-3.0), and use **Ircama/ELM327-emulator** (CC-BY-NC-SA) only as a local test harness, not shipped code. Start the real car test with an ELM327 protocol scan, since a 1997 Corolla is most likely ISO 9141-2.

---


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[astral-sh/uv](https://github.com/astral-sh/uv/commit/3632192b759629547739e40e182032d0321f1988) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[brendan-w/python-OBD](https://github.com/brendan-w/python-OBD/commit/a378bdd81d58c67d08050e4244173a9a7dbda73d) | last commit: 2025-04-07 | alpha | GPL-2.0 | Independent local prototype
[chatboxai/chatbox](https://github.com/chatboxai/chatbox/commit/1120dbe63fce3928f7ec0dd59430cd4269f1b2b9) | last commit: 2026-12-11 | stable | GPL-3.0 | Independent local prototype
[Cyclenerd/android-llm-server](https://github.com/Cyclenerd/android-llm-server/commit/b40cce563f8a87cd2e9b2d3eb97c83c76fe2e236) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[eltonvs/kotlin-obd-api](https://github.com/eltonvs/kotlin-obd-api/commit/eee761c0b70b3e4ae2689d66a9a9b80caf2ba37b) | last commit: 2026-11-03 | stable | Apache-2.0 | Independent local prototype
[ETSoftwareStudio/obd-scanner-android](https://github.com/ETSoftwareStudio/obd-scanner-android/commit/b92f073c4fed0bb31a209252699b398d37dc513c) | last commit: 2026-12-05 | alpha | Apache-2.0 | Independent local prototype
[Foadsf/OpenOBD](https://github.com/Foadsf/OpenOBD/commit/a269071ea1eb799d273208692657b11927446999) | last commit: 2026-11-01 | alpha | GPL-3.0 | Independent local prototype
[ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/commit/08c00f2becc85024ef5cb4d705e402bf9a65b0a0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[Helldez/BigMoeOnEdge](https://github.com/Helldez/BigMoeOnEdge/commit/9d245d5407ed73d8616636af795c7f61689d807a) | last commit: 2026-12-13 | alpha | Apache-2.0 | Independent local prototype
[hiyouga/LlamaFactory](https://github.com/hiyouga/LlamaFactory/commit/6f0ec85c4aca070985c00aaf9f4984f6d84bc759) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[huggingface/peft](https://github.com/huggingface/peft/commit/bf1ff3a1460d82c3cee9d8999425a19e3a97e620) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[intel/ipex-llm](https://github.com/intel/ipex-llm/commit/de6bce27133ab250f13fd5d549c197519ce16d30) | last commit: 2026-01-28 | abandoned | Apache-2.0 | Independent local prototype
[Ircama/ELM327-emulator](https://github.com/Ircama/ELM327-emulator/commit/dd3b1d2b19368875830ea8c86cea070040c26caf) | last commit: 2026-09-17 | stable | NOASSERTION | Independent local prototype
[Jimesarrice/Qwen4-Android-Stream](https://github.com/Jimesarrice/Qwen4-Android-Stream/commit/cba0e5e2eb62695fb9795ef8a242c26af7f03deb) | last commit: 2026-12-14 | alpha | NOASSERTION | Independent local prototype
[LibreChat-AI/LibreChat](https://github.com/LibreChat-AI/LibreChat/commit/b3701195f68d16235f869d5ad83e0fd2b5adffb7) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[Mobile-Artificial-Intelligence/maid](https://github.com/Mobile-Artificial-Intelligence/maid/commit/60206bd164bbe271e74543cc616de5f2278da511) | last commit: 2026-10-29 | stable | MIT | Independent local prototype
[mozilla-ai/llamafile](https://github.com/mozilla-ai/llamafile/commit/4fd681b7ccfc448274fb1bc446ddbddec34ca210) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[mudler/LocalAI](https://github.com/mudler/LocalAI/commit/c698c98a1cd7cfebc35766a559b4739fbbc55832) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[mybigday/llama.rn](https://github.com/mybigday/llama.rn/commit/0fc257d4cd04c9a693f6317e88b4f3a772fb9e7b) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[naranor/openvino-gpu-llm-server](https://github.com/naranor/openvino-gpu-llm-server/commit/849926d321e87be67bb2db12db705b11ec4caede) | last commit: 2026-07-06 | alpha | MIT | Independent local prototype
[Oaklight/openvino-meteor-lake-ai-inference](https://github.com/Oaklight/openvino-meteor-lake-ai-inference/commit/7e0a306f2ff2beea8f185bca34bbf5a51b520b24) | last commit: 2026-06-13 | alpha | MIT | Independent local prototype
[ollama/ollama](https://github.com/ollama/ollama/commit/dcf10c03d909ec6efcd2fd3bfd5b97539d6bbbec) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[open-webui/open-webui](https://github.com/open-webui/open-webui/commit/f8e9e6cef585b4bb83029d717ac4bef47ddb2a28) | last commit: 2026-12-07 | stable | NOASSERTION | Independent local prototype
[orailnoor/termux-llm](https://github.com/orailnoor/termux-llm/commit/3eb878ecdbecc522ed8ab75ce87bba6683550286) | last commit: 2026-04-14 | alpha | MIT | Independent local prototype
predibase/lorax | last commit: NOT CHECKED | NOT CHECKED (history and shallow clone unavailable) | unresolved | Recheck upstream before use
[python/tzdata](https://github.com/python/tzdata/commit/10b0299c00e2eec8f68121d7e82622e8a1212ea6) | last commit: 2026-12-07 | stable | NOASSERTION | Independent local prototype
[sanatani-hackers/Llama.cpp-termux](https://github.com/sanatani-hackers/Llama.cpp-termux/commit/1f4f73c4031de601f8fcbfbbaa8ae167f4550b53) | last commit: 2026-11-09 | stable | MIT | Independent local prototype
[shahriarnat/Open-Car-Diag](https://github.com/shahriarnat/Open-Car-Diag/commit/7595bb18b730806d298ee3bea77d59fc7b73bdb3) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[termux/termux-api](https://github.com/termux/termux-api/commit/7d907a41dc4812a0177c0afa1afe2263c7bd165c) | last commit: 2026-12-07 | stable | none located | Independent local prototype
[termux/termux-boot](https://github.com/termux/termux-boot/commit/a8493bd6ba016bc370af34aa65fcbe065cc00ced) | last commit: 2026-01-20 | stable | none located | Independent local prototype
[termux/termux-packages](https://github.com/termux/termux-packages/commit/7cee0fbc1a64329584f4c22af6c399b66c1a2897) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[termux/termux-services](https://github.com/termux/termux-services/commit/57bec04644f6fb12f5ceaa1dc5116bca4639fee3) | last commit: 2021-11-17 | alpha | GPL-3.0 | Independent local prototype
[unslothai/unsloth](https://github.com/unslothai/unsloth/commit/feb6f90b256a0b0762e39c3e40f8f9568226bf7f) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[Wal33D/OBD-Droid](https://github.com/Wal33D/OBD-Droid/commit/44b209dcd3a7c8d941f61d254fa96f40026c8551) | last commit: 2026-11-17 | stable | MIT | Independent local prototype
[woaiys3/android-local-llm-openai-api-server](https://github.com/woaiys3/android-local-llm-openai-api-server/commit/02852ad5738d58a7ad8ba9523d97956aabf6a091) | last commit: 2026-10-06 | alpha | MIT | Independent local prototype
[xororz/local-dream](https://github.com/xororz/local-dream/commit/9a1116cea84aeb190f5597fdcec15e3c57ea53e4) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[YawLabs/snapdragon-genie-server](https://github.com/YawLabs/snapdragon-genie-server/commit/7d21438d9c0d10cf1a364f29eb6dc411d02634ec) | last commit: 2026-09-24 | alpha | Apache-2.0 | Independent local prototype
[zakwakian/obd2-reader](https://github.com/zakwakian/obd2-reader/commit/378feb1758d3a16db367c7a346315b887f4b54ad) | last commit: 2026-12-15 | stable | MIT | Independent local prototype

## Beyond what was asked

Useful, permissively licensed tools that complement the phone/laptop/server/car products even though no requirement named them:

| Tool | Licence | pushed_at | ★ | Why it complements us |
|---|---|---|---|---|
| [mozilla-ai/llamafile](https://github.com/mozilla-ai/llamafile) | Apache-2.0 | 2026-12-10 | 26,849 | One self-contained executable that runs a model + server on Windows/Linux/macOS with no install; a great "give Micah one file" fallback for the laptop and server, and it includes whisperfile for speech. |
| [Mobile-Artificial-Intelligence/maid](https://github.com/Mobile-Artificial-Intelligence/maid) | MIT | 2026-10-29 | 2,798 | Already a candidate, but its remote-provider bridge (Ollama/LiteLLM/OpenAI) is a ready model for the Folder Agent's provider picker. |
| [astral-sh/uv](https://github.com/astral-sh/uv) | Apache-2.0 | 2026-12-11 | 93,177 | Beyond N4: a single fast Python toolchain that makes the phone/server projects reproducible and offline-installable. |
| [termux/termux-boot](https://github.com/termux/termux-boot) | No licence detected | 2026-01-20 | 1,906 | Beyond N5: turns the phone into a genuine always-on box by restarting the server after reboot (install only). |
| [Ircama/ELM327-emulator](https://github.com/Ircama/ELM327-emulator) | CC-BY-NC-SA-4.0 | 2026-09-17 | 718 | Beyond OBD: a Toyota scenario lets the Corolla app be demoed and CI-tested without a car (idea/test only). |

**Rejected or background only (checked, not picked):**

| Repo | Licence | pushed_at | ★ | Why not |
|---|---|---|---|---|
| [intel/ipex-llm](https://github.com/intel/ipex-llm) | Apache-2.0 | 2026-01-28 | 8,847 | Archived; README flags known security issues. |
| [termux/termux-services](https://github.com/termux/termux-services) | GPL-3.0 | 2024-04-27 | 472 | Stale (outside the 2026 window); GPL. Use wake-lock + boot instead. |
| [brendan-w/python-OBD](https://github.com/brendan-w/python-OBD) | GPL-2.0 | 2025-04-07 | 1,347 | Background only: outside the 2026 window and GPL; the Kotlin library is the better fit. |
| [chatboxai/chatbox](https://github.com/chatboxai/chatbox) | GPL-3.0 | 2026-12-06 | 42,710 | GPL-3.0 desktop client; idea only, not vendored. |
| [open-webui/open-webui](https://github.com/open-webui/open-webui) | Custom (BSD-3 + branding) | 2026-12-10 | 160,774 | Source-available licence; idea only, not vendored. |
| [xororz/local-dream](https://github.com/xororz/local-dream) | No standard licence | 2026-12-02 | 4,325 | Image generation, not LLM; NPU packaging evidence only. |

---

**What this batch did not do.** No repo was cloned, built or benchmarked; no token/second, memory or battery figure here is ours. Before adopting BigMoeOnEdge, llama.rn, naranor's OpenVINO server or the OBD library, run them on the actual Nothing Phone 3, the Dell 5420 and the Corolla with an ELM327 adapter. The licence and `pushed_at` values are a 2026-12-11 snapshot; re-check before vendoring.

WHAT YOU NEED TO DO NEXT
- Nothing is needed from you. The one PR is open as a draft; review it when you have a moment.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Complete a prompt with a model larger than physical memory

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Helldez/BigMoeOnEdge | P11-MoE | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ggml-org/llama.cpp | P11-MoE | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Jimesarrice/Qwen4-Android-Stream | P11-MoE | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Complete a local prompt within the phone power budget

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
mybigday/llama.rn | P11-NPU | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
YawLabs/snapdragon-genie-server | P11-NPU | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
xororz/local-dream | P11-NPU | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Serve one local request in Termux while offline

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
orailnoor/termux-llm | P11-Termux | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sanatani-hackers/Llama.cpp-termux | P11-Termux | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Mobile-Artificial-Intelligence/maid | P11-Termux | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Cyclenerd/android-llm-server | P11-Termux | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
woaiys3/android-local-llm-openai-api-server | P11-Termux | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Finish local inference on a laptop within its memory limit

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
naranor/openvino-gpu-llm-server | P11-iGPU | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Oaklight/openvino-meteor-lake-ai-inference | P11-iGPU | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Complete a phone request through an allowed API

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
ollama/ollama | P8 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mudler/LocalAI | P8 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
LibreChat-AI/LibreChat | P8 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
open-webui/open-webui | P8 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
chatboxai/chatbox | P8 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Serve two local adapters without mixing responses

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
unslothai/unsloth | P12 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
huggingface/peft | P12 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hiyouga/LlamaFactory | P12 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
predibase/lorax | P12 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Install pinned dependencies offline

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
astral-sh/uv | N4 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resume a scheduled phone job after sleep

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
python/tzdata | N5 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
termux/termux-api | N5 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
termux/termux-boot | N5 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
termux/termux-packages | N5 | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Decode a saved diagnostic log offline

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
eltonvs/kotlin-obd-api | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Foadsf/OpenOBD | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Wal33D/OBD-Droid | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ETSoftwareStudio/obd-scanner-android | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zakwakian/obd2-reader | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
shahriarnat/Open-Car-Diag | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Ircama/ELM327-emulator | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Finish a short prompt offline under a memory cap

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
mozilla-ai/llamafile | BEYOND | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
