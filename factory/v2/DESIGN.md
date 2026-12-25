# Software Factory v2 — one design for the whole system
Written 25 Dec 2026 by Hermes, from the Dec 23–24 chats, the old factory in `~/factory`,
today's Muse job #719 and the rules in `~/factory/AGENTS.md`.

## 1. What Micah gets
- He gives one permission at the start of a job. Nothing asks again until the job has a
  draft pull request waiting for him. Merging stays his.
- Before work starts, the factory restates the job in plain words and asks once:
  "Is this what you mean? Is that everything?" That is the only question it may ask.
- When the factory cannot continue, it tells him at once in this chat, with the link to the
  exact page, what it tried, and what it needs. It never retries the same failure blindly.
- He sees problems and finished work only. Nothing else reaches him.

## 2. The parts and how they connect
```
 Micah (chat)                GitHub issues (hermes-job)          scheduled jobs (night)
        \                           |                                 /
         +------------ ONE QUEUE (on the phone, mirrored to a GitHub issue) ----+
                                   |  restate + "is this what you mean?" (once)
                                   v
                     PLAN  ->  FAILING TEST FIRST  ->  CODE MAP (files that matter)
                                   |
                 +-----------------+------------------+
                 v                                    v
   MAIN sandbox: GitHub Actions            BACKUP sandbox: proot-distro on the phone
   (fresh Linux machine per job,           (used when GitHub is down or out of minutes)
    key as a secret)                          |
                 +-----------------+------------------+
                                   v
                  build -> test -> fix (bounded retries, never blind)
                                   v
                    REVIEWER (second model reads every diff)
                                   v
              DRAFT pull request  ->  Micah merges
                                   |
             ledger, fingerprints, tokens used, cost per finished job
```

## 3. One job record
Every job is one record: `id, goal, approved_by, state, steps[], sandbox, proofs[],
tokens, cost, blockers[]`. The phone holds it and mirrors it to a GitHub issue, so the
panel, the bots and this chat all read the same list. There is no second list to disagree.

## 4. States of a job
`queued -> confirmed -> planned -> test_first -> running -> reviewed -> draft_pr -> done`
Any step can go to `blocked` (told to Micah at once) or `failed` (reason kept in the ledger).

## 5. Honest results (no false PASS)
- "Tests passed" counts only if a test command really ran in the sandbox: exit code 0 and
  its output is stored with the proof.
- A closed issue or a model's claim is never proof.
- A test that fails once and passes on rerun is flagged flaky; it neither blocks good work
  nor lets bad work through.

## 6. Lanes (who does what)
| Lane | Role | Backup |
|---|---|---|
| Muse | builds each batch, one approval | Hermes builds it locally |
| ChatGPT | verifier and critic (reads GitHub only) | Muse's own test suite |
| Qwen4-Max | paste-mode helper for phone tasks | Hermes |
| DeepSeek | phone and test tasks, never legal text | Qwen4-Max |
| Codex | coding jobs while credits last | Muse |
| Copilot | off until January (out of credits) | — |
| Folder Agent app | Qwen/DeepSeek through shared folders; runs phone commands only while "Bots can use Termux" is on | direct folder job |
| Gemini, OpenCode | off | — |

## 7. Rules kept from the old factory (AGENTS.md)
- One queue, one job per bot at a time, unknown targets refused.
- Qwen stays Qwen4-Max. Legal text never goes to DeepSeek, a shared job, GitHub or another bot.
- Draft pull requests only. No publish without green proof, a rollback plan and safe paths.
- After every job: ledger, fingerprints and retry policy updated from the outcome.

## 8. What v2 changes from the old factory
1. The sandbox is a real place: GitHub Actions first, proot-distro on the phone as backup.
   The AI, the code and the tests are in the same machine, so it can fix and retest itself.
2. Every job starts with a test that fails until the work is right.
3. The AI gets a code map (the files and functions that matter), not the whole repo.
4. A second model reviews every diff before Micah sees it.
5. Saved setup between runs (cached tools), so a job does not fail halfway through setup.
6. Jobs can run in parallel, with a merge-ready measure.
7. A single lane list in the job record; Muse is on it, Folder Agent and Copilot are off.

## 9. Build order (small steps, each one tested)
1. Job record, queue, ledger (pure Python, no credentials) — started in `software_factory/`.
2. Intake: chat, webhook (port 8085), folder inbox, GitHub issues, scheduled jobs.
3. Restate-and-confirm step, then approval held for the whole job.
4. Sandbox runner: GitHub Actions workflow first, proot-distro fallback.
5. Tests-first, code map, reviewer, flaky flag, saved setup.
6. Stall alerts into this chat, with links.
7. Panel and ledger views: tokens used and cost per finished job.
8. Self-audit: a recurring job that improves the factory through the same gate.

## 10. Needs from Micah (once)
- Turn on "Bots can use Termux" in the Folder Agent app (it is on now).
- Install the 0.8.9 Folder Agent app so Qwen and DeepSeek can answer through folders.
- A GitHub key on the phone (`gh` is logged in: account `someonee12345678-hue`).
- Later, when asked: a private repository for v2 on GitHub.

## 11. Open decisions (Hermes decides unless Micah says otherwise)
- v2 lives in `~/factory_v2` on the phone, then a new private GitHub repo once tests pass.
- The old factory's proven parts are reused: gates, publish, best-of-N, queue.
- Approval covers everything up to the draft pull request.

## 12. Troubleshooter (added 25 Dec 2026, from Micah's spec)
Wakes only when a job fails. Never runs all the time.
1. Known problems first, no AI: the error code is checked against the failure memory.
   A problem solved before gets the same fix for free.
2. Cheap AI diagnosis: for a new problem, a free model reads the job record, the error
   and the log, writes down why it failed, and proposes one fix.
3. Fix tested in the sandbox: the fix is applied and the tests rerun. Up to 3 tries.
4. Escalate, then close: still failing goes to a stronger model once. If that fails too,
   the gate closes and Micah gets the reason in one line, at once.
Every diagnosis and fix is saved, so the same failure never costs tokens twice.

Model order (coding and test lanes only, never legal jobs):
- Z.ai free Flash models first.
- Groq as backup, with small prompts to fit its limit.
- On-demand Qwen4 when the phone is offline.
- NVIDIA's free plan is for testing only.

Aim: no failed pull request reaches Micah. A pull request opens only after its tests pass
and the reviewer checks it. Until this is built, failed pull requests can still happen.
