# DeepSeek research for #503: DeepSeek check D4: T2 memory and RAG, strong-fit tools part 2 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 257,283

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
- https://claude.ai/code

Fetch notes:
- https://claude.ai/code: could not be read (HTTPError)

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

I answered only from the supplied source pages. Across all ten, none of them display a dated "last commit" timestamp, a release date, or an "archived" banner in the captured text.

**Per-tool findings**

1. **neo4j/neo4j-graphrag-python** — https://github.com/neo4j/neo4j-graphrag-python
   - Commit count: "609 Commits" — no date shown.
   - Latest release date: NOT CHECKED — the "Releases" link text appears with no date, tag, or content.
   - Archived: NOT CHECKED — no archive notice appears on the page.
   - Closest maintenance statement (undated): "with the added assurance of long-term support and maintenance directly from Neo4j."

2. **OmerBilgin21/persistent-memory** — https://github.com/OmerBilgin21/persistent-memory
   - Commit count: "145 Commits" — no date shown.
   - Release date: NOT CHECKED — "Releases" present as a label only, no date/tag.
   - Archived: NOT CHECKED — no archive notice shown.

3. **raghavvbiyani/xstitch** — https://github.com/raghavvbiyani/xstitch
   - Commit count: "9 Commits" — no date shown.
   - Release date: NOT CHECKED — no dated release visible.
   - Archived: NOT CHECKED — no archive notice shown.

4. **samarth1412/Context-Trace** — https://github.com/samarth1412/Context-Trace
   - Commit count: "214 Commits" — no date shown.
   - Version stated: "Latest release: ContextTrace 1.3.0" and a link to `releases/tag/v1.3.0` — **no date is displayed** for v1.3.0.
   - Archived: NOT CHECKED — no archive notice shown.

5. **Sardor-M/lumen** — https://github.com/Sardor-M/lumen
   - Commit count: "268 Commits" — no date shown.
   - Release date: NOT CHECKED — no dated release visible.
   - Archived: NOT CHECKED — no archive notice shown.
   - Only dated artifact on the page: a benchmark report path "docs/benchmarks/2026-04-21-lumenbench.md" — this is a benchmark file name, not a commit or release date, so it is not evidence of last release.

6. **shekharmaheshwari/intelligent-search-platform** — https://github.com/shekharmaheshwari/intelligent-search-platform
   - Commit count: "330 Commits" — no date shown.
   - Release date: NOT CHECKED — page references "published on every release" and an example `ISP_VERSION=1.2.0`, but shows no release date.
   - Archived: NOT CHECKED — no archive notice shown.

7. **stewardmem/stewardmem** — https://github.com/stewardmem/stewardmem
   - Commit count: "2,795 Commits" — no date shown.
   - Release date: NOT CHECKED — "releases page" is linked, no date/tag displayed.
   - Archived: NOT CHECKED — no archive notice shown.
   - Dated artifact present: a file named "IMPROVE04_EVIDENCE_2026-11-07.md" — this is a filename date, not a commit or release date, so not usable as maintenance evidence.

8. **SubramanyaS27/Company-Specific-Hybrid-RAG-api** — https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api
   - Commit count: "10 Commits" — no date shown.
   - Release date: NOT CHECKED — no releases displayed (only "Releases" label).
   - Archived: NOT CHECKED — no archive notice shown.

9. **vshulcz/deja-vu** — https://github.com/vshulcz/deja-vu
   - Commit count: "3,048 Commits" — no date shown.
   - Release date: NOT CHECKED — "latest release" referenced (e.g. `.mcpb` bundle, Windows zip) but no date displayed.
   - Archived: NOT CHECKED — no archive notice shown.

10. **wangshouyong/memory-kernel** — https://github.com/wangshouyong/memory-kernel
    - Commit count: "3 Commits" — no date shown.
    - Release date: NOT CHECKED — no releases visible; page states "Version 0.x: contracts may evolve" with no date.
    - Archived: NOT CHECKED — no archive notice shown.

**Summary**
- Last commit date for each tool: NOT CHECKED — the pages show only commit *counts* ("History N Commits"), never a date on the commit rows or a "last commit" timestamp.
- Last release date: NOT CHECKED for all ten — no page displays a release date; only version labels (e.g. ContextTrace 1.3.0, ISP 1.2.0) appear, undated.
- Archived: NOT CHECKED for all ten — none of the pages shows an archive banner. Absence of a banner in text is not proof either way, so I am not inferring "not archived."

I did not fill any of these gaps from outside the provided pages.


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

**Licences shown on each tool's page** (all links GitHub repo roots; no separate "last updated" date is displayed on any of these pages, so no date is given for claims):

| Tool | Licence shown | Category |
|---|---|---|
| neo4j-graphrag-python — https://github.com/neo4j/neo4j-graphrag-python | No single SPDX label on the page; the file tree lists `LICENSE.APACHE2.txt`, `LICENSE.PYTHON.txt`, `LICENSE.txt`, `NOTICE.txt` | Permissive (Apache 2.0 + Python licence files) |
| persistent-memory — https://github.com/OmerBilgin21/persistent-memory | "GPL-3.0 license" (sidebar + README: "License GNU General Public License v3.0") | Copyleft (GPL-3.0) |
| xstitch — https://github.com/raghavvbiyani/xstitch | "MIT license" (sidebar + README: "MIT License. See LICENSE for details.") | Permissive (MIT) |
| Context-Trace — https://github.com/samarth1412/Context-Trace | "MIT license" (sidebar) | Permissive (MIT) |
| lumen — https://github.com/Sardor-M/lumen | Sidebar: "MIT license"; README: "License MIT — see LICENSE.md" (file tree shows `LICENSE.txt`) | Permissive (MIT) |
| intelligent-search-platform — https://github.com/shekharmaheshwari/intelligent-search-platform | "Apache-2.0 license"; README: "Licensed under the Apache License, Version 2.0. See NOTICE" | Permissive (Apache-2.0) |
| stewardmem — https://github.com/stewardmem/stewardmem | "Apache-2.0 license"; README: "License Apache 2.0. See LICENSE." | Permissive (Apache-2.0) |
| Company-Specific-Hybrid-RAG-api — https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api | **None shown.** Repository files list only README; the Resources sidebar shows "Readme" and "Activity" with no licence entry; the README body given contains no licence section. | None shown |
| deja-vu — https://github.com/vshulcz/deja-vu | "MIT license" (sidebar); README footer "MIT © Vladislav Shulcz" | Permissive (MIT) |
| memory-kernel — https://github.com/wangshouyong/memory-kernel | "Apache-2.0, License licenses found"; README: "code Apache-2.0, docs CC-BY-4.0" | Permissive (Apache-2.0 for code; docs CC-BY-4.0 = "something else") |

**NOT CHECKED / caveats:**
- **Dates:** none of the source pages show a licence date or a "last updated" date, so no dates can be attached to these claims.
- **neo4j-graphrag-python:** the page never names the licence in running text ("Resources: Readme License Contributing…" is just a nav menu) and does not state a single SPDX identifier; the classification as permissive rests only on the licence file names in the file tree (`LICENSE.APACHE2.txt`). The actual licence terms were not read — NOT CHECKED.
- **Company-Specific-Hybrid-RAG-api:** no licence field, badge, or licence section appears anywhere on the page. I cannot say the repo is unlicensed in fact — only that the page shows none.
- **memory-kernel:** "Apache-2.0, License licenses found" indicates multiple licence files (`LICENSE`, `LICENSE-DOCS.md`); the docs licence (CC-BY-4.0) is neither a permissive software licence nor copyleft — it falls under "something else".
- No page among these sources shows a copyleft licence other than persistent-memory's GPL-3.0; none shows AGPL or BSD.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

None of the pages state both facts for any tool — i.e., none document Windows support together with the ability to be driven by an OpenAI-compatible endpoint (local Ollama or GitHub Copilot). Below is what each page actually shows.

**neo4j-graphrag-python** (https://github.com/neo4j/neo4j-graphrag-python)
- OpenAI-compatible/Ollama: partially. It lists `ollama` and `openai` pip extras ("LLMs from Ollama", "LLMs from OpenAI (including AzureOpenAI)"). No page date shown.
- Windows: only a tangential mention — "On Linux/Windows this resolves torch from the CUDA index." No page date shown.
- GitHub Copilot driving it: NOT CHECKED — the page never mentions Copilot.

**persistent-memory** (https://github.com/OmerBilgin21/persistent-memory)
- Windows: not supported per the page — "I only use it on macOS. Linux should behave the same, since unlinking the memory-mapped model folder is safe on any unix." No Windows claim. No page date shown.
- OpenAI-compatible endpoint / Ollama / Copilot: NOT CHECKED — explicitly "never calls a language model," "no LLM calls." Not applicable.

**xstitch** (https://github.com/raghavvbiyani/xstitch)
- Copilot: partially — table lists "Copilot CLI | MCP server." No page date shown.
- Windows: NOT CHECKED — no Windows mention.
- OpenAI-compatible/Ollama: NOT CHECKED — page lists only "Optional semantic search… sentence-transformer embeddings"; no Ollama/OpenAI endpoint mention.

**Context-Trace** (https://github.com/samarth1412/Context-Trace)
- OpenAI-compatible/Ollama: yes for the "judge" mode — "Higher-accuracy local LLM judging through Ollama, LM Studio, vLLM, or a local OpenAI-compatible server." No page date shown.
- Windows: NOT CHECKED (though env examples use `C:/models/...` paths).
- GitHub Copilot: NOT CHECKED — not mentioned.

**lumen** (https://github.com/Sardor-M/lumen)
- Ollama/OpenAI-compatible: yes — "An LLM (Anthropic / OpenRouter / Ollama — you choose)"; also `OLLAMA_HOST` env var. No page date shown (benchmark report dated 2026-04-21).
- Windows: NOT CHECKED — no Windows mention (Node 22+ only).
- GitHub Copilot: NOT CHECKED — not mentioned.

**intelligent-search-platform** (https://github.com/shekharmaheshwari/intelligent-search-platform)
- OpenAI-compatible/Ollama: yes — "Works with OpenAI, Claude, Gemini, Groq, Ollama, or LiteLLM"; embedding model "Custom | Any OpenAI-compatible endpoint." No page date shown.
- Windows: NOT CHECKED — deployment is Docker/EC2/Linux scripts only.
- GitHub Copilot: NOT CHECKED — not mentioned.

**stewardmem** (https://github.com/stewardmem/stewardmem)
- Windows: NOT CHECKED — "From source (macOS or Linux)."
- OpenAI-compatible/Ollama: NOT CHECKED — no such endpoint mentioned; "a model the operator sets up," on-device default.
- GitHub Copilot: NOT CHECKED — MCP clients listed are Claude Desktop, Cursor, Windsurf, plus an OpenClaw plugin; no Copilot.

**Company-Specific-Hybrid-RAG-api** (https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api)
- Windows: only activation instructions — "source .venv/bin/activate # Windows: .venv\Scripts\activate". No page date shown.
- OpenAI-compatible/Ollama/Copilot: NOT CHECKED — generation is "Groq, openai/gpt-oss-20b"; no Ollama or OpenAI-compatible endpoint option, no Copilot mention.

**deja-vu** (https://github.com/vshulcz/deja-vu)
- Windows: yes for installation — "Also via Scoop/winget on Windows"; "install.sh targets macOS and Linux and exits with unsupported OS on Windows. On Windows, install via Scoop or winget…". No page date shown.
- OpenAI-compatible/Ollama: yes for embeddings only — "Point deja embed at a local Ollama, LM Studio, or OpenAI-compatible embeddings endpoint with DEJA_EMBED_URL." It is explicitly "0 LLM calls."
- GitHub Copilot: yes as a harness — "Copilot CLI ✅ ✅ ✅ ✅ ✅ ✅" and "VS Code Copilot Chat ✅ ✅ ✅ ✅ ✕ ✅". So Copilot can drive it via MCP/hooks.

**memory-kernel** (https://github.com/wangshouyong/memory-kernel)
- Windows: NOT CHECKED — no OS mention.
- OpenAI-compatible/Ollama: NOT CHECKED — "No network. No model inside the enforcement path"; "Model-agnostic and offline-capable," but no OpenAI-compatible endpoint described.
- GitHub Copilot: NOT CHECKED — not mentioned.

Bottom line: no single source page documents both Windows support and OpenAI-compatible/Ollama-or-Copilot driving. The closest are deja-vu (Windows install + Copilot harness + Ollama/OpenAI-compatible embeddings, but no LLM calls) and lumen (Ollama/OpenAI-compatible LLM choice, but no Windows statement). Any "each tool" answer would require guessing, so I'm not asserting it.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

## What each tool claims, and what the page actually shows

### 1. neo4j/neo4j-graphrag-python
**Link:** https://github.com/neo4j/neo4j-graphrag-python (no date shown on page)

**Claimed function:** "The official Neo4j GraphRAG package for Python enables developers to build graph retrieval augmented generation (GraphRAG) applications using the power of Neo4j and Python." It describes itself as "a robust, feature-rich, and high-performance solution." The page documents: Knowledge Graph construction (Pipeline / SimpleKGPipeline), vector index creation and population, retrievers (e.g., VectorRetriever, Text2CypherRetriever), and a GraphRAG generation pipeline.

**Evidence:** **Claims only — no benchmarks or measured numbers.** The phrase "high-performance" is asserted with no latency, accuracy, or comparison figures anywhere on the page. It mentions a test suite exists and how to run it (`uv run pytest tests/unit`, `uv run pytest tests/e2e`), but reports no test counts or results, and no measured performance numbers.

---

### 2. OmerBilgin21/persistent-memory ("mem")
**Link:** https://github.com/OmerBilgin21/persistent-memory (no date shown on page)

**Claimed function:** "A local, long-term memory for coding agents. It's one static Go binary with an embedded embedding model, one SQLite file and an MCP server." Agents save short facts into topics; on each prompt, mem injects only facts that "clearly stand out," rejects duplicates, decays unused facts, and "never calls a language model."

**Evidence:** **Mostly claims, with some stated but unshown measurements.**
- **Unverified numeric claims:** "about 91MB" binary size; tuned threshold values (e.g., duplicate cosine ≥ 0.906, injection threshold 0.865, 539-byte fact cap) stated as coming from a tuner run; a claim that the tuner "converged at 539 bytes after round 2."
- **Benchmark method described, results asserted:** "make run_benchmark checks that aikit's pure-Go GTE-small produces the same vectors as the original Python model… Pass: every input scores a cosine of at least about 0.999999." No benchmark output, report, or committed result file is shown on the page.
- **Model comparison claim:** GTE-small "stayed after an offline comparison… against gte-base, bge-small/base, e5-small/base, arctic-embed s/m, MiniLM-L6 and mxbai-large… None did better." No numbers shown.
- **Note on the tuner:** the page says the labelled example set is "local and gitignored," so the tuning evidence is not in the repo.

**Verdict:** Claims plus described methodology; no displayed benchmark output or measured result tables.

---

### 3. raghavvbiyani/xstitch
**Link:** https://github.com/raghavvbiyani/xstitch (no date shown on page)

**Claimed function:** "Cross-tool memory for AI agents… Stitch context across Cursor, Claude Code, Codex, Gemini CLI, Windsurf, Copilot, and 9+ AI tools." Preserves decisions, failed experiments and warnings across sessions; zero dependencies, MCP + instruction files, BM25 relevance search.

**Evidence:** **Claims only — no benchmarks or measured numbers.**
- Features are described qualitatively ("BM25 relevance matching," "trigram fuzzy matching," "safe context routing").
- The stated differentiators ("Saves tokens," "4-tool demo, zero context loss") are asserted, not measured. The "4-tool demo" is described as something "we built," with no reproduction data, metrics, or link to results shown on the page.
- A comparison table ("vs. Other Tools") makes qualitative superiority claims ("Stitch is the only tool that actively transfers meaningful context") with no test data.
- It references running `python -m pytest tests/ -v` but reports no test counts or results.

**Verdict:** Pure marketing claims; no benchmarks, tests, or measured numbers shown.

---

### 4. samarth1412/Context-Trace
**Link:** https://github.com/samarth1412/Context-Trace (no date shown on page)

**Claimed function:** "Local-first evidence-chain forensics for RAG and AI agents." A Python SDK and CLI for tracing a failed answer from query through retrieved context, answer claims, citations, verdicts, root cause, and repair guidance; classifies claims as supported / partially_supported / unsupported / unverifiable / contradicted; generates CI regression tests.

**Evidence:** **This page is the strongest on evidence — it shows specific benchmark/test claims with links to artifacts, though the numbers themselves are not printed in the README.**
- **Stated benchmark results:** "The frozen held-out gate passes 10/10 cases with zero missed declared losses and zero model or network calls" (release 1.3.0 section).
- **Benchmark infrastructure named and linked:** ContextTrace-Bench with `--case-set all` (500 cases: curated real-doc + deterministic generated variants), a 150-case `public_holdout`, "deterministic 95% case-bootstrap confidence intervals," and artifacts written to `benchmarks/contexttrace_bench/out/`. It links METHODOLOGY.md, BASELINES.md, DIAG150.md, AUDIT.md, and SOTA_STATUS.md.
- **Honest negative result reported:** the opt-in `hybrid_v2` verifier "in a frozen controlled study… caught more faults but produced substantially more real alarms and underperformed the stable default on the balanced release-gate measure."
- **Caveats stated:** "Treat the default 500-case run as verifier-readiness evidence; publish full competitor rows and independent external dataset results before making broad superiority claims."

**Verdict:** Not just claims — the page reports benchmark design, pass counts (10/10 frozen gate; 500-case and 150-case holdout sets), and even a negative result, with pointers to committed benchmark cards and runbooks. **Actual headline metric values are not reproduced in the README itself** (they live in the linked `benchmarks/…` files, which are not among the source pages provided), so I cannot verify the specific accuracy numbers from the provided text.

---

### 5. Sardor-M/lumen
**Link:** https://github.com/Sardor-M/lumen (no date shown on page)

**Claimed function:** "A persistent brain for Claude Code, Cursor, Codex, and any MCP-compatible agent. One SQLite file · local-first · 23 MCP tools · E2E-encrypted cross-device sync." Provides a SQLite knowledge graph + replayable trajectories, queryable over MCP; hybrid search (BM25 + TF-IDF + vector with RRF fusion), PageRank-ranked retrieval, etc.

**Evidence:** **Real, specific benchmark numbers with a reproduction method and a dated report.**
- Points to a committed report: `docs/benchmarks/2026-04-21-lumenbench.md` — "6 categories, all pass, 5.1s total wall time, Node 23 / WAL mode."
- **Measured numbers shown in tables**, e.g.:
  - Search latency 1K chunks (RRF): p50 0.56 ms · p95 0.70 ms
  - Search latency 10K chunks (RRF): p50 6.22 ms · p95 7.53 ms
  - Search quality: P@1 100% · MRR 1.000 · nDCG@5 0.908 (vs. bm25 33.3% P@1)
  - Ingest throughput (markdown): 26,689 docs/sec · 33.1 MB/sec
  - Graph operations: 12/12 correctness checks pass
  - MCP contract: 10/10 tools pass
  - Adversarial robustness: PASS
- **Reproduction instructions given:** `npx tsx benchmarks/runner/all.ts`, single-category runners, in-process against a fresh temp SQLite, no LLM/network, report written to `docs/benchmarks/YYYY-MM-DD-lumenbench.md`.
- **Caveat:** the page notes the search-quality set is "a curated 22-doc corpus, 15 graded queries" — a small set — and that agent-side savings numbers come from "self-measured telemetry" from your own `query_log`, described as "no benchmarks needed."

**Verdict:** Real evidence — the page shows actual measured benchmark tables and how to reproduce them, though the search-quality corpus is small.

---

### 6. shekharmaheshwari/intelligent-search-platform (ISP)
**Link:** https://github.com/shekharmaheshwari/intelligent-search-platform (no date shown on page)

**Claimed function:** "A self-contained search backend that indexes content from REST APIs and sitemaps into Typesense, generates vector embeddings… and exposes hybrid (lexical + semantic) search." A self-hosted AI search + chat platform that "keeps LLM costs low" via a rule-based query understanding that skips the LLM when not needed. Works with OpenAI/Claude/Gemini/Groq/Ollama/LiteLLM.

**Evidence:** **Claims only — no benchmark or measured performance numbers.**
- The RRF scoring formula is given (`0.7/(rank_lexical+60) + 0.3/(rank_semantic+60)`) and editorial boosts are listed, and the analytics scoring formula (`1/log2(rank+2)`, clicks 10× impressions) is specified — these are **formulas/weights, not measured results.**
- The cost-saving claim ("keeps LLM costs low," "skips the LLM when it isn't needed") is asserted with no measured cost, latency, or accuracy comparison.
- The "Launch your AI-powered store search in 3 minutes" line is a claim, not a timed measurement.
- No benchmark suite, test counts, or performance tables appear.

**Verdict:** Claims plus documented formulas; no benchmarks or measured numbers shown.

---

### 7. stewardmem/stewardmem
**Link:** https://github.com/stewardmem/stewardmem (no date shown on page)

**Claimed function:** "Self-hosted AI agent memory… shows where every answer came from, refuses to guess, and deletes for real. One open-source Rust binary. One SQLite file." Governed, local-first memory with deterministic retrieval, human-gated memory, provenance, and tamper-evident audit (HMAC-SHA256 hash chain).

**Evidence:** **Mostly claims; evidence is referenced but not displayed on the page.**
- It states "The test count comes from the build, never from a hand (`scripts/badges.sh --verify-count`…)" and references a test-count badge — **but no test count number is shown in the provided text.**
- Conformance claim: "UMP 1.0 L3 conformance is checked by a CI gate (ci.yml), not self-attested" — a specific, checkable claim, but no result shown.
- There is a `BENCHMARKS.md` file and an `evals/` folder in the repo listing, and "Benchmarks" appears as a section, but **no benchmark numbers or measured results are shown on the page.**
- Audit/tamper-evidence is described (`GET /ump/audit/verify`, `brain anchor --verify`), but no measured audit performance is given.

**Verdict:** Claims; the page points to a benchmarks file and a CI-gated test count but displays no actual measured numbers.

---

### 8. SubramanyaS27/Company-Specific-Hybrid-RAG-api ("Southwind Labs")
**Link:** https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api (no date shown on page)

**Claimed function:** "A role-aware hybrid RAG system that answers company questions with citations, refuses what your role can't see, and screens every request and response." Dense (Qdrant + BGE-small) + BM25 retrieval merged with RRF (k=60), cross-encoder reranker, RBAC enforced at retrieval, input/output guardrails, role-scoped semantic cache, Groq `gpt-oss-20b` generation.

**Evidence:** **Some concrete, checkable test evidence — but no accuracy/performance benchmarks.**
- **Real test evidence:** "44 unit and flow tests run in CI using stub encoders, a stub reranker and a stub LLM, covering access policy, guardrails, caching and the full request path." (`python -m pytest -q`, runs "without downloading any model").
- **Build-time check:** "ingest_sections.py fails the build if a restricted chunk would be visible to a lower role."
- **Concrete configuration numbers** (not performance results): RRF k=60, 650-token context budget / 250 framing / 500 answer, temperature 0.2, hard 2 GB RAM requirement.
- **A real bug and fix described:** an employee-role query returned restricted finance data due to a normalizer ignoring `allowed_roles` and a fail-open role check — an honest reliability anecdote, but not a benchmark.
- **No measurable accuracy/retrieval-quality benchmarks** (no recall@k, no latency numbers, no before/after quality comparison) are shown.

**Verdict:** Real test-count and CI/build-gate claims (44 tests, ingest fails closed), but **no performance or accuracy benchmarks** — the security/scoping efficacy is described, not measured.

---

### 9. vshulcz/deja-vu
**Link:** https://github.com/vshulcz/deja-vu (no date shown on page)

**Claimed function:** "Instant local memory for 53 coding agents — reads the session logs already on your disk. Cross-agent handoff · encrypted SSH sync · 0 LLM calls, $0 API cost · SQLite FTS5 · one Go binary." Indexes existing agent transcripts in place and exposes history via TUI, CLI, MCP server, and hooks.

**Evidence:** **The most benchmark-heavy page, with specific numbers and named benchmark drivers/artifacts — but these are self-reported.**
- **Specific measured claims shown:** "88.9% hit@1 on the 470-question LongMemEval-S cleaned set (88.2% hit@1, 97.2% R@5 on all 500 questions), LoCoMo 71.9% hit@1, 58% token reduction on repeated repository tasks, and 0.7–0.8 ms in-process lookups (`deja bench recall`)."
- **Token/latency detail:** 53,558 vs 126,222 tokens (58% fewer); 477 schema tokens/turn; 13.6 s to index 19,195 sessions (97 ms p50); ~26 ms first answer; 4% index footprint (232 MB on 5.7 GB).
- **Reproduction method:** names six bench drivers (`deja bench recall / context / block / prompt / ingest / read`), says checked-in JSON artifacts live under `docs/benchmarks/`, and provides links to "day-zero benchmark," "full comparison," and "LongMemEval & LoCoMo runs."
- **Comparison table** with per-tool numbers (build time, schema tokens, hit@5, footprint) across deja-vu, claude-mem, MemPalace, agentmemory, Mem0.
- **Caveats:** it distinguishes "36/100 hit@5 is the harder 100-query raw-transcript day-zero suite" vs. LongMemEval numbers, and notes some harness rows are partial. These are **self-reported benchmark results**, not independent third-party validation.

**Verdict:** Real, specific, reproducible-sounding benchmark numbers with named drivers and stored artifacts — the most quantitative page besides lumen. Still self-reported, not independently verified on this page.

---

### 10. wangshouyong/memory-kernel
**Link:** https://github.com/wangshouyong/memory-kernel (no date shown on page)

**Claimed function:** "A small, dependency-free kernel that makes an AI assistant's citations checkable." Provides (1) an append-only, tamper-evident evidence ledger and (2) a deterministic enforcement layer that judges every (claim, citation) pair — fabricated quotes, negation flips, time inversions, speaker mismatches, stale/superseded evidence, redundant citations. Explicitly "not a memory database, a retrieval system, or a hosted product."

**Evidence:** **Reports evaluation results with stated sample sizes and caliber caveats, but the actual figures are not printed in the README.**
- **Retrieval numbers with caveats:** "The bundled retriever's cross-session recall@10 is 77.8% on our internal claim→evidence probes (8,219-candidate pool). The often-quoted 96.7% same-session number is in-sample (8 candidates on median) and is not a capability claim."
- **Negative results reported honestly:** "Cross-encoder reranking and all-cross-session dense fusion were negative on our data (a preference-guarded conditional dense routing was adopted internally after a one-shot n=150 test, but it is not part of the reference demo)." Also a scale note: "8k-message demo works; 100k needs index engineering."
- **Evaluation artifacts referenced:** `docs/EVAL-SUMMARY.md`, `docs/EVAL-RESULTS.md`, `results/aggregate/` (machine-readable aggregates); guarantees "aggregate numbers only — no per-probe rows, no real chat excerpts, no private corpora"; flags in-sample numbers as "not citable."
- **Test suite referenced:** `python -m unittest discover -s tests` (no test count given).
- **Limitations stated candidly:** "a verbatim but irrelevant citation still passes mechanical checks; truth is not guaranteed" (docs/ALGO-CEILING.md).

**Verdict:** Real evaluation claims with specific cited metrics (77.8% recall@10, 96.7% in-sample) and honest negative results — but the README defers most numbers to `EVAL-SUMMARY.md` / `EVAL-RESULTS.md`, which are **not among the provided source pages**, so I cannot confirm the full result set here.

---

## Summary table

| Tool | Link (no dates shown on any page) | Real measured evidence? |
|---|---|---|
| neo4j-graphrag-python | github.com/neo4j/neo4j-graphrag-python | ❌ Claims only ("high-performance" unquantified) |
| persistent-memory (mem) | github.com/OmerBilgin21/persistent-memory | ⚠️ Described benchmark + tuned thresholds, no results shown |
| xstitch | github.com/raghavvbiyani/xstitch | ❌ Claims only |
| Context-Trace | github.com/samarth1412/Context-Trace | ✅ Benchmark design + 10/10 gate + honest negative result (full numbers in linked files) |
| lumen | github.com/Sardor-M/lumen | ✅ Real benchmark tables + reproduction + dated report |
| intelligent-search-platform | github.com/shekharmaheshwari/intelligent-search-platform | ❌ Claims + formulas, no benchmarks |
| stewardmem | github.com/stewardmem/stewardmem | ⚠️ Points to BENCHMARKS.md / CI test-count but shows no numbers |
| Company-Specific-Hybrid-RAG-api | github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api | ⚠️ 44 CI tests + build-gate claims; no accuracy/perf benchmarks |
| deja-vu | github.com/vshulcz/deja-vu | ✅ Extensive self-reported benchmark numbers + drivers |
| memory-kernel | github.com/wangshouyong/memory-kernel | ✅ Stated metrics with caliber caveats (most numbers in linked eval docs) |

## NOT CHECKED
- **Dates:** None of the ten GitHub pages, as provided, display a commit date, release date, or "last updated" date in the captured text. I cannot supply per-claim dates. (lumen references a *dated benchmark report* — `docs/benchmarks/2026-04-21-lumenbench.md` — which is a document date, not a page date; deja-vu references example dates like "claude 2026-08-03" and "Jul 8" in sample output, not claim dates.)
- **Underlying benchmark files:** For Context-Trace, stewardmem, and memory-kernel, the actual numeric results live in files not included in the source set (`docs/EVAL-RESULTS.md`, `BENCHMARKS.md`, `benchmarks/contexttrace_bench/*`, etc.). I did not verify those figures and am not guessing them.
- **Independence:** All benchmark numbers above are **self-reported by each project**; no independent third-party validation is shown on any page.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

**On the sources as given: the pages do not identify the controller.** No page names a controller, model, agent framework, stack, or even use-case beyond generic "coding agents" / "RAG systems." So no page shows enough to judge fit against a specific controller — every verdict below is therefore "maybe" at best, and I flag exactly what is missing.

Caveat on dates: none of these GitHub README captures display a publication or last-commit date in the text provided (only "Latest commit / History" labels with no date, and footer "© 2026 GitHub, Inc."). So I cannot give a date for any claim; per your instruction I'm not guessing one.

---

**1. neo4j/neo4j-graphrag-python — MAYBE**
First-party Neo4j GraphRAG library (retrievers, KG builder, GraphRAG+RAG pipelines) — but it explicitly requires "a Neo4j instance up and running" and APOC for KG construction (link: https://github.com/neo4j/neo4j-graphrag-python).
Not enough to decide: no page states the controller's database, so whether a Neo4j+APOC dependency is acceptable is NOT CHECKED.

**2. OmerBilgin21/persistent-memory ("mem") — MAYBE**
Self-contained local agent memory (one Go binary, embedded GTE-small, SQLite, MCP, no LLM calls) with precision-first injection and duplicate rejection (link: https://github.com/OmerBilgin21/persistent-memory).
Not enough to decide: the page describes Claude Code wiring but not your controller's client type; and repo shows 0 stars/0 forks/0 watchers, which the page states but does not assess for maturity — NOT CHECKED.

**3. raghavvbiyani/xstitch — MAYBE**
Python cross-tool memory layer with MCP + instruction files and BM25 relevance matching, listed as supporting Cursor, Claude Code, Codex, Gemini CLI, Windsurf, Copilot and others (link: https://github.com/raghavvbiyani/xstitch).
Not enough to decide: page does not show your tool in its supported list, and 3 stars / 9 commits — maturity/controller fit NOT CHECKED.

**4. samarth1412/Context-Trace — MAYBE**
Local-first RAG/agent debugging and citation-verification SDK+CLI ("tested on Python 3.10 through 3.13," configured via `local_only: true`) (link: https://github.com/samarth1412/Context-Trace).
Not enough to decide: it is a diagnostics tool, not memory; page says nothing about your controller's Python version or whether you need debugging vs. memory — NOT CHECKED.

**5. Sardor-M/lumen — MAYBE**
Local SQLite knowledge graph + 23 MCP tools, hybrid BM25/TF-IDF/vector with RRF, requires "Node 22+" (link: https://github.com/Sardor-M/lumen).
Not enough to decide: Node version requirement vs. your runtime, and LLM-provider key needs for `compile`/`enrich`/`ask`, are page facts but your controller's constraints are NOT CHECKED.

**6. shekharmaheshwari/intelligent-search-platform — MAYBE (leaning drop if you need library-only)**
Self-hosted search backend (Typesense + PostgreSQL + Redis + Vault + FastAPI, hybrid BM25+vector with RRF) and "sufficiently heavy": it ships a Svelte UI and a Docker Compose stack (link: https://github.com/shekharmaheshwari/intelligent-search-platform).
Not enough to decide: page does not show a controller integration path; it is a platform, so whether your controller can consume it is NOT CHECKED.

**7. stewardmem/stewardmem — MAYBE**
Rust single binary + one SQLite file, human-gated memory with HMAC-SHA256 audit chain and provenance; server listens on 127.0.0.1:8765 and exposes REST + MCP (link: https://github.com/stewardmem/stewardmem).
Not enough to decide: page shows Mac app / MCP / REST paths but not your controller's client and not a stable release version — NOT CHECKED. Note the page's own claim its test count is "not selfcheck-verified."

**8. SubramanyaS27/Company-Specific-Hybrid-RAG-api — MAYBE (likely drop unless you need the RBAC demo)**
Role-aware hybrid RAG API (Qdrant + BM25, RRF, cross-encoder rerank, RBAC, Groq `gpt-oss-20b`) built around a fictional company corpus and requiring `GROQ_API_KEY` and ~2 GB RAM (link: https://github.com/SubramanyaS27/Company-Specific-Hybrid-RAG-api).
Not enough to decide: it is a demo app over a fixed corpus; page says nothing about being consumable as a library by another controller — NOT CHECKED.

**9. vshulcz/deja-vu — MAYBE**
Go binary indexing 53 agents' on-disk session logs, SQLite FTS5, "0 LLM calls," 1.8k stars, 3,048 commits, 477-token MCP schema (link: https://github.com/vshulcz/deja-vu).
Not enough to decide: page lists 53 supported harnesses, but your controller is not named anywhere in the sources, so coverage is NOT CHECKED.

**10. wangshouyong/memory-kernel — MAYBE**
Dependency-free Python kernel doing deterministic citation enforcement over an append-only evidence ledger; page states plainly it is "not a memory database, a retrieval system, or a hosted product," version 0.x, 3 commits (link: https://github.com/wangshouyong/memory-kernel).
Not enough to decide: your controller and whether you need enforcement vs. retrieval are NOT CHECKED.

---

**Where the pages plainly did not show enough**
- **The controller itself is never described in any source** — so "keep/drop for this controller" cannot be grounded; all ten are unverifiable as fits, not verified as fits.
- **Dates:** no page in the supplied text shows a README date or last-commit date, so every claim above is undated (I did not infer dates from "© 2026").
- **Maturity signals differ wildly** (0 stars/3 commits → 1.8k stars/3,048 commits) but no page sets a bar for "acceptable maturity."
- **Overlap is real but unaddressed:** mem, xstitch, lumen, deja-vu, StewardMem all do agent memory; no page compares them to each other in a way that would settle which one your controller should keep.

If you can name the controller (language/runtime, whether it speaks MCP, and whether you need memory vs. search vs. auditing), the five memory tools split cleanly and I can re-check against that.

