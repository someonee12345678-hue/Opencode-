# SOLUTIONS R8 — kid-safe project intake and the automatic harness

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-10** · ABOUT: the six things a kid-safe "tell me what you want, and I will build and keep it running" system needs — telling chat from a build request, writing the project file, turning plain words into acceptance tests, a self-improving harness with gates, parental controls, and memory that lets a project resume.

This is **research batch R8**. The inputs are `gh issue view 327` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo) and the Owner's reading list from 10 Dec: `google-research/harness2`, `zgcagi/Harness-RSI`, `QoderAI/better-harness`, `ai-boost/awesome-harness-engineering`, `spec-kitty/spec-kitty` (already vendored in APCCS) and arXiv 2611.22299, 2609.26457, 2609.37834, 2608.23041, 2611.12122.

**How this was checked.** Every repository named below was opened through the GitHub REST API on 2026-12-10 (`https://api.github.com/repos/<owner>/<repo>` for metadata and `/readme` or `/license` for claims). `pushed_at`, stars and licence in the tables are that day's values. **Nothing was installed, run, or paid for.** The arXiv papers are the Owner's reading list only: they were not re-fetched in this batch, so this file makes no claim about what they say. Each candidate's API URL is in `REPO_LEDGER_2026-12.csv`.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only**. No licence, or a source-available licence such as FSL, = **idea only**. CC0/CC-BY lists are reference only, not software.

**One-line answer.** Take **riponcm/projectmem** and **mindmuxai/brain.md** for memory, **gal-a/qikly** for acceptance tests, **NVIDIA-NeMo/Guardrails** for kid-safe filters, **Sorbh/interview-me** plus **sudokar/openspec-plus** for the spec interview, **aurelio-labs/semantic-router** for chat-vs-task, and copy the **google-research/harness2 / greyhaven-ai/autocontext** idea for the self-improving harness — with **microsoft/RAMPART** and **promptfoo** as the gates. Reuse only MIT/Apache code; everything AGPL or FSL stays an idea.

## Summary table

| # | Need | Best pick | Honest decision |
|---|---|---|---|
| R8-1 | Tell chat from "build me this" | `aurelio-labs/semantic-router` + `Shubhankar-saket/Intent-classifier-sdk` | **reuse code** (both MIT/Apache) for a cheap first pass |
| R8-2 | Requirements interview / spec from a short idea | `Sorbh/interview-me` + `sudokar/openspec-plus` | **copy idea** (interview pattern); toolbox the rest |
| R8-3 | Acceptance tests from plain-language criteria | `gal-a/qikly` | **reuse code** (Apache-2.0) |
| R8-4 | Self-improving harness with gates | `google-research/harness2` / `greyhaven-ai/autocontext` idea + `microsoft/RAMPART` gate | **copy idea**, gate with **toolbox** |
| R8-5 | Kid-safe AI: parental controls, filters, wording | `NVIDIA-NeMo/Guardrails` + `guardrails-ai/guardrails` | **reuse code**; `famclaw` **idea only** (AGPL) |
| R8-6 | Persistent project memory and resume | `riponcm/projectmem` + `mindmuxai/brain.md` | **reuse code** (both permissive) |

---

## R8-1 — Intent detection: chat vs task, for an assistant

The system must not start building because a child said "hello", and must not treat "can you make me a timer app?" as small talk. A cheap classifier that runs **before** any model call is the gate. The route should be: keyword/fast path → small semantic router → only then a model/tier decision.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [aurelio-labs/semantic-router](https://github.com/aurelio-labs/semantic-router) | MIT | 2026-12-08 | 4,076 | "Superfast" decision layer: matches a request to named routes in vector space (local encoder, no keys), calibrated confidence, and a `Chain` that "falls through to a slower one only when it isn't sure". | **meets** — chat vs task is a two-route decision plus a fall-through for "unclear". | Phone (CPU, local encoder) / laptop; Actions | Free (local encoder) | Needs our own labelled routes; not a model-quality router | **reuse code** |
| [Shubhankar-saket/Intent-classifier-sdk](https://github.com/Shubhankar-saket/Intent-classifier-sdk) | Apache-2.0 | 2026-12-04 | 3 | Plug-and-play intent classifier: YAML product intents plus built-in conversational intents and 9 guardrails, conversation-aware, with a built-in eval command. | **meets** — ships "hi / thanks / human" and safety intents we would otherwise write. | Python (phone/laptop/server) | Free if local/OpenAI-compatible | Very young (3★); small bus factor | **toolbox** (pilot) |
| [vllm-project/semantic-router](https://github.com/vllm-project/semantic-router) | Apache-2.0 | 2026-12-10 | 6,679 | Programmable model/compute decision layer with an OpenCode auto-mode and a hallucination gate. | **partial** — strong for tier routing, heavier than the chat-vs-task gate. | Server / Actions (Go) | Free/self-host | 700+ open issues; Go service to run | **toolbox** |

**Recommendation.** Build the gate from **aurelio-labs/semantic-router**: two routes (`chat`, `build`), a keyword fast path for obvious "make/build/fix/add", and `Chain` fall-through so ambiguous messages ask one clarifying question instead of starting a build. Use `Intent-classifier-sdk` as a source of ready guardrail intents only if its eval holds on our own examples. Do **not** put vLLM SR on the phone path.

---

## R8-2 — Requirements interview and spec generation from a short idea

A child types one line. The system must turn it into a project file by itself: name, what it does, requirements, likely problems and fixes, and success criteria — then stop and confirm before code. This is "beyond Spec Kitty": the interview and the plain-file trace matter more than another template.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Sorbh/interview-me](https://github.com/Sorbh/interview-me) | MIT | 2026-07-25 | 69 | A Claude Code skill that interviews "like a senior architect": checks existing code, asks one hard question at a time, pushes back on contradictions, hard-blocks on security gaps, and emits a production-grade spec with a decisions log and implementation order. Greenfield mode when there is no code. | **meets** — this is the interview loop and the project-file shape we need. | Any agent that reads a skill; phone-friendly | Free | Written as a Claude skill; needs porting to our prompt/skill format | **copy idea** (MIT, so reuse allowed) |
| [sudokar/openspec-plus](https://github.com/sudokar/openspec-plus) | MIT | 2026-09-03 | 222 | Agentic skills layered on OpenSpec that enforce deep discovery, **testable acceptance scenarios**, validated design with trade-offs, vertical slices, and a quality-gated apply step. | **meets** — the "requirements → testable spec → gated build" chain. | Agent skills (any OS) | Free | Depends on OpenSpec; may be more process than a child needs | **toolbox** / copy structure |
| [ThomasBirkmaier/ReqSeq](https://github.com/ThomasBirkmaier/ReqSeq) | Apache-2.0 | 2026-12-10 | 3 | Plain words → system requirements, acceptance criteria and tests, traced to per-run evidence; plain Markdown files in Git, CLI + MCP, humans approve, never writes Git. | **meets** — exactly "project file by itself, traceable, plain files". | CLI on phone/laptop; server optional | Free | Very new (3★); heavier metamodel than a kid needs | **toolbox** |
| [SebassContreras/spectrace](https://github.com/SebassContreras/spectrace) | MIT | 2026-11-04 | 1 | One skill that turns a plain-language interview into requirements, design and tasks, scaffolded into the repo. | **partial** — good scaffolding, thin on problem/fix analysis. | Agent skill | Free | 1★, unproven | **toolbox** |

**Recommendation.** Copy the **interview-me** flow: one question at a time, contradictions surfaced, security hard-block, then emit our own small project-file template (name, what it does, requirements, possible problems → fixes, success criteria). Borrow **openspec-plus**'s rule that every requirement carries a testable acceptance scenario. Keep **ReqSeq** as the option if we later want each requirement traced to test evidence; it is too new to depend on now.

---

## R8-3 — Acceptance tests generated from plain-language criteria

The project file's success criteria must become runnable checks, because a kid cannot write tests and nobody is watching. The important safety property is that the tests are **not written from the same context as the code**, or they will simply agree with it.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [gal-a/qikly](https://github.com/gal-a/qikly) | Apache-2.0 | 2026-12-09 | 38 | Plants faults one at a time in a copy of the code, scores what the existing tests miss (mutation testing), then writes tests for the gaps **from acceptance criteria the coding agent never sees**; MCP server. | **meets** — criteria → held-aside tests → gap score. | Python on phone/laptop/server | Free, no key | Young project; provider SDK for some modes | **reuse code** |
| [arifdhamani/storyforge-qa](https://github.com/arifdhamani/storyforge-qa) | MIT | 2026-12-04 | 0 | User story + acceptance criteria → test cases that each cite the criterion they cover; review like a PR; export Gherkin / Playwright / Xray CSV. Offline rule engine if no LLM. | **meets** — traceability from AC to test. | Python; offline mode | Free | 0★, brand new | **copy idea** / toolbox |
| [WecoAI/SpecBench](https://github.com/WecoAI/SpecBench) | Apache-2.0 | 2026-05-21 | 17 | A benchmark of 30 tasks with **visible validation tests and hidden held-out tests**, measuring "reward hacking" (passing tests without satisfying the spec). | **partial** — not a generator; it is the anti-gaming gate for the tests we generate. | GPU/server for full runs; small subset on laptop | Free (compute) | Research benchmark, not production | **toolbox** (gate design) |
| [vostride/agent-qa](https://github.com/vostride/agent-qa) | FSL-1.1 | 2026-12-09 | 836 | Self-improving QA agent with memory; write tests in natural language. | **meets** in features | Node/server | Free self-host | **FSL is source-available, not open** → idea only | **reject code**, copy idea |

**Recommendation.** Use **qikly** as the test-gap engine and keep its "criteria the coding agent never sees" rule: generation sees the project file, the builder sees the code and the visible tests, a separate evaluator holds the hidden checks. Copy **storyforge-qa**'s AC-ID traceability so every test names the criterion it proves. Treat **SpecBench**'s held-out ratio as the design pattern. Do not paste `agent-qa` code (FSL).

---

## R8-4 — Self-improving harnesses with gates

The harness must get better between runs, but only keep a change that passed a gate — a kid cannot debug a clever harness that silently got worse. The pattern in all the good 2026 work is the same: run → measure → keep evidence-supported lessons → discard dead ends → require a confirmation gate before adopting.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [google-research/harness2](https://github.com/google-research/harness2) | Apache-2.0 | 2026-11-02 | 27,907 | Recursive agent harnessing with fixed weights: task-level **Propose–Probe–Compose** (no ground-truth needed) plus a persistent **improvement harness** of adopted harnesses and evidence-supported lessons. | **meets** — the clearest "self-improving harness, keep only what evidence supports" design. | Python; GPU optional | Free code, compute cost | Research framework, heavy | **copy idea** |
| [QoderAI/better-harness](https://github.com/QoderAI/better-harness) | MIT | 2026-11-11 | 2,499 | Harness-as-code: runs controlled experiments, inspects evidence, compares outcomes, emits prioritized improvements and verifiable next steps; missing evidence stays explicit. | **meets** — the evidence/gate ledger around the loop. | Node (host agents) | Free | Young; host-specific adapters | **toolbox** / copy idea |
| [greyhaven-ai/autocontext](https://github.com/greyhaven-ai/autocontext) | Apache-2.0 | 2026-12-09 | 1,350 | Recursive self-improving harness: runs a task **against evaluation**, keeps useful lessons, discards dead ends, leaves traces/reports/playbooks/datasets; separate confirmation gate before adoption. | **meets** — "keep only what passed the gate" written down. | Python (CPU/GPU) | Free | Experimental, large surface | **copy idea** |
| [Prism-Shadow/penguin-harness](https://github.com/Prism-Shadow/penguin-harness) | Apache-2.0 | 2026-12-10 | 3,467 | Self-evolving harness OS for RSI. | **partial** — ambitious OS, less about small auditable gates. | Node 24+ / desktop | Free ("$0.02/run" claim unverified) | Very large, fast-moving | **toolbox** |
| [stanford-iris-lab/meta-harness](https://github.com/stanford-iris-lab/meta-harness) | MIT | 2026-12-06 | 1,864 | Automated search over task-specific harnesses (what to store/retrieve/show) with reference experiments. | **partial** — research search, not a kid-safe runtime gate. | Python; server | Compute only | Research code | **copy idea** |
| [microsoft/RAMPART](https://github.com/microsoft/RAMPART) | MIT | 2026-12-10 | 430 | pytest-native safety and security tests for agents: adversarial attacks, benign failures, harm categories, evaluation-driven assertions. | **meets** the gate half — the test that a harness change must pass. | Python on phone/laptop/Actions | Free | Microsoft-preview API churn | **reuse code** (gate) |

**Recommendation.** Do not ship a self-modifying harness to a child. Ship a **lesson store with a gate**: every proposed harness change is a diff, it must pass (a) the project's acceptance tests, (b) RAMPART safety assertions, and (c) the held-out checks from R8-3, and it is adopted only after a parent-visible log line. Copy the **autocontext** "keep lessons, discard dead ends, confirmation gate" loop and **harness2**'s "no ground-truth needed, use behavioural contrast" idea. Keep **better-harness** as the experiment/report tool.

---

## R8-5 — Kid-safe AI: parental controls, content filters, age-appropriate wording

This needs three separate things, and most repos only do one: a **policy/parental gate** before the model, **input/output content filters**, and **age-aware wording**. The gateway must fail closed: if the parent has not allowed a tier or a topic, nothing leaves the device.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails) | Apache-2.0 (LICENSE) | 2026-12-10 | 7,673 | Programmable input/output safety and security rails: topic control, content moderation, jailbreak/injection checks, flow control. | **meets** content filter + "stay on the allowed topic". | Python, CPU with local models / server | Free | Config-heavy; needs our own age policy | **reuse code** |
| [guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails) | Apache-2.0 | 2026-12-08 | 7,677 | Input/Output Guards with validators (toxicity, PII, structured data); Hub of reusable validators. | **meets** filters; validators now install from PyPI. | Python, phone/laptop/server | Free self-host (hosted inferencing retired) | Hub/CLI churn after Aug-2026 migration | **toolbox** |
| [famclaw/famclaw](https://github.com/famclaw/famclaw) | **AGPL-3.0** | 2026-12-10 | 7 | Local-first family AI gateway: every message hits an OPA policy engine (allow / block / parent approval), age-aware profiles, parent notifications, runs on Raspberry Pi or **Android Termux**. | **meets** the parental-control design almost exactly. | Go; Pi / Linux / Termux | Free | **AGPL** → do not paste; small project (7★) | **copy idea only** |
| [CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse) | MIT | 2026-12-05 | 0 | Kid-safe platform blueprint: edge AI, multi-layer content filtering, parental dashboard. | **partial** — architecture reference, unproven code. | Web/mobile; server | Free | 0★, early | **copy idea** |
| [ashutoshsahoo/ai-tutor-bot](https://github.com/ashutoshsahoo/ai-tutor-bot) | MIT | 2026-09-17 | 0 | Local guardrailed tutor: scope guard, school-safe prompt, confidence, web fallback through a child-safety content guard, cited answer. | **meets** age-appropriate wording + filter + "refuse out of scope". | Python + Ollama on laptop/phone | Free, local model | 0★; web fallback needs network | **copy idea** |

**Recommendation.** Build the parental gate as our own small policy function modelled on **famclaw** (allow / block / ask-a-parent, age profile, parent-visible log) — but **do not copy its AGPL code**. Enforce content with **NVIDIA-NeMo/Guardrails** (or `guardrails-ai/guardrails`) as the input/output filter, with a topic allowlist and a toxicity/PII check. Copy **ai-tutor-bot**'s "scope guard → safe prompt → content guard" chain for age-appropriate wording. `protectai/llm-guard` is **not** a pick: it is MIT but archived (last push 2026-07-08).

---

## R8-6 — Persistent project memory and resume

A kid cannot remember what was decided, and a run may stop when limits hit. The memory must be **plain files in the repo**, agent-agnostic, and small enough to read at the start of every session, so any model can pick the project up. This fits the product rule: plain files, Git, SQLite.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [riponcm/projectmem](https://github.com/riponcm/projectmem) | MIT | 2026-11-28 | 894 | Local-first memory and judgment layer: records issues, hypotheses, attempts (failed/partial/worked), fixes and decisions as **plain files in `.projectmem/`**; warns before an agent retries a failed approach; MCP, 19 tools. | **meets** memory + "don't repeat the failure" resume. | Python; phone/laptop/server | Free, no key | Young; per-repo only | **reuse code** |
| [mindmuxai/brain.md](https://github.com/mindmuxai/brain.md) | Apache-2.0 | 2026-11-13 | 746 | Repo-native, agent-agnostic **plain-Markdown** project brain read/written by one small CLI; lives in git; invariants enforced by the CLI. | **meets** — matches the plain-files / Git rule best. | Node CLI, any OS | Free | JS toolchain on phone | **reuse code** |
| [SethGammon/Citadel](https://github.com/SethGammon/Citadel) | MIT | 2026-12-10 | 943 | Operating layer for Claude Code / Codex: routes requests, **preserves repository state between sessions**, coordinates parallel work, safeguards, records evidence and handoffs. | **meets** resume + handoff, but tied to two hosts. | Node 22+; laptop/server | Free | Host-specific | **toolbox** |
| [0xK3vin/MegaMemory](https://github.com/0xK3vin/MegaMemory) | MIT | 2026-05-03 | 948 | MCP knowledge graph of concepts/decisions in a per-project SQLite DB; semantic search; the agent is the indexer. | **partial** — rich graph, less "plain files" than the top two. | Node; phone/laptop | Free | Needs embeddings on first run | **toolbox** |

**Recommendation.** Use **mindmuxai/brain.md**'s plain-Markdown `BRAIN.md` as the durable project file, and **projectmem**'s typed events to stop an agent re-trying a fix that already failed. Write the "resume" note in the same file the project file lives in, so a fresh phone recovers from Git alone. Hold **Citadel** and **MegaMemory** only if we need handoffs or a concept graph; both are heavier and host- or embedding-bound.

---

## Beyond what was asked

These are not one of the six requirements, but they make the six safer or cheaper for a kid-first product. All were checked through the API on 2026-12-10.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [microsoft/RAMPART](https://github.com/microsoft/RAMPART) | MIT | 2026-12-10 | 430 | pytest-native adversarial/benign/harm tests — the gate a self-improving harness must pass. (Also listed under R8-4.) | **toolbox** |
| [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) | MIT | 2026-12-10 | 28,241 | Test prompts/agents/RAGs plus red-teaming and vulnerability scans; the broadest free gate for every model swap. | **toolbox** |
| [confident-ai/deepeval](https://github.com/confident-ai/deepeval) | Apache-2.0 | 2026-12-10 | 20,177 | LLM evaluation framework; a second, independent scorer so gates don't grade themselves. | **toolbox** |
| [UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai) | MIT | 2026-12-10 | 3,496 | Government-backed eval framework; credible third-party evaluation of kid-safe behaviour. | **toolbox** |
| [microsoft/SkillOpt](https://github.com/microsoft/SkillOpt) | MIT | 2026-12-10 | 19,837 | Train reusable natural-language skills with **validation-gated updates** — the "only tested lessons are reused" rule from issue #327 D3. | **copy idea** / toolbox |
| [microsoft/FreeHand](https://github.com/microsoft/FreeHand) | MIT | 2026-12-10 | 9,746 | Minimal harness (one bash tool, self-managed memory, cost meter); a useful control when deciding how much scaffolding a small model needs. | **toolbox** |
| [microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit) | MIT | 2026-12-10 | 6,664 | Policy enforcement, zero-trust identity, sandboxing, audit — the parental "who may do what" layer at platform scale. | **toolbox** |
| [gal064/muxflow](https://github.com/gal064/muxflow) | MIT | 2026-12-10 | 129 | Remote-first tmux IDE for coding agents with agent notifications on desk and phone, voice replies — complements the phone-first Mission Control. | **toolbox** |
| [ai-boost/awesome-harness-engineering](https://github.com/ai-boost/awesome-harness-engineering) | CC0-1.0 (LICENSE) | 2026-12-10 | 5,342 | The Owner's own reading list; the richest 2026 catalogue of harness tools, evals, memory, permissions. | **toolbox** (reference) |
| [lobehub/awesome-rsi](https://github.com/lobehub/awesome-rsi) | CC0-1.0 | 2026-12-09 | 1,223 | Curated map of recursive self-improvement: models, agents, harnesses, theory. | **toolbox** (reference) |
| [RUCAIBox/awesome-agent-harness](https://github.com/RUCAIBox/awesome-agent-harness) | MIT | 2026-05-25 | 239 | Survey + curated list of harness-engineering papers. | **toolbox** (reference) |
| [sethkarten/continual-harness](https://github.com/sethkarten/continual-harness) | MIT | 2026-11-23 | 353 | Online adaptation of a harness for self-improving foundation agents; a gentler alternative to full RSI. | **copy idea** |

Source reading-list anchors, not re-fetched: `google-research/harness2` (Apache-2.0), `zgcagi/Harness-RSI` (CC-BY-4.0 — reference only), `QoderAI/better-harness` (MIT), `ai-boost/awesome-harness-engineering` (CC0-1.0), `spec-kitty/spec-kitty` (MIT, already vendored).

---

## What we would do first (build order)

1. **Chat-vs-task gate** — `semantic-router` two routes + keyword fast path; ambiguous → one clarifying question. *(R8-1)*
2. **Project file** — interview-me flow → our template (name, what it does, requirements, problems→fixes, success criteria). *(R8-2)*
3. **Acceptance tests** — generate from the project file with qikly's "criteria the builder never sees", trace every test to an AC ID. *(R8-3)*
4. **Kid-safe wall** — policy gate (allow/block/parent) + NeMo Guardrails topic filter + tutor-style safe wording. *(R8-5)*
5. **Memory and resume** — `BRAIN.md` + typed attempt/fix events; a fresh phone recovers from Git. *(R8-6)*
6. **Self-improving harness** — only after 1–5 pass: lesson store + RAMPART/acceptance/held-out gates + parent-visible adoption log. *(R8-4)*


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[0xK3vin/MegaMemory](https://github.com/0xK3vin/MegaMemory/commit/e0bb3c270d7fb4f6f280ae4685e0c538eb225d93) | last commit: 2026-05-03 | stable | MIT | Independent local prototype
[aden-hive/hive](https://github.com/aden-hive/hive/commit/7a96ac2b50f2d2c4a59c5ebed3ccb93ac88d6868) | last commit: 2026-12-10 | stable | Apache-2.0 | Independent local prototype
[ai-boost/awesome-harness-engineering](https://github.com/ai-boost/awesome-harness-engineering/commit/a4cac1225724c9eb49a00811d51bc70fea256b79) | last commit: 2026-12-15 | alpha | NOASSERTION | Independent local prototype
[Alefiya-Rajgarh/Child-Safe-AI-Content-Filter](https://github.com/Alefiya-Rajgarh/Child-Safe-AI-Content-Filter/commit/d958d0c163f223714360f31c0f62ce35202fb09c) | last commit: 2026-01-20 | alpha | none located | Independent local prototype
[arifdhamani/storyforge-qa](https://github.com/arifdhamani/storyforge-qa/commit/5ff0b6c34c757e42eab9b23702bf7de17c86e79e) | last commit: 2026-12-04 | alpha | MIT | Independent local prototype
[ashutoshsahoo/ai-tutor-bot](https://github.com/ashutoshsahoo/ai-tutor-bot/commit/ac808d8082647670deee8a1d7487b2b36492046c) | last commit: 2026-09-17 | alpha | MIT | Independent local prototype
[aurelio-labs/semantic-router](https://github.com/aurelio-labs/semantic-router/commit/ec0bc63c5e295babf3bed6b627098b25fb6ef0d5) | last commit: 2026-12-08 | stable | MIT | Independent local prototype
[confident-ai/deepeval](https://github.com/confident-ai/deepeval/commit/aefa74102d0f865919349aff45f8bc67bf97c98b) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse/commit/d08a33ca3d48bb7c07a227ae6e0c04e68a63525b) | last commit: 2026-12-05 | stable | MIT | Independent local prototype
[EverMind-AI/Raven](https://github.com/EverMind-AI/Raven/commit/0da27207a86b0f8ed3d3170ab2cdfcbdcfe78a45) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[famclaw/famclaw](https://github.com/famclaw/famclaw/commit/bad1dc89fe4e0193033243d221997f48369c0529) | last commit: 2026-12-15 | alpha | AGPL-3.0 | Independent local prototype
[gal-a/qikly](https://github.com/gal-a/qikly/commit/ef430aca6537f63354360dfc562d9b711b6fd865) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[gal064/muxflow](https://github.com/gal064/muxflow/commit/a49c79364a9bb25b458a9160d259232744082913) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[google-research/harness2](https://github.com/google-research/harness2/commit/6868817518876de8fd170c6a8354daca273b6191) | last commit: 2026-11-02 | alpha | Apache-2.0 | Independent local prototype
[GoroJR/agentic-qa-journey](https://github.com/GoroJR/agentic-qa-journey/commit/dd1974651b88deb78b4bcc3943ea55ff214b200e) | last commit: 2026-05-12 | alpha | none located | Independent local prototype
[greyhaven-ai/autocontext](https://github.com/greyhaven-ai/autocontext/commit/f8711194be3d1ba8a408f2fb3698bdd94934c128) | last commit: 2026-11-07 | alpha | Apache-2.0 | Independent local prototype
[guardrails-ai/guardrails](https://github.com/guardrails-ai/guardrails/commit/06d0ff2c5f9bcb493d976b76f885e37e41ce845d) | last commit: 2026-08-26 | stable | Apache-2.0 | Independent local prototype
[letta-ai/letta](https://github.com/letta-ai/letta/commit/8816d3a8516893bfdc0fa14bfb1235226012e295) | last commit: 2026-10-18 | stable | Apache-2.0 | Independent local prototype
[lobehub/awesome-rsi](https://github.com/lobehub/awesome-rsi/commit/ee542dfa8bc2dd3a0c3ec39edfca4ccf7f91fc3e) | last commit: 2026-12-15 | stable | CC0-1.0 | Independent local prototype
[MemTensor/MemOS](https://github.com/MemTensor/MemOS/commit/3a16e5fe3048a209f722806f4123fa2e533588fd) | last commit: 2026-11-09 | stable | Apache-2.0 | Independent local prototype
[microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit/commit/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[microsoft/FreeHand](https://github.com/microsoft/FreeHand/commit/5f69ac95d79d240df9461400c0311749f21e3982) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[microsoft/RAMPART](https://github.com/microsoft/RAMPART/commit/2ea869b9518817eb2fde46544cbaf6dad8c12544) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[microsoft/SkillOpt](https://github.com/microsoft/SkillOpt/commit/588fa9cdd4cdae4746518a45e32cf505ca7ffd51) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[mindmuxai/brain.md](https://github.com/mindmuxai/brain.md/commit/02e77c3bb5ca3a5e51130af03f43d4bc5723c6a6) | last commit: 2026-11-13 | alpha | Apache-2.0 | Independent local prototype
[NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails/commit/6817d5319ff8011c437faa33176ee99c7b962513) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[Prism-Shadow/penguin-harness](https://github.com/Prism-Shadow/penguin-harness/commit/74bdbd6c72207c8b3718d839d78738255644bf57) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/commit/fe106340735f72245690793f6125a087002f72d2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[protectai/llm-guard](https://github.com/protectai/llm-guard/commit/168c1034ffdb33837e7ae6fd6a16b80567c1be03) | last commit: 2026-07-08 | abandoned | MIT | Independent local prototype
[QoderAI/better-harness](https://github.com/QoderAI/better-harness/commit/c6240a808923630db9d6397ced789eab509f0f66) | last commit: 2026-11-11 | alpha | MIT | Independent local prototype
[riponcm/projectmem](https://github.com/riponcm/projectmem/commit/d0d6f29d26e580d39640ed6c82a88f61d99eb739) | last commit: 2026-11-28 | alpha | MIT | Independent local prototype
[RUCAIBox/awesome-agent-harness](https://github.com/RUCAIBox/awesome-agent-harness/commit/3d19a0ebd03fb7cabf202671181d71d71a8ae9bc) | last commit: 2026-05-25 | alpha | MIT | Independent local prototype
[SebassContreras/spectrace](https://github.com/SebassContreras/spectrace/commit/93d4e6972b30c26f07620e97104d014484c967d2) | last commit: 2026-11-04 | alpha | MIT | Independent local prototype
[SethGammon/Citadel](https://github.com/SethGammon/Citadel/commit/cd0274b3f8eebf0c35966138fa1dbab8ae8ff3b9) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[sethkarten/continual-harness](https://github.com/sethkarten/continual-harness/commit/3cf048511c1f488ad72a689dd4b7bb03d80204bf) | last commit: 2026-05-13 | stable | MIT | Independent local prototype
[Shubhankar-saket/Intent-classifier-sdk](https://github.com/Shubhankar-saket/Intent-classifier-sdk/commit/c6839656033bda7cfadc465490f1fc9b5073c6ae) | last commit: 2026-12-04 | alpha | Apache-2.0 | Independent local prototype
[Sorbh/interview-me](https://github.com/Sorbh/interview-me/commit/ad9e1a886396095989d05381519bc479df01db87) | last commit: 2026-07-25 | stable | MIT | Independent local prototype
[spec-kitty/spec-kitty](https://github.com/spec-kitty/spec-kitty/commit/d8a5abd6f016a95bcff8c2e25433e396c7841427) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[stanford-iris-lab/meta-harness](https://github.com/stanford-iris-lab/meta-harness/commit/430235011563837090d9c608f8ab4a72dc053de4) | last commit: 2026-11-29 | alpha | MIT | Independent local prototype
[sudokar/openspec-plus](https://github.com/sudokar/openspec-plus/commit/311dd818f2de99d38c1f0a144fc4946895d6aed4) | last commit: 2026-09-03 | stable | MIT | Independent local prototype
[SuperagenticAI/metaharness](https://github.com/SuperagenticAI/metaharness/commit/b8deaf6ba62cd2acac4b0a5b30f9f2d1c21ef71f) | last commit: 2026-09-02 | alpha | NOASSERTION | Independent local prototype
[ThomasBirkmaier/ReqSeq](https://github.com/ThomasBirkmaier/ReqSeq/commit/95454f3884cf54ce0b42c581001b532bdf01bcb7) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai/commit/6cb5b639a2ab216d9cd1d9cfb99e9bcb06410ace) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[vllm-project/semantic-router](https://github.com/vllm-project/semantic-router/commit/3eb53ac228a6288cd82fad3348b45152189aa015) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[volcengine/OpenViking](https://github.com/volcengine/OpenViking/commit/85bb4c0cd796a905156225f1028041ab93692027) | last commit: 2026-12-15 | alpha | AGPL-3.0 | Independent local prototype
[vostride/agent-qa](https://github.com/vostride/agent-qa/commit/3dfffb65f4183452c80bd1c0b93b07a795347731) | last commit: 2026-12-14 | alpha | NOASSERTION | Independent local prototype
[WecoAI/SpecBench](https://github.com/WecoAI/SpecBench/commit/08607352adc8abd78be2193dd9f725f1f032b8f0) | last commit: 2026-05-21 | alpha | Apache-2.0 | Independent local prototype
[zgcagi/Harness-RSI](https://github.com/zgcagi/Harness-RSI/commit/783ae9797721dbc32f19babf649005da5e03b612) | last commit: 2026-11-13 | alpha | CC-BY-4.0 | Independent local prototype

## Not picked, and why

- **AGPL / FSL / no-licence (idea only):** `famclaw/famclaw` (AGPL), `vostride/agent-qa` (FSL-1.1), `SuperagenticAI/metaharness` (FSL-1.1), `GoroJR/agentic-qa-journey` and `Alefiya-Rajgarh/Child-Safe-AI-Content-Filter` (no licence). Never paste their code into this public repository.
- **Archived:** `protectai/llm-guard` (MIT, archived; last push 2026-07-08) — reference only.
- **Paid or account-bound:** none were picked. Everything above is free-tier or self-hosted; the only real cost is compute and the model tokens the product already pays for.
- **Too heavy for a child-first path now:** `MemTensor/MemOS`, `letta-ai/letta`, `volcengine/OpenViking` (AGPL), `EverMind-AI/Raven`, `aden-hive/hive` — good systems, but larger than the six requirements need today. Revisit for the platform layer, not the kid panel.

---

*Every repo above came from a real GitHub API response on 2026-12-10. Repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Distinguish a chat from a build request

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
aurelio-labs/semantic-router | R8-1 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Shubhankar-saket/Intent-classifier-sdk | R8-1 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vllm-project/semantic-router | R8-1 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
promptfoo/promptfoo | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
confident-ai/deepeval | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
UKGovernmentBEIS/inspect_ai | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
microsoft/SkillOpt | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
microsoft/FreeHand | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
microsoft/agent-governance-toolkit | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
gal064/muxflow | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ai-boost/awesome-harness-engineering | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lobehub/awesome-rsi | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
RUCAIBox/awesome-agent-harness | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sethkarten/continual-harness | BEYOND | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zgcagi/Harness-RSI | REJECT | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
spec-kitty/spec-kitty | REJECT | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SuperagenticAI/metaharness | REJECT | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
volcengine/OpenViking | REJECT | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a missing requirement

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Sorbh/interview-me | R8-2 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sudokar/openspec-plus | R8-2 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ThomasBirkmaier/ReqSeq | R8-2 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SebassContreras/spectrace | R8-2 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Turn a story into a failing acceptance test

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
gal-a/qikly | R8-3 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
arifdhamani/storyforge-qa | R8-3 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
WecoAI/SpecBench | R8-3 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vostride/agent-qa | R8-3 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Detect a regression after a harness edit

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
google-research/harness2 | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
QoderAI/better-harness | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
greyhaven-ai/autocontext | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Prism-Shadow/penguin-harness | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
stanford-iris-lab/meta-harness | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
microsoft/RAMPART | R8-4 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Block an unsafe action while allowing harmless play

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA-NeMo/Guardrails | R8-5 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
guardrails-ai/guardrails | R8-5 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
famclaw/famclaw | R8-5 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CrazyDubya/kidverse | R8-5 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ashutoshsahoo/ai-tutor-bot | R8-5 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resume the right saved project

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
riponcm/projectmem | R8-6 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mindmuxai/brain.md | R8-6 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SethGammon/Citadel | R8-6 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
0xK3vin/MegaMemory | R8-6 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
