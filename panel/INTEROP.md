# Interoperability

## ChatGPT wake

Stage 1 is built (factory `chatgpt_wake.py` publisher, `chatgpt_dispatch.py`,
and the dispatch-only workflow in `runner/wake-chatgpt.yml` — no schedule;
it runs on manual `workflow_dispatch` with an `issue` input, or when the
factory dispatches it). The wake stays **off** until the owner sets
`chatgpt_wake.enabled` and `chatgpt_wake.publisher_pacing_verified` in the
factory config; result intake stays off behind
`chatgpt_wake.accept_results: false` — a result comment is recorded by id
only and never applied (stage 2, the isolated patch-and-proof path, is not
built).

A ChatGPT task watches commit updates on the standing draft pull request
`ChatGPT wake: do not merge`, from `chatgpt/wake` into `main`. The draft must
never be merged. The publisher creates the branch and the standing draft PR
if missing. The auto-merge gate also holds pull requests matching the wake
branch, title, or `chatgpt-wake` label if one is accidentally marked ready.

**Eligibility:** an issue in this repo opened by the owner whose current
`chatgpt-job` label was applied by the owner, never one labelled `legal`,
and never text naming the case-law engine repos. Only the fields the factory
builds are published — nothing from comments.

**`.wake/job.json` schema** (written on branch `chatgpt/wake` through the
contents API, passing the file's current `sha`; a stale `sha` is rejected,
the publisher re-reads, re-counts and retries once):

| Field | Meaning |
|---|---|
| `issue_number` | The job issue's number. |
| `title` | The issue title. |
| `body` | Issue body up to the first `---` line. |
| `files` | File list parsed from a `Files:` / `File:` line in the body. |
| `reply_format` | The factory's fixed reply instructions, ending with the result marker format below. |
| `deadline` | ISO-8601 deadline parsed from a `Deadline:` line, or `null`. |
| `source_sha256` | SHA-256 of the full issue body at wake time, so a later edit cannot ride on the old approval. |
| `wake_id` | Unique id for this wake. |

**Results:** one comment on the job issue by the owner account, ending with
`<!-- chatgpt-result:<issue number>:<16 hex> -->`. A code result is a fenced
diff the factory would apply in its own workspace — not applied while
`accept_results` is false.

**Pacing:** at most 25 wakes per rolling hour and 600 per rolling day,
counted from the commits on `chatgpt/wake`, shared by the server workflow
and the phone trigger. Over the limit means wait for the next slot, not
fail. A step with no result by its deadline falls back to the backup lane
(the ChatGPT lane's registered backup) through the panel router.
