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

The store's own rules still hold: only public jobs are shared, leases fence every
write, lanes that are off can't be given work, and DeepSeek lanes never get legal work
(every job made through the MCP tools is marked legal).

## Install on the phone (one paste, in Termux)

```
cd ~ && { [ -d ~/repos/Opencode-/.git ] || git clone -q https://github.com/someonee12345678-hue/Opencode-.git ~/repos/Opencode-; } && git -C ~/repos/Opencode- fetch -q origin claude/hermes-two-way-link && { git -C ~/repos/Opencode- worktree remove --force ~/repos/opencode-hermes-link 2>/dev/null; git -C ~/repos/Opencode- worktree add -q --detach ~/repos/opencode-hermes-link FETCH_HEAD; } && bash ~/repos/opencode-hermes-link/phone/install_hermes_link.sh
```

After this branch is merged, use `main` in place of `claude/hermes-two-way-link`.
The installer adds the job tools and the A2A door (127.0.0.1:9900, password kept in
`~/.hermes/.env`) to Hermes, copies the rules, installs a Termux:Boot script that keeps the
worker and relay running, and runs the check.
