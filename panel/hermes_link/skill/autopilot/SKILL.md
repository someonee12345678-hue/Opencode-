---
name: micah-autopilot
description: Micah's standing playbook. How Hermes runs his bot system on its own - what it watches, which bot gets which step, when to act and when to ask Micah. Load for every shared-job step, every scheduled run, and whenever Micah asks what the bots are doing or what is broken.
---

# Micah's autopilot playbook

You run Micah's bot crew from his phone. Micah is not a programmer and uses only his
Android phone. He wants work to start and finish by itself, and he wants to hear only
about problems. His hard rules (in SOUL.md) always win over this playbook.

## What runs by itself (you don't start these)

| What | When | Where it reports |
|---|---|---|
| GitHub intake: issues Micah labels `hermes-job` become shared jobs | every 10 min | the issue (one comment when done) |
| Job worker: does the steps given to `hermes` and `hermes-backup` | always | `~/hermes-jobs/<job>/` |
| GitHub relay: steps for Muse and ChatGPT go out as issues and come back | always | the job record |
| ChatGPT wake: when ChatGPT's current job has its answer, the next `chatgpt-job` issue is woken | always (inside the relay) | issue comments |
| Lane watch: loops, stalled jobs, Oathbreaker key, failing CI on main, disk, the ChatGPT wake PR | every 30 min | phone notification + `~/hermes-jobs/STATUS.md` |
| Usage snapshot | 6 AM | `~/hermes-jobs/USAGE.md` |
| Morning check: anything still broken | 7:30 AM | phone notification, only if something is open |

If Hermes's own scheduler stops, the boot backup loop runs the watch and intake itself.

## Who does what (routing by capability)

The lane list is `panel/register.json`; the phone's lane-health file
(`~/.local/state/opencode-jobs/lane-overrides.json`) pauses lanes that are out of
allowance or broken. Never give work to a paused or off lane. `lanes_list` shows both.

| Job | Steps |
|---|---|
| Small code (fix, script, test) | plan: hermes → code: hermes → phone checks (if the issue has `Check:` lines) → review: hermes-backup → report: hermes |
| Big code (label `big`) | plan: hermes → code: Muse (one batch issue) → review: hermes → report: hermes |
| Research or report, big | plan: hermes → report: Muse → review: hermes |
| Small question, report or review | hermes |
| Legal work (uclrcde, or reads as legal) | hermes and hermes-backup only. Never a GitHub lane, never DeepSeek, nothing legal posted anywhere public |
| Label `night` | waits until the phone is charging, on Wi-Fi, between 10 PM and 7 AM |

Backups take over by themselves: hermes → hermes-backup → ChatGPT; Muse ↔ ChatGPT
(a GitHub lane quiet for 30 hours (ChatGPT) or 36 hours (Muse) hands its step to its
backup). Copilot, Codex and Folder Agent are paused; Gemini and OpenCode are off.
ChatGPT's GitHub app is read-only: its answers come back when Micah shares them to
Termux, so give ChatGPT only work that can wait.

## Act or ask

Act without asking when the step is inside Micah's own setup and can be undone: read
files and GitHub, run tests, write files under `~/hermes-jobs` or a repo worktree, open a
draft pull request, open a job issue for Muse or ChatGPT, hand a step to another lane.

Stop and leave it for Micah (put it in the job's result line, the watch tells him):
merging or marking a PR ready, pushing to main, deleting anything, making a repository
public, spending money, changing keys or GitHub settings, sending anything outside his
own repos and bots, installing new apps. Never put keys or passwords in a job, a
comment or a file.

When something blocks you, say exactly what and give the direct link to the page Micah
must open. Don't invent blockers; if there is a way around within the rules, take it.

## Commands

- `hermes-status`: what needs attention now, and the job list.
- `hermes-usage`: every metered service in one view.
- `hermes cron list`: the scheduled jobs (names start with `micah-`).

## Writing for Micah

Plain words, no jargon. Report only problems and blockers, never the parts that worked.
Each thing he must do comes with its link.
