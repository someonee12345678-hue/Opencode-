# TOOLS A2 — Coding agents, second half

FOR: Micah · FROM: OpenCode (deepseek-v4.1-flash-free) · ABOUT: Continue, SWE-agent, MetaGPT, Crush, Tabby.
Checked 2026-12-03. License, release and commit metadata comes from the GitHub REST API (`/repos`, `/releases/latest`, `/commits`) and each project's own README/docs, unless a line says otherwise. **I ran none of these.** Every "it will help" is a hypothesis, not a measured result.

How to read: **Actions** means GitHub Actions, headless, no TTY. **Phone** means Termux on Android arm64. "Not found" means the README/docs I opened do not make the claim; it is not a claim that it fails.

| Link | Verdict | One line |
|---|---|---|
| Continue | **WINNER (fallback)** | Headless `cn -p`, native NVIDIA/SambaNova/Groq config, but the repo is frozen. |
| SWE-agent | **IDEA** | Superseded by mini-SWE-agent; copy its 100-line bash-only loop. |
| MetaGPT | **IDEA** | Do not run the multi-agent framework; copy the one-page planning SOP. |
| Crush | **WINNER** | Native Android arm64 binary, headless `crush run`, OpenCode Zen and Groq. |
| Tabby | **LOSER** | Desktop/GPU completion server; no headless issue-fixing and no arm64 build. |

---

## 1. Continue — continuedev/continue

**What it is.** An open-source coding agent with a CLI (`cn`), VS Code extension and JetBrains plugin. **License:** Apache-2.0. **How alive:** the README says the repository "is no longer actively maintained and is read-only for all users"; it calls the final release 2.0.0. Latest release listed is `v2.0.0-vscode` (2026-06-19); last commit 2026-07-21.

**Where it can run.**
- **Actions:** yes. The CLI README documents headless mode (`-p`) explicitly for "CI/CD pipelines" and "environments without a TTY"; the docs include a GitHub Actions PR-review walkthrough.
- **Phone (Termux arm64):** not found. The docs install a Node 20+ CLI or a shell installer; there is no Android build or Termux claim.
- **Desktop/IDE:** yes (VS Code, JetBrains).

**Free models it can use.** Native `nvidia`, `sambanova` and `groq` providers are in the docs. It also supports Gemini, Ollama, and any OpenAI-compatible endpoint through `provider: openai` plus `apiBase` (which covers OpenCode Zen, NIM, SambaNova, Groq, local vLLM, etc.). Keys can be read from environment variables.

**How it would help our pipeline, concretely.** It is a ready second builder for the GitHub Actions lane: `cn -p "..." --allow Write --allow Edit --allow Bash --format json` in a workflow, with a local `config.yaml` that points at the free keys. That gives a fallback when the OpenCode/Zen run hits a rate limit, and the JSON output is easy for the runner to log. Its session list and `--resume` are also a small, useful idea to copy into the phone runner: one job can inspect what the previous job did without paying for a new planning turn.

**Overlap.** Competes with OpenCode as a builder. It does not overlap the phone runner or the research library, so it is a complement as a fallback path.

**Blockers, with a solution to try.**
- **Frozen/read-only repo.** Pin `@continuedev/cli@2.0.0` (or vendor the npm package), use it only as a fallback, and do not build new features on it.
- **Headless mode drops tools that need approval.** Pass `--allow Write --allow Edit --allow Bash` (or narrower) and run it only inside the disposable checkout.
- **The Actions walkthrough uses a paid `CONTINUE_API_KEY`.** Skip `cn login` and the hosted key; use a local `config.yaml` with the free providers and environment keys. The 2.0.0 README says authentication was pulled out.
- **Free models differ in function-calling.** Test the chosen model with a one-file edit before trusting it; keep a model that tool-calls reliably.

**Verdict: WINNER (fallback).** It already speaks all three free keys and has a real TTY-less CI mode; pin it because development has stopped.

---

## 2. SWE-agent — SWE-agent/SWE-agent

**What it is.** A research coding agent that takes a GitHub issue and edits a repository through a documented agent-computer interface and tools. **License:** MIT. **How alive:** latest release `v1.1.0` (2025-05-22); last commit 2026-07-16. Its own README says most development has moved to **mini-SWE-agent**, which "has superseded SWE-agent"; mini's latest release is `v2.4.6` (2026-07-23), last commit 2026-09-03, and it claims >74% on SWE-bench verified.

**Where it can run.**
- **Actions:** yes. The docs cover a CLI and batch mode; it is a Python package.
- **Phone (Termux arm64):** not found. It is Python and can use a local environment, but there is no Android/Termux claim and the full configuration is tool-heavy.
- **Desktop/Docker/local environment:** yes. The docs support local environments, Docker/Podman, Singularity/Apptainer and more for mini.

**Free models it can use.** All models supported by litellm, plus any OpenAI-compatible endpoint via `api_base`. That covers NVIDIA NIM, SambaNova, Groq and local Ollama/vLLM. The docs warn that free/custom models may need cost limits disabled and a non-function-calling parser.

**How it would help our pipeline, concretely.** Do not copy the large SWE-agent scaffold. Copy **mini-SWE-agent's loop**: roughly 100 lines, no tools other than bash, every action a separate `subprocess.run`, and a completely linear message history. That design is cheap in context, easy to audit, and can run in Termux with a local environment. It is also a clean way to compare free models: same short prompt, same bash actions, one trajectory per run.

**Overlap.** Competes with OpenCode as a builder. The mini loop is a design idea for a smaller runner; it does not touch the phone runner or the research library.

**Blockers, with a solution to try.**
- **SWE-agent itself is heavier and superseded.** Use `mini-swe-agent` instead, or copy its loop; do not adopt the old tool interface.
- **Free models may not support function calling.** The docs say to set `agent.tools.parse_function.type: thought_action`.
- **Default cost and input-token checks reject custom models.** Set `per_instance_cost_limit: 0`, `total_cost_limit: 0`, and a non-null `max_input_tokens` as the docs instruct.
- **Docker sandbox is heavy on a phone.** Use mini's local/subprocess environment in a throwaway checkout; keep real builds in Actions.

**Verdict: IDEA.** SWE-agent is the wrong package to adopt now; use or copy mini-SWE-agent's minimal bash loop as a cheap fallback and model test harness.

---

## 3. MetaGPT — FoundationAgents/MetaGPT

**What it is.** A multi-agent "software company" framework: one-line requirement in, then product-manager, architect, project-manager and engineer roles produce requirements, design, APIs and code. **License:** MIT. **How alive:** latest release `v0.8.1` (2024-04-22); last commit 2026-01-21. Active enough to build, but the release line is old.

**Where it can run.**
- **Actions:** yes, through the `metagpt "Create ..."` CLI.
- **Phone (Termux arm64):** not found. It needs Python 3.9 or later but below 3.12, plus Node and pnpm; workflows like the browser tools add more weight.
- **Desktop/server:** yes (pip, Docker).

**Free models it can use.** OpenAI-compatible endpoints through `api_type: openai` and a custom `base_url` (so NVIDIA NIM, SambaNova and Groq), plus Ollama, Gemini and many listed `LLMType` providers. The README's config comment also shows `groq`. I did not verify every provider.

**How it would help our pipeline, concretely.** It generates a new repository from a prompt; it is not built to edit an existing repo like APCCS or UCLRCDE. Running the full framework would multiply model calls, which is the opposite of the budget goal. The idea worth copying is smaller: one planning pass that produces a fixed artifact (user story, file list, interface/API, test plan), then one coding pass. That artifact can be a skill/prompt for both OpenCode jobs and phone-runner patches, and prevents a second paid planning turn.

**Overlap.** Competes with OpenCode's build role. It does not complement the phone runner or the research library. The role split overlaps the planning/skill patterns we already have.

**Blockers, with a solution to try.**
- **Generates a fresh repo, not edits ours.** Use it only for greenfield prototypes; for our work, copy the planning artifact into a skill.
- **Heavy runtime.** Not for Termux; if tried at all, run in Actions with a pinned Python.
- **Multi-agent calls cost turns.** Collapse the roles into a single planning prompt with a strict output schema; cap the number of steps.
- **Free-model JSON reliability.** `repair_llm_output: true` exists, but still keep the schema small and test the model first.

**Verdict: IDEA.** Copy the one-page SOP/planning artifact; do not run the framework, because it raises the call count and does not edit existing repositories.

---

## 4. Crush — charmbracelet/crush

**What it is.** A terminal coding agent with a TUI, a one-shot `crush run`, and a client/server HTTP API, plus LSPs, MCP servers and Agent Skills. **License:** FSL-1.1-MIT (Functional Source License, source-available; each release becomes MIT after two years; not an OSI license). **How alive:** latest release `v0.104.0` (2026-11-27); last commit 2026-12-02 (very active).

**Where it can run.**
- **Actions:** yes. `crush run` is documented in source as a "single non-interactive prompt" with `--quiet`, piped stdin, `--session` and `--continue`; `crush server` exposes an HTTP API for scripts.
- **Phone (Termux arm64):** yes. The README explicitly lists Android, and the latest release ships `crush_0.104.0_Android_arm64.tar.gz`.
- **Desktop:** yes (Linux, macOS, Windows, BSD).

**Free models it can use.** `OPENCODE_API_KEY` for "OpenCode Zen & Go", `GROQ_API_KEY` for Groq, and any OpenAI-compatible provider through `provider add ... --type completions` (which covers NVIDIA NIM and SambaNova). It also auto-discovers local Ollama, llama.cpp, LM Studio and LiteLLM. Gemini is listed directly.

**How it would help our pipeline, concretely.** This is the best phone-native option in the batch. Drop the Android arm64 binary into Termux, set `OPENCODE_API_KEY` (and/or `GROQ_API_KEY`), and the phone runner can call `crush run` headless or `crush server` over HTTP. Crush reads `AGENTS.md`, supports the Agent Skills standard, keeps sessions, and can use LSP/MCP for context. Sessions and skills are the direct budget win: the phone can reuse a plan or a skill instead of paying for the same reasoning again.

**Overlap.** Competes with OpenCode as an agent, using the same Zen/Groq keys. It complements the phone runner as the on-phone executor and does not touch the research library.

**Blockers, with a solution to try.**
- **FSL license.** Use it internally, pin a release, and do not build a competing product from it. Each release converts to MIT after two years.
- **Metrics are on by default.** The README says prompts and responses are never collected, but set `CRUSH_DISABLE_METRICS=1` and `DO_NOT_TRACK=1` anyway.
- **Non-interactive setup needs provider config.** Write a `crushrc`/config outside the checkout using `$VARIABLES`; never commit a key.
- **Permissions and `--yolo`.** Allow only the tools needed (`permissions allow view edit bash`, narrower if possible) and avoid blanket `--yolo` in CI.
- **Android packaging is a tarball, not a store app.** Install in Termux's `$PREFIX`, then verify `crush run --help` and a one-file edit on the phone; this is still unverified.

**Verdict: WINNER.** Native Android arm64, a real headless `run`, OpenCode Zen/Groq support and skills are exactly the phone lane we lack.

---

## 5. Tabby — TabbyML/tabby

**What it is.** A self-hosted AI coding assistant server for code completion, chat and an "Answer Engine", with repository indexing and IDE extensions. **License:** Apache-2.0 for content outside `ee/`; the `ee/` directory has a separate license. **How alive:** latest release `v0.32.0` (2026-01-25); last commit 2026-06-30.

**Where it can run.**
- **Actions:** no. It is a long-running completion/chat server, not an issue-fixing CLI.
- **Phone (Termux arm64):** not found. The Linux release assets are x86_64 manylinux builds; the main Docker path expects a GPU. I saw no arm64/Android asset.
- **Desktop/server:** yes, with a GPU strongly preferred; a CPU build exists but the docs' main Docker command uses `--gpus all`.

**Free models it can use.** Local models served by Tabby (StarCoder, Qwen and others on the model registry), and external OpenAI-compatible HTTP endpoints through `model.chat.http` with `kind = "openai/chat"`; the OpenAI docs explicitly name NVIDIA NIM as an implementation. That means local and free NIM/Groq/SambaNova-style endpoints can be wired in, but this is a completion/chat server, not an autonomous builder.

**How it would help our pipeline, concretely.** It does not write or check code headless, so it adds no builder to Actions or Termux. On a phone-first, no-GPU setup, the self-hosted server is the wrong shape. The only copyable idea is repository-index context for completion; our research library already covers retrieval, and OpenCode/Crush already provide agent context.

**Overlap.** Complements a desktop IDE. It does not replace OpenCode, Crush or the phone runner, and has no research-library overlap.

**Blockers, with a solution to try.**
- **No headless issue-fixing.** Keep it for IDE autocomplete only; do not put it in the build pipeline.
- **No arm64/Android build found.** Would need a server or a cross-build; not worth it for our lane.
- **GPU expectation.** A CPU build exists but would be slow; on a phone it is worse.
- **License split.** If ever used, stay inside the Apache-2.0 core and avoid `ee/`.

**Verdict: LOSER.** It is a desktop/GPU completion server; it does not write or check code headless and has no Android build, so it adds nothing our pipeline lacks.

---

## What I would test first

1. **Crush on the phone (highest value).** Install the Android arm64 tarball in Termux, set one free key, run `crush run` on a scratch file. Pass line: the file changes, no key appears in output, and a second `crush run --continue` keeps context. Then wire it as the phone runner's executor.
2. **Continue as the Actions fallback.** Pin `@continuedev/cli@2.0.0`, use a local `config.yaml` with NVIDIA/SambaNova/Groq, and run one issue through `cn -p ... --allow Write --allow Edit --allow Bash`. Pass line: it opens a draft PR with no Continue account and no paid key.
3. **mini-SWE-agent as the cheap model harness.** Run the same one-file task on each free model with its bash-only loop. Pass line: a completed patch under a fixed call/time cap, with the trajectory saved.
4. **Copy the MetaGPT planning artifact, not the framework.** Make a one-page plan schema and use it in front of an OpenCode job. Pass line: same patch quality with one fewer paid planning turn.

## Sources — pages opened

**Repos / metadata (GitHub REST API, 2026-12-03):** `api.github.com/repos/{owner}/{repo}`, `/releases/latest`, `/commits` for `continuedev/continue`, `SWE-agent/SWE-agent`, `SWE-agent/mini-swe-agent`, `FoundationAgents/MetaGPT`, `charmbracelet/crush`, `TabbyML/tabby`.

**Project READMEs and docs opened:**
- Continue: `README.md`, `extensions/cli/README.md`, `docs/cli/headless-mode.mdx`, `docs/cli/configuration.mdx`, `docs/customize/model-providers/more/{nvidia,SambaNova,groq}.mdx`, `docs/customize/model-providers/top-level/{openai,ollama}.mdx`, `docs/guides/github-pr-review-bot.mdx`.
- SWE-agent: `README.md`, `docs/installation/index.md`, `docs/installation/keys.md`, `docs/config/models.md`, `docs/reference/model_config.md`; mini-SWE-agent `README.md`.
- MetaGPT: `README.md`, `config/config2.example.yaml`, `metagpt/configs/llm_config.py`, `metagpt/provider/openai_api.py`.
- Crush: `README.md`, `docs/server/README.md`, `docs/server/API.md`, `internal/cmd/run.go`, `LICENSE.md`, latest release asset list.
- Tabby: `README.md`, `LICENSE`, `website/docs/quick-start/installation/{docker.mdx,linux/index.mdx}`, `website/docs/references/models-http-api/openai.md`.

**Left unverified (did not guess):**
- Whether Continue's Node CLI installs cleanly in Termux arm64.
- Whether Crush's Android arm64 tarball runs on Micah's specific phone/Termux build.
- Whether each free model tool-calls well enough for Continue/Crush; this needs a one-file test.
- Tabby arm64 support and any non-x86_64 release asset.
- Every quality or cost claim in this file is a hypothesis, not a result.

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. If you want the phone win, tap [the latest Crush release](https://github.com/charmbracelet/crush/releases/latest) and pick `crush_0.104.0_Android_arm64.tar.gz`; Claude can then open one runner issue to test `crush run` in Termux and wire it to the phone runner. If you want the Actions fallback, tell Claude to add a pinned Continue CLI step with your existing free keys. No new paid account is required for either.
