# RESEARCH 2026-12-02 — Accuracy and Quality Tools

FOR: OpenCode · FROM: DeepSeek (research) · ABOUT: evals, sources and versions, chunking, search and ranking, guardrails, and APCCS reliability.
Rulebook followed: [RESEARCH_HANDOFF v3](https://raw.githubusercontent.com/someonee12345678-hue/apccs/main/plan/handoffs/RESEARCH_HANDOFF.md). This is a report, not code. Every pick below is **UNTESTED**; no README claim is treated as a result.

**How to read this file.** `[HVxx]` marks an idea already listed in the handoff; new value is stated where it exists. "Phone" means the UCLRCDE phone core (Python standard library only). "Helper lane" means a free server/phone bridge. "Phone: NOT CHECKED" means I did not run it on Termux and will not claim it works there. Metadata (SPDX, last commit) comes from the GitHub REST API (`/repos`, `/releases/latest`, `/commits`, `/license`) read on 2026-12-02 unless a page link says otherwise.

**One required caveat about dates.** Where the GitHub API `pushed_at` and the newest commit disagree, I show both. This happened for `rank_bm25` (`pushed_at` 2026-05-02, newest commit 2024-10-08).

---

## 0. IDEA GROUPS

As many bold, grouped ideas as this batch supports. Each group lists what it adds, what it could break, and how to test it.

### G1 — The gold-set gate (evals)
**Adds:** turn UCLRCDE's existing gold set into a repeatable gate: faithfulness, context recall, retrieval hit rate and citation accuracy scored on every change, with a fixed pass line. Uses [Ragas](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) metric definitions (faithfulness = supported claims ÷ total claims; context recall = reference claims found in retrieved context) but copies the *formulas*, not a dependency.
**Extends:** [HV43] golden evals, [HV35] regressions.
**Could break:** an LLM judge costs calls and can disagree with a lawyer; a gate can block a good fix if thresholds are set from too few items.
**Test:** same 40 made-up gold questions with and without the gate. Pass line: faithfulness ≥ 0.90, no drop in abstain/NOT FOUND correctness, zero new wrong citations.

### G2 — Section-first chunking
**Adds:** chunk by statute section/heading, keep act name, section number, in-force date and source hash on every chunk, so a retrieved chunk is already a citation candidate. Informed by [Unstructured](https://github.com/Unstructured-IO/unstructured) element types and [LlamaIndex](https://github.com/run-llama/llama_index) node parsers.
**Extends:** [HV79] Docling, [HV47] common-law-cite.
**Could break:** section boundaries are not always clean in XML; over-splitting loses definitions that live in another section.
**Test:** retrieval hit rate@5 on the gold set, structure-aware vs fixed-window chunks. Pass line: +10 percentage points, no latency regression > 20%.

### G3 — Cite-or-abstain contract
**Adds:** every sentence in an answer must map to a retrieved provision or the engine answers "NOT FOUND"; a post-check rejects unsupported sentences. This is the machine form of the existing NOT CHECKED / NOT FOUND / MISATTRIBUTED / STALE badges.
**Extends:** [HV55] citation audit, [HV68] coverage labels, [HV71] uncited claims.
**Could break:** over-refusal; low-literacy users get more dead ends.
**Test:** 40 gold questions + 20 deliberately unanswerable ones. Pass line: unsupported-claim rate < 5%, over-refusal on answerable questions ≤ baseline + 5%.

### G4 — Lexical floor, rerank ladder
**Adds:** SQLite FTS5 + BM25 always work offline on the phone; a reranker is an optional helper-lane upgrade. [SQLite FTS5](https://sqlite.org/fts5.html) has a built-in `bm25()` rank; [rank_bm25](https://github.com/dorianbrown/rank_bm25) is pure Python; [FlashRank](https://github.com/PrithivirajDamodaran/FlashRank) is a small CPU reranker.
**Extends:** [HV16] BM25 recall, [HV27] semantic router.
**Could break:** two code paths to maintain; rerank latency on a phone; extra model download.
**Test:** recall@5 and latency for FTS5-only vs FTS5+rerank on the gold set. Pass line: recall +8 points, p95 added latency < 300 ms on helper lane.

### G5 — Point-in-time source ledger
**Adds:** store `startDate`, `endDate` and date scheme for each provision, plus a content hash per fetch; a provision whose window does not cover the user's question date gets a STALE/other-version card. CanLII's API already exposes `startDate`, `endDate`, `dateScheme` and citator links ([CanLII API docs](https://raw.githubusercontent.com/canlii/API_documentation/master/EN.md)); BC Laws keeps [archived consolidations and historical annual statutes](https://www.bclaws.gov.bc.ca/).
**Extends:** [HV31] valid time, [HV96] other-possible-versions.
**Could break:** false STALE labels; more storage; confusing double dates for users.
**Test:** 30 made-up provisions with known amendment dates. Pass line: correct as-of-date selection ≥ 95%, zero false STALE on unchanged provisions.

### G6 — Change-detection canary
**Adds:** hash official source pages daily; a changed hash opens an APCCS issue and re-indexes only the affected act. Ties the source registry to the job queue.
**Extends:** [HV89] source-change blast radius, [HV17] timestamps.
**Could break:** noisy diffs (whitespace, navigation chrome), rate limits from official sites.
**Test:** replay 30 days of known changes. Pass line: catches every real change, < 10% false positives.

### G7 — Reliability chassis for APCCS
**Adds:** circuit breaker + bounded exponential backoff + idempotency keys + dead-letter queue + workflow concurrency. Concrete pieces: [pybreaker](https://github.com/danielfm/pybreaker) for breaker, [tenacity](https://github.com/jd/tenacity) for backoff, [GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) for run collapse, a DLQ table for jobs that exhaust retries.
**Extends:** [HV81] run ledger and monitoring, [HV84] action gate, stop rule, crash-safe jobs.
**Could break:** a breaker can hide a provider that is actually healthy; retries can duplicate work without idempotency keys.
**Test:** fault injection (provider 429/500/timeout) on a copy of the runner. Pass line: no duplicate PRs, no job lost, recovery within one backoff window.

### G8 — Eval-as-issue
**Adds:** APCCS issues become eval jobs: an issue labelled `eval` runs the gold set and posts faithfulness/recall/citation numbers to the usage ledger. This merges G1 with APCCS's existing job-queue model.
**Extends:** [HV43], [HV81], [HV83] proof bundles.
**Could break:** eval runs consume the same free quota as builds; results can be noisy run to run.
**Test:** 10 identical eval issues. Pass line: results reproducible within ±0.02, ledger records provider/model/version.

### G9 — Phone budget profiler
**Adds:** measure RAM, cold-start and per-query milliseconds for each feature on the actual phone; a feature that misses the budget moves to the helper lane. This is the decision rule the handoff asks for ("hard is never a rejection; explain how to copy the idea").
**Extends:** [HV44] packet budget, [HV32] compression probes.
**Could break:** profiling itself adds overhead; different phones vary widely.
**Test:** 100 made-up queries per feature. Pass line: core p95 < 2 s and < 150 MB RSS; otherwise demote.

---

## A. ONE PICTURE (10 lines max)

1. **Evals** are the spine: without a gold-set gate, every other idea is an unmeasured claim.
2. **Chunking** and **ranking** are the cheap wins: section-aware chunks + FTS5/BM25 give a strong offline floor.
3. **Rerankers** are a helper-lane upgrade, not a phone requirement.
4. **Sources/versions** are the trust layer: CanLII gives date windows and citator metadata; BC Laws gives the official text and history.
5. **Guardrails** are the safety layer: cite-or-abstain plus a verifier, not a generic validator zoo.
6. **APCCS reliability** is orthogonal and immediately useful: breaker + backoff + idempotency + concurrency + DLQ.
7. **Winners:** a small in-house eval harness (Ragas formulas), SQLite FTS5, section metadata, a change canary.
8. **Complements:** FTS5 + optional FlashRank; BC Laws + CanLII metadata; pybreaker + tenacity.
9. **Competitors:** hosted eval platforms (Langfuse/Phoenix/Promptfoo/DeepEval) are heavier than UCLRCDE needs; Ragas is a library, not a service.
10. **Macro → micro:** trust the citation first, then measure it, then make it faster only where the profiler says it matters.

---

## B. DETAILS BY TOPIC

### 1. Evals (UCLRCDE)

**The job.** UCLRCDE already has a gold set and badges. The missing piece is a repeatable score with a pass line, so "quality" is measured, not asserted.

#### 1.1 Ragas — NEW
- **Repo / docs:** [vibrantlabsai/ragas](https://github.com/vibrantlabsai/ragas) · [metrics list](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) · [faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/) · [context recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/)
- **SPDX:** Apache-2.0 (repo badge and `LICENSE`). **Last update:** release `v0.4.4` published 2026-11-14; repo `pushed_at` 2026-11-14. **Status:** active.
- **What it does:** defines RAG metrics. Faithfulness = claims in the response supported by retrieved context ÷ total claims. Context recall = claims in the reference supported by retrieved context ÷ total reference claims. Both can use an LLM judge; the repo also documents a small open hallucination model (HHEM-2.1-Open) as an alternative judge.
- **Project / slice:** UCLRCDE, evaluation of the Oracle/retrieval path. **Extends:** [HV43].
- **Runs on:** library; LLM-judge calls need a model (helper lane or free API). The *formulas* can be re-implemented in the phone core with no dependency.
- **Baseline:** a plain chatbot answers fluently and can invent a section number; it has no calibrated score and no gold-set comparison.
- **Expected gain:** a single number per change; fewer unsupported claims and missed provisions.
- **Possible harm:** judge cost, judge disagreement, false confidence from a single score.
- **Test:** 40 made-up gold questions, with/without the metric gate. Pass line: faithfulness ≥ 0.90 and context recall improvement ≥ 0.10 over baseline, with no rise in wrong citations. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Copy** the two formulas into the in-house harness; **Trial** the library only on the helper lane.
- **Blocker:** LLM judge needs a key the project won't pay for. **Solution:** use the free helper-lane model, or the documented open HHEM judge; keep the metric math local.
- **NOT CHECKED:** Termux behavior; judge agreement with a BC lawyer.

#### 1.2 DeepEval, Promptfoo, Langfuse, Phoenix — covered
- **DeepEval** [repo](https://github.com/confident-ai/deepeval): Apache-2.0, `pushed_at` 2026-12-01. Already examined; covered by [HV43]/[HV35].
- **Promptfoo** [repo](https://github.com/promptfoo/promptfoo): MIT, `pushed_at` 2026-12-02. Already examined; covered by [HV43].
- **Langfuse** [repo](https://github.com/langfuse/langfuse): `LICENSE` says MIT Expat **except** `ee/` and `web/src/ee/` directories, which use a separate license ([LICENSE](https://github.com/langfuse/langfuse/blob/main/LICENSE)); the GitHub API reports `NOASSERTION`. `pushed_at` 2026-12-02, release `v4.91.0`. Already examined.
- **Arize Phoenix** [repo](https://github.com/Arize-ai/phoenix): **Elastic License 2.0** ([LICENSE](https://github.com/Arize-ai/phoenix/blob/main/LICENSE)), not an OSI license; GitHub API reports `NOASSERTION`. `pushed_at` 2026-12-02, release `arize-phoenix-v22.1.0`. Already examined. (License note is new value: do not treat Phoenix as MIT/Apache.)
- **Why not pick them:** all four add a service/dashboard and dependency weight beyond what a phone-first gold set needs. Their *ideas* (score per change, trace per run) are already captured by G1/G8.

#### 1.3 The in-house harness — NEW (synthesis, no new dependency)
- **What it does:** a ~200-line script reads the gold set, calls the engine with and without a candidate change, computes faithfulness, context recall, hit rate@k and citation accuracy, and writes a JSON receipt.
- **Project:** UCLRCDE. **Runs on:** phone core for the math; helper lane only for judging.
- **Baseline / gain / harm / test:** per G1. **Status: UNTESTED.**

---

### 2. Sources and versions

**The job.** Answer "which version of the law was in force on the user's date?", prove it, and notice when the source changes.

#### 2.1 CanLII API — NEW value (date windows + citator)
- **Docs:** [CanLII API documentation (EN.md)](https://github.com/canlii/API_documentation/blob/master/EN.md) · [raw](https://raw.githubusercontent.com/canlii/API_documentation/master/EN.md) · [Terms of Use](https://www.canlii.org/en/info/terms.html) · [FAQ](https://www.canlii.org/en/info/faq.html)
- **Licence / terms:** the API is a **read-only REST API that returns metadata** in JSON; an API key is requested through the feedback form. Documents can be copied and used free of charge **provided CanLII is identified as the source**, and some courts impose additional conditions (Terms §4.2–4.3; FAQ 5.2). This matches the project's rule: metadata + link-out, never scrape.
- **Last update / status:** the documentation repo is maintained by CanLII; I used the current `master` on 2026-12-02. API uptime/version NOT CHECKED.
- **What it does:** `caseBrowse` returns case metadata (title, citation, decision date, permalink). `caseCitator` returns `citedCases`, `citingCases`, `citedLegislations`. `legislationBrowse` returns legislation metadata including `dateScheme` (e.g. `ENTRY_INTO_FORCE`), `startDate`, `endDate`, and `repealed` — exactly the fields a point-in-time ledger needs. There is a recommended **two-day lag** for current documents, and payloads over 10 MB are rejected.
- **Project / slice:** UCLRCDE, source registry and cite-check. **Extends:** [HV31] valid time, [HV65] primary-law mode, [HV73] citing cases.
- **Runs on:** helper lane / any network path (API key required). Not a phone-core dependency.
- **Baseline:** a plain chatbot says "the law says…" without an as-of date or a citator check.
- **Expected gain:** correct as-of-date selection; fewer stale citations; a real citing/cited graph for the overruling flagger.
- **Possible harm:** key handling, API limits, 10 MB cap, dependence on a third party.
- **Test:** 30 made-up provisions with known amendment dates. Pass line: correct as-of selection ≥ 95%, zero false STALE. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Trial** (metadata only), with a local fallback when the key is absent.
- **Blocker:** key requires a request; project won't pay. **Solution:** the API is free with a key; cache metadata, link out to the public page, and degrade to BC Laws when no key.
- **NOT CHECKED:** current rate limits; whether all BC family databases expose citator metadata.

#### 2.2 BC Laws / CiviX — existing source, NEW history angle
- **Pages:** [BC Laws](https://www.bclaws.gov.bc.ca/) · [CiviX API](https://www.bclaws.gov.bc.ca/civix/template/complete/api/index.html) · [Open Legislation / API note](https://www.bclaws.gov.bc.ca/bclawsapi.html) · [King's Printer Licence v1.1](https://www.bclaws.gov.bc.ca/standards/Licence.html)
- **Licence:** King's Printer Licence v1.1 grants a worldwide, royalty-free, perpetual, non-exclusive licence for **commercial or non-commercial** use, including modification, provided attribution is kept and the prescribed "NOT AN OFFICIAL VERSION" statement is displayed. This is a data licence, separate from any code licence.
- **What it does:** CiviX exposes the BC legislation collection as **raw XML via a RESTful API**, plus the website. The site lists **archived statute consolidations**, **historical annual statutes**, and historical gazettes — useful for reconstructing a past version.
- **Project / slice:** UCLRCDE primary source. **Extends:** [HV45]/[HV46] source ingestion, [HV96].
- **Runs on:** helper lane for fetching/parsing; parsed text can be cached on the phone.
- **Baseline / gain / harm / test:** same as G5. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Toolbox** (official data source).
- **Blocker:** no single "as-of date" query documented on the pages I opened. **Solution:** combine the current consolidated text with archived consolidations/annual statutes, or use CanLII's `startDate`/`endDate` metadata.
- **NOT CHECKED:** whether every act has an archived consolidation; XML schema stability.

#### 2.3 DVC — NEW (idea only)
- **Repo:** [iterative/dvc](https://github.com/iterative/dvc) · [dvc.org](https://dvc.org) (site not opened; repo README opened)
- **SPDX:** Apache-2.0. **Last update:** `pushed_at` 2026-12-01. **Status:** active.
- **What it does:** versions data and models outside Git while keeping pointers in Git; reproducible pipelines; local experiment tracking with no server (README).
- **Project / slice:** not runtime; useful for versioning the made-up gold set and source snapshots. **Extends:** [HV17], [HV89].
- **Runs on:** laptop/CI, not the phone.
- **Baseline / gain / harm / test:** a plain Git repo already versions small text; DVC only wins when snapshots get large. Test: 30 daily source snapshots. Pass line: reconstruct any past snapshot in one command, repo stays small. **Status: UNTESTED.**
- **Verdict:** **Toolbox / copy the idea** (content-addressed snapshots), not a runtime dependency.

---

### 3. Chunking

**The job.** Make each retrieved unit a citable provision, not a blind 500-token window.

#### 3.1 Unstructured — NEW
- **Repo:** [Unstructured-IO/unstructured](https://github.com/Unstructured-IO/unstructured)
- **SPDX:** Apache-2.0. **Last update:** release `0.27.39` published 2026-12-02; `pushed_at` 2026-12-02. **Status:** active.
- **What it does:** partitions PDFs, HTML, Word and images into typed elements (titles, tables, list items) using local libraries such as `tesseract` and `poppler`; the README distinguishes the free open-source library from a paid Transform API. The free path is what matters here.
- **Project / slice:** UCLRCDE ingestion, especially PDFs and court forms. **Extends:** [HV79] Docling, [HV42] OCR robustness.
- **Runs on:** helper lane; OCR and PDF tooling are heavy for a phone (README lists system packages). Phone: **NOT CHECKED**.
- **Baseline:** a plain chatbot reads pasted text but does not preserve headings/tables.
- **Expected gain:** table and heading fidelity, fewer broken citations.
- **Possible harm:** extra dependencies, OCR errors, slower ingestion.
- **Test:** 20 made-up PDFs with headings/tables. Pass line: table cell accuracy and heading retention beat a naive text dump by ≥ 15 points. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Trial** on the helper lane; copy the element-type idea (title/table/list) into the parser.
- **Blocker:** phone install weight. **Solution:** helper-lane only; keep a plain-text fallback.

#### 3.2 LlamaIndex node parsers — partly covered
- **Repo:** [run-llama/llama_index](https://github.com/run-llama/llama_index)
- **SPDX:** MIT. **Last update:** release `v0.14.26` published 2026-11-13; `pushed_at` 2026-12-01. **Status:** active. The README now foregrounds the commercial LlamaParse; the OSS framework remains available.
- **What it does:** node parsers split documents with metadata and relationships; useful as a design reference for section-aware chunks.
- **Project / slice:** UCLRCDE chunking design. **Extends:** G2, [HV79].
- **Runs on:** Python; possible on a phone but dependency-heavy. Phone: **NOT CHECKED**.
- **Verdict:** **copy the idea** (metadata-bearing nodes); do not add the framework to the phone core. Already partly covered by the previously examined Docling/Marker/MinerU/LlamaParse set.

#### 3.3 Docling and eyecite — covered
- **Docling** [repo](https://github.com/docling-project/docling): MIT, `pushed_at` 2026-12-02. Covered by [HV79].
- **eyecite** [repo](https://github.com/freelawproject/eyecite): BSD-2-Clause, `pushed_at` 2026-12-01. Already examined; citation-extraction idea is covered by [HV47]/[HV55].

---

### 4. Search and ranking (what runs on a phone)

**The job.** Get the right section into the top five without a server, then improve precision when a helper lane is available.

#### 4.1 SQLite FTS5 — NEW
- **Docs:** [SQLite FTS5](https://sqlite.org/fts5.html)
- **Licence:** SQLite is public domain (the FTS5 page links the SQLite copyright page; no code licence fee).
- **What it does:** full-text search in SQLite with `MATCH`, phrases, NEAR, prefix queries, and a built-in `bm25()` ranking function; supports external-content tables so the index can point at existing rows.
- **Project / slice:** UCLRCDE phone-core retrieval. **Extends:** [HV16] BM25 recall.
- **Runs on:** SQLite itself; FTS5 is part of the amalgamation since SQLite 3.9.0. Whether a given Python/Termux build enables it must be checked with `PRAGMA compile_options` or a test `CREATE VIRTUAL TABLE`. Phone: **likely, NOT CHECKED on Termux**.
- **Baseline:** a plain chatbot has general knowledge but no deterministic, offline section lookup.
- **Expected gain:** exact-section recall and speed; no model download.
- **Possible harm:** lexical mismatch (user words vs statute words); index rebuild cost after updates.
- **Test:** recall@5 on the gold set vs a no-search baseline. Pass line: +15 points, p95 < 200 ms on phone. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Copy** (it is SQL, no library).

#### 4.2 rank_bm25 — NEW, phone-friendly
- **Repo:** [dorianbrown/rank_bm25](https://github.com/dorianbrown/rank_bm25)
- **SPDX:** Apache-2.0. **Last update:** newest commit 2024-10-08 (repo `pushed_at` 2026-05-02). **Status:** stable/maintenance; pure Python, no release churn.
- **What it does:** pure-Python BM25 variants (Okapi, BM25L, BM25+, BM25-Adpt, BM25T); no text preprocessing included; requires `numpy`.
- **Project / slice:** fallback scoring where FTS5 is unavailable or where a custom tokenizer is needed. **Extends:** [HV16].
- **Runs on:** Python + numpy; Termux can supply numpy, but **NOT CHECKED** here.
- **Baseline / gain / harm / test:** see G4. **Status: UNTESTED.**
- **Verdict:** **Copy/Toolbox**; FTS5 is the first choice, this is the portable fallback.

#### 4.3 FlashRank — NEW, helper-lane reranker
- **Repo:** [PrithivirajDamodaran/FlashRank](https://github.com/PrithivirajDamodaran/FlashRank)
- **SPDX:** Apache-2.0. **Last update:** `pushed_at` 2026-07-11; tag `0.2.9`. **Status:** active-ish (moderate cadence).
- **What it does:** reranks retrieved passages with small cross-encoders; README says **no Torch or Transformers**, CPU, default model ~4 MB; `setup.py` requires `onnxruntime`, `tokenizers`, `numpy`.
- **Project / slice:** UCLRCDE helper-lane precision. **Extends:** G4, [HV16].
- **Runs on:** helper lane (onnxruntime). Phone: **NOT CHECKED** (onnxruntime on Termux is the open question).
- **Baseline:** BM25 alone orders by lexical match and misses paraphrase.
- **Expected gain:** precision@1/recall@5.
- **Possible harm:** added latency, model download, another dependency.
- **Test:** FTS5 top-20 → rerank top-5 vs plain FTS5. Pass line: recall@5 +8 points, added p95 < 300 ms. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Trial** on the helper lane.

#### 4.4 bge-reranker / FlagEmbedding — NEW, server-only
- **Repo:** [FlagOpen/FlagEmbedding](https://github.com/FlagOpen/FlagEmbedding)
- **SPDX:** MIT. **Last update:** `pushed_at` 2026-10-27. **Status:** active.
- **What it does:** BGE embedding and reranker models (including lightweight and multilingual variants); the project is a model/code collection, not a phone library.
- **Project / slice:** helper-lane reranker alternative. **Extends:** G4.
- **Runs on:** server (PyTorch/GPU typical). Phone: no.
- **Verdict:** **copy the idea** (a small cross-encoder reranker); use FlashRank for the actual trial unless a server is available.

#### 4.5 sentence-transformers — NEW, reference only
- **Repo:** [huggingface/sentence-transformers](https://github.com/huggingface/sentence-transformers)
- **SPDX:** Apache-2.0. **Last update:** `pushed_at` 2026-12-02. **Status:** active.
- **What it does:** embeddings, cross-encoder rerankers, sparse and multi-vector retrieval; 15,000+ models on Hugging Face.
- **Project / slice:** reference for embedding/reranking choices. **Extends:** G4.
- **Runs on:** server (PyTorch). Phone: no.
- **Verdict:** **reference**; do not add to the phone core.

#### 4.6 sqlite-vec — NEW, vector search in SQLite
- **Repo:** [asg017/sqlite-vec](https://github.com/asg017/sqlite-vec)
- **SPDX:** Apache-2.0. **Last update:** release `v0.1.9` published 2026-03-31; `pushed_at` 2026-05-18. **Status:** pre-v1; README explicitly warns of breaking changes.
- **What it does:** a pure-C SQLite extension for vector search in `vec0` virtual tables; runs anywhere SQLite runs (Linux/macOS/Windows, WASM, Raspberry Pi).
- **Project / slice:** optional semantic layer inside the same SQLite file. **Extends:** G4.
- **Runs on:** anywhere SQLite runs; **Android/Termux is not explicitly listed**, so Phone: **NOT CHECKED**. Likely needs a compiled loadable extension.
- **Baseline:** FTS5 gives lexical only; embeddings catch synonyms.
- **Expected gain:** semantic recall on paraphrased questions.
- **Possible harm:** embedding model weight, index size, pre-v1 API churn.
- **Test:** hybrid FTS5 + vector recall vs FTS5-only on paraphrased gold questions. Pass line: +10 points recall, storage increase < 2×. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Trial** behind a flag; keep FTS5 as the floor.

#### 4.7 Hybrid fusion (RRF) — NEW (synthesis)
- **What it does:** merge FTS5 and vector result lists with reciprocal rank fusion, no score calibration needed. **Extends:** G4.
- **Test:** same as 4.6. **Status: UNTESTED.**

---

### 5. Guardrails

**The job.** Make it structurally impossible to answer without a supporting source, and catch the cases where it happens anyway.

#### 5.1 Guardrails AI — NEW
- **Repo:** [guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails)
- **SPDX:** Apache-2.0. **Last update:** `pushed_at` 2026-12-01. **Status:** active. Note: the README says validators are moving to standard PyPI packages and hosted remote inferencing is being discontinued (migration issue linked), so avoid depending on the hosted path.
- **What it does:** runs input/output "Guards" (validators) and constrains structured output; a hub of prebuilt validators.
- **Project / slice:** UCLRCDE post-generation validation. **Extends:** [HV55], [HV64] verification record.
- **Runs on:** Python; validators range from local regex/schema checks to LLM-backed checks. Phone: **NOT CHECKED**.
- **Baseline:** a plain chatbot will answer an unsupported claim confidently.
- **Expected gain:** fewer unsupported claims; structured citation output.
- **Possible harm:** validator latency, false rejections (over-refusal), dependency churn.
- **Test:** 40 gold + 20 unanswerable. Pass line: unsupported-claim rate < 5%, over-refusal ≤ baseline + 5%. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Copy** the validator pattern (small local functions) before adopting the framework.
- **Blocker:** hosted inference is going away. **Solution:** local validators only; do not use the hosted path.

#### 5.2 NeMo Guardrails — NEW
- **Repo:** [NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails)
- **SPDX:** the `LICENSE.md` header says **Apache-2.0**, while the GitHub API reports `NOASSERTION`/`Other`. Both pages disagree; I report both. **Last update:** `pushed_at` 2026-12-01. **Status:** active.
- **What it does:** programmable rails/dialog flows for LLM apps; useful as a pattern for "answer only from context" and refusal flows.
- **Project / slice:** UCLRCDE conversation guard. **Extends:** [HV94] over-refusal tests.
- **Runs on:** Python; depends on the configured model. Phone: no (server/helper lane).
- **Verdict:** **copy the flow idea**; too heavy for the phone core.

#### 5.3 Legal-specific guardrails — covered
The handoff lists `legal-hallu-guard`, `HUQAN`, `QWED-Legal`, `cite-guard`, `cite-bench`, `VeraScite` and `RagLex` as already examined. No new value found in this batch; covered by [HV55], [HV67], [HV70], [HV71]. The legal-specific idea that *is* still open is G3's cite-or-abstain contract bound to the existing badges.

---

### 6. APCCS reliability

**The job.** A bot run must not double-post, lose a job, or hammer a dead provider.

#### 6.1 pybreaker — NEW
- **Repo:** [danielfm/pybreaker](https://github.com/danielfm/pybreaker)
- **SPDX:** BSD-3-Clause. **Last update:** release `v1.4.1` published 2025-09-21; `pushed_at` 2026-09-25. **Status:** stable/maintenance.
- **What it does:** circuit-breaker states with configurable `fail_max` and `reset_timeout`, optional `success_threshold`, event listeners, and optional Redis-backed state.
- **Project / slice:** APCCS provider ladder. **Extends:** [HV81], [HV84].
- **Runs on:** Python (phone or server); Redis only if shared state is needed.
- **Baseline:** the current ladder tries each provider on error but keeps retrying a dead one.
- **Expected gain:** faster failover, fewer wasted calls.
- **Possible harm:** a breaker stuck open hides a recovered provider; state must be tuned.
- **Test:** inject provider 429/500/timeout. Pass line: failover within one attempt, no duplicate PR, automatic half-open recovery. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Copy** (small state machine) or **Trial** the library.

#### 6.2 tenacity — NEW
- **Repo:** [jd/tenacity](https://github.com/jd/tenacity)
- **SPDX:** Apache-2.0. **Last update:** release `9.2.1` published 2026-10-07; `pushed_at` 2026-12-01. **Status:** active.
- **What it does:** retry with stop/wait/retry conditions, including `wait_exponential(multiplier, min, max)` and jitter, `before_sleep`, and statistics (README).
- **Project / slice:** APCCS provider calls. **Extends:** [HV84].
- **Runs on:** Python; pure Python, phone-safe.
- **Baseline:** naive retry loops with fixed sleeps.
- **Expected gain:** fewer thundering-herd retries, faster recovery.
- **Possible harm:** long tail latency if `max` is high; retries duplicate side effects without idempotency keys.
- **Test:** 429/500/timeout mix. Pass line: bounded attempts, no duplicate work, p95 recovery < 60 s. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Copy** (it is a decorator, cheap to adopt).

#### 6.3 GitHub Actions concurrency — NEW (GitHub-native)
- **Docs:** [Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
- **What it does:** `concurrency` ensures at most one job/workflow per group runs; by default a newly queued run cancels an existing *pending* run; `cancel-in-progress: true` also cancels the running one; `queue: max` allows up to 100 pending runs and cannot be combined with `cancel-in-progress: true`; groups are case-insensitive and FIFO by wait time, not dispatch time.
- **Project / slice:** APCCS runner scheduling. **Extends:** [HV84].
- **Runs on:** GitHub-hosted runners (free tier).
- **Baseline:** overlapping runs can claim the same issue and open duplicate PRs.
- **Expected gain:** no duplicate claims, predictable ordering.
- **Possible harm:** `cancel-in-progress: true` can kill a nearly finished build; group names must be unique across workflows.
- **Test:** fire 5 runs at once. Pass line: exactly one build runs, no job lost, no duplicate PR. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Toolbox** (native feature, no code).
- **Blocker:** none. **Solution:** use a per-issue or per-queue group with `cancel-in-progress: false`, plus `queue: max` if ordering matters.

#### 6.4 OpenTelemetry Python — NEW
- **Repo:** [open-telemetry/opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python) · [docs](https://opentelemetry.io/docs/languages/python/)
- **SPDX:** Apache-2.0. **Last update:** `pushed_at` 2026-12-02. **Status:** active. Docs: traces and metrics are **Stable**, logs are **Development**, and Python 3.10+ is required.
- **What it does:** vendor-neutral traces/metrics/logs and exporters; instrument the runner and the engine.
- **Project / slice:** APCCS observability. **Extends:** [HV81] run ledger and monitoring.
- **Runs on:** Python; exporter needs an endpoint (or local file). Phone: can run, but exporting to a server is the point.
- **Baseline:** a ledger already records outcomes; it does not show *where* time went.
- **Expected gain:** find slow provider steps and failing stages.
- **Possible harm:** overhead, another dependency, data egress/privacy.
- **Test:** instrument one provider call path; compare p95 stage timings with the ledger. Pass line: identifies the slowest stage in ≥ 90% of runs, overhead < 5%. **Status: UNTESTED.**
- **Copy / Trial / Toolbox:** **Trial** on the helper lane; keep local spans only if privacy demands.
- **Blocker:** no collector. **Solution:** write spans to a local JSON file first; add an exporter later.

#### 6.5 Dead-letter queue / idempotency keys — NEW (design)
- **What it does:** a `jobs_dlq` table for runs that exhaust retries, and an idempotency key per (issue, provider, attempt) so a retried call cannot open a second PR. **Extends:** [HV03] claim-once work orders, [HV84].
- **Test:** kill a run mid-PR creation, replay. Pass line: exactly one PR. **Status: UNTESTED.**

---

## C. TOP 5 TO TEST FIRST

Ordered by "measurable, cheap, unblocks the rest".

1. **In-house gold-set gate (Ragas formulas)** — G1. No new service; highest leverage. Test: faithfulness ≥ 0.90, recall +0.10, no new wrong citations.
2. **SQLite FTS5 lexical floor + section metadata** — G2/G4. Offline, deterministic, likely Termux-ready. Test: recall@5 +15 points, p95 < 200 ms.
3. **Cite-or-abstain contract bound to the existing badges** — G3. Test: unsupported-claim rate < 5%, over-refusal ≤ baseline + 5%.
4. **APCCS reliability chassis (pybreaker + tenacity + Actions concurrency + DLQ)** — G7. Test: no duplicate PRs, no lost jobs under 429/500/timeout.
5. **CanLII date-window ledger + BC Laws history** — G5. Test: as-of-date selection ≥ 95%, zero false STALE.

**Runner-up:** FlashRank reranker on the helper lane, only after the FTS5 floor is measured.

---

## D. COVERED ALREADY (one line per link)

- [DeepEval](https://github.com/confident-ai/deepeval) — covered by [HV43]/[HV35]; Apache-2.0.
- [Promptfoo](https://github.com/promptfoo/promptfoo) — covered by [HV43]; MIT.
- [Langfuse](https://github.com/langfuse/langfuse) — previously examined; note MIT-with-`ee/` split.
- [Arize Phoenix](https://github.com/Arize-ai/phoenix) — previously examined; **Elastic License 2.0**, not OSI.
- [Docling](https://github.com/docling-project/docling) — covered by [HV79]; MIT.
- [eyecite](https://github.com/freelawproject/eyecite) — previously examined; BSD-2-Clause; covered by [HV47]/[HV55].
- Legal guardrail projects (`legal-hallu-guard`, `HUQAN`, `QWED-Legal`, `cite-guard`, `cite-bench`, `VeraScite`, `RagLex`) — previously examined; covered by [HV55], [HV67], [HV70], [HV71].
- BM25 concept — [HV16] already approved; this report adds the concrete FTS5/rank_bm25 implementations.

## E. NOT A FIT FOR NOW (one line per link, with concept noted)

- **Arize Phoenix** — concept: trace/eval dashboard. Not a fit because Elastic License 2.0 and service weight; keep the idea, not the dependency.
- **Langfuse** — concept: OTel-based observability + evals. Not a fit for the phone; `ee/` split complicates copying.
- **bge-reranker / FlagEmbedding** — concept: strong cross-encoder reranker; needs a server. Copy the idea via FlashRank.
- **sentence-transformers** — concept: embeddings/rerankers; PyTorch server lane. Reference only.
- **NeMo Guardrails** — concept: programmable rails; too heavy for phone core. Copy the refusal-flow idea.
- **DVC** — concept: data versioning/pipelines; dev-time only, not runtime. Copy content-addressed snapshots if gold set grows.
- **LlamaIndex framework** — concept: metadata-bearing nodes; dependency-heavy. Copy the node idea.
- **Unstructured Transform API** — paid; use the free open-source `unstructured` library only.

## F. INVENTORY (repos examined via GitHub API on 2026-12-02)

| Name | SPDX | Last commit / release | Verdict | One-line reason |
|---|---|---|---|---|
| vibrantlabsai/ragas | Apache-2.0 | v0.4.4, 2026-11-14 | **Pick** | Copy faithfulness/recall formulas. |
| confident-ai/deepeval | Apache-2.0 | 2026-12-01 | Covered | Already examined. |
| promptfoo/promptfoo | MIT | 2026-12-02 | Covered | Already examined. |
| langfuse/langfuse | MIT + `ee/` | v4.91.0, 2026-12-02 | Not a fit | Service weight; license split. |
| Arize-ai/phoenix | Elastic-2.0 | v22.1.0, 2026-11-26 | Not a fit | Non-OSI license; dashboard weight. |
| docling-project/docling | MIT | 2026-12-02 | Covered | [HV79]. |
| Unstructured-IO/unstructured | Apache-2.0 | 0.27.39, 2026-12-02 | **Pick (helper)** | Element-aware parsing. |
| run-llama/llama_index | MIT | v0.14.26, 2026-11-13 | Copy idea | Node metadata pattern. |
| freelawproject/eyecite | BSD-2-Clause | 2026-12-01 | Covered | Citation extraction. |
| dorianbrown/rank_bm25 | Apache-2.0 | 2024-10-08 (pushed 2026-05-02) | **Pick (fallback)** | Pure-Python BM25. |
| PrithivirajDamodaran/FlashRank | Apache-2.0 | 0.2.9, 2026-07-11 | **Pick (helper)** | Small CPU reranker. |
| FlagOpen/FlagEmbedding | MIT | 2026-10-27 | Not a fit | Server/GPU. |
| huggingface/sentence-transformers | Apache-2.0 | 2026-12-02 | Reference | PyTorch server lane. |
| asg017/sqlite-vec | Apache-2.0 | v0.1.9, 2026-03-31 | **Pick (trial)** | Vector search in SQLite; pre-v1. |
| guardrails-ai/guardrails | Apache-2.0 | 2026-12-01 | **Pick (copy)** | Validator pattern; hosted path ending. |
| NVIDIA-NeMo/Guardrails | Apache-2.0 per `LICENSE.md`; API says Other | 2026-12-01 | Not a fit | Heavy; copy flow idea. |
| danielfm/pybreaker | BSD-3-Clause | v1.4.1, 2025-09-21 | **Pick (copy)** | Circuit breaker. |
| jd/tenacity | Apache-2.0 | 9.2.1, 2026-10-07 | **Pick (copy)** | Bounded exponential backoff. |
| iterative/dvc | Apache-2.0 | 2026-12-01 | Not a fit (yet) | Dev-time data versioning. |
| open-telemetry/opentelemetry-python | Apache-2.0 | 2026-12-02 | **Pick (trial)** | Stage-level traces. |

**Not a GitHub repo / no SPDX:** BC Laws (King's Printer Licence v1.1, data licence), CanLII API (API terms + Terms of Use), SQLite FTS5 (SQLite public domain), GitHub Actions concurrency (GitHub platform feature).

## G. SOURCES — pages opened

**Rules and context**
- [RESEARCH_HANDOFF v3](https://raw.githubusercontent.com/someonee12345678-hue/apccs/main/plan/handoffs/RESEARCH_HANDOFF.md) — opened 2026-12-02.
- Issue text (provided in the task).

**Repos / metadata (GitHub REST API, 2026-12-02):** `api.github.com/repos/{owner}/{repo}`, `/releases/latest`, `/commits`, `/license` for every repo in the inventory. Raw files opened: `rank_bm25` README/`setup.py`/`requirements.txt`; `FlashRank` README/`setup.py`; `sqlite-vec` README; `ragas` README; `guardrails` README; `pybreaker` README; `tenacity` doc `index.rst`; `dvc` README; `FlagEmbedding` README; `sentence-transformers` README; `llama_index` README; `unstructured` README; `langfuse`/`phoenix`/`NVIDIA-NeMo/Guardrails` LICENSE files; `canlii/API_documentation` `EN.md`.

**Official docs / data**
- [Ragas metrics list](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/)
- [Ragas faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)
- [Ragas context recall](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_recall/)
- [SQLite FTS5](https://sqlite.org/fts5.html)
- [GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/)
- [BC Laws home](https://www.bclaws.gov.bc.ca/)
- [CiviX Server API](https://www.bclaws.gov.bc.ca/civix/template/complete/api/index.html)
- [BC Laws API note](https://www.bclaws.gov.bc.ca/bclawsapi.html)
- [King's Printer Licence v1.1](https://www.bclaws.gov.bc.ca/standards/Licence.html)
- [CanLII API documentation](https://github.com/canlii/API_documentation/blob/master/EN.md)
- [CanLII Terms of Use](https://www.canlii.org/en/info/terms.html)
- [CanLII FAQ](https://www.canlii.org/en/info/faq.html)

**Pages tried but could not open**
- `https://www.canlii.org/en/api/` returned **HTTP 403** (blocked). I did **not** guess its contents; I used the official CanLII `API_documentation` repository and the Terms/FAQ pages instead.
- `https://x.com` — skipped per instructions (login required).

**Not verified / left as NOT CHECKED**
- Termux behavior of FTS5, sqlite-vec, FlashRank, Unstructured, Guardrails.
- CanLII current rate limits and whether every BC family database exposes citator metadata.
- Any quality number in this report. Every expected gain is a hypothesis with a test and a pass line; **all are UNTESTED**.

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. To turn the top picks into builds, Claude should convert the "TOP 5 TO TEST FIRST" list into APCCS build items for your approval; no item should be marked working until its pass line has been run on the made-up gold set.
