# Rules for every AI builder in this repository

The same rules as Micah's apccs and uclrcde repositories (apccs plan/RULEBOOK.md), plus these:

1. **Merging (Micah, 25 Dec 2026: "I don't want that rule").** No AI merges by hand, pushes to `main`, force-pushes, deletes `main` or approves its own work. The auto-merge gate (`.github/workflows/auto-merge-gate.yml`, rules in `runner/auto_merge_gate.py`, both read from `main`) merges a pull request only when all of these hold:
   - its branch starts with an approved bot prefix listed in `.github/approved-bots.txt`, and it comes from this repository, not a fork;
   - the required `Tests` check ran on GitHub Actions for the newest commit and passed, and every other check and status finished without failure;
   - the branch is not behind `main`;
   - it changes no control file (`.github/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, or any file whose name contains `secret`, `token` or `auth`). Control files always wait for Micah's merge, so the gate can never change its own rules;
   - it isn't a draft, has no `hold` label, isn't the standing ChatGPT wake PR, and no STOP issue or STOP file is open.
   `main` keeps its protection (required checks; no deletion or force-push).
2. **Never print, echo, log or commit a secret.** That includes secret values, auth.json, tokens and IP addresses.
3. **This repository is public, and stays public only while it stays secure** (Micah, 4 Dec 2026). Public is what keeps GitHub Actions minutes and public-repo tools free. So nothing private ever lands here:
   - no secret, key, token, auth file or IP address;
   - no real case file or personal data;
   - no code copied from the private repos (the bridge, apccs, uclrcde, workflows).
   Keys live only in GitHub secrets or on Micah's phone. Runs here use Micah's sign-ins, so never print them. If anything private is found here, stop and tell Micah at once.
4. **Open pull requests as drafts while work is in progress, and mark your own pull request ready when its work is done and its tests pass.** Never merge one by hand or close it; the auto-merge gate in rule 1 decides.
5. **End every reply to Micah with "WHAT YOU NEED TO DO NEXT"**, with direct links to tap, or with "Nothing is needed from you."
6. **GitHub won't let this repository's own token change `.github/workflows/`.** Put new workflow files under `runner/`; Claude moves them into place in a reviewed PR.

7. Owner-only models and adapters in models.json are never added to OmniRoute, Conductor, builder or kid-profile routes, never shown in the kid profile, and only the Owner turns them on by hand.

8. Legal content never goes to a DeepSeek-served model (DeepSeek web, DeepSeek API, OpenCode Zen DeepSeek), real or made-up.

9. Gemini API (free tier) is never used for the kid profile, and never receives case files, personal or confidential data.
