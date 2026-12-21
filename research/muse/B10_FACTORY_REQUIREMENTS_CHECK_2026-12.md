# B10 — Software factory research vs Micah's requirements (one-run check)

FOR: Micah · FROM: Muse · Issue #612 (bundle B10) · Date checked: **2026-12-21**
Map: Opencode- #411 rows N16 and S2.

How checked: every source named in issue #612 was read firsthand on 2026-12-21 —
the Opencode- research files (R15, the M2 critic, R1, R7, R8, R11, R12, R13, R17,
R18, R21, R22, R23, R25, R27, R28, the repo ledger, the six architecture files,
B9, M10–M15, T1–T4, issues #411 and #327, the panel, `factory.json`, the factory
Dockerfile and the factory workflow), the apccs factory code and issues
(#407, #398, #399, #420, #422), and the Workflows repo (Codex CI, factory watch,
lane budget, issues #96, #100, #101, #103). Vendor pages were opened firsthand
on 2026-12-21 to confirm what each brand does (links and dates in §7).
Nothing was run, built, installed or imported — repo code was read as plain
text only. NOT CHECKED is written where a source would not show the fact.

## 1. Short answer

The research covers almost the whole factory Micah asked for on paper, and the
core of it is genuinely built: a pinned container checks every change, failures
are sorted by plain rules before any model is paid, repairs are capped at
2 rounds per lane, and a draft PR opens only when the factory is green.
What is not there yet: the factory runs **one job at a time**, its two named
backup lanes (Muse, then Gemini) are **both switched off** in the lane
register, the repair lanes are pinned to an old PR commit instead of `main`,
apccs's own `main` is not watched, tests are protected by a prompt line rather
than a lock, and nothing measures whether a finished PR was actually ready to
merge. Scale to millions exists only as a design, and one load-bearing part of
that design (Kora) was already refuted by the M2 critic.

Counts — Group A: 0 covered / 6 partly / 0 missing · Group B: 4 / 4 / 1 ·
Group C: 4 / 12 / 3 · Group D: 2 beat / 2 partly / 1 not beaten ·
Group E: 2 can / 2 partly / 3 can't (platform limits).

## 2. Group A — Micah's own 6 requirements (11 Dec 2026)

Wording source: apccs `factory/README.md`, read 2026-12-21, quoting the Owner,
11 Dec 2026.

| # | Requirement | Verdict | Covered by (research) | Built / designed / nothing | What's missing |
|---|---|---|---|---|---|
| A1 | Complete pipeline like Codex; each job builds and tests in its own sandbox | Partly | R15-1, R15-2, R15-4 (devcontainers, SWE-ReX, `act`) | **Built, partly** — apccs `code/apccs2_factory.py` builds a digest-pinned image and runs each step in a fresh container, network off unless a step says `"network": true`; Codex CI runs it before any PR (Workflows #96) | The *check* is containerised; the agent's own editing runs unsandboxed on the Actions runner, unlike Codex cloud where the agent works inside the container |
| A2 | Fully automatic: no failed run, PR or code enters the system; it finds the cause, repairs and reruns by itself | Partly | R15-2, R15-6 (Eve stations, `diagnose_ci_failure`, papers 2612.14604, 2612.01448) | **Built, mostly** — fixed-rule classification (infra / environment / flaky / code), repair loop, escalate after the same failure signature 3 times, factory watch files repair jobs for a red `main` by itself, draft PR only when green | By design a person is the end of the line after 3 tries; a flaky test is marked green after one rerun; a red `main` can wait for the hourly watch plus the 3-hourly Codex CI; green-CI-swallowed-errors is not fully closed (see D3) |
| A3 | Fewest tokens possible | Partly | R15 token budget targets; R21 (measured harness overhead); R11 (compaction); ROUTER_SWARM §5 (least-token math) | **Built, partly** — repairs see only a digest of at most 40 lines / 4,000 characters (~1k tokens), classification spends no model tokens, the same session is resumed, lane budget skips lanes near their limits (Workflows #103) | R15's per-job token budget is a target "to measure", not a measured or enforced per-job counter in the factory itself |
| A4 | Rivals or beats Codex and the name brands; could serve millions | Partly | R15 Parts A–C; M2 critic §2 (brand-by-brand check, 2026-12-12) | **Designed only** for scale — nothing built past the one-person $0 path | The scale path rests on Kora, whose Landlock / warm-pool / merge-queue claims M2 could not find in its README (M2 §1, §4); no load or multi-tenant evidence exists |
| A5 | Part of the builder bot control panel; later passed down to the kids' interface | Partly | R25 (whole-system fit); B9_C1 (panel runs both); R8, R12, B9_L1 (kids' side) | **Built, partly** — the factory is one module every bot uses; the panel router core and lane register are built in `panel/` (offline core + local API). Kids' interface: **research only**, which matches the Owner's own ruling in apccs #399 (kids' interface is a research topic, not a build) | The panel does not yet show or steer factory jobs end-to-end; no kid-safe factory surface exists |
| A6 | Every lane has a backup that takes over by itself; a stall is reported to Micah at once | Partly | R15-6; R17 (fast failover); LANE_LIMITS; panel `register.json` (a named backup per lane) | **Built, partly** — `repair_loop` detects a down lane (usage / quota / sign-in / timeout / missing tool) and moves to the next lane by itself; `code/apccs2_health_watch.py` names never-ran, late and stuck jobs | Codex CI's named backups are Muse, then the Gemini harness (Workflows `codex-ci.yml`) — and **both lanes are marked `off` in apccs `plan/lane_register.json`** ("Removed by the Owner, 11 to 16 Dec 2026"); stall reporting is the hourly watch and a daily usage line, not "at once" |

## 3. Group B — Codex's 9 cloud steps

Brand facts confirmed firsthand 2026-12-21: Codex creates a container per task,
runs the setup script (internet on), removes secrets before the agent phase,
caches container state up to 12 hours, keeps agent internet off by default
behind a proxy, uses `AGENTS.md` for project test/lint commands, and hands back
an answer plus a diff. Sources: https://learn.chatgpt.com/docs/cloud and
https://learn.chatgpt.com/docs/environments/cloud-environment (both read
2026-12-21).

| # | Step | Verdict | Covered by (research) | Built / designed / nothing | What's missing |
|---|---|---|---|---|---|
| B1 | Saved workspace recipe (repos, install script, network, secrets, settings) | Covered | R15-1 (devcontainer + lockfile) | **Built** — one `factory.json` + digest-pinned Dockerfile per repo, templates in apccs `factory/templates/` | No secrets/settings section — by design there are no secrets in the image at all |
| B2 | Fresh container per job from a ready image | Covered | R15-1, R15-4 | **Built** — fresh container per check; the image tag is a hash of the Dockerfile, so an unchanged image is never rebuilt | — |
| B3 | Setup runs first with internet; secrets removed before the AI works | Partly | M2 "copy first" #3 (two-phase environment contract) | **Designed** in research; **built differently** — steps are network-off unless a step opts in, and no GitHub credentials reach the factory (Workflows #96) | There is no setup phase that holds secrets and then removes them; our answer is "no secrets in the container", which is stronger but is not the same mechanism |
| B4 | Prepared workspace cached up to 12 hours | Partly | R15 Part B (layer / content-addressed caches) | **Built, partly** — Actions cache for downloads plus image-tag hashing | No prepared-workspace cache as such; nothing equivalent to the 12-hour container-state cache |
| B5 | AI works with internet off or an allow-list, through a proxy | Partly | R15 (Codex policy split: sandbox mode + approval mode) | **Built for the check** (network-off steps), **not for the agent** | The building agent itself works on the runner with internet; no proxy or allow-list governs the agent phase |
| B6 | `AGENTS.md` house rules | Covered | — (standing practice) | **Built** — `AGENTS.md` in all three repos, plus apccs `plan/RULEBOOK.md` read at every start | — |
| B7 | Run, edit, test, read errors, fix, repeat inside the workspace | Covered | R15-2 | **Built** — Codex CI plus the factory repair loop does exactly this loop; it stops when the failure stops changing | The loop runs on the runner, not inside the container (see A1) |
| B8 | Many jobs at once, each in its own workspace | Missing | R15 Parts B–C; ROUTER_SWARM (spawn cap) | **Designed only** | Codex CI picks **one** issue per run (its own step is named "Pick oldest eligible issue"); apccs `plan/lane_register.json` records Codex lane concurrency **1** (checked 2026-12-16) |
| B9 | Hands back a summary and the changed files as proof | Partly | R15-3 (gates + screenshots) | **Built, partly** — draft PR (the changed files), an issue comment with the factory line, and the run summary with the failure digest | Screenshot / visual proof for UI jobs is in the research design only; no factory step produces it |

## 4. Group C — 19 steps the other brands add

Brand facts confirmed firsthand 2026-12-21: Copilot cloud agent is assigned
from an issue, uses `AGENTS.md` / custom instructions and a
`copilot-setup-steps.yml` setup file, and opens a draft PR
(https://docs.github.com/en/copilot/tutorials/cloud-agent/improve-a-project,
read 2026-12-21). Factory.ai's Spec Mode plans read-only, asks for approval,
can save the plan as Markdown in the repo, and its Autonomy Levels are
Off / Low / Medium / High with an organisation cap; Mission Mode runs an
orchestrator with worker agents
(https://docs.factory.com/autonomy-and-safety/specification-mode, read
2026-12-21). Devin works tickets in parallel, can be watched and taken over in
its IDE, and has an API (https://docs.devin.ai, read 2026-12-21). Jules clones
the repo to a cloud VM, presents a plan for approval, shows a diff, and opens a
PR; its paid tiers run 15–60 tasks at once (https://jules.google, read
2026-12-21) — and per M2 §2 and Workflows #100, Jules is read-only from
2026-11-11 and shuts down 2026-12-31, so it is a closed experiment, not a lane.
OpenHands runs agents in hosted sandboxes, with skills, plugins and MCP, any
LLM, and an SDK (https://docs.openhands.dev, read 2026-12-21).

| # | Step | Verdict | Covered by (research) | Built / designed / nothing | What's missing |
|---|---|---|---|---|---|
| C1 | Job starts from an issue label or assignment | Covered | R15-5 (intake contract) | **Built** — `codex-ci` label intake in Codex CI; the `factory` label and Copilot assignment are also live routes | — |
| C2 | Questions first if the ask is unclear | Partly | R8-2 (requirements interview, kids' intake) | **Nothing built** in the factory path | Codex CI takes the issue text as the whole spec; the only escape is the builder writing `BLOCKED.md` |
| C3 | Spec mode: plan with how it will be checked, saved in the repo, approved before code | Partly | R15 factory diagram has a PLAN stage (`spec.md`, `tasks.md`, acceptance tests) | **Designed only** | No plan step exists in Codex CI or the factory; the issue body is the spec and nobody approves a plan before code |
| C4 | Autonomy level per job (Off/Low/Medium/High), owner can cap it | Partly | M2 §2 (Factory.ai levels verified) | **Built, partly** — per-tool permission tiers per lane were built under apccs #422 (see §6) and lane profiles exist | No per-job autonomy dial in Codex CI; the cap is per lane and per tool, not per job |
| C5 | Agent explores the repo and proposes its own workspace setup, tested before saving ("Run and Snapshot") | Missing | — | **Nothing** | Not in the research at all (checked: no hit across R1–R28, architecture or B9/M files); `factory.json` is written by people |
| C6 | Workspace recipe as code, in layers (company base, team, repo) | Partly | R15-1 (recipe as code) | **Built, partly** — `factory.json` + Dockerfile per repo *is* a recipe as code | The layering is missing: one flat recipe per repo, no shared base/team/repo layers anywhere in the research or the build |
| C7 | Windows, macOS or bigger machines | Missing | Mentioned only as brand facts in R15 (Codex Seatbelt / Windows restricted token, Copilot Windows runners, Amp Macs, pullrun Apple VM) | **Nothing** | Our factory is Linux containers on `ubuntu-latest` only; no Windows/macOS job and no larger-runner option is designed or built |
| C8 | A manager splits the job across worker agents and checks each part | Partly | R11-2 (coordinator + workers); ROUTER_SWARM §4; CAPABILITY_MAP | **Designed only** for the factory path | The apccs conductor exists and the job-fit check (#399) was appended to it, but Codex CI itself is one agent doing one job; no swarm runs factory jobs |
| C9 | Specialist agents and skills per kind of task | Partly | R1-13 (skill packs); T3 tool tests; #399 job-fit check | **Built, partly** — the before-job fit check exists (apccs #399, closed) and only sends a job to a lane that can do it (`apccs2_job_fit.job_needs()`, named in #398) | The specialists are the separate lanes themselves; there is no skill-pack library the factory loads per task kind |
| C10 | Hooks: your own checks run during the agent's work, not only at the end | Partly | R1-3 picks hook tools (a PostToolUse scan of tool outputs; a pre-compaction task pointer) — as *security* picks | **Nothing built** | No hook runs the repo's own checks while a factory job is mid-work; checks run before (fit) and after (factory), never during |
| C11 | Tools through MCP, kept narrow to the one repo | Partly | COPILOT_BACKEND; M10 (brain connectors); T1–T4 | **Designed / used by lanes, not built into the factory** | No per-repo MCP narrowing exists in the factory or Codex CI |
| C12 | Squeezing long job history (keep start and latest, summarise the middle), every step logged | Partly | R11-1, R11-4 (compaction measured); ROUTER_SWARM §5.5 | **Built, partly** — repairs resume the same session with only the digest, and the signature history file is passed back with `--history`; every run leaves a JSON verdict line | No start/latest/middle summarising of a job's own history; logging is Actions logs plus verdict lines, not one per-step record |
| C13 | Swappable sandbox and model | Partly | R15-4 (SWE-ReX deployments); B9_A1 (adapter layer); #398 (swappable lane adapters) | **Built, partly** — repair lanes are swappable commands tried in order; lane adapters were built under #398 | The sandbox itself is Docker-only in `apccs2_factory.py`; no second sandbox kind can be swapped in |
| C14 | Steer or pause mid-job and it re-plans | Missing | M15 discusses mid-job switching and **rejects it with a reason** (re-route only at job boundaries — switching mid-session loses the prompt cache) | **Nothing built** | No way to steer or pause a running factory job; the research considered the neighbouring question and decided against it, but steer/pause itself was never designed |
| C15 | Live shared logs, activity feed, diff per file | Partly | B9_C1 (panel reporting routes) | **Built, partly** — Actions run logs, the step summary, the PR diff; the panel API exposes queue/log snapshots with SSE updates (`panel/README.md`) | No single live feed joins the factory, the lanes and the panel today |
| C16 | After the PR, watch and fix failed workflows and merge conflicts | Partly | R1-4, R1-7; `apccs2_factory_lander.py` (stalled-PR landing plans, at most 2 hand-backs, frozen-file rules) | **Built, partly** — the factory watch repairs a red `main`; the lander plans hand-backs for stalled agent PRs | The watch covers `main`, not PR branches; merge-conflict repair: NOT CHECKED (the lander checks changed files, not conflicts); apccs also has a `fixit-sweep.yml` workflow — name seen in the workflow listing 2026-12-21, contents NOT CHECKED |
| C17 | Hard guards: protected branches, a time limit per job | Covered | R22 (who may act) | **Built** — frozen files and the required "Frozen files and all tests" check; step timeouts in `factory.json`, `DEFAULT_TIMEOUT` 1800s in the factory, `timeout-minutes` 60 (factory workflow) and 180 (Codex CI) | — |
| C18 | Runs headless from scripts, CI or an SDK | Covered | — | **Built** for scripts/CI — `code/apccs2_factory_cli.py` is a command-line entry point and Codex CI is itself headless | No SDK; the CLI is the interface |
| C19 | Posts the result and PR link back on the issue | Covered | R15-5 | **Built** — Codex CI comments the draft PR link plus the factory result line on the issue | — |

## 5. Group D — where the brands fall short: do we beat it?

Source: M2 critic (issue #404), read 2026-12-21. M2's brand check (2026-12-12):
no vendor publishes a repair-loop cap; test gating is almost everywhere
advisory; the hard gates that exist are environment-build gates.

| # | Brand shortfall | Do we beat it? | Evidence |
|---|---|---|---|
| D1 | No published repair cap | **Yes — built** | `apccs2_factory.py`: `DEFAULT_ROUNDS = 2` repair rounds per lane, the loop moves on when the same failure repeats, and the same signature 3 times escalates (`ESCALATE_AFTER = 3`). No brand M2 checked publishes any cap |
| D2 | Testing advised, not enforced | **Yes — built, with one hole** | Codex CI opens a PR only when the factory is green, and bots wait for the `Factory` commit status (apccs `factory/README.md`). Hole: a target repo *without* `factory.json` behaves exactly as before (Workflows #96), so enforcement covers only repos that joined the factory |
| D3 | Green CI can swallow wrong repairs | **Partly** | Research names it and prices it: paper 2612.02421 in R15-6, and M2's "copy first" #2 is a frozen gate the fixer cannot touch (ExecCritic, arXiv 2609.09133). Built: the repair prompt forbids weakening, skipping, deleting or renaming any test, and the factory re-runs the full step set. **Not built:** tests and `factory.json` are not actually read-only to the repair lane, no reproduction assertion is required, and no check verifies the repair's diff left every test untouched — so a determined wrong repair can still go green |
| D4 | Forced extra rounds can break correct work | **Partly** | Research: M2 cites arXiv 2607.24604 (forced revisions dropped correctness 0.820 → 0.673). Built: the loop stops when the failure does not change and caps rounds, so it never forces rounds past a repeated failure. **Not built:** preserving the last verified checkpoint and binding evidence to the exact code-state hash, which is the other half of that paper's fix |
| D5 | Merge-readiness is not measured | **No** | Research: MergeReady-Bench (arXiv 2612.02506) sits in M2 as "toolbox"; R28 covers measuring whether a change improved the product. Built: the factory verdict is green/red only — nothing scores or records whether a green PR was ready to merge |

## 6. Claude's first pass — checked one by one

From issue #612. "Agree" means I found the same thing firsthand on 2026-12-21.

1. **"Codex CI hands a job to Muse then Gemini when Codex is out, though both
   were off." AGREE.** The chain is written in Workflows `codex-ci.yml`
   ("Chain for every job: Codex, then Muse, then the Gemini harness", with
   `hand_to_muse` labelling the issue `muse-lane`). Both targets are off:
   apccs `plan/lane_register.json` marks lane `muse` as `off` and lane
   `gemini` as `off`, each "Removed by the Owner, 11 to 16 Dec 2026";
   Opencode- `panel/register.json` agrees (`muse` on: false, `gemini`
   on: false). A job handed down this chain today goes nowhere automatic.
2. **"The red-main watch covers only deepseek-phone-bridge and Opencode-."
   AGREE.** Workflows `scripts/factory_watch.py`: `REPOS =
   ("deepseek-phone-bridge", "Opencode-")`.
3. **"apccs runs no factory check on itself." AGREE, with a nuance.** apccs has
   a `factory.json` but no `factory.yml` in its own `.github/workflows/`
   (listing read 2026-12-21), and the watch does not include it. Nuance: Codex
   CI *does* run the factory on apccs-target jobs before opening their PRs, so
   apccs PRs are factory-checked even though apccs `main` is not watched.
4. **"The factory and Codex CI are pinned to the PR #407 commit, not main."
   AGREE, with a nuance.** Opencode- `.github/workflows/factory.yml` sets
   `FACTORY_REF: 8f797b8a1b2768839e415ecf2a18136dde7dc180` under the comment
   "Factory module pinned to apccs PR #407. Move FACTORY_REF to the merge
   commit later." Codex CI checks out apccs at `320cddcbb0e345b4852588abb6f46b05845b334d`
   under the comment "Pinned to apccs PR #407 … move to its merge commit
   later." Nuance: the two pins are **different commits**, and the template in
   apccs `factory/templates/factory.yml` itself says `FACTORY_REF: main` — so
   new repos get `main`, while the two live runners sit on two different old
   commits.
5. **"'Don't weaken tests' is a prompt line, not a lock." AGREE.** It is the
   `REPAIR_RULES` string in `apccs2_factory.py` ("Do not weaken, skip, delete
   or rename any test, and do not change factory.json or the factory image to
   make it pass"). Nothing in the factory module checks the repair's changed
   files against the test files (checked: no diff/protection logic in the
   module, 2026-12-21).
6. **"One job at a time." AGREE.** Codex CI picks one oldest eligible issue per
   run, runs every 3 hours, and the lane register records Codex concurrency 1.
7. **"No plan step." AGREE for the build; DISAGREE for the research.** No plan
   step exists in Codex CI or the factory. But R15's own factory diagram has a
   PLAN stage (`spec.md`, `tasks.md`, acceptance tests) between intake and
   provisioning — the design has it; the build dropped it.
8. **"Tool permissions (#422) never built." DISAGREE — this one is wrong.**
   apccs issue #422 was built as PR #451 and merged 2026-12-13; the closing
   comment on #422 (2026-12-17) says so, and `code/apccs2_tool_rules.py` is on
   apccs `main` today (code listing read 2026-12-21). What *is* fair: parts of
   it were left NOT CHECKED by its own builder — the phone's drift check (the
   phone config is not readable through the API) and the gemini-harness and
   muse lanes, which had no live config file.
9. **"Steps C5, C6, C10, C14 and Windows/macOS for the factory are not in the
   research at all." AGREE for C5 only; PARTLY DISAGREE for the rest.**
   C5: agree — no trace in the research. C6: the recipe-as-code half *is* the
   research (R15-1) and the build; only the layering is absent. C10: hook tools
   *are* in R1 as security picks; what is absent is C10 as a factory feature.
   C14: M15 considered mid-job switching and rejected it with a stated reason —
   considered-and-rejected is not "not in the research". Windows/macOS: R15
   names them as facts about other brands; what is absent is any design for
   *our* factory on them.

## 7. Group E — the phone: what Termux can and can't do for the factory

Sources: R15-4; B9_P1–P4; DOCKER_OFFPHONE §2; LANE_LIMITS (phone bench,
measured 4 Dec 2026); TIMING_ACTIONS §"The phone". All read 2026-12-21.

| # | Question | Verdict | Evidence | What's missing / the limit |
|---|---|---|---|---|
| E1 | Run the orchestrator, `git`, `gh` and the test suites | **Can — built** | The phone runner exists (`phone/phone_runner.py` in this repo); TIMING_ACTIONS gives the exact `JOB: test` route and the fixed test command it runs | The runner logs only each job's first line and no duration — phone timings are largely NOT CHECKED (TIMING_ACTIONS) |
| E2 | Run a small local model for sorting, tagging and paper cards overnight | **Can — partly built** | LANE_LIMITS bench: Qwen3-4B at 2.6 tokens/s generation, 15/20 sorting correct, ~300 cards a night; B9_P2 designs the plugged-in + Wi-Fi overnight gate | The night lane is a design plus a bench, not a wired factory lane |
| E3 | Run Docker / the factory sandbox | **Can't — platform** | R15-4: "Termux cannot run Docker privileged"; B9_P3: "No Docker in Termux in any practical sense" | Any agent whose safety story is a Docker sandbox loses that sandbox on the phone; the factory check therefore runs in GitHub Actions, and the phone runs only small allowlisted repos in a throwaway clone (B9_P3) |
| E4 | Move the phone's Android parts into a container | **Can't — platform** | DOCKER_OFFPHONE §2: `termux/termux-docker` has no Android runtime — no `termux-api`, no wake-lock, no Termux:Boot, no shared storage path | A container can replace the *runner*, never the *bridge*: the Folder Agent app and the signed-in web chats stay on the phone |
| E5 | Run reliably in the background | **Partly** | B9_P3 Termux reality check: battery optimisation, phantom-process limits and OEM killing can end an overnight run; wake-lock + unrestricted battery + tmux are "mitigations, not guarantees" | No guarantee exists on Android; long factory jobs belong off-phone |
| E6 | Write code with a local model at useful speed | **Can't, practically** | LANE_LIMITS: a 300-line change is ~4,000 tokens ≈ 25+ minutes of generation alone, at 4B quality; B9_P1: Qwen4-35B-A3B does not fit the phone at all | The phone is the control surface and the night sorter, not a builder |
| E7 | Act as the factory's control surface (start, watch, hand off) | **Partly** | B9_C1 (panel runs both: laptop brain + phone assistant); panel register marks the phone lanes and their backups | The panel core is built; a live phone-to-factory control loop is not wired end-to-end |

## 8. The missing pieces, in build order

1. **Re-point the two pins.** Move Opencode-'s `FACTORY_REF` and Codex CI's
   apccs ref from their two different PR #407 commits to the #407 merge commit
   on `main` (or to `main`, as the template already says). Small, but workflow
   files are Owner-merged.
2. **Watch apccs itself.** Add apccs to the factory watch's repo list and give
   apccs its own `factory.yml` from the template, so its `main` gets the same
   red-main repair route as the other two repos.
3. **Fix the dead backup chain.** Codex CI hands jobs to Muse, then Gemini —
   both marked `off`. Either switch a lane back on, or re-point the chain at
   lanes that are on (the free OpenCode Zen lane already exists as a Codex CI
   backup for public repos, Workflows #100).
4. **Lock the gate the fixer cannot touch** (closes D3 properly): make tests
   and `factory.json` read-only during repair, and have the factory reject any
   repair whose changed files touch a test or the gate. Pattern: ExecCritic
   via M2 "copy first" #2.
5. **Put the plan step back** (C3): from the issue, write `spec.md` /
   `tasks.md` with acceptance checks into the job branch and check the plan
   before code starts — R15 already designed this stage.
6. **Run more than one job at a time** (B8, A4): per-job containers in
   parallel, with the lane register's concurrency evidence updated as limits
   are measured. This is also the first real step toward the scale design.
7. **Measure merge-readiness** (D5) and **keep the last verified checkpoint**
   (D4): one merge-ready line on each PR (MergeReady-Bench pattern, M2), and
   evidence bound to the code-state hash.
8. **Mid-work hooks** (C10): run the repo's own quick checks while a job is
   running, not only before and after.
9. **Setup proposals and layered recipes** (C5, C6): an agent-proposed
   `factory.json`, tested before saving; then a shared base recipe under the
   per-repo one.
10. **Windows / macOS / bigger runners** (C7): only when a real job needs
    them — nothing needs them today.

## 9. What you couldn't open

- **Google Drive — requirements register and product map: located, contents
  NOT CHECKED.** A Drive search on 2026-12-21 found
  `04_REQUIREMENTS_AND_REALITY_REGISTER_2026-11-19` (spreadsheet, plus a
  superseded v1) and product-map files (`PRODUCT_MAP_DETAIL_2026-11-20`,
  `PRODUCT_MAP_SUPPLEMENT_2026-11-20` and Muse's checks of them in Builder
  Reports). Their contents were not opened in this run, so no verdict above
  rests on them; the A-group wording was checked against apccs
  `factory/README.md` instead, which quotes the Owner directly.
- **Google Drive — builder folders (C-files, research, audit): NOT OPENED.**
  Folder names were visible in Drive search results on 2026-12-21, but no
  folder contents were read; nothing above depends on them.
- **apccs `fixit-sweep.yml`**: name seen in the `.github/workflows/` listing on
  2026-12-21; contents NOT CHECKED (noted at C16).
- **Cursor and Kiro pages** (cursor.com, kiro.dev — approved sites): not
  opened in this run. They are not needed for any verdict: the C-group steps
  come from Devin, Copilot, Jules, Factory.ai and OpenHands, and M2 already
  checked Cursor and Kiro firsthand on 2026-12-12.
- **arXiv**: no new arXiv page was opened; every paper cited above was checked
  firsthand by R15 or M2 on 2026-12-11/12, and this run adds no new paper.

## 10. Sources (link + date, RULEBOOK rule 34)

Vendor pages opened firsthand on 2026-12-21:

- Codex Cloud — https://learn.chatgpt.com/docs/cloud
- Codex cloud environments (legacy page, full environment mechanics) —
  https://learn.chatgpt.com/docs/environments/cloud-environment
- Copilot cloud agent tutorial —
  https://docs.github.com/en/copilot/tutorials/cloud-agent/improve-a-project
- Factory.ai interaction modes (Spec Mode, Autonomy Levels, Mission Mode) —
  https://docs.factory.com/autonomy-and-safety/specification-mode
- Devin introduction — https://docs.devin.ai
- Jules home page (VM, plan, diff, PR, task limits) — https://jules.google
- OpenHands introduction — https://docs.openhands.dev

Repo sources read firsthand on 2026-12-21 through the GitHub connector:
someonee12345678-hue/Opencode- (https://github.com/someonee12345678-hue/Opencode-),
someonee12345678-hue/apccs (https://github.com/someonee12345678-hue/apccs),
someonee12345678-hue/Workflows
(https://github.com/someonee12345678-hue/Workflows) — full file list in the
issue #612 reply. Key files: Opencode- `research/solutions/SOLUTIONS_R15_2026-12.md`,
`research/muse/M2_R15_CRITIC_2026-12.md`, `research/architecture/` (6 files),
`panel/README.md`, `panel/register.json`, `factory.json`, `factory/Dockerfile`,
`.github/workflows/factory.yml`, issues #411 and #327; apccs
`factory/README.md`, `factory/templates/`, `factory.json`,
`plan/lane_register.json`, `plan/RULEBOOK.md`, `code/apccs2_factory.py`,
`code/apccs2_factory_lander.py`, `code/apccs2_failure_loop.py`,
`code/apccs2_failure_modes.py`, `code/apccs2_fixit_diagnosis.py`,
`code/apccs2_fixit_repair.py`, `code/apccs2_health_watch.py`, issues #407,
#398, #399, #420, #422; Workflows `.github/workflows/codex-ci.yml`,
`.github/workflows/factory-watch.yml`, `scripts/factory_watch.py`,
`scripts/lane_budget.py`, issues #96, #100, #101, #103.
