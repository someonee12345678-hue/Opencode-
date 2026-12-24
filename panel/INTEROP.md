# Interoperability

## ChatGPT wake

The proposed task would watch commit updates on the standing draft pull request
`ChatGPT wake: do not merge`, from `chatgpt/wake` into `main`. The draft must
never be merged. An owner would copy the result into one comment on the job
issue, ending with `<!-- chatgpt-result:<issue number>:<16 hex> -->`.
The auto-merge gate also holds pull requests matching the wake branch, title,
or `chatgpt-wake` label if one is accidentally marked ready.

The intended pacing limit is 25 wakes per rolling hour and 600 per rolling day,
shared by the workflow and phone trigger.

**Not active:** Only issue-selection, pacing-calculation and result-marker
policy helpers are implemented. Selection requires the owner to have applied
the current `chatgpt-job` label; it does not verify later edits. The helpers do
not dispatch or publish a wake and do not apply results. The workflow, payload
schema, shared atomic pacing, deadline fallback, and isolated patch-and-proof
path still need implementation. Do not enable result application until the
isolated proof path is complete.
