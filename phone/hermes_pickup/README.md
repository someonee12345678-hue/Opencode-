# Hermes pickup (off)

**Off since 27 Dec 2026.** Micah: "I do not want it to be taking jobs." Hermes is a client
for APIs on his phone, not a job lane, and no job lane runs on the Oathbreaker account
("Yes, no Oathbreaker"). The `hermes`, `hermes-backup` and `glm-5.3` lanes are off in
`panel/register.json`, the `hermes-job` label route is gone, and open jobs went back to
`chatgpt-job`.

To turn the pickup off on a phone that has it (Termux, one line, pinned to a commit):

```
curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_pickup/off.sh | bash
```

It cancels the Android 15-minute job, removes the restart script, makes Hermes's scheduled
`micah-intake.sh` and `micah-pickup.sh` do nothing, turns the `hermes-pickup` command into
a notice, and stops a pickup run in progress. It leaves Hermes, its settings, its gateway,
its other jobs and the saved old intake (`micah-intake.sh.off`) as they are.

`install.sh` now refuses to install, and `pickup.py` takes no job (only `--check-model`
still runs). The code is kept for its tests and history:
`python3 -m unittest discover -s phone/hermes_pickup/tests`.
