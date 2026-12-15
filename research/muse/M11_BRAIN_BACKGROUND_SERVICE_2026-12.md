# M11 — Brain background service: always on, self-healing, half the machine's limits

Date: 2026-12-12. Item M11 (issue #455) in the #460 bundle. Plain-language research draft. No secrets, personal details, or case details.

## Main choice first

**Build one plain Python brain process and let each operating system's own service manager supervise it. Do not build a custom daemon framework.** [S8][S11][S23][S24]

- **Linux laptop:** a systemd **user** service with `Restart=on-failure`, a restart delay, a start limit, CPU/memory caps, and a watchdog heartbeat sent only after real work finishes. Turn on linger only if the brain must run before login or after logout. **Win, high confidence.**
- **Mac laptop:** a per-user LaunchAgent in `~/Library/LaunchAgents` with `RunAtLoad` and `KeepAlive` on unsuccessful exit. It runs while that user is logged in, with no Terminal window. **Win for a logged-in laptop, high confidence; toolbox if it must run before login** (that needs a system LaunchDaemon, a deliberate bigger step).
- **Windows laptop:** a real Windows service through WinSW (first pick) or NSSM (second pick) if it must run before login and heal itself. Task Scheduler at logon is the simpler starter, but its restart count is finite and it has no watchdog for a live-but-wedged process. **Service wrapper: win, medium-high confidence. Task Scheduler alone: toolbox, high confidence.**
- **Nothing Phone (3) / Android / Termux:** a layered stack, all layers together — battery set to Unrestricted, child-process restrictions disabled, Termux:Boot taking a wake lock then starting termux-services/runit, runit supervising the brain and `crond`, `termux-job-scheduler` running an independent health/heartbeat job, and the brain itself enforcing half-limits. **Win for the phone route, medium-high confidence** — it is the only practical unrooted route found, but Android can still kill the supervisor itself.

Why this beats a plain chatbot (ChatGPT, Gemini, DeepSeek, Claude, Muse alone): a chatbot can advise and write code, but cannot supervise a local process at 3 a.m., restart it after reboot/crash, cap its CPU/RAM on the owner's machine, or notice its own silence. Plain chatbot as background maintainer: **loser, high confidence** — the models plug into the brain; they do not replace it.

Honest limit: **a laptop service manager is materially more reliable than an unrooted phone.** Phone promise: "usually survives days, recovers cleanly from reboot," not server uptime [S14]. Goal: fast recovery plus a heartbeat making silence visible.

This supersedes the earlier R16 "no service in v1" idea: supervision is now core. The local-model fallback is M13, not repeated here.

## Laptop

| | Linux (systemd user) | macOS (launchd) | Windows (service wrapper) | Windows (Task Scheduler only) |
|---|---|---|---|---|
| Starts at | Login; at boot too if linger is on [S8] | Login (LaunchAgent) [S11][S12] | Boot, before login [S24][S25] | Logon or startup trigger |
| Visible window | None | None | None (`hidewindow` / `AppNoConsole`) [S24][S25] | None if launched windowless; verify on target |
| Restarts after crash | Yes, with delay, backoff, start limit [S19] | Yes, `KeepAlive`; rapid exits are throttled [S12] | Yes, `onfailure` restart delays / NSSM throttle [S24][S25] | Finite restart count only [S18] |
| Detects live-but-wedged | Yes, watchdog [S19] | No built-in watchdog found | No built-in watchdog found | No |
| Hard CPU/RAM caps | Yes, cgroup quotas [S19] | Plist resource limits; no systemd-style quota found [S12] | Priority/affinity; hard caps NOT CHECKED [S24][S25] | Priority only [S18] |
| Needs admin once | No (linger may need one privileged command) | No for LaunchAgent | Yes, to install the service | No |
| Verdict | **Win** | **Win** (logged-in) | **Win** | **Toolbox** |

### Linux: systemd user service

User unit files live in `$HOME/.config/systemd/user`; `systemctl --user enable` starts the service at user login and stops it at logout, and `loginctl enable-linger <username>` makes user services start at system start and persist over logout [S8]. That one distinction decides the setup: if the laptop is normally left logged in, a plain user service is enough and needs no admin. If the brain must be up before anyone logs in — after a power cut and reboot, say — enable linger once.

Use `Restart=on-failure`, not unconditional restart, so a deliberate clean exit stays exited. Set `RestartSec=` to seconds, not the very short default, so a broken build cannot hot-loop. Newer systemd may support `RestartSteps=`/`RestartMaxDelaySec=` backoff — check the target version before relying on it. Add `StartLimitIntervalSec=` plus `StartLimitBurst=` so a chronically broken service stops restarting forever and waits for a human or a fix. `WatchdogSec=` catches the nastier failure, a process that is alive but wedged; the heartbeat must be sent after real work completes, not by a timer thread that keeps beating while the work is stuck. Plain Python can send the `WATCHDOG=1` datagram to `NOTIFY_SOCKET` with the standard library, no libsystemd needed [S19]. That fits the plain-code preference: the whole supervisor contract is a unit file plus a few lines of Python.

Caps are real on Linux because systemd puts the service in a cgroup: `CPUQuota=` is an absolute ceiling as a percentage of one CPU, `CPUWeight=` is only a relative share under contention, `MemoryHigh=` throttles and reclaims before the hard `MemoryMax=` ceiling (which can OOM-kill inside the cgroup), and `TasksMax=` limits processes and threads [S19]. For "half the machine": on an 8-core laptop, half is `CPUQuota=400%` — but for a background brain that is usually too generous; 100–200% is a saner starting cap, raised only while heavy local work runs. Set `MemoryHigh=` below half of RAM as the soft brake and `MemoryMax=` at or above the measured peak but not above the half-RAM budget. Bound journal/log growth too, so a crash loop cannot fill the disk [S19].

Sleep: do not permanently disable it. Checkpoint, tolerate suspend, resume. For bounded heavy jobs on AC, `systemd-inhibit` takes a sleep/idle lock for that command only (`block` prohibits, `delay` postpones) [S26]. Lid behaviour is separate config — test it; closed-lid in a bag is a heat risk.

### macOS: LaunchAgent

Per-user background processes are LaunchAgents; a user agent executes only while that user is logged in, its plist can live in the user's `Library/LaunchAgents`, launchd loads agents at login and launches those asking to run all the time, and at logout launchd sends `SIGTERM` to user agents [S11]. `KeepAlive=true` unconditionally keeps the job alive and implies `RunAtLoad`; `KeepAlive` can instead be a dictionary, for example restart only on unsuccessful exit, and jobs that exit quickly and frequently under `KeepAlive` are throttled by launchd. `RunAtLoad` launches once when loaded — use it deliberately, since speculative launches hurt login time. The process must not daemonise or fork away from launchd; it stays in the foreground and handles `SIGTERM`. Standard output/error paths, working directory, environment, priority, and soft/hard resource limits can all be set in the plist [S12]. A LaunchAgent running plain Python naturally has no Terminal window.

Gaps versus systemd: no wedged-process watchdog and no systemd-style CPU quota were found, so macOS caps are cooperative (plist limits, `Nice`, Python thread/process caps), measured with Activity Monitor/`top`. Exact hard CPU/RAM enforcement: **NOT CHECKED**. Solution: the brain's half-limit logic is the cap, launchd only supervises, a health check covers wedging.

macOS sleep menu names: **NOT CHECKED** officially. Plugged-in prevent-sleep may exist; closed-lid is separate. Tolerate sleep, resume.

### Windows: service wrapper first, Task Scheduler as starter

Task Scheduler settings include `-AllowStartIfOnBatteries`, `-DontStopIfGoingOnBatteries`, `-StartWhenAvailable`, `-WakeToRun`, `-ExecutionTimeLimit`, `-MultipleInstances`, `-Priority`, `-RestartCount`, `-RestartInterval`, and `-RunOnlyIfNetworkAvailable` [S18]. Two traps matter. First, without `ExecutionTimeLimit` the default Task Scheduler limit is **three days** — an always-on brain would be stopped on day three unless the limit is deliberately removed and verified on the target Windows version [S18]. Second, restart-on-failure is a finite count at a fixed interval (the documented example restarts 3 times at 60-minute intervals), with no watchdog for a hung process [S18]. That is a launcher, not a supervisor. **Toolbox:** fine for a first version and as the health-check launcher, weak as the only self-healing.

WinSW wraps any executable as a real Windows service from an XML config: start mode defaults to Automatic, `hidewindow=true` prevents a console window, `onfailure` elements restart the service with growing delays (10 seconds, then 20 seconds, and so on; the last action repeats if failures continue), `resetfailure` resets the failure count after a healthy run (default 1 day), stop first tries Ctrl+C/close and waits before terminating, and priority can be set below normal so the brain does not fight interactive use. It installs as LocalSystem by default; use LocalService, NetworkService, or a least-privilege user account instead if high privilege is not needed [S24]. NSSM does the same job differently: it restarts the managed application if it dies without a stop signal, pauses increasingly longer between restart attempts up to four minutes when the app fails to stay up, supports a configurable restart delay, exit-code actions, process priority and CPU affinity, I/O redirection, and suppressing the console window [S25]. Either is a **win**; WinSW is the first pick because its config is one reviewable XML file with explicit backoff, NSSM the fallback if affinity control matters more. Both are free; difficulty (one admin install) is flagged, not a rejection — the free path if admin is unavailable is Task Scheduler at logon plus the health check.

Service-account reality: it runs before login, may not see the user's profile/files/drives/credentials, and has no desktop. Put state in a path that account can reach and test as that account. Windows sleep/lid official pages: **NOT CHECKED**; sleep timeout and lid action are separate, closed-lid running is a heat risk. Checkpoint, resume, heavy work on AC only.

## Phone: Nothing Phone (3), Android, Termux

### What stops it

Four different mechanisms, four different fixes. Confusing them is why "I set battery to unrestricted and it still died" happens.

1. **Doze.** When the device is unplugged, stationary, and screen-off for a period, Android suspends network access, ignores wake locks for non-exempt apps, and defers jobs, syncs, and standard alarms to maintenance windows that get less frequent over time. It exits on movement, screen-on, or charger connection [S1].
2. **App Standby / standby buckets.** Android 9+ sorts apps into active, working set, frequent, rare, restricted, and never buckets; the bucket controls job frequency and duration, alarms, and network. Restrictions apply on battery — charging removes most of them — a long-running foreground service can keep an app active, the restricted bucket can cut jobs to once a day for up to 10 minutes and one alarm a day, and user-designated unrestricted apps are exempt from the restricted-bucket inactivity trigger [S2]. Power-management limits confirm the shape: charging generally removes job/alarm/network limits, Doze defers jobs to maintenance windows, and manually unrestricting battery gives generous job execution and unrestricted network unless Data Saver is on. Android 16 changed job execution quotas, so never promise unlimited scheduled-job runtime [S3].
3. **Battery optimisation.** Partially exempt apps can use the network and hold partial wake locks during Doze/App Standby, though other restrictions can still apply, and the user can configure the exemption in Settings [S1]. Android 12+ also restricts starting foreground services from the background, with exemptions including the boot-completed receiver and the user turning off battery optimisations [S4]. Note carefully: a plain `termux-notification` is not a true Android foreground service. Termux's persistent notification plus wake-lock service is the practical mechanism; its exact internal classification was not confirmed from an official Termux source, so do not claim foreground-service guarantees for it.
4. **Phantom-process killer (Android 12+).** Android can kill an app's child processes when there are more than 32 phantom processes or excessive background CPU. The symptom is `[Process completed (signal 9) - press Enter]`. Termux processes are child processes of the Termux app, so the supervisor and the supervised brain can both be killed [S5]. This is the killer that battery settings do not fix.
5. **Memory/human actions.** Android can still kill Termux under low memory — half-RAM/small process count are reliability features. Force-stop defeats everything until relaunch. Don't swipe away the persistent notification; avoid cleaner apps.

**Nothing OS specifically: NOT CHECKED** for Nothing Phone (3) / current Nothing OS background-killing rules — no official device-specific page was found or opened in this pass. What was opened: Nothing's generic support guidance (some Android phones clean background apps overnight or during use; manually whitelist the app; on some models long-press app → App Info → Battery → **Unrestricted**; allow high background power consumption and auto-start where present; lock the app in recents where available; names vary by model and version) [S22], and a secondary Nothing guide reporting Nothing OS is close to stock Android with no separate auto-start list found, recommending Unrestricted battery, turning off "Pause app activity if unused," leaving Adaptive Battery on first and turning it off only if stopping continues, keeping Battery Saver off while relying on the brain, and locking in recents if offered [S13]. DontKillMyApp's homepage was opened but gives only a generic vendor warning; its Nothing-specific guidance is **NOT CHECKED** — no Nothing page was opened [S21]. Practical rule: apply the stock-Android steps plus Nothing's generic Unrestricted guidance, then verify on the actual phone with screen-off, overnight, reboot, and OS-update tests. Do not promise Nothing-specific behaviour that was not checked.

### The fixes, layered

- **`termux-wake-lock`** triggers a wake lock so Android does not go into deep sleep [S9]. It is runtime state only — lost on reboot or app kill, so the boot script must reacquire it. It costs standby battery; one secondary guide estimates easily 2–3× idle drain, labelled here as a secondary estimate, not measured on a Nothing Phone (3) [S14]. It also does not guarantee Wi-Fi performance with the screen off. Wake lock alone is a **loser** as a complete solution: necessary layer, poor battery, no reboot or crash recovery.
- **Termux:Boot** runs scripts immediately after device boot. Install it from the same source as Termux (do not mix Google Play and F-Droid signing sources), turn off battery optimisation for both Termux and Termux:Boot, launch Termux:Boot once so Android allows it at boot, and put executable scripts in `~/.termux/boot/` (multiple files run sorted). Run `termux-wake-lock` first; to start termux-services on boot, source `$PREFIX/etc/profile` after the wake lock [S10].
- **termux-services / runit:** `pkg install termux-services`, restart Termux so the service daemon starts, then `sv-enable <service>`, `sv up`, `sv down`, `sv-disable`; disabled state is a `down` file in the service directory. A custom service is `$PREFIX/var/service/<name>/run`, made executable, with optional log service; logs land in `$PREFIX/var/log/sv/<service>/current` [S23]. The run script must `exec` the brain in the foreground so runit can supervise it — never daemonise. runit restarts an exited service; if `./run` exits immediately, `runsv` waits a second before restarting [S28]. That one-second floor is not backoff — the brain's own crash-loop policy (below) has to supply the rest. And the supervisor itself can be killed by Android, so supervision is a safety net, not a replacement for the exemptions and phantom fix.
- **`termux-job-scheduler`** hands periodic work to Android's own JobScheduler: period, persisted-across-reboot, network, battery-not-low, and charging conditions; minimum periodic interval 15 minutes since Android N; reusing a job ID overwrites the previous job [S7]. Use it for the independent health/heartbeat job — Android owns it, so it can notice Termux being dead — not for minute-level supervision. It can still be deferred by Doze/standby unless exemptions and charging conditions align, so heartbeat grace periods must allow for that. **Toolbox/win** as the independent layer.
- **Cron (`crond`)** under termux-services is a supported service [S23] and field guides use a cron health check every 10 minutes to restart a dead agent session [S15]. Useful, but cron dies with the Termux process. **Toolbox:** inner health check only, always paired with job-scheduler as the outer one.
- **`nohup`/tmux alone: loser** for an always-on brain. It survives disconnect, not Android policy or reboot; a field test showed a `nohup` loop dying after screen-off while wake lock, Boot, and job-scheduler each solved a different failure [S6].

### Phone alone vs computer once

| Step | Phone alone | Computer once |
|---|---|---|
| Install Termux, Termux:Boot, Termux:API from the same source | Yes | — |
| Battery Unrestricted for all three; pause-if-unused off | Yes | — |
| Launch Termux:Boot once; boot script; packages; runit services; scheduled jobs | Yes | — |
| Android 14+: Developer options → **Disable child process restrictions** | Yes; persists after reboot; turning Developer options off turns it back off [S5] | — |
| Android 12/12L/13 phantom-process ADB commands | Wireless debugging + Termux `android-tools`/LADB/Shizuku per secondary guidance — test it, do not assume [S5] | Yes, the reliable route |
| Optional ADB battery-whitelist command | Same wireless-ADB caveat | Yes |
| Lock Termux in recents, if Nothing OS offers it | Yes | — |
| Re-check after major OS/vendor update | Yes — settings may reset | Reapply ADB if needed |

The documented ADB route for Android 12/12L/13 raises the phantom-process limit and disables phantom monitoring (`device_config` sync-disable, `max_phantom_processes` raised, `settings_enable_monitor_phantom_procs false`; the third command is reported for 12L/13, while on Android 12 raising the limit is the key step) [S5]. No root is required for the recommended design. Root/chroot phone servers exist and work (below), but they are **toolbox, medium confidence**: more control, worse security, update, and recovery risk, and not needed for the brain core.


## Self-healing

Three independent layers. Each layer assumes the one inside it can die.

**Layer 1 — process supervisor.** systemd, launchd, the Windows service, or runit restarts a crashed brain, with restart delay/backoff and a crash-loop cap so a broken build cannot spin. The brain writes state and checkpoints atomically (write-temp-then-rename), so a restart resumes work instead of repeating side effects — a restarted brain that re-sends messages or re-runs finished jobs is worse than a dead one. A single-instance lock stops duplicate brains when the supervisor and a health check both try to start it at once. Separate the small brain core (supervision, heartbeat, queue) from the heavy worker (model, indexing), so a heavy-worker crash never kills the heartbeat.

Crash-loop policy (tune on real machine): delays 5s/15s/30s/60s/300s capped; max 5 restarts/10 min, then degraded mode (heavy down, heartbeat alive, owner told); reset after 30 min healthy. Linux/Windows supervisors enforce much natively [S19][S24][S25]; runit's only brake is 1s [S28], so its wrapper must count starts itself.

**Layer 2 — health check.** Supervisor status alone is not health; a process can exist and be wedged, or exist and have done no successful work for hours. The health check verifies: supervisor status, brain process present, heartbeat timestamp fresh, local status file/endpoint responds, disk space sane, battery/temperature gates sane, and last *successful work* timestamp recent — not just process existence. Laptop: systemd watchdog for the wedged case [S19], plus a scheduled check. Phone: cron every 5–10 minutes inside Termux [S15] plus `termux-job-scheduler` every 15–30 minutes as the Android-owned fallback that survives Termux death [S7]. If wedged: graceful terminate, wait, force-kill only after a timeout, restart through the supervisor, record the incident. Every restart and incident goes in a bounded local log the owner and other bots can read.

**Layer 3 — external heartbeat / dead-man's switch.** A killed process cannot send its own alert, so alert on *absence*, not only on explicit failure. The brain updates a small heartbeat every few minutes: a local file for other bots on the same machine, and an external ping so silence is noticed from off the device. Healthchecks.io is built for exactly this: it listens for HTTP pings, stays silent while pings arrive on time, and raises an alert when a ping does not arrive within period plus grace time, via email, webhook, SMS, Slack, and similar integrations; ping URLs are secrets and must be treated as such [S30]. **Win, high confidence** — detecting silence is something no plain chatbot and no on-device-only check can do. Price/terms are flagged, not a rejection: exact current free limits are **NOT CHECKED**, and the free paths are self-hosting Healthchecks, another always-on bot or device polling a heartbeat file, or a GitHub issue/file heartbeat if write frequency and permissions are acceptable. A GitHub heartbeat is visible to other bots, which is genuinely useful in this multi-bot setup, but every write is an API call with rate limits and a token to protect — prefer it at low frequency (for example hourly status) with the fast heartbeat going to a dead-man's switch or local file. Local Termux notifications cover the phone-in-hand case [S29]. Alert content: last heartbeat time, device, battery/charging, temperature if available, restart count, last error summary. No secrets, personal, or case data. Avoid alert spam: one alert on down, one on recovery, a reminder only after a long interval.

## Half-limits: cap CPU, RAM, battery, and heat

"Half" must be defined in numbers the brain checks itself, because on the phone (and mostly on macOS/Windows) there is no hard OS cap to lean on. Detect at startup and re-check periodically: OS/platform, logical CPU cores, total and available RAM, battery percentage, charging state, battery temperature, network type (Wi-Fi vs metered), disk free, and thermal/power state where available. Hardware is never assumed; the budget is computed from what is detected.

- **CPU:** worker threads/processes at most `max(1, floor(cores / 2))`. Heavy model/index jobs get fewer threads on the phone (2–4 depending on cores and heat) and must leave big-core headroom for the phone being a phone. Work goes through queues in chunks with yield points; no unbounded parallel subprocesses — on Android a low child-process count also reduces phantom-killer risk [S5].
- **RAM:** brain core plus worker resident target at or under half of total RAM, and on the phone judged against *available* RAM, not advertised RAM, leaving OS and user headroom. Model, context, and cache sizes are chosen from measured free RAM. Stream files, cap caches, never load a whole index plus extras "just in case." Field planning numbers for phone models: a 6 GB phone leaves roughly 3–3.5 GB for a model, 8 GB is more comfortable for 3B–4B Q4 models [S17] — treat as planning guidance, then measure on the actual device.
- **Battery and heat:** light supervision/heartbeat may run on battery. Heavy work runs only while **charging + on Wi-Fi + below a temperature threshold**. Pause heavy work when battery is below an owner-set floor (30–40% unplugged is a sane start), battery temperature is high (around 40–42 °C as a starting gate to validate on the device), the network is metered/off Wi-Fi for downloads and sync, Battery Saver is on, or the user is actively using a hot phone. Resume with hysteresis — pause at 42 °C, resume below 38 °C — so it does not flap. These thresholds are recommendations to test, **not** sourced Nothing Phone (3) limits; actual drain and temperature under brain workload on that phone are **NOT CHECKED** and need an on-device test. Sustained local generation is known to heat a phone, drain battery, and throttle, so wall power, airflow, and short batches are the pattern [S17].
- **Storage:** cap/rotate logs, batch writes, avoid constant fsync.

Android mechanisms, honestly graded:

- **`nice`** lowers scheduling priority for the heavy worker so interactive use wins. It is not a percentage cap, and an unprivileged process can generally lower its own priority but not freely raise it back. **Toolbox.**
- **`ionice`** may be unavailable or ineffective depending on Termux, kernel, and I/O scheduler. Optional only; never design around it. **Toolbox at best.**
- **Python `resource.setrlimit`** sets soft/hard limits where the OS supports them [S20]. `RLIMIT_CPU` is total CPU *seconds* before `SIGXCPU`, not a percentage — useful for bounded child jobs, dangerous if set naively on the always-on brain. `RLIMIT_AS`/`RLIMIT_DATA` can cap address space/heap but cause allocation failures and crashes, so use them on child workers with restart handling, not the core. `RLIMIT_NPROC`, `RLIMIT_NOFILE`, and file-size limits can bound runaway children and logs. Availability varies by platform; test in Termux. **Toolbox.**
- **cgroups:** Android uses cgroups/task profiles internally to control CPU and memory, defined by system/vendor files and applied by the framework/init [S16]. No evidence was found that an unprivileged Termux app can create its own cgroup or write `cpu.max`/`memory.max`. Conclusion: **cgroups exist on Android but are not a practical unprivileged Termux control surface.** Do not design around writing `/sys/fs/cgroup`. Root could change this; root is not the main pick. The brain's own cooperative caps are the cap. **Loser as a Termux mechanism, high confidence; win on Linux** where systemd hands the service a cgroup [S19].
- **Termux:API** is the sensor path: a companion app plus Termux package exposing Android APIs to scripts [S29]. `termux-battery-status` returns JSON with percentage, plugged/charging status, and temperature; `termux-wifi-connectioninfo` reports Wi-Fi state; `termux-notification` sends alerts, including ongoing notifications [S29]. Poll sparingly — every 1–5 minutes or before a heavy job, not continuously — because polling itself costs battery. Official Termux:API wiki command pages were not opened; field names here are from a secondary guide, so verify exact output on the device. **Win as the sensing layer, medium-high confidence.**

Laptops: Linux real caps [S19][S26]; macOS plist/Nice/cooperative [S12]; Windows priority/affinity [S24][S25], Job Objects **NOT CHECKED**. Heavy on AC, pause low-battery, checkpoint/resume.

## Real long-lived Termux projects: what the field reports actually show

Most are guides/single-device reports, not controlled studies. Long-term uptime/battery percentages: mostly **NOT CHECKED**.

- A 24/7 Android-agent guide uses the same layered pattern (Boot, API, exemption, phantom fix, termux-services, 10-minute cron health check) [S15]. No measured long-term uptime/battery table. **Toolbox/win pattern reference.**
- The Big Iron Termux-services guide describes the layered defence (battery exemption, wake lock, phantom disable, Boot, termux-services) improving survival from "dies every few hours" to "usually survives days, definitely survives a clean reboot correctly," with wake-lock standby drain estimated at 2–3× idle, and an explicit warning that an unrooted phone will not match a Raspberry Pi/mini-PC [S14]. This is the most honest uptime expectation found.
- A Termux SSH-server report: wake lock + runit `sshd` + Termux:Boot worked through a reboot and a screen-off hour on one phone/Android build, framed by its author as a one-device result, not a promise [S6]. A companion background-scripts report showed a `nohup` loop dying after screen-off, each fix solving a different failure, and job-scheduler entries accumulating and surviving reboot in the author's test [S7].
- Phone LLM report (Poco M6 Pro, Termux, `llama.cpp`, Gemma ~5–6 tok/s): sustained generation heats/drains/throttles; wall power, airflow, short batches; no uptime claim [S17]. The model worker is the heat problem, not the brain core.
- The strongest phone-as-server report is a rooted Nothing CMF Phone 1 replacing a cheap VPS: Termux as host control plane (OpenSSH, runit, Caddy, Cloudflared, Termux:Boot, Tailscale), persistent wake lock, idle disabled, Termux/Boot/Tailscale exempted from background restrictions, child-process limiter disabled, Wi-Fi suspend prevented, services surviving reboot and network moves, deploys from Git with health checks. It needed root and a real chroot because PRoot was too slow for its Chrome workload, and the write-up is explicit that chroots are compatibility, not a security boundary, and rooting expands trust [S31]. This is a secondary summary of the original essay; the original was not opened, so details are **NOT CHECKED** firsthand. Lesson for M11: the unrooted layered stack is the same shape minus root; root buys performance and control at security/update cost. **Toolbox, medium confidence** — copy the layering and health checks, not the root, unless a measured need appears.
- ClawMobile: open-source agent runtime, Android app plus optional Termux/OpenClaw shell runtime (MIT, public preview), capability added only as the user enables it [S32]. Proves agent-on-phone ships; does not prove multi-week uptime, and may store sensitive artifacts. **Toolbox** reference/component; keep own supervision/caps regardless.

## Risks and blockers, each with a solution

- **Android kills the supervisor itself** (memory pressure, vendor policy, OS update resetting settings). Solution: layered recovery (Boot + job-scheduler + external heartbeat), small process count, half-RAM budget, re-check settings after updates, alert on silence. Accept days-scale uptime on the phone; put anything that must never miss on the laptop.
- **Crash loop drains battery / fills disk.** Solution: backoff, start limits, degraded mode, bounded rotated logs, heartbeat stays up while the heavy part stays down.
- **Wedged but alive.** Solution: watchdog on Linux, health check verifying fresh heartbeat and last successful work everywhere else, terminate-then-kill-then-restart.
- **Duplicate brains after competing restarts.** Solution: single-instance lock, atomic checkpoints, idempotent jobs.
- **Heat and battery wear on the phone.** Solution: heavy work only charging + Wi-Fi + cool, hysteresis, short batches, airflow; consider a charge limit if the phone offers one (NOT CHECKED for Nothing Phone (3)).
- **Wake lock standby drain.** Solution: it is the price of screen-off reliability [S9][S14]; keep the core tiny so the lock is the main cost, and let heavy work wait for charging.
- **Windows service account cannot see user files/network.** Solution: least-privilege account chosen deliberately, state in a reachable path, test as that account [S24].
- **Task Scheduler three-day default limit.** Solution: remove/verify `ExecutionTimeLimit`, or use a service wrapper [S18].
- **Sleep/lid surprises on laptops.** Solution: checkpoint-and-resume design, inhibit sleep only for bounded AC-powered jobs [S26], test lid behaviour on the actual machine, never run closed-lid in a bag.
- **Heartbeat token/URL leaks.** Solution: treat ping URLs and any GitHub token as secrets, least privilege, low-frequency external writes [S30].
- **Nothing OS unknown.** Solution: stock-Android steps plus generic Nothing guidance [S13][S22], then on-device screen-off/overnight/reboot/update tests before trusting it. NOT CHECKED items below stay NOT CHECKED until those tests run.

## NOT CHECKED list

1. Nothing Phone (3) / current Nothing OS-specific background-killing rules — no official device-specific page found/opened; only generic Nothing support [S22] and a secondary guide [S13].
2. DontKillMyApp Nothing-specific guidance — homepage opened [S21], no Nothing page opened.
3. Official Termux:API command output fields — secondary guide only [S29]; verify on device.
4. macOS/Windows exact sleep and lid settings, and hard CPU/RAM enforcement (incl. Windows Job Objects) — no official pages opened for these specifics.
5. Healthchecks.io current free limits — docs opened [S30], pricing/limits not checked; free paths named above.
6. Real-project long-term uptime/battery percentages — reports are anecdotal or short [S6][S7][S14][S15][S17]; seg6 original essay not opened, secondary summary only [S31].
7. Nothing Phone (3) actual battery drain/temperature under brain workload, and charge-limit availability — requires on-device test.
8. systemd `RestartSteps=`/`RestartMaxDelaySec=` availability — depends on target systemd version [S19].

## Sources

Preferred domains (wiki.termux.com, developer.android.com, dontkillmyapp.com, learn.microsoft.com, github.com) are marked ★. All links read 2026-12-12.

- [S1] ★ Android Doze and App Standby — https://developer.android.com/training/monitoring-device-state/doze-standby.html — read 2026-12-12
- [S2] ★ Android App Standby buckets — https://developer.android.com/topic/performance/appstandby — read 2026-12-12
- [S3] ★ Android power-management limits — https://developer.android.com/topic/performance/power/power-details.html — read 2026-12-12
- [S4] ★ Android foreground-service background-start restrictions — https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start — read 2026-12-12
- [S5] Andronix signal-9 / phantom-process troubleshooting — https://docs.andronix.app/troubleshooting/signal-9 — read 2026-12-12
- [S6] OpenLinuxLab Termux background scripts / SSH server reports — https://www.openlinuxlab.com/2026/11/keep-termux-scripts-running-in.html and https://www.openlinuxlab.com/2026/12/blog-post.html — read 2026-12-12
- [S7] OpenLinuxLab Termux non-root guide incl. job-scheduler — https://www.openlinuxlab.com/2026/08/termux-on-android-non-root-complete.html — read 2026-12-12
- [S8] Red Hat systemd user services / linger — https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/deploy-enabling_systemd_services — read 2026-12-12
- [S9] ★ Termux wake lock wiki — https://wiki.termux.com/wiki/Termux-wake-lock — read 2026-12-12
- [S10] ★ Termux:Boot wiki — https://wiki.termux.com/wiki/Termux:Boot — read 2026-12-12
- [S11] Apple launchd jobs archive — https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html — read 2026-12-12
- [S12] launchd.plist manpage, macOS — https://man.freebsd.org/cgi/man.cgi?query=launchd.plist&sektion=5&apropos=0&manpath=macOS+13.6.5 — read 2026-12-12
- [S13] Nothing background-apps guide — https://llcloud.app/guides/stop-nothing-killing-apps/ — read 2026-12-12
- [S14] Big Iron Termux services / phantom killer guide — https://www.bigiron.cc/guides/termux-services-that-survive-the-phantom-process-killer — read 2026-12-12
- [S15] KitRank 24/7 Android agent guide — https://kitrank.dev/how-to/how-to-run-an-ai-agent-24-7-on-an-old-android-phone-or-tv-box.html — read 2026-12-12
- [S16] AOSP cgroups — https://source.android.com/docs/core/perf/cgroups — read 2026-12-12
- [S17] Phone local-LLM server report — https://www.itechguides.com/choosing-a-local-llm-server-old-phone-or-desktop/ — read 2026-12-12
- [S18] ★ Microsoft Learn New-ScheduledTaskSettingsSet — https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset?view=windowsserver2025-ps — read 2026-12-12
- [S19] systemd watchdogs/cgroups self-healing article — http://mituakter.com/dispatches/systemd-watchdogs-cgroups-v2-self-healing-services — read 2026-12-12
- [S20] Python resource module docs — http://docs.python.org/release/3.4.3/library/resource.html — read 2026-12-12
- [S21] ★ DontKillMyApp homepage — https://dontkillmyapp.com/ — read 2026-12-12
- [S22] Nothing support, generic background-disconnect guidance — https://support.nothing.tech/hc/en-us/articles/34187367454481-Why-does-the-Nothing-X-App-frequently-disconnect-from-the-Watch — read 2026-12-12
- [S23] ★ Termux-services wiki — https://wiki.termux.com/wiki/Termux-services — read 2026-12-12
- [S24] ★ WinSW XML config docs — https://raw.githubusercontent.com/winsw/winsw/v3/docs/xml-config-file.md — read 2026-12-12
- [S25] NSSM source/docs — https://git.nssm.cc/nssm/nssm/src/b013e3bce4a3abd1e0c02297a2ac8d6c6d66c169 — read 2026-12-12
- [S26] freedesktop systemd-inhibit manpage — https://www.freedesktop.org/software/systemd/man/250/systemd-inhibit.html — read 2026-12-12
- [S28] Debian runsv(8) manpage — https://manpages.debian.org/testing/runit/runsv.8.en.html — read 2026-12-12
- [S29] Termux:API guide — https://termuxtools.com/termux-api-android-hardware/ — read 2026-12-12
- [S30] Healthchecks.io documentation — https://healthchecks.io/docs/ — read 2026-12-12
- [S31] CMF Phone 1 Termux server summary — https://explainx.ai/blog/cmf-phone-1-termux-home-server-vps-replacement-august-2026 — read 2026-12-12
- [S32] ★ ClawMobile GitHub repository — https://github.com/ClawMobile/ClawMobile — read 2026-12-12

32 pages opened firsthand across 25 domains on 2026-12-12. Search snippets were not cited. Anything not opened is marked NOT CHECKED above.
