# B9 P2 — Phone overnight assistant: runs only plugged in + Wi-Fi, no tapping start

Date: 2026-12-12. Scope: part 3 only — Micah's Nothing Phone (3) as a
night-time assistant for him alone (coding + web scraper). Not the
builder-bot control panel (part 1), not the kids' laptop brain (part 2).
Model choice is P1's problem (no Qwen4 fits the phone; a fitting
non-Qwen4 model or a laptop-hosted Qwen4 over Wi-Fi are the options).
This file is the **scheduling and survival design**: start by itself,
only while charging on Wi-Fi, stop cleanly if either drops, leave a
morning summary.

## Plain answer first

**Yes, this can be built with free parts, and Termux is the practical
route.** Android itself can enforce "charging + unmetered network"
conditions; Termux exposes those conditions to scripts. The design below
uses a 15-minute Android-owned trigger as the gatekeeper, a wake lock
only while work is actually running, checkpointed work units so any stop
is clean, and a summary file + notification by morning. No root, no paid
service, no tapping start each night.

## 1. The two condition systems Android offers

**WorkManager / JobScheduler (own-app route).** Android's WorkManager
constraints include `NetworkType.UNMETERED` (Wi-Fi-class network) and
`setRequiresCharging(true)`; work runs only when **all** constraints are
met, and if a constraint stops being met mid-run, WorkManager stops the
worker and retries when conditions return. That stop-and-retry behaviour
is exactly the clean-stop requirement, built in.
[developer.android.com — Define work requests](https://developer.android.google.cn/develop/background-work/background-tasks/persistent/getting-started/define-work?authuser=3)
(accessed 2026-12-12; Chinese-locale mirror of the Android Developers
page — same content, noted)
Cost of this route: building and maintaining an APK, and foreground-service
rules if the work must run for hours (section 4).

**termux-job-scheduler (Termux route — recommended).** Termux's scheduler
hands periodic work to Android's JobScheduler with flags including
`--network unmetered`, `--charging true`, `--persisted true` (survives
reboot), `--battery-not-low` (defaults true), and a minimum period of
15 minutes (900,000 ms) imposed by Android. Reusing a job-id overwrites
that job, which makes re-registering safe.
[openlinuxlab.com — Keep Termux scripts running](https://www.openlinuxlab.com/2026/11/keep-termux-scripts-running-in.html)
(accessed 2026-12-12; secondary source quoting the command's own help —
wiki.termux.com direct pages were NOT CHECKED, search returned no
results for them)

Recommended registration (once, not nightly):

```
termux-job-scheduler -s ~/night/gate.sh --job-id 41 \
  --period-ms 900000 --network unmetered --charging true \
  --battery-not-low true --persisted true
```

## 2. The gatekeeper pattern (no tapping start)

The scheduled script is a **gate**, not the worker. Every 15 minutes
Android wakes it only if charging + unmetered network already hold; the
gate then checks the rest itself and either starts/continues work or
exits quietly:

1. **Time window:** only proceed inside Micah's night window (e.g.
   23:00–07:00 local). Outside it, exit. This fixes the scheduler's one
   weakness — it cannot fire at an exact time of day.
2. **Double-check conditions in-script** with Termux:API:
   `termux-battery-status` (JSON: percentage, charging/plugged state,
   temperature) and `termux-wifi-connectioninfo` (current Wi-Fi).
   Termux:API needs both the companion app and the `termux-api` package,
   installed from the **same source** as Termux itself (F-Droid or GitHub
   releases — mixing sources breaks signatures).
   [openlinuxlab.com](https://www.openlinuxlab.com/2026/11/keep-termux-scripts-running-in.html)
   (accessed 2026-12-12)
3. **One worker only:** lockfile with PID; if a worker is already running,
   exit. The 15-minute trigger then doubles as a watchdog that restarts
   a dead worker on the next tick — self-healing without supervision.
4. **Temperature gate:** if battery temperature from
   `termux-battery-status` is above a set ceiling, skip this tick
   (solution to the heat blocker from P1: pause, don't cook).
5. Start the worker detached, take the wake lock (section 3), log the
   start line with time and conditions.

After a reboot, `--persisted true` keeps the job registered, and
Termux:Boot (scripts in `~/.termux/boot/`, add-on opened once so Android
registers it) can re-register the job and restore state. Either way,
Micah's only nightly action is plugging the phone in on home Wi-Fi —
which is the condition, not a start button.

## 3. Wake locks, Doze, battery saver — the traps

- **Doze** defers background CPU/network, suspends network access,
  **ignores wake locks**, and stops JobScheduler when the device is
  unplugged, stationary, screen off. Crucially, **connecting a charger
  exits Doze**, and plugging in releases apps from App Standby — so the
  "only while charging" rule is not just Micah's preference, it is what
  makes overnight work possible at all.
  [developer.android.com — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby.html)
  (accessed 2026-12-12)
- **Wake lock:** `termux-wake-lock` / `termux-wake-unlock` keep the CPU
  awake with screen off. Hold it only while the worker runs; release on
  every exit path (trap), because a leaked wake lock drains the battery
  all day. Keep Termux's persistent notification — swiping it away can
  kill background processes. Without a wake lock, tasks run very slowly
  or pause.
  [openlinuxlab.com](https://www.openlinuxlab.com/2026/11/keep-termux-scripts-running-in.html)
  (accessed 2026-12-12)
- **Battery optimisation exemption:** set Termux (and Termux:API/Boot)
  to Battery → Unrestricted once. Partially-exempt apps may use network
  and hold partial wake locks during Doze/App Standby; users control the
  list in Settings → Battery → Battery Optimization.
  [developer.android.com — Doze and App Standby](https://developer.android.com/training/monitoring-device-state/doze-standby.html)
  (accessed 2026-12-12)
- **Battery Saver mode** is the trap that overrides good intentions: if
  it is on (manually or auto at low battery), background work is
  restricted even plugged in on some builds — NOT CHECKED on Nothing OS
  specifically. Solution: charging + battery-not-low conditions mean the
  phone should be near full; also add a gate check that refuses to start
  below a set percentage, and note Battery Saver in the morning summary
  if a night produced nothing.
- **Background-core throttling:** measured on another phone, a model
  dropped from 15.6 tok/s to under 1 tok/s when Android moved it to
  throttled cores with the terminal off screen (P1 source). Overnight
  there is no screen to keep Termux on, so design for the slow case:
  4 threads, small chunks, generous time budgets, and measure the real
  overnight rate on Micah's handset before promising throughput.
  [cntlaser.com Termux Pocket LLM](https://www.cntlaser.com/guides/termux-pocket-llm/)
  (accessed 2026-12-12; outside preferred list, noted)
- **Wi-Fi with screen off** can lose packets even with a wake lock
  (Termux manual warning via secondary source above). Solution: scraper
  fetches must be resumable/idempotent with retries and per-item
  checkpoints, never one giant download that restarts from zero.

## 4. Clean stop when charging or Wi-Fi drops

Two layers, because neither alone is instant:

1. **Android layer:** JobScheduler conditions stop *new* gate ticks when
   unplugged/off Wi-Fi. (In the WorkManager app route, Android also stops
   a running worker when constraints break — one point in that route's
   favour.)
2. **Worker layer (Termux route):** the worker polls conditions every
   30–60 seconds (`termux-battery-status` plugged state +
   `termux-wifi-connectioninfo`). On loss: finish or abandon the current
   small work unit, write checkpoint + log line ("stopped 03:12, charging
   lost"), release wake lock, exit. Work is split into small units
   (one page scraped, one file drafted, one test run) each checkpointed
   to disk before the next starts, so a hard kill by Android loses at
   most one unit and the next gate tick resumes from the checkpoint.
   Also cap total run time and per-unit time so a hung fetch cannot eat
   the night.

If a custom app is ever built instead: foreground services need a
declared type since Android 14; `dataSync` fits fetch/download work but
media-processing-style types carry about a 6-hours-per-24 limit, and
`shortService` is about 3 minutes — chunk overnight work under any cap
and handle the timeout callback by stopping cleanly.
[developer.android.com — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
(accessed 2026-12-12)

## 5. Morning summary

- Worker appends to `~/night/summary-YYYY-MM-DD.md` all night: units
  done, units failed with reason, stops/restarts with cause, model used
  (named honestly — not-Qwen4 if it isn't), tokens/time if available,
  battery start/end and peak temperature.
- At window end (or first gate tick after it), post one notification via
  `termux-notification` with the headline counts and summary path; keep
  the full file for detail. One notification, not a stream.
- A night with zero work still produces a summary line saying why
  (never charged, Wi-Fi down, too hot, battery saver) — silence must
  never be ambiguous between "all done" and "never ran".

## 6. Verdicts vs plain chatbots (ChatGPT / DeepSeek / Claude / Muse)

- **Termux gate + worker design: win** for this job — free, scriptable,
  condition-enforced by Android itself, resumable, no account or credits.
  Cloud chatbots cannot run unattended on the phone under Micah's
  charging/Wi-Fi conditions at all. Confidence: high on mechanism
  (official Android docs), medium on Nothing OS quirks until tested on
  the handset.
- **WorkManager own-app route: toolbox** — cleaner constraint-stop
  semantics, but APK build/maintenance cost for no quality gain here.
  Confidence: high.
- **Wake-lock-only daemon (no scheduler): loser** — drains battery,
  dies on reboot, ignores conditions. Confidence: high.
- **Scraper/coding quality** still depends on P1's model answer; this
  design deliberately does not care which model fills the worker slot.

Licence/price flags: Termux, Termux:API, Termux:Boot are free/open
(F-Droid/GitHub). No paid service anywhere in this design. Nothing was
dropped for price.

## NOT CHECKED list (P2)

- wiki.termux.com pages direct (search returned none; secondary source
  quoting command help used and noted).
- Nothing OS battery-saver / background-kill behaviour on Phone (3)
  specifically — must be tested on Micah's handset (one screen-off hour,
  then one full night, checking logs).
- Exact `termux-wifi-connectioninfo` JSON fields on current version.
- Whether Android 15/16 on this phone throttles Termux cores overnight
  as measured on the Samsung in P1's source — plan for slow, measure.
- Foreground-service `dataSync` timeout details beyond the types page
  opened (only relevant if the app route is chosen).
