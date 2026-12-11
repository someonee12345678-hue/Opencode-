# Tool research summary — one product picture

FOR: Micah · FROM: OpenCode · DATE: 2026-12-03
Sources: only the five tool files named in the issue (`TOOLS_A_agents.md`, `TOOLS_A2_agents.md`, `TOOLS_A3_agents.md`, `TOOLS_B_free-models-helpers.md`, `TOOLS_B2_free-models-helpers.md`). The issue says "six files" but names these five; these five are the only sources. No new web research. Nothing in those files was run, so every quality or turn-count gain here is still a hypothesis and every "works on Termux/Actions" is UNVERIFIED until tested.

---

## 1. The picture in five lines

1. Free coding agents are already good enough to add one extra builder in GitHub Actions and one real builder on the Android phone.
2. Crush is the only researched agent that natively ships an Android arm64 build; Cline, Aider, Kilo Code and Continue are the headless Actions options.
3. Free-model routers and catalogs can hide provider failures and pick live free models, but three routers solve the same problem, so we pick one.
4. The money saver is fewer paid turns: one plan, cheap execution, a free patch step and a tested provider fallback, not a new platform.
5. OpenHands, SWE-agent, MetaGPT, Roo Code, OpenResearch and ECC have useful ideas, but their full stacks overlap APCCS or need a desktop, so we copy ideas and do not install them.

---

## 2. Winners to use

**Builders**

- **Crush** — gives us a phone-native, headless one-shot agent with sessions and skills. Runs on **both** GitHub Actions (`crush run`) and Termux (Android arm64 tarball). Free models: **OpenCode Zen** (`OPENCODE_API_KEY`), **Groq** (`GROQ_API_KEY`) and any OpenAI-compatible provider. First step: install the Android arm64 tarball in Termux, set one free key, run `crush run` on a scratch file, then `crush run --continue`.
- **Cline** — gives us a second headless Actions builder with machine-readable NDJSON output. Runs on **GitHub Actions**; Termux is not found. Free models: Groq, Cerebras, Gemini, OpenRouter free models, and any OpenAI-compatible endpoint (NIM, SambaNova). OpenCode Zen is not documented. First step: `cline auth --provider openai-native --apikey $KEY --modelid <model> --baseurl <OpenAI-compatible URL>`, then `cline --yolo --json "<task>"` in a throwaway checkout.
- **Aider** — gives us a lightweight patch step that edits specific files and auto-commits. Runs on **GitHub Actions**; Termux is not found/unproven. Free models: OpenRouter free models, Gemini, Groq, DeepSeek, and any OpenAI-compatible endpoint (NIM, SambaNova). First step: one issue-sized instruction with `aider -m "<task>" --yes` in a clean branch, then let the phone runner read the diff.
- **Kilo Code** — gives us an alive MIT OpenCode fork with a headless CLI, an ARM64 build and a documented free tier. Runs on **GitHub Actions**; Termux is undocumented (try npm, then proot Debian arm64). Free models: `kilo-auto/free` Auto Free, or BYOK NVIDIA/Groq/Gemini/SambaNova; OpenCode Zen free is not verified. First step: use **BYOK free keys for private code** (not Auto Free), `npm i -g @kilocode/cli`, then `kilo run --auto --format json -m <provider/model> "<task>"`.
- **Continue** — gives us a ready headless `cn -p` fallback that already speaks NVIDIA, SambaNova and Groq. Runs on **GitHub Actions**; Termux is not found. Free models: native NVIDIA/SambaNova/Groq, Gemini, Ollama, any OpenAI-compatible. First step: pin `@continuedev/cli@2.0.0`, use a local `config.yaml` with the free providers, and run one issue through `cn -p ... --allow Write --allow Edit --allow Bash`.

**Helpers and routers**

- **freelm** — gives us env-only keys, a local `/v1` endpoint and failover on rate limits, outages and retired models. Runs on **GitHub Actions in principle**; Termux is not found. Free models: Gemini, Groq, OpenRouter, Cloudflare Workers AI, Z.AI/GLM, Cohere, Mistral, NVIDIA NIM and Kilo. First step: pin it, test Python 3.12 in Actions, then point OpenCode at `freelm serve`.
- **Free-LLM Router (nejib1/Free-LLM)** — gives us many free keys behind one local OpenAI-compatible address with automatic failover and an OpenCode setup command. Runs on **GitHub Actions in principle** (Node 18+); Termux is not found. Free models: Gemini, Groq, OpenRouter, NVIDIA NIM, Cloudflare Workers AI, Cohere, Z.AI/GLM, Kilo and Ollama. First step: test it on the phone/local lane with keys seeded from a throwaway home directory, or keep it in Actions.
- **Google AI Studio / Gemini API** — gives us a genuinely free, headless provider callable from Actions and Termux. Runs on **both** over HTTP. Free models: **Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash-Lite and Gemini 4 Hydrogen** are listed "Free of charge"; Gemini 4 Carbon, Neon and Argon are not on the Free tier. First step: make a separate Google Cloud project and key for public/synthetic text only, then try `Gemini 3.8 Flash` or `3.5 Flash-Lite` as a helper lane.
- **Superpowers** — gives us an OpenCode plugin for one plan, cheap execution, TDD and verification, which directly targets fewer paid turns. Runs **inside OpenCode**, so Actions in principle; Termux is not found. Free models: whatever OpenCode is configured with (Zen free, NIM, Groq, SambaNova, Gemini free, local). First step: pin `#v7.0.2`, add it to `opencode.json`, and start with only `writing-plans`, `executing-plans`, `test-driven-development` and `verification-before-completion`.

**Reference catalogs**

- **open-free-llm-api/awesome-freellm-apis** — gives us a daily-synced, machine-readable catalog of free base URLs, model IDs, context sizes and OpenCode configs. Runs nowhere; it is a catalog. First step: copy only the fields we need into a local `providers.csv` and record the date checked.
- **ShaikhWarsi/free-ai-tools** — gives us a maintained shortlist and cross-check for free providers. Runs nowhere; it is a catalog. First step: copy only its "Fully Free Providers" rows, verify each in its own console, and treat trial rows as one-off capacity.

---

## 3. How the winners fit together

**Main tool.** OpenCode stays the primary builder in GitHub Actions. Everything below hangs off it; none of these tools replaces it.

**Actions branch.**
- Fallback builder: **Kilo Code** first. It is the only general fallback that is alive, MIT, an OpenCode fork (same engine/config shape) and has an ARM64 build. **Cline** is the second choice. **Continue** is a pinned fallback only because its repository is frozen/read-only. These three **compete** with each other and with OpenCode; we pick Kilo first and do not run all three.
- Cheap patch step: **Aider** **complements** the builders for small, surgical edits. It **competes** with OpenCode only for those small edit tasks, so keep it as a patch step, not a replacement.
- Provider layer: **freelm** first, because it uses environment keys, gives OpenCode a local `/v1` endpoint and copies the failover idea. **Free-LLM Router** is the alternative if we want a dashboard/local phone endpoint. **freellmpool** is an idea only until its OpenCode plugin is published. These three **compete**; do not install three routers.
- Fewer-turns plugin: **Superpowers** inside OpenCode. It **competes** with ECC's skill catalogue; we pick Superpowers and copy only ECC's memory/instinct and AgentShield ideas.
- Free helper provider: **Gemini API** sits under OpenCode/Kilo/Aider/Cline/Groq-style provider configs as another free lane, especially for public/synthetic text.
- Catalogs: **open-free-llm-apis** (daily sync) and **free-ai-tools** (shortlist) **complement** everything at the provider-selection layer. They are references, not runtime dependencies.

**Phone branch (Termux).**
- **Crush** is the on-phone executor. It **competes** with OpenCode as an agent, but it is the only researched option with a native Android arm64 build and a headless `crush run`. Continue, Cline, Aider and freelm have no Termux claim, so they do not take this slot.
- The existing phone runner still owns merges, patch application, app builds and the self-driving card lane; Crush is an added executor, not a replacement.
- Sessions and skills are the budget win: reuse a plan or a skill instead of paying for the same reasoning again.

**Research/library branch.**
- **OpenResearch** is an idea source only: copy its literature skill and paper-to-experiment memory fields; do not install the desktop app on the phone.
- The research library stays the source of truth for cards.

**Dependencies to respect.**
- All keys come from environment variables or Actions secrets; never from committed files.
- Crush needs the Android arm64 tarball installed under Termux's `$PREFIX`.
- Superpowers needs OpenCode 2.0.4+ and a pinned `#v7.0.2`.
- Kilo no longer reads `.opencode` config; put config in `~/.config/kilo/kilo.json` or `KILO_CONFIG_CONTENT`.
- freelm needs Python 3.9+ or Node 20+; Free-LLM Router needs Node 18+.
- Gemini Free-tier content is used to improve Google's products, so keep it to public/synthetic text and a separate project.
- Kilo Auto Free may log prompts and route to NVIDIA free endpoints, so use BYOK keys for private code.

---

## 4. Ideas for the toolbox library

Tools that cannot run in this pipeline, with the concept worth copying. One line each.

- **OpenHands** — memory condenser, LLM profiles with mid-conversation switching, and an issue-to-PR automation blueprint → **APCCS**.
- **SWE-agent (mini-SWE-agent)** — a roughly 100-line, bash-only, linear agent loop that is cheap to audit and good for model comparisons → **APCCS**.
- **MetaGPT** — one planning pass that produces a fixed one-page artifact (story, file list, API, test plan) before coding → **APCCS**.
- **Roo Code** — per-mode model routing and Orchestrator/"Boomerang" delegation to cut paid turns → **APCCS**.
- **freecode.sh** — sponsor-funded free inference with a daily allowance reset as a separate free lane → **APCCS**.
- **DeepAI Code** — "unmetered model first" routing so easy tasks never spend quota → **APCCS**.
- **JDoodle** — disposable one-script remote sandbox returning stdout/stderr/CPU/memory/exit status → **UCLRCDE**.
- **OpenResearch** — a literature skill plus paper-to-experiment memory fields (hypotheses and run evidence) → **UCLRCDE**.
- **ECC** — AgentShield scanning of prompts/hooks/config for secrets and permissions, plus memory/instinct persistence → **APCCS**.
- **freellmpool** — `capacity status`, `providers health` and local per-day usage as a provider ledger → **APCCS**.
- **mvalentsev/awesome-free-ai-coding** — probe every free offer twice a week and date every row → **APCCS**.

---

## 5. Losers

Tools that add nothing we lack. One line each, with the reason.

- **Tabby** — a desktop/GPU completion server with no headless issue-fixing and no arm64/Android build; our research library and OpenCode already provide context.
- **Zed** — a desktop GUI with no headless or Termux path; its ACP host/agent split is already what OpenCode provides.

---

## 6. Blockers and solutions

Every blocker named in the five files, with the solution each file proposes.

**Builders**

- **Cline**
  - Termux support unproven → try the Linux arm64 binary in Termux/proot; otherwise run Cline only in Actions.
  - Default model is a paid Claude → configure the provider with `cline auth ... --baseurl` and pass `-P`/`-m` explicitly.
  - Free models may not follow tool/edit formats → test one small issue with DeepSeek or Groq; keep OpenCode primary.
  - `--yolo` auto-approves tools → run only in a throwaway checkout with a branch-scoped token.
  - A second agent adds maintenance → adopt only as a fallback behind the OpenCode runner.
- **OpenHands**
  - Heavy self-host (Node 24, `uv`, Docker) → do not self-host; copy the condenser/profile/automation designs.
  - CLI is unmaintained → use the active SDK if code is needed, or treat the CLI as reference.
  - No Termux path → keep the phone runner as-is.
  - Free models may be too weak for its agent loop → use only the ideas, or keep tasks tiny with a strong free model.
  - Overlaps APCCS → adopt ideas, not the stack.
- **Aider**
  - Weak models may return code but fail valid edits → test DeepSeek or a strong free Groq model on one small task; keep OpenCode for multi-file work.
  - Auto-commit can commit a dirty tree → use a clean checkout, `--no-dirty-commits`, or `--no-auto-commits`.
  - Termux dependencies unproven → try `pip` in proot; otherwise run only in Actions.
  - No NDJSON event stream → parse the git diff and exit code, not console text.
  - Project is quiet → pin the version and test before depending on it.
- **Kilo Code**
  - Default path is a Kilo account with credits → use Auto Free or BYOK with the free keys we already have.
  - Auto Free may log prompts and route to NVIDIA trial endpoints → do not send private APCCS/UCLRCDE code through it; use BYOK NVIDIA/Groq/SambaNova or local models.
  - Kilo no longer reads `.opencode` config → place config in `~/.config/kilo/kilo.json` or `KILO_CONFIG_CONTENT`; keep `{env:...}` references in trusted global config.
  - Termux is undocumented → try `npm i -g @kilocode/cli` first; if native modules fail, use `proot-distro` Debian arm64 with the Linux ARM64 binary; otherwise keep it in Actions.
  - `--auto` auto-approves permissions → run in a throwaway checkout with least privilege and explicit deny rules; never on the phone runner that holds the merge token.
  - Free models are rate-limited → use the same provider-fallback pattern and switch with `kilo models`/`/models`.
- **Continue**
  - Frozen/read-only repo → pin `@continuedev/cli@2.0.0` (or vendor it), use it only as a fallback, and do not build new features on it.
  - Headless mode drops tools that need approval → pass `--allow Write --allow Edit --allow Bash` (or narrower) and run only inside the disposable checkout.
  - The Actions walkthrough uses a paid `CONTINUE_API_KEY` → skip `cn login` and the hosted key; use a local `config.yaml` with free providers and environment keys.
  - Free models differ in function-calling → test the chosen model with a one-file edit and keep a model that tool-calls reliably.
- **Crush**
  - FSL license → use it internally, pin a release, and do not build a competing product from it; each release becomes MIT after two years.
  - Metrics are on by default → set `CRUSH_DISABLE_METRICS=1` and `DO_NOT_TRACK=1`.
  - Non-interactive setup needs provider config → write a `crushrc`/config outside the checkout using `$VARIABLES`; never commit a key.
  - Permissions and `--yolo` → allow only the tools needed (`permissions allow view edit bash`, narrower if possible); avoid blanket `--yolo` in CI.
  - Android packaging is a tarball, not a store app → install in Termux's `$PREFIX`, verify `crush run --help` and a one-file edit; still unverified.
- **SWE-agent**
  - SWE-agent itself is heavier and superseded → use `mini-swe-agent` or copy its loop; do not adopt the old tool interface.
  - Free models may not support function calling → set `agent.tools.parse_function.type: thought_action`.
  - Default cost and input-token checks reject custom models → set `per_instance_cost_limit: 0`, `total_cost_limit: 0`, and a non-null `max_input_tokens`.
  - Docker sandbox is heavy on a phone → use mini's local/subprocess environment in a throwaway checkout; keep real builds in Actions.
- **MetaGPT**
  - Generates a fresh repo, not edits ours → use it only for greenfield prototypes; copy the planning artifact into a skill.
  - Heavy runtime → not for Termux; if tried, run in Actions with a pinned Python.
  - Multi-agent calls cost turns → collapse the roles into one planning prompt with a strict output schema and cap steps.
  - Free-model JSON reliability → use `repair_llm_output: true`, keep the schema small, and test the model first.
- **Roo Code**
  - Shut down and archived → use the live fork ZooCode or Cline; keep Roo as a design reference.
  - IDE-only, no headless mode → run VS Code/code-server on a helper machine, or copy the mode/orchestrator design.
  - No Termux/Android path → do not run it on the phone; use Cline's CLI/SDK or our own runner.
  - Frozen docs and no security updates → use a live fork for code; read Roo's docs for concepts only.
  - Free keys still depend on provider terms → use BYOK free keys or local models and check each provider's data policy.
- **Tabby**
  - No headless issue-fixing → keep it for IDE autocomplete only and do not put it in the build pipeline.
  - No arm64/Android build found → a server or cross-build is not worth it for our lane.
  - GPU expectation → a CPU build exists but would be slow, and worse on a phone.
  - License split → if ever used, stay inside the Apache-2.0 core and avoid `ee/`.

**Free-model helpers and catalogs**

- **free-ai-tools** — snapshot with dead entries → verify each shortlisted provider in its own console and record the check date. "Free" and "trial credit" mixed → copy only the "Fully Free Providers" rows. Some providers need phone verification or a card → start with existing accounts and add nothing that needs a new card. It is a list, not an integration → turn chosen rows into a small provider table with model, limit, auth and data policy.
- **freecode.sh** — no Linux arm64/Termux → use the web app on Android and do not put it in Actions. No API or headless mode → use it as a manual fallback and copy the sponsor-funded daily-allowance idea. Proprietary service and data processing → keep secrets, client material and privileged legal text out. Daily allowance can run out → reserve it for small tasks.
- **DeepAI Code** — no Android/Termux or headless mode → use it only on a desktop if one appears, or copy the unmetered-pool routing idea. The free 250 Theos/day is quickly spent → stay on the 11 unmetered models for routine work. Connecting ChatGPT/Claude would consume those plans → do not connect the 91%-used ChatGPT/Codex account. Ads and code are sent to models → no secrets or privileged legal text.
- **Google AI Studio / Gemini API** — age requirement 18+ with possible ID/age verification → correct the birthday and use the Android phone for QR verification; a Workspace admin must mark the account 18+ if that applies. Free-tier content is used to improve Google's products → use a separate project/key for public/synthetic text only and never send client or privileged legal material. Frontier Gemini 4 models are not free → use free Flash/Flash-Lite/Hydrogen for low-risk work. Per-project quotas and 429s → one project per pipeline, exponential backoff, and a fallback chain. API-key handling → store keys in Actions secrets or Termux environment variables, never in the repo or logs.
- **JDoodle** — free API credit count is unpublished → check the API docs/console or support before designing around it and keep it out of the critical path. One script per run, no repo checkout → use it only for snippet smoke tests. JDoodle AI is not headless → treat it as a manual phone tool. API key and client secret must be stored → use secrets/environment variables. It can duplicate the phone → adopt it only for a language/toolchain the phone genuinely lacks.
- **awesome-freellm-apis** — catalog data can lag and the README and repo description already disagree → treat every entry as a candidate, test it with the real key, and record the date. It is a website/README, not an offline API → copy the fields into a local `providers.csv`.
- **Free-LLM Router** — it stores keys in `~/.free-llm/config.json` → use it on the phone/local lane, or seed the config from secrets in a throwaway home directory and delete it after the run. No Android/Termux statement → test `node`/`npx` in Termux; otherwise keep it in Actions and use `freelm` on the phone. Prompts pass through the selected provider → do not send legal-client data through free providers.
- **mvalentsev/awesome-free-ai-coding** — free offers change or require a card (SambaNova is the example) → probe with the key the runner will actually use and keep the previous working model as fallback. Probe results are not a guarantee for our IP or phone → use the catalog to shortlist, then test one request per provider from the real runner.
- **freelm** — one Python runtime dependency and Node 20+ → pin the version and test Python 3.12 in Actions first, then Termux. No SambaNova route in its list → keep SambaNova in the runner's own ladder or verify its `/v1` base URL and model. Keyless routes may log prompts → use them only for non-sensitive tests.
- **freellmpool** — OpenCode npm packages are unpublished → do not depend on it yet; copy only the health/capacity ideas. Release/commit dates are old → run `providers health` before trusting it and keep a pinned fallback list. Keyless routes may be logged and are low-limit → use them only for non-sensitive smoke tests.

**Desktop and plugin tools**

- **Zed** — desktop GUI with Vulkan/glibc and Micah is phone-only → do not install; copy the ACP host/agent split if a phone UI is ever built. Zed-hosted AI is paid → if a desktop is available, run OpenCode as the ACP External Agent with the free config.
- **OpenResearch** — desktop/glibc and phone-only → try only `orx install-skills --agent opencode` on a Linux helper or in Actions, or copy the literature prompt into an OpenCode skill. It needs an account for managed compute and analytics are on → work locally with no account and run `orx telemetry off`. Its memory store is separate from our `cards/` + `status.csv` → make it write cards in `CARD_TEMPLATE.md` format and commit through a normal PR.
- **Superpowers** — needs OpenCode 2.0.4+ and may be pinned in a lockfile/cache → pin `#v7.0.2`, clear the package cache if an update is missed, and verify with `opencode run --print-logs`. Mandatory workflows can fire on small tasks → start with only `writing-plans`, `executing-plans`, TDD and verification; skip `brainstorming` when a spec exists. No Termux claim → trial in Actions first.
- **ECC** — full install is heavy and the OpenCode adapter is beta → use `--profile minimal --target opencode` first and measure context/turn count. 328 skills can bloat the prompt → copy only `memory-persistence`, `continuous-learning-v2`/instinct and `security-scan` concepts. Hooks may need Bash/Python and Termux is not claimed → run the trial in Actions and keep the phone on plain OpenCode plus a few local skills.

---

## 7. What we'd build first

At most five steps, smallest first.

1. **Write the provider table** — a short text block with provider, free limit (only as written in these files), auth method and data rule; date every row and keep it for the next research note. **DeepSeek chat** drafts it.
2. **Turn on Superpowers in OpenCode** — pin `#v7.0.2`, enable only `writing-plans`, `executing-plans`, `test-driven-development` and `verification-before-completion`, then run one small issue and count the turns. **OpenCode** does this.
3. **Install Crush on the phone** — Android arm64 tarball in Termux, one free key, `crush run` on a scratch file, then `crush run --continue` to prove the session survives. **Muse** (phone runner) does this.
4. **Test one free-model router in Actions** — `freelm` with environment keys behind a local `/v1`, then a 429/500/timeout check; keep the existing provider ladder until it passes. **OpenCode** does this.
5. **Trial one fallback builder on a real issue** — Kilo Code with BYOK free keys, one small issue, one draft PR, while OpenCode stays primary. **OpenCode** does this.

---

## 8. Free models found

Only what the five files actually say. "Not stated" means the files give no number; nothing here is guessed.

| Provider | Free limit (as written in the files) | How to use it |
|---|---|---|
| **OpenCode Zen** | Free models catalogued: MiniMax M2.5 Free, MiMo V2, Nemotron 3 Super Free, DeepSeek V4 Free, Trinity Large Preview Free. No numeric limit in the files. | OpenCode (primary) and Crush via `OPENCODE_API_KEY`. |
| **NVIDIA NIM** | Listed as free access / free keys. No numeric limit in the files. | Native provider in Continue/Kilo, or any OpenAI-compatible endpoint in Cline/Aider/Crush. |
| **Groq** | Listed as free access / free keys. No numeric limit in the files. | `GROQ_API_KEY`; native in Crush/Continue/Kilo, OpenAI-compatible in Cline/Aider. |
| **Google Gemini API** | Free tier lists Gemini 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite and 4 Hydrogen as "Free of charge"; Gemini 4 Carbon, Neon and Argon are not on the Free tier. Quotas are per project, RPD resets at midnight Pacific, and per-model limits vary in AI Studio. Free-tier content is used to improve Google's products. | HTTP API from both Actions and Termux; use a separate project/key for public/synthetic text. |
| **SambaNova** | **UNVERIFIED.** One catalog lists it as trial credit ($5, 3 months), and another records it as delisted on 2026-09-23 because the console requires a payment method and purchased credits; new-account free activation is unconfirmed. | Keep it in our own ladder only after testing Micah's existing key and `/v1` base URL. |
| **Kilo Auto Free** | `kilo-auto/free` is a Kilo-provided free tier that routes to the best available free models; docs warn it may route to NVIDIA free endpoints. No numeric limit in the files. | Kilo CLI, but not for private code; use BYOK for private repositories. |
| **freecode.sh** | Guest: one browser trial project with up to three prompts. Signed in: a personal daily allowance that resets at midnight UTC; prompt count varies with task size. Default model DeepSeek 4.1 10-17, second model Gemini 3.8 Flash, both $0 to the user. | Web app on Android as a manual fallback; no API or headless mode. |
| **DeepAI Code** | Free account: up to 250 Theos/day; Pro adds 200 Theos/day; unused Theos do not carry over. 11 of 28 models are unmetered. | Desktop GUI only (including Linux arm64), not Termux or Actions. |
| **Other catalogued providers** (Cerebras, Cloudflare Workers AI, Mistral, Z.ai/GLM, Cohere, OpenRouter free models) | Listed as free access in the catalogs; no numeric limits in the files. | Treat as candidates only; test the key we will actually use and record the date. |

---

## 6 Dec additions

From `TOOLS_F_2026-12-07_itsaplan-agentes-freehand.md` (checked 2026-12-07; nothing run). Verdicts: itsaplan **toolbox**, agentes.chat **toolbox**, Freehand **win — copy the idea**. None replaces the current stack.

- **itsaplan — external-agent runner** — poll a run queue, run one of several coding CLIs (including opencode and GitHub Copilot CLI), report the result and keep the session → **APCCS** queue and panel.
- **itsaplan — signed agent endpoint** — send each task to an HTTPS worker with an HMAC-SHA256 signature, so a cloud runner needs no polling → **APCCS** dispatch and #202.
- **itsaplan — per-run cost ledger** — tokens and cost for every run, by agent, project and model, plus a small MCP tool catalog that cuts tool-definition tokens → **APCCS** cost caps.
- **agentes.chat — budget before every call** — check an agent's monthly budget before the model call, not after → **APCCS** child-panel cost caps.
- **agentes.chat — approval cards** — merge, deploy and sensitive actions wait for one person's approval and run once, exactly as approved → **APCCS** merge gate (#199).
- **agentes.chat — router and event routines** — code picks up to four candidate agents (or none), and an agent can run on a GitHub PR event or a schedule → **APCCS** swarm and dispatch (#201).
- **Freehand — disk-first document context** — convert PDFs to text on disk, grep only the needed lines, and keep the whole filing out of the prompt → **UCLRCDE** document and quote stages.
- **Freehand — model-managed context, timeouts and meter** — let the model prune its own history, set each command's timeout, and see context, tokens, cost and time every turn → **APCCS** and **UCLRCDE** cost/context accounting.
- **Freehand — harness, not a free-lane builder** — MIT and headless, but the paper says lower-tier models lose; treat it as an idea source and keep OpenCode primary on free models → **APCCS**.

**Post-transformer models** (from `research/models/POST_TRANSFORMER_2026-12.md`, checked 2026-12-07; nothing run). None replaces the stack; OLMo micro is the only one worth a reading trial.

- **OLMo micro (Ai2)** — Apache-2.0 275M–2.7B hybrid (4:1 Gated DeltaNet:attention), 64K context, 1.55 GiB context memory at 64K, fully open data and 1,707 checkpoints → **UCLRCDE** cheap long-document reader trial and **APCCS** local server.
- **NCM (Hazy Research)** — MIT coarse-to-fine parallel generation, 9–31× faster than diffusion baselines, but task-specific checkpoints with no long-context or instruction evidence → **toolbox idea** (parallel decoding), not a reader.
- **Mamba / Mamba-2 (state-spaces)** — Apache-2.0 linear-time SSM, 5× throughput and fixed state, but documented **worse** at copying and recall from context → **toolbox idea** (cheap streaming), not exact quotes.
- **Jamba / Titans / RetNet / Based / JRT** — relatives worth watching (Mamba+attention, neural memory, linear-time recall fixes); not trialled and no open checkpoint chosen yet → **APCCS/UCLRCDE** watch list.

## 8 Dec additions

From `TOOLS_G2_2026-12-08_decision-models-free-models.md` (checked 2026-12-09; corrected 2026-12-10; nothing run). Verdicts: Perplexity Decider **win**, FreeLLMAPI **win**, Karpo, the Jev explainer, the KDnuggets list and Gemini Deep Research **toolbox**. The three directory links (OpenRouter free-models collection, rezolve and pinggy JEV alternatives) are **directory → inventory #278**.

- **Perplexity Decider V1.3 (open weights; free hosted route) — typed decision model** — text+image in, typed Choice/Score/Noul decisions out with calibrated probabilities; access-gated Apache-2.0 weights enable a GPU self-host, while the hosted OpenRouter Decisions API route is free with 262k context → **UCLRCDE** step 4 keep/drop and **APCCS** action/merge/issue gating; certify on our own labels first.
- **FreeLLMAPI — free-tier router** — MIT, self-hosted, 87 free providers behind one OpenAI-compatible `/v1` with automatic failover and per-key RPM/RPD/TPM/TPD caps, ~40 MB idle, Termux guide → **APCCS** free lane and **UCLRCDE** public/synthetic text; not for real case text on free tiers.
- **Karpo Decision 31B — open-weight decision model** — Apache-2.0 Gemma 4 fine-tune, 31B model in a 0.8B–31B family, one forward pass over typed questions; 31B needs 62.5 GB and a GPU → **local-server plan** and **UCLRCDE** step 4 with the small variants.
- **Jev explainer — route-then-write pattern** — a decision model checks a typed property (grounding, authorization, label) while the LLM writes; confidence is concentration, not correctness; set thresholds from labelled data → **UCLRCDE** step 4/7 pre-gate and **APCCS** gating.
- **KDnuggets decision-model list — reading list** — 10 repos; follow **vLLM Semantic Router** (Apache-2.0, learned routing, compare with #227) and **Decision Index** (MIT calibration benchmark, reference only — not our certification).
- **Gemini Deep Research — public-research agent** — preview, Interactions API, plans/executes/synthesizes cited web reports with Google Search/URL Context/Code Execution/MCP/File Search → **harvest/tools-research** drafting only; not A2AJ search or exact-quote extraction.
- **Decision models as a category — new** — none of these replace the seven-step pipeline; they add a cheap, typed, auditable label step. Keep the cross-company critic for step 7 and do not treat a decision model's 1.0 confidence as proof.

---

## 8 Dec additions

From `TOOLS_G1_2026-12-08_routing.md` (checked 2026-12-09; nothing run). This is group G1 of 7 of Micah's 8 Dec list — model routing and switching, judged against #201 / PR #227 (tier switching), #192 / PR #229 (tier certification), `CASELAW_COST_2026-12.md` / PR #223 (costs) and the planned child panel with cost caps. Verdicts: OmniRoute **win**, LLMRouter **win**, the rest toolbox or loser. None replaces OpenCode as the builder.

- **cheaper-inference/OmniRoute — one phone-first gateway** — put the provider free tiers behind one `/v1` with quota-aware fallback, a 4-tier cascade (Subscription → API → Cheap → Free) and a live quota ledger; runs on Termux with no root and Docker arm64 → **APCCS** provider layer and **UCLRCDE** cheap lane. Consolidate: use it *instead of* adding a third router beside freelm / Free-LLM Router. Turn prompt compression off for case-law text.
- **ulab-uiuc/LLMRouter — routing library + zero-cost benchmark** — 16+ learned routers (KNN, SVM, MLP, matrix-factorization, Elo, graph, cost-aware RACER, agentic) and xRouteBench, which replays pre-recorded model runs so a local sweep costs nothing; free NVIDIA keys and `--route-only` → **APCCS** #201 policy choice and **UCLRCDE** per-step tier choice.
- **lm-sys/RouteLLM — calibrated strong/weak threshold** — route simpler queries to a cheaper model using a learned difficulty score and a calibrated cost threshold → **APCCS** and **UCLRCDE** tier decision. Stale (last commit 2024-08-10): copy the idea, do not pin the code.
- **aurelio-labs/semantic-router — confidence `Chain` fall-through** — a local, keyless semantic decision layer that escalates to the slow tier only when it is unsure → **APCCS** router/dispatch and **UCLRCDE** step gating.
- **vllm-project/semantic-router — hallucination signal for step 7** — a programmable model/compute gateway with a built-in hallucination detector and an OpenCode auto-mode bridge → **APCCS** gateway and **UCLRCDE** verifier signal (not the different-company critic). Busy alpha: 715 open issues.
- **hashkanna/darwin-router — guarded judge-writeback loop** — route → judge → write the judged query back as an exemplar, with poisoning guards and a frozen holdout, so the router improves online → **APCCS** #201. **No licence: borrow the idea, not the code.**
- **BlockRunAI/ClawRouter — local 15-dimension tier classifier** — score each request locally into SIMPLE/MEDIUM/COMPLEX/REASONING plus a task shape, with 9 free no-signup models → **APCCS** #201 degradation/tier math. Use the classifier, not the crypto payment path.
- **yenanjing/awesome-model-routing — routing shortlist** — 139 routing repos across 8 categories, updated daily → selection reference only.

**Losers (one line each).** **OpenCSGs/semantic-router** — a 2-star Go learned router that duplicates LLMRouter's learned-pairwise idea with no releases. **zooblastlbz/SemanticRouting** — text-to-image diffusion routing, a name collision with nothing for us.

---

## 8 Dec additions

From `QWEN_DEEPSEEK_2026-12.md` (checked 2026-12-09; nothing run). Qwen verdicts: **manual chat fallback only**, **local Apache-2.0 weights = toolbox**, **Qwen4-Max = paid, not the plan**. Full sources and quotes in that file.

- **Qwen4-35B-A3B — open-weight builder helper** — 35B/3B active, 1M context, **Apache 2.0**, runs on a 16 GB desktop (not a 16 GB phone at 4-bit ~18–20 GB) → **APCCS** free local writer/reviewer lane.
- **Qwen3.5-4B / 8B — phone-sized Qwen** — Apache 2.0, ~2.4–5 GB at 4-bit, ~5–8 tok/s on the phone; good for snippets, tests and regex, **not** multi-file PRs → **APCCS** cheap pre-filter.
- **chat.qwen.ai — third Folder Agent chat** — free but **caps unpublished**; detect the published limit strings (`N chats remaining today`, `credits/day limit`, the four "limit reached" sentences); ~2–4 days to wire → **APCCS** chat #3, **manual only**.
- **Qwen terms — the blocker** — the ToS bans "using bots to access the Service" and "automated or programmatic means", and limits the service to "private and non-commercial use". Stronger than DeepSeek's terms → **do not automate** the Qwen chat; use local weights for automation.
- **Qwen API — 90-day trial only free route** — 1M tokens per model, 90 days, Singapore; then paid (Qwen4-Max $1.50/$4.50 per MTok). No free Qwen on OpenRouter or OpenCode Zen → **APCCS** fallback lane, not primary.
- **DeepSeek + Qwen pairing** — Qwen local writes / DeepSeek V4.1 Flash Free reviews; or DeepSeek writes / Qwen local reviews as the **different-company second reviewer**; cascade Qwen local → DeepSeek free → DeepSeek V4 Pro paid → **APCCS** #201 cascade and auto-merge lane.
- **Data rule** — "builder code only, never family-law text" is **necessary but not sufficient** for the Qwen chat (bots banned, trains by default); it **is** sufficient for local Apache-2.0 weights or a ZDR API workspace → **APCCS** and **UCLRCDE** guard.

---

## 9 Dec additions

From `TOOLS_G8_2026-12-09_uber-agent-skills.md` (checked 2026-12-10; nothing run). One vendor post, no code or licence; verdict **WIN — copy the playbook**. The ideas are re-implementable, the text is not. Full quotes and numbers in that file.

- **Uber — 5% golden / 80% trajectory / 15% author-judged eval split** — fixed-input golden cases with tool mocks, most prompts graded on *trajectory* (right skills/tools in the right order), a few author-created; passing 70–90% is more useful than 100% → **UCLRCDE** #229 eval harness.
- **Uber — ablation with a blind judge** — replay real prompts once with a skill/prompt and once without, let a blind judge pick the better answer; also test removing words. A warehouse skill won 87% of comparisons and cut 13% tool calls, 6× tool errors, 31% time → **UCLRCDE** step/prompt change tests.
- **Uber — cost per invocation from telemetry snapshots** — subtract session-total before and after a skill call, sum per day, divide by calls; then measure each cost lever: worker on a cheaper model with a bounded summary (tracing skill −46%), run-script-at-load (−32% / four turns→three) → **UCLRCDE** per-step cost, **APCCS** child-panel caps.
- **Uber — Code Mode: use code over LLMs** — deterministic flows become one script that reads only the rows it needs, avoiding 50k–70k tokens of MCP tool definitions; block `.mcp.json` in skills and publish shared script packages → **APCCS** context/token savings.
- **Uber — three-stage skill load + Domain/Core/Always-on tiers** — name+description (~100 tokens) always, body (<500 lines) on run, scripts/files on demand; a small always-on set for everyone → **APCCS** skill packs and `AGENTS.md` layering.
- **Uber — `aifx` additive config layering** — company → team → repo → working dir → user → local; later layers add plugins, never remove them; one CLI installs skills across Claude Code, Codex and OpenCode → **APCCS** config composition.
- **Uber — `log-papercut` self-filed bugs** — an always-on skill lets an agent file a structured report (tried / expected / actual / fix) when it hits friction, grouped on one dashboard; thousands filed in three months → **APCCS** builder self-filing (same idea as the harvest/card lanes).
- **Uber — "what's next" watch list** — A/B testing skills, per-model skill compiling, trace indexing, skill recommendations, a task router; named as an open problem, so treat as unproven → **APCCS** watch list only.

From `TOOLS_G9_2026-12-09_evaluator-optimizer-a.md` (checked 2026-12-10; nothing run). Group G9a, the seven code/tutorial links on the evaluator-optimizer loop (one model writes, another grades, writer revises). Verdicts: two **win**, four **toolbox**, one **loser**. Full sources, quotes and per-link checks in that file. The two topic pages from the same list are directories → inventory #278.

- **mcp-agent `EvaluatorOptimizerLLM` (Apache-2.0) — typed, keep-best refinement loop** — typed `EvaluationResult` (`rating` POOR/FAIR/GOOD/EXCELLENT, feedback, `needs_improvement`, `focus_areas`), `min_rating` default GOOD, `max_refinements` default 3, per-attempt history, token tracking, and it returns the **best-graded** response, not the last → **APCCS** review→fix round and **UCLRCDE** step 7 critic wrapper; use a different provider and pin a commit (last commit 2026-01-25).
- **DeepSeek self-optimizing-plugin — deterministic evaluator + marked-region rewrite** — a solver runs, **tests** judge (not an LLM), and only the optimizer calls the model to rewrite "only the lines between `<SOLVE_BODY_BEGIN>` / `<SOLVE_BODY_END>`"; ships a keyless smoke test and asks for per-round edit budgets → **APCCS** fix round and **UCLRCDE** step 7: make CI/tests the grader of record so the writer cannot game the critic.
- **AWS evaluator-optimizer template — clean stop-rule API** — Apache-2.0 Strands/LangGraph template with `threshold` (1–5, default 4), `max_iterations` (default 3), a caller `criteria` string, and a response carrying `score` and `iterations` → copy into the **APCCS** fix round log so each loop says why it stopped; do not deploy Bedrock.
- **Cloudflare evaluator-optimiser — small drafts, one big rewrite** — MIT Cloudflare Workflow where an 8B model drafts **and** evaluates and a 70B model rewrites **once** if `needsRevision` → **UCLRCDE** step 6 and the **APCCS** fix round cost split; it is a one-revision ceiling, not a true loop.
- **Anthropic cookbook evaluator_optimizer — readable baseline** — MIT notebook with a `PASS/FAIL` XML gate and "reflect on previous attempts" memory, but writer and critic are the same model and the loop is `while True` with no cap → copy the gate and reflection prompt into **APCCS**/**UCLRCDE**, keep our one-round cap and different-company critic.
- **Spring AI evaluator-optimizer — dormant, no licence** — 1-star Spring/Gemini tutorial (last push 2025-06-22) with a Writer + Editor persona loop and a hard "80-word limit"; borrow only the idea of a hard, measurable rubric, not the code.
- **Azure Logic Apps evaluator-optimizer — course page** — Microsoft tutorial with no code licence and Azure-only agents; keep only the "design for convergence / stop when improvement is minimal" line as an optional guard on the **APCCS** fix round.

From `TOOLS_G10_2026-12-09_evaluator-optimizer-b.md` (checked 2026-12-11; nothing run). Group G10b, the five remaining evaluator-optimizer links. Verdicts: three **win**, one **toolbox**, one **loser**. Full sources, quotes and per-link checks in that file.

- **Future AGI — held-out "Epoch" gate + budget controls** — Apache-2.0 core, free/self-hostable platform where a fix is tried as a full run, "a fix that breaks a passing case is rejected", and the winner is proved on "cases it never saw"; hosted `ee/` is enterprise, so copy the rule or self-host → **UCLRCDE #229** held-out regression gate and **APCCS** one-fix-round "re-run the passing cases"; spend caps for the child panel.
- **future-agi/agent-opt (Apache-2.0, archived) — offline prompt optimizer** — six real algorithms (Random, Bayesian/Optuna, ProTeGi, Meta-Prompt, PromptWizard, GEPA) over any LiteLLM model and metric, early stopping, `pip install agent-opt`; repo archived 2026-09-29, so pin or fork → tune the **UCLRCDE** step-6/7 and **APCCS** review prompts against the #229 fixtures, with a holdout.
- **awesome-copilot `agentic-eval` skill (MIT) — ready evaluator-optimizer skill** — 6 KB `SKILL.md` with reflection, evaluator-optimizer (`score_threshold` 0.8, `max_iterations` 3) and test-driven reflection, plus a 3–5 iteration cap, convergence check and log-history checklist; same-model critic, no anti-gaming → install as an **APCCS** builder skill, copy the checklist into **UCLRCDE** step 7; keep our different-company critic and deterministic CI.
- **Anshu-17 LangGraph evaluator-optimizer (loser)** — 0-star, 0-fork, no-licence tutorial; a Gemini joke writer/grader with a `"funny"`/`"not funny"` Pydantic schema, no iteration cap and the same model on both sides; duplicates G9a's Anthropic notebook and mcp-agent → borrow nothing but the typed-schema idea.
- **robinjose911 `agentic-handbook` (MIT) — rubric gate + score ledger + hard budget cap** — offline, keyless evaluator-optimizer example with a **0.85 gate**, **4-round cap**, score climb 0.55→0.72→0.88, `trace.jsonl`/`eval-report.json`/`receipt.json`; chapter 13 lists judge length/position/sycophancy bias and says pair the judge with code assertions and multiple judges; chapter 15 says put a hard USD/token/step cap before each step → **UCLRCDE #229** and step 7; **APCCS** child-panel budget and #227 L0–L4 autonomy ladder. Tiny repo (1 star): copy, do not depend.

---

## How to read this on the phone

- Start with section 1, then section 7. Those two are the product picture and the next moves.
- Use section 2 only when wiring a specific tool.
- Section 3 tells you what competes, so you do not install two tools for one job.
- Section 6 is the troubleshooting list; search the tool name.
- **Everything here is UNTESTED** until a real run produces a receipt. No new paid account is needed for any step above.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. When the draft pull request appears, review it and merge only if you agree.
