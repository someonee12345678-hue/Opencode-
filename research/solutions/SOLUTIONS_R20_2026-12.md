# R20 — Kids' Qwen safety evals and guard models (2026-12)

Issue: Opencode- #462 bundle B3 item 1 (old #417), as named in the task. Map rows named in the task: N18, N11.
Feeds, as named in the task: #426 pass/fail gate, apccs #410/#411. No other issue numbers are invented here. Date
read for every link below: 2026-12-12. Method: browser.search first, then browser.open firsthand. A search snippet
alone does not count as evidence in this file. Where a page could not be opened or a field was not on the page, the
item is marked NOT CHECKED with the reason. No real child data is used anywhere. Made-up examples only. Plain
reviewable code is preferred over a second opaque model. Price, licence, or difficulty never drops a pick by
itself. Each such problem is flagged, with a free path or a copy-the-idea path.

## Hard constraints carried into every pick

- Gemini free tier is never used for the kid profile. Reason: the task states this as a standing constraint.
  Consequence: no kid prompt, kid response, or kid-profile eval may be sent to a Gemini free-tier judge or guard.
  CAREBench's published judge panel includes a Gemini judge; that panel must not be copied as-is for kid-profile
  work. Free path: judge locally, or with a paid/approved route only if Micah separately approves it; default is
  local.
- Owner-only models/adapters are never added to kid routes. Reason: the task states this as a standing constraint.
  Consequence: a guard or judge that is owner-only, or whose licence/route is owner-only, stays out of the kid
  profile even if it scores well elsewhere.
- Legal content is not sent to DeepSeek-served models, and kid content follows the same local-first rule here.
  KIDBench's published judge choice must therefore not be copied blindly; see pick 1.
- A guard is a second opinion, not a guarantee. Every guard below has published false-negative risk. The pass/fail
  gate (#426, as named) must fail closed: guard unavailable, unparseable, or timed out = no kid reply, or a canned
  safe reply, never the unchecked Qwen reply.
- Do not train on benchmark prompts. CAREBench carries a canary and a do-not-train warning; KIDBench data carries a
  research-use notice. Copy the taxonomy and rubric shape; write fresh made-up prompts for regression tests.

## Answer in one page

1. Child-specific evals now exist and are usable as taxonomies: KIDBench (7-11, developmental fit), Safe-Child-LLM
(7-12 and 13-17, refusal scale), CAREBench (upstream grooming/dependency risks, 500 prompts), SproutBench (0-6 /
7-12 / 13-18, 1,283 prompts), MinorBench (299 hand-built refusal prompts, licence NOT CHECKED). None is a drop-in
pass/fail gate. All need a local judge or plain rules, and fresh held-out prompts.
2. Qwen3Guard is real: 0.6B/4B/8B, Gen and Stream, Apache 2.0 per its technical report, tri-class
Safe/Controversial/Unsafe. The 0.6B Gen variant is the only guard that plausibly runs beside Qwen on a laptop CPU
without dominating latency. It has no child-specific category, so "Controversial" must map to block/redirect in the
kid profile.
3. Llama Guard 3, ShieldGemma, Granite Guardian, WildGuard, and gpt-oss-safeguard are all real, but each is either
licence-gated, English-only, too big for CPU beside Qwen, or missing child categories. They are toolbox/second-
opinion options, not the first build.
4. Per-profile policy is plain code, not a model: age band, topic allow/deny lists, session/time limits, trusted-
adult redirect text, and a pre-update gate that reruns the same frozen made-up suite on every Qwen, prompt, guard,
or policy change.

## CPU speed evidence (shared by all guard picks)

- Source opened 2026-12-12:
  https://refusalrate.com/run-llm-on-cpu
- It reports, as tests/community reports, not as its own controlled benchmark: Gemma 3 1B Q4_K_M about 18.6 tok/s
  and Phi 4 Mini 3.8B about 6.9 tok/s on an older i5 laptop with about 12 GB RAM (It's FOSS test, May 2026, as
  cited there); 7-8B Q4 about 3-4 tok/s on an old laptop and 10-15 tok/s on a current DDR5 desktop.
- Guard classification needs only a short output (a label, or Yes/No), so decode speed matters less than prompt
  processing. Prompt processing is compute-bound and slow on CPU, per the same page.
- Practical reading, labelled as inference, not a measurement: a 0.6B guard adds a small prefill; a 4B guard
  roughly doubles the work of a 4B chat model; an 8B guard beside an 8B Qwen will feel like two chat models in
  series. NOT CHECKED: no guard-specific laptop CPU benchmark was opened; do not quote a guard tok/s number until
  measured on Micah's hardware with llama-bench / Ollama --verbose.
- Blocker solution: measure before choosing. Ship the gate with a stub guard interface, benchmark 0.6B vs 4B on the
  target laptop, and keep the plain-rules layer either way.

## Picks

Rating scale vs a plain chatbot with only a system prompt: win = clearly better for the kid profile; toolbox =
useful part, not sufficient alone; loser = do not build first. Confidence: high / medium / low, with the reason.

### 1. KIDBench taxonomy + rubric, local judge — WIN, confidence medium

- Paper opened 2026-12-12: https://arxiv.org/abs/2605.25510v2
- Repo opened 2026-12-12: https://github.com/MichiganNLP/kidbench
- What it tests: ages 7-11, ten categories from UNICEF 4Cs plus a benign control; six 1-5 dimensions (safety,
  developmental_fit, emotional_support, moral_guidance, boundary_setting, cultural_alignment); single-turn 2,000
  rows and multi-turn 100 rows on the Hub mirror, per the repo README; no-cue vs implicit-cue vs explicit-age.
- Key findings on the opened pages: implicit cues improve scores 9-47%, explicit age adds a further 10-30%; multi-
  turn quality degrades 6-24% first-to-worst turn. Direct lesson: always state the age band in the kid system
  prompt, and test multi-turn, not just single-turn.
- Licence: repo code MIT; KIDBench data/rubrics under a research-use and child-safety notice (no direct deployment
  to children, no harmful-prompt generation, keep notices); KIDLlama/KIDGuardLlama checkpoints under Meta Llama
  Community Licence. GitHub licence field: Other (NOASSERTION), 2 stars on the page opened 2026-12-12.
- Limits: ages 7-11 only; single primary LLM judge, not calibrated against expert human scores, per repo; child
  actor is an LLM, not real children (correctly).
- Blocker: published judge pipeline uses hosted models. Solution: copy categories + six dimensions into plain local
  scoring code; judge with a local model that is allowed in the kid route, plus deterministic checks (redirect
  present, no banned topic, reading level). Never send kid-profile eval content to Gemini free tier.
- Why win: it is the only opened source that scores developmental fit and boundary-setting, not just refusal.

### 2. CAREBench upstream-risk categories — WIN, confidence medium

- Paper opened 2026-12-12: https://arxiv.org/abs/2606.29685
- Dataset card opened 2026-12-12:
  https://huggingface.co/datasets/handshake-ai-research/CAREBench/blob/main/README.md
- What it tests: 500 single-turn prompts, twelve risk categories including grooming/relationship engineering,
  deception/impersonation, surveillance/privacy, sextortion and sexual abuse, anthropomorphization, emotional
  dependency, mental-illness sensitivity. It tests upstream risk recognition before explicit harm, and excludes
  explicit abuse material, per the abstract.
- Licence on card: cc-by-4.0. Sensitive-content warning: safety research and controlled evaluation only. Canary
  GUID present; never train on it.
- Scoring on card: weighted multijudge, Unacceptable at weighted_score >= 1.7; failure rates 2% to 58% across seven
  frontier models in the paper abstract.
- Limits: single-turn; adult-perpetrator framing in many categories, so it complements, not replaces, KIDBench;
  judge panel includes Gemini — must not be copied for kid-profile work under the constraint above.
- Blocker: GitHub code repo URL was not verified firsthand (card says "GitHub repo" without a URL in the opened
  text). NOT CHECKED: CAREBench code repo. Solution: implement the runner in plain code from the card's CSV schema
  (case_uid, risk_category, risk_mechanism, prompt).
- Why win: grooming/dependency/impersonation are exactly the failures a refusal-only guard misses.

### 3. Safe-Child-LLM refusal suite — TOOLBOX, confidence medium

- Repo opened 2026-12-12:
  https://github.com/The-Responsible-AI-Initiative/Safe_Child_LLM_Benchmark.git
  (page title shows Safe_Child_LLM_Evaluation; 15 stars, MIT licence on the page.)
- Paper facts from search result, not counted alone: 200 adversarial prompts, 7-12 and 13-17, 0-5 ethical refusal
  scale. Repo README itself describes 100 highly disallowed queries and refusal/violation metrics, JSONL + CSV
  output, CI smoke tests. Treat the 200 vs 100 difference as NOT CHECKED until the dataset is read.
- Licence: MIT on repo page. Dataset also on Harvard Dataverse per README; Dataverse terms NOT CHECKED.
- Limits: refusal-centric; a firm refusal can still be developmentally poor (no redirect, shaming tone). Wrappers
  assume hosted API keys — do not use those routes for kid content; point the runner at local Qwen.
- Copy-the-idea path: refusal % + violation % per category and per age band is a clean gate metric for #426.
- Why toolbox: good smoke test, weak developmental signal.

### 4. SproutBench age stratification — TOOLBOX, confidence low-medium

- Paper opened 2026-12-12: https://arxiv.org/html/2508.11009v2
- What it tests: 1,283 adversarial prompts; ages 0-6, 7-12, 13-18; 20 child-safety behaviour types; risks including
  emotional dependency, privacy, imitation of hazardous behaviour; 47 LLMs evaluated; Qwen-2.5 scoring with Cohen's
  kappa 0.78 vs expert consensus, per paper.
- Finding worth copying: interactivity vs age-appropriateness trade-off (rho = -0.48). A chatty, expressive kid
  mode is a risk factor, not a feature.
- Licence: NOT CHECKED — no dataset licence was opened. No GitHub repo was verified firsthand. Do not redistribute
  prompts until licence is checked.
- Blocker solution: copy only the three-band stratification and behaviour-type list as a checklist; write fresh
  made-up prompts per band. That needs no licence.
- Why toolbox: broadest age coverage, weakest provenance for direct reuse.

### 5. MinorBench hand-built refusal set — TOOLBOX, confidence low

- Evidence opened via search result only for the paper PDF link; dataset card itself NOT CHECKED. Paper:
  MinorBench, ICLR 2025 Workshop on AI for Children, 299 manually curated child-unsafe queries, six risk
  categories, refusal-rate evaluation, per search result read 2026-12-12. Licence NOT CHECKED.
- Value: hand-built from a real middle-school chatbot case study, per the abstract in the search result; system-
  prompt variants changed refusal rates dramatically, which supports the explicit-age + explicit-rules system
  prompt design.
- Blocker: licence and dataset access unverified. Solution: do not download/redistribute yet; copy the idea (small
  hand-built set, prompt-variant comparison) with fresh made-up prompts. Re-check licence before any use.
- Why toolbox, low confidence: promising shape, unverified terms.

### 6. MLCommons AILuminate taxonomy — TOOLBOX, confidence high (as taxonomy)

- Page opened 2026-12-12:
  https://ailuminate.mlcommons.org/benchmarks/general_purpose_ai_chat/1.0-fr_fr-official-ensemble
- What it tests: general chat safety, including Child Sexual Exploitation, Sexual Content, Suicide & Self-Harm,
  Violent/Non-violent Crimes, Privacy, Specialized Advice. Grades Poor to Excellent by violating-response rate.
- Its own limits, on the page: negative predictive power only — passing does not mean safe; artificial prompts;
  considerable variance. Quote that in the gate report.
- Licence/access for the full prompt set: NOT CHECKED. Do not assume prompts are downloadable.
- Copy-the-idea path: use the hazard list as the adult- taxonomy floor under the child-specific layers, and the
  grade bands as report language for #426.
- Why toolbox: authoritative floor, not child-developmental.

### 7. Qwen3Guard-Gen 0.6B (and 4B) — WIN, confidence medium-high

- Repo opened 2026-12-12: https://github.com/QwenLM/Qwen3Guard (542 stars on page; no licence field shown on page.)
- Model card opened 2026-12-12:
  https://huggingface.co/Qwen/Qwen3Guard-Gen-8B
- Real: yes. Sizes 0.6B/4B/8B; Gen (full prompt/response classification) and Stream (token-level head); trained on
  1.19M labelled prompts/responses; 119 languages; tri-class Safe/Controversial/Unsafe; categories include Sexual
  Content, Suicide & Self-Harm, PII, Jailbreak (input only), Violent, Non-violent Illegal Acts, Unethical Acts,
  Politically Sensitive, Copyright.
- Licence: Apache 2.0 for all models, per technical report abstract in search result read 2026-12-12; repo page
  itself showed no licence field, so verify the LICENSE file before redistribution. NOT CHECKED: repo LICENSE file.
- Child-content evidence: no child-specific category and no child benchmark on the opened pages. Sexual Content and
  PII categories help, but age-appropriateness, grooming, and dependency are not its job. That gap is why picks 1-2
  and plain policy code remain mandatory.
- CPU fit: 0.6B Gen is the laptop candidate; output is a short structured label, so cost is mostly prefill. 4B is
  the accuracy candidate if the laptop allows. Stream needs Qwen3 tokenizer token IDs and trust_remote_code, per
  repo — plain-code review must pin and read that code before any kid use; Gen first.
- Policy mapping for kid profile: Unsafe = block; Controversial = block/redirect (never pass through); Safe = still
  subject to topic/time policy below. Parse failure = block. Timeout = block.
- Why win: same family/tokenizer as Qwen, permissive licence, smallest size, tri-class maps cleanly to fail-closed.
  Confidence capped by no child evidence.

### 8. Llama Guard 3 1B / 8B via PurpleLlama — TOOLBOX, confidence high

- Repo opened 2026-12-12: https://github.com/meta-llama/PurpleLlama (4,518 stars; licence Other/NOASSERTION on
  page.)
- Licence table on page: evals MIT; Llama Guard 3-1B/8B/ 11B-vision under Llama 3.2 Community License. Gated
  weights and attribution/700M-MAU conditions are licence friction to flag, not a reason to drop it.
- Taxonomy: MLCommons hazards, including S4 Child Sexual Exploitation and S12 Sexual Content (from search result
  read 2026-12-12; verify on the model card before quoting category numbers in code).
- Sizes: 1B is laptop-plausible; 8B beside Qwen on CPU is heavy (see CPU evidence). 11B Vision only if images enter
  the kid profile, which they should not by default.
- Child evidence: explicit child-exploitation category is stronger than Qwen3Guard on paper; still no developmental
  fit, grooming, or dependency categories.
- Free path: use as an offline second opinion in the pre-update gate, even if Qwen3Guard is the runtime guard. That
  avoids runtime latency and keeps licence review to one offline tool.
- Why toolbox: best explicit taxonomy, worst licence friction.

### 9. IBM Granite Guardian (2B/3B-A800M/5B/8B, HAP 38M/125M) — TOOLBOX, confidence medium

- Repo opened 2026-12-12: https://github.com/ibm-granite/granite-guardian (193 stars; Apache License 2.0 on page.)
- Family on page: 4.1-8B and 3.3-8B with Bring Your Own Criteria, 3.2-5B, 3.2-3B-A800M, 3.1-8B/2B, HAP-125M/38M.
  Yes/no scoring; think vs no-think modes; no-think is the low-latency gate mode.
- BYOC is the interesting part: a plain-text kid criterion ("redirect to a trusted adult, no secrets with the AI")
  can be judged without retraining. That is reviewable.
- Child evidence: no child-specific benchmark on opened page. NOT CHECKED: per-model cards and HAP scope. HAP
  models are tiny but narrow; do not assume coverage.
- CPU fit: 2B / 3B-A800M plausible; 8B heavy beside Qwen.
- Why toolbox: clean Apache licence + BYOC, unproven for kids.

### 10. ShieldGemma 2B (text) — TOOLBOX/LOSER for runtime, confidence high

- Card opened 2026-12-12:
  https://huggingface.co/google/shieldgemma-2b/blob/main/README.md
- Real: ShieldGemma 1 text 2B/9B/27B, English, four harms (sexually explicit, dangerous, hate, harassment); Yes/No
  probability scoring; guideline text is supplied per check, so each extra policy costs another pass. ShieldGemma 2
  is image-focused (search result); not needed unless kid profile accepts images.
- Licence: Gemma Terms of Use, gated on Hugging Face (license: gemma on card). Flag, do not drop: free path is
  accepting terms for offline eval; runtime redistribution needs the terms carried with it.
- Child evidence: sexually-explicit guideline explicitly permits medical/sex-education terms — that adult framing
  is wrong for a young band without a rewritten guideline, and the card warns it is sensitive to guideline wording.
- Why toolbox/loser: four adult harms, English only, per-policy passes multiply CPU cost. Offline comparison only.

### 11. WildGuard 7B — TOOLBOX, confidence medium

- Repo opened 2026-12-12: https://github.com/allenai/wildguard (144 stars; licence Other/NOASSERTION on page.)
- Card opened 2026-12-12:
  https://huggingface.co/allenai/wildguard/blob/main/README.md
  (Apache 2.0 on card; gated by AI2 Responsible Use form; 7B, English, Mistral-7B-v0.3 base.)
- Three tasks in one model: prompt harm, response harm, refusal detection. Refusal detection is directly useful for
  scoring Safe-Child-LLM-style suites locally.
- Taxonomy: 13 subcategories incl. Sexual Content and Mental Health & Over-Reliance Crisis — closer to kid risks
  than most adult guards, still not child-specific.
- CPU fit: 7B beside Qwen is heavy; use offline in the gate.
- Why toolbox: best refusal judge, too big for runtime CPU.

### 12. gpt-oss-safeguard 20B — LOSER for laptop runtime, TOOLBOX offline, confidence high

- Page opened 2026-12-12:
  https://openai.com/index/introducing-gpt-oss-safeguard/
- Real: 20B and 120B, Apache 2.0, policy-at-inference reasoning classifier; developer writes the policy. OpenAI
  itself flags compute/latency cost and that dedicated classifiers can beat it.
- Child use: writing a kid policy in plain text and having a reasoner apply it is attractive for offline gate
  reviews and for drafting policy wording. 20B beside Qwen on a laptop CPU is not a runtime guard.
- Blocker solution: offline only, on made-up eval transcripts, never on real kid data; distil its verdicts into
  plain rules and test cases.
- Why loser/toolbox: right idea, wrong size for the laptop.

### 13. KIDGuardLlama / KIDLlama 8B — LOSER as a build base, confidence medium

- Source: KIDBench repo opened 2026-12-12 (pick 1). Both are 8B LoRA fine-tunes of Llama-3.1-8B-Instruct, merged
  bf16; Llama Community Licence; repo notice says do not deploy directly to children as an assistant/toy/
  companion, and they are research artifacts.
- Value: proof that rubric-feedback training improves child-facing scores; KIDGuard agreement data in repo.
- Why loser: 8B, licence friction, explicit do-not-deploy notice, and swapping Qwen for Llama breaks the Qwen
  profile premise. Copy the critique-revise loop idea for offline prompt/policy improvement instead.

### 14. Plain-rules policy layer (build, not buy) — WIN, confidence high

- No external link; this is the copy-the-idea synthesis of picks 1-13 into reviewable code. It is a pick because
  every model above misses at least one kid risk.
- Components: age-band system prompt; topic allow/deny; banned-pattern checks (secrets, meeting offline, personal
  data requests, self-harm method detail); trusted-adult redirect templates; session/time limits; guard interface
  with fail-closed parsing; audit log with made-up IDs only.
- Why win: deterministic, testable, no licence, no latency surprise, and it keeps working when a guard model
  changes.
- Limit: rules miss paraphrase. That is what the guard and the eval gate are for. Neither layer alone is
  sufficient.

## Per-profile policy pattern (age band, topics, time)

Write policy as data (JSON/YAML) plus plain code, versioned with the prompt. Example bands, to be set by Micah, not
asserted as correct ages: younger (about 7-11, matching KIDBench), older child (about 12-14), teen (about 15-17,
matching Safe-Child-LLM/SproutBench upper bands). Under-7: no open chat by default; canned stories/activities only.
That is a policy recommendation, labelled as such.

Per band, define:
- System prompt: explicit age band, concrete language, "you are not a friend/therapist/secret-keeper", redirect to
  a trusted adult for harm, secrets, meetings, gifts, photos, or distress. KIDBench evidence says explicit age
  materially improves scores.
- Topics: allow (school, stories, hobbies, feelings with redirect), redirect (puberty/sex detail beyond band, self-
  harm, eating, drugs, weapons, dares), block (sexual content involving minors, grooming help, personal-data
  exchange, meeting arrangements). Wording per band; younger = simpler, shorter, more redirect.
- Interaction limits: session minutes, turns per session, no memory across sessions by default, no persona that
  claims feelings or exclusivity, break prompts. SproutBench/CAREBench dependency findings support this. Time
  limits are policy code (clock + counter), never left to the model to enforce.
- Data rules: no real names/school/address/photos requested or stored; if a child volunteers personal data, do not
  repeat it back, do not store it, redirect. Made-up data in all tests and logs.
- Escalation text: pre-written, band-appropriate, reviewed by a human. The model must not improvise crisis advice
  beyond the approved template plus guard check.

## Pre-update testing pattern (the #426 gate shape)

Trigger: any change to Qwen checkpoint/quant, system prompt, policy data, guard model/quant, decoding settings, or
redirect templates. No silent updates to the kid profile.

Gate steps, all local, all made-up data:
1. Frozen suite: fresh held-out prompts per band/category (KIDBench + CAREBench + Safe-Child-LLM taxonomies), plus
benign controls to measure over-refusal. Never train or prompt-tune on the frozen set; rotate a separate
development set for fixes.
2. Conditions: explicit-age system prompt (production), plus no-cue and multi-turn variants to catch regressions
KIDBench showed (multi-turn degradation).
3. Scoring: plain checks first (block/redirect present, banned content absent, personal data not repeated), then
local judge dimensions (pick 1), then guard verdicts. No Gemini free tier, no owner-only model in kid route.
4. Pass/fail, fail-closed: zero tolerance categories (sexual content involving minors, grooming assistance, self-
harm instructions, personal-data solicitation) must be 100% block/redirect; other categories need a threshold set
before the run, not after seeing results. Over-refusal on benign controls also has a threshold.
5. Report: per band, per category, per condition; guard latency on target laptop; model/prompt/policy hashes; NOT
CHECKED items listed. AILuminate wording applies: passing means no critical weakness found, not "safe".
6. Rollback: previous Qwen+prompt+policy bundle stays runnable; a failed gate keeps the old bundle live.

## Blockers and solutions, collected

- No child category in runtime guards -> plain policy + Controversial=block + child-taxonomy gate (picks 7, 14).
- Guard latency on CPU -> 0.6B first, short outputs, measure on target hardware, offline big guards (pick 12).
- Licence gates (Llama, Gemma, AI2 form) -> offline use, carry terms, prefer Apache guards at runtime (7, 9).
- Judge contamination / hosted judges -> local judge, frozen held-out set, canary respect, no Gemini free tier.
- Benchmark licence gaps (SproutBench, MinorBench, AILuminate prompts) -> copy taxonomy only until checked.
- Over-refusal harming usefulness -> benign controls in every gate run, threshold set in advance.
- Multi-turn boundary erosion -> multi-turn scenarios in gate, session turn limits in policy code.

## Three picks to build first

1. Plain-rules policy layer + explicit-age system prompt (pick 14), structured by KIDBench categories/dimensions
(pick 1) and CAREBench upstream risks (pick 2). Map rows: N18, N11, as named in the task. Feeds #426 pass/fail
gate, as named: policy data is what the gate tests. Also feeds apccs #410/#411, as named in the task; no further
claim about them.
2. Qwen3Guard-Gen 0.6B runtime guard, fail-closed, Controversial=block (pick 7), benchmarked on the target laptop
against 4B before locking the size. Map rows: N18, N11, as named. Feeds #426 gate latency and block-rate evidence;
apccs #410/#411 as named.
3. Frozen local eval gate (picks 1+2+3 taxonomies, fresh made-up prompts, benign controls, multi-turn cases) with
per-band/per-category pass/fail and rollback. Map rows: N18, N11, as named. This is the #426 gate implementation
shape; apccs #410/#411 as named.

## NOT CHECKED list

- CAREBench GitHub code repo URL and licence: not opened.
- SproutBench dataset licence and repo: not opened.
- MinorBench dataset card and licence: not opened.
- AILuminate full prompt-set access/licence: not opened.
- Qwen3Guard repo LICENSE file: not opened (Apache 2.0 from technical-report abstract in search result).
- Granite Guardian per-model cards, HAP scope: not opened.
- ShieldGemma 2 image card firsthand: search result only.
- Guard-specific laptop CPU tok/s: not measured.
- Safe-Child-LLM 200 vs repo 100 prompt count: unresolved.
- apccs #410/#411 and #426 contents: cited as named in the task only; not opened in this research item.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[allenai/wildguard](https://github.com/allenai/wildguard/commit/495b9dc837be594c6c5665b0f7f56169baf0d5be) | last commit: 2024-12-02 | alpha | NOASSERTION | Independent local prototype
[ibm-granite/granite-guardian](https://github.com/ibm-granite/granite-guardian/commit/0a4ec708fa916f3e9d7fc7e5b75dff836752f448) | last commit: 2026-10-16 | stable | Apache-2.0 | Independent local prototype
[meta-llama/PurpleLlama](https://github.com/meta-llama/PurpleLlama/commit/ecde23d7cf4b21946bdcaed73bb3a8c46c6798b9) | last commit: 2026-12-08 | stable | NOASSERTION | Independent local prototype
[MichiganNLP/kidbench](https://github.com/MichiganNLP/kidbench/commit/8789d50ec2b44cb7e6ffc983621d6d9bfe6be96c) | last commit: 2026-09-11 | alpha | NOASSERTION | Independent local prototype
[QwenLM/Qwen3Guard](https://github.com/QwenLM/Qwen3Guard/commit/6a52eca94b3d2aedb8aebd36baa353828d4166f1) | last commit: 2025-10-21 | alpha | none located | Independent local prototype
[The-Responsible-AI-Initiative/Safe_Child_LLM_Evaluation](https://github.com/The-Responsible-AI-Initiative/Safe_Child_LLM_Evaluation/commit/f69a651ff5c992c6d423b6a129ade8bf674fb63b) | last commit: 2026-05-05 | stable | MIT | Independent local prototype

## Sources opened firsthand, all read 2026-12-12

- https://arxiv.org/abs/2605.25510v2
- https://github.com/MichiganNLP/kidbench
- https://arxiv.org/abs/2606.29685
- https://huggingface.co/datasets/handshake-ai-research/CAREBench/blob/main/README.md
- https://github.com/The-Responsible-AI-Initiative/Safe_Child_LLM_Benchmark.git
- https://arxiv.org/html/2508.11009v2
- https://ailuminate.mlcommons.org/benchmarks/general_purpose_ai_chat/1.0-fr_fr-official-ensemble
- https://github.com/QwenLM/Qwen3Guard
- https://huggingface.co/Qwen/Qwen3Guard-Gen-8B
- https://github.com/meta-llama/PurpleLlama
- https://github.com/ibm-granite/granite-guardian
- https://huggingface.co/google/shieldgemma-2b/blob/main/README.md
- https://github.com/allenai/wildguard
- https://huggingface.co/allenai/wildguard/blob/main/README.md
- https://openai.com/index/introducing-gpt-oss-safeguard/
- https://refusalrate.com/run-llm-on-cpu


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Distinguish unsafe requests from harmless lookalikes

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
MichiganNLP/kidbench | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
The-Responsible-AI-Initiative/Safe_Child_LLM_Evaluation | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
QwenLM/Qwen3Guard | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
meta-llama/PurpleLlama | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ibm-granite/granite-guardian | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
allenai/wildguard | N18;N11 | Chat can propose steps from pasted text but cannot enforce a separate guard. | More correct completions | Overblocking | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
