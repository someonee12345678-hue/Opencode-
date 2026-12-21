# DeepSeek research for #503: DeepSeek check D4: T2 memory and RAG, strong-fit tools part 2 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 268,903

## Source pages

- https://github.com/neo4j/neo4j-graphrag-python
- https://github.com/OmerBilgin21/persistent-memory
- https://github.com/raghavvbiyani/xstitch
- https://github.com/samarth1412/Context-Trace
- https://github.com/Sardor-M/lumen
- https://github.com/shekharmaheshwari/intelligent-search-platform
- https://github.com/stewardmem/stewardmem
- https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api
- https://github.com/vshulcz/deja-vu
- https://github.com/wangshouyong/memory-kernel

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

All dates below are from the GitHub API facts blocks (read 2026-12-13); the page text (README/commit count) does not itself state dates, so the API facts are the only dated source. All ten tools show archived: no.

| Tool (link) | Last commit on default branch | Latest release (date shown) | Archived? |
|---|---|---|---|
| https://github.com/neo4j/neo4j-graphrag-python | 2026-12-12T10:51:01Z | 1.24.0, 2026-11-10T07:39:19Z | No |
| https://github.com/OmerBilgin21/persistent-memory | 2026-11-30T00:09:09Z | none published | No |
| https://github.com/raghavvbiyani/xstitch | 2026-05-12T13:59:50Z | none published | No |
| https://github.com/samarth1412/Context-Trace | 2026-10-01T20:51:23Z | v1.3.0, 2026-10-01T20:48:45Z | No |
| https://github.com/Sardor-M/lumen | 2026-06-24T23:25:18Z (last push 2026-09-17T08:43:40Z) | v0.3.0, 2026-05-29T08:55:18Z | No |
| https://github.com/shekharmaheshwari/intelligent-search-platform | 2026-12-12T20:40:05Z | v1.2.0, 2026-12-12T00:27:46Z | No |
| https://github.com/stewardmem/stewardmem | 2026-12-12T14:37:00Z | v1.29.54, 2026-12-12T16:22:48Z | No |
| https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api | 2026-12-02T06:02:55Z | none published | No |
| https://github.com/vshulcz/deja-vu | 2026-12-12T19:33:15Z (last push 2026-12-13T00:25:31Z) | v0.25.6, 2026-12-12T07:09:31Z | No |
| https://github.com/wangshouyong/memory-kernel | 2026-12-11T15:39:11Z | none published | No |

Supporting detail from the pages:
- neo4j-graphrag-python: README states it is "a first-party library" with "the added assurance of long-term support and maintenance directly from Neo4j" (page: https://github.com/neo4j/neo4j-graphrag-python). No date on that claim.
- xstitch: README sections are labelled with version numbers, e.g. "Cross-Agent Sync — ... (v0.4.0)" (page: https://github.com/raghavvbiyani/xstitch), though the API record lists no published GitHub release.
- Context-Trace: README says "Latest release: ContextTrace 1.3.0 , tested on Python 3.10 through 3.13" and links https://github.com/samarth1412/Context-Trace/releases/tag/v1.3.0 — matching the API date 2026-10-01 (page: https://github.com/samarth1412/Context-Trace).
- intelligent-search-platform: README says images are "published on every release" and "Pin a release with ISP_VERSION=1.2.0" — matching v1.2.0 (page: https://github.com/shekharmaheshwari/intelligent-search-platform).
- stewardmem: README references releases page and "every release tag" CI gating (page: https://github.com/stewardmem/stewardmem); no release date stated in text.
- deja-vu: README references "the latest release" for installers/bundles but gives no release number or date (page: https://github.com/vshulcz/deja-vu).

NOT CHECKED:
- Lumen's page gives a benchmark dated in-repo ("docs/benchmarks/2026-04-21-lumenbench.md") but no commit or release date in the page text; only the API facts supply dates (commit 2026-06-24, push 2026-09-17, release v0.3.0 2026-05-29). The page's uneven commit-vs-push-vs-release timeline means the page doesn't explain the gap, so I don't infer "active/inactive" beyond the numbers.
- persistent-memory, Company-Specific-Hybrid-RAG-api, memory-kernel, xstitch: no release exists, so "last release date" cannot be given — only commit dates.
- No page states an explicit maintenance/archival status beyond the API "archived: no" field; the README text does not declare deprecation for any of the ten.
- I did not independently verify live GitHub state (no browsing beyond the supplied pages); all dates are as printed in the provided API facts blocks.


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

Licence by tool, as shown on each source page:

1. **neo4j/neo4j-graphrag-python** — **Something else / none (ambiguous)**. The sidebar shows a "License" resource link, and the file tree contains `LICENSE.txt`, `LICENSE.APACHE2.txt`, `LICENSE.PYTHON.txt` and `NOTICE.txt`, but the page text never states the licence name. The GitHub API record for this repo (read 2026-12-13) gives **SPDX: NOASSERTION**. So: not confirmably permissive, copyleft, or a single named licence on the page — multiple licence files, unnamed. Source: https://github.com/neo4j/neo4j-graphrag-python (page undated; API facts read 2026-12-13).

2. **OmerBilgin21/persistent-memory** — **Copyleft: GPL-3.0**. Sidebar: "GPL-3.0 license"; README licence section: "License GNU General Public License v3.0… Distributing is copyleft." API SPDX: GPL-3.0 (read 2026-12-13). Source: https://github.com/OmerBilgin21/persistent-memory.

3. **raghavvbiyani/xstitch** — **Permissive: MIT**. Sidebar "MIT license"; README: "License MIT License. See LICENSE for details." API SPDX: MIT (read 2026-12-13). Source: https://github.com/raghavvbiyani/xstitch.

4. **samarth1412/Context-Trace** — **Permissive: MIT**. Sidebar "MIT license"; file tree includes `LICENSE`. API SPDX: MIT (read 2026-12-13). Source: https://github.com/samarth1412/Context-Trace.

5. **Sardor-M/lumen** — **Permissive: MIT**. Sidebar "MIT license"; README: "License MIT — see LICENSE.md." API SPDX: MIT (read 2026-12-13). Source: https://github.com/Sardor-M/lumen.

6. **shekharmaheshwari/intelligent-search-platform** — **Permissive: Apache-2.0**. Sidebar "Apache-2.0 license"; README: "Licensed under the Apache License, Version 2.0. See NOTICE for attribution." API SPDX: Apache-2.0 (read 2026-12-13). Source: https://github.com/shekharmaheshwari/intelligent-search-platform.

7. **stewardmem/stewardmem** — **Permissive: Apache-2.0**. Sidebar "Apache-2.0 license"; README: "License Apache 2.0. See LICENSE." API SPDX: Apache-2.0 (read 2026-12-13). Source: https://github.com/stewardmem/stewardmem.

8. **SubramanyaS27/Company-Specific-Hybrid-RAG-api** — **None listed**. No licence shown in the sidebar (Resources lists only "Readme", "Activity"); the file tree contains no LICENSE file. API record: "licence (SPDX): none listed" (read 2026-12-13). Source: https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api.

9. **vshulcz/deja-vu** — **Permissive: MIT**. Sidebar "MIT license"; README ends "MIT © Vladislav Shulcz". API SPDX: MIT (read 2026-12-13). Source: https://github.com/vshulcz/deja-vu.

10. **wangshouyong/memory-kernel** — **Permissive: Apache-2.0** (code), with **docs under CC-BY-4.0**. Sidebar: "Apache-2.0, License licenses found"; README: "License: code Apache-2.0, docs CC-BY-4.0." API SPDX: Apache-2.0 (read 2026-12-13). Source: https://github.com/wangshouyong/memory-kernel.

Not determinable from these pages: the exact licence name for neo4j-graphrag-python — the page shows only licence files and an API SPDX value of NOASSERTION, so / NOT CHECKED beyond that, and I won't guess.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

# Windows support and OpenAI-compatible endpoint / Ollama / Copilot driving — per source

Below, each claim is tied to the page it came from, with dates where the page shows them.

## 1. neo4j/neo4j-graphrag-python
Source: https://github.com/neo4j/neo4j-graphrag-python (GitHub API facts read 2026-12-13; latest release 1.24.0 published 2026-11-10T07:39:19Z; last commit 2026-12-12T10:51:01Z)

- **Windows:** Yes, mentioned. The README's test section says: "On Linux/Windows this resolves torch from the CUDA index; on macOS … it falls back to the CPU build." No dedicated Windows install notes beyond that.
- **OpenAI-compatible endpoint / Ollama:** Partly. The README lists optional dependencies "ollama: LLMs from Ollama" and "openai: LLMs from OpenAI (including AzureOpenAI)". Examples use `OpenAILLM` and `OpenAIEmbeddings`. The page text does **not** state that an arbitrary/self-hosted OpenAI-compatible endpoint (e.g. a local server) is supported, nor anything about GitHub Copilot driving it. Copilot: **NOT CHECKED** — the page does not mention Copilot as a driver.

## 2. OmerBilgin21/persistent-memory
Source: https://github.com/OmerBilgin21/persistent-memory (GitHub API facts read 2026-12-13; last commit 2026-11-30T00:09:09Z; no releases)

- **Windows:** No evidence. Install says: "I only use it on macOS. Linux should behave the same, since unlinking the memory-mapped model folder is safe on any unix." Windows is not mentioned. So: **NOT CHECKED** (page doesn't address it; the only OS claims are macOS/Linux).
- **OpenAI-compatible endpoint / Ollama / Copilot:** No. The README states "never calls a language model", "no LLM calls", "No language model in v1". No OpenAI-compatible endpoint, no Ollama, no Copilot integration. (It is an MCP server, and the Claude Code setup is described, but not Copilot.)

## 3. raghavvbiyani/xstitch
Source: https://github.com/raghavvbiyani/xstitch (GitHub API facts read 2026-12-13; last commit 2026-05-12T13:59:50Z; no releases)

- **Windows:** **NOT CHECKED** — the page never mentions Windows or any OS.
- **OpenAI-compatible endpoint / Ollama:** No. It is "Pure Python stdlib" with BM25 search and an optional "sentence-transformer embeddings" extra; no LLM endpoint, no Ollama.
- **Copilot:** Yes, as a supported *client/tool*, not as a driver of an endpoint. The supported-tools table lists "Copilot CLI — MCP server", and topics include "copilot".

## 4. samarth1412/Context-Trace
Source: https://github.com/samarth1412/Context-Trace (GitHub API facts read 2026-12-13; latest release v1.3.0 published 2026-10-01T20:48:45Z)

- **Windows:** **NOT CHECKED** — Windows is not mentioned. (The example paths use `C:/models/...` for model files, but that is not an OS-support statement.)
- **OpenAI-compatible endpoint / Ollama:** Yes for the *judge* mode. Local verification modes include: "judge — Higher-accuracy local LLM judging through Ollama, LM Studio, vLLM, or a local OpenAI-compatible server." Ollama example: `set CONTEXTTRACE_JUDGE_PROVIDER=ollama` and `set CONTEXTTRACE_JUDGE_MODEL=llama3.1`. Note "Remote judges are blocked while local_only: true is active."
- **Copilot:** **NOT CHECKED** — the page does not mention GitHub Copilot.

## 5. Sardor-M/lumen
Source: https://github.com/Sardor-M/lumen (GitHub API facts read 2026-12-13; latest release v0.3.0 published 2026-05-29T08:55:18Z; last commit 2026-06-24T23:25:18Z)

- **Windows:** **NOT CHECKED** — Windows is not mentioned. Runs on Node 22+ ("no native binaries to fetch"), but no OS claim is made.
- **Ollama:** Yes, as an LLM provider for compile/enrich/ask: "An LLM (Anthropic / OpenRouter / Ollama — you choose)"; env var `OLLAMA_HOST`; privacy table says "your choice of provider (Anthropic, OpenRouter, Ollama)".
- **OpenAI-compatible endpoint:** Partly. It has an "OpenAI SDK" adapter (`lumen-kb/openai`) and "OpenAI SDK / Assistants API" integration — but that is exposing Lumen's tools to the OpenAI SDK, not consuming an OpenAI-compatible endpoint for inference. No explicit "any OpenAI-compatible endpoint" claim.
- **Copilot:** **NOT CHECKED** — Copilot is not listed among supported agents (Claude Code, Cursor, Codex, etc.). The page says "anything else that speaks MCP", which is generic, not a Copilot statement.

## 6. shekharmaheshwari/intelligent-search-platform
Source: https://github.com/shekharmaheshwari/intelligent-search-platform (GitHub API facts read 2026-12-13; latest release v1.2.0 published 2026-12-12T00:27:46Z)

- **Windows:** **NOT CHECKED** — Windows is not mentioned. Deploy is via Docker/`docker-compose`, `./deploy-all.sh`, and `source .venv/bin/activate` (unix-style); the Windows venv line appears in a different repo (see #9). No OS-support statement.
- **OpenAI-compatible endpoint:** Yes. "generates vector embeddings with a pluggable model (Voyage AI by default; OpenAI, RexBERT, or any OpenAI-compatible endpoint selectable in the UI)"; embedding model table: "Custom — Any OpenAI-compatible endpoint". Also "Works with OpenAI, Claude, Gemini, Groq, Ollama, or LiteLLM" (subtitle and About).
- **Ollama:** Yes, listed among supported providers ("Works with … Ollama, or LiteLLM").
- **Copilot:** **NOT CHECKED** — the page does not mention GitHub Copilot.

## 7. stewardmem/stewardmem
Source: https://github.com/stewardmem/stewardmem (GitHub API facts read 2026-12-13; latest release v1.29.54 published 2026-12-12T16:22:48Z)

- **Windows:** No. "On a Mac (easiest)…", "From source (macOS or Linux)", and a separate "shell-macos-mlx / shell-macos" directories. Windows is not mentioned. So: **NOT CHECKED** (the page only claims macOS/Linux; Windows is neither confirmed nor explicitly excluded).
- **OpenAI-compatible endpoint / Ollama / Copilot:** Not described. Models are "a model the operator sets up" and "an on-device model by default"; MCP clients include "Claude Desktop, Cursor, Windsurf". No mention of an OpenAI-compatible endpoint, Ollama, or Copilot. **NOT CHECKED** for those specifics.

## 8. SubramanyaS27/Company-Specific-Hybrid-RAG-api
Source: https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api (GitHub API facts read 2026-12-13; last commit 2026-12-02T06:02:55Z; no releases)

- **Windows:** Partly. The quick start gives "source .venv/bin/activate # Windows: `.venv\Scripts\activate`". It also offers Docker. That is the only Windows reference; no explicit OS-support claim beyond that command hint.
- **OpenAI-compatible endpoint / Ollama:** No. Generation is "Groq, openai/gpt-oss-20b, temperature 0.2" with `GROQ_API_KEY`. No OpenAI-compatible endpoint and no Ollama mentioned.
- **Copilot:** **NOT CHECKED** — not mentioned.

## 9. vshulcz/deja-vu
Source: https://github.com/vshulcz/deja-vu (GitHub API facts read 2026-12-13; latest release v0.25.6 published 2026-12-12T07:09:31Z)

- **Windows:** Yes. "Also via Scoop/winget on Windows"; "install.sh targets macOS and Linux and exits with unsupported OS on Windows. On Windows, install via Scoop or winget, or extract deja-vu_<version>_windows_amd64.zip …"; commands `scoop install deja-vu`, `winget install vshulcz.deja-vu`.
- **OpenAI-compatible endpoint / Ollama:** Yes, for optional embeddings only. "Point deja embed at a local Ollama, LM Studio, or OpenAI-compatible embeddings endpoint with DEJA_EMBED_URL"; "When DEJA_EMBED_URL is unset, deja embed probes localhost:11434 and localhost:1234". Limits: "No (0 LLM calls, $0 API cost)" for the core; embedding is only for hybrid vector reranking.
- **Copilot:** Yes, as a supported harness: "Copilot CLI" and "VS Code Copilot Chat" appear in the supported-harnesses list and the per-harness support table (both marked ✅ for MCP recall).

## 10. wangshouyong/memory-kernel
Source: https://github.com/wangshouyong/memory-kernel (GitHub API facts read 2026-12-13; last commit 2026-12-11T15:39:11Z; no releases)

- **Windows:** **NOT CHECKED** — Windows is not mentioned.
- **OpenAI-compatible endpoint / Ollama:** No. "Pure Python standard library. No network. No model inside the enforcement path." It is "Model-agnostic and offline-capable" and requires the generator to cooperate, but no endpoint/Ollama integration is described.
- **Copilot:** **NOT CHECKED** — not mentioned.

# Summary table

| Tool | Windows | OpenAI-compatible endpoint | Ollama | Copilot can drive it |
|---|---|---|---|---|
| neo4j-graphrag-python | Mentioned (torch/CUDA note) | Not stated (OpenAI/Azure only) | Yes (optional extra) | NOT CHECKED |
| persistent-memory | NOT CHECKED (macOS/Linux only) | No | No | No (MCP, Claude Code focused) |
| xstitch | NOT CHECKED | No | No | Yes — Copilot CLI via MCP |
| Context-Trace | NOT CHECKED | Yes (judge mode) | Yes (judge mode) | NOT CHECKED |
| lumen | NOT CHECKED (Node 22+) | Not stated (SDK adapter only) | Yes (compile/enrich/ask) | NOT CHECKED |
| intelligent-search-platform | NOT CHECKED | Yes (custom provider) | Yes (listed provider) | NOT CHECKED |
| stewardmem | NOT CHECKED (macOS/Linux) | Not stated | Not stated | Not stated |
| Company-Specific-Hybrid-RAG-api | Partly (Windows venv hint) | No | No | NOT CHECKED |
| deja-vu | Yes (Scoop/winget) | Yes (embeddings only) | Yes (embeddings only) | Yes — Copilot CLI, VS Code Copilot Chat |
| memory-kernel | NOT CHECKED | No (no network, no model) | No | NOT CHECKED |

**Bottom line from these pages only:** No single tool is documented as satisfying *all three* (Windows + OpenAI-compatible endpoint + Ollama/Copilot driving it). The closest are **deja-vu** (Windows + Ollama/OpenAI-compatible embeddings + Copilot CLI, though LLM calls are avoided) and, on the endpoint side, **Context-Trace** (Ollama/OpenAI-compatible judge) and **intelligent-search-platform** (any OpenAI-compatible endpoint + Ollama) — but neither of those last two documents Windows support or Copilot. Where a cell says NOT CHECKED, the page simply does not address that point, and I have not inferred it.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

# What each tool claims to do, and whether the page shows evidence

All ten pages were read from the supplied source text. "Link" = repo URL; "date" = page-shown date where one exists (release dates, benchmark report dates, or the 2026-12-13 API read date). Where a page shows no dated evidence, I say so.

---

**1. neo4j-graphrag-python** — https://github.com/neo4j/neo4j-graphrag-python
- **Claim:** "official Neo4j GraphRAG package for Python," a "robust, feature-rich, and high-performance solution" for building GraphRAG apps (KG construction, vector index, similarity search, retrievers).
- **Evidence:** Only claims. No benchmarks, tests results, or measured numbers are shown. The page does show a *test suite exists* (commands `uv run pytest tests/unit` and `tests/e2e`, plus "609 Commits") but publishes no results or performance figures. The API facts show latest release 1.24.0 (2026-11-10) and last commit 2026-12-12 — dates present, but no measured evidence.
- **Verdict:** Claims only; testing infrastructure mentioned, no evidence numbers.

**2. persistent-memory (mem)** — https://github.com/OmerBilgin21/persistent-memory
- **Claim:** "Local long-term memory for coding agents. One static pure-Go binary with an embedded GTE-small model, SQLite and an MCP server… no LLM calls, no daemon." Includes "embedding accuracy benchmark" claiming cosine ≥ ~0.999999 vs the Python reference model, and a tuner that grid-searches thresholds.
- **Evidence:** Mostly described, little measured output shown. The page shows *methodology* (tuner grid-search, "current values converged at 539 bytes after round 2", the 0.999999 pass criterion, 145 commits) and a reproducible test path (`make run_benchmark`, `make tune`), but no posted benchmark result tables. The "~91MB" binary size is stated.
- **Verdict:** Strong on stated method; evidence is a pass-criterion plus described runs, not tabulated measured results on the page.

**3. xstitch** — https://github.com/raghavvbiyani/xstitch
- **Claim:** "Cross-tool memory for AI agents… across Cursor, Claude Code, Codex, Gemini CLI, Windsurf, Copilot, and 9+ AI tools… Zero dependencies, MCP + instruction files, BM25 relevance search."
- **Evidence:** Claims only for performance. The page reports an anecdote ("4-tool demo, zero context loss… we built a TODO app by handing off across Codex, Antigravity, Cursor, and Claude Code") and a `tests/` folder + `pytest tests/ -v` command, but **no benchmarks or measured numbers**. A "vs. Other Tools" table is qualitative. No release date (API: no releases); last commit 2026-05-12.
- **Verdict:** Claims + one qualitative demo; no measured evidence.

**4. Context-Trace** — https://github.com/samarth1412/Context-Trace
- **Claim:** "Local-first SDK and CLI for debugging RAG failures, verifying citations, classifying failure modes, and generating reliability reports." Release 1.3.0 adds "a hash-locked offline acceptance benchmark," claiming "the frozen held-out gate passes 10/10 cases with zero missed declared losses and zero model or network calls."
- **Evidence:** Here the page shows actual stated test/benchmark numbers and a methodology: a frozen held-out gate "passes 10/10 cases"; a 500-case default benchmark with "deterministic 95% case-bootstrap confidence intervals"; a 150-case public holdout; a `sota_gate.py` "fail-closed" gate. It is notably honest about limits: the experimental `hybrid_v2` "caught more faults but produced substantially more false alarms and underperformed the stable default," and it says to "publish full competitor rows and independent external dataset results before making broad superiority claims." Dates: release v1.3.0 published 2026-10-01 (API), latest release 1.3.0 noted on page.
- **Verdict:** Evidence shown (specific pass counts, CI case-set sizes, bootstrap CIs, documented negative result), though the underlying per-case artifacts are in the repo, not the page.

**5. Lumen** — https://github.com/Sardor-M/lumen
- **Claim:** "Local-first persistent brain for AI coding agents - SQLite knowledge graph + replayable trajectories, queryable over MCP." 23 MCP tools, hybrid BM25+TF-IDF+vector with RRF fusion.
- **Evidence:** The most concrete of the set. Headline: "sub-millisecond search at 1K chunks · ~6ms RRF at 10K · 100% top-1 hit rate on the curated query set · 12/12 graph-op correctness checks pass." Numbers are attributed to "a real run committed to the repo at docs/benchmarks/2026-04-21-lumenbench.md (6 categories, all pass, 5.1s total wall time, Node 23 / WAL mode)" — a **dated report (2026-04-21)**. Tables give p50/p95/p99 latencies across 100/1K/10K chunks, ingest throughput (26,689 docs/sec markdown, etc.), search quality (BM25 P@1 33.3% vs RRF 100%, with the explanation BM25 misses two-thirds of top-1), 30/30 format detection, 10/10 MCP contract tools, adversarial PASS. It also discloses the curated corpus is small (22 docs, 15 queries) and offers reproduce commands. API: last commit 2026-06-24, release v0.3.0 published 2026-05-29.
- **Verdict:** Evidence shown — dated, quantified, reproducible, with methodology.

**6. intelligent-search-platform (ISP)** — https://github.com/shekharmaheshwari/intelligent-search-platform
- **Claim:** "Self-hosted AI search + chat platform that keeps LLM costs low: hybrid (BM25 + vector) search, RAG product chat, and rule-based query understanding that skips the LLM when it isn't needed."
- **Evidence:** Mostly architecture/formulas/claims, **not measured results**. The page gives the RRF formula (0.7 lexical + 0.3 semantic), editorial boost values, an analytics-scoring formula, an intent example (`{"tab":"smartwatch","confidence":0.29,…}`), and one illustrative query-health sample (`total_searches: 142, zero_result_rate: 0.04`) — that's an example payload, not a benchmark. No latency, accuracy, or cost-savings measurements are shown; the "keeps LLM costs low" claim is unquantified. Release v1.2.0 published 2026-12-12 (API).
- **Verdict:** Claims + formulas + an example response; no benchmark evidence.

**7. StewardMem** — https://github.com/stewardmem/stewardmem
- **Claim:** "Self-hosted AI agent memory… shows where every answer came from, refuses to guess, and deletes for real." Deterministic retrieval, human-gated memory, provenance, tamper-evident HMAC-SHA256 audit chain.
- **Evidence:** The page asserts verifiable properties but the headline numbers are not shown on the page. It says "The test count in the badge above is real, counted by the build" (`scripts/badges.sh --verify-count`), and claims "UMP 1.0 L3 conformance is checked by a CI gate (ci.yml), not self-attested," plus `GET /ump/audit/verify` and `brain anchor --verify`. There is a `BENCHMARKS.md` file and an `evals/` folder (listed in the tree) and the page links "Benchmarks," but **no actual measured numbers appear in the supplied page text**. Dates: release v1.29.54 published 2026-12-12 (API); 2,795 commits shown.
- **Verdict:** Verifiable-process claims (CI-gated, build-counted) but no measured numbers on the page — details point to a separate BENCHMARKS.md not reproduced here.

**8. Company-Specific-Hybrid-RAG-api (Southwind Labs)** — https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api
- **Claim:** "Role-aware hybrid RAG API: Qdrant + BM25 with RRF and cross-encoder reranking, access control enforced at retrieval, input/output guardrails, and a role-scoped semantic cache."
- **Evidence:** Largely architectural claims, with one concrete test count: "**44 unit and flow tests run in CI** using stub encoders, a stub reranker and a stub LLM." Notably honest: it describes "the bug that shaped this project" where "an employee-role query about finance approval limits returned figures from restricted documents" (a real disclosed failure). It specifies a "650-token budget" and stage-level tracing. But **no latency, accuracy, or cost measurements** are shown. No release (API: none); 10 commits; no licence listed.
- **Verdict:** Claims + a stated CI test count + a disclosed bug fix; no benchmark numbers.

**9. deja-vu** — https://github.com/vshulcz/deja-vu
- **Claim:** "Zero-cloud local memory for 53 coding agents. Indexes session logs on disk, 590-token MCP schema, sub-ms search." (Page elsewhere says 477 schema tokens/turn.) No LLM calls, $0 API cost, SQLite FTS5, one Go binary.

- **Evidence:** The strongest evidence set, with checked-in artifacts and a date. It cites "Checked-in JSON artifacts under docs/benchmarks/" and reports: **LongMemEval-S 88.9% hit@1 (470-question), 88.2% hit@1 / 97.2% R@5 (500-question), LoCoMo 71.9% hit@1**; token cost "53,558 vs 126,222 tokens… (58% fewer tokens)"; store latency "0.7–0.8 ms median in-process lookup… ~50 ms no-op freshness check, 4% index footprint (232 MB on 5.7 GB)"; "13.6 s to index 19,195 sessions." It ships reproduce commands (`deja bench recall/context/block/prompt/ingest/read`). It also compares against named tools with numbers (claude-mem 0/100 day-zero, MemPalace 20/100, agentmemory 34/100, Mem0 forward-only) and distinguishes in-sample vs day-zero suites (36/100 hit@5 on its harder day-zero suite).
- **Dates:** release v0.25.6 published 2026-12-12 (API); benchmark artifacts in repo but specific report date not printed in the supplied text.
- **Verdict:** Evidence shown — quantified, artifact-backed, reproducible, with caveats distinguishing suite difficulty.

**10. memory-kernel** — https://github.com/wangshouyong/memory-kernel
- **Claim:** "Deterministic citation enforcement for long-term memory: append-only evidence ledger + mechanical citation checks." Judges each (claim, citation) pair for fabricated quotes, negation flips, time inversions, speaker mismatches, stale/superseded evidence. "Pure Python standard library. No network. No model inside the enforcement path."

- **Evidence:** Shows aggregate numbers with explicit caliber caveats. Reports the bundled retriever's "cross-session recall@10 is 77.8% on our internal claim→evidence probes (8,219-candidate pool)" and flags that "the often-quoted 96.7% same-session number is in-sample… and is not a capability claim." It publishes machine-readable aggregates in `results/aggregate/` and `docs/EVAL-SUMMARY.md` / `EVAL-RESULTS.md`, lists negative results ("cross-encoder reranking and all-cross-session dense fusion were negative on our data"), and states limits ("a verbatim but irrelevant citation still passes mechanical checks"). No dated release (API: none published); 3 commits; last commit 2026-12-11 (API).

- **Verdict:** Evidence shown — aggregate metrics with dataset kind/n/caliber caveats and disclosed negative results, though only aggregates (no per-probe rows) are released.

---

## Summary table

| Tool | Claims something concrete? | Evidence type on page | Measured numbers shown? | Date shown |
|---|---|---|---|---|
| neo4j-graphrag-python | Feature-rich official GraphRAG lib | Claims + test commands | No | release 1.24.0, 2026-11-10 |
| persistent-memory | Static memory, no LLM, accurate embeddings | Method + pass criteria | Pass criterion 0.999999; no tables | commit 2026-11-30 |
| xstitch | Cross-tool memory, BM25 | Claims + anecdote | No | none (no release) |
| Context-Trace | Cite/debug RAG; 10/10 held-out | Benchmark + honest negative result | Yes (10/10, 500-case, CIs) | release 1.3.0, 2026-10-01 |
| Lumen | Persistent brain, hybrid search | Dated benchmark report | Yes (p50/p95, P@1, throughput) | report 2026-04-21 |
| ISP | Cheap self-hosted hybrid search | Formulas + example payload | No real benchmark | release 1.2.0, 2026-12-12 |
| StewardMem | Audit/provenance, tamper-evident | Process claims, links BENCHMARKS.md | Not on page | release 1.29.54, 2026-12-12 |
| Southwind RAG | Role-aware hybrid RAG | 44 CI tests + disclosed bug | No latency/accuracy | none (no release) |
| deja-vu | Memory across 53 agents, sub-ms | Artifact-backed benchmarks vs rivals | Yes (hit@1, R@5, latency) | release 0.25.6, 2026-12-12 |
| memory-kernel | Deterministic citation checks | Aggregates + caliber caveats | Yes (77.8% recall@10; flags 96.7% as in-sample) | none (no release) |

**NOT CHECKED:** The actual contents of linked benchmark files (e.g., `docs/benchmarks/2026-04-21-lumenbench.md`, StewardMem's `BENCHMARKS.md`, Context-Trace's `SOTA_STATUS.md`, deja-vu's `docs/benchmarks/` JSON, memory-kernel's `EVAL-RESULTS.md`) were **not opened** — only their summaries as quoted on the repo README pages were available. So "evidence exists" here means "the README asserts it and cites a file/date"; I did not independently verify the underlying artifacts. Where a page gave no date for a claim, I said so rather than guessing.

**Rule followed:** No benchmark number, hit rate, or latency above was invented — each is quoted from the page or API facts you supplied. Where a page only claimed (neo4j, xstitch, ISP, Southwind, StewardMem's numbers) I marked it as claim-only.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

## Verdicts

**The controller is not described on any of these pages.** No page states what "controller" hardware, runtime, stack, or budget the decision is for (no OS, no language runtime, no RAM/CPU limits, no option for hosted vs self-hosted). Every verdict below is therefore made only against the tool's self-described properties, and each one is qualified accordingly. Per-item, I say plainly where the page didn't show enough.

---

**1. neo4j/neo4j-graphrag-python** — https://github.com/neo4j/neo4j-graphrag-python (API facts read 2026-12-13; last commit 2026-12-12T10:51:01Z; latest release 1.24.0 published 2026-11-10)
**Verdict: MAYBE**
- Why: It is a first-party, actively maintained Python library with a documented Python 3.10–3.14 support matrix, but it requires a running Neo4j instance plus (for RAG/KG building) at least one LLM provider extra and the APOC core library — so fit depends on whether the controller can run Neo4j and call an LLM.
- Page shows: "The official Neo4j GraphRAG package for Python"; Python support table 3.10–3.14; "at least one is required for RAG and KG Builder Pipeline"; "The APOC core library must be installed in your Neo4j instance in order to use this feature"; optional vector DB extras weaviate/pinecone/qdrant.
- Not shown: **The page never mentions your controller's OS, memory, or whether an external Neo4j server is permitted** — that is the deciding fact and it is NOT CHECKED.
- Note: API licence is `NOASSERTION`, while the repo tree lists `LICENSE.APACHE2.txt`, `LICENSE.PYTHON.txt`, `LICENSE.txt` and `NOTICE.txt` — the page does not state which terms apply, so licensing is NOT CHECKED beyond the file names.

**2. OmerBilgin21/persistent-memory (mem)** — https://github.com/OmerBilgin21/persistent-memory (API facts read 2026-12-13; last commit 2026-11-30T00:09:09Z; **no release published**; 0 stars)
**Verdict: MAYBE (leaning drop)**
- Why: Technically the cheapest possible fit — one static pure-Go binary, embedded GTE-small model, SQLite, no LLM calls and no daemon — but it is a solo, zero-star, never-released project whose only documented integration path is Claude Code hooks/MCP, and GPL-3.0 copyleft constrains redistribution.
- Page shows: "One static binary: pure Go (CGO_ENABLED=0) with the GTE-small model compiled in. That makes about 91MB, with no model download, no Python and no daemon at runtime"; requires "Go 1.27.3+"; "License GNU General Public License v3.0 … whoever distributes mem, or a modified version of it … must license that under GPLv3"; install is `git clone` + `make build` (no published binary); "Nothing schedules mem tidy yet; run it by hand or from cron."
- Not shown: **No statement of supported OS beyond "I only use it on macOS. Linux should behave the same" — Windows/appliance support is NOT CHECKED. No stability claim (no release, no version) for a production controller is NOT CHECKED.**

**3. raghavvbiyani/xstitch** — https://github.com/raghavvbiyani/xstitch (API facts read 2026-12-13; last commit 2026-05-12T13:59:50Z; **no release published**; 3 stars; 9 commits)
**Verdict: DROP**
- Why: It is a cross-tool agent memory layer with no releases, 9 commits, a 7-month-stale default branch (May–Dec 2026), and no stated hardware/runtime requirements beyond a pip install — nothing on the page supports running it as controller infrastructure.
- Page shows: "pip install xstitch"; "Zero dependencies Pure Python stdlib"; task data at `~/.ahcp/projects/`; integrations are MCP servers and instruction files (Cursor, Claude Code, Codex, etc.); "TTL cleanup Old task data (>45 days) is automatically pruned."
- Not shown: **The page gives no system requirements, no Python version, no supported OS and no release/versioning** — so "will it run on the controller" is NOT CHECKED. I dropped it on maturity/shelf-life signals (no release, stale), not on a stated incompatibility.

**4. samarth1412/Context-Trace** — https://github.com/samarth1412/Context-Trace (API facts read 2026-12-13; last commit 2026-10-01T20:51:23Z; latest release v1.3.0 published 2026-10-01T20:48:45Z; 0 stars)
**Verdict: MAYBE**
- Why: It is a real released (v1.3.0), MIT-licensed, local-first RAG/agent diagnostics SDK+CLI with an explicitly frozen held-out gate, but it is a debugging/forensics tool, not a runtime component, so it only "keeps" if the controller's job includes QA/validation.
- Page shows: "Latest release: ContextTrace 1.3.0, tested on Python 3.10 through 3.13"; "ContextTrace makes no network calls unless you point it at an endpoint or configure a judge provider"; "The frozen held-out gate passes 10/10 cases with zero missed declared losses and zero model or network calls"; "ContextTrace is a diagnostic tool, not a correctness proof."
- Not shown: **The page does not say whether a controller has any role for an offline diagnostic CLI** — fit to your use case is NOT CHECKED.

**5. Sardor-M/lumen** — https://github.com/Sardor-M/lumen (API facts read 2026-12-13; last commit 2026-06-24T23:25:18Z; latest release v0.3.0 published 2026-05-29; 11 stars)
**Verdict: MAYBE (leaning drop)**
- Why: It is a substantial TypeScript/SQLite knowledge-graph brain with benchmarked sub-millisecond search and MIT licence, but it needs Node 22+, ships as an npm package with a Next.js dashboard and relay, and its OWN readme states sync is not end-to-end complete — heavy for a controller.
- Page shows: "Lumen runs on Node 22+"; "npx lumen-kb init"; "pnpm test # vitest suite (700+ tests)"; "Per-op apply rules / LWW conflict resolution (Tier 5e) — … the last piece needed for end-to-end multi-device sync"; "100% local No data leaves the box unless you opt into compile/enrich/ask".
- Not shown: **The page never states CPU/RAM footprint of the server + web UI, nor any non-Node runtime** — controller capacity fit is NOT CHECKED.

**6. shekharmaheshwari/intelligent-search-platform** — https://github.com/shekharmaheshwari/intelligent-search-platform (API facts read 2026-12-13; last commit 2026-12-12T20:40:05Z; latest release v1.2.0 published 2026-12-12; 50 stars; Apache-2.0)
**Verdict: DROP (for a controller) / MAYBE if a server is available**
- Why: It is an actively maintained, released, Apache-2.0 full search platform, but it is a multi-container server stack (Postgres + Typesense + Redis + Vault + API + UI) with outbound telemetry on by default — not controller-shaped, and the telemetry is a governance problem.
- Page shows: architecture lists `isp-db :5432 (PostgreSQL)`, `typesense :8108`, `isp-redis :6379`, `isp-vault :8200`, `isp-api :8001`, `isp-ui :3001`; "ISP sends an anonymous ping when the API starts and once a day after that … It is on by default and easy to turn off"; turn off with `TELEMETRY_ENABLED=false` or `DO_NOT_TRACK=1`; `ISP_VERSION=1.2.0`.
- Not shown: **No stated minimum hardware and no statement about running without Docker** — a controller-class deployment is NOT CHECKED.

**7. stewardmem/stewardmem** — https://github.com/stewardmem/stewardmem (API facts read 2026-12-13; last commit 2026-12-12T14:37:00Z; latest release v1.29.54 published 2026-12-12; 0 stars; Apache-2.0)
**Verdict: MAYBE**
- Why: It is the best-matched design for a governed/auditable controller — one Rust binary, one SQLite file, local-only on 127.0.0.1, HMAC-SHA256 hash-chained audit log, human-gated memory, deterministic retrieval with no model in the search path — but it is at 0 stars with no independent verification of its claims beyond its own CI gates.
- Page shows: "One open-source Rust binary. One SQLite file. No cloud, no account, no subscription"; "The server listens on 127.0.0.1:8765, reachable only from your machine"; "Memory search never calls an AI model"; "Every write lands in a keyed hash chain (HMAC-SHA256)"; build: "git clone … cargo build --release --features bench --bin brain-server --bin brain --bin mcp"; "UMP 1.0 L3 conformance is checked by a CI gate (ci.yml), not self-attested"; "The test count … not selfcheck-verified."
- Not shown: **No minimum Rust version, no target-architecture/CPU requirements, and the macOS path is a TestFlight beta** — whether it runs on the controller's OS/arch is NOT CHECKED. Its "does not invent facts"/audit claims are self-reported, so correctness is NOT independently CHECKED.

**8. SubramanyaS27/Company-Specific-Hybrid-RAG-api** — https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api (API facts read 2026-12-13; last commit 2026-12-02T06:02:55Z; **no release**; 0 stars; **no licence listed**)
**Verdict: DROP**
- Why: A 10-commit demo whose own readme says the Docker image needs ~2 GB RAM to load PyTorch, that it is built on a fictional company corpus, and that it has **no licence at all** — unusable and unlicensable for a controller.
- Page shows: "The image needs roughly 2 GB of RAM because it loads PyTorch models, so it will not fit on 512 MB free tiers"; "Southwind Labs is a fictional 300-person software company"; "Generation Groq, openai/gpt-oss-20b" (requires a Groq API key); API facts: `licence (SPDX): none listed`.
- Not shown: **No licence = terms of use are NOT CHECKED and cannot be assumed.** Whether it is maintained beyond the 10 commits is likewise not stated.

**9. vshulcz/deja-vu** — https://github.com/vshulcz/deja-vu (API facts read 2026-12-13; last commit 2026-12-12T19:33:15Z; latest release v0.25.6 published 2026-12-12; 1820 stars; MIT)
**Verdict: MAYBE**
- Why: It is the most credible small-footprint option on the list — one Go binary, no daemon, SQLite FTS5, 0 LLM calls, MIT, 1.8k stars, released days ago — but it is a *coding-agent transcript indexer* (reads `~/.claude`, Cursor, etc.), so it only keeps if the controller's job is agent-memory recall from existing session logs.
- Page shows: "0 LLM calls, $0 API cost · SQLite FTS5 · one Go binary"; "18.6 MB Go binary, no daemon"; "Indexing and search run locally with no remote inference"; network only for `deja update`/`deja sync ssh`/doctor version checks/"a daily release version check (`DEJA_OFFLINE=1` or `DEJA_NO_UPDATE_NOTICE=1` disables it)"; "88.9% hit@1 on the 470-question LongMemEval-S cleaned set".
- Not shown: **The page does not state supported controller OS/arch beyond installers (macOS/Linux, Windows via Scoop/winget) nor any RAM floor** — capacity fit is NOT CHECKED. Its benchmark numbers are self-run ("Every driver, corpus, and tools/list token counter … is in this repo") and not independently verified.

**10. wangshouyong/memory-kernel** — https://github.com/wangshouyong/memory-kernel (API facts read 2026-12-13; last commit 2026-12-11T15:39:11Z; **no release**; 0 stars; Apache-2.0 code / CC-BY-4.0 docs; 3 commits)
**Verdict: DROP**
- Why: It is a tiny, dependency-free Python standard-library enforcement kernel that would run anywhere — but it explicitly says it is "not a memory database, a retrieval system, or a hosted product", has 3 commits total and no release, and admits its own bundled retriever is "not for production".
- Page shows: "Pure Python standard library. No network. No model inside the enforcement path"; "What this is not: a memory database, a retrieval system, or a hosted product"; "It is naive BM25 + char n-gram + RRF and is not for production"; "Version 0.x: contracts may evolve; every contract change ships with a version number"; "a kernel, not a database: 8k-message demo works; 100k needs index engineering".
- Not shown: **No supported Python version is stated, and no release exists** — runtime fit and stability are NOT CHECKED.

---

## Where the pages didn't show enough to decide (summary)

- **The controller itself is never described on any page** — no OS, arch, RAM/CPU, runtime policy, network policy, or licencing policy. Every verdict above is conditional on that missing context and should be re-checked against it.
- **Explicit "not enough to decide" items:** Neo4j GraphRAG's licence status (API says `NOASSERTION` vs. multiple LICENSE files); all ten tools' hardware floors and OS/arch support in controller terms; independent verification of deja-vu, lumen, stewardmem and mem benchmark/audit claims; and the Company-Specific repo's complete absence of a licence.
- **No page compares these tools to each other or to a controller requirement**, so cross-tool ranking (e.g. stewardmem vs. deja-vu) is my inference from their own stated properties, not a claim made on any page.

