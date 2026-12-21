# Factory Rules - every bot reads this before working

## The one gate

1. Every job - from GitHub, a bot, Termux, a folder, or a webhook - enters ONE
   queue. Position and ETA are returned on entry. No side doors.
2. Routing is pinned: unknown targets are refused, never guessed. Qwen is
   qwen4 forever. DeepSeek never receives legal text.
3. One job per bot at a time. A busy bot waits its turn. A bot lane may not
   double-book itself.
4. Handoffs speak with the owner's voice. No bot may claim authorship.

## The loop

5. Plan before code: every job gets a written plan first.
6. Build-test-fix runs inside the sandbox, up to `pipeline.max_retries`,
   consulting failure fingerprints before each retry. A fix that already
   failed is never retried blind.
7. Proof before publish: tests and lint must be green in the sandbox.
8. `pipeline.max_seconds` and `pipeline.max_retries` are hard caps. Exceeding
   either terminates the job cleanly; the pipeline never hangs.

## The publish rule

9. No bot may publish unless: the result is packaged, proof is green, a
   rollback plan exists, and every artifact path is safe and non-empty.
   Everything else raises `PublishRefused` and is ledgered.
10. Policy gates decide the rest: auto-approve or escalate. Auto-rollback is
    armed post-merge.
11. Cross-company review is requested for every job. It blocks only
    policy-flagged high-risk changes; the review record is always kept.

## The self-maintenance rule

12. After every job, ledger, fingerprints, and retry policy are updated from
    outcomes. A recurring self-audit applies improvements through the same gate.
    The factory repairs itself the way it repairs code.

## Best-of-N

13. `generate_best_of_n`: N candidate solutions are generated and checked.
    The first green candidate wins. N is configurable per job, defaults to 1,
    and is capped at 4.

## GitHub integration

14. Issues are the only GitHub intake; PRs are the only GitHub output. The
    bridge pulls labeled issues. The publisher opens draft PRs with proof
    attached. A draft PR is created only when proof is green.

## Verification

15. Every bot must pass these checks before claiming done:

```bash
pytest
python -m factory.demo
```

Both must pass with zero credentials. The publish rule is never bypassed.

## How to send a job

Webhook:

```text
POST 127.0.0.1:8085/webhook
X-Factory-Signature: <secret>
X-Event-Id: <unique-id>
```

Body:

```json
{"text":"<the job>"}
```

You get a ticket containing `id`, `position`, and `eta_seconds`. Do not resend
the same `X-Event-Id` (HTTP 409). Do not reuse another bot's ID.

Folder:

Write one JSON file to `~/factory/data/inbox/`:

```json
{"id":"<unique>","text":"<the job>","target":"generic"}
```

Partial writes are debounced, duplicates are deduplicated, and malformed files
are quarantined. Never write directly anywhere else.

## Phone bridge and behavior rules

- DeepSeek accepts only DeepSeek-routed jobs and never receives legal text.
- Qwen and Qwen4 both route to Qwen4 forever.
- Unknown targets are refused and never guessed.
- One job per bot is allowed in flight.
- Handoffs speak with the owner's voice and never claim a bot wrote the message.
- Do not touch `bridge.py`, `phone_runner.py`, or the Folder Agent app.
- Do not run a second queue, watcher, or server.
- Never retry blind; ledger and fingerprints decide.
- Update nothing in `data/` except through the factory.
