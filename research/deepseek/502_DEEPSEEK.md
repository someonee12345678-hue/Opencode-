# DeepSeek research for #502: DeepSeek check D3: T2 memory and RAG, strong-fit tools part 1 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 223,256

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
- https://claude.ai/code

Fetch notes:
- https://claude.ai/code: could not be read (HTTPError)

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

**Per-tool maintenance status, using only what each source page shows.**

Note on a limit that applies to every row: none of these GitHub pages displays an absolute date for the latest commit. The commit-history lists appear as "Latest commit / History / N Commits" with no date column in the captured page text, and the "Releases" area shows no release dates. So I can report commit *counts* and the presence or absence of an archived banner, but **NOT CHECKED** for actual last-commit/release dates — the pages as provided don't show them.

| Tool (source) | Commits shown | Evidence of activity (page-stated versions) | Archived? |
|---|---|---|---|
| **triage-rag** — https://github.com/AbdullahAssi/triage-rag | 22 Commits | Page shows branch `main`, "Latest commit" and tags section, but no version numbers or release list; repo describes 71% → 100% eval runs (run 6 = latest). Date: **NOT CHECKED** | No archive notice shown on the page |
| **vaultweaver** — https://github.com/Apexlify/vaultweaver | 6 Commits | No releases listed; README references `#v1.0.0` only as a pin example in the *agent-memkit* page, not this one; frontmatter example dated 2026-04-07 (doc content, not a commit). Date: **NOT CHECKED** | No archive notice shown |
| **memory-layer** — https://github.com/banalasaisathwik/memory-layer | 23 Commits | README benchmarks reference "meminfra **0.2.0** candidate"; schema head `0005_structured_fact_uniqueness`. Date: **NOT CHECKED** | No archive notice shown |
| **agent-memkit** — https://github.com/bazarbayevabylay/agent-memkit | **1 Commit** | README says "Messages are in Russian **in v1**", limits section "(v1)", and pin example `#v1.0.0`; LICENSE line "MIT © 2026". Date: **NOT CHECKED** | No archive notice shown |
| **haystack** — https://github.com/deepset-ai/haystack | 7,091 Commits | "Releases" and "Used by" sections present; README mentions nightly pre-releases `pip install --pre haystack-ai`; 27.2k stars, 103 open issues, 63 open PRs. Date: **NOT CHECKED** | No archive notice shown |
| **dromo2** — https://github.com/dromologue/dromo2 | 11 Commits | No releases listed; no version stated; 3 stars. Date: **NOT CHECKED** | No archive notice shown |
| **ownmem** — https://github.com/grpcer/ownmem | 42 Commits | README explicitly discusses upgrading "from **0.6.0**" and `npm install --save-dev ownmem@latest`; CHANGELOG.md present; 430 stars; 1 open issue. Date: **NOT CHECKED** | No archive notice shown |
| **nanomneme** — https://github.com/linellazatin/nanomneme | **411 Commits** | Release notes in README: "**v0.12.2**: project store git ignore safeguard + CI updates" (latest listed; then v0.12.1, v0.12.0, v0.11.0, v0.10.0). Date: **NOT CHECKED** | No archive notice shown |
| **remem** — https://github.com/majiayu000/remem | 1,908 Commits | README: "Use **remem 0.7.0** or later, the first release with DSH host support"; `@remem-ai/dsh-remem@0.1.0`; schema **v093**; 35 stars. Date: **NOT CHECKED** | No archive notice shown |
| **FP-AMB** — https://github.com/munch2u-a11y/FP-AMB | 24 Commits | README titled "(**v7.0**)" and notes "v7.0 rescore"; no GitHub releases listed; 11 stars. Date: **NOT CHECKED** | No archive notice shown |
| **neat** — https://github.com/neat-technologies/neat | 1,171 Commits | README: "NEAT is in active development"; references **v0.3.9**, container tag `ghcr.io/neat-technologies/neat:latest`, "Releases" and "Used by" sections present; 173 open issues, 13 open PRs; 34 stars. Date: **NOT CHECKED** | No archive notice shown |

**Answering the question directly:**
- **Archived:** No — none of the eleven source pages displays a "This repository has been archived" banner or read-only notice. That is what the pages show; absence of a banner is not proof of active maintenance.
- **Last commit/release date:** **NOT CHECKED** — every page lists commit counts and folder listings but no date column and no dated release entries in the supplied text.
- **Maintained/active indicators the pages do show:** haystack (nightly pre-releases, 7,091 commits), neat ("active development", 1,171 commits), remem (1,908 commits, active schema migrations), nanomneme (411 commits, changelog through v0.12.2), ownmem (42 commits, 430 stars), FB-AMB (v7.0). Weakest signal: agent-memkit shows only **1 Commit** and is self-described as "v1".


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

**Two pages show no licence information: triage-rag and dromo2 → NOT CHECKED, because neither page's text includes a licence statement.**

| Tool (page) | Licence shown | Where shown |
|---|---|---|
| **triage-rag** — https://github.com/AbdullahAssi/triage-rag | **NOT CHECKED** — no licence named anywhere on the page (Resources list shows only "Readme"; no LICENSE file in the file listing; no Licence section) | — |
| **vaultweaver** — https://github.com/Apexlify/vaultweaver | Permissive — **MIT** | Resources: "MIT license"; repo structure: "└── LICENSE  MIT"; footer "MIT license" |
| **memory-layer** — https://github.com/banalasaisathwik/memory-layer | Permissive — **MIT** | Resources: "MIT license"; README section "License  MIT"; footer "MIT license" |
| **agent-memkit** — https://github.com/bazarbayevabylay/agent-memkit | Permissive — **MIT** | Resources: "MIT license"; README "License  MIT © 2026 bazarbayevabylay"; footer "MIT license" |
| **haystack** — https://github.com/deepset-ai/haystack | Permissive — **Apache-2.0** | Resources: "Apache-2.0, License  licenses found"; licence heading "Apache-2.0 license"; LICENSE file |
| **dromo2** — https://github.com/dromologue/dromo2 | **NOT CHECKED** — no licence statement in the page text (Resources shows only "Readme"; no LICENSE file listed) | — |
| **ownmem** — https://github.com/grpcer/ownmem | Permissive — **Apache-2.0** | Resources: "Apache-2.0 license"; "License  Apache-2.0"; NOTICE + LICENSE files; footer "Apache-2.0 license" |
| **nanomneme** — https://github.com/linellazatin/nanomneme | Permissive — **MIT** | Resources: "MIT license"; footer "MIT license"; LICENSE file listed |
| **remem** — https://github.com/majiayu000/remem | Permissive — **MIT** | Resources: "MIT license"; README "License  MIT"; footer "MIT license" |
| **FP-AMB** — https://github.com/munch2u-a11y/FP-AMB | Permissive — **MIT** | Resources: "MIT license"; README "📜 License  This project is licensed under the MIT License"; "LICENSE # MIT License"; footer "MIT license" |
| **neat** — https://github.com/neat-technologies/neat | Permissive — **Apache-2.0** | Resources: "Apache-2.0 license"; README "License  Apache 2.0. See LICENSE."; LICENSE file; footer "Apache-2.0 license" |

**No copyleft (GPL/AGPL) or "other" licences appeared on any of these pages.**

**Dates:** none of the pages as provided show a publication date, release date, or "last updated" date for these licence claims. The only date-like content is the copyright year in agent-memkit ("MIT © 2026 bazarbayevabylay"), which is a copyright line, not a date for the licence claim itself — so no dates can be cited per claim.

**Caveat on the two NOT CHECKED entries:** the absence of a licence may reflect a truncated or incomplete page dump rather than an unlicensed repo. To confirm, the LICENSE files/repo pages themselves would need to be checked directly.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

Based only on the supplied pages, here is what each says — and where they are silent.

**Important caveat on dates:** none of these pages display a publication or last-updated date in the text provided. I therefore cannot give a date for any claim, and I will not invent one.

**Windows support**
- triage-rag — Partial. The Quickstart gives a Windows activation command (`.venv\Scripts\activate # Windows; source .venv/bin/activate on Unix`) and a Docker run example, but never states a Windows support policy. Link: https://github.com/AbdullahAssi/triage-rag
- vaultweaver — NOT CHECKED. The page lists `install.sh` and describes Claude Code setup; it never mentions Windows. Link: https://github.com/Apexlify/vaultweaver
- memory-layer — NOT CHECKED. No OS statement anywhere on the page. Link: https://github.com/banalasaisathwik/memory-layer
- agent-memkit — NOT CHECKED. Requires `python3` on PATH but says nothing about Windows. Link: https://github.com/bazarbayevabylay/agent-memkit
- haystack — NOT CHECKED. Mentions pip and Docker images only; no Windows claim. Link: https://github.com/deepset-ai/haystack
- dromo2 — NOT CHECKED. Requires SWI-Prolog 8.0+, `jq` and `curl` via `./scripts/setup.sh`; no OS claim. Link: https://github.com/dromologue/dromo2
- ownmem — NOT CHECKED. Requires Node.js 20.6+; no OS statement. Link: https://github.com/grpcer/ownmem
- nanomneme — Mostly yes, with one exception. It documents "`~\\.local/share/nanomneme/memory.db` on Linux and macOS" for `--global`, and the Codex adapter section says explicitly "**Windows support is not claimed.**" No general Windows statement exists. Link: https://github.com/linellazatin/nanomneme
- remem — Yes. The host-support table lists "Windows: Supported" for Claude Code and Codex CLI, and "Not supported" for Cursor; GitHub Releases ship "prebuilt binaries for macOS and Linux on x64/arm64". Link: https://github.com/majiayu000/remem
- FP-AMB — NOT CHECKED. `pip install -e .` and Python; no Windows claim. Link: https://github.com/munch2u-a11y/FP-AMB
- neat — Yes, with a caveat. "On Windows, use the `neat` command, not `npx neat.is`… Install once and run the dotless binary: `npm i -g neat.is`, then `neat`." One feature, eBPF Go attach, is Linux-only. Link: https://github.com/neat-technologies/neat

**OpenAI-compatible endpoint (local Ollama / GitHub Copilot driving it)**
- triage-rag — No. Only two providers: "Claude (Anthropic SDK) and OpenAI (Responses API)… force one with `RAG_LLM_PROVIDER=anthropic|openai`." The OpenAI path is the Responses API, not an OpenAI-compatible chat-completions base URL; Ollama and Copilot are never mentioned. Link: https://github.com/AbdullahAssi/triage-rag
- vaultweaver — No. It is a Claude Code skill compiled by Claude; the commands table marks LLM-backed steps as running in Claude Code. No Ollama or Copilot support. Link: https://github.com/Apexlify/vaultweaver
- memory-layer — NOT CHECKED. It says "Configure LLM and embedding providers independently with the `LLM_*` and `EMBEDDING_*` environment variables," but the page never lists which providers or whether an OpenAI-compatible base URL is accepted. Link: https://github.com/banalasaisathwik/memory-layer
- agent-memkit — Not applicable. It is a read-only linter; "the hook never breaks a session" and it uses no LLM at all. Link: https://github.com/bazarbayevabylay/agent-memkit
- haystack — Yes, for OpenAI-compatible endpoints via Hayhooks. The README says Hayhooks "supports OpenAI-compatible chat completion endpoints and works with chat UIs like open-webui," and Haystack is "model- and vendor-agnostic… including… local models." Copilot is not mentioned. Link: https://github.com/deepset-ai/haystack
- dromo2 — Partly. It supports "Ollama `llama3` (none)" as a built-in provider and "Custom (any)" with `CUSTOM_API_KEY`, so Ollama can drive it. Whether "custom" means an OpenAI-compatible base URL is not stated, and Copilot is not mentioned. Link: https://github.com/dromologue/dromo2
- ownmem — No. "Default recall makes no model or network call"; "no LLM call, no network request, no retrieval API bill." It is not LLM-driven at all. Link: https://github.com/grpcer/ownmem
- nanomneme — No. "The core is local and works without an LLM, embeddings, vector databases, servers, or required network services." No OpenAI-compatible or Copilot support is described. Link: https://github.com/linellazatin/nanomneme
- remem — Partial, and NOT CHECKED on the endpoint detail. It has "auto embedding mode… local unless a remem-specific API key is selected," plus `remem model use balanced`, but the page never names an OpenAI-compatible base URL, Ollama, or Copilot. Link: https://github.com/majiayu000/remem
- FP-AMB — Yes for Ollama-compatible endpoints, as an evaluation target. It offers `--ollama-url URL — Local/remote LLM API endpoint for Ollama, llama.cpp, vLLM, LM Studio, etc. (default: http://localhost:11434/api/generate)`, and ships `real_mem0_provider.py # Real Mem0 integration (local Ollama LLM + embedder)`. Copilot is not mentioned; note this is the judge/generation endpoint, not the memory provider being tested. Link: https://github.com/munch2u-a11y/FP-AMB
- neat — No. "No LLM anywhere in the product." It exposes an MCP server and CLI, not an LLM backend. Link: https://github.com/neat-technologies/neat

**Bottom line from these pages only:** no single tool is documented as both Windows-supported and able to accept an OpenAI-compatible endpoint that a local Ollama model or GitHub Copilot could use to drive it. GitHub Copilot is not mentioned on any of the pages. Windows support is explicitly claimed only by remem (and conditionally by neat and nanomneme); Ollama-style endpoints appear only for dromo2, FP-AMB and (via Hayhooks) Haystack. Everything else is NOT CHECKED for the reasons stated per item.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

# What each tool claims vs. what evidence the page shows

I only used the source pages below. Dates: the GitHub pages as provided do not show a last-commit date or a "date" on any of the claims; the only date-like items I can see are README content dates (e.g., a frontmatter `created: 2026-04-07` example in vaultweaver). I note that where it appears.

---

## 1. triage-rag — https://github.com/AbdullahAssi/triage-rag
*(no date shown on page for its claims)*

**Claim:** Adaptive RAG on LangGraph that "routes each question by complexity, grades its own retrieval and answers, and measures it all with an eval harness." Routes (no retrieval / simple / multi-step / web), hybrid dense+BM25 search with RRF, relevant-chunk grading, query rewriting, grounding+usefulness grading, explicit trace edges.

**Evidence shown:** Yes — this page shows measured numbers and a benchmark table, not just claims:
- "Results: 71% → 100%" pass-rate progression across six runs, each tied to a change (baseline 71%, chunk packing 93%, hybrid search 96%, brochure boilerplate removal 96%, curated facts 100%).
- A named eval harness (`rag eval`) over a golden set (`evals/cymax.jsonl`, 29 cases; runs 1–5 used 28 scored questions, run 6 used 30 with 29 scored offline).
- Method details: "Measured on the golden set with OpenAI embeddings: same 100% pass rate."
- It also discloses limits, including a **self-grading bias** ("the judge is the same model being graded") and that "a 1–2 case difference between runs is within noise," and that the LLM judge rates 12 of 28 judged answers only "partial."

So: claims + actual measured benchmark numbers, with caveats stated.

---

## 2. vaultweaver — https://github.com/Apexlify/vaultweaver
*(only date-like item: a frontmatter example `created: 2026-04-07`; no benchmark date)*

**Claim:** A "Claude Code skill that compiles raw sources into interconnected Obsidian-compatible markdown wikis with auto-ingest, concept extraction, BM25 search, and drift detection." "Drop files. Get a knowledge graph. No database required." 7-step ingest pipeline touching 10–15 wiki pages per source; `/wiki lint` runs seven checks; a BM25 `search.py` CLI/web UI.

**Evidence shown:** Only claims — **no benchmarks, no tests, no measured numbers** on the page. It is all described behavior and illustrative examples (a sample query output table, sample lint checks). No pass rates, latencies, or test results are given. (There is a `SKILL.md`, `scripts/`, etc. in the file list, but the page itself reports no measured results.)

So: claims only.

---

## 3. memory-layer / meminfra — https://github.com/banalasaisathwik/memory-layer
*(no date shown on page)*

**Claim:** "Long-term memory infrastructure for LLM applications with deterministic updates, hybrid retrieval, provenance and evaluation." Write path (ADD/NOOP/SUPERSEDE), read path (structured + BM25 + FAISS fused by "discounted agreement with lambda = 0.10"), PostgreSQL as source of truth, FAISS as derived state, QueryIntent, migrations.

**Evidence shown:** Yes — measured numbers with an explicit protocol:
- **Benchmark table** (baseline vs "meminfra 0.2.0 candidate"): Hit@5 0.457 → 0.657; Recall@5 0.426 → 0.618; MRR 0.376 → 0.544.
- **Protocol stated:** "LoCoMo · conv-30 · 19 sessions · 369 turns · 105 QA · k=5."
- Two ablations with numbers: a **QueryIntent ablation** (identical 0.657/0.618/0.544 ON vs OFF, with the honest note that "105/105 intent calls validated; 3/105 returned controlled predicates… This dataset does not meaningfully demonstrate the value of QueryIntent"), and a **write-path diagnostic ablation** (OLD_WRITE vs CURRENT_WRITE, with the caveat that "The old-write side failed to ingest five sessions, so this experiment is diagnostic evidence rather than the primary public benchmark comparison").

So: claims + real measured benchmark numbers, including negative/inconclusive results disclosed.

---

## 4. agent-memkit — https://github.com/bazarbayevabylay/agent-memkit
*(no date shown on page)*

**Claim:** "Read-only linter for AI agent file memory (MEMORY.md + notes): index over 200 lines/25 KB, broken links, bad frontmatter, leaked secrets and PII (KZ IIN, phone, email). Claude Code plugin with PostToolUse/SessionStart hooks and a Python stdlib CLI." Rules R1–R11 (+sub-variants), JSON config layering, masking of secrets/PII.

**Evidence shown:** Mostly claims + a **sample CLI output** (a concrete `memkit check` example showing 4 errors / 1 warn and exit code 1, plus the PostToolUse hook message). There are **no benchmark numbers, no measured results, no test pass counts** shown on the page. It does mention a `tests` folder and `python3 -m unittest discover -s tests -v`, but no results are reported. It is transparent about limitations (v1 read-only, Bash writes not seen, Kazakhstan-only PII, Russian messages, "not a security boundary").

So: claims plus one illustrative example output; no benchmark/measured evidence.

---

## 5. haystack — https://github.com/deepset-ai/haystack
*(no date shown on page)*

**Claim:** "Open-source AI orchestration framework for building context-engineered, production-ready LLM applications… modular pipelines and agent workflows with explicit control over retrieval, routing, memory, and generation." Features: agents with lifecycle hooks, step_count/token_usage tracking, async, model-and-vendor-agnostic, ecosystem.

**Evidence shown:** No benchmark or measured numbers on the page — it is a features/positioning page. The closest thing to "evidence" is social proof: **adoption claims** ("used by thousands of teams… including: Apple, Meta, Databricks, NVIDIA, Intel… European Commission… Airbus, Lufthansa… Netflix, ZEIT Online…") and repo metrics (27.2k stars, 3.6k forks, 7,091 commits). No tests, benchmarks, or measured performance are reported on the page.

So: claims only (plus adoption/social proof, not technical measurements).

---

## 6. dromo2 — https://github.com/dromologue/dromo2
*(no date shown on page)*

**Claim:** "A self-observing agent that maintains a Prolog knowledge graph relating requirements, code modules, tests, and their interactions." Scans any codebase, builds requirements→code→tests graph, finds untested requirements and orphan tests, uses any LLM; Prolog queries (`query_untested`, `query_coverage`, `query_orphans`, `query_impact`, etc.).

**Evidence shown:** Claims only — **no benchmarks/tests/measured numbers** on the page. It shows usage instructions, Prolog query examples, marker syntax, and a 3-star repo. No results are reported.

So: claims only.

---

## 7. ownmem — https://github.com/grpcer/ownmem
*(no date shown on page)*

**Claim:** "Open-source, Git-native memory for AI coding agents — deterministic local recall for Claude Code, Codex, Cursor, Gemini CLI…" Markdown in `.ownmem/`, deterministic five-lane local recall (exact, BM25F, n-gram, fuzzy, graph), embeddings "an optional sixth lane at weight 0 until local A/B evidence passes," three-tier recall (quoted / up to 3 pointers / abstention), four gates, no unattended writes.

**Evidence shown:** Mixed — some concrete measured-ish detail, but limited:
- A **real run example** of `npx ownmem recall` showing an actual score (`score=0.875`, lanes listed).
- It references a **benchmark harness**: "Measured on the locked CC0 corpus in this repository. Reproduce it in a clone with `npm run benchmark`," and a `benchmarks/` folder — but the page **does not show any benchmark result numbers** (no accuracy/recall figures).
- A `report` command and mention of "a 1–2 case difference"/ablation curve at a threshold, but no numbers presented.

So: claims plus a real CLI output sample and a reproducible-harness pointer, but no benchmark numbers displayed on the page.

---

## 8. nanomneme — https://github.com/linellazatin/nanomneme
*(release notes reference versions; no claim date shown)*

**Claim:** "A small, deterministic SQLite core for coding-agent memory: saves useful context in small, inspectable SQLite stores so your coding agents can use it across sessions and tools." 4Rs lifecycle (retain/recall/retrieve/remove), FTS5/BM25 deterministic retrieval, JSONL portability, project summaries/briefs, adapters for Pi/Claude/OpenCode/Codex, MCP.

**Evidence shown:** Mostly claims + extensive changelog. It mentions **`v0.10.0` "skip unchanged tag/FTS writes… accelerate … retrieval with a backward-compatible optional index… see measured improvements and limits"** — but the **actual measured numbers are not shown on the page**; it points to the changelog/details. There is also a CI/test description ("`npm run validate`… full suite via `npm test`", compatibility matrices, rendered UI tests), but **no pass counts or results** are reported on the page.

So: claims plus a pointer to "measured improvements" that are not shown here; no benchmark numbers on the page.

---

## 9. remem — https://github.com/majiayu000/remem
*(no date shown on page)*

**Claim:** "Local-first persistent memory for Claude Code & Codex CLI — Rust CLI, hooks, MCP server, SQLite/SQLCipher, auditable recall for long-running coding work." Automatic capture + background LLM distillation, project-scoped recall, provenance/staleness/suppression, FTS+entity+temporal+vector+graph retrieval, optional local rerank, encrypted DB.

**Evidence shown:** Mostly claims, and notably **the page explicitly disclaims public benchmark claims**:
- "The current public report does not support public benchmark claims and is deliberately labeled `directional_only_no_public_claim`."
- "The historical isolated coding baseline is useful engineering evidence, but its preloaded-memory condition is not comparable with the current SessionStart retrieval path."
- "README claims intentionally exclude unsealed local metrics that have no checked-in report."
- It does provide a **reproducible verification command** (`cargo run -- bench verify --root eval/public …`) and points to eval docs, but **no metric table is shown on the page**.

So: claims, with an explicit statement that it makes **no public benchmark claims**; a verification harness is referenced but no numbers shown here.

---

## 10. FP-AMB — https://github.com/munch2u-a11y/FP-AMB
*(no claim date shown)*

**Claim:** "First-Person Agent Memory Benchmark (v7.0)… framework-agnostic evaluation suite… evaluates context recall, multi-hop graph reasoning, temporal date math, adaptability/fact overwrites, speaker attribution traps… refusal… source credibility… agentic tool-use across 10 core categories… over ~512,889 tokens and 679 turns spanning 60 distinct conversational sessions." 10 categories with item counts; dynamic answer keys; two eval modes; reports.

**Evidence shown:** Yes — measured numbers:
- Corpus stats given (~512,889 tokens, 679 turns, 60 sessions; 262 static questions).
- A **provider comparison table** (explicitly "real, unedited full-LLM-generation runs"): TF-IDF baseline 69.7% / 3.1 ms / 85.0 pts/1k tok; mRAG 66.6% / 4,534 ms / 93.9 pts/1k tok; MemPalace 36.1% / 178 ms / 84.7 pts/1k tok.
- Category item counts (e.g., Category 1: 35 items; Category 10: 8 scenarios, etc.).
- Caveat disclosed: "screenshot predates the v7.0 rescore; run itself is current."

So: claims + real measured benchmark results across providers.

---

## 11. NEAT — https://github.com/neat-technologies/neat
*(no claim date shown)*

**Claim:** "Live code graph that fuses static analysis (tree-sitter) with OpenTelemetry runtime traces, queried over MCP…" Plus: an autonomous-shipping **gate** that runs the same way as an agent hook, a GitHub check, and locally; "No LLM anywhere in the product"; formal verification of gate properties in Lean; 31 MCP tools; 11 languages parsed; edge provenance (EXTRACTED/OBSERVED/INFERRED/STALE); policies over the graph; divergences.

**Evidence shown:** Claims + descriptive specifics, but **no benchmark or measured outcome numbers** on the page (no pass rates, accuracy, latency figures). It mentions e2e/tests folders and ADR-281 (Lean proof) but does not report results. Repo metrics: 34 stars, 1 fork, 1,171 commits, 173 open issues.

So: claims only, with architectural detail but no measured evidence shown.

---

## Summary table

| Tool | What it claims to do | Evidence on page |
|---|---|---|
| triage-rag | Adaptive (routing + self-grading) RAG w/ eval harness | **Measured**: 71%→100% pass-rate table, named golden set, self-grading bias disclosed |
| vaultweaver | Compile raw files into Obsidian markdown wiki + BM25 search | Claims only; illustrative examples, no numbers |
| memory-layer (meminfra) | Durable LLM memory w/ deterministic lifecycle + hybrid retrieval | **Measured**: LoCoMo benchmark table + protocol + two ablations (incl. null result) |
| agent-memkit | Read-only linter for agent MEMORY.md (limits, links, secrets, PII) | Claims + one sample CLI output; no benchmark/test results |
| haystack | Orchestration framework for LLM pipelines/agents | Claims + adoption/social proof (user list, stars); no technical measurements |
| dromo2 | Prolog knowledge graph of requirements→code→tests | Claims only; no numbers |
| ownmem | Git-native deterministic local recall for coding agents | Claims + a real CLI run sample; benchmark harness referenced, no numbers shown |
| nanomneme | SQLite core for coding-agent memory (4Rs, FTS5) | Claims + changelog; "measured improvements" referenced but not shown |
| remem | Local-first persistent memory for coding agents | Claims; **explicitly no public benchmark claims** (`directional_only_no_public_claim`) |
| FP-AMB | Benchmark suite for agent memory systems | **Measured**: 3-provider accuracy/latency/efficiency table on a fixed 262-item exam |
| NEAT | Static+runtime code graph over MCP, plus a ship gate | Claims + architecture detail; no measured numbers on page |

**Bottom line:** Only **triage-rag**, **memory-layer**, and **FP-AMB** show actual measured benchmark numbers on their pages. The rest (vaultweaver, haystack, dromo2, agent-memkit, ownmem, nanomneme, remem, NEAT) are essentially claims, with at most a sample output or a pointer to a harness/changelog that does **not** display results on the page.

**NOT CHECKED:** I could not verify the actual benchmark artifacts themselves (e.g., the `evals/results/`, `eval/public`, `benchmarks/` outputs, test runs, or the linked `/tmp/remem-bench-verify.json`) — the source pages as provided only *describe or point to* those artifacts and do not let me inspect the underlying files, so I report only what the pages themselves display, not the underlying data.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

I can't give the verdicts you asked for, because the question is missing its most important part: **it never says what "this controller" is.**

Every source page is a README for a different RAG, memory, or code-graph tool. To call a tool *keep / maybe / drop* I need to know the controller — e.g. a LangGraph adaptive-RAG service, a Claude Code setup, a FastAPI deployment, a specific stack or constraints (language, infra, budget, offline requirement). None of the pages describe your controller, so any verdict would be a guess, which you told me not to do.

So:

**NOT CHECKED — the controller is undefined.** No source page states what system these tools would be integrated into, its language/runtime, its existing dependencies, or its constraints. A keep/maybe/drop call is entirely relative to that.

---

What I *can* report from the pages, with links, as neutral facts (not verdicts):

- **triage-rag** (https://github.com/AbdullahAssi/triage-rag) — Adaptive RAG on LangGraph: routes by complexity, grades retrieval and answers, eval harness reporting 71% → 100%. Python; Claude/OpenAI; Chroma or in-memory store. No commit or release date shown on the page.
- **vaultweaver** (https://github.com/Apexlify/vaultweaver) — A Claude Code skill that compiles raw sources into an Obsidian-compatible markdown wiki with BM25 search and lint. MIT. Product page explicitly positions it as a *RAG alternative* for 10–500 sources.
- **memory-layer** (https://github.com/banalasaisathwik/memory-layer) — Python library (`meminfra`) for user-scoped long-term memory; PostgreSQL + FAISS + BM25, hybrid retrieval, benchmarks (Hit@5 0.457 → 0.657). MIT. Page says it is *not* a document-RAG system.
- **agent-memkit** (https://github.com/bazarbayevabylay/agent-memkit) — Read-only linter for Claude Code `MEMORY.md` files; secret/PII detection, Russian-language messages, KZ-specific PII rules. MIT. 1 commit.
- **haystack** (https://github.com/deepset-ai/haystack) — Open-source AI orchestration framework; Apache-2.0; 27.2k stars; pipelines, agents, retrieval, routing, memory.
- **dromo2** (https://github.com/dromologue/dromo2) — Prolog knowledge-graph agent for requirements → code → tests coverage. MIT. No stats beyond 3 stars on page.
- **ownmem** (https://github.com/grpcer/ownmem) — Git-native deterministic local memory for AI coding agents (Claude Code, Codex, Cursor, Gemini CLI). Node ≥20.6, Apache-2.0, 430 stars.
- **nanomneme** (https://github.com/linellazatin/nanomneme) — Deterministic SQLite/FTS5 memory core for coding agents; adapters for Pi, Claude Code, OpenCode, Codex. MIT. Node 22.19+.
- **remem** (https://github.com/majiayu000/remem) — Rust local-first memory for Claude Code & Codex CLI; SQLCipher-encrypted SQLite, hooks, MCP server, REST API. MIT, 35 stars. 1,908 commits.
- **FP-AMB** (https://github.com/munch2u-a11y/FP-AMB) — A *benchmark*, not a tool: 262-item, 60-session agent-memory eval suite. MIT, 11 stars.
- **neat** (https://github.com/neat-technologies/neat) — Live code graph fusing tree-sitter static analysis with OpenTelemetry traces, queried over MCP; also a ship-gate. Apache-2.0, 34 stars.

---

**Where the pages don't show enough to decide (plainly):**

- **No dates.** None of the supplied pages show a commit date, release date, or "last updated" for the repo content — so I can't cite date for any claim, and can't assess staleness/freshness, which usually matters for keep/drop.
- **No controller constraints.** Nothing tells me whether you need Python vs Node/Rust, cloud vs local, document RAG vs agent memory vs code graph.
- **No install-fit evidence.** Whether any of these drop into your stack, or conflict with its dependencies, isn't answerable from a README.
- **Haystack, neat, FP-AMB are different categories** than the memory linters — calling them keep/drop "for this controller" would depend entirely on what the controller does.
- **Release/version maturity** is only partly visible (e.g. agent-memkit "1 Commit", triage-rag "22 Commits"); actual published release tags aren't shown on the pages.

**To get real verdicts, tell me:** what the controller is (language/runtime, hosting, whether it needs document RAG, agent memory, or code context), plus any hard constraints (offline, no vector DB, budget, provider lock-in). Then I can map each tool to keep / maybe / drop with a one-sentence reason — still citing only what these pages show, and flagging the date gap.

