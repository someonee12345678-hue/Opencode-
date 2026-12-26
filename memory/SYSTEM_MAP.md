# System map

One page: what exists, where it lives, how work moves. Gathered 26 Dec 2026 from
BUILDER_HANDOFF_2026-12-26.md, the repo AGENTS.md files and apccs plan/RULEBOOK.md.
Public repo: nothing personal, no keys, no IP addresses.

## Repos

| Repo | Visibility | What it is |
|---|---|---|
| Opencode- | public | Builder control panel, router, software factory, phone scripts, runners, research, and this memory pack (`memory/`) |
| uclrcde | public | Legal research engine (phone-first Canadian legal research for self-represented people in BC) |
| apccs | public | Older control-panel repo; holds `plan/RULEBOOK.md` and the question ledger for both projects |
| deepseek-phone-bridge | private | Phone bridge + Folder Agent Android app (DeepSeek/Qwen/Claude WebViews) |
| Workflows | public | Private-runner workflows, lane budget |

## The three products, in order

1. Builder control panel + software factory (Opencode-): a job is planned, a failing
   test is written first, each step goes to the bot best able to do it, work is checked
   in a sandbox, a reviewer from a different company reads every diff, a draft PR opens.
   Failures go to a troubleshooter, then a backup bot. Micah hears only when every route
   is closed.
2. Legal research engine, uclrcde. Top priority whenever legal jobs are waiting
   (17 Dec 2026). Encrypted storage on the phone, quality gate fails closed, MCP server
   as a connector, backup only to his own devices, case files never leave the phone.
3. Parked, do not build: offline Qwen4 laptop brain and the kids' coding interface
   (19 Dec and 12 Dec 2026).

## How a job moves

1. Intake: GitHub issue with a lane label (`chatgpt-job`, `hermes-job`, ...), webhook
   (port 8085), folder drop, or schedule. The issue body above the first `---` line is
   the job; it needs `Files:` and `Acceptance test:` lines.
2. Restate once ("Is this what you mean?"), then one approval covers the whole job up
   to the draft PR.
3. The router (`panel/router.py` + `panel/register.json`) picks per step. Hard rules
   first: legal → never DeepSeek; Qwen only public non-legal; critic ≠ author's
   company; unknown capability cell = not eligible.
4. ChatGPT is woken by standing draft PR #701 ("ChatGPT wake: do not merge" — never
   merge) and opens a draft PR from `chatgpt/job-<n>`.
5. The auto-merge gate (`runner/auto_merge_gate.py`) merges only when: branch prefix in
   `.github/approved-bots.txt`, same repo not a fork, required `Tests` check really ran
   and passed on the newest commit, branch not behind main, no control file changed,
   not draft, no `hold`, not the wake PR, no STOP issue or file.
6. Stalls reach Micah at once; every lane has a backup.

## Control files (only Micah merges)

`.github/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`,
`bot-access*`, and any file whose name contains `secret`, `token` or `auth`.

## The brain on the phone (Hermes)

Hermes Agent runs in Termux. Its rules and preferences (`SOUL.md`, `USER.md`) are
generated nightly from this memory pack plus the personal half on the phone; the pack
wins when they disagree. Hand edits go into the pack, never into the generated files.

## Folder Agent (the phone app)

Android app (`local.deepseek.agent`, private bridge repo) that hands work to chat sites
through a shared folder. Chat sites in WebViews; local door on port 8766; MCP layer
(`mcp_server.py`, six tools); reads code edits from replies and opens draft PRs.
Rules enforced for every caller: DeepSeek hold, DeepSeek legal check, per-site pacing,
site-warning stop, Qwen paste mode, bot access.

## MCP gateway (#750, planned)

ChatGPT builds a gateway in Opencode- (`phone/mcp_gateway/`) so ChatGPT and Claude can
call the Folder Agent's tools as a connector. It calls the door only as an HTTP client;
`chat_handoff` goes through the bridge folder lane; it never calls `/send`, `/open` or
`/hide` directly and never proxies the private research engine's MCP server.
