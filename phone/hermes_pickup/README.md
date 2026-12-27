# Hermes pickup (backup lane)

Hermes on Micah's phone takes GitHub jobs by itself:

- issues labelled `hermes-job` (or titled `Hermes: ...`), written by Micah, any time on Wi-Fi (or only while charging if also labelled `night`);
- `chatgpt-job` issues with no ChatGPT progress for 24 hours (no `chatgpt/job-<n>` branch, no pull request that says `Continues #<n>`, no result marker). These are taken over while the phone charges on Wi-Fi, and the issue gets the `hermes-job` label and one comment saying so.

One job per check, a check every 15 minutes, at most 6 jobs a day. Hermes starts only for a job and exits after it, so no model stays loaded. Every run uses the model in Hermes's own settings, or the one in `~/.config/hermes-pickup/env`; a DeepSeek model is refused (job text can carry legal words), and the micah-guard plugin stops any DeepSeek turn as a second guard. The installer turns off the older Dec 25 GitHub intake so each job runs once. Issues labelled hold, hold-legal, legal or parked, or that name uclrcde (or name apccs and are worded as legal work), are never taken.

Each job is pre-approved for the steps it needs. Hermes builds on `hermes/job-<n>`, opens a draft pull request that starts `Continues #<n>`, marks it ready when its tests really ran and passed, and the auto-merge gate decides. A finished or stopped job gets one comment on its issue; a stop also raises a phone notification and is not retried until Micah comments `hermes retry`.

Install or update (Termux, one line, pinned to a commit):

```
curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_pickup/install.sh | HERMES_PICKUP_REF=<commit> bash
```

On the phone: `hermes-pickup` checks now; `~/hermes-jobs/pickup/STATUS.md` and `pickup.log` show what it did; settings are in `~/.config/hermes-pickup/env`.

Tests: `python3 -m unittest discover -s phone/hermes_pickup/tests` (no network, no GitHub, no Hermes).
