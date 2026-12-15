# SOLUTIONS R9 — tier capability profiles, trace distillation, stack-aware harnesses, Roblox/Luau tooling, and parental digests

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: how to give each project the harness its own dependencies need, across several bot tiers, train cheaper tiers on what the strong ones did, lift small-model success, auto-build the right build/test/lint harness, ship Roblox/Luau projects, and send a parent a digest with pictures.

This is **research batch R9**. The inputs and rules are `gh issue view 327` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo, one PR) and the Owner's note of 10 Dec: the system is not locked to one architecture; it should build each project's harness from what its dependencies need, across several bot tiers, and train a cheaper bot to run knowing its limitations, abilities and how to mitigate problems. A kid profile needs a 200M-token monthly budget, automatic merges and parent updates with pictures (e.g. Roblox projects).

**How this was checked.** Every repository named below was opened through the GitHub REST API on 2026-12-11 (`https://api.github.com/repos/<owner>/<repo>`, plus `/license` where GitHub reported `NOASSERTION`). `pushed_at`, stars and licence in the tables are that day's values, and each candidate's API URL is in `REPO_LEDGER_2026-12.csv`. **Nothing was installed, run, or paid for.** Descriptions are the repositories' own words; this batch did not re-fetch arXiv papers and makes no claim about them.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only**. No licence, or a source-available licence such as FSL, = **idea only**. CC0/CC-BY lists are reference only, not software. Repos first pushed before 2026 may be named as background only, never as a pick.

**One-line answer.** Route with **NVIDIA-NeMo/Switchyard** and measure with **LLMRouterBench** (capability cards from **agent-cards-spec**); turn traces into a small model with **microsoft/agent-lightning**, **Soup**/**Unsloth** and **microsoft/presidio** for redaction; lift small models with **effGen** and **mudler/cogito**; detect stacks with **go-enry**/**linguist** and pin harnesses with **mise** + **pre-commit** + **copier**; build Roblox projects with **Rojo / Selene / StyLua / Lune / luau-lsp**, **lutest** and **roblox-headless-renderer**; and build parental digests from **ActivityWatch**, **git-quick-stats**, **shot-scraper** and Roblox PNG previews.

## Summary table

| # | Need | Best pick | Honest decision |
|---|---|---|---|
| R9-1 | Measure capability per task kind, route to the cheapest tier that passes | `NVIDIA-NeMo/Switchyard` + `LLMRouterBench` + `agent-cards-spec` | **reuse code** (all permissive); card schema **copy idea** |
| R9-2 | Traces → training data → small local model, with redaction | `microsoft/agent-lightning` + `Soup`/`Unsloth` + `microsoft/presidio` | **reuse code** (all permissive) |
| R9-3 | Playbooks/prompt scaffolds that lift small-model success | `ctrl-gaurav/effGen` + `mudler/cogito` | **reuse code**; `4eyes` **copy idea** |
| R9-4 | Detect the stack and generate build/test/lint harness | `go-enry` + `jdx/mise` + `pre-commit` + `copier` | **reuse code** (compose four permissive tools; no turnkey repo) |
| R9-5 | Roblox/Luau toolchain: sync, lint, format, test, render | `rojo` + `selene` + `StyLua` + `Lune` + `lutest` + `roblox-headless-renderer` | **reuse code** (MPL-2.0 / MIT / Apache-2.0, all in the gate); `lutest` toolbox |
| R9-6 | Parental dashboard + digest with pictures | `ActivityWatch` + `git-quick-stats` + `shot-scraper` (+ Roblox renderer) | **reuse code**; dashboard shape from `kidverse` **copy idea** |

---

## R9-1 — Capability per task kind, and routing to the cheapest tier that passes

The product already leans on OmniRoute; the missing piece is evidence. A tier should be chosen because it has been **measured** to pass this kind of task at an acceptable cost, not because it is the default. This is three sub-parts: capability cards (what a tier can do, and where it fails), router benchmarks and datasets (how to measure), and a runtime router that enforces "cheapest passing tier, then escalate".

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Routes traffic across models and providers while preserving native OpenAI and Anthropic API compatibility; benchmarking plus cost/performance optimisation. | **meets** the runtime half — a router that can hold a per-task policy and fail over between tiers. | Server / Actions; thin client can run on laptop | Free/self-host | Large surface and API churn; not itself a measurement suite | **reuse code** |
| [ynulihao/LLMRouterBench](https://github.com/ynulihao/LLMRouterBench) | MIT (LICENSE; GitHub shows `NOASSERTION`) | 2026-11-02 | 147 | A large benchmark and unified framework for LLM routing (Findings@ACL'26), including the data and evaluation harness for comparing routers. | **meets** the measurement/dataset half — this is the "model-routing dataset" the issue asks for. | Python; laptop/server (GPU optional) | Free (compute) | Academic; heavy to run whole | **reuse code** |
| [MilkThink-Lab/RouterEval](https://github.com/MilkThink-Lab/RouterEval) | MIT | 2026-06-03 | 126 | A comprehensive benchmark for routing LLMs to explore model-level scaling. | **partial** — second benchmark for cross-checking, less a runtime. | Python; laptop/server | Free (compute) | Research code | **toolbox** |
| [StudioPlatforms/aistupidmeter-web](https://github.com/StudioPlatforms/aistupidmeter-web) | MIT | 2026-12-10 | 115 | Independent continuous LLM benchmarks across coding, reasoning and tool use, with drift detection and a benchmark-driven "Smart Router"; methodology public, test tasks private. | **meets** capability cards + drift watch. | Web app; server | Free/self-host | Test tasks are private, so it is a method not a drop-in dataset | **toolbox** |
| [mizcausevic-dev/agent-cards-spec](https://github.com/mizcausevic-dev/agent-cards-spec) | MIT | 2026-06-22 | 1 | A declarative JSON **Agent Card** disclosing an agent's capability surface, refusal behaviour, evaluations and deployment posture — "like model cards, but for agents". | **meets** the capability-card shape exactly. | Any (JSON spec) | Free | Spec draft; nearly no stars | **copy idea** |
| [sprigly/local-model-capability-postcard](https://github.com/sprigly/local-model-capability-postcard) | MIT | 2026-10-11 | 0 | Runs repeatable checks against local LLMs and exports an **offline capability card**. | **meets** — the local-tier half of the card, usable on the laptop/phone. | Python + local models | Free | 0★, very young | **toolbox** |
| [impactaky/capability-router](https://github.com/impactaky/capability-router) | MIT | 2026-10-19 | 0 | Routes a task to a model config by required capability levels, benchmark scores and service usage. | **partial** — the exact policy shape, tiny implementation. | Python | Free | 0★ | **copy idea** |
| [deeflect/smart-spawn](https://github.com/deeflect/smart-spawn) | MIT | 2026-03-18 | 3 | Picks the right LLM per task from benchmarks, cost and capability. | **partial** — same idea, unproven. | Node | Free | 3★ | **toolbox** (pilot) |

**Recommendation.** Make a **capability card per tier** using the `agent-cards-spec` fields (task kinds, pass rates, refusal behaviour, cost, limits, known failure modes), fill it from **LLMRouterBench** plus our own canaries, and enforce the choice with **Switchyard** (or OmniRoute's own policy if it already covers this). The card is what lets a cheap bot "know its limitations and how to mitigate them": it reads its card before a task and escalates on the task kinds it fails. Use `aistupidmeter-web`'s drift-watch idea so a tier that silently gets worse is caught, and `local-model-capability-postcard` to keep the local tier honest. Keep `RouterEval` and `smart-spawn` as cross-checks, not dependencies.

---

## R9-2 — Turning agent traces into training data and distilling into a small local model

The Owner wants the cheap tier trained on what the strong tier did, on a home PC / laptop, at the Qwen3.5-4B/9B class, with customer data removed first. Four stages: capture traces → clean and redact → QLoRA/LoRA → evaluate the distilled model against its capability card.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [microsoft/agent-lightning](https://github.com/microsoft/agent-lightning) | MIT | 2026-12-09 | 19,074 | "The absolute trainer to light up AI agents": turns agent runs/traces into training signal without rewriting the agent. | **meets** the trace→training half. | Python; GPU for training, CPU to collect | Free (compute) | Fast-moving Microsoft research | **reuse code** |
| [MakazhanAlpamys/Soup](https://github.com/MakazhanAlpamys/Soup) | Apache-2.0 | 2026-12-05 | 11,174 | Fine-tune from one YAML; **layer streaming trains an 8B model on a 4 GB laptop GPU**. | **meets** — the laptop/QLoRA stage, including 8B class. | Laptop (4 GB+ GPU) / server | Free (compute) | Young; one-config tooling | **reuse code** |
| [unslothai/unsloth](https://github.com/unslothai/unsloth) | Apache-2.0 | 2026-12-11 | 83,227 | Local UI to run and train LLMs/diffusion models; GGUF, MLX, Qwen4 and other 2026 families. | **meets** — the workhorse for QLoRA on modest GPUs, and local inference after. | Laptop (NVIDIA/MLX) / server | Free | Quant/format churn | **reuse code** |
| [axolotl-ai-cloud/axolotl](https://github.com/axolotl-ai-cloud/axolotl) | Apache-2.0 | 2026-12-10 | 12,788 | Config-driven post-training framework for many model families. | **partial** — more flexible than Soup, heavier to learn. | Linux/GPU; WSL on laptop | Free (compute) | Needs a GPU; config verbosity | **toolbox** |
| [hiyouga/LlamaFactory](https://github.com/hiyouga/LlamaFactory) | Apache-2.0 | 2026-12-08 | 76,491 | Unified efficient fine-tuning of 100+ LLMs and VLMs. | **partial** — broad coverage, bigger than the laptop path. | Linux/GPU | Free (compute) | Heavy; not phone | **toolbox** |
| [YoungZ365/SOD](https://github.com/YoungZ365/SOD) | Apache-2.0 | 2026-05-22 | 160 | Step-wise on-policy **distillation for small language model agents**. | **meets** the distillation method (teacher → small agent), not the plumbing. | GPU; laptop for small models | Free (compute) | Research code | **reuse code** (method) |
| [haard18/tracekit](https://github.com/haard18/tracekit) | Apache-2.0 (LICENSE) | 2026-07-19 | 2 | "Your coding agent left training data on your laptop. Turn it into a small model that runs free, offline." | **meets** the exact coding-agent-trace use case end to end. | Laptop, local only | Free | 2★, unproven | **toolbox** (study) |
| [data-privacy-stack/presidio](https://github.com/data-privacy-stack/presidio) | MIT | 2026-12-07 | 12,271 | Detect, redact, mask and anonymise sensitive data (PII) across text, images and structured data, with custom pipelines. | **meets** the redaction gate before any trace becomes training data. | Python; laptop/server | Free | Recall tuning needed; not a legal anonymiser | **reuse code** |

**Recommendation.** Collect traces with **agent-lightning** (or our own event log), run every record through **presidio** with a project-specific allow/deny list before it can become a dataset, then train with **Soup** or **Unsloth** on the laptop (QLoRA, 4B/9B), and use **SOD**'s step-wise distillation idea to keep the small model's tool-use steps aligned with the teacher. Never train on a trace that failed redaction. Evaluate the student against its R9-1 capability card, and only promote it to a tier when it passes the same tasks at the target cost. Keep **axolotl** / **LlamaFactory** for when a bigger GPU is available; **tracekit** is worth reading as the smallest end-to-end example.

---

## R9-3 — Playbooks and prompt scaffolds that lift small-model success

A 4B model will not match a frontier model on a one-shot prompt. The wins come from the harness: decompose the task, use tools deliberately, check the result, and stop. The good 2026 projects either ship that harness or state it as a runtime policy.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [ctrl-gaurav/effGen](https://github.com/ctrl-gaurav/effGen) | Apache-2.0 | 2026-10-01 | 213 | ICML 2026 work on **enabling small language models as capable autonomous agents** — the scaffold, not a bigger model. | **meets** — the core "small model + structured harness" playbook. | Python; laptop/server | Free | Research framing; needs porting | **reuse code** |
| [mudler/cogito](https://github.com/mudler/cogito) | Apache-2.0 | 2026-12-03 | 72 | Go library for co-operative agentic software/LLM workflows, focused on **improving results for small open models** and scaling to any LLM. | **meets** — a runnable runtime for the patterns (decompose, delegate, verify). | Go; laptop/phone server | Free | Go toolchain; young | **reuse code** |
| [daseinlabs/parsec](https://github.com/daseinlabs/parsec) | MIT | 2026-10-06 | 145 | Agent **runtime optimisation with small language models** — choosing when a small model is enough. | **partial** — runtime side of the same bet. | Python | Free | Early | **toolbox** |
| [YoungZ365/SOD](https://github.com/YoungZ365/SOD) | Apache-2.0 | 2026-05-22 | 160 | Step-wise on-policy distillation for SLM agents (also R9-2). | **partial** — the training-side way to bake the scaffold in. | GPU | Free (compute) | Research code | **reuse code** (method) |
| [akashmukherjee333/4eyes](https://github.com/akashmukherjee333/4eyes) | MIT | 2026-06-29 | 0 | 11-pass prompt pipeline: restatement, decomposition, prior-art search, constraint relaxation, pre-mortem, convergence, **self-check**, evidence verification, BLUF. | **meets** the prompt-scaffold shape across several checks in one playbook. | Any agent runtime | Free | 0★; over-long for a child | **copy idea** |

**Recommendation.** Adopt **effGen**'s "small model + explicit scaffold" stance and **cogito** as the runtime for the patterns that matter: **decompose → one tool at a time → self-check against the acceptance criteria → stop**. Take **4eyes**'s self-check and pre-mortem passes as the prompt template for the cheap tier, trimmed to two or three passes for a child. Use **SOD** only when distilling the scaffold into the model; otherwise keep the scaffold outside the model so a tier swap does not lose it. Measure every scaffold change against the R9-1 card so a "clever" prompt cannot silently make the cheap tier worse.

---

## R9-4 — Auto-detect the project's stack and generate its build/test/lint harness

There is no single maintained MIT repo that does "point at a repo → emit the right build/test/lint harness". The honest answer is to **compose** four small, well-maintained pieces: detect the languages, pin the toolchain, install the lint hooks, and scaffold the files. This also matches the Owner's rule that the harness should come from what the dependencies actually need, not one fixed template.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [github-linguist/linguist](https://github.com/github-linguist/linguist) | MIT | 2026-12-09 | 13,843 | GitHub's own language detection ("Language Savant"), with heuristics for vendored/generated files. | **meets** the detection half with the best-known dataset. | Ruby (CLI) or via GitHub API | Free | Ruby dependency if run locally | **reuse code** (reference) |
| [go-enry/go-enry](https://github.com/go-enry/go-enry) | Apache-2.0 | 2026-11-10 | 635 | A faster file programming-language detector, callable as a library. | **meets** — embed detection in our harness generator without a Ruby runtime. | Go; any OS | Free | Fewer edge-case heuristics than linguist | **reuse code** |
| [jdx/mise](https://github.com/jdx/mise) | MIT | 2026-12-11 | 36,947 | Dev tools, env vars and a task runner; one config pins per-project tool versions and defines build/test/lint tasks. | **meets** the "pin and run the harness" half across many stacks. | Linux/macOS (Termux possible) | Free | Not Windows-native (WSL) | **reuse code** |
| [pre-commit/pre-commit](https://github.com/pre-commit/pre-commit) | MIT | 2026-11-09 | 15,736 | Multi-language framework for managing and running pre-commit (lint/format) hooks. | **meets** the lint half with a huge ecosystem of hooks. | Python; any OS | Free | Hook versions need pinning | **reuse code** |
| [copier-org/copier](https://github.com/copier-org/copier) | MIT | 2026-11-28 | 3,781 | Renders project templates, with updates for already-generated projects. | **meets** the "generate the files" half — one template per stack, updated later. | Python; any OS | Free | Templates are ours to write | **reuse code** |
| [jetify-com/devbox](https://github.com/jetify-com/devbox) | Apache-2.0 | 2026-12-10 | 12,515 | Instant, predictable development environments per project. | **partial** — an alternative pinning layer to mise. | Linux/macOS | Free | Nix-based; heavier | **toolbox** |
| [cashapp/hermit](https://github.com/cashapp/hermit) | Apache-2.0 | 2026-12-10 | 955 | Isolated, self-bootstrapping tool sets per project. | **partial** — another pinning layer, good isolation. | Linux/macOS | Free | Smaller ecosystem | **toolbox** |
| [asdf-vm/asdf](https://github.com/asdf-vm/asdf) | MIT | 2026-12-02 | 25,637 | Extendable version manager across many languages. | **partial** — the older, familiar option; mise is a superset. | Linux/macOS | Free | Slower resolution than mise | **toolbox** |

**Recommendation.** Build a thin `stack → harness` map: detect languages with **go-enry** (fall back to **linguist** via the GitHub API), then emit a per-stack `mise.toml` (tool versions + `build` / `test` / `lint` tasks), a **pre-commit** config (formatters/linters), and CI steps from a **copier** template. The map is a plain file we can grow project by project: Rust → cargo/rustfmt/clippy, Python → uv/ruff/pytest, Node → pnpm/eslint/vitest, Luau → the R9-5 toolchain, etc. Keep **devbox**/**hermit**/**asdf** as alternatives if pinning needs to be hermetic or offline. This is the piece that lets each project get its own harness instead of one architecture imposed on all.

---

## R9-5 — Roblox/Luau open toolchain: sync, lint, format, test, render

The Roblox path is the most mature of the six, because the community toolchain is genuinely good. Licences are mixed MPL-2.0 / MIT / Apache-2.0, all inside the reuse gate. **Background only** (pre-2026, so not picks): `rojo-rbx/run-in-roblox` (MIT, last push 2024-03) and `Roblox/testez` (Apache-2.0, last push 2024-03).

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [rojo-rbx/rojo](https://github.com/rojo-rbx/rojo) | MPL-2.0 | 2026-12-09 | 1,954 | Project sync between the filesystem and Roblox Studio (the standard build step). | **meets** project sync. | Linux/macOS/Windows; CLI | Free | MPL file-level copyleft (fine for reuse) | **reuse code** |
| [Kampfkarren/selene](https://github.com/Kampfkarren/selene) | MPL-2.0 | 2026-11-30 | 860 | Blazing-fast modern Lua/Luau linter in Rust, with Roblox-aware configs. | **meets** lint. | Native binary; CI | Free | MPL | **reuse code** |
| [JohnnyMorganz/StyLua](https://github.com/JohnnyMorganz/StyLua) | MPL-2.0 | 2026-12-07 | 2,372 | Lua/Luau code formatter. | **meets** format. | Native binary; CI | Free | MPL | **reuse code** |
| [lune-org/lune](https://github.com/lune-org/lune) | MPL-2.0 | 2026-11-30 | 1,015 | Standalone Luau runtime (run scripts and tests outside Studio). | **meets** the runtime/test host. | Windows/macOS/Linux; CI | Free | MPL; not the Roblox engine | **reuse code** |
| [JohnnyMorganz/luau-lsp](https://github.com/JohnnyMorganz/luau-lsp) | MIT | 2026-12-08 | 585 | Language Server for Luau, with Roblox API/docs support. | **meets** editor/agent diagnostics. | Any (LSP) | Free | Needs type data refresh | **reuse code** |
| [luau-lang/luau](https://github.com/luau-lang/luau) | MIT | 2026-12-04 | 6,221 | The upstream Luau language and analyzer. | **meets** the analyzer/typechecker. | Native binary; CI | Free | None material | **reuse code** |
| [pesde-pkg/pesde](https://github.com/pesde-pkg/pesde) | MIT | 2026-11-28 | 138 | Package manager for Luau across Roblox and Lune. | **meets** dependency install. | CLI | Free | Young ecosystem | **toolbox** |
| [rojo-rbx/rokit](https://github.com/rojo-rbx/rokit) | MIT | 2026-09-27 | 544 | Next-generation toolchain manager for Roblox projects (pins Rojo/Lune/etc.). | **meets** tool pinning for the Roblox stack. | CLI | Free | Young | **reuse code** |
| [roblox-ts/roblox-ts](https://github.com/roblox-ts/roblox-ts) | MIT | 2026-12-11 | 1,355 | TypeScript-to-Luau compiler for Roblox. | **partial** — only if a project is TS-first. | Node; CI | Free | Toolchain complexity | **toolbox** |
| [lutest-dev/lutest](https://github.com/lutest-dev/lutest) | MIT | 2026-08-28 | 8 | A modern test runner for Luau. | **meets** test runner. | CLI / CI | Free | 8★, young | **toolbox** |
| [PRMS-magnet/luau-run](https://github.com/PRMS-magnet/luau-run) | MIT | 2026-10-26 | 0 | Luau and Roblox test runner. | **partial** — alternative to lutest. | CLI / CI | Free | 0★ | **toolbox** |
| [TabooHarmony/roblox-headless-renderer](https://github.com/TabooHarmony/roblox-headless-renderer) | Apache-2.0 | 2026-09-29 | 12 | Previews `.rbxm`/`.rbxmx`/`.rbxl`/Rojo projects **without Studio**: returns a **PNG** and JSON (layout, clickable areas, broken UI), on Windows/macOS/Linux and CI, no display/GPU. | **meets** headless rendering + screenshots — exactly the "picture" a parent digest needs. | Python 3.12+; laptop/CI | Free | 12★, new | **reuse code** |

**Recommendation.** Use the standard stack: **Rojo** (sync), **Selene** (lint), **StyLua** (format), **luau-lsp** + **luau-lang/luau** (diagnostics/typecheck), **Lune** (run), **lutest** (tests) and **rokit** (pin them). Add **roblox-headless-renderer** for CI previews and for the parent digest PNG. Adopt **pesde** if dependency install becomes painful, and **roblox-ts** only for TS-first projects. Do **not** pick the SEO-spam look-alikes (`luau-place-splicer`, `luau-harness-forge`, `Roblox-DOM-Forge`, `rbx-api-ref`, `deploy-history-oracle`): no licence, identical star counts and descriptions that read like keyword spam. `ZeroScript-Free` (GPL-3.0) and `Roqer` (AGPL-3.0) are **idea only**.

---

## R9-6 — Parental dashboards and digests for kids' coding (activity summaries, screenshots)

A parent update is not a new AI feature; it is a **report over data we already have**: what the child's project changed (git), how long they worked (activity), and a picture of the result (web/Roblox preview). The 200M-token monthly budget is a policy limit on the kid profile, not a repo — record it in the profile and stop the tier when the meter is hit. Automatic merges are not a new tool either: the kid profile stays on the existing auto-merge path (CI passes, an independent second-bot `REVIEW VERDICT: PASS` from a different lane, no control file touched), with a parent-visible log and one-tap undo; nothing in this batch relaxes that path.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [ActivityWatch/activitywatch](https://github.com/ActivityWatch/activitywatch) | MPL-2.0 | 2026-12-10 | 20,014 | Free, open-source automated, cross-platform, **privacy-focused time tracker**; local storage, extensible watchers, reports. | **meets** the "how long / what was worked on" summary. | Windows/macOS/Linux; local | Free, offline | Needs watchers per host; not a git summariser | **reuse code** |
| [ActivityWatch/aw-server](https://github.com/ActivityWatch/aw-server) | MPL-2.0 | 2026-12-10 | 131 | The storage server for ActivityWatch data. | **partial** — the data layer if we embed it. | Server/laptop | Free | Component, not end product | **toolbox** |
| [simonw/shot-scraper](https://github.com/simonw/shot-scraper) | Apache-2.0 | 2026-12-07 | 2,621 | CLI for screenshots (and video/scraping) of web pages via headless browsers, scriptable from YAML/Python. | **meets** the "pictures" half for any web project. | Laptop/CI | Free | Web only; Roblox uses R9-5 renderer | **reuse code** |
| [git-quick-stats/git-quick-stats](https://github.com/git-quick-stats/git-quick-stats) | MIT | 2026-04-18 | 7,015 | Simple, efficient access to git statistics (commits, authors, activity over time). | **meets** the "what changed this week" summary. | CLI; any OS | Free | Text output; wrap it in our digest template | **reuse code** |
| [KuiYL/ParentControlApp](https://github.com/KuiYL/ParentControlApp) | MIT | 2026-06-28 | 3 | Android parental-control app: screen time, limits, app/web blocking, and **view screenshots**. | **partial** — Android screenshot/monitoring reference, not coding-specific. | Android | Free | 3★; Supabase backend | **copy idea** |
| [CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse) | MIT | 2026-12-05 | 0 | Kid-safe platform blueprint with edge filtering and a **parental dashboard**. | **partial** — dashboard shape only (already noted in R8-5). | Web/mobile | Free | 0★; unproven | **copy idea** |
| [knotinline/Milo](https://github.com/knotinline/Milo) | **none** | 2026-08-20 | 1 | Parent-controlled AI learning buddy with a PIN-protected Parent Dashboard for live monitoring. | **partial** — the interaction shape. | Mobile/web | Free | **No licence → idea only** | **reject code**, copy idea |

**Recommendation.** Build the digest as a plain report assembled from four sources: **git-quick-stats** (commits, files, days active this week), **ActivityWatch** (time on task, local only), **shot-scraper** for a web project's screenshot, and **roblox-headless-renderer** for a Roblox place's PNG. Send it on a schedule (weekly, or on milestone) with the project name, one line of progress, the picture, and token budget used against 200M. Keep all raw activity local; send only the digest. Take the dashboard layout and "parent sees a picture, not a log" rule from **kidverse**; do not copy **Milo** (no licence). Pixel budget: because the renderer runs headless with no GPU, the picture step is cheap on the laptop or in CI.

---

## Beyond what was asked

These are not one of the six requirements, but they make the answer cheaper or safer. All were checked through the API on 2026-12-11.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [TabooHarmony/roblox-brain](https://github.com/TabooHarmony/roblox-brain) | MIT | 2026-12-02 | 265 | "The Roblox Studio knowledge your coding agent is missing" — a skill library for agents building Roblox games. | **toolbox** (reference) |
| [EL4CTEO/roblox-skills](https://github.com/EL4CTEO/roblox-skills) | MIT | 2026-12-01 | 222 | 23 agent skills to keep AI-written Roblox code current, secure and correct. | **toolbox** (reference) |
| [reliasdomi/roblox-agent-skills](https://github.com/reliasdomi/roblox-agent-skills) | MIT | 2026-10-13 | 2 | Twelve Roblox agent skills with headless tests, idempotent receipts, Studio MCP and guarded publishing. | **toolbox** (ideas) |
| [astra-void/lattice-ui](https://github.com/astra-void/lattice-ui) | MIT | 2026-11-11 | 3 | Headless-first UI toolkit for Roblox (roblox-ts + React). | **toolbox** |
| [MaximumADHD/Roblox-File-Format](https://github.com/MaximumADHD/Roblox-File-Format) | MIT | 2026-12-11 | 157 | C# library to read/write Roblox `.rbxl`/`.rbxm` serialized DOM — useful for building previews and diffing places. | **toolbox** |
| [MilkThink-Lab/RouterEval](https://github.com/MilkThink-Lab/RouterEval) | MIT | 2026-06-03 | 126 | Second router benchmark, so the R9-1 card is not graded by one suite. | **toolbox** |
| [sprigly/local-model-capability-postcard](https://github.com/sprigly/local-model-capability-postcard) | MIT | 2026-10-11 | 0 | Offline capability card for the local tier — keeps the cheap tier's card honest. | **toolbox** |
| [SyphoDev-yt/roblox-ai-skills](https://github.com/SyphoDev-yt/roblox-ai-skills) | NOASSERTION | 2026-12-10 | 316 | Large Roblox skill pack across Luau, UI, maps, models, VFX and analytics. | **reference only** (licence unclear) |

## What we would do first (build order)

1. **Capability cards + routing policy** — one card per tier, filled by `LLMRouterBench`/canaries, enforced by Switchyard/OmniRoute. *(R9-1)*
2. **Redaction gate** — presidio on every trace before it becomes data; fail closed. *(R9-2)*
3. **Trace → QLoRA on the laptop** — agent-lightning + Soup/Unsloth, 4B/9B, evaluated against the cards. *(R9-2)*
4. **Small-model scaffold** — effGen/cogito patterns (decompose, tool, self-check, stop) kept outside the weights. *(R9-3)*
5. **Stack → harness map** — go-enry detection + mise + pre-commit + copier templates, one entry per stack. *(R9-4)*
6. **Roblox stack** — Rojo/Selene/StyLua/Lune/luau-lsp/lutest + headless renderer; wire the PNG into CI. *(R9-5)*
7. **Parental digest** — git-quick-stats + ActivityWatch + screenshots, 200M budget line, weekly send. *(R9-6)*


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[ActivityWatch/activitywatch](https://github.com/ActivityWatch/activitywatch/commit/ce83fc2b682d3532cb668fb8e37adc2fbed3bda0) | last commit: 2026-12-15 | stable | MPL-2.0 | Independent local prototype
[ActivityWatch/aw-server](https://github.com/ActivityWatch/aw-server/commit/06c86814eaa0873da7c0305c883eaa81a84d21ce) | last commit: 2026-12-15 | stable | MPL-2.0 | Independent local prototype
[adambie/screenguard](https://github.com/adambie/screenguard/commit/f211099737f0023b99e6d51474b8bed580536e08) | last commit: 2026-12-14 | alpha | AGPL-3.0 | Independent local prototype
[akashmukherjee333/4eyes](https://github.com/akashmukherjee333/4eyes/commit/9daaf09b4f53195cc001910396a9a7fe965f9bf3) | last commit: 2026-06-29 | alpha | MIT | Independent local prototype
[anhquan220708/rbx-api-ref](https://github.com/anhquan220708/rbx-api-ref/commit/b6ef84ee5998000e5744e0e3b16785e8ecfb2df7) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[asdf-vm/asdf](https://github.com/asdf-vm/asdf/commit/ab17b93dffe53d675500cb6480a18c384c527a7b) | last commit: 2026-12-02 | stable | MIT | Independent local prototype
[astra-void/lattice-ui](https://github.com/astra-void/lattice-ui/commit/46f246fde665dd185b22c4f4d784479a8b684783) | last commit: 2026-11-11 | alpha | MIT | Independent local prototype
[axolotl-ai-cloud/axolotl](https://github.com/axolotl-ai-cloud/axolotl/commit/17f98e2e8eecf075d4e52f20b52d835e858e1aa3) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[cashapp/hermit](https://github.com/cashapp/hermit/commit/cabbdf17676b872b2b76827b7d80de433169821d) | last commit: 2026-12-10 | stable | Apache-2.0 | Independent local prototype
[copier-org/copier](https://github.com/copier-org/copier/commit/14fc09054de1436ea110514acc4ea439c9b95ecd) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse/commit/d08a33ca3d48bb7c07a227ae6e0c04e68a63525b) | last commit: 2026-12-05 | stable | MIT | Independent local prototype
[ctrl-gaurav/effGen](https://github.com/ctrl-gaurav/effGen/commit/37de05a6b4ed01c90ee38b9c254a162927ca2ac2) | last commit: 2026-10-01 | stable | Apache-2.0 | Independent local prototype
[daseinlabs/parsec](https://github.com/daseinlabs/parsec/commit/e97063caac17067e1da876f80d8ee15c41060b18) | last commit: 2026-10-01 | alpha | MIT | Independent local prototype
[data-privacy-stack/presidio](https://github.com/data-privacy-stack/presidio/commit/49e7011093502c7143942f73d26763386b90dbd3) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[decorhoopswallart-tech/luau-place-splicer](https://github.com/decorhoopswallart-tech/luau-place-splicer/commit/80e8aafe95239e087b6e25b60406a8cf61f5a47e) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[deeflect/smart-spawn](https://github.com/deeflect/smart-spawn/commit/83e0141a16890e052e6a2adee29311a32da5ae82) | last commit: 2026-03-18 | alpha | MIT | Independent local prototype
[EL4CTEO/roblox-skills](https://github.com/EL4CTEO/roblox-skills/commit/726361be30971bc58076b9fc0d3b71b089c1e54c) | last commit: 2026-12-01 | stable | MIT | Independent local prototype
[git-quick-stats/git-quick-stats](https://github.com/git-quick-stats/git-quick-stats/commit/0f9481a507120ca2ef58c0559f78a007db2291a2) | last commit: 2026-04-18 | stable | MIT | Independent local prototype
[github-linguist/linguist](https://github.com/github-linguist/linguist/commit/ebda35ed17a8c60935e25f0a9845507b1417e479) | last commit: 2026-12-09 | stable | MIT | Independent local prototype
[go-enry/go-enry](https://github.com/go-enry/go-enry/commit/0e596021ca5224343eefb2ef1cd0822a794f0b9b) | last commit: 2026-11-08 | stable | Apache-2.0 | Independent local prototype
[haard18/tracekit](https://github.com/haard18/tracekit/commit/481685d5446555e16fa11c056ea12c4edcb378d4) | last commit: 2026-07-19 | alpha | NOASSERTION | Independent local prototype
[hiyouga/LlamaFactory](https://github.com/hiyouga/LlamaFactory/commit/6f0ec85c4aca070985c00aaf9f4984f6d84bc759) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[ilyasyassir/luau-harness-forge](https://github.com/ilyasyassir/luau-harness-forge/commit/32c11a8a01104ac4f99e318fcacbabb6713aae33) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[impactaky/capability-router](https://github.com/impactaky/capability-router/commit/abd13719a28d6c5e7051105d9bbb6495cfedb8ef) | last commit: 2026-10-19 | alpha | MIT | Independent local prototype
[jdx/mise](https://github.com/jdx/mise/commit/74421ccc430fed8714a41852b3e6808b30a38080) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[jetify-com/devbox](https://github.com/jetify-com/devbox/commit/d95a7620d4cad5b843e77082a2c45ffda380c1b7) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[JohnnyMorganz/luau-lsp](https://github.com/JohnnyMorganz/luau-lsp/commit/a45442ae19fadbd1e64dd2de6ab1d3cdfbecf9df) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[JohnnyMorganz/StyLua](https://github.com/JohnnyMorganz/StyLua/commit/5b8e3eb3b415b312bab9d185a05b7deffc859c9f) | last commit: 2026-12-13 | stable | MPL-2.0 | Independent local prototype
[Kampfkarren/selene](https://github.com/Kampfkarren/selene/commit/37118d0bc7abc21d4842f41bbaa436aa34171907) | last commit: 2026-11-30 | stable | MPL-2.0 | Independent local prototype
[knotinline/Milo](https://github.com/knotinline/Milo/commit/40a58273fd7a75a522a616155e9823f6c8a74200) | last commit: 2026-08-20 | alpha | none located | Independent local prototype
[KuiYL/ParentControlApp](https://github.com/KuiYL/ParentControlApp/commit/9f2c90aa06e0681b318b755fb8e7034b593e270b) | last commit: 2026-06-28 | stable | MIT | Independent local prototype
[lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM/commit/0b64fdafe049e596a3f5657c219329f24af24198) | last commit: 2024-08-10 | alpha | Apache-2.0 | Independent local prototype
[luau-lang/luau](https://github.com/luau-lang/luau/commit/d87dca357ec377579c12e68651356f7d08fbedfb) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[lune-org/lune](https://github.com/lune-org/lune/commit/1608bcd453faa49090f3fc41a7b0b4121f5fc948) | last commit: 2026-11-30 | stable | MPL-2.0 | Independent local prototype
[lutest-dev/lutest](https://github.com/lutest-dev/lutest/commit/5e575c5597bd62538fa2238fc70b624c4700e9fb) | last commit: 2026-08-28 | abandoned | MIT | Independent local prototype
[MakazhanAlpamys/Soup](https://github.com/MakazhanAlpamys/Soup/commit/2705fe9fe936f18e70c959cd613a2a86da012556) | last commit: 2026-12-05 | alpha | Apache-2.0 | Independent local prototype
[MaximumADHD/Roblox-File-Format](https://github.com/MaximumADHD/Roblox-File-Format/commit/8634c2864cde9436a68d08ee7b186d1aa73154d1) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[microsoft/agent-lightning](https://github.com/microsoft/agent-lightning/commit/6a48944cbf0cc9a466f067d703b525ad66e262cd) | last commit: 2026-12-09 | stable | MIT | Independent local prototype
[MilkThink-Lab/RouterEval](https://github.com/MilkThink-Lab/RouterEval/commit/bf94b49cc9f8b37181715a7309e1b70ff5308942) | last commit: 2026-06-03 | stable | MIT | Independent local prototype
[mizcausevic-dev/agent-cards-spec](https://github.com/mizcausevic-dev/agent-cards-spec/commit/a7a1354301e7f95abbdb3fbb3bb35591a762433a) | last commit: 2026-06-11 | alpha | MIT | Independent local prototype
[mudler/cogito](https://github.com/mudler/cogito/commit/0abd53bf6c4deef0695d89f408dbe4cdc505cc2a) | last commit: 2026-12-03 | stable | Apache-2.0 | Independent local prototype
[NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard/commit/d8e4f54385c205a47426a0a40e72fd3c7f30007f) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[pesde-pkg/pesde](https://github.com/pesde-pkg/pesde/commit/1141567ecb758a6278ff8efab031a335b0c37653) | last commit: 2026-11-24 | stable | MIT | Independent local prototype
[pre-commit/pre-commit](https://github.com/pre-commit/pre-commit/commit/60fc0f46df50e81255d3db66477bcea4222f5155) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[PRMS-magnet/luau-run](https://github.com/PRMS-magnet/luau-run/commit/9e23ba528842198b3d884fefc81f01d97cdaa538) | last commit: 2026-10-26 | alpha | MIT | Independent local prototype
[reliasdomi/roblox-agent-skills](https://github.com/reliasdomi/roblox-agent-skills/commit/72e69e89dccd381bc379b7f81314dff081b6c5e0) | last commit: 2026-10-13 | alpha | MIT | Independent local prototype
[roblox-ts/roblox-ts](https://github.com/roblox-ts/roblox-ts/commit/ecd27d0c3f4de4f7abfc9fe286bd50bd296b0ecf) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[Roblox/testez](https://github.com/Roblox/testez/commit/26a5247631279154c74425b94583c189b8447d0f) | last commit: 2023-01-30 | abandoned | Apache-2.0 | Independent local prototype
[rojo-rbx/rojo](https://github.com/rojo-rbx/rojo/commit/1b7c43dabd1507e5276166e4daba1a59b1bca978) | last commit: 2026-12-09 | stable | MPL-2.0 | Independent local prototype
[rojo-rbx/rokit](https://github.com/rojo-rbx/rokit/commit/c8f279983046739d3a80a2d5fe976da08d26add7) | last commit: 2026-09-27 | stable | MIT | Independent local prototype
[rojo-rbx/run-in-roblox](https://github.com/rojo-rbx/run-in-roblox/commit/40fb70c0f76d0e47aa497d32669c30732d40f551) | last commit: 2020-07-20 | alpha | MIT | Independent local prototype
[S4US/Roqer](https://github.com/S4US/Roqer/commit/6981b70446df4df56a8a3d989d0c9048e2f9208e) | last commit: 2026-11-29 | alpha | AGPL-3.0 | Independent local prototype
[saidlourou15-prog/Roblox-DOM-Forge](https://github.com/saidlourou15-prog/Roblox-DOM-Forge/commit/4087a14f4044afb4ed90e11e2bf3c682d21a3738) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[sebattfg/ZeroScript-Free](https://github.com/sebattfg/ZeroScript-Free/commit/32dd8463580ac49fba5434bcc6fb2207aa14a45c) | last commit: 2026-09-10 | stable | GPL-3.0 | Independent local prototype
[simonw/shot-scraper](https://github.com/simonw/shot-scraper/commit/f14311db6b2176f859205b4ff0adbf59f07bbc9f) | last commit: 2026-12-07 | stable | Apache-2.0 | Independent local prototype
[sprigly/local-model-capability-postcard](https://github.com/sprigly/local-model-capability-postcard/commit/cb8de01b3fc9ba9b2b2d0eee75d6f3fbdb3af01a) | last commit: 2026-10-11 | alpha | MIT | Independent local prototype
[SSSeelan/deploy-history-oracle](https://github.com/SSSeelan/deploy-history-oracle/commit/a36c938af161d215e1ac9516cf8ec16470da62fc) | last commit: 2026-12-15 | alpha | none located | Independent local prototype
[StudioPlatforms/aistupidmeter-web](https://github.com/StudioPlatforms/aistupidmeter-web/commit/037ec2099c65f2703af068f2cd47fbb8138916d5) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[SyphoDev-yt/roblox-ai-skills](https://github.com/SyphoDev-yt/roblox-ai-skills/commit/cf6891a952c9dff7c6d102fc4fcedac8947bb90c) | last commit: 2026-12-10 | stable | NOASSERTION | Independent local prototype
[TabooHarmony/roblox-brain](https://github.com/TabooHarmony/roblox-brain/commit/df19f2545ec5eae64022cf22754b0ee29d6b6aa9) | last commit: 2026-12-02 | stable | MIT | Independent local prototype
[TabooHarmony/roblox-headless-renderer](https://github.com/TabooHarmony/roblox-headless-renderer/commit/c0b02ca0daffb1bedec1fa7245eba571265d96c0) | last commit: 2026-09-29 | alpha | Apache-2.0 | Independent local prototype
[unslothai/unsloth](https://github.com/unslothai/unsloth/commit/feb6f90b256a0b0762e39c3e40f8f9568226bf7f) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[wtn273/llm-capability-cards](https://github.com/wtn273/llm-capability-cards/commit/689e56eca1223b6bd30de903bd78837b052d7308) | last commit: 2026-01-14 | alpha | none located | Independent local prototype
[ynulihao/LLMRouterBench](https://github.com/ynulihao/LLMRouterBench/commit/811df08b1b37646064eeb8cb6acfd498bf99885a) | last commit: 2026-11-02 | stable | NOASSERTION | Independent local prototype
[YoungZ365/SOD](https://github.com/YoungZ365/SOD/commit/110c4b8e843aee274d3cd648199569369ee2403e) | last commit: 2026-05-22 | alpha | Apache-2.0 | Independent local prototype

## Not picked, and why

- **No licence (idea only):** `knotinline/Milo`, `wtn273/llm-capability-cards`, and the Roblox SEO look-alikes `decorhoopswallart-tech/luau-place-splicer`, `ilyasyassir/luau-harness-forge`, `saidlourou15-prog/Roblox-DOM-Forge`, `anhquan220708/rbx-api-ref`, `SSSeelan/deploy-history-oracle` — never paste their code.
- **Copyleft beyond the reuse gate (idea only):** `sebattfg/ZeroScript-Free` (GPL-3.0), `S4US/Roqer` (AGPL-3.0), `adambie/screenguard` (AGPL-3.0). MPL-2.0 tools (Rojo, Selene, StyLua, Lune, ActivityWatch) are inside the gate and are picked.
- **Pre-2026 (background only, not picks):** `rojo-rbx/run-in-roblox` (MIT, 2024-03), `Roblox/testez` (Apache-2.0, 2024-03), `lm-sys/RouteLLM` (Apache-2.0, 2024-08 — the older routing framework, superseded here by Switchyard + LLMRouterBench).
- **Paid or account-bound:** none were picked. Everything above is free-tier or self-hosted; the real costs are laptop/GPU compute and the model tokens the product already pays for.
- **Too heavy for the kid path now:** `axolotl`, `LlamaFactory`, `devbox`/`hermit` (Nix) — kept as toolbox alternatives for when a bigger machine or a hermetic build is needed.

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Select the cheapest capable tier for a toy project

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA-NeMo/Switchyard | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ynulihao/LLMRouterBench | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MilkThink-Lab/RouterEval | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
StudioPlatforms/aistupidmeter-web | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mizcausevic-dev/agent-cards-spec | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sprigly/local-model-capability-postcard | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
impactaky/capability-router | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
deeflect/smart-spawn | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
TabooHarmony/roblox-brain | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
EL4CTEO/roblox-skills | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
reliasdomi/roblox-agent-skills | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
astra-void/lattice-ui | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MaximumADHD/Roblox-File-Format | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SyphoDev-yt/roblox-ai-skills | R9-BEYOND | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sebattfg/ZeroScript-Free | R9-REJECT | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
S4US/Roqer | R9-REJECT | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
adambie/screenguard | R9-REJECT | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Exclude bad examples from a training set

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
microsoft/agent-lightning | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MakazhanAlpamys/Soup | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
unslothai/unsloth | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
axolotl-ai-cloud/axolotl | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hiyouga/LlamaFactory | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
YoungZ365/SOD | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
haard18/tracekit | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
data-privacy-stack/presidio | R9-2 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Apply the correct playbook

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
ctrl-gaurav/effGen | R9-3 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mudler/cogito | R9-3 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
daseinlabs/parsec | R9-3 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
akashmukherjee333/4eyes | R9-3 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Choose the correct stack test

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
github-linguist/linguist | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
go-enry/go-enry | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jdx/mise | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pre-commit/pre-commit | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
copier-org/copier | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jetify-com/devbox | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cashapp/hermit | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
asdf-vm/asdf | R9-4 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Catch a Luau type error

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
rojo-rbx/rojo | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Kampfkarren/selene | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JohnnyMorganz/StyLua | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lune-org/lune | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JohnnyMorganz/luau-lsp | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
luau-lang/luau | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pesde-pkg/pesde | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
rojo-rbx/rokit | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
roblox-ts/roblox-ts | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lutest-dev/lutest | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PRMS-magnet/luau-run | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
TabooHarmony/roblox-headless-renderer | R9-5 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Summarise only the correct child’s activity

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
ActivityWatch/activitywatch | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ActivityWatch/aw-server | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
simonw/shot-scraper | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
git-quick-stats/git-quick-stats | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
KuiYL/ParentControlApp | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CrazyDubya/kidverse | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
knotinline/Milo | R9-6 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
