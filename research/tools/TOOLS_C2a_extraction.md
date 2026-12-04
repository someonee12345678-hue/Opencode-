# TOOLS C2a — structured extraction and agent graphs

FOR: Micah · FROM: OpenCode (deepseek-v4.1-flash-free) · ABOUT: GLiNER, NuExtract, LangExtract, LangGraph, Redefiner.
Checked **2026-12-04**. Repo metadata comes from the GitHub REST API (`/repos`, `/releases/latest`, `/commits`) and the Hugging Face model API; behavior comes from each project's own README/docs and each model card, unless a line says otherwise. **I ran none of these.** Every "it will help" is a hypothesis, not a measured result.

How to read: **Actions** means GitHub Actions, headless, no GPU unless stated. **Phone** means Termux on Android arm64. "Not found" means the README/docs I opened do not make the claim; it is not a claim that it fails. A pricing page that would not render is called out, not guessed.

| Link | Verdict | One line |
|---|---|---|
| [GLiNER](https://github.com/urchade/GLiNER) | **WINNER (fallback)** | Mature zero-shot NER with exact character offsets, CPU/ONNX; local and Apache-2.0. |
| [NuExtract](https://github.com/numindai/nuextract) | **IDEA** | Best for scanned forms via template-driven verbatim JSON, but the 4.5B model needs a GPU; copy the template idea. |
| [LangExtract](https://github.com/google/langextract) | **WINNER** | LLM extraction with exact source spans and an HTML review view; works on the free Gemini key or local Ollama. |
| [LangGraph](https://github.com/langchain-ai/langgraph) | **WINNER (trial)** | Turns the A-to-Z checker into explicit, resumable, reviewable steps. |
| [Redefiner](https://github.com/Jungroo-AI/redefiner) | **WINNER (trial)** | 0.8B CPU model that follows a plain-English legal rulebook and returns exact spans, offline. |

---

## 1. GLiNER — https://github.com/urchade/GLiNER

- **What it is.** A framework for training and deploying small named-entity-recognition (NER) models with zero-shot labels: pass a text and a list of entity types such as `["party", "date", "order_number", "rule_number", "case_citation"]`, with no task-specific training. It also covers relation extraction, PII detection, streaming NER and token classification. **License:** Apache-2.0 (the repo and the `gliner-community`/`urchade` model cards I checked are Apache-2.0). **How alive:** latest release `v0.2.30` (2026-11-02); last commit 2026-11-11; about 4.3k stars.
- **Where it can run.**
  - **Python:** `pip install gliner`, Python `>=3.10`, depends on `torch>=2.0`, `transformers`, `safetensors`. Extras add `onnxruntime`, `openvino`, GPU and serving. The README advertises CPU, INT8 quantization, `torch.compile` and ONNX export, and a Ray Serve layer for production.
  - **Self-host / Actions:** yes on CPU. A 0.2B model (e.g. `gliner_medium-v2.1` is about 195M parameters) fits a small CPU box; Actions CPU is enough for a test.
  - **Phone (Termux arm64):** **not found**. No Android/Termux claim, and the `torch` dependency is the hard part.
  - **Phone browser / hosted:** there is a free Hugging Face Space demo (`gliner_mediumv2.1`) that runs in a browser.
  - **Free-tier limits:** the project has no hosted paid API, so there is no official free-tier table to quote. The weights are free to download and run; the Space demo states no limits I could find. I did not guess.
- **How it would help UCLRCDE.** It returns **exact character offsets**: the docs show an entity dict with `'start': int` (start character) and `'end': int` (end character), plus text, label and score. That is the "tied to exact source text" requirement: software can slice the source at `[start:end]`, compare it to the extracted value, and reject a mismatch. Being small and local makes it a cheap first pass before an LLM: find candidate parties, dates, order numbers, rule numbers and citations, then run deterministic regex and CanLII checks. It can be fine-tuned on a small synthetic legal set if zero-shot misses. The ecosystem's PII models can also mask names before anything leaves the device, which fits "no real case files until encryption is decided."
- **Overlap.** Competes with Redefiner (local span extraction), NuExtract and LangExtract (structured extraction). It is the most mature local NER of the five. Complements LangExtract (GLiNER as cheap candidate finder, LangExtract as the grounded LLM pass) and LangGraph (a node). It does not run the A-to-Z procedure.
- **Privacy.** Inference is local; the text stays on the machine. Weights are downloaded once from Hugging Face and there is no hosted API in the loop. The Hugging Face Space demo is the exception: do not put case text there.
- **Blockers, each with a solution to try.**
  - **`torch` on Termux.** No official Android/Termux wheel found. **Solution:** run in Actions or a CPU server; use the ONNX export with `onnxruntime`, or the GLiNER.cpp / gline-rs ports; keep the phone as a client to a local server.
  - **Zero-shot legal accuracy is unverified.** Labels like "rule number" can be confused with "section number." **Solution:** define precise labels, test on 20–50 synthetic BC family-law paragraphs, and fine-tune on synthetic labels if needed.
  - **It labels spans but does not verify them.** **Solution:** always re-slice `text[start:end]` and check it against the source plus a rule/date/citation table before treating it as proof.
  - **Uni-encoder is good to about 50 types; bi-encoder scales.** **Solution:** keep the legal label set small, or use the bi-encoder/RelEx model when labels grow.
- **Verdict: WINNER (fallback).** It is the most established zero-shot span extractor with a real CPU/ONNX path; trial it as the fallback to Redefiner and as the local PII pre-filter.

---

## 2. NuExtract — https://github.com/numindai/nuextract

- **What it is.** NuExtract3 is a **4B vision-language model** for structured extraction: input text/images + a JSON template + optional instructions -> JSON, plus image-to-Markdown OCR. Older NuExtract 2.0 (2B/4B/8B) and 1.5 (0.5B/1.7B) do the same with smaller models. **License:** repo MIT; NuExtract3 weights Apache-2.0; NuExtract 2.0-2B and 1.5 are MIT; **NuExtract 2.0-4B is the Qwen Research License (non-commercial)** — flag this if that size is ever used. **How alive:** last commit 2026-08-17; no GitHub release; the NuExtract3 model card was last modified 2026-08-20 and has about 25.8k downloads.
- **Where it can run.**
  - **Python/serving:** the README documents a `vllm serve numind/NuExtract3 ...` OpenAI-compatible server, and a `transformers` path. NuExtract3 is 4.5B BF16; GGUF, W4A16, W8A8 and FP8 variants exist. A GPU is strongly expected for the 4B model; `NuExtract-2.0-2B-GGUF` can run through llama.cpp on CPU, and `NuExtract-1.5-tiny` is about 494M parameters.
  - **Self-host / Actions:** the small/GGUF versions yes; **Actions has no GPU**, so not the 4.5B. **Phone (Termux):** not claimed; a 2B GGUF is the only plausible route, and 4.5B is not practical.
  - **Hosted:** the NuExtract API/platform is "Usage-based access" (home page) with an enterprise "Talk to us" path; there is also a free Hugging Face Space demo.
  - **Free-tier limits:** the home page only says "Usage-based access." The `/pricing` page is a client-side app that returned **no readable price or limit without JavaScript**, and the Notion documentation returned only "Notion JavaScript must be enabled." I could not verify a free tier and will not guess. The self-hosted weights cost nothing under their licences.
- **How it would help UCLRCDE.** This is the one tool in the batch that reads a **scanned order or form**. The template can force exact copying with the `verbatim-string` type, and type the rest with `date`, `number`, `country`, `currency`, enums and arrays. A legal template could start: `{"court":"verbatim-string","parties":[{"name":"verbatim-string","role":["applicant","respondent"]}],"order_date":"date","order_number":"verbatim-string","rules":["verbatim-string"],"citations":["verbatim-string"]}`. Its template-generation mode can draft a schema from a plain-English request like "extract the key details from a BC family order," and document-to-Markdown turns a scan into text for the rest of the pipeline.
- **Overlap.** Competes with LangExtract (structured extraction) and GLiNER/Redefiner (entities). It is unique for image/scanned input and Markdown OCR, so it complements the text-only tools. No agent-graph overlap.
- **Privacy.** Self-hosted: the document stays local. The hosted API and Hugging Face Space send the document to NuMind/third-party servers — **do not send real case files**. The repo is explicitly built for "deployable privately"; use that path if adopted.
- **Blockers, each with a solution to try.**
  - **4.5B is too big for free CPU/phone.** **Solution:** use `NuExtract-2.0-2B-GGUF` or `NuExtract-1.5-tiny` for text, keep NuExtract3 for a GPU box, or copy the template idea into another free VLM.
  - **No character offsets.** The output is values, not spans. **Solution:** require `verbatim-string` for every legal field and verify by searching the source text/dictionary; reject any value not found verbatim.
  - **Licence differs by size.** `2.0-4B` is non-commercial. **Solution:** use NuExtract3 (Apache-2.0), 2.0-2B, or 1.5 (MIT); avoid 2.0-4B in a product.
  - **Hosted pricing unreadable.** **Solution:** self-host; do not budget on an unverified free tier.
- **Verdict: IDEA.** Keep the template-driven `verbatim-string` schema and the document-to-Markdown idea for scanned orders; do not adopt the 4.5B model into a free/phone pipeline yet.

---

## 3. LangExtract — https://github.com/google/langextract

- **What it is.** A Python library from Google that uses an LLM to extract structured information from long documents from a prompt plus few-shot examples, and maps **every extraction to its exact character span** in the source (`char_interval`). It saves JSONL and renders a self-contained interactive HTML visualization. **License:** Apache-2.0. **How alive:** latest release `v1.7.2` (2026-11-07); last commit 2026-12-01; about 39.5k stars.
- **Where it can run.**
  - **Python:** `pip install langextract`, Python `>=3.10`. The core dependencies are pure Python (`google-genai`, `requests`, `pandas`, `pydantic`, `numpy`; no `torch`). It supports Gemini, OpenAI (`langextract[openai]`), **any OpenAI-compatible endpoint** through `ModelConfig(provider="openai", base_url=...)` (which covers NVIDIA NIM and Groq), and local Ollama. There is a Docker path.
  - **Actions:** yes on CPU; it calls an API. **Phone (Termux):** likely, because it is pure Python; **no Android/Termux claim**, so test it. **Browser:** free Hugging Face Space demo.
  - **Free-tier limits:** Google's rate-limits page says "Rate limits are tied to the project's usage tier"; the **Free** tier qualification is "Active project or free trial; some projects need verification"; "Requests per day (RPD) quotas reset at midnight Pacific time"; and the exact per-model limits "can be viewed in Google AI Studio." The page does **not** state a Free-tier RPM/TPM/RPD number for the Gemini 3.5/3.1 Flash models; it points to AI Studio for those. (The only specific number I saw on that page was the **Tier 1** Batch API cap for Gemini 3.5 Flash-Lite: 10,000,000 enqueued tokens — not a Free-tier limit.) The README itself says "For large-scale or production use, a paid Gemini tier is suggested to increase throughput and avoid rate limits." Micah's Google AI Studio key is the free route; Groq/NIM through the OpenAI-compatible config are alternatives; Ollama is free and local.
- **How it would help UCLRCDE.** This is the closest fit to "pull facts tied to exact source text so software, not the AI, can verify them." The README says extractions that cannot be located in the source get `char_interval = None`, and shows filtering those out. So our verifier can: (1) require a non-null interval; (2) slice the source and compare; (3) run deterministic checks (rule number exists in a known table, date parses, citation exists in CanLII, citation not overruled). `output_schema` on Gemini/OpenAI can constrain enums for rule numbers. The JSONL is a reviewable "facts" artifact and the HTML visualization is a good phone-screen review of a long order. Long documents are chunked, processed in parallel (`max_workers`) and can take multiple passes (`extraction_passes`) for recall.
- **Overlap.** Competes with NuExtract (structured extraction) and GLiNER/Redefiner (entities). Complements all of them: use GLiNER/Redefiner for cheap local candidates, LangExtract when an LLM is needed, and LangGraph to sequence the verification steps. It does **not** check whether a citation is real or overruled; that stays our code.
- **Privacy.** A cloud Gemini/OpenAI call sends the document text to that provider — flag this for real case files. The Ollama path keeps it local and needs no key; the JSONL/HTML are local files. Per UCLRCDE's encryption rule, use cloud only for public or synthetic text until per-user encryption is decided.
- **Blockers, each with a solution to try.**
  - **Cloud privacy.** **Solution:** Ollama local for case files; cloud only for public/made-up documents.
  - **Free Gemini limits.** **Solution:** check AI Studio, use the Flash-Lite model, batch/chunk, or route to Groq/NIM via `ModelConfig`; fall back to local.
  - **Grounding proves the string occurs, not that the fact is true.** **Solution:** layer the rule-table and citation/overruled checks; never treat an extraction as proof.
  - **Schema guarantees differ by model.** **Solution:** validate the JSON after every call; use `output_schema` on Gemini and a validator for the others.
  - **Termux untested.** **Solution:** run in Actions first; the pure-Python deps make Termux plausible.
  - **No character offsets for ungrounded values.** **Solution:** drop extractions with `char_interval = None`.
- **Verdict: WINNER.** It is the exact "source-grounded facts" primitive UCLRCDE needs, free with the Google key or local Ollama, and its JSONL/HTML output is reviewable.

---

## 4. LangGraph — https://github.com/langchain-ai/langgraph

- **What it is.** A low-level Python/JS library for stateful, long-running agents as a graph of nodes and edges, with durable execution (resume after failure), human-in-the-loop interrupts and short/long-term memory. It is not a model and not an extractor. **License:** MIT. **How alive:** latest release `1.2.25` (2026-12-01); last commit 2026-12-04; about 45.8k stars.
- **Where it can run.**
  - **Python:** `pip install -U langgraph`, Python `>=3.11`; pure-Python deps (`langchain-core`, `pydantic`, `xxhash`, checkpoint packages). No model or API key is needed to run the library. Checkpointers exist for SQLite and Postgres. A JS/TS version is available.
  - **Actions:** yes. **Phone (Termux):** plausible (pure Python) but **no Android/Termux claim**. **Self-host:** yes, local; **LangSmith is optional** for tracing/deployment.
  - **Free-tier / pricing:** the library is free under MIT. The optional LangSmith product's pricing page says Developer "$0 / seat per month then pay as you go" with "Up to 5k base traces / mo"; Plus "$39 / seat per month" with "Up to 10k base traces / mo"; Enterprise "Custom pricing." The library does not require LangSmith.
- **How it would help UCLRCDE.** Model the **A-to-Z procedure checker** as explicit steps: `intake -> load_global_rules -> extract_facts -> validate_rule_numbers -> validate_dates -> validate_citations_exist -> check_citation_overruled -> compose_steps -> save_memory`. Each node is a small, code-reviewed function; the graph makes the order and hand-offs visible; the checkpointer lets a long procedure resume and every step is auditable. Human-in-the-loop interrupts fit "a person confirms before the checker says a rule is satisfied." APCCS could use the same pattern to make the provider ladder (`NVIDIA -> Groq -> Zen`) an explicit graph with retries, and the research library could use a graph to run "search -> card -> verify" reproducibly. This is "plain, reviewable steps," not an AI deciding the procedure.
- **Overlap.** Not an extraction tool: it wraps GLiNER/NuExtract/LangExtract/Redefiner as nodes. It competes with a hand-written Python state machine, Superpowers' execution plans and the runner's own orchestration; it is heavier than a simple `if` chain. It complements the verifier and memory goals. LangSmith competes with our own logs.
- **Privacy.** The library and checkpoints are local; with SQLite the case state stays on the machine. LangSmith cloud tracing/deployment would send state and prompts to LangChain's servers — avoid it or self-host for case files.
- **Blockers, each with a solution to try.**
  - **It is only a framework; it does not make the legal checks correct.** **Solution:** write the rule/date/citation checks as plain functions first, then wire them into nodes; keep the graph small.
  - **Python `>=3.11` and extra deps.** **Solution:** pin versions in a lockfile; test in Actions; Termux is a later test.
  - **Framework learning curve for a phone-first solo builder.** **Solution:** copy only the "typed state + explicit node + checkpointer" pattern; a 100-line state machine may be enough for v1.
  - **LangSmith temptation.** **Solution:** no tracing by default; use `langgraph-checkpoint-sqlite` and local logs.
- **Verdict: WINNER (trial).** It is the direct, reviewable shape for the A-to-Z procedure checker, with a free MIT library and local checkpoints; trial one small graph before adopting it broadly.

---

## 5. Redefiner — https://github.com/Jungroo-AI/redefiner

- **What it is.** An open **0.8B model** that extracts entity spans by following a **plain-English rulebook** (types, descriptions, precedence rules, never-extract rules) instead of retraining. It is non-generative: it marks spans and never writes new text, and returns exact character offsets and a confidence. It also has a label mode for spans you already have and a PII-redaction mode. **License:** Apache-2.0 for the code and the weights. **How alive:** package `v1.0.11` (2026-11-24); last commit 2026-11-25; the weights were last modified 2026-11-25; about 10 GitHub stars, so it is **new**.
- **Where it can run.**
  - **Python:** `pip install redefiner`, Python `>=3.10`; depends on `torch>=2.9` and `transformers`. CPU or NVIDIA GPU. 0.8B, one 0.77 GB int8 file, about 2–2.6 GB peak; the README reports 0.4–0.7 s per sentence on a 4-core CPU, offline once downloaded. Python API and a local HTTP server (`redefiner serve`), plus spaCy/Presidio/LangChain/LlamaIndex integrations.
  - **Self-host / Actions:** yes on CPU; the README's own Linux 4-core numbers make Actions realistic. **Phone (Termux):** **not claimed**; CPU-only and small enough to try, but `torch>=2.9` is the risk. No hosted service is needed; weights are on Hugging Face.
  - **Free-tier limits:** no hosted API and no fee; Apache-2.0 code and weights. There is no limit table to quote.
- **How it would help UCLRCDE.** This is the best conceptual match for UCLRCDE's "global rules injected" plus "software-checked proof": the rulebook is a **plain-English, reviewable file in the repo** (e.g. `PARTY`, `DATE`, `ORDER_NUMBER`, `RULE_NUMBER`, `CASE_CITATION`, with precedence rules such as "a neutral citation starts with the year and court code"). It returns `start`, `end`, `text`, `label` and `confidence`, so software can slice the source and verify. Because it is non-generative, **it cannot invent a citation or a date**; it can only mark text that exists. It runs offline on CPU with no API keys, which fits Micah's phone/free-server and privacy constraints. `redefiner-pii` can mask names before anything reaches a cloud model, which fits the "no real case files until encryption" rule. Label mode can type spans a regex already found (e.g. citation patterns), combining deterministic search with the model's label.
- **Overlap.** Directly competes with GLiNER (both local span NER). Redefiner's plain-English rulebook is closer to our "rules" model; GLiNER is more mature and has ONNX/bi-encoder/multilingual. It overlaps NuExtract/LangExtract for extraction; complements LangExtract (local rulebook pass first, grounded LLM pass second) and LangGraph (a node). Its "rulebook" is different from UCLRCDE's global prompt rules: this one constrains extraction, not generation.
- **Privacy.** Fully local/offline after the one-time weight download; no text leaves the machine. The local HTTP server has **no authentication** per the README, so keep it on `127.0.0.1` behind a proxy. This is the best privacy profile in the batch.
- **Blockers, each with a solution to try.**
  - **New project, small community, self-reported benchmarks.** **Solution:** pin `v1.0.11`, test on 20–50 synthetic BC family-law paragraphs, and keep a fallback (GLiNER).
  - **`torch>=2.9`/transformers is heavy for Termux.** **Solution:** run on a CPU server/Actions first; only then try Termux; if `torch` fails, use the HTTP server on a small VPS.
  - **English only.** **Solution:** BC family-law text is mostly English; for French, use a multilingual tool (GLiNER).
  - **16-token default span cap (64 for PII).** Citation and order numbers are short; for long strings set `max_span_tokens`.
  - **Rules that fight a strong prior are ignored, and it can miss/mislabel.** **Solution:** write precise descriptions and precedence rules; treat confidence as a score, not proof; always verify with software.
  - **The rulebook is not a legal authority.** **Solution:** keep the actual rule text and dates in a software table; the rulebook only guides extraction.
- **Verdict: WINNER (trial).** It is the closest to UCLRCDE's plain-English, offline, source-span philosophy; trial it on synthetic legal text with a small rulebook before relying on it.

---

## Best of this batch

1. For source-grounded facts from text, start with **LangExtract** (exact `char_interval`, free Gemini key or local Ollama, JSONL/HTML review).
2. For offline, rule-driven spans with no API key, trial **Redefiner** (0.8B CPU, exact offsets, plain-English rulebook); keep **GLiNER** as the mature ONNX/fallback and PII pre-filter.
3. For the A-to-Z procedure checker, trial **LangGraph** as a small, explicit, resumable node graph; it orchestrates, it does not verify.
4. For scanned orders and forms, copy **NuExtract**'s `verbatim-string` template plus document-to-Markdown idea; use the 2B GGUF or a free VLM rather than the 4.5B model on a phone.
5. Nothing here replaces deterministic verification: re-slice every extraction at its offsets and check it against a rule/date/citation table before UCLRCDE treats it as proof.

---

## Sources — pages opened (2026-12-04)

**Repo metadata (GitHub REST API):** `/repos`, `/releases/latest`, `/commits` for `urchade/GLiNER`, `numindai/nuextract`, `google/langextract`, `langchain-ai/langgraph`, `Jungroo-AI/redefiner`.

**Model cards (Hugging Face API):** `gliner-community/gliner_small-v2.5`, `urchade/gliner_medium-v2.1`, `numind/NuExtract3`, `numind/NuExtract-2.0-2B`, `numind/NuExtract-1.5-tiny`, `jungroo-ai/redefiner-0.8b`, `jungroo-ai/redefiner-pii`.

**READMEs/docs opened:**
- GLiNER: repo `README.md`; usage docs `urchade.github.io/GLiNER/usage.html` (the entity dict with `start`/`end`); `pyproject.toml`.
- NuExtract: repo `README.md`; NuExtract 2.0-2B model card; `nuextract.ai` home.
- LangExtract: repo `README.md`; `pyproject.toml`.
- LangGraph: repo `README.md`; `libs/langgraph/pyproject.toml`; LangChain/LangSmith pricing page.
- Redefiner: repo `README.md`; `pyproject.toml`.

**Official limits/pricing pages opened:**
- Google Gemini API rate limits: `ai.google.dev/gemini-api/docs/rate-limits` (Free-tier qualification, RPD reset, per-model limits in AI Studio; the Gemini 3.5 Flash-Lite 10,000,000 figure is a **Tier 1** Batch API enqueued-token cap, not a Free-tier limit).
- LangChain/LangSmith pricing: Developer $0/seat with 5k base traces/mo; Plus $39/seat with 10k base traces/mo; Enterprise custom.

**Pages tried but could not read (not guessed):**
- `nuextract.ai/pricing` and `nuextract.ai/pricing/` are a client-side app; they returned no price or limit text without JavaScript.
- `documentation.nuextract.ai` is a Notion page that returned only "Notion JavaScript must be enabled."

**Left unverified:**
- Any run in GitHub Actions or Termux.
- The legal extraction accuracy of GLiNER, NuExtract, LangExtract and Redefiner on BC family-law text.
- The current per-model Gemini free-tier RPM/TPM/RPD (visible only in AI Studio).
- Whether NuExtract's hosted API has a free tier; the pricing page would not render.
- Whether LangExtract or LangGraph installs cleanly in Termux.
- Every quality or cost claim here is a hypothesis until measured.

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this, and no new paid account is required. If you want one trial, tap [LangExtract](https://github.com/google/langextract) for the source-grounded pass or [Redefiner](https://github.com/Jungroo-AI/redefiner) for the offline rulebook pass, and tell Claude which one to put behind a small synthetic-order test. If you want the checker skeleton, tap [LangGraph](https://github.com/langchain-ai/langgraph) and ask Claude for one small, local, resumable graph.
