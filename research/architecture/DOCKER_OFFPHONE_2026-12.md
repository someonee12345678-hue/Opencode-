# DOCKER OFF-PHONE 2026-12 — what can move off the phone into Docker containers or cloud VMs

FOR: Micah (moving work off the phone) · FROM: OpenCode (research) · ABOUT: which jobs can leave Termux for a container or VM, how fast and slow they are, the limits and cost, and the prompt-injection isolation gain.

Every price and limit below is quoted from the provider's own page and **date-checked 2026-12-07**. Where a number is not published on the page read, this file says **NOT FOUND**; it does not guess. "VERIFIED" means the linked page said it on 2026-12-07.

**Scope.** This is issue #217, split from #202. It answers items **1, 2, 3, 5, 6, 7 and 8**. Item **4 (timing)** is a separate issue and is **not** re-run here. The only timing number used is the one already measured: a 5-item arXiv harvest dry run took about **3 min 30 s**, because the fetcher pages up to 25 pages at 3 s per host and backs off on rate limits.

**How to read the answer.** The recommendation table is first. Each later section is short and puts a table before the prose. A container is not a phone: most of this file is about what a plain Linux container can and cannot do for code that was written for Termux.

---

## 0. Recommendation table (this is also the item 8 answer)

| Program | Runs now | Best home | Why | Cost | Speed | Injection risk |
|---|---|---|---|---|---|---|
| `phone_runner` (poll / dispatch / merge) | Termux on the phone | One small **always-on Linux VM**, running as one container (Oracle A1 or Hetzner) | Only needs Python, `git`, `gh` and the GitHub API; battery/Wi-Fi are the only phone parts | Free (Oracle) to €5.49/mo (Hetzner) | No cold start; a job starts at once | Low: it reads GitHub issues, not web pages; keep a read/write token scoped to the five repos |
| Bridge worker (signed-in DeepSeek/Claude chats) | Phone, driven by the Folder Agent app | **Stays on the phone** | Needs the Android app and a signed-in web chat; both sites' terms forbid automated access | 0 | n/a | Highest: it already handles untrusted model output; best kept off the phone only if the ToS change |
| Folder Agent app | Android | **Stays on the phone** | It is an Android app controlling a signed-in mobile web session | 0 | n/a | Highest; same reason |
| Harvester (`phone/harvest/`) | Phone night run | **GitHub Actions, one job per run** | Stdlib Python, free APIs, no phone hardware; Actions is free for this public repo | Free | ~3 min 30 s for a 5-item dry run (measured); ~1 min runner cold start | Low: reads free metadata APIs, writes only a branch + draft PR |
| Research agents / card batches (OpenCode) | GitHub VMs already | **Keep in GitHub Actions** | Already off the phone and PR-gated | Free (public repo) | ~1 min cold start | Low–medium: reads the repo and untrusted issues; output is a PR |
| `JOB: shell` (issue #195) | Phone, allowlisted bots | **Throwaway sandbox** (Docker Sandboxes microVM or a one-shot Actions job) | The script is arbitrary code from a bot; a microVM walls it off from the phone | Free local Sandboxes / free Actions | Container start in seconds, then the script | Medium: arbitrary code; must not mount phone storage |

**The one-sentence answer.** Harvesting, research and card batches already belong in GitHub's VMs; the polling runner can move to one small always-on VM; the Folder Agent app and its signed-in chats should stay on the phone because the sites' terms and bot defences block the container versions; and `JOB: shell` is the best candidate for a throwaway sandbox.

---

## 1. Where containers can run, free first

A container is a tool, not a host. It needs a Linux kernel to share. The table covers the hosts the issue asked about, plus one cheap paid VPS for comparison.

| Host | Free limits | Always-on or per-job | Max job length | CPU / RAM | Cost past free | Where secrets live |
|---|---|---|---|---|---|---|
| **Docker Desktop** (local) | Free for personal use, education, small business (<250 staff and <$10M), non-commercial OSS | Always-on while your machine is on | Your machine's limit | Your machine | Pro/Team/Business subscription; price **NOT FOUND** here | Local env/files; credential helpers |
| **Docker Hub** | Registry only. Personal: 200 pulls / 6 h; unauthenticated: 100 / 6 h per IPv4 or IPv6 /64 | Not compute | n/a | n/a | Paid Team/Business | Registry tokens; not a secret store |
| **Docker Sandboxes** | Local `sbx` and local compute free, including commercial use | Per agent, microVM | VM lifetime | Host-dependent | Cloud sandboxes pay-as-you-go | Host-side credential proxy; keys never enter the VM |
| **GitHub Actions** | Free and unlimited standard runners on public repos | Per-job, fresh VM | 6 h / job | `ubuntu-latest` public: 4 CPU / 16 GB / 14 GB SSD | Free on public repos | GitHub Actions secrets; ephemeral runner |
| **GitHub Codespaces** | 120 core-hours + 15 GB-month (Free personal) | Interactive session, not a cron | Quota-limited | 2-core / 8 GB default, up to 32-core | $0.18/hr 2-core + $0.07/GB-month | Codespaces secrets |
| **Oracle Cloud Always Free** | 2 OCPU / 12 GB Ampere A1, or 2 AMD micro (1 GB each); 200 GB block; 10 TB egress/mo | Always-on, but idle instances can be reclaimed | No fixed cap | 2 OCPU / 12 GB (A1) or 1/8 OCPU / 1 GB (micro) | Pay-as-you-go | OCI Vault (150 free secrets) or on-disk |
| **Google Cloud e2-micro** | 1 e2-micro, 30 GB disk, 1 GB egress/mo, 744 h/mo, in `us-west1`/`us-central1`/`us-east1` | Always-on (744 h covers the month) | 744 h/mo | 2 vCPU (0.25 sustained) / 1 GB | Billed after free tier | Secret Manager or on-disk |
| **Fly.io** | $5 usage/mo (with card) or $1 (no card); up to 3 Machines | Always-on or auto-stop | None | Smallest `shared-cpu-1x` 256 MB | From $2.19/mo | Fly secrets (encrypted, injected as env) |
| **Render** | 750 free instance-hours/mo; free web service 0.1 CPU / 512 MB | Spins down after 15 min idle | n/a for background work | 0.1 CPU / 512 MB | Paid instance; background workers are paid | Env vars / secret files |
| **Railway** | $5/mo credits; 1 vCPU / 0.5 GB per service; 1 project, 3 services | Sleeps after 5–10 min without outbound traffic | n/a | 1 vCPU / 0.5 GB | Hobby $5/mo | Variables |
| **Hetzner Cloud** (paid comparison) | None | Always-on | None | Plan-dependent; CX22 specs **NOT FOUND** on the page read | From €5.49/mo excl. VAT (regular performance) | On-disk / cloud-init; no managed vault |

### 1.1 Docker Desktop and Docker Engine

Docker Desktop is free for "Personal use", education, small business and non-commercial open source; larger commercial use needs a subscription ([Docker Desktop license](https://docs.docker.com/subscription/desktop-license/), 2026-12-07). On macOS and Windows it runs Linux containers inside a small Linux VM it manages, because Linux containers need a Linux kernel to share ([Docker overview](https://docs.docker.com/get-started/docker-overview/), 2026-12-07). Docker Engine itself is the open-source part and is what runs on a Linux VM.

**Limits.** It is your machine: no job cap, no per-job billing, but it stops when the laptop sleeps. It is the right place to develop and test an image, not the right place for an always-on phone runner.

Docker also sells a cloud build/offload product (Docker Build Cloud). It builds images; it does not run the long-lived or untrusted jobs described here, and its price was **NOT CHECKED** this pass.

### 1.2 Docker Hub and Docker Sandboxes

Docker Hub is a registry, not compute. Free Personal accounts get 200 pulls per 6 hours; unauthenticated pulls get 100 per IPv4 address or IPv6 /64 subnet ([Docker Hub usage](https://docs.docker.com/docker-hub/usage/), 2026-12-07). Public-repo Actions runs pulling public images are not subject to the limit ([GitHub Actions limits](https://docs.github.com/en/actions/reference/limits), 2026-12-07).

Docker Sandboxes are the security-relevant Docker product. The `sbx` CLI and local sandbox compute are "free to use, including for commercial work" ([Docker Sandboxes](https://docs.docker.com/ai/sandboxes/), 2026-12-07). Each sandbox is a microVM: "Every sandbox runs inside a lightweight microVM with its own Linux kernel" ([Isolation](https://docs.docker.com/ai/sandboxes/security/isolation/), 2026-12-07). That is stronger than a plain container, which shares the host kernel, and it is the model to copy for untrusted web content.

### 1.3 GitHub Actions (the free workhorse)

Use of the standard runners is "free and unlimited on public repositories", and each runner is "a new virtual machine (VM)" ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), 2026-12-07). `ubuntu-latest` on a public repo is 4 CPU / 16 GB / 14 GB SSD. Each job can run up to 6 hours; the free plan allows 20 concurrent jobs ([Actions limits](https://docs.github.com/en/actions/reference/limits), 2026-12-07). Public-repo standard runners remain free and do not draw from included compute ([Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), 2026-12-07).

Two practical facts for this repo:

- The single-CPU `ubuntu-slim` runner is a container, not a VM, and its job timeout is **15 minutes**; it is unprivileged, so no Docker-in-Docker ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), 2026-12-07). Not suitable for Android.
- Linux runners support hardware-accelerated Android virtualization when the runner user is added to the KVM group; this was extended to 2-vCPU runners ([GitHub changelog, 2024-04-02](https://github.blog/changelog/2024-04-02-github-actions-hardware-accelerated-android-virtualization-now-available/), read 2026-12-07). So an Android emulator is possible in Actions, but see §3 on the sites' terms.

### 1.4 GitHub Codespaces

Free personal accounts get 120 core-hours and 15 GB-month; a 2-core machine is the default and the billing table lists machine types up to 32-core ([Codespaces billing](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces), 2026-12-07). A codespace is a Docker container on a VM ([Codespaces overview](https://docs.github.com/en/codespaces/overview), 2026-12-07). It is built for interactive work, not scheduled polling; when it stops, the session ends, so it cannot replace an always-on runner by itself.

### 1.5 Oracle Cloud Always Free

Always Free gives "2 OCPUs and 12 GB of memory" of Ampere A1 (or two AMD micro instances with 1 GB each), 200 GB of block storage, and 10 TB/month outbound, in the home region ([Oracle Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), 2026-12-07). The catch is reclamation: "Idle Always Free compute instances may be reclaimed" if, over 7 days, 95th-percentile CPU, network, and (for A1) memory are all under 20%. A polling runner that mostly sleeps is at risk; a container doing real work each sweep is safer. There is no fixed job cap.

### 1.6 Google Cloud free e2-micro

One e2-micro in `us-west1`, `us-central1` or `us-east1`, with 30 GB standard disk, 1 GB outbound egress per month, and 744 instance-hours per month ([GCP free tier](https://cloud.google.com/free/docs/free-cloud-features), 2026-12-07). The e2-micro "sustains 2 vCPUs" at a 0.25 baseline with 1 GB of RAM ([E2 machine types](https://cloud.google.com/compute/docs/machine-resource), 2026-12-07). 744 hours covers a 31-day month, so it can be always-on — but 1 GB of RAM is tight for Python + Chromium.

### 1.7 Fly.io, Render, Railway

- **Fly.io.** New accounts get a Free plan with $5 of usage per month once a card is added ($1 without), up to 3 Machines. The "smallest always-on app costs $2.19 per 30 days" for `shared-cpu-1x` 256 MB; 512 MB is $3.69/mo ([Fly pricing](https://fly.io/docs/about/pricing/), 2026-12-07). Billed by the second; auto-stop can cut the bill.
- **Render.** A free web service is 0.1 CPU / 512 MB and "spins down a Free web service that goes 15 minutes without receiving any inbound traffic" ([Render free](https://render.com/docs/free), 2026-12-07). Free instances have an ephemeral filesystem, and background workers are not free. Bad fit for an always-on poller.
- **Railway.** Free is $5/month of credits, 1 vCPU / 0.5 GB per service; services "sleep after 5 to 10 minutes without outbound traffic" ([Railway pricing](https://railway.com/pricing), 2026-12-07). A worker that polls a queue keeps itself awake, but the sleep model is fragile for a runner.

### 1.8 One cheap paid VPS: Hetzner Cloud

Hetzner's regular-performance cloud plans start at "€5.49 per month, excl. VAT"; cost-optimized starts at €5.99 and general purpose at €36.99 ([Hetzner Cloud](https://www.hetzner.com/cloud/), 2026-12-07). The exact CX22 CPU/RAM was **NOT FOUND** on the page read, so do not quote it. A VPS is always-on, has no cold start, and is the simplest home for one always-on container — but you own the patching.

---

## 2. Termux in Docker

There **is** an official image: `termux/termux-docker`. Its README says it is a "Termux environment packaged into Docker image", but the environment "doesn't have Android runtime components", so DalvikVM, OpenSLES and the `termux-api` commands are not available ([termux-docker README](https://github.com/termux/termux-docker), 2026-12-07). ARM images on x86 hosts need QEMU/binfmt, and some need privileged mode or a seccomp profile.

So the honest answer is: you can run *Termux's userland* in Docker, but you cannot run the parts of the phone that our code actually depends on.

### 2.1 What our phone code actually needs

| Need | Where it comes from today | Available in a plain Linux container? |
|---|---|---|
| Python 3 (stdlib only) | `install.sh` / Termux `pkg` | Yes, native |
| `git` | `install.sh` | Yes, native |
| GitHub CLI `gh`, signed in | `install.sh`, `gh auth login` | Yes, with a token or device login |
| `termux-api` (battery %, charging, Wi-Fi) | `install.sh`; harvest and night guard | **No.** No Android runtime. Replace with nothing (a VM has no battery) or a network probe |
| Termux storage path `~/storage/shared/...` | `phone_runner.py` default input folder for the bridge | **No.** Replace with a mounted volume |
| `termux-wake-lock` | `install.sh`, boot script | **No.** Replace with the VM staying awake |
| `~/.termux/boot` autostart | `install.sh` | **No.** Replace with a container restart policy / systemd unit |
| Android process discovery (`/proc`) for the bridge worker | `status`, watchdog, `bridge-update` | **Only for processes inside the same container**; cannot see the phone's bridge |
| `nohup`, `pgrep`, process groups, redaction, audit logs | `phone_runner.py` | Yes, native Linux |
| The five-repo GitHub scope | `phone_runner.py` | Yes, it is all GitHub API |

The **bridge worker** needs a little more than the runner: the phone's shared folder (default `~/storage/shared/code_requests`), the Folder Agent app's `bot-access.json`, and the signed-in DeepSeek/Claude web session. None of those exist in a plain Linux container. The bridge can only move if the sign-in moves (§3), and §3 says it should not.

### 2.2 Can plain Linux containers run it with no Termux at all?

**Yes, with changes, for the GitHub-facing parts.** `phone_runner.py` is Python stdlib plus `git`/`gh`; the harvest is stdlib and free APIs; the merge/queue/card lanes are GitHub API calls. In a container you would:

1. Replace the battery/Wi-Fi guard with "a VM is always powered", or a simple outbound-network check.
2. Replace `~/storage/shared/code_requests` with a mounted volume (or drop the bridge-facing part if the bridge stays on the phone).
3. Replace `termux-wake-lock` / Termux:Boot with a restart policy.
4. Drop the "find the phone's bridge process in `/proc`" parts, or move the bridge too.
5. Keep the same redaction, audit, timeout and allowlist logic — those are pure Python and portable.

What does **not** move is the Folder Agent app and the signed-in web chats. Those need Android and the phone (§3). So a plain container can replace the *runner*, not the *bridge*.

---

## 3. The Folder Agent app (signed-in DeepSeek/Claude web chats) in a container

The app drives a signed-in mobile web chat. A container has to reproduce three things: a browser/Android runtime, a persistent sign-in, and a network identity the site will accept.

| Option | Resources | Sign-in across restarts | Datacenter-IP / bot checks | Site terms on automation | Verdict |
|---|---|---|---|---|---|
| **Android emulator in Docker** | 2–4 vCPU, 4–8 GB; needs KVM / nested virtualization | Yes, if the AVD data is persisted | Cloud IPs are often challenged; emulator fingerprints are detectable | DeepSeek and Anthropic forbid automated access (§3.1) | Possible on Actions (KVM) or a KVM VPS; ToS-blocked |
| **Waydroid** | Needs a kernel with `binder` + `ashmem`/`memfd`; 3D via virtio-gpu or SwiftShader | Yes, if the Waydroid data dir is persisted | Same cloud-IP problem | Same ToS problem | Needs a host kernel it can use; not a portable Docker image |
| **Headless browser (Playwright)** | 1–2 GB; Chromium | Yes, via `storageState` (cookies, local storage, IndexedDB, passkeys) | Cloudflare bot score and JavaScript detections catch headless browsers | Same ToS problem | Best technical fit for *read-only* pages; still ToS-blocked for signed-in chat |

### 3.1 The terms are the wall, not the technology

- **DeepSeek.** Its Terms of Use (last updated 2026-03-27) prohibit "using any robots, spiders, or other automatic setups" ([DeepSeek Terms](https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html), 2026-12-07).
- **Anthropic.** The Consumer Terms (effective 2025-10-08) prohibit access "through automated or non-human means" except via the API ([Anthropic Consumer Terms](https://www.anthropic.com/legal/consumer-terms), 2026-12-07).

Both sites also defend themselves. Cloudflare publishes a bot score from 1 to 99 and JavaScript detections that identify headless browsers ([Cloudflare bot score](https://developers.cloudflare.com/bots/concepts/bot-score/), 2026-12-07). A specific "datacenter IPs are blocked" rule is **NOT FOUND** in Cloudflare's official docs; customers configure their own WAF rules, and many chat sites do block cloud ranges in practice.

### 3.2 Verdict

**Realistic now:** a headless browser in a throwaway container is fine for public, read-only pages that do not require a sign-in. **Not realistic now:** moving the signed-in DeepSeek/Claude chats into a container. The terms forbid it, the bot defences fight it, and a ban would cost the account. The Folder Agent app and its session **stay on the phone**. If Micah wants this off the phone, the supported route is an official API key, not a containerised web session.

The Android-emulator and Waydroid options are technically possible on a KVM-capable host (GitHub Actions 2-vCPU+ runners, or a VPS with nested virtualization), but they inherit the same ToS and bot-defence problems. They do not unlock a compliant path.

---

## 4. Speed (item 4 is a separate issue)

Not re-run here. The measured number to keep is: **5 arXiv items in about 3 min 30 s**, dominated by paging up to 25 pages at 3 s per host plus backoff; `--limit` caps papers kept, not pages fetched. A GitHub Actions job adds roughly a minute of runner cold start. An always-on VM (Oracle, Hetzner, Fly) has no cold start.

The limiter for the harvest is the **source's rate limit and backoff**, not CPU or RAM. The limiter for `test_phone_runner.py` and the `Opencode-` test command is **CPU**; both fit easily in 4 CPU / 16 GB.

---

## 5. How many programs, and how many containers

| Program | Must be always-on? | Rough CPU / RAM | Best packaging |
|---|---|---|---|
| `phone_runner` polling/merge/queue | **Yes** (polls every few minutes) | <1 CPU / 256–512 MB | One container on one always-on VM |
| Bridge worker (phone chats) | **Yes**, but needs the phone | small on the phone | Stays on the phone |
| Harvest | No, per run | 1 CPU / 512 MB | One Actions job |
| Research agents / card batches | No, per run | 2 CPU / 2–4 GB | One Actions job |
| `JOB: shell` | No, per job | 1 CPU / 512 MB–1 GB | One throwaway sandbox per job |

**One container per program vs one VM running several.** Use one VM with a few containers for *trusted* always-on programs (runner, maybe a scheduler). Use one **throwaway microVM/VM per job** for anything that reads untrusted web content or runs bot-supplied code. Containers share the host kernel; a microVM does not.

**Compose vs separate jobs.** A `compose.yml` is right for the always-on set (runner + a small helper). Harvest and research should stay separate one-shot jobs so each gets a fresh filesystem and its own token scope.

**What fits where.**

- **Oracle A1 (2 OCPU / 12 GB):** comfortably runs the runner plus several small containers — the best free always-on host, with the idle-reclaim caveat.
- **GCP e2-micro (1 GB):** fits the runner alone; too small for Chromium.
- **Fly 256–512 MB:** fits the runner; per-second billing and auto-stop.
- **Render/Railway free:** sleep-based; usable only for a worker that keeps itself awake, not a reliable runner.
- **Actions:** best for harvest/research and one-shot shell; 6 h per job, 20 concurrent.

---

## 6. Security model for prompt injection

| A container/VM walls off | It does **not** wall off |
|---|---|
| Your filesystem (its own layers; your files invisible unless mounted) | The kernel (containers share the host kernel; a kernel bug crosses the line) |
| Other processes (own PID view) | Tokens placed inside it (a compromised job can read its env and files) |
| Your network view (own interfaces) | Outbound network (it can still exfiltrate unless egress is filtered) |
| Your phone (no phone files unless explicitly mounted) | The source's content (a prompt injection is still text the model reads) |

Docker's own overview says "a container is an ordinary process on your computer" and "every container on a machine shares that machine's kernel" ([Docker overview](https://docs.docker.com/get-started/docker-overview/), 2026-12-07). That is the whole trade-off: cheap and fast, but a shared-kernel boundary.

**Containers vs a fresh VM per job.** A fresh VM per job (GitHub Actions, Docker Sandboxes) gives a hypervisor boundary and a clean disk every time. A long-lived container gives neither. For work that reads untrusted pages, prefer the former.

**Proposed setup.**

1. **Agents that read untrusted web content run in a throwaway microVM or a one-shot VM**, never on the phone and never in the long-lived runner container.
2. **Least-privilege tokens.** Read-only where possible; a token scoped to the five repos; **no phone access**; no personal `gh` session inside the sandbox.
3. **Egress allowlist where the host supports it.** Docker Sandboxes route all outbound TCP through a host proxy that enforces network policy and injects credentials host-side ([Sandboxes architecture](https://docs.docker.com/ai/sandboxes/architecture/), 2026-12-07). On Actions, restrict what the job can reach at the job level; there is no built-in per-domain firewall.
4. **Output only through a PR plus code checks.** The sandbox can propose a diff; a human or the merge gate accepts it. It cannot push to `main`.
5. **Do not mount the phone's shared folder into the sandbox**, and do not give it the bridge's session.

**What already runs off the phone.** OpenCode jobs and card batches already run in GitHub's VMs, PR-gated. That part is already isolated from the phone; this document extends the same pattern to the harvest and shell jobs.

---

## 7. A sandbox target for `JOB: shell` (#195)

`JOB: shell` runs arbitrary code from an allowlisted bot. Today it runs in Termux on the phone, behind an allowlist and audit log. A container is a natural upgrade: same GitHub-facing control, but the script cannot see the phone.

| Today | Sandbox target |
|---|---|
| Issue in private `workflows`, label `phone-job`, allowlisted author | Same issue and allowlist |
| Toggle and allowlist in `bot-access.json` | Add a target field: `"shell_target": "phone"` or `"sandbox"` |
| Runs in Termux, redacts output, writes audit log | Runs in a one-shot container, same redaction and audit, then the container is destroyed |
| Can see phone files | Mounts only a scratch volume; no phone storage, no bridge session |
| Token = the runner's `gh` session | A short-lived token with only the repos the job needs |

**How the toggle works.** The Folder Agent app already writes `bot-access.json` into the shared folder. Add one field, for example `"shell_target": "phone" | "sandbox"`. The runner reads it before every shell job:

- `phone` → current behaviour (Termux, phone allowlist, phone audit log).
- `sandbox` → dispatch the script to a one-shot container/microVM, with a scratch volume, a short-lived token, the same timeout (default 300 s, max 1800 s), the same redaction, and the same `granted`/`finished`/`refused` audit entries.
- Missing or invalid → fail safe: `phone` (or refuse), same as today's shell-off fail-safe.

The sandbox runner must still enforce the private-repo + label + allowlist checks; the target only changes *where* the script runs, not *whether* it may run.

---

## 8. Recommendation

See the table in §0. The extra detail:

- **Move now, low risk:** harvest and research to Actions one-shot jobs; `JOB: shell` to a throwaway microVM with the toggle in §7.
- **Move when convenient:** the polling `phone_runner` to one small always-on VM (Oracle A1 first; Hetzner as the paid fallback). Keep the token scoped to the five repos and do not mount the phone's shared folder.
- **Do not move:** the Folder Agent app and its signed-in DeepSeek/Claude chats. The terms forbid automated access and the bot defences enforce it. Use an official API if that work must leave the phone.
- **Already done:** OpenCode and card batches run in GitHub VMs.

---

## Sources (all date-checked 2026-12-07)

- Docker overview — https://docs.docker.com/get-started/docker-overview/
- Docker Desktop license — https://docs.docker.com/subscription/desktop-license/
- Docker Hub usage and limits — https://docs.docker.com/docker-hub/usage/
- Docker Sandboxes — https://docs.docker.com/ai/sandboxes/
- Docker Sandboxes architecture — https://docs.docker.com/ai/sandboxes/architecture/
- Docker Sandboxes isolation — https://docs.docker.com/ai/sandboxes/security/isolation/
- Termux Docker image — https://github.com/termux/termux-docker
- GitHub-hosted runners — https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- GitHub Actions limits — https://docs.github.com/en/actions/reference/limits
- GitHub Actions billing — https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub Codespaces billing — https://docs.github.com/en/billing/concepts/product-billing/github-codespaces
- GitHub Codespaces overview — https://docs.github.com/en/codespaces/overview
- GitHub Actions Android KVM changelog — https://github.blog/changelog/2024-04-02-github-actions-hardware-accelerated-android-virtualization-now-available/
- Oracle Always Free — https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Google Cloud free tier — https://cloud.google.com/free/docs/free-cloud-features
- Google Compute E2 machine types — https://cloud.google.com/compute/docs/machine-resource
- Fly.io pricing — https://fly.io/docs/about/pricing/
- Render free — https://render.com/docs/free
- Railway pricing — https://railway.com/pricing
- Hetzner Cloud — https://www.hetzner.com/cloud/
- Waydroid VM guide — https://docs.waydro.id/faq/get-waydroid-to-work-through-a-vm
- Waydroid essentials (binder/ashmem) — https://docs.waydro.id/debugging/getting-essential-information
- Playwright authentication — https://playwright.dev/docs/auth
- Cloudflare bot score — https://developers.cloudflare.com/bots/concepts/bot-score/
- DeepSeek Terms of Use — https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html
- Anthropic Consumer Terms — https://www.anthropic.com/legal/consumer-terms

**NOT FOUND in this pass:** Hetzner CX22 exact CPU/RAM; Docker Desktop Pro/Team/Business prices; exact Codespaces RAM for larger machine types; an official Cloudflare statement that datacenter IPs are blocked; a free Codespaces/hosted option that supports nested virtualization for Android beyond Actions' KVM runners.
