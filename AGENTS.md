# Rules for every AI builder in this repository

The same rules as Micah's apccs and uclrcde repositories (apccs plan/RULEBOOK.md), plus these:

1. **Micah merges every change, except the auto-merge path.** No AI pushes to `main` or approves its own work. Two things merge without Micah: the first commit that created `main`; and, on `Opencode-` only, a pull request from an `opencode/issue*` branch that does not say `Generated with [Claude Code]`, touches no control file (`.github/workflows/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, `JOB: shell` code, or any file whose name contains `secret`, `token` or `auth`), passes CI, and has an independent second-bot `REVIEW VERDICT: PASS` from a different model/provider lane. At most 8 such merges a day; one fix round after a FAIL, then it comes to Micah. Card-only and `harvest/` pull requests keep their existing paths. Every control file still needs Micah.
2. **Never print, echo, log or commit a secret.** That includes secret values, auth.json, tokens and IP addresses.
3. **This repository is public, and stays public only while it stays secure** (Micah, 4 Dec 2026). Public is what keeps GitHub Actions minutes and public-repo tools free. So nothing private ever lands here:
   - no secret, key, token, auth file or IP address;
   - no real case file or personal data;
   - no code copied from the private repos (the bridge, apccs, uclrcde, workflows).
   Keys live only in GitHub secrets or on Micah's phone. Runs here use Micah's sign-ins, so never print them. If anything private is found here, stop and tell Micah at once.
4. **Open draft pull requests only.** Never mark one ready, merge it or close it.
5. **End every reply to Micah with "WHAT YOU NEED TO DO NEXT"**, with direct links to tap, or with "Nothing is needed from you."
6. **GitHub won't let this repository's own token change `.github/workflows/`.** Put new workflow files under `runner/`; Claude moves them into place in a reviewed PR.

7. Owner-only models and adapters in models.json are never added to OmniRoute, Conductor, builder or kid-profile routes, never shown in the kid profile, and only the Owner turns them on by hand.

8. Legal content never goes to a DeepSeek-served model (DeepSeek web, DeepSeek API, OpenCode Zen DeepSeek), real or made-up.

9. Gemini API (free tier) is never used for the kid profile, and never receives case files, personal or confidential data.

10. **Micah's hard rules for every bot are in `rules/HARD_RULES.md`.** Follow them too. That file is the one copy; Hermes's settings are built from it.
