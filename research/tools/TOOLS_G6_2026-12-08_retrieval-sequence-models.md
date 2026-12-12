# TOOLS G6 — 2026-12-08 list: retrieval and sequence models

FOR: Micah · Issue: Opencode- #256 (group G6) · Checked: 2026-12-12
Projects judged: UCLRCDE (steps 1 understand, 2 write searches, 3 search A2AJ/tap links,
4 keep/drop, 5 exact quotes, 6 answer, 7 critic), APCCS, local-server/trainable-model plan.

Method: every link opened firsthand 2026-12-12 (README/docs/org card as shown).
No code was run. Quotes are under 15 words. Price, terms and difficulty are never
rejection reasons below — flagged, with a free path or copy-the-idea route.
Existing context checked: `research/tools/` listing on Opencode- main, read
2026-12-12 — G1/G2/G8/G9/G10 files exist, no G6/retrieval file yet, and
`TOOLS_2026-12-02_SUMMARY.md` (read 2026-12-12) contains no embedding/retrieval
winner, so this group fills a gap rather than duplicating a pick. PRs #226–#229
contents: NOT CHECKED in this run (only the issue's one-line descriptions used).

## Summary table

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| https://github.com/stanford-futuredata/colbert | Original ColBERT late-interaction retrieval (token-level embeddings, MaxSim) | toolbox | Idea for UCLRCDE step 4/5 reranking; use PyLate/Sentence Transformers to implement it, not this repo directly |
| https://lightonai.github.io/pylate/ | PyLate: train/infer/retrieve ColBERT models on Sentence Transformers | **win** | UCLRCDE step 4 keep/drop + step 5 quote ranking over A2AJ results; later fine-tune on BC family-law pairs |
| https://github.com/topics/bm25-search | GitHub topic directory | directory → inventory #278 | — |
| https://huggingface.co/sentence-transformers | HF org card for Sentence Transformers models/framework | toolbox | Model source for the win below; same tool as next link, covered once |
| https://github.com/huggingface/sentence-transformers | Embeddings, sparse encoders, cross-encoder rerankers, multi-vector (ColBERT-style) in one framework | **win** | UCLRCDE steps 3–5: dense/sparse first pass, cross-encoder rerank for keep/drop, quote scoring; APCCS issue/PR similarity |
| https://huggingface.co/docs/optimum-neuron/en/model_doc/sentence_transformers/overview | Export Sentence Transformers to AWS Neuron chips | loser | No Neuron hardware in phone/Actions/local plan; adds nothing over plain Sentence Transformers |
| https://github.com/state-spaces/s4 | S4 structured state-space sequence models (official research code) | toolbox | Local-server post-transformer experiments; long-document encoding idea for UCLRCDE step 1 |
| https://github.com/cserajdeep/LIQUID-NEURAL-NETWORK-LNN | Single-notebook Liquid Time-Constant classifier/regressor demo | loser | No job it fills better than the ncps-based link below; demo-grade |
| https://github.com/MMatulenko/LNN | Small LNN demos (ncps): irregular time series, anomaly detection, stock pipeline | toolbox | Copy-the-idea: tiny continuous-time model for APCCS queue/cost anomaly flags; local-server experiments |

Top finding: the retrieval half is a real win, not a curiosity — Sentence
Transformers (dense + sparse + cross-encoder rerank + multi-vector in one
Apache-2.0 framework) plus PyLate for ColBERT-style late interaction give
UCLRCDE a free, local, auditable keep/drop and quote-ranking layer between
A2AJ search (step 3) and exact-quote extraction (step 5), with no paid API.
The sequence-model half (S4, LNNs) is toolbox only: interesting for the
local-server plan, nothing to build on yet.

---

## 1. ColBERT — stanford-futuredata/colbert

- What: "fast and accurate retrieval model" (README, read 2026-12-12) using
  contextual late interaction: each passage is a matrix of token embeddings,
  queries likewise, scored with MaxSim. Index → search top-k; lightweight
  JSON server included. Pretrained ColBERTv2 checkpoint (MS MARCO).
- Six criteria: (1) Real job — yes, UCLRCDE step 4 (keep/drop A2AJ hits) and
  step 5 (rank passages for exact quotes); token-level matching suits legal
  phrases where one term matters. (2) Runs where — Python/PyTorch, CPU env
  file exists but "a GPU is required for training and indexing" (README);
  free path: index small corpora (returned A2AJ passages only, not all
  CanLII) on Actions/local, or copy the MaxSim idea via PyLate. (3) Verified
  — https://github.com/stanford-futuredata/colbert, read 2026-12-12, quote
  above. (4) Licence MIT. (5) Stability — 3,967 stars, 362 commits, created
  2020; README's latest announcement is 2024-01-28 pointing users to
  RAGatouille, so this repo is mature/quiet, not the active front door.
  Last-commit date/open issues: NOT CHECKED (not shown in read).
  (6) Adds — the late-interaction concept; implementation superseded by
  PyLate and Sentence Transformers MultiVectorEncoder (below).
- Verdict: **toolbox** (concept win, repo not the one to adopt).
  Confidence: high.
- Complements/competes: complements BM25/sparse and dense retrieval
  (different failure modes); competes with cross-encoder reranking for the
  same step-4 slot — ColBERT is precomputable/faster, cross-encoder is
  simpler per-pair. Nothing in `research/tools/` covers it yet.

## 2. PyLate — lightonai.github.io/pylate

- What: "library built on top of Sentence Transformers" (docs, read
  2026-12-12) to fine-tune, run inference and retrieve with ColBERT models;
  PLAID/FastPLAID index; contrastive and knowledge-distillation training;
  can build ColBERT models from most pretrained language models.
- Six criteria: (1) Real job — UCLRCDE step 4/5 exactly: encode A2AJ-returned
  passages once, rank against each search question, keep top passages for
  quote extraction; later, fine-tune on judged BC family-law query/passage
  pairs (made-up/public data only). (2) Runs where — `pip install pylate`,
  single/multi-GPU training; inference over small candidate sets is the
  free path on local/Actions CPU — NOT CHECKED by running (no code run);
  copy-the-idea fallback is MaxSim scoring in plain code. (3) Verified —
  https://lightonai.github.io/pylate/ and https://github.com/lightonai/pylate,
  read 2026-12-12, quote above. (4) Licence MIT (repo + badge). (5)
  Stability — 921 stars, 288 commits, 12 releases, created 2024-05-30;
  active-looking. Open issues/last commit: NOT CHECKED. (6) Adds — the
  maintained ColBERT training+retrieval path ColBERT's own repo lacks.
- Verdict: **win** — plug in as the step-4/5 reranker over A2AJ candidates,
  behind Sentence Transformers dense/sparse first pass; evaluate against
  cross-encoder rerank on the same judged set before committing.
  Confidence: medium-high (fit is clear; CPU cost on real passages untested).
- Complements/competes: complements Sentence Transformers (built on it);
  competes with the original ColBERT repo and RAGatouille-style wrappers —
  pick PyLate. Model licences (e.g. lightonai/GTE-ModernColBERT-v1) must be
  checked per model before use: NOT CHECKED here.

## 3. BM25 topic — github.com/topics/bm25-search

- Directory link per the 9 Dec note: **directory → inventory #278**.
  Not judged from the page. BM25 itself remains the obvious lexical baseline
  to compare dense/late-interaction against at UCLRCDE step 3/4; the
  inventory job scores the entries.
- Verdict: directory → inventory #278. Confidence: high.

## 4. Sentence Transformers org — huggingface.co/sentence-transformers

- What: org card: "framework for using and training" embedding and reranker
  models (read 2026-12-12) — dense embeddings, Cross-Encoder similarity,
  sparse embeddings; links training guides and efficiency techniques
  (Matryoshka, static embeddings, quantization). Same tool as link 5;
  covered once, this is the model-source face of it.
- Six criteria: (1) Job — model catalogue for UCLRCDE steps 3–5 and APCCS
  similarity search over issues/PRs/logs. (2) Runs where — models download
  and run locally; small models (e.g. all-MiniLM-L6-v2 in the card example)
  are the free/phone-plausible path. (3) Verified —
  https://huggingface.co/sentence-transformers, read 2026-12-12, quote
  above. (4) Licence — per model, varies; check each model card before use
  (NOT CHECKED per model). (5) Stability — org card shows recently updated
  multi-vector models; counts not shown, NOT CHECKED. (6) Adds — ready
  pretrained models so nothing needs training first.
- Verdict: **toolbox** (source shelf for the win in link 5). Confidence: high.
- Complements/competes: complements PyLate (its models/base); competes with
  paid embedding APIs — free local path wins on cost/privacy for case-adjacent
  text, provided data rules are honoured (public/made-up text for testing).

## 5. Sentence Transformers — github.com/huggingface/sentence-transformers

- What: "easy method to compute embeddings" (README, read 2026-12-12) plus
  Cross-Encoder rerankers, Sparse Encoders (SPLADE-style) and Multi-Vector
  (ColBERT-style late interaction) models; 15,000+ pretrained models claimed;
  training/fine-tuning for all four types; retrieve-and-rerank and hybrid
  sparse/dense examples.
- Six criteria: (1) Real job — the single biggest fit in G6: UCLRCDE step 3
  (semantic first pass over returned candidates), step 4 (cross-encoder
  keep/drop), step 5 (passage ranking before exact-quote pull); APCCS:
  duplicate-issue/PR similarity, log search. (2) Runs where — Python 3.10+,
  PyTorch; small CPU models on local/Actions are the free path; static/
  quantized embedding options flagged in README for cheap inference;
  phone (Termux) NOT CHECKED. (3) Verified —
  https://github.com/huggingface/sentence-transformers, read 2026-12-12,
  quote above. (4) Licence Apache-2.0 (framework; models vary). (5)
  Stability — 19,371 stars, 3,449 commits, 74 releases, created 2019;
  clearly maintained. Open issues: NOT CHECKED. (6) Adds — one framework
  covering dense+sparse+rerank+late-interaction; nothing in
  `research/tools/` already provides this.
- Verdict: **win** — adopt as UCLRCDE's local retrieval/rerank layer
  (steps 3–5), starting with a small dense model + cross-encoder reranker
  over A2AJ candidates, BM25 (via #278 inventory pick) as lexical baseline,
  PyLate/ColBERT as the step-4 challenger. Confidence: high on fit,
  medium on exact model choice (needs a judged BC-law test set).
- Complements/competes: complements A2AJ search (reranks what it returns,
  does not replace the legal source); complements PyLate; competes with
  paid embedding/rerank APIs and with hand-rolled keyword keep/drop rules.

## 6. Optimum Neuron Sentence Transformers — huggingface.co/docs/optimum-neuron

- What: "APIs to ease the use of SentenceTransformers on AWS Neuron devices"
  (docs, read 2026-12-12) — export/compile embedding models for AWS
  Inferentia/Trainium via CLI or Python API.
- Six criteria: (1) Job — none currently: no Neuron hardware in the phone,
  Actions or local-server plan; UCLRCDE/APCCS gain nothing over plain
  Sentence Transformers. (2) Runs where — AWS Neuron instances only;
  flagged cost/terms: paid cloud hardware, and the free path is simply
  CPU Sentence Transformers (link 5). (3) Verified — link above, read
  2026-12-12, quote above. (4) Licence NOT CHECKED on this page.
  (5) Stability NOT CHECKED (docs page shows no activity). (6) Adds —
  hardware-specific compilation we cannot use.
- Verdict: **loser** — not for price/terms, but because it adds nothing we
  lack and targets hardware we do not have; revisit only if Neuron
  instances ever enter the plan. Confidence: high.
- Complements/competes: competes with plain CPU/ONNX/OpenVINO export routes
  mentioned in the Sentence Transformers README; those fit our hardware.

## 7. S4 — state-spaces/s4

- What: "official implementations and experiments" (README, read 2026-12-12)
  for S4 and relatives (HiPPO, LSSL, SaShiMi, DSS, S4D, S4ND): structured
  state-space sequence models, long-range sequence modelling without
  attention; training framework (PyTorch Lightning + Hydra), generation
  examples (WikiText-103, audio).
- Six criteria: (1) Job — local-server plan: post-transformer architecture
  candidate (cf. PR #226, contents NOT CHECKED); long-document encoding
  idea for UCLRCDE step 1. No immediate APCCS/UCLRCDE production job.
  (2) Runs where — Python 3.9+/PyTorch 1.10+, tested to 1.13.1 (old);
  custom CUDA kernel or Pykeops for efficient kernels; free path: read/copy
  the standalone S4D layer idea, small experiments on Actions/local CPU —
  NOT CHECKED by running. (3) Verified — https://github.com/state-spaces/s4,
  read 2026-12-12, quote above. (4) Licence Apache-2.0. (5) Stability —
  2,941 stars, 113 commits, 0 releases/5 tags, created 2021; research code,
  roadmap still lists "pip package" as future — treat as reference, not a
  maintained library. (6) Adds — the SSM design point (linear-time long
  context) that transformer tooling in G6 does not cover.
- Verdict: **toolbox** — keep for local-server architecture experiments;
  copy the S4D-layer idea rather than adopting the repo. Confidence: high.
- Complements/competes: complements transformer embeddings (different
  sequence backbone); competes with LNNs (below) and other post-transformer
  candidates in PR #226 for the same experiment slot.

## 8. Liquid Neural Network — cserajdeep/LIQUID-NEURAL-NETWORK-LNN

- What: one notebook implementing a Liquid Time-Constant cell:
  "proper continuous-time dynamics with learnable time constants" (README,
  read 2026-12-12), aimed at classification/regression demos (topics list
  Iris and Boston Housing datasets); self-attention, skip connections,
  grid search, metrics/plots.
- Six criteria: (1) Job — none named: no UCLRCDE/APCCS task is an
  Iris/Boston-style tabular demo; the LNN concept is better served by
  link 9/ncps. (2) Runs where — notebook only; free path is reading the
  LTC-cell idea, already covered elsewhere. (3) Verified —
  https://github.com/cserajdeep/LIQUID-NEURAL-NETWORK-LNN, read 2026-12-12,
  quote above. (4) Licence MIT. (5) Stability — 11 stars, 3 commits,
  0 releases, created 2025-03-14; demo-grade, no tests shown.
  (6) Adds — nothing over link 9.
- Verdict: **loser** — duplicate concept, weakest artefact of the two LNN
  links; keep the idea via link 9, not this repo. Confidence: high.
- Complements/competes: competes with link 9 (same LTC idea) and loses;
  complements nothing current.

## 9. LNN — MMatulenko/LNN

- What: demos of Liquid Neural Networks via the ncps library:
  "continuous-time neural models" with few parameters (README, read
  2026-12-12); notebook fitting an irregularly-sampled sine, synthetic
  vibration anomaly detection, stock-price pipeline with a GitHub Actions
  workflow.
- Six criteria: (1) Job — copy-the-idea for APCCS: tiny continuous-time
  model over irregular event streams (job queue timings, cost/usage series)
  for anomaly flags; local-server small-model experiments. No UCLRCDE job.
  (2) Runs where — numpy/TensorFlow/ncps; Actions workflow shown in-repo,
  so the free path (small synthetic series in Actions) is plausible —
  NOT CHECKED by running. (3) Verified — https://github.com/MMatulenko/LNN,
  read 2026-12-12, quote above. (4) Licence — none shown in repo details
  read 2026-12-12 (NOT CHECKED further); treat as idea-only until licence
  confirmed, ncps itself would need its own check. (5) Stability — 40
  stars, 10 commits, 0 releases, created 2023-05-14; small demo repo.
  (6) Adds — a concrete irregular-time-series/anomaly pattern APCCS lacks.
- Verdict: **toolbox** — keep the concept (ncps LTC for queue/cost anomaly
  detection), not as a dependency. Confidence: medium.
- Complements/competes: complements S4 (both non-transformer sequence
  models, different niches: S4 long sequences, LNN tiny/irregular);
  competes with plain statistical anomaly rules — those are the baseline
  to beat before any LNN is adopted.

---

## Suggested next step (one line)

Prototype, on made-up/public passages only: BM25 baseline (pick from #278)
vs Sentence Transformers dense+cross-encoder vs PyLate ColBERT for UCLRCDE
step 4/5, scored on a small judged set — then keep the winner.
