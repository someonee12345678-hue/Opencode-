# TOOLS G2 — Decision models, free model lists and routing articles (do they help UCLRCDE / APCCS?)

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-09**; corrected **2026-12-10**. Every claim below comes from the official page, repository or model card named in the bullet, opened on that date. **Nothing was run.** No model was called, no server was installed, no account was created and no paid key was used. Free lanes only. Quotes are copied from the source; each is under 15 words.

The question: Micah (8 Dec, 13:06) asked, "Can you check these links if they help with our projects." This is **group G2 of 7** from the 73-link list. The judge is what **UCLRCDE** and **APCCS** are building now: a seven-step BC family-law pipeline (understand document → write searches → search A2AJ → keep/drop → pull exact quotes → answer → cross-company critic), tier certification (#192 / PR #229) and costs (PR #223); and a one-channel issue → PR → log queue with a phone runner, second-bot review, auto-merge (PR #228), tier switching and swarm work (#201 / PR #227), and a planned cost-capped child panel.

**Directory links (per the 9 Dec note).** openrouter.ai/collections/free-models, the rezolve.ai JEV-alternatives page and the pinggy.io JEV-alternatives page are directories. They are marked **directory → inventory #278** and are not scored from their page here; issue #278 lists and scores every entry.

## Summary

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| [MachinePulseAI/karpo-decision-31B](https://huggingface.co/MachinePulseAI/karpo-decision-31B) | Apache-2.0 open-weight decision model (31B model in a 0.8B–31B family): typed probabilities, no text generation | **TOOLBOX** | Local-server plan and UCLRCDE step 4 classification; trial the small variants, not the 31B |
| [perplexity/pplx-decider-v1.3:free](https://openrouter.ai/perplexity/pplx-decider-v1.3:free) | Apache-2.0 decision model with access-gated downloadable weights and a free hosted OpenRouter Decisions API route (text+image in, typed decisions out, 262k hosted context) | **WIN** | UCLRCDE step 4 keep/drop and APCCS action/merge gating; certify it first |
| [openrouter.ai/collections/free-models](https://openrouter.ai/collections/free-models) | Directory of OpenRouter's free models | **directory → inventory #278** | Inventory #278, not judged here |
| [openrouter.ai/blog/insights/what-is-jev](https://openrouter.ai/blog/insights/what-is-jev/) | OpenRouter article explaining TypeSafe's Jev and the "decision model" category, with cookbook patterns | **TOOLBOX** | Use the typed-decision pattern for UCLRCDE step 4 and APCCS gating; Jev itself is paid |
| [rezolve.ai/blog/jev-alternatives](https://www.rezolve.ai/blog/jev-alternatives) | Directory of JEV alternatives | **directory → inventory #278** | Inventory #278, not judged here |
| [pinggy.io JEV alternatives](https://pinggy.io/blog/best_open_source_jev_alternatives_self_hosted_decision_models/) | Directory of self-hosted/open JEV alternatives | **directory → inventory #278** | Inventory #278, not judged here |
| [KDnuggets: 10 repos to master AI decision models](https://www.kdnuggets.com/10-github-repositories-to-master-ai-decision-models) | Reading list of 10 decision-model repositories (routing, training, evaluation, awesome list) | **TOOLBOX** | Readings only; follow vLLM Semantic Router for #201/#227 and Decision Index for calibration |
| [tashfeenahmed/freellmapi](https://github.com/tashfeenahmed/freellmapi) | MIT self-hosted router that stacks 87 free providers behind one OpenAI-compatible endpoint, with failover and per-key caps | **WIN** | APCCS free lane and UCLRCDE synthetic/public text; phone or free-VM deploy |
| [aistudio.google.com/docs/deep-research](https://aistudio.google.com/docs/deep-research) | Gemini Deep Research agent (preview): plans and runs multi-step web research, returns cited reports | **TOOLBOX** | Public research/harvest helper; not the A2AJ legal-quote pipeline |

**One-line answer.** Two links are worth acting on. Perplexity Decider gives UCLRCDE a cheap, typed keep/drop decision and APCCS a typed gate through a free hosted OpenRouter route; its Apache-2.0 weights also enable a GPU self-host. FreeLLMAPI is a ready-made free-lane router with failover and per-key caps that can run on the phone or a free VM for public/synthetic text. Karpo, the Jev explainer, the KDnuggets list and Gemini Deep Research are reading or training material, not replacements for the current stack.

---

## 1. Karpo Decision 31B — https://huggingface.co/MachinePulseAI/karpo-decision-31B

**What it is and what it actually does.** An open-weight **decision model** fine-tuned from `google/gemma-4-31B-it`. Given a state (text, JSON, images or a screenshot) and typed questions, it "returns a probability for every option of every question in one forward pass" and generates no text ([model card](https://huggingface.co/MachinePulseAI/karpo-decision-31B), checked 2026-12-09). Questions can be `choice` (up to 255 options), `noul` (yes/no probability) or `score` (an ordinal level). Context is 32,768 tokens per sequence; a longer request is split by question. It ships a Python `Decider` API and an HTTP server in the System One format (`POST /v1/systemone`). The model card says it ranks **#1** on the Decision Index 0.4.1 board (Full score 73.9, board of 12 Nov 2026) and that its own public-suite run scored 75.0. The family runs from **0.8B to 31B**, which is the useful part for a local machine.

**New abilities Micah may not know.** (a) A **single forward pass answers many typed questions** over the same state; nothing is decoded, so the output is always one of the options. (b) A **linear readout** over option codes, so the answer comes with a probability and a calibration error of 4.8 points on the board. (c) **Multimodal input** (a document plus its screenshot) and 32k context. (d) The small siblings (0.8B / 2B / 4B / 9B / 12B) make local and CPU trials possible without a data-centre GPU.

**Licence and price.** Weights and model files are **Apache-2.0**; the inference code is Apache-2.0; the Gemma 4 base stays under its own Gemma licence ([model card](https://huggingface.co/MachinePulseAI/karpo-decision-31B)). The 31B weights are **62.5 GB in bf16** and need "Python 3.12 or later and one GPU"; inference is not free on a small box. The small family is the free-lane path.

**How alive it is.** Repository `machinepulse-ai/karpo-decision`: **45 stars**, 4 forks, 1 open issue, created 2026-11-05, last push 2026-12-08, **no releases**. The model has 6,989 downloads in the last month and 64 likes. Young, active, small community; not yet a settled dependency.

**Where it runs.** Linux + Python 3.12 + one GPU for the 31B. The 0.8B–4B variants are plausible on CPU, a small server, or a proot Debian arm64 container on the phone; no Android/Termux claim is made. GitHub Actions has no GPU, so the 31B is out for Actions; the small variants could be a CPU trial.

**Does it fill a real job.** Yes, as the **open-weight branch** of the decision-model idea. For UCLRCDE it can classify step 4 (keep/drop), tag document type at step 1, or answer a `noul` "is this passage relevant to the issue?" per result. For Micah's local-server plan it is a trainable/adaptable decision head that stays on his own hardware. It does **not** do step 6 (answer from quotes) or step 7 (open-ended critique) because it never generates text.

**Competes or complements.** It **competes** with the hosted Decider (section 2) and with Jev for the same typed-decision job, and **complements** PR #226's local-server plan by adding an Apache-2.0, fine-tunable decision model. It overlaps the "small model for a narrow job" thread in `research/models/POST_TRANSFORMER_2026-12.md`, but it is a transformer fine-tune, not a post-transformer architecture. It is not in `research/tools/PROVIDER_SWEEP_2026-12.md`, which covers chat/critic models, not decision models.

**Risks and blockers, each with a solution.**
- **62.5 GB weights + one GPU** for the 31B. **Solution:** do not run the 31B on the phone or Actions; use the 0.8B/2B/4B/9B/12B siblings, or a one-off cloud GPU for a benchmark only.
- **Not a chat or generation model**; "generation was not evaluated" and it always picks a supplied option. **Solution:** use it only where the answer is an enum, a boolean or a score; never ask it to write the legal answer.
- **32k cap**, and an over-long question is refused, never truncated. **Solution:** split by question, or pre-select passages with the disk-first grep step before asking.
- **Young, no releases, one maintainer repo.** **Solution:** pin a commit, vendor a small model, and keep it off the critical path until it passes our certification.
- **Gemma licence layers on top of Apache-2.0.** **Solution:** read the Gemma 4 licence before redistributing; internal use and borrowing the readout idea are unaffected.

**Verdict: TOOLBOX** — the open-weight, trainable branch to try for the local server and UCLRCDE step 4. Start with the small variants; leave the 31B for a GPU benchmark.

---

## 2. Perplexity Decider V1.3 (open weights; free hosted route) — https://openrouter.ai/perplexity/pplx-decider-v1.3:free

**What it is and what it actually does.** A multimodal **decision model** from Perplexity, available both as access-gated downloadable **Apache-2.0 weights** and as a free hosted model on OpenRouter. The official [model card](https://huggingface.co/perplexity-ai/pplx-decider-v1.3) documents the checkpoint and local usage (rechecked 2026-12-10); the official [release post](https://www.perplexity.ai/hub/blog/perplexity-decider) points to the release and OpenRouter. The [OpenRouter model page](https://openrouter.ai/perplexity/pplx-decider-v1.3:free) says "Decider V1.3 is a decision model from Perplexity" and "This model is free to use." (checked 2026-12-09). It takes text and images and returns decisions only (`input_modalities: text, image`; `output_modalities: decisions`), with a **262,144-token context** on the hosted route. It runs on OpenRouter's **Decisions API** (`POST /api/alpha/decisions`), not the chat endpoint: "chat completions SDKs will not work with it" ([model page](https://openrouter.ai/perplexity/pplx-decider-v1.3:free)). Version 1.3 adds a `locate` question on the Extractions route, which returns a value with its source span and confidence. The page lists zero price for input and output and `is_free: true`.

**New abilities Micah may not know.** (a) **Typed answers with calibrated probabilities** (choice / score / noul), so no JSON parsing and no free-text hallucination for the decision itself. (b) **A free lane with a clean data policy**: the page's `data_policy` is `training:false`, `trainingOpenRouter:false`, `retainsPrompts:false`. (c) **Long state**: 262k hosted context means a whole document or a set of search results can be judged in one request. (d) **`locate`** pulls a field with its source span and confidence, which is closer to citation work than a plain label. (e) One request can carry several questions and answer them together. (f) **Apache-2.0 weights** create a self-host path on controlled hardware, though the full checkpoint needs a CUDA GPU.

**Licence and price.** The official model card labels the checkpoint **Apache-2.0**. Its usage instructions show that authorized users can download it with a Hugging Face token and run it locally; the repository is private, so access is gated rather than an unrestricted public download. The hosted route is **free** on OpenRouter (prompt 0, completion 0, `is_free:true`) with the data policy above. Free-tier availability and terms can change, so keep a paid fallback (Jev at $0.042/M input, or Karpo locally).

**How alive it is.** Released **2026-11-12**; the free variant is live on the model page on 2026-12-09. The official model card showed **86 likes** and **4,396 downloads in the last month** on 2026-12-10; no releases are listed. No rate limit is shown on the page (`limit_rpm` and `limit_rpd` are null), so treat throughput as unknown until measured. It is part of the new decision-model catalog (OpenRouter's Jev article counted 21 decision models on 16 Oct 2026).

**Where it runs.** In two ways: (1) hosted through OpenRouter anywhere with an `OPENROUTER_API_KEY` and HTTPS — GitHub Actions, Termux, a free VM or the phone runner; or (2) self-hosted from the Apache-2.0 checkpoint on Python 3.12+ and a CUDA GPU with room for about 49 GiB of BF16 weights plus working memory. The local model card sets a 32,768-token sequence limit, while the hosted model page lists 262,144-token context. The hosted route needs no server; the key must stay in Actions secrets or the phone env, never in this repository.

**Does it fill a real job.** Yes, two concrete jobs. **UCLRCDE step 4 (keep/drop):** ask a `noul` "is this result relevant to the search intent?" or a `choice` "keep / drop / uncertain" per result, with a calibrated probability to threshold; that is cheaper and more auditable than asking a generative model to say "keep". **APCCS gating:** a `noul` before a destructive tool run, a `choice` for issue triage, or a risk label on a PR. It also complements step 7 as a **gate**, e.g. "is this answer grounded in the supplied quote?" — but it cannot replace the open-ended cross-company critic, and should not be certified as one without the step-7 error tests.

**Competes or complements.** It **complements** the certification (#192 / PR #229) and router (#227) work by adding a cheap, typed classifier that can be certified per task. It **competes** with Jev and Karpo for the same decision slot, and with a generative model used only to emit a label (the model page's own pitch is "replacing that LLM-plus-regex workflow"). It **adds** what the current stack does not have: a zero-cost, typed, probability-returning decision call. `PROVIDER_SWEEP_2026-12.md` notes only that Perplexity's pricing page covers Decisions APIs; it lists neither Decider nor a Decisions API rate card.

**Risks and blockers, each with a solution.**
- **Not a writer or critic.** It returns only a label/probability and never prose. **Solution:** keep it for step 4, gating and routing; leave steps 6 and 7 to the generative models and the cross-company critic.
- **Calibration is aggregate**, not per answer; a confident 1.0 can still be wrong. **Solution:** certify it on our own labelled set and set thresholds from that data, exactly as the Jev article advises; log the probability and the threshold used.
- **Free hosted tier can change or rate-limit; self-hosting is not phone-sized.** **Solution:** keep a paid fallback (Jev) and the local Karpo path; use the Decider weights only on a suitable GPU.
- **Private family-law text leaves the building on the hosted route.** The page says no training and no retention, but this is still a third party. **Solution:** use it on public/synthetic text first; for real client text, require the same privacy review already applied to paid Perplexity in `PROVIDER_SWEEP_2026-12.md`, or use the self-hosted checkpoint on controlled hardware.
- **Decisions API is alpha-ish** (`/api/alpha/decisions`) and the model is new. **Solution:** pin the exact model id and wrap it behind our router so a change is a config change, not a rewrite.

**Verdict: WIN** — plug it into **UCLRCDE step 4** as a keep/drop/uncertain classifier and into **APCCS** as a typed action/merge/issue gate. The free hosted route is immediate; the Apache-2.0 checkpoint is the GPU self-host option. Certify it on our own labels before trusting the probabilities and keep a paid fallback.

---

## 3. OpenRouter free-models collection — https://openrouter.ai/collections/free-models

**directory → inventory #278.** This is a directory page of OpenRouter's free models. Per the 9 Dec note, it is listed and scored entry-by-entry in issue #278, so this file does not re-judge the page. The only thing to say here is that the free-models collection is the natural home for the Decider free variant and for checking whether a link in the other groups still has a live free endpoint on the day it is used.

---

## 4. "What Is Jev?" — https://openrouter.ai/blog/insights/what-is-jev/

**What it is and what it actually does.** An OpenRouter Insights article by Kenny Rogers (21 Sep 2026, updated 16 Oct 2026) explaining TypeSafe's **Jev**, the first "decision model" / System One model: "Jev is a decision model made by TypeSafe" ([article](https://openrouter.ai/blog/insights/what-is-jev/), checked 2026-12-09). You send it a `state` (text or images) plus typed `questions`, and it returns one of four primitives — **Choice** (a fixed option), **Score** (an ordered level), **Noul** (yes/no probability) or **Box** (a box in an image) — with probabilities and a confidence. It generates no text, makes no tool calls and holds no conversation. The article gives real request/response examples, explains how to read probabilities and confidence (threshold bands from your own labelled data), and lists the patterns: route then write, gate a tool call, classify at scale, verify a draft against a policy.

**New abilities Micah may not know.** (a) The **"route-then-write" pattern**: an LLM writes, a cheap decision model checks a typed property (e.g. "is this grounded in the policy?"). (b) **Confidence is concentration, not correctness**; the middle band (near 0.5 for Noul) is an actionable "ask a person" outcome. (c) **Jev leaves text generation, reasoning, tool calls and date math to your code** — a clean division of labour for a pipeline. (d) Box/locate-style extraction is arriving as a companion to decisions.

**Licence and price.** Jev is **proprietary**: "there are no published weights and no paper" ([article](https://openrouter.ai/blog/insights/what-is-jev/)). On OpenRouter it cost **$0.042 per million input tokens**, output free, 262,144-token context, as of 16 Oct 2026. That is cheap in absolute terms but not free; the free Decider (section 2) is the free-lane substitute.

**How alive it is.** Jev released in early access 15 Sep 2026; **Jev 1.14** on 14 Oct 2026; the article updated 16 Oct 2026 and still current on 2026-12-09. OpenRouter listed **21 decision models from 13 makers** on 16 Oct 2026, so the category is growing fast and models will churn.

**Where it runs.** Remote only (TypeSafe API or OpenRouter Decisions API). Works from Actions, Termux or any HTTPS client. No local install.

**Does it fill a real job.** As an **article**, its job is to teach the pattern. The pattern fills UCLRCDE **step 4** (classify/tag results), **step 7 gating** (a Noul "is the answer grounded in these quotes?" used as a cheap pre-check before the real critic), and APCCS **tool/merge gating** and issue triage. It does not fill steps 2, 3, 5 or 6, and it must not replace the cross-company critic.

**Competes or complements.** It **complements** the router (#227) and certification (#229) by supplying a typed, calibratable decision primitive and the "threshold from your own labels" rule. It **competes** with the Decider and Karpo for the same slot, and with any "LLM plus regex" parsing in the current code. It overlaps the "judge/verifier" discussion in `research/architecture/ROUTER_SWARM_2026-12.md`, but as a cheaper, narrower gate, not a judge.

**Risks and blockers, each with a solution.**
- **Proprietary and paid.** **Solution:** borrow the pattern; use the free Decider or local Karpo for the actual call.
- **No visible reasoning**, so it is not an audit trail by itself. **Solution:** log the request id, question names, probabilities and the threshold applied, and keep the state out of the log (the article says the same).
- **Confidence is not correctness in a single call.** **Solution:** label a few hundred examples and set act/caution/human bands; never treat 1.0 as proof.
- **Fast model churn** (21 models in weeks). **Solution:** pin an exact model id and keep the request schema in one adapter.

**Verdict: TOOLBOX** — read it for the **route-then-write, gate-the-action and verify-the-draft** patterns; use the free Decider or Karpo to run them, not paid Jev.

---

## 5. Rezolve "JEV alternatives" — https://www.rezolve.ai/blog/jev-alternatives

**directory → inventory #278.** A directory/buyer's-guide page of JEV alternatives. Per the 9 Dec note, issue #278 lists and scores each entry, so this file does not score the page here.

---

## 6. Pinggy "open-source JEV alternatives" — https://pinggy.io/blog/best_open_source_jev_alternatives_self_hosted_decision_models/

**directory → inventory #278.** A directory of self-hosted/open JEV alternatives. Issue #278 inventories and scores the entries; no separate page judgement is made here.

---

## 7. KDnuggets — 10 GitHub repositories to master AI decision models

**What it is and what it actually does.** A KDnuggets article (Abid Ali Awan, **27 Nov 2026**) that lists ten repositories for "AI decision models", the category that "make decisions instead of generating text" ([article](https://www.kdnuggets.com/10-github-repositories-to-master-ai-decision-models), checked 2026-12-09). The ten are: **vLLM Semantic Router** (a routing decision layer that also supports the D3 decision models), **DecisionFormer** (turn an HF model into a decision model), **StartLux-Decision** (0.8B–27B, confidence-triggered reasoning), **JevTrainer** (LoRA/full fine-tuning and readout heads), **Laya** (lightweight engine, 100+ languages), **Kev** (Qwen-based open decision family), **JevAny** (train/eval/deploy, multimodal), **AnyJev** (convert an existing LLM without fine-tuning), **Decision Index** (a reproducible benchmark), and **Awesome Decision Models** (a curated list). Each entry has a one-paragraph description and a project idea.

**New abilities Micah may not know.** The two entries that matter to us are not the trainers: **vLLM Semantic Router** is a real, active Apache-2.0 router (6,675 stars, 1,205 forks, 714 open issues, created 2025-08-26, last push 2026-12-09, release **v0.5.0 on 2026-12-02**) that routes requests to models and supports D3 decisions; and **Decision Index** is an **MIT** evaluation kit (128 stars, 233 forks, 159 open issues, created 2026-09-22, last push **2026-10-20**) for reproducible decision-model benchmarks. The rest are training frameworks or an awesome list; `Awesome Decision Models` is the discovery surface.

**Licence and price.** The article is copyrighted by KDnuggets; each repository carries its own licence (vLLM Semantic Router Apache-2.0, Decision Index MIT; check each before reuse). Reading and borrowing ideas is free.

**How alive it is.** The article is a month old (27 Nov 2026). Repository health varies; the two named above are alive, and the training repos are mostly experimental. The article itself calls them "experimental projects, frameworks, and tools rather than step-by-step learning materials."

**Where it runs.** Reading only. vLLM Semantic Router is a Python/Go service, not a phone tool; Decision Index runs locally or on Hugging Face Jobs, which makes it an Actions candidate.

**Does it fill a real job.** As a **reading list**, it points at two things we should compare, not install: (a) a learned/semantic **router** for APCCS #201/#227 and UCLRCDE's per-step tier choice; (b) a **calibration benchmark** that can inform PR #229's certified tiers. The other eight are training scaffolds for Micah's local-server plan if he wants to build a decision head, not something the live pipeline needs.

**Competes or complements.** vLLM Semantic Router **competes** with the hand-written router policy in `research/architecture/ROUTER_SWARM_2026-12.md` (#227); read it before building, and consider it only if its routing beats the certified-rule approach. Decision Index **complements** certification (#229 / #192) as a public benchmark, but it is **not** our certification and must not replace the per-step planted-error tests. The awesome list **complements** the toolbox library section of `TOOLS_2026-12-02_SUMMARY.md`.

**Risks and blockers, each with a solution.**
- **Reading list, not a tool.** **Solution:** do not spend a job installing ten repos; cherry-pick vLLM Semantic Router for a comparison and Decision Index for a calibration check.
- **Training repos are experimental.** **Solution:** keep them out of the live path; trial only in a throwaway checkout if the local-server plan starts.
- **vLLM Semantic Router is a server with 714 open issues.** **Solution:** treat it as a design reference or a container-only service; never on the phone merge lane.
- **Decision Index is last pushed 2026-10-20 and is not ours.** **Solution:** use it as a reference benchmark, not a gate; our certification stays the authority.

**Verdict: TOOLBOX** — a reading list. Follow **vLLM Semantic Router** for the router comparison and **Decision Index** for calibration; ignore the trainers for now.

---

## 8. FreeLLMAPI — https://github.com/tashfeenahmed/freellmapi

**What it is and what it actually does.** A self-hosted, MIT-licensed **router that stacks free tiers**: it advertises 10.1 billion tokens per month across 87 free providers and 1,313 free endpoints, behind "One OpenAI-compatible endpoint." ([README](https://github.com/tashfeenahmed/freellmapi), checked 2026-12-09). You add your own provider keys (Google, Groq, Cerebras, OpenCode Zen, Mistral, OpenRouter, Cloudflare, Cohere, Z.ai, NVIDIA, HuggingFace, ModelScope and 75 more, plus any custom OpenAI-compatible endpoint). It exposes `/v1/chat/completions`, `/v1/responses`, `/v1/completions`, images, video, speech, transcriptions, embeddings and `/v1/models`, plus an Anthropic `/v1/messages` surface and a native Gemini/Ollama surface. It routes with seven strategies, fails over on 429/5xx with cooldowns and key rotation, and tracks **per-key RPM/RPD/TPM/TPD** so requests stay under each free-tier cap. Keys are AES-256-GCM encrypted in SQLite; apps see one `freellmapi-…` bearer token. There is a `fusion` virtual model (fan out to a panel, then a judge synthesizes), optional prompt compression, sticky sessions, an MCP server, a dashboard, and setup commands for Claude Code, Codex, Gemini CLI, OpenCode, Aider, Cline, Crush and others.

**New abilities Micah may not know.** (a) **Per-key cap learning and failover** — exactly the bookkeeping that makes a free-provider ladder survive. (b) **One unified key** in front of 87 providers, so the phone runner or an agent points at one base URL. (c) **Tiny footprint**: "~40 MB RSS at idle" and "Runs anywhere Node 20+ runs ... or a small ARM SBC". (d) An **experimental Termux guide** for Android. (e) A **self-updating signed catalog** (free installs get a monthly snapshot; the optional `$19/yr` premium gets it same-day). (f) **Fusion** is a multi-model synthesis pattern that overlaps the swarm idea in #227.

**Licence and price.** **MIT** ([README licence](https://github.com/tashfeenahmed/freellmapi)). The router is free forever; premium is only the live catalog at **$19/yr**. You still need each provider's own free key, and you must obey each provider's terms. The README is explicit: "This project is for personal experimentation and learning, not production." That is a terms/risk flag, not a rejection: use it for the free builder lane and public/synthetic text.

**How alive it is.** **63,938 stars**, 9,481 forks, **46 open issues**, 1,312 commits, created 2026-04-21, last push **2026-12-09**, latest release **v0.16.70 on 2026-12-08**. Extremely active and widely used, but still `0.16.x` and explicitly "not production". Treat it as a fast-moving tool, pin a release.

**Where it runs.** Node 20+ on Windows, macOS, Linux, a Raspberry Pi, or Android via the experimental Termux guide; Docker or the one-line installer. **~40 MB RSS at idle**, so the phone and a free VM are plausible. GitHub Actions cannot host the long-running server, but Actions can call it if it runs on a VM/phone; alternatively run the router on the always-on free VM already proposed in `research/architecture/DOCKER_OFFPHONE_2026-12.md`.

**Does it fill a real job.** Yes. For **APCCS** it is the free-lane **provider router**: one endpoint, automatic failover, per-key caps, and a unified key for the phone runner and builder jobs. That is the operational piece behind `PROVIDER_SWEEP_2026-12.md` and `providers_2026-12.json`. For **UCLRCDE** it can serve the **free/synthetic** lanes (made-up test text, public documents) but **not** real family-law text on free tiers. The **fusion** model is a ready implementation of multi-model synthesis to compare with the swarm design in #227.

**Competes or complements.** It **competes** with our hand-built provider ladder, with OpenRouter as the single gateway, and with LiteLLM/Portkey. It **complements** `PROVIDER_SWEEP_2026-12.md` (#223) and `providers_2026-12.json` by automating the failover and cap tracking those files describe, and it **complements** the router (#227) with a concrete routing strategy and sticky sessions. Unlike itsaplan/agentes (AGPL), it is **MIT**, so the code can be reused in this public repository.

**Risks and blockers, each with a solution.**
- **"Not production" and free tiers have no SLA**; effective quality drops late in the day as top free models hit caps. **Solution:** use it for the builder lane and synthetic tests; keep paid/certified providers for the real UCLRCDE answer path.
- **Free tiers train on data or have terms you must follow.** **Solution:** send only public or made-up text; never private case files; keep the per-provider data terms from `PROVIDER_SWEEP_2026-12.md` as the gate.
- **Many provider keys on one box.** **Solution:** keep them in the encrypted DB or environment, never in Git; run it off the merge-token lane.
- **Alpha surface** (0.16.x, 46 open issues, constant churn). **Solution:** pin the release, pin the model catalog snapshot, and do not put it on the critical path.
- **Anthropic/Gemini surface aliases are routing aliases, not proof of the real model.** **Solution:** check `X-Routed-Via` and the served-model field before trusting a label.
- **Premium is paid.** **Solution:** the free monthly snapshot is enough; do not buy the live feed for the first trial.

**Verdict: WIN** — run it on the phone or the free VM as the **free-lane router** for APCCS (one key, failover, per-key caps) and for UCLRCDE's synthetic/public tests. Keep real case text on the paid, certified path.

---

## 9. Gemini Deep Research agent — https://aistudio.google.com/docs/deep-research

**What it is and what it actually does.** A Google **Gemini Deep Research agent** in preview that "autonomously plans, executes, and synthesizes multi-step research tasks" ([docs](https://aistudio.google.com/docs/deep-research), checked 2026-12-09). It is available only through the **Interactions API**, not `generate_content`, and must run in the background: you create an interaction (optionally with `collaborative_planning`, `visualization`, or a document input) and poll until `completed`. By default it has **Google Search**, **URL Context** and **Code Execution**; you can add a remote **MCP server** or **File Search** over your uploaded corpus. It returns a cited report, can produce charts, and can include documents directly as input. Two versions: `deep-research-preview-04-2026` (fast) and `deep-research-max-preview-04-2026` (more comprehensive).

**New abilities Micah may not know.** (a) **Collaborative planning**: request a plan, refine it with `previous_interaction_id`, then approve and run — a human-in-the-loop research loop. (b) **Background execution + polling** is the required pattern for multi-minute tasks. (c) **MCP and File Search** let it use your own tools or corpus, which is the only way it could ever touch A2AJ-like material. (d) **Visualization** auto-generates charts when asked.

**Licence and price.** Google proprietary preview, governed by the Gemini API terms. The page does not state a free tier; it requires a Gemini API key. Treat cost as "check the current Gemini API price for the chosen model before running"; bulk research is not a free-lane assumption.

**How alive it is.** **Preview** (`preview` callout; Interactions API only). Model ids are dated `04-2026`, so the surface is young and can change. No stars/releases apply. It is a managed Google product, not a community repo.

**Where it runs.** Remote Google API. Any HTTPS client (Actions, Termux, phone runner) can start a job and poll. The work runs on Google's side, so the phone only needs network and a key; the key must never be printed or committed.

**Does it fill a real job.** Partly. It is a **public-web research helper**: it can draft a tool brief, gather public information about a provider, or produce a first-pass reading list for the research queue. It is **not** UCLRCDE step 3 (which must search **A2AJ** and tap links) and **not** step 5 (which must pull exact quotes from specific judgments); its default search is Google, and its output is a synthesized report, not a quote with a pinpoint citation. It could help the **harvest/research lane** and the public half of provider/tool research, with a human check on every fact.

**Competes or complements.** It **competes** with `LearningCircuit/local-deep-research` already catalogued in `TOOLS_D_paper-harvesting.md` and with any generic deep-research helper. It **complements** the harvest and tools-research jobs by drafting public summaries, and it **complements** the provider sweep by checking public pages. It does **not** replace the A2AJ search or the quote extractor, and it must not be treated as a legal source.

**Risks and blockers, each with a solution.**
- **Preview, API-only, background/polling.** **Solution:** wrap it behind a small adapter; do not build it into the critical path until it is stable.
- **Google Search, not A2AJ**; a report is not a quote. **Solution:** use it for public research only; keep A2AJ + exact-quote extraction as the legal pipeline.
- **Synthesized report can be wrong.** **Solution:** require a human or a code check on every claim; never feed its output straight into an answer.
- **Key and privacy.** **Solution:** Actions/phone env only; no private case text, because it is a third-party preview.
- **Cost is unpriced on the page.** **Solution:** check the current Gemini API rate and set a per-job cap before the first bulk run.

**Verdict: TOOLBOX** — a public-research drafting helper for the harvest/tools lane. It does not touch the A2AJ legal pipeline and should not be a legal source.

---

## What each queued job should also consider

**UCLRCDE**
- **Step 4 (keep/drop):** the free Decider is the cheapest concrete candidate; Karpo small variants are the local/offline candidate. Certify both on our own labels before trusting probabilities.
- **Step 7 (verify):** a decision model can be a **pre-gate** ("is the answer grounded in the quote?"), not the cross-company critic. Keep the step-7 planted-error bar.
- **Step 1 (understand):** a typed choice for document type is a natural first use; no prose needed.
- **Step 5 (quotes):** none of these links replace A2AJ search or exact-quote extraction.

**APCCS**
- **Free lane:** FreeLLMAPI (MIT) is the concrete router with failover and per-key caps; run it on the phone or the free VM.
- **Gating:** the free Decider gives typed, auditable gates for tool runs, issue triage and merge risk; deterministic checks still win where a rule exists.
- **Router (#201 / PR #227):** read vLLM Semantic Router and FreeLLMAPI's routing/fusion before extending the hand-written policy; compare, do not swap blindly.
- **Certification (#229):** Decision Index is a public benchmark, not our certification; use it for calibration reference only.

**Local-server plan**
- Karpo's 0.8B–12B family is the trainable, Apache-2.0 branch; test a small variant on CPU before considering a GPU.
- FreeLLMAPI's custom-provider slot can point at a local Ollama/llama.cpp endpoint, which makes the local model usable through the same `/v1` interface.

## What we would do first (smallest first)

1. **Measure the free Decider on step 4.** Take 100–200 labelled keep/drop results, run `noul`/`choice`, and record the probability bands and error rate. No paid key, one free endpoint.
2. **Trial FreeLLMAPI on the free VM or phone** with two or three existing free keys, public text only, and check the per-key cap and failover behaviour against `PROVIDER_SWEEP_2026-12.md`.
3. **Read, do not install:** the Jev article for the route-then-write pattern, and the KDnuggets list for vLLM Semantic Router and Decision Index.
4. **Defer Karpo 31B.** If the local-server plan starts, try the 0.8B/2B/4B variants first; the 31B needs 62.5 GB and a GPU.
5. **Defer Gemini Deep Research** to public research drafting; it does not touch A2AJ or the legal answer.
6. **No sign-ups and no paid keys** — every step above uses an existing free lane or copies an idea.

## Verification note

Every quote above is from the official README, docs page or model page linked beside it, checked on **2026-12-09**. The counts and dates are from the GitHub API or the page on the same date: karpo-decision (45 stars, last push 2026-12-08, no releases), freellmapi (63,938 stars, last push 2026-12-09, latest release v0.16.70 on 2026-12-08), vLLM Semantic Router (6,675 stars, last push 2026-12-09, v0.5.0 on 2026-12-02) and Decision Index (128 stars, last push 2026-10-20). The Perplexity licence, downloadable-weight and self-hosting statements were rechecked on **2026-12-10** against the official model card; the official release post is linked alongside it. No source was run. The separate re-check bot can reopen each link; where a page has changed since 2026-12-09, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you. The draft pull request is opened for you; review it and merge only if you agree. A second bot run will re-open every source and check every claim.
