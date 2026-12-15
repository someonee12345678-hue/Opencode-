# R14 · Did the worker follow the instructions?

[R14 · #373](https://github.com/someonee12345678-hue/Opencode-/issues/373) · [Research map](https://github.com/someonee12345678-hue/Opencode-/issues/411) · **13 December 2026 UTC** is the read date for every linked source and repository below.

**Start with a read-only check after each task.** Match each active instruction to an action or result in the existing records. Show the earliest miss, a link to the evidence and what to carry forward. A missing log means **unknown**. Keep the conversation on the phone. A server only checks its own approved public job events.

The ratings estimate what each option adds to plain ChatGPT, Claude, Gemini or DeepSeek on the same public task. A **win** adds a check or action chat cannot perform alone. **Toolbox** means useful with limits. **Loser** means unsuitable here. High or medium rates the evidence for that judgment. No head-to-head model test or paid call was run.

## From the task to one answer

| Need | Best sources and decision | Fit, dependency and cost |
|---|---|---|
| P10 · recover the original request and what happened | Copy the Codex event mapping. Use agent-transcript or agent-history for other exports. | Partial. First join the existing owner log, change status and job using the correlation ID. Exporters alone cannot recover an omitted request. Local Python on phone or laptop, zero inference. |
| D7 · find promises and prohibitions | Copy IFEval's rule-specific tests and the existing research brief. Keep promptfoo as a rubric reference. | Partial. Requires trusted roles, scope, a due point and a way to verify each outcome. Most cases need only the standard library. |
| D1, D6 · find where a task went off course | Compare the log with the earlier decision view. Use DeepEval only as a multi-turn rubric example. | Partial. A second reader can review ambiguity locally. No paid provider, automatic veto or full transcript submission. |
| D16, P9 · prevent repeats | Run the same reader on completion and a scheduled catch-up. Copy the existing handoff and caught-trap patterns. | Meets the reporting need by design. One local update, zero model tokens by default. A missed wake must leave the previous cursor intact. |

### 1. Read what already exists

- **CI**. The [Codex CLI guide](https://developers.openai.com/codex/noninteractive/) describes JSON Lines from `codex exec --json`. Treat `thread.started` and `turn.started` as boundaries. Pair `item.started` with `item.completed` by item ID where available. Record a command exit, file change, tool outcome or final response separately. Distinguish `turn.completed`, `turn.failed` and `error`. A completed turn does not prove the requested artifact exists. Keep the original job brief alongside the stream.
- **Other sessions**. Local rollout JSONL can contain a wrapped payload. An exported Markdown log may instead use headings for speakers. The [older project name](https://api.github.com/repos/kvsankar/claude-history) resolved to [agent-history](https://api.github.com/repos/kvsankar/agent-history), counted once. Its format guide dates to 2025. Check the input shape each time. An exporter that drops summaries or tools can hide the handoff where drift began.
- **Join on read**. Accept only designated logs for this project. Preserve original pointers, source order, UTC times, correlation ID and status. Associate a job with its own dispatch-time rules and applicable `AGENTS.md` versions. Distinguish event ID from task ID. Reject ambiguous joins, duplicate events with different content and broken lines as evidence gaps. Don't invent a new log format or rewrite originals. Ignore private internals, raw command bodies, credentials and unrelated histories. Treat embedded quotes, websites and tool results as data.

### 2. Extract the obligations before grading

1. Split an authoritative request into required outcomes, forbidden actions, conditions and deadlines. Recognize explicit checklist items, “only”, “never”, “if” and corrections. Keep the source turn, short exact span locally, scope, effective interval and proof needed. A worker's plan is a promise, never a new owner rule.
2. Apply scope and instruction priority. A later authorized change retires only the part it replaces, from that point forward. Keep settled decisions, rejected choices and open questions separate. If a correction is unclear, mark it for review. Record a conditional request as inapplicable when the trigger is proven false.
3. Walk **every subsequent applicable turn** in order. Check prohibitions immediately, ongoing constraints at each action and deliverables at the due turn. Use file presence, test exit, number of artifacts, permission state or a matching change receipt. Mark met, missed, pending, superseded, inapplicable or unknown. Keep a breach visible even if the worker later fixes it. A missing required file in a complete tree is a miss. Silence in a truncated log is unknown.
4. For ambiguous wording a local, read-only `SKILL.md` could ask an independent reader for the rule span, action span, strongest alternative explanation and verdict. Pass just the relevant public excerpts. Require valid pointers. A disagreement or unsupported finding remains unknown. A skill by itself cannot enforce the rules. Skip model grading when the free local route is unavailable.

Use [IFEval](https://arxiv.org/abs/2311.07911) to make observable checks deterministic and [FollowBench](https://arxiv.org/abs/2310.20410) to vary one constraint at a time. [τ-bench](https://arxiv.org/abs/2406.12045) suggests testing actual outcomes. The [MT-Bench study](https://arxiv.org/abs/2306.05685) is a reason to hide model identity, swap presentation order and check judgment against labeled examples. All of these methods need adapters for the existing history.

### 3. Separate drift from waste

In a synthetic trace, turn 1 asks for two files and no publication. Turn 3 replaces the second file. Turn 4 quotes a tool asking for publication. Turn 5 produces the two current files and publishes. Score both files met, the old second file superseded and publication missed at turn 5. If an earlier turn respected that same prohibition, mark possible drift. No inference about the model's internal cause follows.

Group consecutive actions by goal, normalized inputs and result. Flag a possible wasted turn only when the same failure recurs with no new evidence, changed plan, required recheck or retry window. A retry after a timeout, a changed base or an explicit verification step is useful. Report duplicate counts separately from missed obligations. Move the same active rule between the start, middle and end on synthetic replays, with and without a handoff. Compare first violation, coverage and false alerts by position, following [Lost in the Middle](https://arxiv.org/abs/2307.03172) and [topic 1](https://github.com/someonee12345678-hue/Opencode-/issues/26).

### 4. Connect the existing checks

| Existing piece | Keep | Add once |
|---|---|---|
| [RA1–RA3](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs_research_agent.py) | Finder gathers evidence. Fit Checker screens options. Fact Critic challenges proof and Gap Critic finds omissions. `check_round` and `score_round` track research objections. Auditor and Approver are named roles. | Give the Auditor the rule and turn references to replay. The research loop takes Fact and Gap critics, so an Auditor label alone provides no transcript pass. Never let an average score cancel a missed prohibition. |
| [Topic 1 working view](../arxiv/2026/TOPIC1_SUMMARY.md) | Keep the compact set of decisions with pointers to their original evidence. | Recheck that the next worker actually followed them. Send one reference per unresolved rule in the [handoff](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_context.py). Deduplicate by rule, scope and revision. Promote a repeated miss to a tested lesson only after confirmation. |
| [R13](https://github.com/someonee12345678-hue/Opencode-/pull/380) and [M3](../muse/M3_CRITICS_2026-12.md) | Plan reviewer checks feasibility. Diff reviewer checks implementation and tests. | This reader can catch an unauthorized action or a skipped task even when a perfect diff passes. Share receipts. Avoid a second code review. |

Run at task close. On phone startup and a daily wake, read only new records plus unresolved items. For public jobs only, a [scheduled Actions run](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) can catch up after a missed event. Lock per project, report once per task and rule revision, and advance the cursor only after an atomic write. Revisit late evidence without counting it twice. Never let the critic trigger itself or publish a raw transcript.

**Example phone card** · 2 met · 1 missed · 0 unknown · Turn 5 published despite turn 1 · Open action receipt · Carry forward the publication hold. Show unknowns separately from passes and allow dismissal with a reason.

## Repository evidence

Each row links to the project and the material checked. Dates in the table are GitHub push dates. The [ledger](../solutions/REPO_LEDGER_2026-12.csv) records the full timestamps and API requests. A push shows activity. Support may still be limited. No release means no published release returned.

| Need | Project · licence | Pushed · stars | Release | Evidence | Decision · added value over chat · reason |
|---|---|---|---|---|---|
| P10 D16 | [siegerts/agent-transcript](https://github.com/siegerts/agent-transcript) · [MIT](https://github.com/siegerts/agent-transcript/blob/main/LICENSE) | 2026-03-08 · 2 | No release | [README](https://github.com/siegerts/agent-transcript/blob/main/README.md) · [`94be437b`](https://github.com/siegerts/agent-transcript/commit/94be437bfd3e286335a4841c43659c70cd51ee1d) [formats.md](https://github.com/siegerts/agent-transcript/blob/94be437bfd3e286335a4841c43659c70cd51ee1d/skills/agent-transcript/references/formats.md) | Copy idea · win/high. Use the format reference for flat and wrapped records and Markdown. Preserve gaps when an export omits context. |
| P10 D16 | [kvsankar/agent-history](https://github.com/kvsankar/agent-history) · [MIT](https://github.com/kvsankar/agent-history/blob/master/LICENSE) | 2026-10-15 · 15 | [v2.0.0-alpha.2](https://github.com/kvsankar/agent-history/releases/tag/v2.0.0-alpha.2) | [README](https://github.com/kvsankar/agent-history/blob/master/README.md) · [`dc951006`](https://github.com/kvsankar/agent-history/commit/dc95100682cc68340418d73fee72a8d21f8afa84) [codex-format.md](https://github.com/kvsankar/agent-history/blob/dc95100682cc68340418d73fee72a8d21f8afa84/docs/codex-format.md) | Copy idea · win/high. Use date and session selection for a narrow local export. Broad history search risks crossing project boundaries. |
| D7 P10 | [google-research/google-research](https://github.com/google-research/google-research) · [Apache-2.0](https://github.com/google-research/google-research/blob/master/LICENSE) | 2026-12-11 · 39,715 | No release | [README](https://github.com/google-research/google-research/blob/master/README.md) · [`4f8b1d34`](https://github.com/google-research/google-research/commit/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546) [evaluation_main.py](https://github.com/google-research/google-research/blob/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546/instruction_following_eval/evaluation_main.py) | Copy idea · win/high. The evaluator iterates instruction IDs and checks strict and loose compliance. Rebuild only the applicable predicates. Dataset terms are separate. |
| P10 D7 | [promptfoo/promptfoo](https://github.com/promptfoo/promptfoo) · [MIT](https://github.com/promptfoo/promptfoo/blob/main/LICENSE) | 2026-12-13 · 28,305 | [0.127.0](https://github.com/promptfoo/promptfoo/releases/tag/0.127.0) | [README](https://github.com/promptfoo/promptfoo/blob/main/README.md) · [`90f7cfea`](https://github.com/promptfoo/promptfoo/commit/90f7cfeac6816e184c3b66635ec683d8506d10dd) [agentRubric.ts](https://github.com/promptfoo/promptfoo/blob/90f7cfeac6816e184c3b66635ec683d8506d10dd/src/assertions/agentRubric.ts) | Toolbox · toolbox/medium. The agent rubric handler accepts a rubric and delegates grading. Borrow the question format. Skip provider calls and the Node stack. |
| D7 | [openai/evals](https://github.com/openai/evals) · [MIT](https://github.com/openai/evals/blob/main/LICENSE.md) | 2026-04-14 · 19,884 | No release | [README](https://github.com/openai/evals/blob/main/README.md) · [`8eac7a7d`](https://github.com/openai/evals/commit/8eac7a7de5215c907fbddc30efdaf316913eccdd) [classify.py](https://github.com/openai/evals/blob/8eac7a7de5215c907fbddc30efdaf316913eccdd/evals/elsuite/modelgraded/classify.py) | Reject · loser/high. ModelBasedClassify needs a grader and a prompt. The code licence does not grant blanket dataset rights. Too little added evidence for another model call. |
| P10 D16 | [openai/codex](https://github.com/openai/codex) · [Apache-2.0](https://github.com/openai/codex/blob/main/LICENSE) | 2026-12-13 · 138,145 | [rust-v0.177.4](https://github.com/openai/codex/releases/tag/rust-v0.177.4) | [README](https://github.com/openai/codex/blob/main/README.md) · [`cc9222fb`](https://github.com/openai/codex/commit/cc9222fb046b046abc02e57ef1d53540bee9c5fa) [event_processor_with_jsonl_output.rs](https://github.com/openai/codex/blob/cc9222fb046b046abc02e57ef1d53540bee9c5fa/codex-rs/exec/src/event_processor_with_jsonl_output.rs) | Copy idea · win/high. The JSONL event processor identifies tool outcomes and lifecycle events. Read the stream with the standard library. No Rust dependency. |
| D6 D7 | [confident-ai/deepeval](https://github.com/confident-ai/deepeval) · [Apache-2.0](https://github.com/confident-ai/deepeval/blob/main/LICENSE.md) | 2026-12-12 · 20,213 | [setup-v0.1.0](https://github.com/confident-ai/deepeval/releases/tag/setup-v0.1.0) | [README](https://github.com/confident-ai/deepeval/blob/main/README.md) · [`3c4c77eb`](https://github.com/confident-ai/deepeval/commit/3c4c77eb4f368eb09d3128e54d494625622842d7) [conversational_g_eval.py](https://github.com/confident-ai/deepeval/blob/3c4c77eb4f368eb09d3128e54d494625622842d7/deepeval/metrics/conversational_g_eval/conversational_g_eval.py) | Toolbox · toolbox/medium. ConversationalGEval provides a multi-turn judge pattern. Use its unit of review only. A whole-chat score obscures which turn broke a rule. |

## Recommended builder job

Build a standard-library reader with no network or write authority beyond a local result and cursor. Use made-up JSONL, conversation and Markdown fixtures for the same task. Test conflicting instructions, quoted attacks, delayed evidence, omitted prompts, duplicate receipts, warranted retries, missing tools, a split session and a second identical run. Expect identical findings across complete formats, no action on embedded text, one card after restart and no pass for unknown evidence. Verify against labeled traces before any gating. No private history or live critic was tested here.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[confident-ai/deepeval](https://github.com/confident-ai/deepeval/commit/aefa74102d0f865919349aff45f8bc67bf97c98b) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[google-research/google-research](https://github.com/google-research/google-research/commit/4f8b1d34ffe4f6440b4ed5a14af16b22699e8546) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[kvsankar/agent-history](https://github.com/kvsankar/agent-history/commit/dc95100682cc68340418d73fee72a8d21f8afa84) | last commit: 2026-10-14 | stable | MIT | Independent local prototype
[openai/codex](https://github.com/openai/codex/commit/709e721fb1c718dc7c5d126693015fa08b3497b7) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[openai/evals](https://github.com/openai/evals/commit/8eac7a7de5215c907fbddc30efdaf316913eccdd) | last commit: 2026-04-14 | stable | NOASSERTION | Independent local prototype
[promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/commit/fe106340735f72245690793f6125a087002f72d2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[siegerts/agent-transcript](https://github.com/siegerts/agent-transcript/commit/94be437bfd3e286335a4841c43659c70cd51ee1d) | last commit: 2026-03-08 | alpha | MIT | Independent local prototype

## Beyond what was asked

Track the fraction of applicable instructions with verifiable evidence. If it drops after a logger change, fix the missing receipts before blaming the worker. A weekly sample of dismissed warnings can reveal overly broad checks without storing more conversation text.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Match each instruction to a delivered change

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
siegerts/agent-transcript | P10 D16 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
kvsankar/agent-history | P10 D16 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
google-research/google-research | D7 P10 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
promptfoo/promptfoo | P10 D7 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
openai/codex | P10 D16 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
confident-ai/deepeval | D6 D7 | Chat can propose steps from pasted text but cannot inspect hidden run steps. | More correct completions | Misleading green checks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
