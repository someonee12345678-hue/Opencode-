# DeepSeek research for #502: DeepSeek check D3: T2 memory and RAG, strong-fit tools part 1 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 233,520

## Source pages

- https://github.com/AbdullahAssi/triage-rag
- https://github.com/Apexlify/vaultweaver
- https://github.com/banalasaisathwik/memory-layer
- https://github.com/bazarbayevabylay/agent-memkit
- https://github.com/deepset-ai/haystack
- https://github.com/dromologue/dromo2
- https://github.com/grpcer/ownmem
- https://github.com/linellazatin/nanomneme
- https://github.com/majiayu000/remem
- https://github.com/munch2u-a11y/FP-AMB
- https://github.com/neat-technologies/neat

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

I'll go through each source in turn, using only what the GitHub API facts and page text show.

---

**1. AbdullahAssi/triage-rag**
- Link: https://github.com/AbdullahAssi/triage-rag
- Last commit: 2026-11-14T06:41:02Z (GitHub API facts, read 2026-12-13)
- Latest release: none published
- Archived: no
- (Page shows "22 Commits" but no dates.)

**2. Apexlify/vaultweaver**
- Link: https://github.com/Apexlify/vaultweaver
- Last commit: 2026-04-07T16:26:55Z (GitHub API facts, read 2026-12-13)
- Latest release: v1.0.0 published 2026-04-07T15:09:46Z
- Archived: no
- (Page shows "6 Commits"; no commit dates.)

**3. banalasaisathwik/memory-layer**
- Link: https://github.com/banalasaisathwik/memory-layer
- Last commit: 2026-09-07T11:12:40Z (GitHub API facts, read 2026-12-13)
- Latest release: none published
- Archived: no
- (Page shows "23 Commits"; no dates.)

**4. bazarbayevabylay/agent-memkit**
- Link: https://github.com/bazarbayevabylay/agent-memkit
- Last commit: 2026-10-18T18:03:52Z (GitHub API facts, read 2026-12-13)
- Latest release: none published (the README references tagging "v1.0.0" as an install pin, but no release is published per the API)
- Archived: no
- (Page shows "1 Commit"; no dates.)

**5. deepset-ai/haystack**
- Link: https://github.com/deepset-ai/haystack
- Last commit: 2026-12-11T15:25:35Z (GitHub API facts, read 2026-12-13)
- Latest release: v3.6.0 published 2026-12-10T15:04:44Z
- Archived: no
- (Page shows "7,091 Commits"; no dates.)

**6. dromologue/dromo2**
- Link: https://github.com/dromologue/dromo2
- Last commit: 2026-01-25T10:41:53Z (GitHub API facts, read 2026-12-13; note last push was 2026-09-20T22:04:26Z)
- Latest release: none published
- Archived: no
- (Page shows "11 Commits"; no dates.)

**7. grpcer/ownmem**
- Link: https://github.com/grpcer/ownmem
- Last commit: 2026-12-05T13:19:41Z (GitHub API facts, read 2026-12-13)
- Latest release: v0.9.0 published 2026-12-05T13:20:14Z
- Archived: no
- (Page shows "42 Commits"; no dates.)

**8. linellazatin/nanomneme**
- Link: https://github.com/linellazatin/nanomneme
- Last commit: 2026-12-11T04:24:59Z (GitHub API facts, read 2026-12-13)
- Latest release: v0.12.2 published 2026-12-11T04:32:13Z (page also shows "v0.12.2" heading in README)
- Archived: no
- (Page shows "411 Commits"; no dates.)

**9. majiayu000/remem**
- Link: https://github.com/majiayu000/remem
- Last commit: 2026-12-10T18:01:49Z (GitHub API facts, read 2026-12-13)
- Latest release: v0.7.18 published 2026-12-07T11:06:12Z
- Archived: no
- (Page shows "1,908 Commits"; no dates.)

**10. munch2u-a11y/FP-AMB**
- Link: https://github.com/munch2u-a11y/FP-AMB
- Last commit: 2026-08-27T23:54:02Z (GitHub API facts, read 2026-12-13)
- Latest release: none published
- Archived: no
- (Page shows "24 Commits"; no dates.)

**11. neat-technologies/neat**
- Link: https://github.com/neat-technologies/neat
- Last commit: 2026-12-13T01:39:06Z (GitHub API facts, read 2026-12-13)
- Latest release: v0.12.6 published 2026-12-12T02:53:56Z
- Archived: no
- (Page shows "1,171 Commits"; no dates. The README itself contains no explicit maintenance date.)

---

**Note on what is NOT CHECKED:** The per-commit dates on the repository web pages are not shown in the provided page text (only commit counts), so I used the GitHub API facts, which explicitly give "last commit on default branch" and "latest release" dates. "Archived: no" for every repo is from the API facts. Nothing here is guessed.


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

Licences by page, per what each source page itself shows:

| Tool | Licence shown on page | Where it appears |
|---|---|---|
| **AbdullahAssi/triage-rag** — https://github.com/AbdullahAssi/triage-rag | **None shown** — no licence label in the Resources sidebar, no LICENSE file in the file listing, and the API facts list no SPDX licence. So: not permissive, not copyleft; nothing stated. | Sidebar shows "Readme / Activity" only; file tree has no LICENSE. |
| **Apexlify/vaultweaver** — https://github.com/Apexlify/vaultweaver | **Permissive: MIT** | Sidebar "MIT license"; repo tree includes `LICENSE`; file tree comment "`LICENSE` MIT"; no separate licence section in README. |
| **banalasaisathwik/memory-layer** — https://github.com/banalasaisathwik/memory-layer | **Permissive: MIT** | Sidebar "MIT license"; README has a "License — MIT" section; `LICENSE` file listed. |
| **bazarbayevabylay/agent-memkit** — https://github.com/bazarbayevabylay/agent-memkit | **Permissive: MIT** | Sidebar "MIT license"; README "License MIT © 2026 bazarbayevabylay"; `LICENSE` listed. |
| **deepset-ai/haystack** — https://github.com/deepset-ai/haystack | **Permissive: Apache-2.0** | Sidebar "Apache-2.0, License licenses found"; tree includes `LICENSE`, `license-header.txt`, `licenserc.toml`; no licence statement in README body. |
| **dromologue/dromo2** — https://github.com/dromologue/dromo2 | **Conflicting: page README says MIT, but nothing else on the page confirms it.** The sidebar shows only "Readme / Activity" (no licence label), the file tree lists **no LICENSE file**, and the API facts say no SPDX licence. The README's last line is "License MIT". So: MIT claimed in README text, otherwise no licence shown. | README "License — MIT"; sidebar and file tree: none. |
| **grpcer/ownmem** — https://github.com/grpcer/ownmem | **Permissive: Apache-2.0** | Sidebar "Apache-2.0 license"; tree includes `LICENSE` and `NOTICE`; README "License — Apache-2.0" with a link to the Apache licence text. |
| **linellazatin/nanomneme** — https://github.com/linellazatin/nanomneme | **Permissive: MIT** | Sidebar "MIT license"; `LICENSE` file listed. (No licence section in the README body.) |
| **majiayu000/remem** — https://github.com/majiayu000/remem | **Permissive: MIT** | Sidebar "MIT license"; `LICENSE` listed; README ends "License — MIT". |
| **munch2u-a11y/FP-AMB** — https://github.com/munch2u-a11y/FP-AMB | **Permissive: MIT** | Sidebar "MIT license"; tree includes `LICENSE`; README "Licensed under the MIT License" with "LICENSE # MIT License" in the structure diagram. |
| **neat-technologies/neat** — https://github.com/neat-technologies/neat | **Permissive: Apache-2.0** | Sidebar "Apache-2.0 license"; `LICENSE` listed; README "License — Apache 2.0. See LICENSE." |

Notes:
- No page shows a copyleft licence (GPL/AGPL) or "something else" (e.g. unlicense, CC).
- Two pages are worth flagging as source-ambiguous: **triage-rag** shows no licence at all (so "none"), and **dromo2** shows MIT in the README text only, while its sidebar, file list and API facts show no licence ("not checked" for the actual licence file — the page does not show one).
- All dates: these are the pages as read on **2026-12-13** per the API facts header; the pages themselves do not carry a separate publication date for the licence line.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

## Answer

**Short answer: NOT CHECKED — no single source page tells you both things for all tools, and for most tools neither claim is supported.**

Here is what each page actually says, claim by claim.

---

### 1. triage-rag — https://github.com/AbdullahAssi/triage-rag
- **Windows:** The Quickstart shows a Windows activation path: `.venv\Scripts\activate  # Windows; source .venv/bin/activate on Unix`. So a Windows workflow is shown. It also mentions a Dockerfile and Vercel deploy, but no explicit "Windows supported" statement beyond that quickstart line.
- **OpenAI-compatible endpoint / local Ollama / Copilot:** **NOT CHECKED.** The page says providers are "Claude (Anthropic SDK) and OpenAI (Responses API) … behind the same LLM protocol," with `RAG_LLM_PROVIDER=anthropic|openai`. That is the **OpenAI Responses API**, not an OpenAI-compatible base-URL endpoint. There is **no mention of Ollama, a base URL, or GitHub Copilot** anywhere on the page.
- **Date:** API facts read 2026-12-13; last commit 2026-11-14T06:41:02Z.

### 2. vaultweaver — https://github.com/Apexlify/vaultweaver
- **Windows:** **NOT CHECKED.** The page shows only `bash install.sh` and Unix-style paths (`~/.claude/skills/...`). No Windows instructions, and no OS-support statement either way.
- **OpenAI-compatible / Ollama / Copilot:** **NOT CHECKED.** It is a **Claude Code skill**; the LLM column in its command table is entirely Claude. BM25 search is explicitly "no LLM, no API calls." No OpenAI-compatible endpoint, Ollama, or Copilot mention.
- **Date:** API facts read 2026-12-13; last commit 2026-04-07T16:26:55Z; release v1.0.0 published 2026-04-07T15:09:46Z.

### 3. memory-layer (meminfra) — https://github.com/banalasaisathwik/memory-layer
- **Windows:** **NOT CHECKED.** No OS statement on the page; install is `pip install meminfra` plus PostgreSQL and `meminfra migrate`.
- **OpenAI-compatible / Ollama / Copilot:** **NOT CHECKED.** The page says to "Configure LLM and embedding providers independently with the `LLM_*` and `EMBEDDING_*` environment variables" — but it never lists which providers, and never says OpenAI-compatible, Ollama, or Copilot.
- **Date:** API facts read 2026-12-13; last commit 2026-09-07T11:12:40Z.

### 4. agent-memkit — https://github.com/bazarbayevabylay/agent-memkit
- **Windows:** **NOT CHECKED.** Requirements are "Claude Code 2.1.139 or later and python3 3.9+ on PATH." No OS list; install is via `claude plugin marketplace add`.
- **OpenAI-compatible / Ollama / Copilot:** **NOT CHECKED — and effectively out of scope.** It is a read-only linter (Python stdlib CLI); it makes no model calls at all. It only *detects* leaked "OpenAI/Anthropic … tokens" as rule R9. No endpoint/Ollama/Copilot support.
- **Date:** API facts read 2026-12-13; last commit 2026-10-18T18:03:52Z.

### 5. Haystack — https://github.com/deepset-ai/haystack
- **Windows:** **NOT CHECKED.** Installation is `pip install haystack-ai` (plus Docker images) with no OS claim.
- **OpenAI-compatible endpoint:** Partially supported, but **only via a separate tool.** The page states Hayhooks "also supports OpenAI-compatible chat completion endpoints and works with chat UIs like open-webui." Haystack itself is described as "Model- and vendor-agnostic," integrating with "OpenAI, Mistral, Anthropic, Cohere, Hugging Face, Google, Azure OpenAI, AWS Bedrock, **local models**, and many others."
- **Ollama:** **NOT CHECKED** by name — no Ollama mention; only "local models" generically.
- **GitHub Copilot:** **NOT CHECKED** — not mentioned.
- **Date:** API facts read 2026-12-13; latest release v3.6.0 published 2026-12-10T15:04:44Z.

### 6. dromo2 — https://github.com/dromologue/dromo2
- **Windows:** **NOT CHECKED.** Setup is `./scripts/setup.sh`, prerequisites "SWI-Prolog 8.0+, jq and curl" — Unix-shaped, no Windows statement.
- **LLM choice:** The setup wizard lets you "choose an LLM (Claude, GPT, Ollama, or custom)," and the provider table lists **Ollama / llama3 with no API key**. However, the page only documents an **API key** per provider (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `CUSTOM_API_KEY`) and says nothing about an OpenAI-compatible base URL.
- **GitHub Copilot:** **NOT CHECKED** — not mentioned.
- **Date:** API facts read 2026-12-13; last commit 2026-01-25T10:41:53Z.

### 7. ownmem — https://github.com/grpcer/ownmem
- **Windows:** **NOT CHECKED.** Requires "Node.js 20.6 or newer"; no OS statement.
- **OpenAI-compatible / Ollama / Copilot:** **No, per the page.** "Local by default. Ranking reads repository files and local snapshots only: **no LLM call, no network request, no retrieval API bill**." Its hosts are Claude Code, Codex, Cursor, Gemini CLI, Grok CLI — Copilot is not listed.
- **Date:** API facts read 2026-12-13; last commit 2026-12-05T13:19:41Z; v0.9.0 published 2026-12-05T13:20:14Z.

### 8. nanomneme — https://github.com/linellazatin/nanomneme
- **Windows:** **Explicitly disclaimed for one adapter.** Under the Codex adapter: "**Windows support is not claimed.**" No other OS statement appears.
- **OpenAI-compatible / Ollama / Copilot:** **No.** "The core is local and works without an LLM, embeddings, vector databases, servers, or required network services" and "no required LLM calls." Hosts are Pi, Claude Code, Codex, OpenCode; Copilot is not mentioned.
- **Date:** API facts read 2026-12-13; last commit 2026-12-11T04:24:59Z; v0.12.2 published 2026-12-11T04:32:13Z.

### 9. remem — https://github.com/majiayu000/remem
- **Windows:** **Supported, per the page.** The host-support table lists "Windows — Supported / Supported / Not supported" across Claude Code, Codex CLI, Cursor v1. Note the installed-hook features are harness- and OS-dependent.
- **OpenAI-compatible / Ollama / Copilot:** **NOT CHECKED.** The page mentions a model configuration surface (`remem model current`, `remem config show`, "auto embedding mode stays local unless a remem-specific API key is selected"), but it never states an OpenAI-compatible base URL, Ollama, or GitHub Copilot. Hosts named are Claude Code, Codex CLI, Cursor.
- **Date:** API facts read 2026-12-13; last commit 2026-12-10T18:01:49Z; v0.7.18 published 2026-12-07T11:06:12Z.

### 10. FP-AMB — https://github.com/munch2u-a11y/FP-AMB
- **Windows:** **NOT CHECKED.** No OS statement; quickstart is `pip install -e .`.
- **OpenAI-compatible / Ollama:** Partially. The CLI documents `--ollama-url URL : Local/remote LLM API endpoint for Ollama, llama.cpp, vLLM, LM Studio, etc.` (default `http://localhost:11434/api/generate`). That is an endpoint option, but it is described as an **Ollama/llama.cpp/vLLM endpoint**, not as "OpenAI-compatible," and it is used for the Category-10 agentic eval and `--llm` mode.
- **GitHub Copilot:** **NOT CHECKED** — not mentioned.
- **Date:** API facts read 2026-12-13; last commit 2026-08-27T23:54:02Z.

### 11. Neat — https://github.com/neat-technologies/neat
- **Windows:** **Supported, with a caveat stated on the page.** "On Windows, use the `neat` command, not `npx neat.is`… npm generates a shim literally named `neat.is`, and Windows won't execute a `.is` file." It gives the `npm i -g neat.is` workaround.
- **OpenAI-compatible / Ollama / Copilot:** **No, per the page.** "**No LLM anywhere in the product.**" It is an MCP server plus CLI. Copilot is not mentioned.
- **Date:** API facts read 2026-12-13; last commit 2026-12-13T01:39:06Z; v0.12.6 published 2026-12-12T02:53:56Z.

---

## Summary table (only what the pages support)

| Tool | Windows? | OpenAI-compatible endpoint / Ollama / Copilot? |
|---|---|---|
| triage-rag | Windows activate line shown (no formal claim) | OpenAI **Responses API** only; no base-URL, Ollama, or Copilot — **NOT CHECKED** |
| vaultweaver | NOT CHECKED | Claude Code skill; BM25 has no LLM — **NOT CHECKED** |
| memory-layer | NOT CHECKED | Configurable `LLM_*`, providers unnamed — **NOT CHECKED** |
| agent-memkit | NOT CHECKED | No model calls at all |
| Haystack | NOT CHECKED | OpenAI-compatible **via Hayhooks**; "local models" generic; Ollama/Copilot **NOT CHECKED** |
| dromo2 | NOT CHECKED | Ollama listed as a provider choice; base URL **NOT CHECKED**; Copilot **NOT CHECKED** |
| ownmem | NOT CHECKED | Explicitly no LLM/network — **No** |
| nanomneme | "Windows support is not claimed" (Codex adapter) | Explicitly no required LLM — **No** |
| remem | **Supported** (table) | **NOT CHECKED** |
| FP-AMB | NOT CHECKED | `--ollama-url` for Ollama/llama.cpp/vLLM; "OpenAI-compatible" not stated; Copilot **NOT CHECKED** |
| Neat | **Supported** (with `npx neat.is` caveat) | "No LLM anywhere in the product" — **No** |

## Where the pages do not answer
- **"Each tool runs on Windows"** — only remem and Neat affirmatively state Windows support; nanomneme explicitly declines it for its Codex adapter. For the other eight, Windows is **NOT CHECKED** because the pages contain no OS-support statement (a Unix-style `install.sh` or `pip install` is not a Windows claim).
- **"Can talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it"** — **no page mentions GitHub Copilot as a driver for any of these tools**, and **no page describes an "OpenAI-compatible base URL" setting** except Haystack, and that is through Hayhooks (a separate repo/tool), not Haystack core. Ollama appears by name only in dromo2 (provider choice) and FP-AMB (`--ollama-url`). Everything else is **NOT CHECKED**.

One general note on dates: the API facts were read **2026-12-13**, per the supplied block; the README page text itself carries no independent date stamp.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

## What each tool claims, and what evidence the page shows

**1. triage-rag** — https://github.com/AbdullahAssi/triage-rag (GitHub API facts read 2026-12-13; last commit 2026-11-14)
- **Claims:** Adaptive RAG on LangGraph that routes questions by complexity, does hybrid (dense + BM25/RRF) retrieval, grades retrieval and its own answers, and measures itself with an eval harness.
- **Evidence:** Yes, it does show measured numbers. The README reports pass-rate progression from **71% → 93% → 96% → 100%** on a golden set (runs 1–5 used 28 scored questions; run 6 used 30 questions, 29 scored offline). It also cites a specific sub-metric: "right source kept" went 79% → 100% with chunk packing, and comparisons 40% → 100% with hybrid search. It is candid about limits: "The LLM judge still rates 12 of 28 judged answers only 'partial'"; a 1–2 case difference is "within noise"; and the judge is "the same model being graded (self-grading bias)."
- **Caveat:** These are self-run numbers on a private corpus (a company website), not independently verified, and the README also says the OpenAI-embedding re-run gave "same 100% pass rate."

**2. vaultweaver** — https://github.com/Apexlify/vaultweaver (API facts read 2026-12-13; last commit 2026-04-07; release v1.0.0)
- **Claims:** Claude Code skill that compiles raw sources into an Obsidian-compatible markdown wiki with auto-ingest, concept/entity extraction, BM25 search (local `search.py`), lint/drift checks, and hooks.
- **Evidence:** Claims only. The page describes mechanisms and workflows but shows **no benchmarks, no test results, and no measured numbers**. Statements like "Your 20th paper is 10x more valuable than your 1st" are assertions, not measurements. The "Why Not RAG?" table is qualitative comparison, not evidence.

**3. memory-layer (meminfra)** — https://github.com/banalasaisathwik/memory-layer (API facts read 2026-12-13; last commit 2026-09-07)
- **Claims:** Python library for durable, user-scoped long-term memory with deterministic ADD/NOOP/SUPERSEDE lifecycle, hybrid retrieval (structured + BM25 + FAISS fused by discounted agreement), provenance, and evaluation.
- **Evidence:** Yes, real measured benchmarks with a stated protocol. Internal baseline vs. meminfra 0.2.0 candidate: **Hit@5 0.457 → 0.657, Recall@5 0.426 → 0.618, MRR 0.376 → 0.544**, protocol "LoCoMo · conv-30 · 19 sessions · 369 turns · 105 QA · k=5." It also reports two ablations and is honest that QueryIntent showed **no metric change** (0.657/0.618/0.544 both on and off) and that the write-path ablation is "diagnostic evidence rather than the primary public benchmark comparison" (old write failed 5/19 sessions).

**4. agent-memkit** — https://github.com/bazarbayevabylay/agent-memkit (API facts read 2026-12-13; last commit 2026-10-18)
- **Claims:** Read-only linter for AI agent file memory (MEMORY.md + notes): index size limits (200 lines/25 KB), broken links, frontmatter, secrets, and PII (KZ IIN, phone, email); ships as a Claude Code plugin with hooks plus a Python stdlib CLI.
- **Evidence:** Claims plus a worked example, but **no benchmarks or measured aggregate numbers**. It shows a concrete sample CLI output (4 errors, 1 warning on an example file) and a rule table — demonstrative, not a quantified evaluation. Tests exist (`python3 -m unittest discover -s tests -v`) but no results are reported on the page.

**5. haystack** — https://github.com/deepset-ai/haystack (API facts read 2026-12-13; last commit 2026-12-11; release v3.6.0, 27.2k stars)
- **Claims:** Open-source AI orchestration framework for building production-ready LLM apps — modular pipelines, agents, retrieval/routing/memory/generation, model- and vendor-agnostic.
- **Evidence:** Claims and adoption indicators only. The page lists **organizations using Haystack** (Apple, Meta, Databricks, NVIDIA, Intel, Airbus, LEGO, Netflix, etc.) as social proof, but the README shows **no benchmarks, test numbers, or measured performance figures**. Adoption is not a quality benchmark.

**6. dromo2** — https://github.com/dromologue/dromo2 (API facts read 2026-12-13; last commit 2026-01-25)
- **Claims:** Self-observing agent maintaining a Prolog knowledge graph linking requirements → code → tests, with queries for untested requirements, orphans, coverage, and impact.
- **Evidence:** Claims only. The page describes commands and query outputs (`query_untested(R)`, etc.) but shows **no benchmarks, tests, or measured numbers**. Note the stated license "MIT" in the page footer, though the API facts say no SPDX licence is listed.

**7. ownmem** — https://github.com/grpcer/ownmem (API facts read 2026-12-13; last commit 2026-12-05; release v0.9.0; 430 stars)
- **Claims:** Git-native, local-first, deterministic memory for AI coding agents; five deterministic retrieval lanes fused locally; four gates, three delivery tiers (quote / pointers / abstention); no model or network call for recall.
- **Evidence:** Mostly claims, but it points to measurement: "Net-zero growth … **Measured on the locked CC0 corpus in this repository. Reproduce it in a clone with `npm run benchmark`**," and mentions an ablation curve and evaluation harness. **The page itself does not print the benchmark numbers** — it says reproduce them locally, so the actual figures are NOT CHECKED (not shown on this page).

**8. nanomneme** — https://github.com/linellazatin/nanomneme (API facts read 2026-12-13; last commit 2026-12-11; release v0.12.2)
- **Claims:** Small deterministic SQLite core for coding-agent memory (FTS5/BM25 retrieval, 4Rs lifecycle, thin adapters for Pi/Claude Code/OpenCode/Codex, optional MCP, workbench UI).
- **Evidence:** Mostly claims. It references "measured improvements and limits" for v0.10.0 and describes CI/test matrices (Node compatibility, Playwright browser tests, OpenCode matrix), but **the page does not print the measured performance numbers** — so the specific figures are NOT CHECKED (not displayed here).

**9. remem** — https://github.com/majiayu000/remem (API facts read 2026-12-13; last commit 2026-12-10; release v0.7.18; 35 stars)
- **Claims:** Local-first persistent memory for Claude Code & Codex CLI — Rust CLI, hooks, MCP server, SQLCipher/SQLite, "auditable recall."
- **Evidence:** It has a checked-in evaluation suite (`cargo run -- bench verify --root eval/public`) but is explicitly honest that it does **not** support a public benchmark claim: the report "is deliberately labeled `directional_only_no_public_claim`," and "README claims intentionally exclude unsealed local metrics that have no checked-in report." So: real eval infrastructure, but **no public benchmark numbers claimed** on the page.

**10. FP-AMB** — https://github.com/munch2u-a11y/FP-AMB (API facts read 2026-12-13; last commit 2026-08-27)
- **Claims:** Framework-agnostic first-person agent-memory benchmark — 10 categories over ~512,889 tokens / 679 turns / 60 sessions, dynamic answer keys, tool-use eval, visual scorecards.
- **Evidence:** Yes, it reports measured provider results on a 262-item exam: **TF-IDF baseline 69.7% (3.1 ms, 85.0 pts/1k tok); real mRAG 66.6% (4,534 ms, 93.9 pts/1k tok); real MemPalace 36.1% (178 ms, 84.7 pts/1k tok)**, described as "real, unedited full-LLM-generation runs." Note the page's own caveat that screenshot assets "predate the v7.0 rescore" while "the run itself is current."

**11. neat** — https://github.com/neat-technologies/neat (API facts read 2026-12-13; last commit 2026-12-13; release v0.12.6; 34 stars)
- **Claims:** Live code graph fusing tree-sitter static analysis with OpenTelemetry runtime traces, queried over 31 MCP tools; a ship "gate" backed by formal verification in Lean (ADR-281), heuristic blast-radius/divergence checks, and CVE reachability; "No LLM anywhere in the product."
- **Evidence:** Claims only on this page. It asserts the gate's properties are "proven … in Lean," but **shows no benchmark numbers, test counts, or measured results**. "NEAT is in active development" (185 open issues/PRs per API facts). The Lean proof is a strong claim but is not evidenced with figures on the page.

## Summary
- **Show measured numbers:** triage-rag, memory-layer, FP-AMB (plus remem/haystack in constrained ways).
- **Claims only / no numbers on page:** vaultweaver, agent-memkit, haystack (adoption lists only), dromo2, neat.
- **References metrics without printing them (NOT CHECKED on page):** ownmem, nanomneme, and remem (explicitly declines a public benchmark claim).
- **Honesty flags worth noting:** memory-layer openly reports a null QueryIntent result; triage-rag flags self-grading bias and noise; remem labels its report `directional_only_no_public_claim`.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

**NOT CHECKED — the question as asked can't be answered from these pages.**

The pages don't define "this controller." No page names a specific controller product, project, or eval target, and none describes a controller with which these tools would be integrated. So a keep/maybe/drop verdict for "this controller" is a judgment about a thing the sources never describe. I can't produce verdicts without guessing, and I was told never to guess.

What each page *does* establish, with link and date:

1. **AbdullahAssi/triage-rag** — https://github.com/AbdullahAssi/triage-rag — last push 2026-11-14. An Adaptive RAG app on LangGraph with routing, relevance/grounding graders, hybrid BM25+dense search, and its own eval harness (71%→100%). No licence listed; 0 stars. Whether it fits any given controller is **not shown**.

2. **Apexlify/vaultweaver** — https://github.com/Apexlify/vaultweaver — last push 2026-04-07, MIT licence. A Claude Code skill compiling raw files into an Obsidian-style markdown wiki with local BM25 search; explicitly says it is *not* a RAG/vector-DB system and is "best for 10–500 sources." Fit to a controller: **not shown**.

3. **banalasaisathwik/memory-layer** — https://github.com/banalasaisathwik/memory-layer — last push 2026-09-07, MIT. Long-term memory library (PostgreSQL + FAISS + BM25, discounted-agreement fusion) for LLM apps; benchmarks on LoCoMo conv-30; explicitly "not a document RAG system." Fit: **not shown**.

4. **bazarbayevabylay/agent-memkit** — https://github.com/bazarbayevabylay/agent-memkit — last push 2026-10-18, MIT. A read-only *linter* for Claude Code `MEMORY.md` files (size limits, secrets, PII, broken links). It's not a retrieval or RAG component at all. Fit to a controller: **not shown**.

5. **deepset-ai/haystack** — https://github.com/deepset-ai/haystack — last push 2026-12-11, latest release v3.6.0 on 2026-12-10, Apache-2.0, 27.2k stars. General AI orchestration framework for pipelines/agents with explicit retrieval, routing, memory, generation. Fit: **not shown** (though it's the broadest/healthiest by the API facts).

6. **dromologue/dromo2** — https://github.com/dromologue/dromo2 — last commit 2026-01-25, last push 2026-09-20, no licence listed, 3 stars. A Prolog knowledge-graph agent tracking requirements/code/tests. Fit: **not shown**.

7. **grpcer/ownmem** — https://github.com/grpcer/ownmem — last push 2026-12-06, release v0.9.0 on 2026-12-05, Apache-2.0, 430 stars. Git-native deterministic recall memory for coding agents, no model call. Fit: **not shown**.

8. **linellazatin/nanomneme** — https://github.com/linellazatin/nanomneme — last push 2026-12-11, release v0.12.2 on 2026-12-11, MIT. Small deterministic SQLite/FTS5 memory core with thin adapters for coding agents. Fit: **not shown**.

9. **majiayu000/remem** — https://github.com/majiayu000/remem — last push 2026-12-10, release v0.7.18 on 2026-12-07, MIT, 35 stars. Rust local-first memory (SQLCipher SQLite) for Claude Code/Codex, hooks+MCP+CLI. Fit: **not shown**.

10. **munch2u-a11y/FP-AMB** — https://github.com/munch2u-a11y/FP-AMB — last push 2026-08-27, MIT, 11 stars. A *benchmark* for agent-memory systems (262 questions, 60 sessions), framework-agnostic; it's an evaluator, not a memory store. Fit: **not shown**.

11. **neat-technologies/neat** — https://github.com/neat-technologies/neat — last commit 2026-12-13, release v0.12.6 on 2026-12-12, Apache-2.0, 34 stars, 173 open issues. A live code graph (tree-sitter + OpenTelemetry) over MCP to give coding agents full-stack context. Fit: **not shown**.

**What would be needed:** a source describing the controller (its architecture, retrieval/runtime model, constraints) so that "keep/maybe/drop" can be grounded. None of the supplied pages provides that.

