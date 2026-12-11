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

## Not picked, and why

- **Account-bound or vendor-API scanners:** `GitGuardian/ggshield` (MIT but scans via the vendor API), `raga-ai-hub/RagaAI-Catalyst` (access/secret keys to a hosted service), `CollieAi/llm-firewall` (free API key for the documented path; self-host only if used).
- **Unsafe default:** `agent-infra/sandbox` — its quickstart runs `seccomp=unconfined` on the host kernel; convenient for a browser, not a boundary for hostile pages.
- **Wrong size:** `AMPLIFIER-sp-z-o-o/ampli-sync` (Tomcat/Java), `databasus/databasus` (PostgreSQL only), `firecracker-microvm/firecracker` and `e2b-dev/runtime` (KVM server stacks, kept as toolbox).
- **Phone gap:** none of the microVM/process sandboxes is verified on the Nothing Phone 3 under Termux. Do not claim phone sandboxing until it is tested on the device.
- **Paid only:** nothing paid was picked. The only costs are compute and the model tokens the product already pays for.

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at`, stars, decision and the API URL used are in `REPO_LEDGER_2026-12.csv`. No secret, key, token, IP address or private case file appears in this file.*
