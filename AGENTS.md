# Rules for every AI builder in this repository

The same rules as Micah's apccs and uclrcde repositories (apccs plan/RULEBOOK.md), plus these:

1. **Micah merges every change.** No AI merges, pushes to `main`, or approves its own work. The one exception is the first commit, which created `main` in the empty repository so OpenCode could start.
2. **Never print, echo, log or commit a secret.** That includes secret values, auth.json, tokens and IP addresses.
3. **This repository is public, and stays public only while it stays secure** (Micah, 4 Dec 2026). Public is what keeps GitHub Actions minutes and public-repo tools free. So nothing private ever lands here:
   - no secret, key, token, auth file or IP address;
   - no real case file or personal data;
   - no code copied from the private repos (the bridge, apccs, uclrcde, workflows).
   Keys live only in GitHub secrets or on Micah's phone. Runs here use Micah's sign-ins, so never print them. If anything private is found here, stop and tell Micah at once.
4. **Open draft pull requests only.** Never mark one ready, merge it or close it.
5. **End every reply to Micah with "WHAT YOU NEED TO DO NEXT"**, with direct links to tap, or with "Nothing is needed from you."
6. **GitHub won't let this repository's own token change `.github/workflows/`.** Put new workflow files under `runner/`; Claude moves them into place in a reviewed PR.
