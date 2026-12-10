# Phone Local Coder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Research and document the fastest practical way to run an open-weight Qwen coder on a Nothing Phone (3) in Termux, including a reproducible overnight benchmark script.

**Architecture:** Add one evidence-led research document under `research/models/`. Separate published measurements from estimates, compare model formats and runtimes by fit and headless usability, then give two complete Termux paths with commands for installing, serving, benchmarking at 512-token and 4K-token contexts, and logging results without downloading weights in CI.

**Tech Stack:** Markdown, Bash, Termux, llama.cpp, OpenAI-compatible HTTP APIs, Hugging Face model and GGUF repositories.

**Spec:** GitHub issue #314, “Phone local coder: Qwen4 (or the best Qwen) on the Nothing Phone (3), fastest runtime, overnight coding.”

## Global Constraints

- Research only: do not download model weights or run the phone benchmark in CI.
- Prefer official model cards, runtime repositories, runtime documentation, and device specifications; date-check every factual claim.
- Distinguish measured results, vendor claims, and estimates; write `NOT FOUND` rather than inventing numbers.
- Include model-file sizes, fit on a 16 GB Nothing Phone (3), headless Termux availability, coding quality, expected tokens per second, and confidence.
- Cover llama.cpp CPU, llama.cpp OpenCL, MNN, Qualcomm GenieX/QNN, LiteRT-LM, Nexa SDK, and MLC LLM.
- Include overnight serving, wake-lock and thermal guidance, local OpenAI-compatible client options, and realistic task size.
- Provide one background-safe Termux shell script for the top two options, with a made-up coding prompt and a log file.
- Keep all prompts synthetic; include no real case data, personal data, secret, token, key, or IP address.
- Open only a draft pull request; never make it ready, merge it, or close it.

## Review Focus

- A model that does not fit in usable Android RAM must not be presented as a phone recommendation.
- Vendor benchmark figures for a different Snapdragon must not be presented as measured Nothing Phone (3) performance.
- An app-only runtime must not be presented as headless Termux automation.
- MoE active-parameter counts must not be confused with total weight-file memory.
- The benchmark script must not print a local network address or require credentials.
- The final recommendation must fit the 16 GB device and run unattended with the screen off without claiming overnight reliability is proven.

---

### Task 1: Establish the model and artifact evidence

**Files:**
- Create: `research/models/PHONE_LOCAL_CODER_2026-12.md`

**Interfaces:**
- Consumes: Qwen model cards, quantization repositories, and device/runtime specifications.
- Produces: the model-file, fit, memory, and coding-quality evidence used by the verdict table.

- [x] **Step 1: Verify the available Qwen4 and smaller Qwen checkpoints** — record official total/active parameters, context, licence, released formats, and whether a smaller Qwen4 exists.
- [x] **Step 2: Verify the smallest useful quantized artifacts** — record exact repository, filename, quantization, and byte size for GGUF and other relevant formats; explain Android memory and mmap implications without treating active parameters as resident weight memory.
- [x] **Step 3: Establish the device floor** — verify the Nothing Phone (3) chipset and RAM from official sources and retain the existing measured Qwen3-4B rate as a local comparison.
- [x] **Step 4: Record coding evidence** — use official benchmark or model-card evidence to rate Qwen4-35B-A3B and the realistic smaller-Qwen alternative for unattended coding.

### Task 2: Compare runtimes and design the overnight workflow

**Files:**
- Modify: `research/models/PHONE_LOCAL_CODER_2026-12.md`

**Interfaces:**
- Consumes: Task 1’s model and memory findings.
- Produces: the runtime comparison, server/client workflow, thermal policy, and task-size recommendation.

- [x] **Step 1: Compare all requested runtimes** — for each, record backend, Snapdragon support, published throughput when available, Android availability, Termux/headless status, and model-format limits.
- [x] **Step 2: Choose the top two executable Termux options** — prefer reproducible open-weight paths and explain when a faster NPU path requires an app or vendor tooling.
- [x] **Step 3: Specify serving and overnight operation** — cover `llama-server` or MNN server, loopback-only OpenAI-compatible API, `termux-wake-lock`, charging/battery safeguards, thermal limits, log rotation, and shutdown.
- [x] **Step 4: Specify client integration and scope** — cover OpenCode local-provider configuration, nanobot, and aider, and bound realistic nightly work by measured token rate and task complexity.

### Task 3: Write the report and reproducible benchmark

**Files:**
- Modify: `research/models/PHONE_LOCAL_CODER_2026-12.md`

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces: the final verdict table, evidence narrative, and two Termux benchmark paths.

- [x] **Step 1: Write the verdict table** — include option, exact model file, size, expected tok/s at 512 and 4K, fit, headless support, coding quality, and confidence.
- [x] **Step 2: Write the self-contained Termux script** — install prerequisites, download the selected model, start a loopback server, run one synthetic coding prompt at both context lengths, parse timing output, print tokens per second, and append results to a log.
- [x] **Step 3: Add safe operational guidance** — make the script resumable, avoid privileged port binding, avoid credentials and external addresses, preserve the existing server on failure, and explain charging and thermal limits.
- [x] **Step 4: Add a source ledger and handoff** — date-check all sources, list `NOT FOUND` gaps, identify estimates, and end with the required `WHAT YOU NEED TO DO NEXT` handoff.

### Task 4: Verify the deliverable

**Files:**
- Verify: `research/models/PHONE_LOCAL_CODER_2026-12.md`
- Verify: `docs/superpowers/plans/2026-12-10-phone-local-coder.md`

**Interfaces:**
- Consumes: the completed report and plan.
- Produces: evidence that the single pull-request branch is internally consistent and passes repository checks.

- [x] **Step 1: Check Markdown and links** — validate relative links locally and fetch every cited URL; correct dead, redirected, or unsupported links.
- [x] **Step 2: Check shell syntax** — extract each embedded shell block and run `bash -n` without executing installation or downloads.
- [x] **Step 3: Check numeric and table consistency** — reconcile every size, token rate, context figure, and confidence label between the prose, tables, and source ledger.
- [x] **Step 4: Run repository tests** — run `python3 -m unittest discover -s research/library/tests`, `python3 phone/crush/test_install_text.py`, `python3 -m unittest discover -s phone/harvest/tests`, and `python3 phone/test_phone_runner.py`.
- [x] **Step 5: Review the final diff** — run `git diff --check`, inspect `git status --short` and the complete diff, and confirm only intended files changed. Committing is left to Micah under AGENTS.md.
