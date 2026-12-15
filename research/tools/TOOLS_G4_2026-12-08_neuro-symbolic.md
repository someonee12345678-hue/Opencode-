# TOOLS G4 — 2026-12-08 — Neuro-symbolic AI frameworks

Group G4 of Micah's 8 Dec list (issue #254, bundle B8 / Opencode- #471): logic + neural nets, judged for whether they could make UCLRCDE legal answers checkable by rules, help APCCS, or help Micah's local-server / own trainable model plan. UCLRCDE pipeline steps used below: 1 understand document, 2 write searches, 3 search A2AJ and tap links, 4 keep or drop results, 5 pull exact quotes, 6 answer from the quotes, 7 verify with a different-company critic; plus tier certification and costs.

**Source and limits (2026-12-12):** README and LICENSE text fetched firsthand via the GitHub connector on 2026-12-12. This rewrite is based **only** on that fetched text. The first pass hit browser HTTP 429s and marked everything NOT CHECKED; that status is now replaced for README/licence content, except where noted per repo. Stars, last commit, releases and open issues were **not** in the fetched data and are **NOT CHECKED** for every repo — not guessed. No code was run, so nothing here is a claim that any tool installs or works. Prior research in `research/tools/` and PRs #226–#229 was not in the fetched data, so complements/competes against prior research is **NOT CHECKED** throughout; comparisons below are only against the UCLRCDE/APCCS features named in the issue.

## Summary

| Link | What it is (from fetched README) | Verdict | Where it plugs in |
|---|---|---|---|
| https://github.com/scallop-lang/scallop | README fetch failed (parse error, no usable text); MIT licence only | toolbox (pending README) | Unknown until README is read |
| https://github.com/lab-v2/pyreason | Explainable rule inference over graphs, incl. temporal logic; `pip install pyreason` | **win** | UCLRCDE step 7 rule-checker prototype; step 4 keep/drop rules |
| https://github.com/ML-KULeuven/deepproblog | Probabilistic logic programming + neural networks (PyTorch) | toolbox | Local trainable model; possibly step 4 relevance scoring later |
| https://github.com/logictensornetworks/LTNtorch | Logic axioms as the loss function for training neural predicates | toolbox | Local trainable model training only |
| https://github.com/ExtensityAI/symbolicai | Python `Symbol` objects with opt-in semantic (LLM) operations and contracts | toolbox | Idea for step 6/7: syntactic by default, semantic only where opted in |
| https://github.com/SynaLinks/synalinks | Keras-style framework for LM apps: RAG, agents, training/optimising prompts | toolbox | Possible pipeline/agent scaffolding for UCLRCDE/APCCS; overlaps existing orchestration |
| https://github.com/NucleoidAI/Nucleoid | Minimum-token declarative logic language; executable knowledge graph; Rust CLI | toolbox | Idea for token-cheap, near-deterministic rule representation at step 7 / APCCS rules |
| https://github.com/neuro-symbolic-ai/peirce/ | LLM generates candidate explanations; symbolic provers + soft evaluators critique and refine (ACL 2025 demo) | toolbox (win-level idea; licence NOT CHECKED) | Pattern for step 7: hard symbolic critique + soft critique loop |
| https://github.com/bio-ontology-research-group/mowl | Machine learning with (biomedical) ontologies as background knowledge; Python + Java/JVM | loser | No named UCLRCDE/APCCS job; heavy stack for a domain we do not have |
| https://github.com/topics/neuro-symbolic | GitHub topic directory | directory → inventory #278 | — |
| https://github.com/topics/neurosymbolic | GitHub topic directory | directory → inventory #278 | — |

Six criteria per repo: (1) fills a real UCLRCDE/APCCS job, naming the step/feature; (2) runs on phone / free server / GitHub Actions, or idea copyable; (3) verified against official source (link + quote under 15 words + date read); (4) licence allows use or borrowing the idea; (5) stable or alpha (last commit/releases/stars/open issues); (6) adds something we do not already have.

---

### 1. Scallop — https://github.com/scallop-lang/scallop
- **What it is:** NOT CHECKED. The fetched README returned only a parse error ("list index out of range") — no usable README text, so whether the real README is a stub or a full document cannot be told from this fetch. Nothing about its function is claimed here.
- (1) Real job: NOT CHECKED — cannot name a pipeline step without a README.
- (2) Runs where / idea copyable: NOT CHECKED.
- (3) Verified: licence only, read 2026-12-12 — "Permission is hereby granted, free of charge" (LICENSE).
- (4) Licence: **MIT** (Copyright 2023 Ziyang Li, from LICENSE text) — use and borrowing allowed with notice retained.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED (not in fetched data).
- (6) Adds something new: NOT CHECKED.
- **Verdict: toolbox (pending README). Confidence: low** — kept, not rejected, because an unread README has earned neither win nor loser. Next step is a fresh README fetch, not a judgement.
- Complements/competes: NOT CHECKED (prior research not in fetched data).

### 2. PyReason — https://github.com/lab-v2/pyreason
- **What it is:** explainable inference over graph structures using logical rules and facts, supporting annotated, real-valued and temporal logic; installed with `pip install pyreason`, Python 3.8–3.13 per README badges/text; docs on ReadTheDocs; AAAI Spring Symposium 2023 paper linked.
- (1) Real job: yes. A rule engine over a graph of parties/dates/orders fits **step 7** (check an answer's claims against explicit rules, e.g. deadline and eligibility logic, with an explainable trace) and **step 4** (keep/drop results by rule). Temporal logic is directly relevant to family-law deadlines. It is symbolic inference, not a neural trainer, on the fetched text.
- (2) Runs where: plain Python package — free server / GitHub Actions plausible; phone NOT CHECKED. Idea (rules + facts over a graph) is copyable in plain code.
- (3) Verified: read 2026-12-12 — "graphical inference tool that uses a set of logical rules" (README).
- (4) Licence: **BSD-2-Clause** (LICENSE.md, Copyright 2024 Lab V2), plus a trademark permission note for the PyReason name/logo — code use allowed with notices retained.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED. README shows test/publish workflow badges, but their current status was not in the fetched text and is NOT CHECKED.
- (6) Adds something new: an explainable, temporal rule-checker is not among the UCLRCDE features named in the issue (step 7 is currently a different-company LLM critic); a deterministic checker complements rather than duplicates that.
- **Verdict: win — prototype it as the step 7 rule-checker (and step 4 rules) on made-up data first. Confidence: medium** (README/licence verified; stability and actual behaviour NOT CHECKED, no code run).
- Complements/competes: complements the step 7 LLM critic (deterministic rules vs model judgement); against prior research NOT CHECKED.

### 3. DeepProbLog — https://github.com/ML-KULeuven/deepproblog
- **What it is:** extension of ProbLog integrating probabilistic logic programming with deep learning via a "neural predicate" — probabilistic facts whose probabilities are parameterised by neural networks. Requires Python >3.9, ProbLog, PySDD, PyTorch, TorchVision; approximate inference additionally needs PySwip/SWI-Prolog. Papers from NeurIPS 2018 onward listed.
- (1) Real job: not in the current pipeline. Its fit is the **local trainable model** plan (learn fact probabilities from documents while logic constrains conclusions), and only later possibly step 4 relevance scoring. Nothing in the README addresses quote-grounded legal answering.
- (2) Runs where: PyTorch stack — free server / Actions with effort; phone NOT CHECKED and not evidenced. Idea copyable: neural scores feeding explicit logic rules.
- (3) Verified: read 2026-12-12 — "integrates Probabilistic Logic Programming with deep learning" (README).
- (4) Licence: **Apache License 2.0** (LICENSE text; README: Copyright 2023 KU Leuven DTAI) — use allowed.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: trainable probabilistic logic is not in the named UCLRCDE/APCCS features; value depends entirely on having training data, which the README does not supply.
- **Verdict: toolbox** for the local-model plan. **Confidence: medium.** Difficulty/heaviness is flagged, not a rejection reason; the free path is the pip package on a free server if/when a training set exists.
- Complements/competes: would compete with other trainable-model approaches; prior research NOT CHECKED.

### 4. LTNtorch — https://github.com/logictensornetworks/LTNtorch
- **What it is:** PyTorch implementation of Logic Tensor Networks: a first-order-logic knowledge base whose axioms act as the loss function; predicates/functions/constants in the axioms are learnable, trained to maximally satisfy the axioms, then queryable on new data/formulas.
- (1) Real job: **local trainable model** training only (bake legal axioms into training). It is not a runtime checker for quoted answers at step 6/7, and names no APCCS feature.
- (2) Runs where: PyTorch — free server / Actions plausible; phone NOT CHECKED. README badge lists Python 3.7–3.9, which may lag current Pythons (flagged, not verified beyond the badge). Idea copyable: axiom-satisfaction as a training objective.
- (3) Verified: read 2026-12-12 — "satisfaction of a first-order logic knowledge base" (README).
- (4) Licence: **MIT** (Copyright 2021–2024 Tommaso Carraro, from LICENSE text) — use allowed with notice.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: logic-guided training is new relative to named features, but only matters once Micah trains his own model.
- **Verdict: toolbox** for local-model training. **Confidence: medium.**
- Complements/competes: overlaps DeepProbLog's niche (logic + learning) with a different mechanism (axioms-as-loss vs probabilistic logic); prior research NOT CHECKED.

### 5. SymbolicAI — https://github.com/ExtensityAI/symbolicai
- **What it is:** neuro-symbolic framework over LLMs built on Python `Symbol` objects with two flavours — syntactic (plain Python value, default) and semantic (wired to an LLM engine, opt-in via `.sem` or dot-notation operations) — plus "contracts" as a second key concept (named in fetched text; detail beyond that was not in the fetched excerpt). README mentions writing custom engines, hosting an engine locally, and web-search/image engines.
- (1) Real job: the **idea** fits steps 6–7 and APCCS generally: deterministic/syntactic handling by default, LLM semantics only where explicitly opted in, with contracts as validation. That is a guardrail pattern for quote-grounded answering. As a dependency it would sit under the whole pipeline, which is a bigger commitment than the README evidence justifies.
- (2) Runs where: Python + an LLM engine (local hosting mentioned) — free server plausible, phone NOT CHECKED; semantic operations mean LLM calls and therefore cost, which matters for UCLRCDE costs. Idea is copyable without the framework.
- (3) Verified: read 2026-12-12 — "neuro-symbolic framework, combining classical Python programming" (README).
- (4) Licence: **BSD-3-Clause** (Copyright 2025 ExtensityAI FlexCo, from LICENSE text) — use allowed with notices, no endorsement use of names.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: the syntactic-by-default / semantic-on-opt-in split is a design idea not named in current UCLRCDE/APCCS features.
- **Verdict: toolbox** — borrow the opt-in-semantics + contracts idea; adopting the framework itself needs a costed trial first. **Confidence: medium.**
- Complements/competes: complements step 7 verification design; competes with hand-rolled pipeline code and with SynaLinks as an LM-app framework; prior research NOT CHECKED.

### 6. SynaLinks — https://github.com/SynaLinks/synalinks
- **What it is:** open-source neuro-symbolic LM framework in the style of Keras: compose `Module`s like deep-learning `Layer`s, train/optimise with in-context reinforcement learning (per fetched excerpt), build RAGs, tool-using agents, multi-agent and recursive agents. README carries a **Beta** release badge.
- (1) Real job: could scaffold the UCLRCDE pipeline (RAG + agents) or APCCS agent work, but the issue already describes a working pipeline shape (issues → PRs → logs; steps 1–7); the README shows no legal/quote-verification feature that fills a named gap.
- (2) Runs where: Python framework — free server / Actions plausible; phone NOT CHECKED. Idea copyable: declarative module composition + prompt training.
- (3) Verified: read 2026-12-12 — "create, train, evaluate, and deploy advanced LM-based applications" (README).
- (4) Licence: **Apache License 2.0** (LICENSE text; README badge agrees) — use allowed.
- (5) Stability: README itself labels the release **Beta**; stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: prompt/module training and optimisation could be new, but overlaps existing orchestration; no named missing job is filled on README evidence.
- **Verdict: toolbox. Confidence: medium.** Beta status and framework lock-in are flagged, not rejection reasons; revisit if pipeline scaffolding becomes the bottleneck.
- Complements/competes: competes with SymbolicAI and with existing hand-rolled orchestration; prior research NOT CHECKED.

### 7. Nucleoid — https://github.com/NucleoidAI/Nucleoid
- **What it is:** a logic language with minimum-token syntax and a declarative execution model, described as an executable knowledge graph / logic graph with near-deterministic reasoning, designed so LLMs do not manually manage control flow and state. Installed as a Rust CLI (`cargo install nucleoid`) with a full-screen terminal editor/chat workspace; chat mode makes no network calls per README.
- (1) Real job: the **idea** fits step 7 / APCCS rules — a token-cheap, declarative, near-deterministic way to state and execute rules an LLM proposes, instead of imperative code. Minimum-token syntax also speaks to UCLRCDE costs. No legal-specific feature is claimed in the fetched text.
- (2) Runs where: local CLI binary — free server / Actions plausible; phone NOT CHECKED. Idea copyable: declarative logic-graph rule representation. Adopting a new language is the cost, flagged not rejected.
- (3) Verified: read 2026-12-12 — "minimum-token syntax for logic representation" (README).
- (4) Licence: **Apache License 2.0** (LICENSE text; README badge agrees) — use allowed.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED. Much of the fetched README describes terminal UI detail; maturity of the language itself is NOT CHECKED.
- (6) Adds something new: token-efficient executable rules are not among named UCLRCDE/APCCS features.
- **Verdict: toolbox** — high-interest idea, unproven fit. **Confidence: medium-low** (README verified, but fetched text is UI-heavy and stability is unknown).
- Complements/competes: complements a step 7 checker (rule representation vs PyReason-style inference); prior research NOT CHECKED.

### 8. PEIRCE — https://github.com/neuro-symbolic-ai/peirce/
- **What it is:** ACL 2025 demo framework unifying material (plausibility/context) and formal (logical validity) reasoning: an LLM generates candidate solutions in natural and formal language, external critique models — symbolic provers (e.g. Isabelle, Prolog in the demo notebooks) plus soft evaluators (plausibility, coherence, parsimony) — evaluate and refine them in an iterative conjecture–criticism loop. Demonstrated on explanation generation / NLI tasks. Install is `pip install -r requirements.txt` plus spaCy model and separately installed solvers (e.g. SWI-Prolog via apt).
- (1) Real job: yes, as a **pattern** for **step 7**: hard symbolic critique (does the answer's logic actually follow?) alongside soft critique (plausible/coherent?), looping back to refine — a stronger shape than a single different-company critic pass. Also relevant to tier certification thinking. It is a research demo with notebooks, not a packaged legal tool, on the fetched text.
- (2) Runs where: Python + external solvers — free server plausible, Actions possible with solver installs, phone NOT CHECKED and not evidenced. The loop pattern is copyable in plain code without the repo.
- (3) Verified: read 2026-12-12 — "evaluated and refined via interaction with external critique models" (README).
- (4) Licence: **NOT CHECKED** — no LICENSE text was in the fetched data for this repo. Do not copy its code until the licence is read; borrowing the general conjecture–criticism idea is the safe path meanwhile.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: hard+soft critique loop is a step 7 design not named in current features.
- **Verdict: toolbox (win-level idea; code adoption blocked on licence check). Confidence: medium** for the pattern, low for the codebase.
- Complements/competes: complements PyReason (critique loop vs rule inference) and the existing step 7 critic; prior research NOT CHECKED.

### 9. mOWL — https://github.com/bio-ontology-research-group/mowl
- **What it is:** machine-learning library using ontologies as background knowledge, from the Bio-Ontology Research Group (KAUST); Python with OWLAPI (Java) bound via JPype. Requires JDK ≥22, Python 3.9–3.12, Conda ≥24, torch, gensim, pykeen, scipy. Cited papers are biomedical (biomedical ontologies, genomic variants).
- (1) Real job: none named. UCLRCDE has no legal ontology in the issue description for it to embed or reason over, and APCCS has no ontology job. The generic idea (ontology as background knowledge) would need a BC family-law ontology that does not exist in the fetched material.
- (2) Runs where: heavy Python+JVM stack — free server possible in principle, phone NOT CHECKED; heaviness flagged, but the verdict rests on relevance, not difficulty.
- (3) Verified: read 2026-12-12 — "machine learning methods in which ontologies are used as background knowledge" (README, 11 words).
- (4) Licence: **BSD-3-Clause** (Copyright 2022 Bio-Ontology Research Group, from LICENSE text; README agrees) — use would be allowed.
- (5) Stability: stars / last commit / releases / open issues NOT CHECKED.
- (6) Adds something new: ontology-embedding ML is new, but new-and-unneeded: no pipeline step or APCCS feature consumes it.
- **Verdict: loser** for UCLRCDE/APCCS as described. **Confidence: medium-high.** Revisit only if a maintained legal ontology enters the project.
- Complements/competes: neither on current features; prior research NOT CHECKED.

### 10. GitHub topic: neuro-symbolic — https://github.com/topics/neuro-symbolic
- directory → inventory #278. Not judged from the page, per issue instructions.

### 11. GitHub topic: neurosymbolic — https://github.com/topics/neurosymbolic
- directory → inventory #278. Not judged from the page, per issue instructions.

---

## Bottom line

One win: **PyReason** as a step 7 (and step 4) explainable rule-checker prototype. Two win-level ideas to borrow without adopting code yet: **PEIRCE's** hard+soft critique loop for step 7 (licence NOT CHECKED — read it before any code reuse) and **SymbolicAI's** syntactic-by-default / semantic-on-opt-in split, with **Nucleoid's** minimum-token declarative rules as a third idea worth watching. DeepProbLog and LTNtorch are local-trainable-model toolbox items; SynaLinks is pipeline-scaffolding toolbox (Beta per its README); mOWL is a loser on relevance; Scallop cannot be judged until its README is successfully fetched. Still NOT CHECKED for all nine: stars, last commit, releases, open issues, phone operation, actual install/run behaviour, and complements/competes against prior `research/tools/` work and PRs #226–#229.
