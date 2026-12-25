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
| PR rescue: a bot's pull request (muse/, chatgpt/, hermes/ branches) red for 30 min gets a fix job: Hermes fixes, then a push step adds the commits to the same branch (no force push, no control files, no keys). After 2 rescues Micah is told | every 10 min |
| Circuit breaker: a lane that fails 3 times in a row is paused for 2 hours (then 4, up to 24), its waiting steps move to its backup, and it is tried again by itself | always |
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

## Working memory: load only what the task needs, drop it when the task is done

Keep the live chat small. What you need later lives in files you can read back.

1. **Job card first.** Any task with more than one part gets a card at
   `~/hermes-jobs/cards/<short-name>.md` before you start:
   ```
   # <task in Micah's words>
   Next: 3
   - [x] 1 <one line on what came of it>
   - [x] 2 <one line>
   - [ ] 3 <what to do>
   ...
   ```
   When a part is done, tick it and keep ONE line on what came of it. Put long output in
   `~/hermes-jobs/cards/<short-name>/<n>.md`, never in the card or the chat.
2. **One part at a time, then let it go.** Once a part is ticked, don't carry its details:
   if a later part needs them, read that one file back. For big lists (like jobs 1 to 10),
   hand each part to a fresh session with `delegate_task` or a shared job, giving it only
   the card line and the files it needs.
3. **Load on demand.** Skills load by name when needed; MCP tools load through tool search;
   past chats are reached with `session_search` or by searching `~/hermes-archive`, never
   pasted in whole.
4. **Budget.** Hermes compresses a chat at 64k tokens and trims old tool output at 32k. If
   you're told the chat is over budget, save the card and tell Micah to start a new chat
   with /new. The card carries the work over.
5. **Finished card.** When every part is ticked, move the card to
   `~/hermes-jobs/cards/done/` with only the title, the ticks and the one-line results.

## Helpers stay small, and tests decide (B21 savings, issue #715)

- **Helper answers are short.** When you hand a question to a helper model (a
  subagent), its answer is capped at 1,500 tokens (`delegation.max_tokens`): a
  helper returns the finding, not an essay. Ask for the short form in the prompt.
- **Fan out only for read-only work.** Splitting a job across several helpers at
  once is for reading, searching and checking — work that changes nothing. Work
  that writes, edits or sends runs one step at a time, so two helpers never
  change the same thing.
- **Tests decide, never confidence.** A step is done when its check passes. A
  model saying "I'm sure" never moves work to a stronger lane and never marks a
  step done; a failing check is the only thing that escalates a step, and the
  only thing that closes one is a passing check.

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
