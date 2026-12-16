# SOLUTIONS R2 — APCCS memory, screens, install, storage and research

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: the APCCS panel around the builder — memory that survives switching AIs, log viewer, prior-art check, the phone-first Mission Control, the later flow editor and voice, the one-zip install and project switcher, SQLite management, fresh-phone recovery / server-down offline, secret-free Owner-only key entry, and the kid profile.

This is **research batch R2**. The inputs are `gh issue view 327` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo, one PR) and the scope line for this batch: APCCS features 3, 5, 6, 7; D16, D17, D18; N10, N11; phone-first PWA dashboards, log viewers, flow editors, voice/wake word, prior-art search, fresh-phone recovery, SQLite/DB management.

**How this was checked.** Every repository named below was opened through the GitHub REST API on **2026-12-11**: `https://api.github.com/repos/<owner>/<repo>` for metadata and `/readme` (raw) for the claims. `pushed_at`, stars and licence in the tables are that day's API values. **Nothing was installed, run, or paid for.** 42 repositories were checked; each one, picked or not, is in `REPO_LEDGER_2026-12.csv` with the API URL.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only**. No licence, or a source-available licence, = **idea only**. CC0 = permissive, but treated as a reference unless the code is small.

**One-line answer.** Build the panel from **Gentleman-Programming/engram** + **rohitg00/agentmemory** for central memory, **logdyhq/logdy-core** for the log viewer, **r14dd/patent** for prior-art, **howznguyen/nookdeck** + **lissy93/dashy** for the phone Mission Control idea, **alphacep/vosk-api** for offline voice, **dophq/dopbase** + **getsotto/sotto** for Owner-only secrets, and copy the kid-profile idea from **S1C1C1/Open-Screen-Time-AOSP** + **CrazyDubya/kidverse** because no mature licensed kid panel exists. Reuse only MIT/Apache code; GPL, NOASSERTION and no-licence stay ideas.

## Summary table

| # | Need | Best pick | Honest decision |
|---|---|---|---|
| R2-1 | Central memory that survives switching AIs (APCCS-3, D16) | `engram` + `agentmemory` | **reuse code** (MIT/Apache); `cognee`/`MemOS` toolbox |
| R2-2 | Log viewer for rulings ledger and builder logs (APCCS-3) | `logdy-core` | **reuse code** (Apache-2.0) |
| R2-3 | Prior-art / "has this been made before?" (APCCS-5) | `r14dd/patent` | **reuse code** (MIT/Apache-2.0) |
| R2-4 | Phone-first PWA Mission Control (APCCS-6, D17) | `nookdeck` idea + `dashy` shell | **copy idea** + **toolbox** |
| R2-5 | n8n-style flow editor, later (APCCS-6) | `vyuh_node_flow` | **toolbox** (later) |
| R2-6 | Voice / wake word, later (APCCS-6) | `vosk-api` + Echo on-device idea | **reuse code** (STT) + **copy idea** (wake word) |
| R2-7 | One-zip install and project switcher (APCCS-6) | `m9m`/`plume` single-binary pattern + Sotto `setup` | **copy idea** |
| R2-8 | SQLite / database management (APCCS-7) | `mayfly-go` | **toolbox** (heavy) |
| R2-9 | Fresh-phone recovery and server-down offline (APCCS-7, D18) | `Alexandrie` + `local-ai-starter` | **reuse code** (MIT) |
| R2-10 | Secrets only the Owner enters, never through bots (N10) | `dopbase` + `sotto` | **reuse code** (Apache-2.0) |
| R2-11 | Kid profile: parental controls, budgets, content safety (N11) | `Open-Screen-Time-AOSP` idea + `kidverse` idea | **copy idea** (no mature licensed pick) |
| R2-12 | Research / RAG that saves tokens (APCCS-5) | `agentset` | **toolbox** |

---

## R2-1 — Central memory that survives switching AIs (APCCS-3, D16)

Feature 3 requires one central memory that survives switching AIs, a rulings ledger and a rulebook, and only tested lessons reused. D16 requires memory to be **forced automatically**, not left to the model to remember. The memory must be plain files or SQLite, agent-agnostic, and small enough to load at the start of every session on a phone.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram) | MIT | 2026-12-10 | 8,515 | Agent-agnostic single Go binary: **SQLite + FTS5** storage, MCP server, HTTP API, CLI and TUI; 14 agent setup targets plus any MCP client; local or cloud. | **meets** — local SQLite fits the storage rule; MCP + hooks give D16 "automatic" recall. | Phone (Termux), laptop, server | Free, no key | Young project; single vendor | **reuse code** |
| [rohitg00/agentmemory](https://github.com/rohitg00/agentmemory) | Apache-2.0 | 2026-12-10 | 30,871 | Persistent memory for coding agents (Claude Code, Codex, OpenCode, DeepSeek Harness, any MCP client): 54 MCP tools, 12 auto hooks, **zero external DBs**, knowledge graph + hybrid search, viewer/replay. | **meets** — auto hooks are exactly D16; OpenCode/DeepSeek Harness already supported. | Node MCP on phone/laptop/server | Free, no key | Very large surface; benchmark claims need checking | **reuse code** |
| [topoteretes/cognee](https://github.com/topoteretes/cognee) | Apache-2.0 | 2026-12-10 | 33,946 | Open-source AI memory SDK: documents/code/conversations → self-hosted knowledge graph; runs free on CPU with small local models, or with an API key. | **partial** — strong graph memory, heavier than a plain ledger; wants a Python service and often an LLM key. | Laptop/server; phone only via Termux | Free (CPU) or existing key | Python service; graph schema to maintain | **toolbox** |
| [MemTensor/MemOS](https://github.com/MemTensor/MemOS) | Apache-2.0 | 2026-12-11 | 12,620 | Memory OS for agents: store/retrieve/manage, hybrid FTS5+vector, multi-cube knowledge bases, async ingestion, feedback correction, **35.24% token savings**, local plugin for Hermes/OpenClaw/DeepSeek Harness. | **partial** — excellent retrieval, but a platform to run, not a small ledger. | Server; phone via Termux only | Free self-host | Heavy; more than the panel needs now | **toolbox** |
| [DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp) | MIT | 2026-12-11 | 49,904 | Local code-intelligence graph over code, docs and infra; 17 MCP tools, 165 languages, SQLite-backed, no key; cuts repeated file reads/tokens. | **partial** — remembers the *code*, not rulings/lessons. Complementary, not central. | macOS/Linux/Windows; C backend | Free | Very new visual beta; large binary | **toolbox** |

**Recommendation.** Use **engram** as the concrete store: one Go binary, SQLite + FTS5, MCP/HTTP/CLI, so the rulings ledger, rulebook and "only tested lessons" list live in one portable file that any AI on any phone can read. Add **agentmemory**'s auto-hook idea (recall before a turn, capture after a successful turn) for D16. Keep **cognee** and **MemOS** as the upgrade path if we later want a knowledge graph; do not put them on the phone path now. `codebase-memory-mcp` is a token-saving extra, not the central memory.

---

## R2-2 — Log viewer for rulings ledger and builder logs (APCCS-3)

The panel needs a readable, filterable view of builder logs, the rulings ledger and the timestamped log chain — on a phone, without a ClickHouse cluster.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [logdyhq/logdy-core](https://github.com/logdyhq/logdy-core) | Apache-2.0 | 2026-12-10 | 2,325 | Single-binary realtime log viewer with embedded web UI: `tail -f` in the browser, file/stdin/socket/REST/Docker inputs, custom parsers/columns in TypeScript, ARM builds (Raspberry Pi ARMv6/ARMv7/ARM64). | **meets** — one binary, local-only, phone browser works; ARM builds hint at Termux/phone use. | Phone/laptop/server | Free | In-memory buffer, not a durable store | **reuse code** |
| [iamtelescope/telescope](https://github.com/iamtelescope/telescope) | MIT | 2026-05-08 | 721 | Web log UI over ClickHouse, StarRocks, Docker or Kubernetes; field config, RAW SQL filters, graphs, per-source permissions. | **partial** — needs a log database; too heavy for one phone. | Server + DB | Free self-host | ClickHouse/StarRocks dependency | **toolbox** |
| [tsirysndr/otelview](https://github.com/tsirysndr/otelview) | MIT | 2026-09-22 | 6 | Self-hosted OpenTelemetry viewer in a single binary; traces, metrics and logs; OTLP in, DuckDB inside; web UI. | **partial** — good OTel fit, but very young and metrics-first. | Server/laptop | Free | 6★, unproven | **toolbox** |

**Recommendation.** Reuse **logdy-core** for the log viewer: it is the only candidate that is one binary, local, ARM-friendly and read-only against our plain log files. Keep Telescope only if the log chain grows into a real database; keep otelview only if we standardise on OpenTelemetry.

---

## R2-3 — Prior-art / "has this been made before?" (APCCS-5)

Feature 5 wants a research agent, a prior-art check and a feature harvest. The honest value is a **search we can trust enough to write down**, including negative results, so the same question is not paid for twice.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [r14dd/patent](https://github.com/r14dd/patent) | MIT OR Apache-2.0 | 2026-12-07 | 570 | Plain-English dev-tool idea → searches **19 sources** (crates.io, npm, PyPI, Homebrew, Packagist, Hex, GitHub, Hacker News, …), local `fastembed` semantic ranking, maintenance signal, verdict Open/Crowded/Saturated, and an explicit "never certifies absence". | **meets** — exactly the prior-art check, offline ranking, honest scoping. | macOS/Linux/Windows CLI; ARM binaries | Free | LLM verdict can be wrong; registry APIs rate-limit | **reuse code** |
| [danielrosehill/Claude-Tooling-Prior-Art](https://github.com/danielrosehill/Claude-Tooling-Prior-Art) | MIT | 2026-12-06 | 0 | Public, dated notebook of prior-art scans: "does a plugin/MCP/skill exist?", criteria written before searching, negative results kept as breadcrumbs. | **partial** — not a tool; it is the *discipline* and the ledger format. | Any (Markdown in Git) | Free | 0★, one person's notes | **copy idea** |
| [cyy1018abc-kyy/patent-research-skill](https://github.com/cyy1018abc-kyy/patent-research-skill) | Apache-2.0 | 2026-11-25 | 8 | Agent Skill for patent prior-art search: novelty/inventiveness self-check, evidence chain, acceptance gates; synthetic sample workspace. | **partial** — patent-shaped and China-oriented; the evidence-chain/gate pattern is reusable. | Agent skill | Free | Young; heavy process | **toolbox** |

**Recommendation.** Reuse **patent** for the actual fan-out search (local embeddings, no key, honest "found in the sources checked") and copy **danielrosehill**'s rule that every scan is dated, has criteria written first, and keeps the negative result in the repo. Fold the feature-harvest result into the same ledger rather than a second system. Do not depend on the patent skill's patent-specific gate.

---

## R2-4 — Phone-first PWA Mission Control (APCCS-6, D17)

Feature 6 needs a project switcher and a Mission Control PWA on the phone: Waiting for you, Builder, Research, Phone, Local models, Flow, Approvals, Logs, Projects, Bots, Fix-it, Conductor. D17 is about compact phone screens. The product is phone-first, about 90% plain code.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [howznguyen/nookdeck](https://github.com/howznguyen/nookdeck) | MIT | 2026-11-30 | 125 | Turns an old phone into a **browser-based control panel** for a PC: no app, no account, no cloud; tiles for shortcuts, CPU/mem, **AI quota tiles**, Claude Code Allow/Deny from the phone, Home Assistant, push webhooks, drag-and-drop grid. | **meets** the shape — phone as the primary screen, approvals from the couch, quota tiles. | Phone browser + PC agent (macOS main; Win/Linux experimental) | Free | Early 0.x; PC agent, not a hosted PWA | **copy idea** |
| [lissy93/dashy](https://github.com/lissy93/dashy) | MIT | 2026-12-06 | 27,196 | Self-hostable **PWA dashboard**: multiple pages, live status checks, widgets, icon packs, UI config editor, auth, alternate views. | **partial** — the shell/PWA/nav patterns are useful, but it is a homelab launcher, not a builder console. | Browser PWA; server/laptop host | Free | Vue app to bend into a builder UI | **toolbox** (reuse UI patterns) |
| [xaspx/hermes-control-interface](https://github.com/xaspx/hermes-control-interface) | MIT | 2026-06-28 | 904 | Self-hosted web dashboard for an AI agent stack: home health, chat, workspace, agents, swarm monitor, logs, token usage/budgets, MCP control, **backup/restore**, password gate. | **partial** — very close feature set, but tied to the Hermes stack and desktop-width. | Node server; browser | Free | Host-specific; not phone-designed | **toolbox** / copy layout |
| [themartz90/jellydash](https://github.com/themartz90/jellydash) | MIT | 2026-12-10 | 133 | Lightweight self-hosted PWA dashboard with **phone push notifications**, live sessions, history, stats. | **partial** — the PWA + push-notification pattern is the useful part. | Server + phone | Free | Jellyfin-specific | **toolbox** |

**Recommendation.** Copy **nookdeck**'s product idea — the phone *is* the console, the computer runs a tiny local agent, no account and no cloud — and its approval-from-phone pattern. Reuse **Dashy**'s MIT building blocks (PWA manifest, multi-page nav, status widgets, config editor) rather than its homelab framing. Copy **Hermes Control Interface**'s page set (Home / Agents / Usage / Logs / Maintenance / backup-restore) as the design checklist for Mission Control. Build the 12 named screens ourselves; none of these is the product.

---

## R2-5 — n8n-style flow editor, later (APCCS-6)

Feature 6 says the flow editor is "later". A kid-safe panel should not ship a fragile canvas early. The decision here is what to borrow when we do build it.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [vyuh-tech/vyuh_node_flow](https://github.com/vyuh-tech/vyuh_node_flow) | MIT | 2026-10-23 | 209 | Flutter node editor inspired by React Flow: reactive rendering, level-of-detail, type-safe node data, connection styles, minimap, keyboard, **read-only viewer mode**, **JSON serialization**. | **partial** — the feature model is right; Flutter (web/mobile) is a new stack for the panel. | Flutter (mobile/web/desktop) | Free | Adds Flutter; not plain-web | **toolbox** |
| [taiga-family/ng-draw-flow](https://github.com/taiga-family/ng-draw-flow) | Apache-2.0 | 2026-12-08 | 46 | Angular library for node-based editors: canvas, custom Angular node components, connectors, drag/drop, pan/zoom, validation, reactive state. | **partial** — clean web editor, Angular-only. | Web browser | Free | Ties us to Angular | **toolbox** |
| [tu6ge/ferrum-flow](https://github.com/tu6ge/ferrum-flow) | Apache-2.0 | 2026-06-07 | 101 | Rust + GPUI node editor: plugin architecture, undo/redo, multi-select, custom nodes, multi-user sync plugin. | **no** for the PWA — native desktop only. | Desktop (Rust/GPUI) | Free | Not web/phone | **reject** (idea only) |
| [Fattorino/ImNodeFlow](https://github.com/Fattorino/ImNodeFlow) | MIT | 2026-05-23 | 524 | Node/blueprint editor for Dear ImGui: zoom, ports, links, custom nodes. | **no** — C++/ImGui desktop. | Desktop | Free | Not web/phone | **reject** (idea only) |

**Recommendation.** Do nothing now. When the flow editor is scheduled, copy **vyuh_node_flow**'s model — read-only viewer mode plus JSON serialization so a flow is a plain file — and implement it in the panel's existing web stack rather than adding Flutter or Angular. `ferrum-flow` and `ImNodeFlow` are desktop, so they are idea-only.

---

## R2-6 — Voice / wake word, later (APCCS-6)

Feature 6 says voice / wake word is "later". Priorities: wake word runs **on the device**, nothing is sent until it fires, and it must work offline on Android/Termux and the Windows laptop.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [alphacep/vosk-api](https://github.com/alphacep/vosk-api) | Apache-2.0 | 2026-12-10 | 15,314 | Offline speech-recognition toolkit: 20+ languages, small (≈50 MB) models, streaming API, bindings for Python/Java/Node/C#/C++/Rust/Go, scales from Raspberry Pi/Android to clusters. | **meets** offline STT on phone and laptop. | Android, ARM/RPi, phone (Termux), laptop, server | Free | Not a wake-word engine by itself | **reuse code** |
| [Gamer92000/echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist) | MIT | 2026-12-10 | 1,973 | Turns an old Echo into a Home Assistant voice satellite that never talks to Amazon; keeps Amazon's mic processing **and on-device wake word**; small C daemon. | **partial** — hardware-specific, but the "wake word on device, send nothing until it fires" architecture is exactly ours. | Old Echo hardware | Free | "Vibecoded, unaudited"; can brick hardware | **copy idea** |
| [wilbowes/EchoMuse](https://github.com/wilbowes/EchoMuse) | MIT | 2026-12-10 | 1,674 | Local voice assistant on old Echoes: own Linux userspace (emOS), own audio pipeline, **wake word runs on the Echo**, nothing sent until you say it; dashboard, OTA with rollback. | **partial** — same on-device-wake architecture; hardware-bound. | Old Echo hardware | Free | Hobby hardware project | **copy idea** |
| [esphome/wake-word-voice-assistants](https://github.com/esphome/wake-word-voice-assistants) | Apache-2.0 | 2026-12-10 | 238 | ESPHome firmware for ESP32 wake-word voice assistants (3-line README; firmware source). | **partial** — ESP32-only, not Android. | ESP32 devices | Free | Not phone | **toolbox** (reference) |
| [TaterTotterson/microWakeWords](https://github.com/TaterTotterson/microWakeWords) | none | 2026-07-25 | 204 | microWakeWord catalog for VoicePE/Satellite1/ReSpeaker — **retired**, moved to native firmware; no licence. | **no** | Embedded hardware | Free | No licence + retired | **reject** |

**Recommendation.** Reuse **vosk** for offline speech-to-text (phone, laptop, Termux) and copy the **on-device wake word / send-nothing-until-fired** architecture from EchoMuse and echo-dot-assist for the protocol boundary. Do not depend on the retired, unlicensed microWakeWords repo.

---

## R2-7 — One-zip install and project switcher (APCCS-6)

Feature 6 wants a one-zip installer and a project switcher. There is no drop-in "APCCS installer" repo, so this is a packaging pattern to copy: one static binary with the web UI embedded, a SQLite file next to it, a `setup` command for a fresh device, and plain directories for projects.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [neul-labs/m9m](https://github.com/neul-labs/m9m) | MIT | 2026-07-02 | 30 | **Single ~30 MB static Go binary, zero runtime deps**, runs n8n workflow JSON unchanged, installs with one curl script; macOS/Linux/Windows AMD64+ARM64. | **partial** — the packaging pattern (one binary, no Node tree) is the lesson. | Phone/laptop/server | Free | Workflow engine, not our app | **copy idea** |
| [ipmanlk/plume](https://github.com/ipmanlk/plume) | MIT | 2026-09-01 | 4 | **Single binary + embedded web UI + SQLite** self-hosted project management; one-command deploy. | **partial** — closest "one file does it all" shape. | Server/laptop | Free | Beta; project tool, not builder | **copy idea** |
| [dophq/dopbase](https://github.com/dophq/dopbase) | Apache-2.0 | 2026-12-09 | 278 | **Single executable with embedded Admin UI**, runtime data (SQLite, config, master key) beside it, no separate frontend to deploy. | **partial** — the embed-UI + local-SQLite + master-key packaging is what a one-zip install needs. | Laptop/server | Free | Security-critical surface | **copy idea** |
| [getsotto/sotto](https://github.com/getsotto/sotto) | Apache-2.0 | 2026-12-10 | 32 | Cross-platform signed binaries + a **`setup` new-device flow** that restores a vault on a fresh machine. | **partial** — the "new device, one command" recovery UX is the piece to copy. | Phone/laptop/server | Free | Pre-1.0 crypto | **copy idea** |

**Recommendation.** Package the panel as **one static binary with the web UI embedded and a local SQLite file beside it** (m9m/plume/dopbase pattern), ship a `setup`/`restore` command for a fresh device (Sotto), and make the project switcher plain directories under a Git-tracked root so `cp -r` or `git clone` is the whole migration. No repo gives us this off the shelf; it is a pattern, not a dependency.

---

## R2-8 — SQLite / database management (APCCS-7)

Feature 7 says plain files, Git and SQLite, plus database management. The need is a small, safe local admin view — not an enterprise DBA platform on a phone.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [dromara/mayfly-go](https://github.com/dromara/mayfly-go) | Apache-2.0 (API; README badge says MIT) | 2026-11-28 | 2,380 | Browser-based unified ops platform: machine terminal, **SQLite/MySQL/PostgreSQL/Oracle/SQLServer/Gauss**, Redis, Mongo, Elasticsearch, data sync, AI assistant; Go + Vue. | **partial** — does SQLite admin and backup, but is a large ops suite. | Server/laptop (web UI) | Free | Heavy; Chinese-first docs; big attack surface | **toolbox** |
| [AzouKr/sqlite-gui-node](https://github.com/AzouKr/sqlite-gui-node) | none | 2026-02-27 | 36 | npm package giving a web GUI for CRUD on a SQLite database; can mount as Express middleware on a custom port. | **partial** — the minimal shape we want, but **no licence** → idea only. | Node on phone/laptop/server | Free | No licence; unmaintained feel | **copy idea** (no code) |
| [ipmanlk/plume](https://github.com/ipmanlk/plume) | MIT | 2026-09-01 | 4 | Single binary + embedded web UI backed by SQLite (project management, not a DB browser). | **no** for DB admin — reference for "SQLite under one binary" only. | Server/laptop | Free | Not a DB tool | **toolbox** |

**Recommendation.** Do **not** ship mayfly-go on the phone — it is an ops platform. Copy the minimal shape from `sqlite-gui-node` (a tiny local web CRUD page bound to loopback) and write it ourselves, because that repo has **no licence**. Keep mayfly-go as an optional laptop/server toolbox for multi-database work. Our real rule stays: SQLite is a file, Git tracks the schema and migrations, and the panel edits through one small local page.

---

## R2-9 — Fresh-phone recovery and server-down offline (APCCS-7, D18)

Feature 7 wants snapshots and restore, a vault and one-way copies, and fresh-phone recovery. D18 says the system must always work if the server is down: offline backup and multiple routes.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Smaug6739/Alexandrie](https://github.com/Smaug6739/Alexandrie) | MIT | 2026-12-03 | 4,011 | Self-hosted knowledge base: **offline-first PWA**, one-command Docker deploy, **automated full-system backup/restore**, local S3 storage, full-text search, OIDC. | **meets** the recovery story — offline PWA + backup/restore + local storage. | Server host; installable on phone | Free | Full-stack app; borrow patterns not the app | **reuse code** (patterns) |
| [seehiong/local-ai-starter](https://github.com/seehiong/local-ai-starter) | MIT | 2026-10-09 | 80 | **Zero-backend, 100% client-side, offline-first PWA** AI assistant: WebGPU + LiteRT-LM (Gemma), no server, deploy to GitHub Pages, works fully offline after model cache. | **meets** D18 — if the server is down, the phone still has a model and the UI. | Phone/laptop browser | Free (model download) | Small models only; no data sync | **reuse code** |
| [MacRimi/ProxMenux](https://github.com/MacRimi/ProxMenux) | GPL-3.0 | 2026-12-11 | 3,389 | Proxmox toolkit: post-install, **backup/restore**, live web dashboard. | **partial** — backup/restore idea only; GPL. | Proxmox server | Free | **GPL → idea only** | **copy idea** / reject code |

**Recommendation.** Copy **Alexandrie**'s recovery contract: offline-first PWA, one-command restore, automatic full-system backup to a local target. Reuse **local-ai-starter** as the D18 fallback shell: a client-side, no-backend page that keeps a small local model and the last snapshot so the phone still works when the server does not. Keep ProxMenux as a GPL idea only.

---

## R2-10 — Secrets only the Owner enters, never through bots (N10)

N10: secrets must be entered only by the Owner, never pass through bots. That means a local vault, local encryption, a new-device setup flow, and an agent-facing interface that **cannot read** the plaintext.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [dophq/dopbase](https://github.com/dophq/dopbase) | Apache-2.0 | 2026-12-09 | 278 | Self-hosted secrets manager **built to keep `.env` away from AI coding agents** (Claude Code, Cursor, Codex): secrets by project/environment, agents get only the secrets they need; single exe, SQLite + master key in `~/.dopbase`. | **meets** N10 directly — the agent never reads plaintext `.env`. | Laptop/server; macOS/Linux (AMD64/ARM64) | Free | Security-critical; 0.1→0.2 hard upgrade | **reuse code** |
| [getsotto/sotto](https://github.com/getsotto/sotto) | Apache-2.0 | 2026-12-10 | 32 | Open-source **zero-knowledge** secret manager: encrypt locally, server stores only ciphertext; local / self-hosted / cloud; `setup` new-device, encrypted vault, one-time share links, machine tokens, audit log. | **meets** — the Owner's device holds the key; the server (and bots) only see ciphertext. | Phone/laptop/server | Free self-host | Pre-1.0, **no third-party crypto audit** | **reuse code** (pilot) |
| [bearlike/Simple-Secrets-Manager](https://github.com/bearlike/Simple-Secrets-Manager) | CC0-1.0 | 2026-10-26 | 12 | Self-hosted secrets/env manager: projects/configs, references, Admin Console, tokens + RBAC + audit, CLI runtime injection, Docker auto-sync. | **partial** — great audit/RBAC, but server-side storage model, not zero-knowledge. | Server (Docker) | Free | CC0; small project | **toolbox** |

**Recommendation.** Use **dopbase** as the model for "agents get scoped secrets, never the `.env`", and **sotto**'s zero-knowledge local-encryption + new-device setup for the Owner-only entry flow. Keep Simple-Secrets-Manager as an RBAC/audit reference. **Do not wire any of these into the bot token path**; the Owner enters keys on the device, and bots receive only a capability, never a secret (AGENTS.md rules 2–3).

---

## R2-11 — Kid profile: parental controls, budgets, content safety (N11)

N11: a child uses the control panel with safe limits — free/local models only, small budgets, no merges, content safety. Two halves: **OS/app-level enforcement** (screen time, app locks, passcode) and **model/content policy** (allow-list providers, token budget, filter, no merge). The second half is our own policy gate; the repos below are for the first.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [S1C1C1/Open-Screen-Time-AOSP](https://github.com/S1C1C1/Open-Screen-Time-AOSP) | Apache-2.0 | 2026-11-13 | 1 | Open-source **screen-time/parental-controls system app**: per-app usage, app limits, downtime, always-allowed apps, separate passcode; **no internet permission** (a test fails the build if one is added); GrapheneOS first target. | **partial/meets** enforcement, but needs a custom ROM / device-owner mode. | Android 14+ (custom ROM/device owner) | Free | Custom ROM required; phase-2 blocking still testing | **copy idea** |
| [CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse) | MIT | 2026-12-05 | 0 | AI-powered kid-safe platform: **edge AI content filtering**, multi-layer filtering, parental dashboard, cross-platform web + mobile, privacy-first on-device. | **partial** — the content-filter + parental-dashboard architecture is the idea; code is unproven. | Web/mobile + Docker | Free | 0★, brand new, unproven | **copy idea** |
| [yohananha/ScreenTimeController](https://github.com/yohananha/ScreenTimeController) | MIT | 2026-12-03 | 2 | Android TV + **web parent app**: per-app daily limits, approve/deny time requests, one-time unlock codes, history; parents not tied to one phone platform. | **partial** — the approval + one-time-code UX is strong; Firebase-backed, TV-focused. | Android TV + web | Free tier (Firebase account) | Cloud dependency; TV not phone | **copy idea** |
| [KuiYL/ParentControlApp](https://github.com/KuiYL/ParentControlApp) | MIT | 2026-06-28 | 3 | Android parental control: link devices, screen time, limits, block apps/websites, screenshots; **demo** — backend disabled. | **no** as code — the README says auth/sync/activity retrieval do not work. | Android | Free | Demo only; needs own Supabase | **reject** code / idea only |

**Recommendation.** There is **no mature, permissively licensed kid panel** to adopt. Build the kid profile as our own policy layer: provider allow-list = free/local only, a hard token/merge budget, no approvals to merge, and a content filter. Copy the **enforcement model** from Open-Screen-Time-AOSP (per-app limits, downtime, offline, separate passcode), the **approval / one-time-code UX** from ScreenTimeController, and the **edge content-filter + parental dashboard** idea from kidverse. Do not ship ParentControlApp (demo) or require Firebase.

---

## R2-12 — Research / RAG that saves tokens (APCCS-5)

Feature 5's research agent and the "RAG to save tokens" requirement: the panel must answer "what did we already learn?" without pasting whole documents into every prompt. This overlaps R2-1; the useful extra is a citation-bearing research surface.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [agentset-ai/agentset](https://github.com/agentset-ai/agentset) | MIT | 2026-12-02 | 2,139 | Open-source RAG platform: ingestion/chunking/embeddings/retrieval, **built-in citations**, deep research, 22+ file formats, partitions, MCP server, playground. | **meets** the research-with-citations shape; model-agnostic (works with our free/local models). | Server/laptop; MCP from phone | Free self-host | Needs a vector DB + embedding model | **toolbox** |
| [topoteretes/cognee](https://github.com/topoteretes/cognee) | Apache-2.0 | 2026-12-10 | 33,946 | Memory SDK that builds a searchable knowledge graph from docs/code/conversations; local CPU mode. | **partial** — graph retrieval helps "what did we learn"; overlaps R2-1. | Laptop/server | Free (CPU) or key | Python service | **toolbox** |
| [Gentleman-Programming/gentle-ai](https://github.com/Gentleman-Programming/gentle-ai) | MIT | 2026-12-11 | 9,926 | Configures existing agents with **persistent memory, curated skills, MCP servers, personas, bounded review**; 18 agents incl. OpenCode/Codex/Claude. | **partial** — the skill/memory packaging is useful; it is a configurator, not a RAG. | Any host (Go binary) | Free | Opinionated workflow | **copy idea** |

**Recommendation.** Keep **agentset** as the laptop/server toolbox when research needs citations and deep search; do not run it on the phone. For the phone path, reuse the memory from R2-1 and copy **gentle-ai**'s idea of a curated, bounded skill/memory pack so the research agent loads tested lessons only.

---

## Beyond what was asked

These are not one of the R2 requirements, but they save work or make the panel safer. All were checked through the API on 2026-12-11.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [bytechefhq/bytechef](https://github.com/bytechefhq/bytechef) | NOASSERTION (Apache-2.0 core + EE) | 2026-12-11 | 1,068 | Drag-and-drop **AI-agent-as-a-workflow-step** with durable resume, 12 guardrails (PII, jailbreak, NSFW, secret keys), 8 memory backends, RAG — the closest free n8n alternative with agents built in. | **toolbox** (licence caution) |
| [neul-labs/m9m](https://github.com/neul-labs/m9m) | MIT | 2026-07-02 | 30 | Drop-in n8n JSON runner as **one static Go binary**, 5–10× faster, MCP server for coding agents. Good install/engine pattern for the flow editor. | **toolbox** |
| [howznguyen/nookdeck](https://github.com/howznguyen/nookdeck) | MIT | 2026-11-30 | 125 | Phone-as-console with AI quota tiles and Claude Code Allow/Deny — the Mission Control UX, and a ready answer to "approve from the phone". | **copy idea** |
| [xaspx/hermes-control-interface](https://github.com/xaspx/hermes-control-interface) | MIT | 2026-06-28 | 904 | Agent-ops dashboard page set (home, agents, swarm, usage/budgets, logs, MCP, backup/restore) — a checklist for Mission Control screens. | **toolbox** |
| [DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp) | MIT | 2026-12-11 | 49,904 | Local code graph that reduces repeated file reads and token use; complements RAG/caching (P9). | **toolbox** |
| [MemTensor/MemOS](https://github.com/MemTensor/MemOS) | Apache-2.0 | 2026-12-11 | 12,620 | Memory OS claiming **35.24% token savings** with local hybrid retrieval; a direction for P9, not a phone dependency. | **toolbox** |
| [bearlike/Simple-Secrets-Manager](https://github.com/bearlike/Simple-Secrets-Manager) | CC0-1.0 | 2026-10-26 | 12 | RBAC + service tokens + full audit trail for secrets — the "who may read which key" model N10 needs if it grows past one Owner. | **toolbox** |
| [themartz90/jellydash](https://github.com/themartz90/jellydash) | MIT | 2026-12-10 | 133 | Compact self-hosted **PWA with phone push notifications**; a good reference for Approval/Waiting-for-you alerts on the phone. | **toolbox** |
| [ipmanlk/plume](https://github.com/ipmanlk/plume) | MIT | 2026-09-01 | 4 | Single binary + embedded UI + SQLite; a clean reference for the one-zip install and the Projects screen. | **toolbox** |
| [tsirysndr/otelview](https://github.com/tsirysndr/otelview) | MIT | 2026-09-22 | 6 | Single-binary OTel viewer (DuckDB) — an optional trace/log sidecar if the timestamped log chain grows. | **toolbox** |

---

## What we would do first (build order)

1. **Central memory** — `engram` (SQLite + FTS5 + MCP) as the store; agentmemory-style auto hooks so memory is forced, not asked. *(R2-1, D16)*
2. **Log viewer** — `logdy-core` one binary over the ruling/rule/log files. *(R2-2)*
3. **Owner-only secrets** — `dopbase` scoped-agent model + Sotto zero-knowledge/new-device setup; bots never see plaintext. *(R2-10, N10)*
4. **Kid profile** — our policy gate (free/local only, budget, no merge, filter) + copy Open-Screen-Time enforcement and ScreenTimeController approvals. *(R2-11, N11)*
5. **Mission Control PWA** — copy nookdeck's phone-as-console and approvals, reuse Dashy's PWA/nav patterns, build the 12 screens. *(R2-4, D17)*
6. **Install + recovery** — one static binary with embedded UI, SQLite beside it, `setup`/`restore`; plain Git project dirs. *(R2-7, R2-9)*
7. **Offline fallback (D18)** — local-ai-starter pattern: a client-side page with a small model and the last snapshot, so the phone still works when the server is down. *(R2-9, D18)*
8. **Later** — flow editor (copy vyuh model, web stack) and voice (vosk + on-device wake word). *(R2-5, R2-6)*


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[agentset-ai/agentset](https://github.com/agentset-ai/agentset/commit/d8e34f6e6cf5eac3b3947ac0adfa75ccc20938a3) | last commit: 2026-10-28 | stable | MIT | Independent local prototype
[alphacep/vosk-api](https://github.com/alphacep/vosk-api/commit/62eff59f481bed86f32c16f0b5748902fee6a8f6) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[AzouKr/sqlite-gui-node](https://github.com/AzouKr/sqlite-gui-node/commit/0022b9ec7c70d4fe101724fe264c4ecaa8aa9248) | last commit: 2026-02-27 | stable | none located | Independent local prototype
[bearlike/Simple-Secrets-Manager](https://github.com/bearlike/Simple-Secrets-Manager/commit/2717199de39b8b6f249591f2b51ff4e49eebfc6a) | last commit: 2026-07-15 | stable | CC0-1.0 | Independent local prototype
[bytechefhq/bytechef](https://github.com/bytechefhq/bytechef/commit/0ef2be44d25d1acdd1f171118d1570b0fa5cd7f6) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[CrazyDubya/kidverse](https://github.com/CrazyDubya/kidverse/commit/d08a33ca3d48bb7c07a227ae6e0c04e68a63525b) | last commit: 2026-12-05 | stable | MIT | Independent local prototype
[cyy1018abc-kyy/patent-research-skill](https://github.com/cyy1018abc-kyy/patent-research-skill/commit/0b3dcb160961ea82d2786a93dcd22df3f3b350c6) | last commit: 2026-11-25 | alpha | Apache-2.0 | Independent local prototype
[danielrosehill/Claude-Tooling-Prior-Art](https://github.com/danielrosehill/Claude-Tooling-Prior-Art/commit/74443eb8ca49d25cedfe0450ea706f9612aa19bd) | last commit: 2026-12-06 | alpha | MIT | Independent local prototype
[DeusData/codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp/commit/e5256ae3767be5af61dfa39b9ac93ff46501a81c) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[dophq/dopbase](https://github.com/dophq/dopbase/commit/4dde1c3905c2f8e30b575aa0d1a70fdbcd8b4699) | last commit: 2026-12-12 | alpha | Apache-2.0 | Independent local prototype
[dophq/dopbase](https://github.com/dophq/dopbase/commit/4dde1c3905c2f8e30b575aa0d1a70fdbcd8b4699) | last commit: 2026-12-12 | alpha | Apache-2.0 | Independent local prototype
[dromara/mayfly-go](https://github.com/dromara/mayfly-go/commit/58acff45354db00b6a6361c38a728df8366ec7c6) | last commit: 2026-12-13 | stable | Apache-2.0 | Independent local prototype
[esphome/wake-word-voice-assistants](https://github.com/esphome/wake-word-voice-assistants/commit/5a138999be41ef6e7037f2597e93425b3d4bb9f7) | last commit: 2026-12-04 | stable | Apache-2.0 | Independent local prototype
[Fattorino/ImNodeFlow](https://github.com/Fattorino/ImNodeFlow/commit/e4cb0989c302e0ae324ff03ed1b3f0d2851ee630) | last commit: 2026-05-23 | stable | MIT | Independent local prototype
[Gamer92000/echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist/commit/637c60a0972b75108f510a67c1683f626dd1e92d) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram/commit/b5356a1b067972a932628d686f9b0f6cfd3b1294) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[Gentleman-Programming/gentle-ai](https://github.com/Gentleman-Programming/gentle-ai/commit/16285a75b0058a8adbd56e2a3d1b26292ead7a04) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[getsotto/sotto](https://github.com/getsotto/sotto/commit/da47cc05e71eff9ef07fd9c5226ad057ad49686f) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[getsotto/sotto](https://github.com/getsotto/sotto/commit/da47cc05e71eff9ef07fd9c5226ad057ad49686f) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[howznguyen/nookdeck](https://github.com/howznguyen/nookdeck/commit/6d23c95848d5da26aae88176105c5e6fb17f5339) | last commit: 2026-12-14 | alpha | MIT | Independent local prototype
[iamtelescope/telescope](https://github.com/iamtelescope/telescope/commit/c6ca9c48238523acb5dd986b08470a6c0a00fe49) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[ipmanlk/plume](https://github.com/ipmanlk/plume/commit/f688975096994378904e343b84ba3b735f632993) | last commit: 2026-09-01 | alpha | MIT | Independent local prototype
[KuiYL/ParentControlApp](https://github.com/KuiYL/ParentControlApp/commit/9f2c90aa06e0681b318b755fb8e7034b593e270b) | last commit: 2026-06-28 | stable | MIT | Independent local prototype
[lissy93/dashy](https://github.com/lissy93/dashy/commit/b18974387630782c9c8ea6d2828fa1e7385114e2) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[logdyhq/logdy-core](https://github.com/logdyhq/logdy-core/commit/715c89892e30b2b5eedaf74c82ac6d48ef9744d9) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[MacRimi/ProxMenux](https://github.com/MacRimi/ProxMenux/commit/3e3febacee981ed6376fc318c58966103ce6af1e) | last commit: 2026-12-15 | stable | GPL-3.0 | Independent local prototype
[MemTensor/MemOS](https://github.com/MemTensor/MemOS/commit/3a16e5fe3048a209f722806f4123fa2e533588fd) | last commit: 2026-11-09 | stable | Apache-2.0 | Independent local prototype
[neul-labs/m9m](https://github.com/neul-labs/m9m/commit/a7956d7d1248817357969fe68c466a75fbc96000) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[osaurus-ai/osaurus](https://github.com/osaurus-ai/osaurus/commit/c33b243d97738712e5358e7ca095da2ffdd1ed33) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[r14dd/patent](https://github.com/r14dd/patent/commit/4116aad26c00e802b601d42058f01f2ee29ae7f5) | last commit: 2026-11-28 | alpha | Apache-2.0 | Independent local prototype
[rohitg00/agentmemory](https://github.com/rohitg00/agentmemory/commit/21490e43d196f24106e59347e04450692e70c805) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[S1C1C1/Open-Screen-Time-AOSP](https://github.com/S1C1C1/Open-Screen-Time-AOSP/commit/120eb7906660282ad77054d9055a4793d80602a5) | last commit: 2026-11-13 | alpha | Apache-2.0 | Independent local prototype
[seehiong/local-ai-starter](https://github.com/seehiong/local-ai-starter/commit/264a14d448a8d7453fd1e87c35fced5e103fe007) | last commit: 2026-10-09 | alpha | MIT | Independent local prototype
[Smaug6739/Alexandrie](https://github.com/Smaug6739/Alexandrie/commit/33e4bb2dcbe41c8edc36239f6db013850576ff8a) | last commit: 2026-11-08 | stable | MIT | Independent local prototype
[taiga-family/ng-draw-flow](https://github.com/taiga-family/ng-draw-flow/commit/53a1f6ad6e0eb85fbafe1a6d6c7dfacbf02bc55e) | last commit: 2026-10-30 | stable | Apache-2.0 | Independent local prototype
[TaterTotterson/microWakeWords](https://github.com/TaterTotterson/microWakeWords/commit/022fd4bdf98a61570ce8fffa6fe52482e1629e9d) | last commit: 2026-07-25 | abandoned | none located | Independent local prototype
[themartz90/jellydash](https://github.com/themartz90/jellydash/commit/e6bcc5d655b62a5b3c502e1e465c10a926a46fbc) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[topoteretes/cognee](https://github.com/topoteretes/cognee/commit/7b4d03450ac09b0fbeafca5c0b58eef668a3b3c4) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[tsirysndr/otelview](https://github.com/tsirysndr/otelview/commit/027380b45e4b6c43709958857e51143212c6f8ce) | last commit: 2026-09-22 | alpha | MIT | Independent local prototype
[tu6ge/ferrum-flow](https://github.com/tu6ge/ferrum-flow/commit/43b762ced6f61313bbc2b388871bdc93f64893d0) | last commit: 2026-06-05 | alpha | Apache-2.0 | Independent local prototype
[vyuh-tech/vyuh_node_flow](https://github.com/vyuh-tech/vyuh_node_flow/commit/72bd69500d882f175970b5e6eac646b2de09c583) | last commit: 2026-08-30 | stable | MIT | Independent local prototype
[wilbowes/EchoMuse](https://github.com/wilbowes/EchoMuse/commit/d957668300564eaedcd6e50e70a2720353c6aee8) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[xaspx/hermes-control-interface](https://github.com/xaspx/hermes-control-interface/commit/ee0f5804e631ce522cb709fccae38fc68d3681e1) | last commit: 2026-06-28 | stable | MIT | Independent local prototype
[yohananha/ScreenTimeController](https://github.com/yohananha/ScreenTimeController/commit/aa29a961edf14a4e7c9b42b0fe6d9f4cd7a31ba6) | last commit: 2026-12-03 | alpha | MIT | Independent local prototype

## Not picked, and why

- **GPL (idea only):** `MacRimi/ProxMenux` (GPL-3.0) — backup/restore idea only; never paste into this public repo.
- **No licence (idea only):** `TaterTotterson/microWakeWords` (retired, no licence), `AzouKr/sqlite-gui-node` (no licence) — copy the shape, not the code.
- **NOASSERTION / mixed licence:** `bytechefhq/bytechef` (API says NOASSERTION; README says Apache-2.0 core + EE) — toolbox with caution; do not vendor until the licence is confirmed.
- **Hardware-specific, not the phone path:** `esphome/wake-word-voice-assistants` (ESP32), `Gamer92000/echo-dot-assist` and `wilbowes/EchoMuse` (old Echo hardware), `tu6ge/ferrum-flow` and `Fattorino/ImNodeFlow` (desktop Rust/C++). Ideas only.
- **macOS-only:** `osaurus-ai/osaurus` (MIT, 8,290) — a strong local agent harness, but macOS/Apple-silicon only, so not the Android/Windows path; reference only.
- **Demo or unproven:** `KuiYL/ParentControlApp` (demo, backend off), `CrazyDubya/kidverse` (0★), `S1C1C1/Open-Screen-Time-AOSP` (custom ROM / device owner), `yohananha/ScreenTimeController` (Firebase, TV). Ideas only.
- **Paid or account-bound:** none picked. `ScreenTimeController`'s Firebase is a free-tier cloud dependency, which is why it stays an idea; everything else is free or self-hosted. The only real cost is compute and the tokens the product already pays for.

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Recover a saved decision after a restart

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Gentleman-Programming/engram | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
rohitg00/agentmemory | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
topoteretes/cognee | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MemTensor/MemOS | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
DeusData/codebase-memory-mcp | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
bytechefhq/bytechef | R2-BEYOND | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Locate the first failed ruling

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
logdyhq/logdy-core | R2-2 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
iamtelescope/telescope | R2-2 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tsirysndr/otelview | R2-2 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Spot an existing implementation

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
r14dd/patent | R2-3 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
danielrosehill/Claude-Tooling-Prior-Art | R2-3 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cyy1018abc-kyy/patent-research-skill | R2-3 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resume a paused job from a phone

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
howznguyen/nookdeck | R2-4 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lissy93/dashy | R2-4 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
xaspx/hermes-control-interface | R2-4 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
themartz90/jellydash | R2-4 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Connect two steps in a saved flow

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
vyuh-tech/vyuh_node_flow | R2-5 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
taiga-family/ng-draw-flow | R2-5 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recognise a wake phrase amid noise

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
alphacep/vosk-api | R2-6 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Gamer92000/echo-dot-assist | R2-6 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
wilbowes/EchoMuse | R2-6 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
esphome/wake-word-voice-assistants | R2-6 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Install a clean project from one archive

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
neul-labs/m9m | R2-7 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ipmanlk/plume | R2-7 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
dophq/dopbase | R2-7 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
getsotto/sotto | R2-7 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Restore a deleted test row

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
dromara/mayfly-go | R2-8 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AzouKr/sqlite-gui-node | R2-8 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a workspace on a blank device

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Smaug6739/Alexandrie | R2-9 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
seehiong/local-ai-starter | R2-9 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MacRimi/ProxMenux | R2-9 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Keep dummy credentials out of logs

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
bearlike/Simple-Secrets-Manager | R2-10 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
dophq/dopbase | R2-10 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
getsotto/sotto | R2-10 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Block access across child profiles

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
S1C1C1/Open-Screen-Time-AOSP | R2-11 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CrazyDubya/kidverse | R2-11 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
yohananha/ScreenTimeController | R2-11 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Save a passage with its source

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
agentset-ai/agentset | R2-12 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Gentleman-Programming/gentle-ai | R2-12 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
