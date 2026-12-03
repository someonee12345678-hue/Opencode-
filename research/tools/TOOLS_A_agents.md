# TOOLS A — free coding agents: Cline, OpenHands, Aider

FOR: Micah (APCCS + UCLRCDE) · FROM: OpenCode (research) · DATE: 2026-12-03
Rulebook followed: AGENTS.md. This is a report, not code. Every claim below comes from the project's own README/docs or the GitHub REST API read on 2026-12-03; anything not visible is marked **not found**. Nothing here was run on the phone or in Actions, so every verdict is **UNTESTED**.

**Method.** I fetched each repo page, README, and the docs pages linked from it. License, latest release and last commit came from `api.github.com/repos/<owner>/<repo>`, `/releases/latest` and `/commits?per_page=1` on 2026-12-03. The issue's `OpenHands/openhands` link now redirects to `OpenHands/OpenHands`, so I describe that repo as it is today, plus the separate CLI and SDK repos it points to.

**Scope reminder.** A tool "helps" only if it lets a bot write or check code with free models, headless, in GitHub Actions or Termux, or if it cuts paid bot turns. A tool that needs a desktop, an IDE or a paid plan is not rejected; its idea is copied instead.

---

## 1. Cline — https://github.com/cline/cline

- **What it is.** An autonomous coding agent shipped as a CLI, VS Code/JetBrains extension, desktop app and SDK; the CLI is explicitly usable "fully headless for CI/CD and scripting."
- **License.** Apache-2.0 (repo `LICENSE`, GitHub API `spdx_id: Apache-2.0`).
- **How alive.** Very active: latest release `v4.1.28` on 2026-11-26; last commit 2026-12-01; `pushed_at` 2026-12-03 (GitHub API).
- **Where it can run.**
  - **GitHub Actions headless: yes.** README: "Run Cline in your terminal... fully headless for CI/CD." One-shot `cline "..."`, `cline --yolo "..."`, `cline --json "..."` for NDJSON, `npm i -g cline`.
  - **Termux on Android (arm64): not found.** CLI README says platform binaries exist for Linux arm64 and x64, but there are no Termux/Android instructions. Termux is not a standard glibc Linux distro, so do not assume the Linux arm64 binary loads; test it or use Actions.
  - **Needs desktop or IDE: no** for the CLI. Desktop and IDE surfaces are optional.
- **Free models it can use.**
  - README lists Groq, Cerebras, Google Gemini, OpenRouter (including free models), Ollama/LM Studio, and "Any OpenAI-compatible API."
  - That covers **NVIDIA NIM** and **SambaNova** by setting the OpenAI-compatible base URL, and **Gemini free tier** through Google.
  - Cline's own provider and ChatGPT-subscription OAuth are listed, but I found no statement that they are free; treat them as paid/unknown, not as a rejection.
  - **OpenCode Zen: not documented.** Use it only if it exposes an OpenAI-compatible endpoint; not verified.
- **How it would help our pipeline.**
  - Add Cline as a **second headless builder in Actions** when OpenCode or its DeepSeek free model is rate-limited. Configure once with the documented auth form `cline auth --provider openai-native --apikey $KEY --modelid <model> --baseurl <OpenAI-compatible URL>`, then run `cline --yolo --json "<issue task>"` inside a disposable checkout. The CLI README shows `--baseurl` on `cline auth`, not on the one-shot command.
  - The `--json` NDJSON stream gives the phone runner machine-readable events instead of scraping a TUI. That is a concrete improvement over a text-only runner.
  - Copy `.clinerules` + skills support into OpenCode/AGENTS instructions; it is the same "project rules the agent loads automatically" idea we already use.
  - `cline schedule` exists, but Actions cron already covers recurring runs, so schedules are not the reason to adopt it.
- **Overlap.**
  - **Competes with OpenCode** as a general coding agent.
  - **Complements OpenCode** as a fallback builder and **complements the phone runner** as an NDJSON event source.
  - No overlap with the research library.
- **Blockers, with a solution each.**
  - *Termux support unproven.* Try the Linux arm64 binary in Termux/proot; if it fails, run Cline only in GitHub Actions.
  - *Default model is a paid Claude.* Configure the provider with `cline auth ... --baseurl` and pass `-P`/`-m` explicitly so no run falls back to a paid default.
  - *Free models may not follow tool/edit formats.* Test on one small issue with DeepSeek or Groq before trusting it; keep OpenCode as primary.
  - *`--yolo` auto-approves tools.* Run only in a throwaway checkout; use a branch-scoped token and never a broad token.
  - *Second agent adds maintenance.* Adopt only as a fallback path behind the existing OpenCode runner, not as a replacement.
- **Verdict: WINNER.** Use it as a fallback headless builder in Actions with a free OpenAI-compatible endpoint and NDJSON output; do not replace OpenCode.

---

## 2. OpenHands — https://github.com/OpenHands/openhands

- **What it is.** The issue link now redirects to **OpenHands/OpenHands**, which is now **Agent Canvas**: a self-hosted control center that runs OpenHands, Claude Code, Codex, Gemini, Pi, OpenCode, or any ACP-compatible agent on local, Docker, VM or cloud backends.
- **License.** MIT (GitHub API `spdx_id: MIT`). The engine is the separate MIT `OpenHands/software-agent-sdk`; the older `OpenHands/OpenHands-CLI` is also MIT but explicitly unmaintained.
- **How alive.**
  - Agent Canvas: latest release `v1.48.0` on 2026-12-02; last commit 2026-12-02; `pushed_at` 2026-12-03 (GitHub API).
  - SDK: latest release `v1.66.0` on 2026-12-02; `pushed_at` 2026-12-03.
  - CLI: README says "This project is no longer actively maintained"; last push 2026-10-22, latest release `1.16.0` on 2026-05-08.
- **Where it can run.**
  - **GitHub Actions headless: possible but not packaged.** The unmaintained CLI documents `openhands --headless -t "task"` and `--json`; the SDK has `examples/03_github_workflows`. The recommended Agent Canvas path needs Node.js 24+, `uv`, and optionally Docker, which is heavy for a free Actions run.
  - **Termux on Android (arm64): not found.** No Android/Termux docs; the recommended stack is Node 24 + `uv` + Docker, so do not plan on it.
  - **Needs desktop or IDE: Agent Canvas is a local web UI**; ACP integration covers IDEs. The CLI can run without a desktop.
- **Free models it can use.**
  - Docs: "bring your own LLM and API key... any model that is supported by litellm," with custom model, base URL and key.
  - That makes **NVIDIA NIM**, **SambaNova**, **Groq**, **Gemini** and local endpoints possible by configuration.
  - Docs warn it "requires a powerful model to work properly."
  - **OpenCode Zen: not documented.**
- **How it would help our pipeline.**
  - Copy, don't adopt:
    1. **Memory condenser** — summarizes conversation history after a set number of events. This is directly aimed at cutting context and paid turns, which is our main constraint.
    2. **LLM profiles + mid-conversation switching** — start with a cheap model for exploration/implementation and switch to a stronger model for planning or review without losing context.
    3. **Prebuilt automations** — issue-to-PR, GitHub PR review, repo monitor. These are a direct blueprint for APCCS's job queue and for a phone-runner review gate.
  - If we ever want a headless SDK instead of a CLI, the MIT SDK is the usable part; Agent Canvas itself is a control plane we already have in APCCS.
- **Overlap.**
  - **Agent Canvas competes directly with APCCS** (builder-bot control panel, backends, automations).
  - **SDK/CLI compete with OpenCode** as a coding agent.
  - **Memory condensation and model profiles complement OpenCode and the phone runner** by reducing turns/context.
  - No overlap with the research library.
- **Blockers, with a solution each.**
  - *Heavy self-host (Node 24, `uv`, Docker).* Don't self-host; copy the condenser/profile/automation designs.
  - *CLI is unmaintained.* Use the active SDK if code is needed, or treat the CLI as a reference only.
  - *No Termux path.* Keep the phone runner as-is; do not move OpenHands onto the phone.
  - *Free models may be too weak for its agent loop.* Use only the condenser/profile ideas, or keep tasks tiny and use a strong free DeepSeek/Groq model.
  - *Overlaps APCCS.* Adopt ideas, not the stack, to avoid running two control planes.
- **Verdict: IDEA.** Save memory condensation, model profiles and the issue-to-PR automation pattern; the full stack overlaps APCCS and is too heavy to add.

---

## 3. Aider — https://github.com/Aider-AI/aider

- **What it is.** A terminal AI pair programmer: add files to a chat, ask for a change, and Aider edits those files and auto-commits to git.
- **License.** Apache-2.0 (repo `LICENSE`, GitHub API `spdx_id: Apache-2.0`).
- **How alive.** Quiet but not archived: latest release `v0.86.0` on 2025-08-09; last commit 2026-05-22 (GitHub API, checked 2026-12-03).
- **Where it can run.**
  - **GitHub Actions headless: yes.** Scripting docs: `aider --message "..."` processes one instruction, applies edits and exits; `--yes`, `--dry-run`, `--auto-commits/--no-auto-commits`, `--commit` are documented for scripting. Install with `python -m pip install aider-install`.
  - **Termux on Android (arm64): not found.** It is a Python package plus native dependencies, but there are no Termux/Android instructions. Try `pip` in Termux/proot; if native deps fail, use Actions.
  - **Needs desktop or IDE: no.** It is terminal-first; IDE watch mode is optional.
- **Free models it can use.**
  - Docs list **free OpenRouter models** and **Google Gemini 2.5 Pro Exp** as free options.
  - It has a **Groq** page, supports **DeepSeek**, and supports "any LLM accessible via an OpenAI compatible API endpoint," which covers **NVIDIA NIM** and **SambaNova**.
  - **Ollama/LM Studio** local models are documented.
  - **OpenCode Zen: not documented.** Use it only if it exposes an OpenAI-compatible endpoint; not verified.
- **How it would help our pipeline.**
  - Use as the **cheap patch step** in Actions or Termux: one issue-sized instruction, a clean branch, `aider -m "<task>" --yes`, then let the phone runner read the git diff and run tests. Use `--no-auto-commits` if the phone runner should review before committing.
  - **Copy the repo map** idea for the phone runner: send a compact map of files and symbols instead of whole files, which directly reduces context and paid turns.
  - **Copy the lint/test loop** (`--lint-cmd`, `--test-cmd`): edit, run the check, feed failures back, repeat. This is the same self-check our runner needs.
  - Its auto-commit + diff workflow is a clean fit for the phone runner's "soon applies patches" step.
- **Overlap.**
  - **Competes with OpenCode** only for small, surgical edit tasks.
  - **Complements OpenCode** as a lightweight patcher/fallback and **complements the phone runner** as a patch applier.
  - The repo-map idea also fits the research library's index, but Aider is not a library tool.
- **Blockers, with a solution each.**
  - *Docs warn weaker models may return code but fail to produce valid edits.* Test DeepSeek or a strong free Groq model on one small task first; keep OpenCode for larger multi-file work.
  - *Auto-commit can commit a dirty tree.* Use a clean checkout, `--no-dirty-commits`, or `--no-auto-commits`.
  - *Termux dependencies unproven.* Try `pip` in proot; otherwise run only in Actions.
  - *No NDJSON event stream.* The phone runner should parse the git diff and exit code, not the console text.
  - *Project is quiet.* Pin the version and test before depending on it; no new features should be assumed.
- **Verdict: WINNER.** Use it as a lightweight headless patch step with a free DeepSeek/Groq/NIM endpoint; copy the repo map and lint/test loop.

---

## At a glance

| Tool | Actions headless | Termux arm64 | Free models (documented) | Verdict |
| --- | --- | --- | --- | --- |
| Cline | Yes, CLI `--yolo --json` | Not found | Groq, Cerebras, Gemini, OpenRouter free, Ollama/LM Studio, any OpenAI-compatible (NIM, SambaNova) | **WINNER** — fallback headless builder |
| OpenHands | Possible via CLI/SDK, not packaged; heavy | Not found | Any litellm model with custom base URL/key (NIM, SambaNova, Groq, Gemini, local) | **IDEA** — copy condenser/profiles/automations |
| Aider | Yes, `--message --yes` | Not found | OpenRouter free, Gemini, Groq, DeepSeek, any OpenAI-compatible (NIM, SambaNova), Ollama/LM Studio | **WINNER** — lightweight patch step |

## What I could not verify

- **Termux on Android** for all three: no project documents it; the arm64/Linux and Python installs do not prove it works on Termux's Android libc.
- **Free-tier limits** for Groq, NVIDIA NIM, SambaNova and Gemini: outside this batch; not checked here.
- **OpenCode Zen compatibility** with any of the three: not documented by the projects; only "OpenAI-compatible" would make it possible, and that is unverified.
- **Model quality on our repos:** every verdict is untested. Aider's own docs warn that weak models can fail its edit format; OpenHands' docs warn that its agent needs a powerful model.
