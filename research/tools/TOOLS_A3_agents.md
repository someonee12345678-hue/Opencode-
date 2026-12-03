# TOOLS A3 — Kilo Code, Roo Code

FOR: Micah · FROM: OpenCode (DeepSeek V4.1 Flash) · ABOUT: two coding agents checked against our free, headless, phone-first pipeline.

**Scope:** only (a) a bot writing or checking code with free models, headless, in GitHub Actions or Termux on Android, and (b) ideas that cut how many paid bot turns a job needs. Nothing else.

**How this was checked (2026-12-03).** Repo metadata from the GitHub REST API (`/repos`, `/releases/latest`, `/commits`). Behavior from each project's own README and docs pages. I did not run either tool in GitHub Actions or Termux; anything unverified says so. Price is flagged, never used to reject.

---

## 1. Kilo Code — https://github.com/kilo-org/kilocode

**What it is.** An open-source agentic coding platform for VS Code, JetBrains and the terminal. The CLI is explicitly a fork of OpenCode, so it shares OpenCode's engine and configuration model.

**License and how alive.** MIT. Alive: latest release `v7.8.40` on 2026-11-27; last commit 2026-12-03. The README says `main` no longer accepts new features (they go to the `v2` branch); bug fixes still land on `main`.

**Where it can run.**
- **GitHub Actions headless:** yes. The README documents Autonomous Mode for CI/CD with `kilo run --auto "..."`; the CLI reference also documents `kilo run --format json`, `kilo serve`, and `kilo models` for non-interactive use, plus `kilo auth` for credentials. I did not find a ready-made Actions YAML, so we would call the CLI directly. (README "Autonomous Mode (CI/CD)" and CLI Command Reference.)
- **Termux on Android (arm64):** not found. The repo publishes `kilo-linux-arm64.tar.gz` and an npm package, but no Termux/Android instructions. Termux uses bionic libc, so the Linux binary is not guaranteed; npm is the first thing to try.
- **Needs a desktop or IDE:** it supports VS Code and JetBrains, but the CLI removes that need. **Web only:** it also has a Cloud Agent and Code Reviews, but those are not required.

**Free models it can use.**
- **Built-in free tier:** `kilo-auto/free` ("Auto Free") is a Kilo-provided free tier that routes requests to the best available free models; the docs warn it may route to NVIDIA free endpoints. The model picker also labels individual free models "(free)". This is the zero-paid-turn path.
- **BYOK / native providers documented:** NVIDIA, OpenCode Go, Groq (native provider), Google Gemini (native), local Ollama / LM Studio / Atomic Chat, and SambaNova through the OpenAI-compatible custom provider. OpenCode Zen free is not in Kilo's provider list (the list names "OpenCode Go" BYOK instead); I did not verify whether Zen free works.
- **Background tasks:** session titles and context summaries use a `small_model` setting; pointing it at a free model avoids paid background calls.
- **Pricing note:** the README says you pay the model provider's rate with zero markup; the default Kilo path uses credits, and Auto Free is the free path. Price is flagged, not used to reject.

**How it would help our pipeline, concretely.**
- **Second free builder lane.** Install `@kilocode/cli`, put provider config in `~/.config/kilo/kilo.json` or pass it through `KILO_CONFIG_CONTENT`, then run `kilo run --auto --format json -m <provider/model> "<task>"`. Use it when the OpenCode provider ladder is rate-limited, or as a separate free reviewer.
- **Cut paid turns.** Auto Free, a free `small_model`, and JSON run receipts for the usage ledger. The "free model first, escalate only on failure" router is the reusable idea.
- **Research library.** A Kilo skill or agent could wrap the card workflow, and `--format json` events are easy to append to a ledger. This is an experiment, not a requirement.

**Overlap.**
- **Competes with OpenCode:** it is a fork, with the same engine and config shape. It could replace or second the OpenCode runner.
- **Complements the phone runner:** an extra headless builder that needs only a checkout and a key.
- **Complements the research library:** machine-readable runs plus skills/marketplace.

**Blockers, each with a solution to try.**
- **Default path is a Kilo account with credits.** Fix: use Auto Free or BYOK with the free keys we already have; treat dashboard credits as optional.
- **Auto Free may log prompts and route to NVIDIA trial endpoints.** Fix: do not send private APCCS/UCLRCDE code through Auto Free; use BYOK NVIDIA/Groq/SambaNova or local models for private code. This is a data-policy flag, not a rejection.
- **Kilo no longer reads `.opencode` config.** Fix: place config in `~/.config/kilo/kilo.json` or `KILO_CONFIG_CONTENT`; keep `{env:...}` references in trusted global config so secrets stay in environment variables.
- **Termux is undocumented.** Fix: try `npm i -g @kilocode/cli` in Termux first; if native modules fail, use `proot-distro` Debian arm64 with the Linux ARM64 binary; otherwise keep it in Actions.
- **`--auto` auto-approves permissions.** Fix: run in a throwaway checkout with least privilege and explicit deny rules; never on the phone runner that holds the merge token.
- **Free models are rate-limited.** Fix: use the same provider-fallback pattern and switch with `kilo models` / `/models`.

**Verdict.** **WINNER** — alive, MIT, an OpenCode-compatible headless CLI with an ARM64 build, a documented free tier, and BYOK for our NVIDIA/Groq/SambaNova keys; trial it as a second free builder, not an untested replacement.

---

## 2. Roo Code — https://github.com/RooCodeInc/Roo-Code

**What it is.** An open-source AI coding agent delivered as a VS Code extension, with Code / Architect / Ask / Debug / Orchestrator modes. The docs document per-mode model memory and "Boomerang" task delegation.

**License and how alive.** Apache-2.0. Not alive: the repository is archived; the extension was shut down on 2026-05-15; last release `v3.54.0` on 2026-05-15; last commit 2026-05-15 ("Remove roocode.com web app"). The docs are still online but frozen at 2026-05-15.

**Where it can run.**
- **Needs a desktop or IDE:** yes. README and docs document only the VS Code extension (Marketplace / Open VSX).
- **GitHub Actions headless:** not found. Neither the README nor the docs index lists a CLI or headless command.
- **Termux on Android (arm64):** not found. A VS Code extension is not a phone-native path.
- **Web only:** no. The last commit removed the `roocode.com` web app, and the README says the extension was shut down.

**Free models it can use.** It is model-agnostic. The provider docs list native Google Gemini, SambaNova, OpenAI-compatible, Ollama, LM Studio, OpenRouter and others, so Micah's free keys or local models could be used. No built-in free tier is documented (free-ness depends on the provider account), Groq is not a native provider (it could go through OpenAI-compatible), and OpenCode Zen free is not listed. Support is frozen, so this is historical, not a current offer. **Pricing note:** the README refers to paying users and routes billing questions to an email; with the shutdown there is no current price to evaluate.

**How it would help our pipeline, or the idea to copy.**
- As a tool it cannot run here: dead extension, IDE-only. The ideas are worth saving.
- **Per-mode model routing.** Assign a cheap/free model to Ask or Architect and a stronger one to Code; the mode remembers its model and a task remembers its profile. This is a direct way to cut paid turns.
- **Orchestrator ("Boomerang") delegation.** A planner mode breaks a job into subtasks and hands them to specialised modes.
- **API configuration profiles.** Swap provider/model/rate-limit sets per job without reconfiguring everything.
- **Skills, marketplace, checkpoints, context condensing, worktrees.** Patterns for long autonomous runs that we can copy selectively.

**Overlap.**
- **Competed with OpenCode** as an IDE agent; it does not overlap the phone runner or the research library.
- **Complements both** at the idea level: per-mode routing and orchestrator delegation could be added to OpenCode agents and to the phone runner.

**Blockers, each with a solution to try.**
- **Shut down and archived.** Fix: use the live community fork ZooCode (`v3.98.3`, 2026-11-28, Apache-2.0) or Cline (`v4.1.28`, now shipped as an SDK, IDE extension or CLI, Apache-2.0); keep Roo as a design reference.
- **IDE-only, no headless mode.** Fix: run VS Code / code-server on a helper machine, or copy the mode/orchestrator design into OpenCode agents and the phone runner.
- **No Termux/Android path.** Fix: do not run it on the phone; use Cline's CLI/SDK or our own runner for headless work.
- **Frozen docs and no security updates.** Fix: use a live fork for code; read Roo's docs for concepts, not as current behavior.
- **Free keys still depend on provider terms.** Fix: same as Kilo — BYOK free keys or local models, and check each provider's data policy.

**Verdict.** **IDEA** — dead as a tool, but per-mode model routing and Orchestrator/Boomerang delegation are worth copying; use ZooCode or Cline if we want the live code.

---

## Bottom line

- **Adopt/trial now:** Kilo Code as a second free, headless builder in GitHub Actions. It is the only one of the two that is alive and fits the pipeline; start with BYOK free keys for private code, not Auto Free.
- **Save, do not install:** Roo Code's per-mode model routing and orchestrator delegation. If we want the code, go to ZooCode or Cline.
- **Both** reinforce the same money-saving pattern we already want: route to a free model first, escalate only on failure, and keep background work on a free small model.

## Sources opened (2026-12-03)

- Kilo Code repository README, releases, commits, and docs pages at https://kilo.ai/docs: Using Kilo for Free, BYOK, CLI, CLI Command Reference, Groq, OpenAI-Compatible, Ollama, Local Models, AI Providers, plus `llms.txt`.
- Roo Code repository README, releases, commits, and docs pages at https://roocodeinc.github.io/Roo-Code/: Welcome, Using Modes, API Configuration Profiles, Model Providers, Using Local Models, Boomerang Tasks, Skills, Marketplace; plus the docs sitemap.
- Fork metadata from the GitHub REST API: `Zoo-Code-Org/Zoo-Code` and `cline/cline`.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. When the draft pull request appears, review it and merge only if you agree.
