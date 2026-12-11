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

## Not picked, and why

- **No licence (idea only):** `knotinline/Milo`, `wtn273/llm-capability-cards`, and the Roblox SEO look-alikes `decorhoopswallart-tech/luau-place-splicer`, `ilyasyassir/luau-harness-forge`, `saidlourou15-prog/Roblox-DOM-Forge`, `anhquan220708/rbx-api-ref`, `SSSeelan/deploy-history-oracle` — never paste their code.
- **Copyleft beyond the reuse gate (idea only):** `sebattfg/ZeroScript-Free` (GPL-3.0), `S4US/Roqer` (AGPL-3.0), `adambie/screenguard` (AGPL-3.0). MPL-2.0 tools (Rojo, Selene, StyLua, Lune, ActivityWatch) are inside the gate and are picked.
- **Pre-2026 (background only, not picks):** `rojo-rbx/run-in-roblox` (MIT, 2024-03), `Roblox/testez` (Apache-2.0, 2024-03), `lm-sys/RouteLLM` (Apache-2.0, 2024-08 — the older routing framework, superseded here by Switchyard + LLMRouterBench).
- **Paid or account-bound:** none were picked. Everything above is free-tier or self-hosted; the real costs are laptop/GPU compute and the model tokens the product already pays for.
- **Too heavy for the kid path now:** `axolotl`, `LlamaFactory`, `devbox`/`hermit` (Nix) — kept as toolbox alternatives for when a bigger machine or a hermetic build is needed.

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. No secret, key, token, IP address or private case file appears in this file.*
