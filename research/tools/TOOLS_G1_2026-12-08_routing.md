# TOOLS G1 — Model routing and switching: do these help UCLRCDE / APCCS?

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-09**. This is **group G1 of 7** from Micah's 8 Dec list of 73 links. Every claim below comes from the official repository README, licence file or GitHub API opened on that date. **Nothing was run:** no router was installed, no endpoint was started, no account was created and no paid key was used. Free lanes only. Each quote is copied from the source and is under 15 words.

The question is Micah's: "Can you check these links if they help with our projects" — judged against what UCLRCDE and APCCS are building now. The theme is model routing and switching, so the judge is the tier-switching design in #201 / PR #227, UCLRCDE tier certification (#192 / PR #229) and costs (`CASELAW_COST_2026-12.md`, PR #223), and the planned APCCS child panel with cost caps.

**One-line answer.** Two links are worth adopting: **OmniRoute** as the phone/Actions free-tier gateway with quota-aware fallback, and **LLMRouter** as the routing library plus its zero-cost benchmark for the #201 tier-switching work. Everything else is either a reference to copy (RouteLLM's learned thresholds, ClawRouter's local classifier, Darwin's judge-writeback loop, aurelio's confidence fall-through), a catalog, or a miss.

## Summary table

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM) | Trained strong/weak router with an OpenAI-compatible server | **TOOLBOX** | #201 tier switching; UCLRCDE cheap-vs-top choice per step |
| [ulab-uiuc/LLMRouter](https://github.com/ulab-uiuc/LLMRouter) | Library of 16+ routers, CLI and a zero-API-cost benchmark | **WIN** | #201 routing library and xRouteBench test bed; APCCS panel |
| [aurelio-labs/semantic-router](https://github.com/aurelio-labs/semantic-router) | Fast semantic decision layer with calibrated confidence and fall-through | **TOOLBOX** | APCCS router/dispatch; UCLRCDE escalate-or-not decision |
| [vllm-project/semantic-router](https://github.com/vllm-project/semantic-router) | Programmable model/compute decision layer with a hallucination gate | **TOOLBOX** | APCCS gateway; UCLRCDE step-7 verifier signal |
| [OpenCSGs/semantic-router](https://github.com/OpenCSGs/semantic-router) | Tiny Go learned router (traces + pairwise preferences) | **LOSER** | Nothing new over LLMRouter; 2 stars, no releases |
| [zooblastlbz/SemanticRouting](https://github.com/zooblastlbz/SemanticRouting) | Text-to-image diffusion-transformer feature routing | **LOSER** | Wrong domain; nothing for UCLRCDE or APCCS |
| [hashkanna/darwin-router](https://github.com/hashkanna/darwin-router) | Self-improving kNN exemplar router with judge writeback | **TOOLBOX** | APCCS self-improving router in #201 (idea only — no licence) |
| [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) | Free-tier gateway: 423 providers, quota-aware fallback, Termux | **WIN** | APCCS phone provider layer; UCLRCDE cheap lane |
| [BlockRunAI/ClawRouter](https://github.com/BlockRunAI/ClawRouter) | Agent-native local router with a 15-dimension tier classifier | **TOOLBOX** | #201 tier classifier and degradation math |
| [yenanjing/awesome-model-routing](https://github.com/yenanjing/awesome-model-routing) | Curated list of 139 routing repos | **TOOLBOX** | Selection reference; no runtime |

Day-of-health snapshot (GitHub API, checked 2026-12-09; `open issues` includes PRs where GitHub counts both):

| Repo | Licence | Stars | Last commit | Latest release | Open issues |
|---|---|---|---|---|---|
| RouteLLM | Apache-2.0 | 5,753 | 2024-08-10 | none | 43 |
| LLMRouter | MIT | 3,112 | 2026-12-02 | none on GitHub (PyPI `llmrouter-lib`) | 36 |
| aurelio semantic-router | MIT | 4,073 | 2026-12-08 | v1.4.0 (2026-12-08) | 43 |
| vLLM semantic-router | Apache-2.0 | 6,657 | 2026-12-09 | v0.5.0 (2026-12-02) | 715 |
| OpenCSGs semantic-router | Apache-2.0 | 2 | 2026-08-31 | none | 0 |
| zooblastlbz SemanticRouting | Apache-2.0 | 9 | 2026-02-04 | none | 0 |
| darwin-router | **none** | 7 | 2026-09-08 | none | 0 |
| OmniRoute | MIT | 93,030 | 2026-12-08 | v3.8.55 (2026-12-06) | 1,149 |
| ClawRouter | MIT | 6,675 | 2026-12-06 | v0.12.346 (2026-12-06) | 8 |
| awesome-model-routing | CC0-1.0 | 51 | 2026-12-08 | none | 5 |

---

## 1. lm-sys/RouteLLM — https://github.com/lm-sys/RouteLLM

**What it is and what it actually does.** A framework for serving and evaluating LLM routers. It is a "Drop-in replacement for OpenAI's client (or launch an OpenAI-compatible server) to **route simpler queries to cheaper models**" ([README](https://github.com/lm-sys/RouteLLM)). You give it a strong model and a weak model plus a cost threshold; each request is scored and sent to the strong model only when the score clears the threshold. It ships four trained routers — matrix-factorization (`mf`, recommended and lightweight), weighted Elo (`sw_ranking`), a BERT classifier, and an LLM classifier (`causal_llm`) — a threshold-calibration command, and an evaluation harness over MT-Bench, MMLU and GSM8K. It uses LiteLLM for providers, so any OpenAI-compatible endpoint (including free/local ones) can be a strong or weak side.

**Six checks.**
- **Real job:** yes. It is the query-difficulty router #201 wants: decide per request whether UCLRCDE step 5–6 or an APCCS builder turn deserves the top tier or the cheap tier. It names a pipeline step (the answer/critic steps) and an APCCS feature (tier switching).
- **Where it runs:** Python on a server, GitHub Actions or the phone in principle. The `mf` and `sw_ranking` routers still need an `OPENAI_API_KEY` for embeddings even when the models are free, which is a real blocker for a fully free lane. Copying the threshold idea needs no key.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** Apache-2.0 — allows use and borrowing.
- **Stable or alpha:** **stale.** 5,753 stars and 463 forks, but the last commit is **2024-08-10**, there is no GitHub release, and 43 issues are open. It is a complete reference implementation, not a maintained dependency.
- **Adds something:** yes, one thing we lack — a *learned* difficulty score and a calibrated threshold, instead of the static cheap→mid→top ladders in `PROVIDER_SWEEP_2026-12.md`.

**Verdict: TOOLBOX.** Copy the calibrated strong/weak threshold and the `mf` router idea into the #201 tier decision; do not pin the 2024 code as a runtime dependency. If a quick trial is wanted, run the OpenAI-compatible server in Actions against two free OpenAI-compatible endpoints, with embeddings from a free local encoder rather than the required OpenAI key.

**Competes or complements.** It **complements** the tier ladder in `PROVIDER_SWEEP_2026-12.md` and #192 certification by adding the "when is cheap enough?" decision, and it **complements** the router/fallback work in `TOOLS_B_free-models-helpers.md`. It **competes** with `freelm` / Free-LLM Router only at the "one local `/v1`" layer: those do failover, RouteLLM does quality routing. Do not install both as the same thing.

---

## 2. ulab-uiuc/LLMRouter — https://github.com/ulab-uiuc/LLMRouter

**What it is and what it actually does.** An open-source routing library "designed to optimize LLM inference by **dynamically selecting the most suitable model for each query**" ([README](https://github.com/ulab-uiuc/LLMRouter)). It ships **16+ routers** across single-round (KNN, SVM, MLP, matrix factorization, Elo, graph, BERT-style, RACER cost-aware), multi-round/agentic (Router-R1, KNN multi-round), multimodal (TSRouter) and personalized (GMT, GNN) types, a unified `llmrouter` CLI, a Gradio chat UI, a ComfyUI visual builder, and an OpenAI-compatible "OpenClaw Router" server. Its benchmark, **xRouteBench**, replays **pre-recorded** model executions, so the local-router sweep "costs nothing to run". It documents free NVIDIA API keys and local Ollama/vLLM/SGLang endpoints, and `--route-only` picks a model without calling any LLM.

**Six checks.**
- **Real job:** yes. This is the strongest match to #201 / PR #227: a menu of routing policies, a cost-aware objective, and a benchmark to compare tier policies before wiring any of them into APCCS or UCLRCDE.
- **Where it runs:** Python 3.10 via `pip install llmrouter-lib`; local route-only inference runs on CPU and needs no keys, so Actions and the phone are plausible (training some routers wants a GPU, but evaluating pre-recorded data does not). Free NVIDIA keys are explicitly supported.
- **Verified source:** README quote above and the xRouteBench statement "...costs nothing to run", checked 2026-12-09.
- **Licence:** MIT — safe to reuse.
- **Stable or alpha:** **active.** 3,112 stars, last commit 2026-12-02, releases through PyPI, 36 open issues, papers and releases through 2026. Young (created 2025-10) but shipping.
- **Adds something:** yes. We have provider ladders and failover, but not a library of learned routing policies or a zero-cost replay benchmark to test #201's thresholds.

**Verdict: WIN.** Use it as the **routing library and test bed for #201 / PR #227**: run `benchmark_pipeline` with `--routers local` on a small machine to pick a cost-aware policy, then implement only the chosen rule (not the whole stack) in the APCCS panel and UCLRCDE step router. Pin a commit and keep `--route-only` as the phone-safe mode.

**Competes or complements.** It **competes** with RouteLLM as a routing library, and **competes** with `freelm`/Free-LLM Router/OmniRoute only on the outer gateway slot. It **complements** PROVIDER_SWEEP's price ladders and #192 certification by supplying the policy layer, and it **complements** the APCCS child-panel budgets by making "cheapest capable model" testable before spending.

---

## 3. aurelio-labs/semantic-router — https://github.com/aurelio-labs/semantic-router

**What it is and what it actually does.** A "superfast decision-making layer for your LLMs and agents" that decides in milliseconds instead of waiting for a model to choose a tool. It compares a request's meaning against named routes in vector space (default local FastEmbed encoder, no API keys), or asks a small decision model in one call, and every decision carries a confidence you calibrate into a probability. It offers `IndexedRouter` (nearest utterance), `DecisionRouter` (small model), **`Chain`** — "**falls through to a slower one only when it isn't sure**" — and `Merge`. There is hybrid keyword+semantic search, calibrated "none of these" thresholds, save/load to YAML/JSON, Pinecone/Qdrant/Postgres indexes, and multi-modal image routing.

**Six checks.**
- **Real job:** yes, a narrow one. It routes *intent/task*, not model quality, so it fits APCCS's "router and event routines" (#201) and the decision "does this request need the slow tier at all?" It can gate UCLRCDE steps (e.g., is this a research request or a formatting request) but it does not choose between frontier models by quality.
- **Where it runs:** Python with a local encoder, so Actions and probably Termux; a fully local run needs no keys (the quickstart says it "runs entirely on your machine" with "no API keys").
- **Verified source:** README quotes above, checked 2026-12-09.
- **Licence:** MIT.
- **Stable or alpha:** **active and maturing.** 4,073 stars, v1.4.0 on 2026-12-08, last commit the same day, 2,527 commits, 43 open issues/PRs. The 1.x line is a rebuild; the 0.x line is bug-fix only.
- **Adds something:** yes, the **calibrated confidence + `Chain` fall-through** pattern. Our tier design has thresholds but not a cheap first-pass router that escalates only on low confidence.

**Verdict: TOOLBOX.** Copy the `Chain` fall-through and the calibrated-threshold idea into the APCCS router and UCLRCDE step gating. Do not mistake it for a model-quality router; pair it with LLMRouter/RouteLLM for that.

**Competes or complements.** It **complements** #201's router/dispatch and the `agentes.chat` router idea already logged in the summary's 6 Dec additions. It **competes** only by name with the two `semantic-router` repos in this list — they solve different jobs (this one is intent/decision routing; vLLM SR is model/compute routing).

---

## 4. vllm-project/semantic-router — https://github.com/vllm-project/semantic-router

**What it is and what it actually does.** An open, programmable "decision layer for models and compute". Give an agent harness one API for many models; the router "**selects or combines models for each call, guided by your policy**" across local, private and cloud backends ([README](https://github.com/vllm-project/semantic-router)). In standalone mode it serves the inference API and can run a built-in decision model on a **CPU**; `vllm-sr connect` points coding agents at the same gateway. It has a documented **OpenCode auto-mode** integration, a hallucination-detection blog (LettuceDetect v2), mixture-of-models/fusion, "Decision"/"Vela" decision models on Hugging Face, and a v0.5 "Ariadne" release.

**Six checks.**
- **Real job:** yes, two. (a) APCCS's gateway/tier switching — one endpoint, policy-driven model choice, agent harness keeps the loop. (b) UCLRCDE's step-7 verification — the hallucination-detection signal is a candidate second check, though it is not the different-company critic.
- **Where it runs:** Go, installed by a shell script; the decision model can run on CPU, so a free server or Actions is plausible. Termux/Android is not claimed; treat phone use as unverified.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** Apache-2.0.
- **Stable or alpha:** **very active, busy.** 6,657 stars, v0.5.0 on 2026-12-02, last commit 2026-12-09, but **715 open issues/PRs** — high churn.
- **Adds something:** yes — a production gateway with hallucination detection and an OpenCode integration we do not have.

**Verdict: TOOLBOX.** Keep as a reference for the APCCS gateway and for a cheap hallucination signal in UCLRCDE step 7. Do not put the 715-issue gateway on the merge-token lane; if trialled, pin v0.5.0 on a throwaway server/Actions job.

**Competes or complements.** It **competes** with OmniRoute/`freelm` as the gateway and with LLMRouter as the routing brain. It **complements** UCLRCDE's critic stage (as an extra signal, not a replacement) and **complements** the OpenCode-based builder by already shipping an auto-mode bridge.

---

## 5. OpenCSGs/semantic-router — https://github.com/OpenCSGs/semantic-router

**What it is and what it actually does.** A Go library for learned LLM routing. The host injects embeddings; the package "**local traces + pairwise preferences → quality-constrained member**" — it stores traces, fits a profile (V1 k-means clusters or V2 pairwise Bradley-Terry/forest plus a quality-retention threshold), and selects a candidate at request time ([README](https://github.com/OpenCSGs/semantic-router)). It positions itself between RouteLLM-style learned routing and intent routers; CSGLite is the first host, and gateway calls and provider failover stay in the host.

**Six checks.**
- **Real job:** only in principle — the pairwise-preference learning is relevant to APCCS routing, but these same methods are already in LLMRouter (and in RouteLLM's Elo router).
- **Where it runs:** Go, anywhere Go builds; but there is no server, CLI or documented integration.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** Apache-2.0.
- **Stable or alpha:** **effectively unused.** 2 stars, 0 forks, last commit 2026-08-31, no releases, 0 open issues. It is a single-host extraction, not a maintained project.
- **Adds something:** no. It duplicates the learned-pairwise idea that LLMRouter and RouteLLM already cover, with a fraction of the code, docs and activity.

**Verdict: LOSER.** Nothing to adopt that LLMRouter does not already do better. The only idea worth keeping — pairwise preferences calibrated to a quality floor — is already in the winners above, so there is no reason to track this repo.

**Competes or complements.** It **competes** with LLMRouter and RouteLLM on learned routing and loses on every health metric.

---

## 6. zooblastlbz/SemanticRouting — https://github.com/zooblastlbz/SemanticRouting

**What it is and what it actually does.** Despite the name, this is not LLM model routing. It is a research repo that "**enhances text-to-image DiT models**" by weighting multi-layer LLM text features fed into diffusion transformers, with time-wise, depth-wise and joint fusion gates ([README](https://github.com/zooblastlbz/SemanticRouting)). It trains and evaluates image generators (GenEval, GenAI-Bench, DrawBench) and needs a GPU, checkpoints, a VAE and a scheduler.

**Six checks.**
- **Real job:** no. Neither UCLRCDE (text case-law research) nor APCCS (builder bot) generates images.
- **Where it runs:** Python 3.12 plus Accelerate and GPU training; not a phone or Actions free-lane tool.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** Apache-2.0.
- **Stable or alpha:** 9 stars, last commit 2026-02-04, no releases, 0 open issues. A paper artifact.
- **Adds something:** nothing for our projects.

**Verdict: LOSER.** A false positive from the word "routing"; it routes image-conditioning layers, not models. Nothing to copy for UCLRCDE/APCCS.

**Competes or complements.** Neither; it is a different domain.

---

## 7. hashkanna/darwin-router — https://github.com/hashkanna/darwin-router

**What it is and what it actually does.** A hackathon-winning, **training-free self-improving** semantic router. Its loop is "**Route → judge → improve**": route by cosine kNN over a vector index of labelled exemplars, then for uncertain or sampled requests shadow-run the alternative route, have an LLM judge the two answers blind, and write the judged query back into the index as a new exemplar [README](https://github.com/hashkanna/darwin-router). It reports holdout accuracy rising 75%→85% in one day at half the cost, with guards against poisoning (near-duplicate dedup, per-route insert caps, immutable bootstrap, verdict-flip hysteresis) and an immutable holdout that never enters the index. It is numpy + JSONL; no database or vector store.

**Six checks.**
- **Real job:** yes, as the *self-improving* router pattern for #201 — a router that learns from its own misroutes instead of a retraining run. It is not a drop-in for UCLRCDE's pipeline, but the writeback loop fits APCCS's dispatch.
- **Where it runs:** Python via `uv`, served by FastAPI on OpenAI-shaped `/v1`; it needs `SIE_API_KEY` and `DASHSCOPE_API_KEY` (Alibaba Qwen). Those are paid/service keys, so the reference build is not free-lane; the idea is portable to free/local models.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** **none.** The repository has no licence file (GitHub reports no licence), so the code is all-rights-reserved. **Borrow the idea, do not copy the code.**
- **Stable or alpha:** 7 stars, last commit 2026-09-08, no releases, 0 open issues. A one-day hackathon artifact.
- **Adds something:** yes, one idea we lack — **judge-driven exemplar writeback** so the router improves online, with poisoning guards.

**Verdict: TOOLBOX — copy the idea only.** Implement a guarded "route → judge → write back" step in the APCCS router using our existing free models, and keep a frozen holdout so improvement is real, not memorisation. Do not copy code (no licence) and do not depend on the Alibaba keys; swap them for the free/local lanes.

**Competes or complements.** It **complements** #201's degradation math and the `agentes.chat` router idea, and **complements** LLMRouter (which supplies the offline policy; Darwin supplies the online correction). It does not compete with the gateways.

---

## 8. cheaper-inference/OmniRoute — https://github.com/cheaper-inference/OmniRoute

**What it is and what it actually does.** A free, MIT-licensed AI gateway that puts dozens of provider free tiers behind one `/v1` endpoint alongside your paid keys. It "picks a route for each request and **moves to the next provider when one hits its limit**", tracks every quota, and compresses prompts to stretch quotas ([README](https://github.com/cheaper-inference/OmniRoute)). The headline claims are 423 providers (66 with free access), 284 free models, ~11.8B free tokens/month summed across third-party tiers, **22 routing strategies**, quota-aware fallback, caching, AES-256-GCM-encrypted keys, and a 4-tier cascade (Subscription → API key → Cheap → Free). It has 39 CLI/agent integrations, an OpenCode guide, an MCP server, A2A, guardrails, and a **Termux/Android guide**: `pkg install nodejs python build-essential git` then `npx -y omniroute@latest`, no root. Docker images cover `linux/amd64` and `linux/arm64`.

**Six checks.**
- **Real job:** yes. It is the outer provider gateway for APCCS's phone runner and for UCLRCDE's cheap/free lanes, and its 4-tier cascade is a working model for the child-panel cost caps.
- **Where it runs:** **the phone, explicitly** (Termux, no root), plus Actions, Docker arm64, desktop and PWA. This is the rare link that names Android.
- **Verified source:** README quotes above, checked 2026-12-09.
- **Licence:** MIT.
- **Stable or alpha:** **very active and very large.** 93,030 stars, v3.8.55 on 2026-12-06, last commit 2026-12-08, and **1,149 open issues/PRs** — a fast-moving project with real churn. The README itself describes a v3.9.0 LTS hardening rail, which is a good sign but also says it is not yet frozen.
- **Adds something:** yes over `freelm` / Free-LLM Router: documented Termux operation, a live per-provider quota ledger, and prompt compression. We researched those two routers already; OmniRoute is the first one here that is phone-first.

**Verdict: WIN — but consolidate, do not add a third router.** Pick OmniRoute as the **single phone/Actions gateway** for APCCS's provider layer and UCLRCDE's cheap lane, replacing rather than joining `freelm`/Free-LLM Router in that slot. Two cautions with fixes: (1) **do not use its prompt compression on case-law text** — exact quotes and citations must not be rewritten; turn compression off for UCLRCDE. (2) Free third-party tiers may log or train on prompts, so keep client/privileged legal text off the free tiers and send only public/synthetic text, exactly as the existing provider files already say.

**Competes or complements.** It **competes** head-on with `freelm`, Free-LLM Router and ClawRouter at the gateway slot, and **competes** with vLLM SR. It **complements** the #201 tier-switching design (its 4-tier cascade is the concrete implementation shape), the child-panel budgets (per-provider quota tracking), and PROVIDER_SWEEP's shortlist (it is a delivery mechanism, not a new model vendor).

---

## 9. BlockRunAI/ClawRouter — https://github.com/BlockRunAI/ClawRouter

**What it is and what it actually does.** An "agent-native" LLM router. On its `auto` profile it "**routes to the cheapest capable model in under 1ms**", scoring each request on 15 dimensions entirely locally, then ranking by constraints ([README](https://github.com/BlockRunAI/ClawRouter)). It classifies a tier (`SIMPLE` / `MEDIUM` / `COMPLEX` / `REASONING`) and a task shape (`code_agent`, `tool_agent`, `reasoning_math`, `long_context`, `vision`, …), switching tool-using turns to agent-tuned tiers. It offers **9 free models with no signup, no key and no wallet** (e.g. `free/nemotron-3.5-lightning`, `free/step-5-preview`) out of ~93 models; paid use is by card or USDC/x402. It is an npm CLI and an OpenClaw plugin, Node 22.19+.

**Six checks.**
- **Real job:** yes, the *classifier*. The 15-dimension local scorer plus the tier taxonomy is exactly the degradation/tier-switching variable set #201 needs; the free models are a bonus free lane.
- **Where it runs:** Node 22.19+/24, npm and OpenClaw. Termux/Android is not claimed (Node is available there, so it is plausible but unverified). It is local routing (<1ms, no external call for the decision).
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** MIT.
- **Stable or alpha:** **active.** 6,675 stars, v0.12.346 on 2026-12-06, last commit 2026-12-06, only 8 open issues. Still `0.x`.
- **Adds something:** yes — a concrete local **15-dimension classifier** and free-model list. We do not have a request-shape classifier.

**Verdict: TOOLBOX.** Copy the **15-dimension scoring and tier/task taxonomy** into the #201 tier classifier and the APCCS degradation math. Optionally trial the 9 free models through its CLI, but do **not** build on the crypto/USDC path or make it the payment lane.

**Competes or complements.** It **competes** with OmniRoute/`freelm` as a router/gateway and with vLLM SR; it **complements** #201 by supplying the classifier, and **complements** the child-panel budgets by giving a local, zero-cost tier decision. Pick it for the *decision logic*, OmniRoute for the *provider plumbing*.

---

## 10. yenanjing/awesome-model-routing — https://github.com/yenanjing/awesome-model-routing

**What it is and what it actually does.** A curated catalogue: "**Collected 139 repositories with 1,000+ stars across 8 categories**" ([README](https://github.com/yenanjing/awesome-model-routing)), covering LLM routers, AI gateways, proxies/load balancers, inference engines, orchestration, API management, and cost/observability. It is auto-updated daily by GitHub Actions and gives stars, language and a one-line description per row. It is the list that surfaced OmniRoute, ClawRouter and LLMRouter for this group.

**Six checks.**
- **Real job:** none at runtime; it is a selection reference.
- **Where it runs:** nowhere — a README.
- **Verified source:** README quote above, checked 2026-12-09.
- **Licence:** CC0-1.0 — public domain.
- **Stable or alpha:** fresh (updated 2026-12-08), 51 stars, 5 open issues.
- **Adds something:** yes as a **shortlist**, not as a dependency; it overlaps the awesome lists already in `TOOLS_B_free-models-helpers.md` but is routing-specific.

**Verdict: TOOLBOX.** Keep as the routing shortlist and cross-check; copy only the rows that match a real job above. Do not vendor it or treat star counts as quality.

**Competes or complements.** It **complements** everything at the selection layer and **competes** with the other `awesome-*` catalogues in the existing tool files. It is a reference, not a runtime.

---

## What this group changes for the projects

- **APCCS:** add one provider gateway (OmniRoute) and one routing library/benchmark (LLMRouter); copy ClawRouter's 15-dimension classifier and Darwin's guarded judge-writeback into #201; keep the tiers, the free lanes and one router, not three.
- **UCLRCDE:** use the same router only on the cheap side; keep OmniRoute compression off for quotes; treat vLLM SR's hallucination detector as an extra step-7 signal, not the different-company critic; use LLMRouter's `--route-only` to choose per-step tiers without spending.
- **Costs and #192:** the concrete gain is fewer paid strong-tier calls (RouteLLM/LLMRouter thresholds) and a quota ledger (OmniRoute) for the child-panel caps; none of this replaces the `CASELAW_COST_2026-12.md` numbers until it is measured.

## Verification note

Every quote above is from the official README, licence file or GitHub API linked beside it, checked on 2026-12-09. Star counts, dates and issue counts are from the GitHub API on the same date. No source was run, no account was created, and no paid key was used. Where a source names a price or a paid key, it is flagged with a free/local substitute, not used to reject the link. A separate bot run will reopen every source; where a page has changed, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. The draft pull request is opened for you; review it and merge only if you agree. A separate bot run will re-open every source and check every claim.
