# SOLUTIONS R15 — the software factory: match or beat the name brands, repair itself, scale to millions

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: one isolated, self-healing, build-and-test-first pipeline that runs a coding job start to finish, opens a draft PR only when green, and hands the merge tap to the Owner.

This is **research batch R15** (issue #382). Inputs and rules are `gh issue view 327`: repos pushed on or after **2026-01-01**, the licence gate, **no new paid picks for our own build**, never invent a repo, public text only, one PR. The Owner's 11 Dec notes ask for a factory **more like Codex** (fewer failed tests), that **does not have to be Docker or a VM**, that names every proven way to run one, and that could **serve millions** later. This is research only; the separate Docker build-out is fed by it and may be replaced by a better pick here.

**How this was checked.** Every repository below was opened through the GitHub REST API on **2026-12-11**; `pushed_at`, stars, licence and the default-branch SHA are that day's values. Every repo's API URL is in `REPO_LEDGER_2026-12.csv`. I read the **README, the architecture docs and the source files that do the work** for the main picks, and I name the file and the commit below. Papers came from the arXiv API on 2026-12-11 and are quoted only from their abstracts; cards are named where they exist. **Nothing was installed, run, or paid for** — where I could not run a repo's example, I say so and mark claims **NOT CHECKED** rather than repeat them.

**Paper library, topic 8.** Issue #385 adds topic 8, "Software factory", to `research/arxiv/recon.py`, but at the time of writing the 2026 index still has **topics 1–7 only** (topic counts: 1=200, 2=362, 3=210, 4=683, 5=937, 6=512, 7=562; 1368 cards). **Topic 8 has no cards yet**, so I used the closest existing cards (`2612.01448`, `2612.02421`, `2611.37957`) plus direct arXiv reads and say so where a claim is uncarded.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL, ISC = `reuse code` allowed. GPL/AGPL = flag, **idea only**. No licence / `NOASSERTION` = **idea only**. CC lists = reference only.

**One-line answer.** Run **one job per fresh, disposable environment**, carry the plan and the failure history in **plain files**, use **one cached container image per stack**, run **build → test → parse → diagnose** before spending a model token, **classify the failure first** (code / flaky / infrastructure / configuration), repair only the code/config cases with a **round cap**, gate on tests + lint + critic + screenshots, open a **draft PR**, and let the Owner tap merge. For **$0 now** that is GitHub Actions hosted runners + GHCR-cached devcontainers + `act`/SWE-ReX for local parity. To **scale to millions**, lift the same job contract onto **Kora** (Kubernetes, per-run Landlock sandbox, warm pools, queue) with Firecracker/Kata/gVisor underneath, Bazel/Nix remote cache, and a merge queue.

---

## Part A — the name-brand factories, what each does best

| Factory | Isolation and setup | Test before PR / gates | Repair loop | Scale | Published result (date, source) | Price |
|---|---|---|---|---|---|---|
| **OpenAI Codex** (cloud + CLI) | Cloud: managed container per task. CLI/local: OS sandbox — **Seatbelt** on macOS, **Landlock** on Linux, restricted token on Windows (`codex-rs/core/src/sandboxing/mod.rs`, `codex-rs/cli/src/debug_sandbox/seatbelt.rs` @ `d5532b08a11d`). Network off by default. | Cloud runs the repo's own tests; approval model gates commands/patches; one branch, one PR. | Agent loop with command/patch approval; rounds bounded by the turn, not a fixed repair budget. | Managed cloud, parallel tasks, per-user quota. | SWE-bench Verified **NOT CHECKED**; OpenAI itself retired Verified on 2026-02-23 (`openai.com`, "Why we no longer evaluate SWE-bench Verified") because 59.4% of an audited hard subset had flawed tests. | Included in ChatGPT plans; API usage billed; CLI open source. |
| **Devin** (Cognition) | Cloud VM + its own IDE per session; parallel Devins each get a VM. | Runs tests/commands in the VM; Interactive Planning before code. | Plan → code → run → fix inside the session. | Parallel sessions on Cognition cloud. | 13.86% SWE-bench Verified (Cognition, 2024); **2026 result NOT CHECKED**. | From **$20/mo** + ACU usage (public pricing). |
| **GitHub Copilot coding agent** | Runs in a **GitHub Actions**-backed sandbox, a cloud sandbox, or a **custom environment**; setup via `copilot-setup-steps.yml`; larger/self-hosted runners and Windows optional. | The repo's workflows are the gate; Copilot code review is separate; **one branch, one PR**, ~59-minute session cap. | Agent iterates inside the session until CI/its own checks pass; no multi-round supervisor by default. | GitHub-hosted or self-hosted runner fleets. | **NOT CHECKED**. | Bundled with Copilot plans; consumes Actions minutes. |
| **Google Jules** | Cloud VM on a connected GitHub repo. | Runs tests in the VM; returns a branch/PR. | Session loop. | Google cloud. | **NOT CHECKED**. | Free during preview; pricing **NOT CHECKED**. Reported wind-down **2026-12-31** — verify before citing. |
| **Factory.ai** | Droid runs locally or in cloud. | Runs tests/commands; review station in the pipeline product. | Agent loop. | Multi-tenant SaaS. | Code Droid technical report 2024-06-18; current SWE-bench **NOT CHECKED**. | Free $0 BYO inference; Pro **$20**; Plus **$100**; Max **$200**; Teams **$60/seat + $40**. |
| **Cursor background agents** | A **dedicated VM per agent** with its own environment; parallel; hibernate/resume. | Runs the project's tests in the VM. | Agent loop; environment setup quality decides outcome (Cursor blog, 2026-06-02, "the development environment is the product"). | Cursor cloud VM fleet. | **NOT CHECKED**. | Cursor plans + usage. |
| **OpenHands** | Docker runtime; self-hosted control center runs OpenHands, Claude Code, Codex, Gemini, Pi, OpenCode or any ACP agent across local/remote/cloud backends (MIT, `7ff6819a0cb4`). | The agent runs tests; the runtime is the sandbox. | Agent loop; runtime can be swapped. | Self-hosted, horizontally scalable. | **NOT CHECKED**. | Infra cost only (open source). |
| **SWE-agent + SWE-ReX** | `SWE-ReX` gives one runtime interface with **Docker, local, Modal, Fargate, Daytona, remote** deployments (`src/swerex/deployment/docker.py`, `local.py` @ `5c995c365dfb`); `SWE-agent` drives it (`sweagent/environment/swe_env.py` @ `3ea751c087f3`). | `run_batch` + the SWE-bench harness. | Agent loop with env reset/restart per attempt. | Parallel batch evaluation. | **mini-SWE-agent 65% SWE-bench Verified** (swebench.com, Jul 2025 run; checked 2026-12-11) in ~100 lines (`SWE-agent/mini-swe-agent` @ 10509★). | Infra + model cost. |
| **Sweep** | Hosted agent on GitHub issues. | Opens PRs; CI runs. | Limited. | Hosted. | **NOT CHECKED**. | **NOT CHECKED**. `sweepai/sweep` is `NOASSERTION` and last pushed **2025-09-18**, so it fails the date gate — background only. |
| **Amp** (Sourcegraph) | **"Orbs"**: a fresh cloud computer per thread, repo cloned, setup script run, plugins/secrets/tools injected, sleep/resume; macOS/iOS cloud Macs. | Build/test inside the Orb; screenshots, video and a live URL as proof. | Agent loop; automations can be triggered by CI failure, webhook, Linear or Slack. | Sourcegraph cloud. | **NOT CHECKED**. | **NOT CHECKED**. No public repo: `sourcegraph/amp` returns 404. |
| **Andon** (one-person factory) | Local/git-native workers; no cloud isolation. | Gate tiers **A/B/C** (`internal/gate/decide.go` @ `c89c1dca120c`). | **Retro loop** reads records and opens improvement PRs to skills/prompts (ADR-0028); recurring-failure detection (`internal/retro/patterns.go`). | One person / small team. | None published. | Free (Apache-2.0). |
| **Kora** (agent factory control plane) | Kubernetes; per-run sandbox under **Landlock ABI ≥ 2** (`backend/internal/agents/sandbox/landlockmode/landlockmode.go` @ `95262447395e`), warm tenant pod pools. | `merge-queue-tested` action checks the queue tree equals the PR head tree and named checks passed (`.github/actions/merge-queue-tested/action.yml`). | Run queue with stale-claim reclaim and transient retry (`backend/internal/agents/run_scheduler.go`). | Multi-tenant by design; built for fleet scale. | None published. | Self-hosted (Apache-2.0). |

### The design that takes the best of each

- **From Codex:** the *policy* split — sandbox mode + approval mode, **network off by default**, and a patch tool that is separate from shell. Keep `SandboxPolicy` as the single place that decides what a job may read, write and reach.
- **From Devin:** **plan before code**, one environment per job, run jobs in parallel, and never reuse a dirty workspace.
- **From Copilot:** a **setup-steps file** (`copilot-setup-steps.yml` shape) as the exact contract between "environment" and "job", and **one branch / one PR** per job.
- **From Jules:** a **thin API + web + CLI** over the same job queue, so the phone, the bot and a future app all use one interface.
- **From Factory:** **diagnose before fix** — classify the failure as code / flaky / infrastructure / configuration, and only pay for a code fix when it is code. Use a **different-vendor reviewer** with a small revision cap.
- **From Cursor:** treat **the environment as the product**; hibernate/resume and let setup quality, not prompt tweaks, carry reliability.
- **From OpenHands / SWE-ReX:** a **runtime interface** so the same harness runs on local, Docker, CI and cloud. This is how "passes here, fails there" dies.
- **From SWE-agent:** a **batch runner + benchmark harness** so we can measure the factory, not guess.
- **From Amp:** a **per-thread computer** with the setup script baked in, and **visual proof** (screenshot/live URL) for UI jobs.
- **From Andon:** the **gate tiers** and the **retro→improvement-PR** loop, so the factory gets better each week.
- **From Kora:** **per-run Landlock**, **warm pools**, **transient retry with a stale-claim queue**, and a **tree-equality merge check**.

**Where this beats them.** None of the open brands ships all five together: (1) a **$0 path for one person** on free GitHub Actions minutes; (2) the **same container locally, on CI, and in cloud**; (3) **failure classification before spending model tokens**; (4) an **explicit repair round cap** with one plain escalation note; (5) **learning from past fixes**. That combination is the target.

---

## Part B — every proven way to run the factory (not only Docker)

Isolation strength: **weak** = process sandbox only; **strong** = kernel/VM boundary. "GH Actions" means GitHub-hosted runners; "phone" means a Nothing Phone (3), arm64, Termux. "GH-hosted" runners do **not** expose `/dev/kvm`, so Firecracker/Kata need self-hosted metal or nested-virt; gVisor is user-space and does run there.

| Way to run | Isolation | Start-up | Caching | $0 for one person | At millions | Runs on |
|---|---|---|---|---|---|---|
| **Docker / Podman (rootless)** | **Strong-ish** (namespaces, cgroups, seccomp) | seconds (image pull first time) | layer cache, registry | Yes on GH Actions; laptop yes | Yes, but one daemon per host; needs orchestration | GH Actions; **not** privileged on phone (use proot only) |
| **Firecracker microVM** | **Strong** (hardware VM, minimal devices) | ~125 ms boot, snapshot restore | rootfs/dm-snapshot, warm pools | No (needs KVM + host) | Yes — this is the Lambda/Fargate model (`firecracker-microvm/firecracker` @ `9b58cc993068`) | self-hosted Linux only; **not** GH-hosted, **not** phone |
| **Kata Containers** | **Strong** (VM-isolated OCI) | seconds | OCI layers + VM template | No (needs virt) | Yes, Kubernetes-native (`kata-containers/kata-containers` @ `523d9b360e14`) | self-hosted / bare metal |
| **gVisor (`runsc`)** | **Strong** (user-space app kernel) | sub-second to seconds | OCI layers | Yes on GH Actions (no KVM) | Yes, GKE sandbox style (`gvisor/gvisor` @ `a1f3046b4f14`) | GH Actions; Linux |
| **Nix** | not isolation by itself | cache hit fast, build slow | **content-addressed binary cache** | Yes (`NixOS/nix`, LGPL-2.1 — tool, not vendored) | Yes with a binary cache | GH Actions; Termux via community Nix (flag) |
| **Bazel / remote execution + cache** | via the runner | cache hit fast | **remote cache + RBE** | Yes on GH Actions (`bazelbuild/bazel` @ `0595c3175280`) | Yes — the big-monorepo answer | GH Actions; server for RBE |
| **Dev Containers** | inherits Docker | seconds after build | image + `.devcontainer-lock.json` | Yes (`devcontainers/cli` @ `af189f023cac`) | Yes, as the image contract | GH Actions; not phone |
| **Dagger** | container functions | seconds | **content-addressed, local=CI** | Yes (`dagger/dagger` @ `e4546550cf20`) | Yes | GH Actions; Linux |
| **`act`** (local GitHub Actions) | Docker | seconds | Docker layers | Yes (`nektos/act` @ `9ae6f10002ba`) | dev-only | laptop/CI; not phone |
| **`SWE-ReX` runtime** | Docker / local / remote | seconds | image layers | Yes (`SWE-agent/SWE-ReX` @ `5c995c365dfb`) | Yes with remote/Fargate | GH Actions + local |
| **OpenHands runtime** | Docker | seconds | image layers | Yes (MIT) | Yes | GH Actions + local |
| **pullrun** | **Firecracker microVM** (or Apple VM / Linux container) | **~150 ms** snapshot restore | snapshot | Yes if you have KVM (`pullrun/pullrun` @ `a7406348527b`) | Single node per install; scale by many nodes | Linux x86_64/arm64 + macOS; **not** GH-hosted, **not** phone |
| **Containarium** | **unprivileged LXC + eBPF egress** (opt-in) | seconds | image layers | Yes (`FootprintAI/Containarium` @ `64574fbf11b3`) | Multi-tenant toolbox, heavy | self-hosted Linux/K8s |
| **E2B** | Firecracker microVM (managed) | ~150 ms resume | snapshot | Free tier limited; **paid** beyond | Yes (managed) | SDK from GH Actions/phone; service is paid |
| **Modal** | managed sandboxes | fast | image + snapshot | Free credits, then **paid** | Yes | SDK; service paid |
| **Codespaces / Gitpod / Ona** | managed container (Codespaces, Ona) | seconds-minutes | prebuilds | Codespaces free minutes; Ona AGPL self-host | Yes | cloud |
| **Daytona** | managed dev env | seconds | prebuilds | **Archived, `NOASSERTION`** → idea only | n/a | skip |
| **GitHub Actions hosted** | VM per job | ~seconds-minutes | Actions cache | **Yes — free minutes for public repos** | yes, with queues | GH Actions |
| **`runs-on` / ARC** | ephemeral self-hosted runners | fast | runner image | No (AWS cost) but 4–15× cheaper claim | Yes (`runs-on/runs-on` MIT; `actions/actions-runner-controller` Apache-2.0) | self-hosted |
| **Merge queue** | n/a | n/a | n/a | Yes (`uber/submitqueue` @ `09e80cbdbef5`; GitHub native queue) | Yes | GH Actions |
| **proot / udocker on phone** | **weak** | slow | none | Yes | No | phone only; `udocker` pushed 2025-08-13 → fails date gate, background |

**Read:** for **$0 now**, the honest stack is **GitHub Actions hosted + Dev Containers image cached in GHCR + `act`/SWE-ReX for local parity**. For **millions**, the same image contract moves under **Kora + gVisor/Firecracker/Kata**, with **Bazel/Nix remote cache** and a **merge queue**. Docker is a tool, not the architecture.

---

## Part C — built for millions (and safe for a child's project)

| Concern | What holds at scale | What is one-person only |
|---|---|---|
| **Multi-tenant isolation** | Kora per-run Landlock + per-tenant pods; Containarium LXC + eBPF egress; Firecracker/Kata/gVisor | `act`, local Docker, `pullrun` single node |
| **Queueing / fair scheduling** | Kora run queue (stale-claim reclaim, transient retry); GitHub Actions concurrency groups; `submitqueue` | one workflow, one repo |
| **Cost per job** | warm pools + snapshot restore (~150 ms) + remote cache; spot ephemeral runners (`runs-on`) | GH-hosted minutes only |
| **Abuse limits** | per-tenant quotas, egress allowlists, JIT credentials, install-scripts off (Eve's pattern), CPU/mem/time caps | none |
| **Observability** | OpenTelemetry traces (Dagger emits them), per-job logs, failure dashboard by class (code/flaky/infra/config) | plain logs |
| **Kid-safe defaults** | no network unless allowlisted; no secrets in the sandbox; draft PRs only; Owner merge tap; no self-approval | same, but one trusted user |

**Safe defaults for children's projects:** network allowlist (GitHub + package registries only), install scripts off unless the deployer opts in, no credentials in the sandbox, image pinned by digest, and a **draft PR + Owner tap** — never auto-merge for a child's repo.

---

## The factory: main features, then branches (macro → micro)

### Features (what we build)

1. **One job = one fresh environment.** No cross-job state. Reset is a new sandbox, not a `git clean`.
2. **One cached image per stack** (Python, web, Luau), tools and test runners baked in, pinned by digest, usable with **no network**.
3. **Build → test → parse → diagnose before any model call.** Deterministic first.
4. **Failure classes** — `code`, `flaky`, `infrastructure`, `configuration` — with a different action for each.
5. **Repair cap** (default **2** code-fix rounds) and then **one plain note** to the Owner, no stack trace.
6. **Pre-merge gates** — tests, lint, R13 critic, UI screenshots, one **PASS/FAIL** verdict.
7. **Draft PR only**, Owner taps merge. Optional merge queue for busy repos.
8. **Same image local, CI and cloud**, so "passes here, fails there" goes away.
9. **Self-healing that learns** — a retro step turns repeated failures into a skill/prompt/config change.
10. **Observability** — one trace per job; a dashboard grouped by failure class.

### Branches and dependencies

```
INTAKE (issue / label / HTTP / schedule)
  └─ PLAN (spec.md, tasks.md, acceptance tests)               [Devin/Andon pattern]
       └─ PROVISION
            ├─ PATH A ($0): GH Actions runner + GHCR image
            └─ PATH B (scale): Kora pod + gVisor/Firecracker  [same image contract]
                 └─ SETUP (copilot-setup-steps-style script, install scripts off)
                      └─ BUILD (cache: GHCR / Bazel / Nix)
                           └─ TEST (parser → structured results)
                                └─ DIAGNOSE (class: code | flaky | infra | config)
                                     ├─ infra/flaky → retry w/ backoff, quarantine, re-run
                                     ├─ config      → fix env/image, re-run
                                     └─ code        → cheap fix → model fix (≤2 rounds)
                                          └─ GATES (tests, lint, R13 critic, screenshots)
                                               └─ VERDICT (one plain PASS/FAIL)
                                                    └─ DRAFT PR → Owner merge
                                                         └─ RETRO (learn; open improvement PR)
```

---

## Best picks for the six required items

Each row: what it is, the licence and commit I read, **how it would work here** (which apccs/Codex CI piece, phone vs GH Actions, token cost), whether it **complements or competes** with #202/#217/#203, R12 #399, R13 #372, apccs #398, and the decision.

### R15-1 — one reusable container image per stack

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **`devcontainers/cli`** | MIT · `af189f023cac` | Builds/runs a `devcontainer.json`, pins features and a **`.devcontainer-lock.json`** for reproducible images. | apccs gets a `images/<stack>/devcontainer.json` for Python, web and Luau; the image is built once and pushed to GHCR; jobs pull by digest. **Runs on GH Actions; not on the phone** (Termux cannot run Docker privileged). Token cost: zero. | **reuse code** |
| **`dagger/dagger`** | Apache-2.0 · `e4546550cf20` | Pipelines-as-code in containers; content-addressed, **local and CI identical**, OpenTelemetry traces. | Optional build layer if the stack grows past a Dockerfile; same cache across laptop/CI. Complements #202/#217. | **copy idea** (SDK is Go/Python — keep it out of apccs stdlib core) |
| **Eve install-scripts / tooling pattern** | MIT · `2e26691237c1` | `agent/lib/github/install-scripts.ts` disables package install scripts; `agent/lib/github/tooling.ts` version-stamps the template so a change rebuilds it. | Copy the **two rules**: install scripts off by default; a tooling-version env var that forces a rebuild. Plugs into the image build. | **copy idea** |
| **Codex Bazel + `flake.nix`** | Apache-2.0 · `d5532b08a11d` | The Codex repo builds with Bazel and ships a Nix flake — a working example of hermetic builds. | Reference for the Luau/Python toolchain pinning; do not vendor. | **skip** (reference) |

**Not picked:** `indigo-dc/udocker` (Apache-2.0 but pushed **2025-08-13**, fails the date gate — background for Docker without root on a phone only).

### R15-2 — the job loop (setup → build → test → read → fix → rerun → PR only when green, capped)

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **Eve "Foreman" stations** | MIT · `2e26691237c1` | `agent/lib/triage/ci.ts` + stations: researcher, analyst, implementer, **reviewer with a different model vendor, ≤2 revision cycles**; unattended runs are limited to labels, progress comments and **draft PRs**; merge is not in the tool surface. | This is the closest open blueprint to the whole loop. Copy the station boundaries and the **2-cycle cap** into the apccs job runner. GH Actions. Token cost: bounded by the cap. | **copy idea** |
| **`SWE-agent/mini-swe-agent`** | MIT · `10509★` | `src/minisweagent/agents/default.py` has **step_limit, cost_limit ($3 default), wall_time_limit, max_consecutive_format_errors**; `environments/local.py` kills the whole process group on timeout. | Copy the four limit knobs into our loop so a stuck job always stops. Plugs into #398 (failure log). GH Actions + local. | **copy idea** |
| **`SWE-agent` env reset** | MIT · `3ea751c087f3` | `sweagent/environment/swe_env.py`: `start()` → `reset()` to a clean repo state before each attempt; `hard_reset()` restarts the deployment. | Use the same "reset, don't patch a dirty tree" rule between rounds. | **reuse code** (concept) |

**Competes with:** none. It **complements** apccs #398 (failure log) and R12 #399 (job fit check).

### R15-3 — pre-merge gates

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **`uber/submitqueue`** | Apache-2.0 · `09e80cbdbef5` | A merge queue that tests the merged result, not just the PR head. | Use GitHub's native merge queue for now; adopt this shape when we self-host. Complements Kora's `merge-queue-tested`. GH Actions. | **copy idea** |
| **Kora `merge-queue-tested`** | Apache-2.0 · `95262447395e` | `.github/actions/merge-queue-tested/action.yml` asserts the queue tree equals the PR head tree and the named checks passed. | Copy the **tree-equality assertion** — it catches "green on an old commit". | **copy idea** |
| **Andon gate tiers** | Apache-2.0 · `c89c1dca120c` | `internal/gate/decide.go` tiers A/B/C decide how much review a change needs. | Map tiers to: A = tests+lint only, B = + critic, C = + human. Plugs into R13 #372. | **copy idea** |
| **R13 critic** | in-repo | The critic agent already designed in #372. | Gate C runs it; its output is one plain verdict, not a score. | **reuse** |

### R15-4 — same container locally (phone if possible) and in CI

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **`SWE-ReX` deployments** | MIT · `5c995c365dfb` | One runtime interface: `DockerDeployment`, `LocalDeployment`, Modal/Fargate/Daytona/remote. `docker.py` pulls/inspects images and waits for liveness with a timeout; `local.py` wraps the local runtime. | The apccs harness picks `LocalDeployment` on a laptop and `DockerDeployment` in CI — **same commands, same result**. GH Actions + local; phone only for the stdlib orchestrator. | **reuse code** |
| **`nektos/act`** | MIT · `9ae6f10002ba` | Runs the actual `.github/workflows` locally in Docker. | Use it to test workflow edits without pushing. Dev-only. | **reuse code** |
| **`pullrun/pullrun`** | Apache-2.0 · `a7406348527b` | Any OCI image as a Firecracker microVM / Apple VM / Linux container, **~150 ms snapshot restore**, MCP-native, air-gap. | A stronger local/CI parity option on a Linux box with KVM; **not** on GH-hosted or the phone. | **copy idea** |
| **Dev Containers** | MIT · `af189f023cac` | Same image everywhere. | The image from R15-1 is the parity contract. | **reuse code** |

**Phone reality:** the phone runs the **orchestrator, `git`, and stdlib tests**; it does **not** run privileged containers. So the honest answer is **GH Actions + local**, with the phone as the control surface.

### R15-5 — starts on its own, no taps, at $0

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **GitHub Actions triggers** | platform | `issues`, `schedule`, `workflow_dispatch`, label events; `concurrency` groups cancel stale runs. | One workflow per job class; intake from an issue label; **no human tap** until merge. Free minutes on public repos. | **reuse** |
| **Eve intake** | MIT · `2e26691237c1` | `POST /intake/v1/tickets`, GitHub `factory` label, Linear. | Copy the intake contract so the phone/app/bot share one entry point. | **copy idea** |
| **`act`** | MIT · `9ae6f10002ba` | Local dry-run of the workflow. | Test the trigger wiring offline. | **reuse code** |

**$0 path:** public repo + free Actions minutes + GHCR free for public images + draft PR + Owner merge. No paid runner, no paid sandbox, no paid API in the critical path.

### R15-6 — self-healing (cheap first, cap rounds, learn)

| Pick | Licence / commit | What it does | How it works here | Decision |
|---|---|---|---|---|
| **Eve `diagnose_ci_failure`** | MIT · `2e26691237c1` | `agent/tools/diagnose_ci_failure.ts` reads the failing checks and logs and **classifies** code / flaky / infrastructure / configuration, with a `fix_with_code` flag. | The core of our repair loop: **do not spend a model fix on an infra or flaky failure**. Copy the classifier interface. | **copy idea** |
| **Paper 2612.14604** (CI test repair, production) | arXiv 2026-12-01 | 441 failures tried; **186/280 PRs merged**; **154** fixes rule-confirmed; **18** regressed; **48** pending; original error returned in **3.0%** of fixes after 100+ reruns; failing-run share **5.8% → 1.6%**; diagnosis **$3.30/run**, repair **$20.96/merged PR**. | Justifies **diagnose-first**, **rule confirmation**, and **statistical rerun** before declaring a flake fixed. | **copy idea** |
| **Paper 2612.01448** (issue-to-merge in production) | arXiv 2026-12-01 (card `2612.01448.md`) | $961.24 billed + $256.80 estimate over 5 months; **67.9%** of merged agent PRs needed no human commit; **review 0.9352–1.601× implementation**; **76.0%** of escalated jobs needed a human commit vs **12.5%** of the rest. | Escalation is a strong predictor of "needs a human" — so **cap and escalate early** instead of burning rounds. | **copy idea** |
| **Paper 2612.02421** "Green CI, Swallowed Errors" | arXiv 2026-12-01 (card) | Agents can make CI green while keeping the bug. | **Repair must fix the cause**; forbid skipping/weakening tests; require a rule/assertion that reproduces the original failure. | **copy idea** |
| **Paper 2611.37957** MultiVerse | arXiv (card) | Separates **agent** failures from **harness/infrastructure** failures. | Use its split to feed the failure dashboard; infra failures must not count against the model. | **copy idea** |
| **Andon retro loop** | Apache-2.0 · `c89c1dca120c` | ADR-0028: retro reads records and opens improvement PRs to skills/prompts; `internal/retro/patterns.go` finds recurring failures. | After N repeats, open a **skill/config PR** so the same failure isn't paid twice. | **copy idea** |
| **`rwx-research/captain`** | MIT · `102★` | Flaky detection/quarantine, auto-retry, test partitioning, failure summaries. | **Detection only** — use it to tag flaky tests, never to disable a test. | **reuse code** (detection) |
| **apccs #398** | in-repo | Failure log, escalate after 3 failures. | Our loop should keep the **3-failure escalation** as the backstop under the 2-round code cap. | **reuse** |
| **`gradle/test-retry-gradle-plugin`**, **`flexport/quarantine`** | Apache-2.0 / MIT | Retry / quarantine. | Detection+reporting only; **do not** adopt "disable the test" behaviour. | **skip** |

**Competes with:** nothing. **Complements** #398 and #399 directly.

---

## Recommended builder job

Build the **smallest complete factory** first, then scale the same contract.

1. **`images/python`, `images/web`, `images/luau`** — Dev Container images, tools + runners baked in, lockfile pinned, pushed to GHCR by digest. *(R15-1)*
2. **`factory/job.yml`** — one workflow: intake label → fresh runner → pull image → `setup` → `build` → `test` → parse → diagnose → repair (≤2) → gates → **draft PR**. *(R15-2, R15-5)*
3. **`factory/diagnose.py`** — stdlib-only classifier: read the failing log, return `code | flaky | infra | config` + `fix_with_code`. *(R15-6)*
4. **`factory/gates.py`** — tests + lint + R13 critic + screenshots; emit **one** PASS/FAIL line. *(R15-3)*
5. **`factory/retro.py`** — after 3 repeats of one signature, open an improvement PR to the skill/config, not a code workaround. *(R15-6)*
6. **Local parity** — `SWE-ReX LocalDeployment` on the laptop, `DockerDeployment` in CI; `act` to test workflow edits. *(R15-4)*
7. **Only then** add the scale layer: Kora + gVisor/Firecracker, remote cache, merge queue. *(Part C)*

**Token budget per job (target, to measure):** diagnosis reads **≤ 2K tokens** of log (the failing span + tail); one cheap fix **≤ 8K** prompt; one model fix **≤ 16K**; reviewer **≤ 8K**. Cap at **2** model fixes before one plain note. This is an **estimate to measure**, not a measured result.

---

## Not picked, and why

- **Licence unclear / `NOASSERTION` (idea only):** `daytonaio/daytona` (also archived), `cloudflare/sandbox-sdk`, `buildbuddy-io/buildbuddy`, `TraceMachina/nativelink`, `cloud-hypervisor/cloud-hypervisor`, `cachix/cachix`, `sweepai/sweep`, `Factory-AI/factory`. Never paste their code into this public repo.
- **AGPL/GPL (idea only):** `cocoonstack/sandbox-operator` (AGPL), `gitpod-io/gitpod` (AGPL), `myoung34/docker-github-actions-runner` (GPL).
- **Fails the 2026 date gate (background only):** `indigo-dc/udocker` (2025-08-13), `sweepai/sweep` (2025-09-18), `SWE-bench/SWE-bench` last pushed 2026-09-18 but is a benchmark, not a factory.
- **Archived:** `daytonaio/daytona`.
- **No public repo (404 on 2026-12-11):** `sourcegraph/amp`, `google-labs-code/jules`, `cognition-ai/devin` — cited from vendor docs only, marked **NOT CHECKED** where the docs didn't state it.
- **Too heavy for the $0 path now:** `kora` (Kubernetes), `Containarium` (LXC + eBPF), `pullrun`/`Firecracker` (needs KVM). All are the **scale** path, not the first build.
- **Paid:** `E2B`, `Modal`, `Codespaces` beyond free minutes. Nothing paid is picked for the critical path.

---

## Beyond what was asked

- **A "one plain note" format.** When a job hits the cap, write exactly five lines to the Owner: what failed, the class, what was tried, what is needed, and a link to the job trace. No stack trace, no model prose.
- **A build-health score.** Track per-stack: first-run green rate, flake rate, median repair rounds, cost per merged PR. The paper 2612.14604 numbers (5.8% → 1.6% failing-run share) give a target, not a guarantee.
- **A 10-job calibration sweep.** Run the same 10 tiny jobs (Python, web, Luau) at 2/4/8K log budgets and 1/2/3 repair rounds; pick the budget from data instead of the estimate above.
- **A "kid mode" label.** Same pipeline, but the image allowlist is tighter, the PR description is plain language, and the merge is always the Owner's tap.
- **A failure-signature store.** Hash the normalized failing test + first stack frame; when a signature repeats, jump straight to the known fix (or the retro PR) instead of re-diagnosing.
- **One dashboard, three colours.** Green = passed on the first run; amber = repaired; red = escalated. That is the whole factory's health in one glance.

---

*Every repo above came from a real GitHub API response on 2026-12-11; repo, licence, `pushed_at`, stars, decision and API URL are appended to `REPO_LEDGER_2026-12.csv` (batch `R15`). Source files and commits read are named inline. Papers came from the arXiv API on the same day; topic 8 has no cards yet, and that is stated above. No secret, key, token, IP address or private case file appears in this file.*
