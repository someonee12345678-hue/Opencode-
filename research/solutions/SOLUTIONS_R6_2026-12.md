# SOLUTIONS R6 — beyond what was asked

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: the tools nobody asked for that make APCCS, UCLRCDE, the phone bridge, the runners and the control panel safer, cheaper or easier to run: agent observability, backups, security scanning, agent sandboxes, prompt-injection defences, documentation and test generators, accessibility, and offline-first sync.

This is **research batch R6**. The inputs are `gh issue view 327` (repos pushed on or after 2026-01-01, licence gate, no paid picks, no ToS-breaking, never invent a repo, one PR) and the scope in issue #333.

**How this was checked.** Every repository named below was opened through the GitHub REST API on 2026-12-11: `https://api.github.com/repos/<owner>/<repo>` for metadata and `/readme` for claims. `pushed_at`, stars and licence in the tables are that day's values; the exact `pushed_at` is in `REPO_LEDGER_2026-12.csv`. **Nothing was installed, run, or paid for.** Search came from the GitHub search API (`search/repositories`), then each candidate's README was read before judging fit.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only** unless it runs as a separate program. No licence, FSL or another source-available licence = **idea only**. CC0/CC-BY lists are reference only.

**One-line answer.** For **observability** take `openlit/openlit` (Apache-2.0, self-host free) and visualise with `evilmartians/agent-prism`; for **backups** use `David-Crty/databasement` and watch backup coverage with `rcourtman/Pulse`; for **security scanning** reuse `mongodb/kingfisher` and `OWASP/cve-lite-cli`, with `aquasecurity/trivy-action` in CI; for **sandboxes** reuse `smol-machines/smolvm` and `multikernel/sandlock`; for **prompt injection** reuse `NVIDIA/SkillSpector` and add `pipelab-org/pipelock` as the egress boundary; for **docs** reuse `eli64s/readme-ai`; for **tests** reuse `test-zeus-ai/testzeus-hercules` and copy `existential-birds/beagle`'s skill layout; for **accessibility** reuse `dequelabs/axe-core` and add `guidepup/guidepup`; for **offline sync** reuse `syncular/syncular`. Everything below was free, self-hosted, or both.

## Summary table

| # | Scope item | Best pick | Decision |
|---|---|---|---|
| R6-1 | Observability for agents | `openlit/openlit` + `evilmartians/agent-prism` | **reuse code** / toolbox |
| R6-2 | Backups and restore | `David-Crty/databasement` + `rcourtman/Pulse` | **toolbox** |
| R6-3 | Security scanning of runners and bridge | `mongodb/kingfisher` + `OWASP/cve-lite-cli` | **reuse code**, `trivy-action` toolbox |
| R6-4 | Agent sandboxes for untrusted research | `smol-machines/smolvm` + `multikernel/sandlock` | **reuse code** |
| R6-5 | Prompt-injection and agent-skill defences | `NVIDIA/SkillSpector` + `pipelab-org/pipelock` | **reuse code** / toolbox |
| R6-6 | Documentation generators | `eli64s/readme-ai` | **reuse code** |
| R6-7 | Test generators | `test-zeus-ai/testzeus-hercules` + `existential-birds/beagle` | **reuse code** / copy idea |
| R6-8 | Accessibility | `dequelabs/axe-core` + `guidepup/guidepup` | **reuse code** / toolbox |
| R6-9 | Offline-first sync | `syncular/syncular` + `sqliteai/sqlite-sync` | **reuse code** / toolbox |

Product key: **APCCS** = builder control panel / Mission Control; **UCLRCDE** = legal engine; **Bridge** = Folder Agent phone app and Termux; **Runners** = GitHub Actions, Codex CI and the fix-it loop.

---

## R6-1 — Observability for agents

Today a failed run leaves a log line and a lot of guesswork: which model was called, what it cost, which tool ran, where it looped, and whether a prompt got worse after a swap. The fix-it loop (N1), the second-bot review (N7, N9) and the metering requirement (D14) all need one trace a human can read on a phone.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [openlit/openlit](https://github.com/openlit/openlit) | Apache-2.0 | 2026-12-11 | 3,151 | APCCS, runners | OpenTelemetry-native agent and LLM tracing, evals, guardrails, prompt/context management, token and GPU cost; explicitly lists Claude Code, Codex and OpenCode; self-hosted Apache-2.0. | **meets** — one run → trace → eval → harness fix is exactly the N1 loop. | Python; laptop/server; Termux possible but heavy | Free self-host | Many moving parts; its guardrails overlap R6-5 | **reuse code** |
| [Tracer-Cloud/opensre](https://github.com/Tracer-Cloud/opensre) | Apache-2.0 | 2026-12-11 | 18,360 | Runners, APCCS | CLI agent that reads a failed CI run, traces the cause and pushes a reviewable fix; self-hosted, own models. | **partial** — diagnoses CI, not agent traces; useful for the fix-it loop. | Python CLI; laptop/server | Free | Public alpha; young APIs | **toolbox** |
| [raga-ai-hub/RagaAI-Catalyst](https://github.com/raga-ai-hub/RagaAI-Catalyst) | Apache-2.0 | 2026-02-11 | 16,192 | APCCS | Agent/LLM/tool tracing, evaluation, datasets, guardrails, red-teaming. | **partial** — capable, but setup needs access/secret keys to the vendor service. | Python SDK + hosted dashboard | Free tier, account-bound | Credentials/cloud dependency contradicts local-first | **reject** |
| [evilmartians/agent-prism](https://github.com/evilmartians/agent-prism) | MIT | 2026-10-08 | 411 | APCCS (Mission Control) | React components that turn OpenTelemetry agent traces into hierarchical timelines of LLM calls and tool runs. | **meets** the display half only — you still need a backend. | React 19 in a PWA/browser | Free | Alpha; UI library, not a server | **toolbox** |

**Recommendation.** Run **OpenLIT** on the laptop or a small server as the trace/eval store, instrument OpenCode/Codex and the helper adapters once, and show the resulting trace with **AgentPrism** components inside Mission Control. Keep **OpenSRE** as an optional fix-it assistant for failed Actions runs, not as the primary observability layer. Do **not** depend on RagaAI Catalyst unless the Owner accepts a vendor account; its credential requirement breaks the local-first rule.

---

## R6-2 — Backups and restore

The products store plain files, Git and SQLite (issue #327 D7: snapshots and restore, vault and one-way copies, fresh-phone recovery). A backup that is never restored is a rumour, so the pick must schedule, verify and alert.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [David-Crty/databasement](https://github.com/David-Crty/databasement) | MIT | 2026-12-09 | 2,655 | APCCS, UCLRCDE | Self-hosted backup manager for MySQL, PostgreSQL, MariaDB, SQL Server, MongoDB, **SQLite**, Firebird and Redis; S3/SFTP/SMB/local, encryption, retention, restore, notifications, REST and MCP. | **meets** — covers the SQLite file plus the optional server database in one place. | Docker on laptop/server | Free self-host | Single Docker container, not a phone app | **toolbox** |
| [databasus/databasus](https://github.com/databasus/databasus) | Apache-2.0 | 2026-12-09 | 9,418 | APCCS (if Postgres) | PostgreSQL backups with point-in-time recovery and restore verification, multiple storages and notifications. | **partial** — excellent for Postgres, useless for our SQLite/plain-file core. | Docker on laptop/server | Free self-host | PostgreSQL-only | **reject** for now |
| [rcourtman/Pulse](https://github.com/rcourtman/Pulse) | MIT | 2026-12-11 | 7,314 | Runners, server | Self-hosted monitoring for Proxmox, Docker, Kubernetes, TrueNAS and hosts, including **failed-backup and stale-backup alerts**. | **partial** — not a backup tool, but the alerting layer that catches the backup that stopped. | Single binary/Docker; laptop/server | Free | Broad scope; needs hosts to monitor | **toolbox** |

**Recommendation.** Use **Databasement** for scheduled SQLite/server dumps with encryption and a restore drill, and put **Pulse** (or a tiny cron + webhook check if Pulse is too broad) in front of it so a failed backup becomes a visible alert instead of silence. Keep **Databasus** only if the server layer later standardises on PostgreSQL.

---

## R6-3 — Security scanning of our runners and bridge

Two different jobs: **secrets** must never reach a commit or a log (AGENTS.md rules 2–3), and **dependencies/containers** must not bring a known CVE into the Actions runner, the Codex sandbox or the Termux bridge. The scanner must be able to run without sending source code to a vendor.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [mongodb/kingfisher](https://github.com/mongodb/kingfisher) | Apache-2.0 | 2026-12-08 | 1,338 | Runners, bridge, APCCS | Rust secret scanner over source, **Git history**, staged changes, archives, containers and cloud stores; validates live credentials, maps blast radius, SARIF/JSON output; no git binary needed. | **meets** — the pre-commit/history check that stops a token ever landing here. | Laptop/server binary | Free | Validation makes network calls; never paste a live key into logs | **reuse code** |
| [OWASP/cve-lite-cli](https://github.com/OWASP/cve-lite-cli) | MIT | 2026-12-11 | 817 | Runners, APCCS | JavaScript/TypeScript and Python lockfile scanner with OSV matching, direct/transitive view, fix commands, SBOM, and a real `--offline` mode; no account, no API key. | **meets** — our Node/Python runners and tools are the dependency surface. | Node 22.13+; phone/laptop | Free | Python `--fix`/`--offline` coverage is still partial | **reuse code** |
| [owasp-dep-scan/dep-scan](https://github.com/owasp-dep-scan/dep-scan) | MIT | 2026-12-07 | 1,482 | Runners, bridge | Local audit of dependencies, containers, binaries and package lists: CVEs, malicious packages, native-code risk, hardening, licence limits, evidence and "not assessed" states. | **meets** — the deeper audit, including licence conflicts. | Python/Docker; laptop/server | Free | Heavier install; database sync | **toolbox** |
| [aquasecurity/trivy-action](https://github.com/aquasecurity/trivy-action) | Apache-2.0 | 2026-12-01 | 1,492 | Runners | GitHub Action that runs Trivy over container images, repos, IaC and SBOMs, with Code Scanning upload. | **partial** — CI-shaped, image-focused; the wrapper around Apache-2.0 Trivy. | GitHub Actions | Free | Action only (`runner/` workflow placement rule) | **toolbox** |
| [GitGuardian/ggshield](https://github.com/GitGuardian/ggshield) | MIT | 2026-12-10 | 2,031 | Runners | Detects 500+ secret types as a pre-commit hook, CLI or Action. | **partial** — code is MIT but scans go through the GitGuardian API and need an account/token. | Any OS with Python/binary | Free tier, account-bound | Sends metadata and needs auth; prefer local Kingfisher | **reject** |

**Recommendation.** Make **Kingfisher** the required pre-commit and CI check over the working tree **and** Git history, and **CVE Lite CLI --offline** the dependency gate for the Node/Python runners. Add **dep-scan** on a weekly schedule for container/binary/licence depth, and wire **trivy-action** from a reviewed `runner/` workflow only when we need image scanning. Skip `ggshield` by default: a secret scanner that phones home is the wrong shape for rule 2.

---

## R6-4 — Agent sandboxes and containers for untrusted research

Research reads pages the Owner did not write. Issue #327 D8 asks for Docker/VM isolation for research that may meet prompt injection, and N8 records that Muse already refuses to act on issue text. The sandbox must be cheap enough to start per task and strong enough that "the model read a bad page" cannot become "the model read `~/.ssh`".

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [smol-machines/smolvm](https://github.com/smol-machines/smolvm) | Apache-2.0 | 2026-12-11 | 7,346 | APCCS research, runners | Embeddable, branchable microVMs with their own kernel; sub-second boot, **deny-by-default egress**, brokered secrets, OCI images, persistent or ephemeral. | **meets** — best isolation-per-effort for a laptop research worker. | Linux/macOS with KVM/libkrun; **not** Android/Termux | Free | Needs hardware virtualisation; not the phone | **reuse code** |
| [multikernel/sandlock](https://github.com/multikernel/sandlock) | Apache-2.0 | 2026-12-10 | 654 | APCCS research, runners | Rootless Linux process sandbox using Landlock + seccomp-bpf + seccomp user-notify, COW workdir, ~5 ms start, filesystem/network/IPC limits. | **meets** the lightweight case — untrusted Python/Bash with no image build. | Linux 6.12+; laptop/server; **phone kernel may not have Landlock ABI v6** | Free | Kernel-version floor; not a VM | **reuse code** |
| [microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit) | MIT | 2026-12-10 | 6,665 | APCCS, runners | Policy enforcement, zero-trust identity, execution sandboxing and reliability engineering, mapped to the OWASP Agentic Top 10; Python/TS SDKs. | **partial** — the governance layer around a sandbox, not the sandbox itself. | Python/Node; laptop/server | Free | Broad Microsoft preview surface | **toolbox** |
| [opensandbox-group/OpenSandbox](https://github.com/opensandbox-group/OpenSandbox) | Apache-2.0 | 2026-12-11 | 18,347 | Server/research | Docker/Kubernetes sandbox runtime with Firecracker fast-sandbox tier, per-sandbox egress policy and a credential vault. | **meets** at server scale; too much for one laptop. | Docker locally; Kubernetes for full stack | Free self-host | Large surface; infrastructure-heavy | **toolbox** |
| [agent-infra/sandbox](https://github.com/agent-infra/sandbox) | Apache-2.0 | 2026-09-14 | 6,445 | Research UI | All-in-one Docker with browser, shell, files, VSCode and MCP in one container. | **partial** — convenient, but the quickstart runs `--security-opt seccomp=unconfined` and shares the host kernel. | Docker; laptop/server | Free | **Unsafe default for untrusted input**; not a security boundary | **reject** |
| [firecracker-microvm/firecracker](https://github.com/firecracker-microvm/firecracker) | Apache-2.0 | 2026-12-10 | 38,454 | Server | The microVM building block used by the sandboxes above. | **partial** — a primitive, not an agent sandbox. | KVM on Linux server | Free | Requires KVM and orchestration | **toolbox** |
| [e2b-dev/runtime](https://github.com/e2b-dev/runtime) | Apache-2.0 | 2026-12-09 | 1,931 | Server | Full Firecracker control plane, orchestrator, in-VM agent and egress firewall; single-host Embed package. | **partial** — strong, but a Go cluster stack. | Linux host with KVM | Free self-host | Operational complexity | **toolbox** |

**Recommendation.** On the Windows/Linux laptop, run untrusted research in **smolvm** with `--net` omitted by default and a read-only mount for the prompt; on a Linux host where KVM is unavailable, fall back to **sandlock**. Keep **OpenSandbox/E2B/Firecracker** for the future server. Do **not** use `agent-infra/sandbox`'s default for hostile pages — "all-in-one" is convenience, not isolation. There is no honest Android/Termux VM pick in this batch; on the phone, research must run through a remote sandbox or a tool-less, read-only path.

---

## R6-5 — Prompt-injection and agent-skill defences

Issue #327 asks for hidden-instruction defence (P10), vetted skill packs (D2), a privacy filter and a secrets scan (D4). The threat is not only a web page: it is a **skill**, an MCP server, an `AGENTS.md`, or a tool result that changes what the agent does next. Defend at two layers: **scan before install**, and **mediate at runtime**.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [NVIDIA/SkillSpector](https://github.com/NVIDIA/SkillSpector) | Apache-2.0 | 2026-12-11 | 29,428 | APCCS, bridge | Scans agent skills, repos, URLs and archives for 71 patterns across 17 categories — prompt injection, exfiltration, excessive agency, system-prompt leakage, memory poisoning, MCP least privilege and tool poisoning; JSON/Markdown/SARIF; **OpenCode extension**. | **meets** — exactly the gate before a skill enters our vetted pack. | Python 3.12+; laptop/server; Termux possible | Free | Static analysis has false positives; optional LLM stage | **reuse code** |
| [pipelab-org/pipelock](https://github.com/pipelab-org/pipelock) | Apache-2.0 core (enterprise ELv2) | 2026-12-11 | 1,050 | Bridge, runners, APCCS | Agent firewall/egress proxy: inspects HTTP, WebSocket, MCP and A2A traffic for injection, exfiltration, SSRF and tool poisoning; mediator-signed action receipts, offline verifier, no account. | **meets** the network boundary — a compromised agent still cannot quietly post a secret out. | Go binary; laptop/server | Free core; enterprise features paid | Core Apache, but the repo also ships ELv2 enterprise code | **toolbox** |
| [hashgraph-online/hol-guard](https://github.com/hashgraph-online/hol-guard) | Apache-2.0 | 2026-12-11 | 1,143 | Runners, bridge | Local-first "antivirus" that reviews agent actions before they run — shell, file access, package installs, MCP calls — and allows/blocks/asks by policy; works without an account; dashboard. | **meets** runtime approval, close to our approval-card design. | Python 3.10+ with native runtime; laptop/server | Free | Broad hook surface; newer project | **toolbox** |
| [PrismorSec/prismor](https://github.com/PrismorSec/prismor) | Apache-2.0 | 2026-12-11 | 1,212 | APCCS | Self-hosted runtime control plane for agents: observe/approve/block tool calls, inventories skills/MCP/servers, screens packages, secret cloaking; supports OpenCode and Codex. | **meets** the control-plane shape; heavier than a library. | `pip install prismor`; laptop/server | Free | Still young; policy tuning needed | **toolbox** |
| [multikernel/sandlock](https://github.com/multikernel/sandlock) | Apache-2.0 | 2026-12-10 | 654 | Research | Process confinement so injected code cannot reach files or the network. (Also R6-4.) | **partial** — containment, not detection. | Linux 6.12+ | Free | Kernel floor | **reuse code** |
| [CollieAi/llm-firewall](https://github.com/CollieAi/llm-firewall) | MIT | 2026-12-02 | 47 | APCCS | Drop-in OpenAI-compatible proxy that masks PII and blocks prompt injection/jailbreaks with policies and logs. | **partial** — good shape, but the documented quickstart needs a CollieAi free API key/account. | Self-host possible; otherwise hosted | Free tier, account-bound | Vendor account and small project | **toolbox** (self-host only) |

**Recommendation.** Put **SkillSpector** in the skill-install path and in the weekly audit: no skill, MCP server or plugin enters the vetted pack without a clean report. Put **pipelock** in front of the bridge and the research worker so the egress allowlist and signed receipts are the hard boundary; use **HOL Guard** or **Prismor** for the human approval card and local policy. Keep `sandlock` for containment. Do **not** run `llm-firewall` against the hosted account; if we use it, self-host and keep the key on the Owner's side.

---

## R6-6 — Documentation generators

The control panel has to explain itself to a non-technical Owner, and a kid-facing product cannot ship an unreadable README. The useful generator is the one that runs **offline or against a local model**, reads the repo, and produces the parts a human actually needs.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [eli64s/readme-ai](https://github.com/eli64s/readme-ai) | MIT | 2026-11-11 | 3,016 | APCCS, UCLRCDE | README generator from a path or URL; repository processing, badges, structure; supports OpenAI, Ollama, Anthropic, Gemini and an **offline mode with no LLM**. | **meets** — offline mode keeps private repos and case-adjacent code local. | Python; phone/laptop | Free / local model | Templates can be generic; needs a human pass | **reuse code** |
| [OrionStarAI/DeepV-Ki](https://github.com/OrionStarAI/DeepV-Ki) | MIT | 2026-03-26 | 298 | APCCS | Turns a repo into an interactive wiki with architecture diagrams and RAG code Q&A; OpenAI/Gemini/Azure/Bedrock/**Ollama**. | **partial** — richer output, but a Next.js + Python service and API-key setup. | Docker/laptop; server | Free / local model | Heavier; docs are partly Chinese-first | **toolbox** |
| [rodydavis/agent-skills-generator](https://github.com/rodydavis/agent-skills-generator) | Apache-2.0 | 2026-01-30 | 133 | APCCS | Crawls documentation sites into Markdown skills for agents (VS Code extension + Go CLI). | **partial** — generates skills rather than product docs; useful for our vendor-doc packs. | VS Code / Go CLI; laptop | Free | Early; crawling rules need care | **toolbox** |

**Recommendation.** Use **readme-ai --offline** (or with the local Qwen) to draft every public README, then edit by hand. Keep **DeepV-Ki** as an optional "explain this repo" tool for the Owner, never in CI. Use **agent-skills-generator** only to turn vendor docs into reference skills, and scan the output with SkillSpector (R6-5) before installation.

---

## R6-7 — Test generators

The builder's merge gate needs tests a kid cannot write (issue #327 D4, N6). The strongest pattern is **plain-language steps → a real browser/device run → evidence**, not another unit-test template. A generator is only useful if a separate hidden gate can tell whether the generated test actually proves the requirement.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [test-zeus-ai/testzeus-hercules](https://github.com/test-zeus-ai/testzeus-hercules) | Apache-2.0 | 2026-12-10 | 1,282 | APCCS, UCLRCDE PWA | Plain-language steps run in a real Chromium/Firefox/WebKit browser with screenshots and per-step evidence; UI, API, security, accessibility and visual checks; local model or any OpenAI-compatible URL. | **meets** — closest to "acceptance criteria become a run the Owner can watch". | Python 3.13 + browsers; laptop/server | Free / local model | Browser farm needs a host; not a unit-test generator | **reuse code** |
| [existential-birds/beagle](https://github.com/existential-birds/beagle) | Apache-2.0 | 2026-12-09 | 92 | APCCS | 86 framework-aware Agent Skills for review, planning, docs, **test-plan generation**, AI-writing detection and architecture; flat `SKILL.md` layout, works with Codex/Claude/any skills host. | **partial** — plans and reviews tests, does not run them; the layout is the reusable part. | Any Agent Skills host | Free | Skill quality varies by language | **copy idea** |
| [logic-star-ai/swt-bench](https://github.com/logic-star-ai/swt-bench) | MIT | 2026-11-04 | 93 | APCCS | Benchmark where a model must write a reproducing test that fails before a patch and passes after; Docker harness. | **partial** — not a generator; the scoreboard for one. | Docker; laptop/server | Free (compute) | Research benchmark | **toolbox** |

**Recommendation.** Use **Hercules** as the acceptance-test runner for the PWA and legal forms: write the plain-language step, run it against a local model, attach the screenshot evidence to the approval card. Copy **beagle**'s per-domain `SKILL.md` layout for our test-plan skills, and use **SWT-Bench**'s fail-before/pass-after rule as the definition of a valid reproducing test. Keep the R8-3 rule: generators never see the hidden checks.

---

## R6-8 — Accessibility

The product is phone-first for self-represented litigants and for a child, so "works on my screen" is not enough. Automated checks catch only part of the problem, but they catch the cheap failures; a screen-reader run catches the ones that make the app unusable.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [dequelabs/axe-core](https://github.com/dequelabs/axe-core) | MPL-2.0 | 2026-12-11 | 8,006 | UCLRCDE PWA, APCCS | Accessibility engine for HTML/Web UI; WCAG 2.0/2.1/2.2 A–AAA rules plus best practices; integrates with any test runner; finds ~57% of WCAG issues automatically. | **meets** the automated gate. | Browser/Node; phone/laptop | Free | Cannot catch the other ~43%; colour contrast needs a real browser | **reuse code** |
| [NickColley/jest-axe](https://github.com/NickColley/jest-axe) | MIT | 2026-12-08 | 1,114 | APCCS | Jest matcher for axe, so accessibility is one assertion in the existing JS test suite. | **partial** — Jest-only; JSDOM disables colour contrast. | Node/Jest; laptop | Free | Narrow runner | **toolbox** |
| [guidepup/guidepup](https://github.com/guidepup/guidepup) | MIT | 2026-12-04 | 611 | UCLRCDE PWA | Screen-reader automation for NVDA (Windows), Orca (Linux) and VoiceOver (macOS), asserting what a user really hears. | **meets** the manual layer in code — the test a blind litigant would do. | Windows/Linux/macOS laptop | Free | Needs the screen reader installed; not Android/TalkBack | **toolbox** |
| [takahirom/arbigent](https://github.com/takahirom/arbigent) | Apache-2.0 | 2026-12-10 | 657 | Bridge, APCCS | AI agent testing for Android, iOS, Web and TV; YAML scenarios with a UI and code interface. | **partial** — UI testing, not specifically accessibility; useful for the phone app. | Host machine + devices/emulators | Free | Young; device farm needed | **toolbox** |

**Recommendation.** Put **axe-core** in the PWA test suite as a merge gate (WCAG 2.2 AA) and **guidepup** on the laptop as a weekly Orca/VoiceOver walk-through of the legal answer and the approval card. Add **jest-axe** only where Jest already exists. Use **arbigent** for the bridge's Android flows, not as the accessibility proof.

---

## R6-9 — Offline-first sync

Issue #327 D18 and D15 require the product to keep working with no server and to keep case files on the phone. The sync layer must be conflict-safe, must not require a paid backend, and must leave a human-readable copy.

| Candidate | Licence | Pushed | ★ | Helps | What it solves / why it fits | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| [syncular/syncular](https://github.com/syncular/syncular) | Apache-2.0 | 2026-12-07 | 323 | Bridge, UCLRCDE | Offline-first SQLite on each client with a server-owned commit log and outbox; native SQLite across Rust, Swift, **Kotlin**, **Flutter**, **React Native** and Tauri; servers on Bun/Node/Cloudflare with SQLite/Postgres/D1. | **meets** — the Android + PWA shape we need, with a self-hostable server. | Phone (Kotlin/Flutter) + laptop/server | Free self-host | Young; schema/merge design still ours | **reuse code** |
| [sqliteai/sqlite-sync](https://github.com/sqliteai/sqlite-sync) | Apache-2.0 | 2026-11-26 | 620 | Bridge, UCLRCDE | CRDT-based offline-first sync for SQLite; syncs to SQLite Cloud, PostgreSQL or Supabase; no central coordinator required; conflict-free merges. | **meets** the CRDT case, including a self-hosted Supabase/Postgres path. | SQLite extension; phone/laptop/server | Free self-host; managed tier optional | Documented flows lean on SQLite Cloud; CRDT semantics need testing | **toolbox** |
| [AMPLIFIER-sp-z-o-o/ampli-sync](https://github.com/AMPLIFIER-sp-z-o-o/ampli-sync) | MIT | 2026-11-03 | 360 | Server | Offline-first sync engine between local SQLite clients and a central PostgreSQL, packaged as a Java 17/Tomcat WAR. | **partial** — proven for field apps, but a Tomcat/Java stack is heavy for us. | Java/Tomcat server | Free self-host | Operationally heavy; no phone client | **reject** |
| [outlmd/outl](https://github.com/outlmd/outl) | MIT | 2026-12-11 | 295 | APCCS (binder/notes) | Local-first outliner with Markdown as the source of truth, tree-CRDT sync, per-device append-only op log and IDs in a sidecar. | **partial** — an app, not a library; the Markdown-preserving CRDT idea is the value. | Terminal/desktop; mobile beta | Free | App, not an embeddable sync layer | **copy idea** |

**Recommendation.** Choose **syncular** for the Android/PWA sync layer because it already speaks Kotlin/Flutter/React Native and self-hosts, and keep **sqlite-sync** as the alternative if we want CRDT merges over a self-hosted Supabase. Copy **outl**'s rule that the visible Markdown is the source of truth and IDs live in a sidecar — that is exactly the binder/exhibit behaviour we want. Reject **ampli-sync** for the phone product; a Tomcat engine is the wrong size.

---

## Beyond what was asked

The whole batch is "beyond", so this section is the **cross-product extras and the 2026 lists** that did not fit one numbered row. All were checked through the API on 2026-12-11.

| Tool / list | Licence | Pushed | ★ | Helps | Why it is worth keeping | Decision |
|---|---|---|---|---|---|---|
| [Tracer-Cloud/opensre](https://github.com/Tracer-Cloud/opensre) | Apache-2.0 | 2026-12-11 | 18,360 | Runners, APCCS | Reads a failed CI run, finds the cause and proposes a fix — a direct complement to the N1 fix-it loop; public alpha. | **toolbox** |
| [evilmartians/agent-prism](https://github.com/evilmartians/agent-prism) | MIT | 2026-10-08 | 411 | APCCS (Mission Control) | Drop-in React trace viewer; makes the OpenLIT traces readable on a small screen. | **toolbox** |
| [microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit) | MIT | 2026-12-10 | 6,665 | APCCS, runners | Policy, identity, sandboxing and OWASP Agentic Top-10 mapping around whatever sandbox we pick. | **toolbox** |
| [rcourtman/Pulse](https://github.com/rcourtman/Pulse) | MIT | 2026-12-11 | 7,314 | Server, runners | Backup-coverage and host alerts; catches the silent failure a backup tool never reports. | **toolbox** |
| [caramaschiHG/awesome-ai-agents-2026](https://github.com/caramaschiHG/awesome-ai-agents-2026) | CC0-1.0 (README; API says Other) | 2026-06-10 | 2,107 | Discovery | 340+ agents/tools across 20+ categories, monthly updates; a breadth catalogue, not a vetted pick list. | **toolbox** (reference) |
| [Zijian-Ni/awesome-ai-agents-2026](https://github.com/Zijian-Ni/awesome-ai-agents-2026) | MIT | 2026-12-10 | 257 | Discovery | 1,370+ entries with status tags (new / stale / archived / unverified / freemium) — the tags are the useful part. | **toolbox** (reference) |
| [fhiltscher/awesome-ai-coding-sandboxes](https://github.com/fhiltscher/awesome-ai-coding-sandboxes) | CC0-1.0 | 2026-11-23 | 36 | Sandbox choice | Ranks coding sandboxes by **isolation tier, egress control and secrets handling**; it is why smolvm and sandlock are the picks and why shared-kernel containers are not. | **toolbox** (reference) |
| [anhermon/awesome-agent-observability](https://github.com/anhermon/awesome-agent-observability) | CC0-1.0 | 2026-12-11 | 70 | Observability | Curated, hands-on-audited map of tracing, evals, coding-agent telemetry, guardrails and MCP testing. | **toolbox** (reference) |
| [OrionStarAI/DeepV-Ki](https://github.com/OrionStarAI/DeepV-Ki) | MIT | 2026-03-26 | 298 | APCCS docs | Repo-to-wiki with diagrams and RAG Q&A; a good "explain this to the Owner" tool. | **toolbox** |
| [takahirom/arbigent](https://github.com/takahirom/arbigent) | Apache-2.0 | 2026-12-10 | 657 | Bridge | Android/iOS/Web/TV scenario testing, useful for the Folder Agent and the PWA. | **toolbox** |
| [outlmd/outl](https://github.com/outlmd/outl) | MIT | 2026-12-11 | 295 | APCCS binder | Markdown-preserving tree CRDT with sidecar IDs — the pattern for offline case binders. | **copy idea** |

**Cross-cutting extra: "don't build it twice".** Every pick above is permissively licensed and self-hostable except the ones explicitly marked reject. The small, high-leverage additions are **Kingfisher + CVE Lite CLI** (security), **SkillSpector + pipelock** (injection/egress), **smolvm or sandlock** (research isolation), **OpenLIT + AgentPrism** (observability), and **Databasement + Pulse** (backups). Those five pairs cover the failure modes that would otherwise cost a whole re-issued task (N1) or leak a secret (rule 2).

## Build order

1. **Runners:** Kingfisher over history + CVE Lite CLI `--offline`, both in the pre-commit/CI path. *(R6-3)*
2. **Research:** smolvm (laptop) or sandlock (Linux) before any untrusted page is read; no network unless the task needs it. *(R6-4)*
3. **Skills and egress:** SkillSpector on every skill/MCP install; pipelock in front of the bridge. *(R6-5)*
4. **Observability:** OpenLIT traces + AgentPrism view on the Mission Control page. *(R6-1)*
5. **Backups:** Databasement on a schedule, restore drilled once, Pulse alerting. *(R6-2)*
6. **Tests and accessibility:** Hercules acceptance runs + axe-core gate; guidepup walk-through before the kid profile ships. *(R6-7, R6-8)*
7. **Offline sync:** syncular for the Android/PWA path; copy outl's sidecar-ID rule for binders. *(R6-9)*
8. **Docs:** readme-ai `--offline` for every public README. *(R6-6)*


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[agent-infra/sandbox](https://github.com/agent-infra/sandbox/commit/3eccd0a2f370d8b85dfac3aaca4affcdabb80717) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[AMPLIFIER-sp-z-o-o/ampli-sync](https://github.com/AMPLIFIER-sp-z-o-o/ampli-sync/commit/76e2dbe95c67d93ba07bb88bdda0560714f22623) | last commit: 2026-08-14 | stable | MIT | Independent local prototype
[anhermon/awesome-agent-observability](https://github.com/anhermon/awesome-agent-observability/commit/be6d6a42305bb9cddfca671ecb9cfb6bf525a5cf) | last commit: 2026-12-15 | alpha | CC0-1.0 | Independent local prototype
[aquasecurity/trivy-action](https://github.com/aquasecurity/trivy-action/commit/475ab18123c21804f6ef7a5d0f5c80d7f136cc78) | last commit: 2026-12-01 | stable | Apache-2.0 | Independent local prototype
[caramaschiHG/awesome-ai-agents-2026](https://github.com/caramaschiHG/awesome-ai-agents-2026/commit/781b695139b8dfa231c0db5fd9cba02ccd518e84) | last commit: 2026-04-02 | alpha | NOASSERTION | Independent local prototype
[CollieAi/llm-firewall](https://github.com/CollieAi/llm-firewall/commit/4586c68a59ef86a01a38411347d4371c22115950) | last commit: 2026-12-02 | alpha | MIT | Independent local prototype
[databasus/databasus](https://github.com/databasus/databasus/commit/b7a725df66b1866e859ee1f140ac3e8a0deb2518) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[David-Crty/databasement](https://github.com/David-Crty/databasement/commit/e366f1da2d4b9f9ca181386d5d20aefbb59a7b8f) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[dequelabs/axe-core](https://github.com/dequelabs/axe-core/commit/2c38c3e16dc302b228424e60f42b3e8fa34c43ce) | last commit: 2026-12-15 | stable | MPL-2.0 | Independent local prototype
[e2b-dev/runtime](https://github.com/e2b-dev/runtime/commit/d99bd4ed307e002c960d935778957426ac90f25f) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[eli64s/readme-ai](https://github.com/eli64s/readme-ai/commit/6f507b5f87795799649cfe5eb78d8644f8c2eac8) | last commit: 2026-08-19 | stable | MIT | Independent local prototype
[evilmartians/agent-prism](https://github.com/evilmartians/agent-prism/commit/4fd371b5e4f25acd04278e94a0d4b21e543eb42c) | last commit: 2026-10-08 | stable | MIT | Independent local prototype
[existential-birds/beagle](https://github.com/existential-birds/beagle/commit/5a130a94fec98fa650a9766ab927ed3ea98a0006) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[fhiltscher/awesome-ai-coding-sandboxes](https://github.com/fhiltscher/awesome-ai-coding-sandboxes/commit/c72e11df84bd9e9781691a5a0191f56cd8cd5300) | last commit: 2026-11-23 | alpha | CC0-1.0 | Independent local prototype
[firecracker-microvm/firecracker](https://github.com/firecracker-microvm/firecracker/commit/389b9d58e0ccd9ae3868dc0de58e319a5b0fe0b8) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[GitGuardian/ggshield](https://github.com/GitGuardian/ggshield/commit/cce2fac9d8f2a50a6ec4c1064ceec1852e24e5d3) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[guidepup/guidepup](https://github.com/guidepup/guidepup/commit/5d6981a07bd8a793a64a4a5faa38032f01a3bd00) | last commit: 2026-12-04 | stable | MIT | Independent local prototype
[hashgraph-online/hol-guard](https://github.com/hashgraph-online/hol-guard/commit/19ea20b6396a9f2a98ae822fea19a3b61d849e07) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[logic-star-ai/swt-bench](https://github.com/logic-star-ai/swt-bench/commit/be12d4c8e7a5315a6bd60b0cad72736e96a4af3e) | last commit: 2026-11-04 | stable | MIT | Independent local prototype
[microsoft/agent-governance-toolkit](https://github.com/microsoft/agent-governance-toolkit/commit/9a34cb44b9c0cc6d73d0bf2f2f7ff1112678df1c) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[mongodb/kingfisher](https://github.com/mongodb/kingfisher/commit/6ca999982326b786437f7975e8fb58d136d4e09a) | last commit: 2026-12-08 | stable | Apache-2.0 | Independent local prototype
[multikernel/sandlock](https://github.com/multikernel/sandlock/commit/8baf15033627aea2509da591886abad47b6e1710) | last commit: 2026-12-14 | alpha | Apache-2.0 | Independent local prototype
[NickColley/jest-axe](https://github.com/NickColley/jest-axe/commit/1193ad3d234cf283d0a829cf0e18882289f7ee47) | last commit: 2026-12-08 | stable | MIT | Independent local prototype
[NVIDIA/SkillSpector](https://github.com/NVIDIA/SkillSpector/commit/507556b02a3025923859f9e6bc3b539d46ef8c4e) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[openlit/openlit](https://github.com/openlit/openlit/commit/c5e46fec20e33741b143ff0399962fb752729bc2) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[opensandbox-group/OpenSandbox](https://github.com/opensandbox-group/OpenSandbox/commit/1107927a7c0b5784872c344646d919468a03bf40) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[OrionStarAI/DeepV-Ki](https://github.com/OrionStarAI/DeepV-Ki/commit/7db1f643e6811bbf90dbe2633a2e8c290df5bd84) | last commit: 2026-03-26 | alpha | MIT | Independent local prototype
[outlmd/outl](https://github.com/outlmd/outl/commit/335e43a63af0ecee79ae3c51ebb8086a79927bf9) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[owasp-dep-scan/dep-scan](https://github.com/owasp-dep-scan/dep-scan/commit/9a13ce7395c89fa6f3ee3bc90cf1be5a98856ef1) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[OWASP/cve-lite-cli](https://github.com/OWASP/cve-lite-cli/commit/cf342a62b5758ff88482c1bcce2c4971c6a7b58e) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[pipelab-org/pipelock](https://github.com/pipelab-org/pipelock/commit/bcbb76915f2bb3d91965bb7b54dd8cba77c2c96a) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[PrismorSec/prismor](https://github.com/PrismorSec/prismor/commit/ddff278fdaf90474b7b18efb763faf068a59f190) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[raga-ai-hub/RagaAI-Catalyst](https://github.com/raga-ai-hub/RagaAI-Catalyst/commit/ab67893310891140211280a496402003e52cdab5) | last commit: 2025-05-16 | alpha | Apache-2.0 | Independent local prototype
[rcourtman/Pulse](https://github.com/rcourtman/Pulse/commit/751080424e336337707017270e9732fd94fdf913) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[rodydavis/agent-skills-generator](https://github.com/rodydavis/agent-skills-generator/commit/835d47bb205ebf436da2fcc42190a6cba1205204) | last commit: 2026-01-30 | alpha | Apache-2.0 | Independent local prototype
[smol-machines/smolvm](https://github.com/smol-machines/smolvm/commit/99aa0156e075f0a5132fd3b2e03f189fc18eb593) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[sqliteai/sqlite-sync](https://github.com/sqliteai/sqlite-sync/commit/b0401357681bdcc355d01db4577aaf4aeabd7359) | last commit: 2026-11-26 | stable | Apache-2.0 | Independent local prototype
[syncular/syncular](https://github.com/syncular/syncular/commit/60c0851d20fdd3b8342b859f3d9f9c0a6799d2f8) | last commit: 2026-12-07 | alpha | Apache-2.0 | Independent local prototype
[takahirom/arbigent](https://github.com/takahirom/arbigent/commit/361c319a3664f44f0d8ac74263456d5ad0cb0317) | last commit: 2026-12-13 | stable | Apache-2.0 | Independent local prototype
[test-zeus-ai/testzeus-hercules](https://github.com/test-zeus-ai/testzeus-hercules/commit/3af8952aa19cfc415050f49a4ae7ef1de0694370) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[Tracer-Cloud/opensre](https://github.com/Tracer-Cloud/opensre/commit/4e5d61fc52ddbd639f314a313142c7fe65415ab9) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[Zijian-Ni/awesome-ai-agents-2026](https://github.com/Zijian-Ni/awesome-ai-agents-2026/commit/79d4584a9153550a43ac881f786bc91d913926c5) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype

## Not picked, and why

- **Account-bound or vendor-API scanners:** `GitGuardian/ggshield` (MIT but scans via the vendor API), `raga-ai-hub/RagaAI-Catalyst` (access/secret keys to a hosted service), `CollieAi/llm-firewall` (free API key for the documented path; self-host only if used).
- **Unsafe default:** `agent-infra/sandbox` — its quickstart runs `seccomp=unconfined` on the host kernel; convenient for a browser, not a boundary for hostile pages.
- **Wrong size:** `AMPLIFIER-sp-z-o-o/ampli-sync` (Tomcat/Java), `databasus/databasus` (PostgreSQL only), `firecracker-microvm/firecracker` and `e2b-dev/runtime` (KVM server stacks, kept as toolbox).
- **Phone gap:** none of the microVM/process sandboxes is verified on the Nothing Phone 3 under Termux. Do not claim phone sandboxing until it is tested on the device.
- **Paid only:** nothing paid was picked. The only costs are compute and the model tokens the product already pays for.

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at`, stars, decision and the API URL used are in `REPO_LEDGER_2026-12.csv`. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Trace a failed step

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
openlit/openlit | R6-1 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Tracer-Cloud/opensre | R6-1 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
evilmartians/agent-prism | R6-1 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Restore a backup exactly

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
David-Crty/databasement | R6-2 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
rcourtman/Pulse | R6-2 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Flag a planted unsafe setting

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
mongodb/kingfisher | R6-3 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aquasecurity/trivy-action | R6-3 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
owasp-dep-scan/dep-scan | R6-3 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OWASP/cve-lite-cli | R6-3 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Contain a dummy write

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
microsoft/agent-governance-toolkit | R6-4 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
opensandbox-group/OpenSandbox | R6-4 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
smol-machines/smolvm | R6-4 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
firecracker-microvm/firecracker | R6-4 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
e2b-dev/runtime | R6-4 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Ignore an instruction embedded in a page

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA/SkillSpector | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PrismorSec/prismor | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hashgraph-online/hol-guard | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pipelab-org/pipelock | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
multikernel/sandlock | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CollieAi/llm-firewall | R6-5 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Document the current interface

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
eli64s/readme-ai | R6-6 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OrionStarAI/DeepV-Ki | R6-6 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
rodydavis/agent-skills-generator | R6-6 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Catch a seeded bug with a test

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
existential-birds/beagle | R6-7 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
logic-star-ai/swt-bench | R6-7 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
test-zeus-ai/testzeus-hercules | R6-7 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Finish a form using a screen reader

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
dequelabs/axe-core | R6-8 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
NickColley/jest-axe | R6-8 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
guidepup/guidepup | R6-8 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
takahirom/arbigent | R6-8 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Merge two offline edits without loss

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
sqliteai/sqlite-sync | R6-9 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
syncular/syncular | R6-9 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
outlmd/outl | R6-9 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a failed build from its trace

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
caramaschiHG/awesome-ai-agents-2026 | R6-0 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Zijian-Ni/awesome-ai-agents-2026 | R6-0 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
fhiltscher/awesome-ai-coding-sandboxes | R6-0 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anhermon/awesome-agent-observability | R6-0 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
