# NANOBOT HANDS-ON TEST — 2026-12-09

FOR: Micah · FROM: OpenCode (DeepSeek V4.1 Flash) · ABOUT: a real test of nanobot (HKUDS) with a local model and no API keys, and what, if anything, we should borrow from it.

**Scope.** Only this question: can nanobot run hands-on in this headless runner with no keys, what actually happens on four small tasks, how its Codex OAuth provider signs in, and whether it beats or complements the current Codex CI path. Nothing here is a paid-model comparison.

**Safety.** Every nanobot run used `env -i` with only `PATH`, `HOME` and `TMPDIR`; I checked that `NVIDIA_API_KEY`, `OPENCODE_API_KEY`, `OPENCODE`, `GROQ_API_KEY` and `SAMBANOVA_API_KEY` were unset in that environment. The only model endpoint was `http://localhost:11434/v1` (Ollama). Web tools were disabled in the test config. Test workspaces were copies under `/tmp`, so nanobot's automatic `AGENTS.md`/`SOUL.md`/`USER.md`/`memory/` scaffolding never landed in this repository. Everything below is made-up test data; no secret, token, IP or real case file is included.

**How this was checked.** Installed from PyPI and the official Ollama installer in this runner on 2026-12-10; ran the CLI non-interactively (`nanobot agent -m ...`) under `env -i`; read tool results back from nanobot's own session SQLite when a model gave a bad final summary. OAuth, Termux and platform answers come from the project's docs only — I did not sign in to anything.

---

## 1. Install facts

| Item | What I measured |
|---|---|
| Package name | **`nanobot-ai`** (PyPI). **Not** `nanobot` — that is an unrelated 0.4.1 robot-navigation package, `requires_python >=3.6`. |
| Version | `nanobot-ai` **0.5.0**, MIT |
| Python | `>=3.11`; this runner used CPython **3.14.4** |
| Install method | `python3 -m venv nanobot-venv && . nanobot-venv/bin/activate && python -m pip install nanobot-ai` (README's pip method) |
| Install time | **27 s** in a fresh venv (pip had a warm package cache; a cold cache will be slower) |
| Installed size | **453 MB** virtualenv, **61.3 MB** manylinux x86_64 wheel (`nanobot_ai-0.5.0-py3-none-manylinux_2_17_x86_64.whl`, 61,326,316 bytes) |
| CLI | `nanobot` / `nanobot agent`; `nanobot --version` → `nanobot v0.5.0` |
| Ollama | **0.40.21**, official install script, **15 s**; **44 MB** binary plus **2.5 GB** runtime libs (includes GPU backends; this runner is CPU-only) |
| Models | `qwen3:0.6b` 522 MB · `qwen2.5:1.5b` 986 MB · `llama3.2:3b` 2.0 GB · `qwen2.5:7b` 4.7 GB |
| Model pulls | 4–16 s each. The runner's setup had already cached these blobs under `/tmp/opencode/ollama-home/models`; these are cache hits, not download times. Cold downloads are the sizes above. |
| Tool minimum (observed) | 0.6B fails, 1.5B fails, 3B works for one simple tool call but is unreliable for multi-tool work, 7B completes a write+exec task. |

The local provider config that worked (no key, no secret):

```json
{
  "providers": {
    "ollama": { "apiBase": "http://localhost:11434/v1" }
  },
  "modelPresets": {
    "local": {
      "provider": "ollama",
      "model": "qwen3:0.6b",
      "maxTokens": 2048,
      "contextWindowTokens": 16384,
      "temperature": 0.2
    }
  },
  "agents": { "defaults": { "modelPreset": "local" } },
  "tools": {
    "restrictToWorkspace": false,
    "web": { "enable": false },
    "exec": { "maxRuntime": 120, "idleTimeout": 30, "idleAction": "terminate" }
  }
}
```

`nanobot status` under `env -i` showed `Ollama: ✓ http://localhost:11434/v1`, `NVIDIA NIM: not set`, and `OpenCode Zen/Go: not set`. It also showed `OpenAI Codex: ✓ (OAuth)`, `xAI Grok: ✓ (OAuth)` and `Github Copilot: ✓ (OAuth)` with an empty home and no sign-in — treat that as "the adapter exists", not "signed in".

---

## 2. Results table

All runs: one-shot `nanobot agent -m`, `env -i` with no keys, local Ollama only.

| # | Task | Model | Worked? | Wall time | What actually happened |
|---|---|---|---|---|---|
| 3a | Answer a short question ("What is 2+2?") | `qwen3:0.6b` | **Yes** | **18.0 s** | Answered `2 + 2 equals 4.` It also printed its thinking trace to the CLI (qwen3 is a thinking model) and created the workspace scaffold (`SOUL.md`, `USER.md`, `AGENTS.md`, `HEARTBEAT.md`, `memory/MEMORY.md`, `memory/history.jsonl`, `prompts/README.md`). |
| 3b | Read `research/prototypes/caselaw_v0/README.md`, give 3 bullets | `qwen3:0.6b` | **No** | **300 s (killed)** | Never emitted a tool call. It entered a repetitive reasoning loop (at one point discussing a "previous assistant response cut off" that was not in the prompt). Killed at the 300 s test limit. |
| 3b | Same, probe for exact title / step count / error code | `qwen2.5:1.5b` | **No** | **16.2 s** | Model wrote the call as plain content instead of a structured call: `{"name": "read_file", "arguments": {"path": "research/prototypes/caselaw_v0/README.md"}}`. Nanobot displayed it as a hint, marked the turn `completed`, and did **not** execute the tool. A separate direct `/v1/chat/completions` probe with a single tool returned a proper `tool_calls` object, so Ollama itself is fine; the 1.5B model failed when nanobot sent its 17 tool definitions. |
| 3b | Same, probe for exact title / step count / error code | `llama3.2:3b` | **Yes** | **75.2 s** | Logged `Tool call: read_file(...)`, then answered: `Title: UCLRCDE v0 — case-law engine prototype`, `Number of steps: 7`, `Error code: UC-Q1`. Correct. |
| 3c | Write `mathx.py` + `test_mathx.py`, run the test | `qwen2.5:7b` | **Tool path yes; final summary no** | **190.6 s** (agent duration 189.8 s) | Called `write_file` twice and `exec` once. Nanobot's own tool result: `test_add (test_mathx.TestAdd.test_add) ... ok`, `Ran 1 test in 0.000s`, `OK`, `Exit code: 0`, `Elapsed: 0.0s`. The files are valid (independent `python3 -m unittest -v test_mathx.py` also returns `OK`). The model then failed to read its own tool output and replied with nonsense about "does not correspond to a function call". |
| 3c | Earlier attempt with a deliberately semicolon-joined test body | `qwen2.5:7b` | **No** | **293.6 s** | The prompt itself supplied invalid one-line Python (`import ...; class T(...)`), so the written test was a `SyntaxError`. The agent did not recover; after extra `read_file` turns the LLM stream ended in `LLM returned error: ... Connection error` and the turn closed as `error`. This is a fair warning about error recovery, not a nanobot-only defect. |
| 3d | Scheduled task + long-term memory (config only) | — | **N/A** | — | Documented below. No gateway started, no cron job created, nothing left running. |

### What the model tier experiment shows

`ollama show` advertised `tools` for every model, but that capability flag is not a reliability promise:

| Model | Capabilities | Practical result |
|---|---|---|
| `qwen3:0.6b` | completion, tools, thinking | Good Q&A; loops and fails when tools are present |
| `qwen2.5:1.5b` | completion, tools | Emits raw tool JSON as text with nanobot's 17 tools; not executed |
| `llama3.2:3b` | completion, tools | One simple `read_file` works and is correct; says "I don't have a shell" when asked to use `exec`; rambles about `subagent` on a multi-step write task |
| `qwen2.5:7b` | completion, tools | Reliable tool calls for write+exec; slow on CPU; weak at interpreting the tool result |

The issue suggested a 0.5–0.6B model. That is fine for task 3a and useless for a tool-using agent here. The practical local floor for nanobot tool work on this CPU runner is about a 3B model for a single simple tool, and about a 7B model for a multi-step write+run task. I pulled the extra models only to separate "nanobot's tool loop is broken" from "the tiny model cannot drive 17 tools"; the loop itself works.

---

## 3. Task 3b detail — what the 3B read

The workspace was a copy under `/tmp` with the same relative path. The probe asked for the exact title, the number of steps and the quote-check error code, so a generic summary would not pass. `llama3.2:3b` called `read_file` and returned:

```text
• Title: UCLRCDE v0 — case-law engine prototype
• Number of steps: 7
• Error code for a quote that is not found word for word: UC-Q1
```

That matches the actual README. Tool use is real; the model is the weak link at small sizes.

---

## 4. Task 3c detail — commands ran, and they were not sandboxed or approved

Nanobot's tool result, read back from its session SQLite, was:

```text
STDERR:
test_add (test_mathx.TestAdd.test_add) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit code: 0
Elapsed: 0.0s
```

What this means for the parenthetical in the issue:

- **Does nanobot execute commands?** Yes. The `exec` tool launched `python3 -m unittest -v test_mathx.py` in the workspace.
- **Does it ask first?** In one-shot `nanobot agent -m` it did **not** ask for approval. The command ran and returned `Exit code: 0`.
- **Does it sandbox?** Not by default. In the test config `tools.exec.sandbox` was unset (the documented default `""`), so there was no OS sandbox. I also set `tools.restrictToWorkspace: false` to keep the temp test simple. `nanobot onboard`/WebUI setup writes `tools.restrictToWorkspace: true` when it creates a profile, but the docs are explicit that this is "best-effort command path checks, but this is not an OS sandbox."
- **Opt-in sandbox exists:** `"tools.exec.sandbox": "bwrap"` on Linux (bubblewrap is already installed in this runner) or `"seatbelt"` on macOS confines the shell's filesystem to the workspace; it does **not** restrict network. `"tools.exec.enable": false` removes the shell tool entirely; `denyPatterns`/`allowPatterns` filter commands.
- **Risk:** a default install is a shell-capable agent with network tools on by default, no approval prompt in one-shot/CLI use, and no OS sandbox unless you configure one. The docs recommend setting both `restrictToWorkspace` and the exec sandbox for production.

---

## 5. Task 3d — scheduled task and long-term memory (config only)

**Long-term memory.** Nanobot creates and uses plain files in the active workspace:

```text
SOUL.md                 # persona / core principles
USER.md                 # user profile
AGENTS.md               # per-workspace agent instructions
HEARTBEAT.md            # heartbeat tasks
memory/MEMORY.md        # resident long-term facts
memory/history.jsonl    # compacted conversation summaries
memory/wiki/            # on-demand knowledge pages
prompts/                # Dream / evaluator overrides
```

The workspace is its own git repository, so Dream memory edits are versioned and can be inspected or rolled back. Dream (periodic consolidation) is configured in `config.json`:

```json
{
  "agents": {
    "defaults": {
      "dream": {
        "enabled": true,
        "intervalH": 2,
        "modelOverride": null
      }
    }
  }
}
```

`cron` can replace `intervalH`, for example `"cron": "0 */4 * * *"`. Dream only runs while `nanobot gateway` is running.

**Scheduled task.** Scheduled automations are not static `config.json` entries. The documented setup is to ask in the target chat/WebUI topic:

```text
Every weekday at 9am, check open pull requests and summarize blockers here.
```

Nanobot accepts one-time dates, intervals, and cron expressions with optional IANA timezones, and delivers the result back to the chat where the task was created. In this instance home the gateway state lives under `<home>/cron/`; it was empty after the test because I created no schedules. Manage, pause and inspect runs in chat or WebUI **Automations**. Missed schedules after downtime are not replayed.

**Heartbeat (the other scheduled mechanism)** is config plus a Markdown file:

```json
{
  "gateway": {
    "heartbeat": { "enabled": true, "intervalS": 1800 }
  }
}
```

with tasks under `## Active Tasks` in `HEARTBEAT.md`; it notifies only when something useful is found. **Local triggers** are the third option: create one in chat (`/trigger PR review`), then a script or CI job runs `nanobot trigger <id> "message"`.

I did not start a gateway or leave a scheduled job behind; this section is configuration-only, as requested.

---

## 6. OpenAI Codex OAuth — sign-in, headless reuse, Termux (docs only)

### How it signs in

The docs say OpenAI Codex uses OAuth, not an API key, and requires a **ChatGPT Plus or Pro** account. The command is:

```bash
nanobot provider login openai-codex --set-main
```

`--set-main` signs in and makes that provider's default model the active agent model. Credentials are account sign-in state, not `config.json` keys. `nanobot provider logout openai-codex` removes that OAuth state.

### Headless runner: can it reuse a Codex CLI `auth.json`?

**Not from the docs.** The documented headless flow is still interactive-once:

- Sign in from a local browser. If the `localhost` redirect fails to load on the remote/headless machine, copy the full URL from the browser's address bar and paste it into the WebUI dialog or CLI prompt.
- In Docker, start the container interactively with `docker run -it` for the login.
- After the token exists, it is stored in the nanobot instance's own auth area. The docs explicitly give the analogous xAI path, `~/.nanobot/auth/xai.json`; for Codex they only say logout removes "OpenAI Codex OAuth state" and do not document importing `~/.codex/auth.json`.
- So: **there is no documented "point nanobot at the Codex CLI's `auth.json`" path**. The safe plan is to run nanobot's own login once and persist its config/home (including its `auth/` directory) for later headless runs, the way a service would. Whether its token file is byte-compatible with Codex CLI's is not stated.

Confidence: **high** that direct `auth.json` reuse is undocumented/unsupported; **medium** that it is impossible (I did not inspect the source or try a sign-in, per the issue's docs-only instruction).

### Could it run on Android / Termux?

**Not as a documented path.** The package's own platform notes cover glibc Linux x64/ARM64, macOS 13+, and Windows x64; musl-based Linux such as Alpine has no supported native TUI (use classic/WebUI). There is no Termux/Android instruction. Termux uses Bionic libc, not glibc, so manylinux wheels and native dependencies (cryptography, pydantic-core, pillow, lxml, tiktoken, sigstore) would need a proot/glibc environment or local builds. Ollama's documented installs are Linux, macOS and Windows — not Android/Termux — and the tool-capable models we needed are 2–5 GB and CPU-slow. Verdict: **not practical on the phone today** (high confidence); a proot Debian experiment might install the package, but the local-model part is the real blocker.

---

## 7. Compared with the current Codex CI path

The current path is: issue → Codex in GitHub Actions → branch → draft PR → independent review. It is ephemeral, isolated to a job, code-focused, and has no long-lived service or chat attack surface.

| Dimension | Current Codex CI | nanobot |
|---|---|---|
| Job shape | One issue, one ephemeral runner, one draft PR | Long-running personal gateway/WebUI + optional chat apps |
| Strength | Clean, reviewable code changes; no persistent credentials beyond CI secrets | Chat front door, persistent memory, schedules, MCP, 15+ chat channels |
| Tool execution | Controlled by the CI job | Shell/file tools on by default, no approval in one-shot use, OS sandbox opt-in |
| Model | Codex subscription via CI auth | Local Ollama (needs 3B–7B for tools) or its own OAuth login |
| Cost | CI minutes + existing Codex auth | Install ~0.5 GB venv, ~2.5 GB Ollama, 0.5–5 GB models, plus a host, storage and updates |
| Speed here | Fast, parallel CI | One `read_file` task took 75 s on 3B CPU; write+test took 190 s on 7B |
| Risk | Draft PR review gate; no chat input | Prompt injection from chat, memory holding private data, shell access, network tools, OAuth session on a host |

**What we would actually want from it.** The chat front door, the `SOUL`/`USER`/`MEMORY`/`wiki` memory model, and the cron/heartbeat/trigger idea are genuinely useful for a personal assistant: ask a question from the phone, keep research context, get a scheduled reminder. MCP and the WebUI are also nice.

**What it would cost.** A persistent host or phone-adjacent box, a login/OAuth session (or a local model), persistent storage for config/sessions/workspace, and ongoing updates. For local models, a 3B–7B model and CPU inference is slow; a GPU or a hosted allowed sign-in would be needed for comfortable use.

**What it must not become.** A replacement for the Codex CI code path, or a service on this public repository. If trialled, run it on private infrastructure with pairing/`allowFrom`, `restrictToWorkspace: true`, a bwrap sandbox, `exec` allowlists or disabled, web tools off where not needed, and memory/workspace outside any git repo. The AGENTS.md rule still applies: no secrets, no real case data, no private code in this public repo.

---

## 8. Verdict

**TOOLBOX — confidence 80%.**

Nanobot is real, installs cleanly, answers with a local model, and its tool loop works when the model is capable enough (7B wrote valid files and ran a green test; 3B read a file correctly). It is not a **win** for our current path: the Codex CI flow is better at the job we actually run (issue → code → draft PR → review), and nanobot adds a long-lived shell-capable service, a slower local-model requirement, and a much larger attack surface.

It is not a **loser** either: the chat front door, long-term memory, schedules and MCP are worth keeping on the list for a private personal-assistant deployment. If we trial it, do it off this repository and with the safety settings above, not as a code builder.

**How sure:** 80% on the toolbox call; high confidence on the measured install/tool results; medium-high on the OAuth reuse answer (docs-only); high that Termux is not a practical path.

---

## Reproduction (no secrets)

```bash
# nanobot
python3 -m venv /tmp/opencode/nanobot-venv
. /tmp/opencode/nanobot-venv/bin/activate
python -m pip install nanobot-ai

# Ollama + one small model
curl -fsSL https://ollama.com/install.sh | sh
OLLAMA_MODELS=/tmp/opencode/ollama-home/models ollama serve &
ollama pull qwen3:0.6b

# every run used env -i (keys provably unset) and the local config above
env -i PATH="/tmp/opencode/nanobot-venv/bin:/usr/local/bin:/usr/bin:/bin" \
  HOME=/tmp/opencode/nb-home TMPDIR=/tmp/opencode/nb-tmp \
  nanobot --home /tmp/opencode/nb-home agent -m "What is 2+2? Answer in one short sentence, no tools."

# tool probe (3B): the model must be tool-capable enough for nanobot's 17 tools
env -i PATH="/tmp/opencode/nanobot-venv/bin:/usr/local/bin:/usr/bin:/bin" \
  HOME=/tmp/opencode/nb-home TMPDIR=/tmp/opencode/nb-tmp \
  nanobot agent --config /tmp/opencode/nb-home/config-llama32.json \
  --workspace /tmp/opencode/nb-workb --logs \
  -m "Use read_file to read research/prototypes/caselaw_v0/README.md, then give the exact title, step count and quote-error code."
```

## Sources

- https://github.com/HKUDS/nanobot — README, `docs/providers.md`, `docs/provider-cookbook.md`, `docs/configuration.md`, `docs/cli-reference.md`, `docs/memory.md`, `docs/automations.md`, `docs/troubleshooting.md`, `docs/deployment.md`
- https://pypi.org/project/nanobot-ai/ — package metadata (0.5.0, MIT, Python >=3.11, wheel sizes)
- https://ollama.com — installer and model library

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you. The test report is in `research/tools/NANOBOT_TEST_2026-12-09.md`; the local model server was stopped after the test, and no scheduled task or gateway was left running.
