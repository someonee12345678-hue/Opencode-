---
name: shared-jobs
description: Work back and forth with Micah's other bots (ChatGPT, Muse, Codex, the backup brain, the factory) through the panel's shared job record. Use when a job needs more than one bot, when Micah asks what the bots are doing, or when another bot should take a step.
---

# Shared jobs

Micah's bots share one job record. You reach it with the `panel_jobs` tools:
`jobs_list`, `jobs_get`, `jobs_create`, `jobs_claim`, `jobs_checkpoint`,
`jobs_result`, `jobs_help` and `lanes_list`.

- **See what's happening:** `jobs_list` shows every job, its current step and which bot has it.
- **Start a job for several bots:** `jobs_create` with steps like
  `[{"name":"plan","lane":"hermes"},{"name":"code","lane":"chatgpt"},{"name":"review","lane":"hermes"}]`.
  Check `lanes_list` first: only lanes that are on, and good at the job's kind, are accepted.
  Add a `phone-checks` step on lane `factory` with `checks` when there is something to test.
- **Hand a step on:** while you hold a step, `jobs_checkpoint` with `release: true`, a short
  `brief` for the next bot, and `next_lane`.
- **Finish a step:** `jobs_result` with `passed` and a one-line `reason`. The next step's bot picks it up.
- **Stuck:** `jobs_help` asks another bot for a review or a second attempt without giving up the step.

Rules: jobs are shared, so never put keys, passwords, personal data or real case files in
one. Legal work never goes to a DeepSeek lane, and steps that read as legal stay on the phone
instead of going to public GitHub. ChatGPT and Muse steps go out as GitHub issues that read
as Micah's own request. Big jobs go out as one batch Micah approves once. Merges are Micah's.
