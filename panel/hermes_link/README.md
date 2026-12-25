# Hermes link: Hermes and the other bots, working back and forth

Hermes Agent on Micah's phone and the panel's other lanes share one job record
(`panel.jobs.JobStore`, SQLite at `~/.local/state/opencode-jobs/jobs.sqlite3`,
also used by the panel when started with `phone/install_panel.sh`).

| Part | What it does |
|---|---|
| `mcp_server.py` | MCP server (stdio) with the job tools `jobs_list`, `jobs_get`, `jobs_create`, `jobs_claim`, `jobs_checkpoint`, `jobs_result`, `jobs_help`, `lanes_list`. Hermes uses it; Cline, OpenHands or any MCP client can use it too. |
| `worker.py` | Takes steps assigned to the `hermes` and `hermes-backup` lanes, runs them, and writes the result back. A failed step goes to the lane's backup once, then the job stalls and Micah gets a phone notification. Also runs `phone-checks` steps on the `factory` lane: the job's own test programs (allow-listed, no shell) plus a scan for keys. |
| `github_relay.py` | Sends steps assigned to `chatgpt` (label `chatgpt-job`) or `muse` (label `for-muse`) out as one GitHub issue each, written as Micah's own request, and brings the result back when Micah's account comments `job-result: <job>/<step> PASS` or the issue closes. Steps that read as legal never go to this public repository. |
| `rules_sync.py` | Copies `rules/HARD_RULES.md`, the one copy of Micah's rules, into Hermes's `SOUL.md`. Cline (`.clinerules/`), OpenHands (`.openhands/microagents/repo.md`) and Codex (`AGENTS.md`) read the same file. |
| `check.py` | Proves it on the phone: one job goes Hermes → backup brain → factory checks → Hermes. |
| `autoroute.py` | The routing playbook in code: picks each step's lane by job kind, size, legal or not, and lane health. |
| `intake.py` | GitHub intake: issues Micah opens with a title starting `Hermes:` (or labelled `hermes-job`) become routed jobs; one comment back when done. `[big]` and `[night]` in the title steer it. |
| `watch.py` | Lane watch every 30 minutes: restarts stopped loops, pauses a lane whose key fails, reports only problems (phone notification + `~/hermes-jobs/STATUS.md`). |
| `usage_view.py` | `hermes-usage`: every metered service in one view (`~/hermes-jobs/USAGE.md`). |
| `skill/autopilot/SKILL.md` | Hermes's standing playbook (`micah-autopilot`), preloaded for every job step. |

The store's own rules still hold: only public jobs are shared, leases fence every
write, lanes that are off can't be given work, and DeepSeek lanes never get legal work
(every job made through the MCP tools is marked legal).

## Install on the phone (one line, in Termux)

Link and autopilot together:

```
curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/claude/hermes-two-way-link/phone/hermes_autopilot_setup.sh | bash
```

The same line updates both later. The older link-only paste:

```
cd ~ && { [ -d ~/repos/Opencode-/.git ] || git clone -q https://github.com/someonee12345678-hue/Opencode-.git ~/repos/Opencode-; } && git -C ~/repos/Opencode- fetch -q origin claude/hermes-two-way-link && { git -C ~/repos/Opencode- worktree remove --force ~/repos/opencode-hermes-link 2>/dev/null; git -C ~/repos/Opencode- worktree add -q --detach ~/repos/opencode-hermes-link FETCH_HEAD; } && bash ~/repos/opencode-hermes-link/phone/install_hermes_link.sh
```

After this branch is merged, use `main` in place of `claude/hermes-two-way-link`.
The installer adds the job tools and the A2A door (127.0.0.1:9900, password kept in
`~/.hermes/.env`) to Hermes, copies the rules, installs a Termux:Boot script that keeps the
worker and relay running, and runs the check.

## Autopilot

`phone/install_hermes_autopilot.sh` adds the playbook skill, a short SOUL.md section, the
lane-health file (`~/.local/state/opencode-jobs/lane-overrides.json`, which can only pause
lanes), four scheduled jobs in Hermes (`micah-watch` every 30 min, `micah-intake` every
10 min, `micah-usage` 6 AM, `micah-morning` 7:30 AM; script-only, no model tokens), the
`hermes-status` and `hermes-usage` commands, and a Termux:Boot loop that runs the watch and
intake itself whenever Hermes's scheduler hasn't run for 75 minutes.

The relay now also moves a GitHub step to the lane's backup when ChatGPT (30 h) or Muse
(36 h) stays quiet, and wakes ChatGPT for the next `chatgpt-job` issue as soon as the one
it is on has its answer.
