# B9 P3 — Phone coding agents driving a local model (2026-12)

Checked 2026-12-12. Every cited repo page was opened firsthand that day.
No third-party code was run or installed. Public sources only; no keys/personal data.

## Scope — three parts kept separate

1. Builder-bot control panel: Copilot tiers are the main lane; this file is
   routing-spec research only, not a replacement lane.
2. Brain: offline Qwen4 on the kids' Windows laptop — not assessed here,
   except as a possible heavy-step host.
3. Phone night-time assistant: Qwen4 on Micah's Nothing Phone (3), Android,
   Micah only, coding + scraping overnight. **This file is about part 3**,
   with the laptop as overflow. OpenCode is out of every lane and excluded.

## Bottom line

- **Win: Aider (phone-plausible) + a plain wrapper script.** It is the only
  mature agent whose core loop (edit files in a git repo, auto-commit,
  auto-lint/test) is small, Python, terminal-only, and model-agnostic,
  including any OpenAI-compatible endpoint.
- **Toolbox: Qwen Code and Cline CLI on the laptop** (active, headless,
  local-model support documented), **Goose on the laptop** (general agent,
  MCP), **mini-SWE-agent pattern** (copy the ~100-line bash-only loop idea).
- **Loser for this job: Continue** (read-only/frozen 2026), **OpenHands on
  the phone** (Docker/Node stack; laptop/server only), **SWE-agent itself**
  (superseded by its own team).
- Vs a plain chatbot: every tool below beats copy-paste chat **only if** the
  wrapper enforces branch, test command, iteration cap and PR creation.
  Without that wrapper, a chatbot plus Micah's review is safer. Confidence:
  high on licences/features (firsthand READMEs), medium on phone fit
  (no on-device test — see NOT CHECKED).

## The Termux reality check (applies to all)

- Termux gives Python, Node.js and git without root, but Android still
  controls background life: battery optimisation, phantom-process limits
  and OEM killing can silently end an overnight run; `termux-wake-lock`,
  unrestricted battery and tmux are mitigations, not guarantees.
  Source: https://williamlodge.github.io/termux-field-guide/ (checked 2026-12-12)
- No Docker in Termux in any practical sense → any agent whose safety story
  is "runs in a Docker sandbox" loses that sandbox on the phone.
  Solution: phone runs only small, allowlisted repos in a throwaway clone;
  anything needing a sandbox is queued to the laptop.
- Prebuilt Linux binaries (Rust/Go/Node-packaged) are usually glibc builds;
  Termux is bionic. A "Linux arm64" binary is **not** proof it runs in
  Termux. Solution: prefer pure-Python or pure-JS packages installed inside
  Termux, or build on the laptop and hand the phone a queue, not a binary.
- The model is the bottleneck, not the agent: a phone-sized Qwen4 will have
  limited context and tool-calling reliability. Solution: small tasks,
  repo-map/context trimming, one file-set per task, tests as the judge.

## Tool by tool

### 1. Aider — WIN (phone first choice, laptop fallback)
- Repo/licence: Apache-2.0, terminal pair-programmer, auto-commits each
  change, repo map, auto lint+test after edits, "connect to almost any LLM,
  including local models". https://github.com/Aider-AI/aider (2026-12-12)
- Local model: documented OpenAI-compatible route
  (`OPENAI_API_BASE` + `--model openai/<name>`) and Ollama route; point
  either at the phone's Qwen4 server or the laptop's.
  https://aider.chat/docs/llms/openai-compat.html (via search, 2026-12-12)
- Activity flag: releases have slowed (secondary reports: last release
  0.86.2 Feb 2026, last push May 2026) — flag, don't drop; it is stable
  and the format is simple enough to fork/copy if it stalls.
- Termux fit: Python + pip install; native deps (tree-sitter etc.) may need
  Termux packages/compiling — NOT CHECKED on device. Blocker solution:
  if install fails in Termux, run Aider on the laptop against the phone's
  model endpoint, or in a proot Debian inside Termux (slower, still no
  Docker).
- One PR by morning: wrapper creates branch → `aider --yes --message
  <task>` (headless) → test command → on failure, feed output back, max
  3 rounds → push → `gh pr create --draft`. Aider's auto-commits make the
  diff auditable; squash in the PR if noisy.
- Verdict: **win**, confidence medium-high (phone install unproven).

### 2. Qwen Code — TOOLBOX (laptop first, phone maybe)
- Repo/licence: Apache-2.0, terminal agent, multi-protocol: "Any
  third-party provider or local model (Ollama / vLLM)"; headless
  `qwen -p "..."` for scripts/CI; Node.js 22+ for npm install; Windows
  installer exists. https://github.com/QwenLM/qwen-code (2026-12-12)
- Why it matters here: same family as the Qwen4 brain/phone model, so
  tool-call format alignment is plausible — but that is a hypothesis,
  NOT CHECKED against Qwen4 specifically.
- Paid flag: hosted Qwen routes/subscription exist; free route is the
  local OpenAI-compatible endpoint — use that only, no account.
- Termux fit: pure JS via npm is plausible if Termux Node ≥22; NOT CHECKED.
  Blocker solution: laptop runs it; phone only queues tasks.
- One PR by morning: headless `-p` in a worktree + wrapper test/PR steps
  as above; its sandbox/worktree features are laptop-grade, not phone.
- Verdict: **toolbox** (best laptop candidate), confidence medium-high.

### 3. Cline CLI — TOOLBOX (laptop)
- Repo/licence: Apache-2.0 core (JetBrains plugin not open source — flag);
  CLI `npm i -g cline`, interactive or fully headless for CI, plan/act,
  auto-approve toggle, scheduled agents; providers include Ollama/LM
  Studio and any OpenAI-compatible API. https://github.com/cline/cline
  (2026-12-12)
- Paid flag: Cline provider/ClinePass/Enterprise exist; free route is
  local model only.
- Termux fit: CLI ships platform binaries for macOS/Linux/Windows
  arm64/x64 — glibc problem above; phone fit poor. Laptop (Windows) fit
  good. Blocker solution: don't force it onto the phone.
- Safety: auto-approve/yolo headless = arbitrary shell. Solution: laptop
  worktree, no credentials in env, path allowlist in wrapper, draft PR.
- One PR by morning: headless run + tests it runs itself + wrapper PR;
  checkpoints help undo bad nights.
- Verdict: **toolbox**, confidence high on features, low on phone.

### 4. Goose — TOOLBOX (laptop general agent, not phone coder)
- Repo/licence: Apache-2.0, now under Linux Foundation AAIF; desktop
  (macOS/Linux/Windows) + CLI + ACP; 85+ providers, local models in-process
  or via Ollama; MCP extensions. https://github.com/aaif-goose/goose
  (2026-12-12). Secondary reports: very active through late 2026.
- Strength: general automation (research, files, MCP), recipes/scheduling
  ideas worth copying for the night queue.
- Weakness here: heavy tool-calling demands; small local models often
  degrade to chat-only. Rust binary → Termux fit poor.
- One PR by morning: possible on laptop (edit+test via shell tools) but
  less code-specialised than Aider/Qwen Code; wrapper still required.
- Verdict: **toolbox** (copy recipes/MCP pattern), confidence medium-high.

### 5. Continue — LOSER for new builds (frozen)
- Repo/licence: Apache-2.0, CLI/VS Code/JetBrains, local Ollama/OpenAI-
  compatible config — **but README states the repo is no longer actively
  maintained and read-only, final 2.0.0 release**, telemetry/auth removed.
  https://github.com/continuedev/continue (2026-12-12)
- It still installs and runs against a local endpoint, so existing setups
  aren't broken; building a new overnight lane on a frozen tool is.
- Blocker solution: none needed — use Qwen Code/Cline for the IDE/CLI
  shape; copy Continue's config.yaml role idea (chat/edit/autocomplete
  models) into the routing spec.
- Verdict: **loser** (new work), confidence high.

### 6. OpenHands — LOSER on phone, TOOLBOX on laptop/server
- Repo/licence: MIT; now "Agent Canvas" self-hosted control centre,
  bring-your-own-model incl. local OpenAI-compatible servers, Docker
  sandbox options, automations/scheduling; needs Node 24+ and uv, Docker
  for sandboxing. https://github.com/OpenHands/OpenHands (2026-12-12)
- Local-model caution from its docs (via secondary reports): needs a
  powerful model, ≥~22k context, tool-use reliability varies. A phone
  Qwen4 is below that bar; laptop brain may not be either — NOT CHECKED.
- Phone fit: none (stack weight, Docker, web UI). Laptop fit: strongest
  "always-on engineering team" shape, if Micah ever wants a server lane.
  Paid flag: Cloud/Enterprise exist; self-host is the free route.
- Verdict: **loser (phone) / toolbox (laptop)**, confidence high.

### 7. SWE-agent / mini-SWE-agent — copy the pattern
- SWE-agent: MIT, Princeton/Stanford, issue→patch, Docker sandbox;
  README itself says mini-SWE-agent has superseded it and recommends
  mini instead. https://github.com/SWE-agent/SWE-agent (2026-12-12)
- mini-SWE-agent (secondary reports, repo not opened firsthand):
  MIT, ~100-line agent class, bash-only tool, LiteLLM → any
  OpenAI-compatible/local model, no tool-calling interface required —
  exactly the property a small phone model needs. Default local env runs
  commands unisolated on host — safety flag.
- Blocker solution: don't adopt wholesale; **copy the loop** (linear
  history, one bash tool, step/cost cap, patch extraction) into Micah's
  own plain-Python night runner. That is reviewable and phone-sized.
- Verdict: **toolbox (pattern) / loser (SWE-agent itself)**,
  confidence medium (mini not firsthand-verified).

## Recommended overnight architecture (part 3)

1. Evening: Micah drops task files (repo, branch, task, test command,
   file allowlist, max rounds) into a queue folder on the phone.
2. Night: Termux + wake-lock + tmux runs the wrapper; model = phone Qwen4
   OpenAI-compatible endpoint; agent = Aider if it installs, else the
   copied mini-loop; heavy tasks are marked laptop-only and wait.
3. Each task: fresh clone/worktree → branch `night/<date>-<slug>` →
   agent headless → run tests → ≤3 fix rounds → commit → push →
   draft PR with test output + NOT CHECKED notes in the body.
4. Morning: Micah reviews one draft PR per task; nothing auto-merges.
   Failed tasks produce a report file, not a PR.
5. Guardrails: no secrets in env, diff-size cap, path allowlist enforced
   by wrapper (reject out-of-scope files), timeout per task, battery/
   thermal stop, full log kept on phone.

## Blockers → solutions (summary)
- Android kills background work → wake-lock, unrestricted battery, tmux,
  resumable queue (state file per task), idempotent wrapper.
- glibc binaries in Termux → pure Python/JS only on phone; binaries on laptop.
- No Docker sandbox on phone → throwaway clone, allowlist, no credentials,
  draft PRs only; sandbox-needing work queued to laptop.
- Small model, weak tool-calling → bash-only/mini-loop or Aider diff
  format, small tasks, tests decide, iteration cap.
- Agent doesn't open PRs by itself → wrapper owns git/gh steps for all tools.
- Frozen/slow upstreams (Continue, Aider pace) → pin versions, keep the
  copied-loop fallback so the lane survives any one tool dying.

## NOT CHECKED
- On-device Termux install/run of Aider, Qwen Code, Cline, Goose (no device
  test performed; binary/glibc reasoning only).
- Qwen4's exact tool-calling quality/context on Nothing Phone (3), and
  whether its server exposes a stable OpenAI-compatible endpoint.
- mini-SWE-agent repo firsthand (secondary reports only).
- Exact latest release dates where the repo page didn't show them
  (Aider/Cline/Goose activity taken from dated secondary reports).
- Windows-laptop performance of any agent against the brain model.

## Sources (opened firsthand 2026-12-12 unless noted)
1. https://github.com/Aider-AI/aider
2. https://github.com/QwenLM/qwen-code
3. https://github.com/cline/cline
4. https://github.com/aaif-goose/goose
5. https://github.com/continuedev/continue
6. https://github.com/OpenHands/OpenHands
7. https://github.com/SWE-agent/SWE-agent
8. https://williamlodge.github.io/termux-field-guide/
Plus dated secondary reports via search for release/activity/Termux
background limits (Aider, Goose, OpenHands local-model docs, mini-SWE-agent).
