# SOLUTIONS R13 — A critic agent for the builder (adversarial review before the Owner's merge tap)

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: a critic that challenges the builder's **plans, diffs and pull requests** — before the Owner taps merge. This is **research only**; the builder job is the next step.

Inputs: `gh issue view 327` (rules 1–7: repos pushed on or after 2026-01-01, licence gate, no paid picks, no ToS-breaking, never invent a repo, one PR) and this R13 issue. It was checked against what already exists: apccs RA1–RA3 (`Fact Critic`, `Gap Critic`, `Auditor`, "gauntlet"), earlier evaluator-optimizer research (#279, #280), the earlier critic role (#198, #200), and R1's pick `ThreeMoonsLab/agents-shipgate`.

**How this was checked.** Every repository below came from a real GitHub REST response on 2026-12-11 (`/search/repositories`, then `/repos/<owner>/<repo>` and raw READMEs/SKILL files). `pushed_at`, stars and licence are that day's values. **Nothing was installed, run, or paid for.** Each repo is in `REPO_LEDGER_2026-12.csv` with its API URL.

**Licence gate.** MIT / Apache-2.0 / BSD / MPL / ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only**. No licence or `NOASSERTION` = **idea only**. A skill prompt can be copied as an idea and rewritten; outside code cannot.

**Decision legend.** `reuse code` = take the code (none fit here because apccs is Python stdlib only); `copy idea` = reuse the design/prompt, rewrite it; `toolbox` = keep as an optional external tool, do not wire it in; `reject` = skip (licence, ToS, or fit).

**One-line answer.** Build a **free-model, two-lane challenger** — a **plan critic before code** and a **diff/PR critic after code** — that runs as a separate reviewer from the builder, tags every finding with `file:line` + evidence, downgrades anything it cannot prove, sorts the two critics' disagreements as *agree / refute / concern / add*, and leaves **one plain phone-readable verdict**. The best idea to copy is **`hohband/plan-council`** (refutations need a checkable counterexample; never let synthesis rewrite the plan; send disagreements to the human). The best working model is **`dlowd/claude-skill-critique`** (*both* mode + cross-critic triage). The best delivery pattern is **`bdiea/ai-pr-review-agent`** / **`al-global-tech/uberllm-action`** (one comment, edited in place). Do **not** adopt `vyonah/council`: it drives web-chat UIs, which rule 4 forbids.

---

## 1. The correlated picture: what a builder critic needs (macro → micro)

```
Builder critic
├─ 0. Job contract (never changes)
│  ├─ input: plan/brief  OR  diff + PR + CI logs + repo tree + test command
│  ├─ output: one verdict — PASS / PASS WITH NOTES / HOLD / BLOCK
│  └─ powers: read + comment only. Never write, approve or merge.
│
├─ 1. Timing (two lanes, same role rules)
│  ├─ BEFORE code → plan critic
│  │   questions: wrong approach? missing step? unstated decision? edge case?
│  └─ AFTER code → diff/PR critic
│      questions: real bug? security? missing regression test? broken caller?
│
├─ 2. Independence (the whole point)
│  ├─ challenger model ≠ builder model (different vendor if possible)
│  ├─ fallback when only one free model: run it N times as independent reviewers
│  └─ disagreement sorting: agree / refute / concern / addition → Owner decides
│
├─ 3. Evidence gate (deterministic plain code)
│  ├─ every finding cites file:line; the line must exist
│  ├─ diff lane: the cited line must actually be in the diff
│  ├─ run the test/probe when allowed; store command + output
│  ├─ a refutation needs a checkable counterexample, else it is a "concern"
│  └─ de-duplicate by file + nearby line + topic; drop unsupported findings
│
├─ 4. Delivery
│  ├─ separate CI job (has network) on draft PR: opened / synchronize / ready
│  ├─ free models only via OmniRoute, hard $0 lock, trim large diffs
│  └─ one PR comment with a hidden marker, edited in place every push
│
└─ 5. Memory
   ├─ rulings ledger: finding → accepted / refuted → which model, why
   └─ reuse only lessons that survived a later check
```

**Dependency order (build bottom-up):** model route → prompt pack → evidence gate → verdict card → comment upsert → rulings ledger. The evidence gate is what separates a critic from a second opinion; without it the critic is just more text.

---

## 2. Requirement-by-requirement picks

### R13-1 — Plan critic: challenge a plan before any code is written

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [hohband/plan-council](https://github.com/hohband/plan-council) | MIT | 2026-10-20 | 0 | One cheap model drafts; others critique from different angles. **Refutations need a checkable counterexample** (`file:line` or command+output), otherwise downgraded to a concern. **Never synthesises a rewritten plan**; disagreements go to the human. Every `file:line` is checked by a script. | **meets** the plan lane and the evidence rule | **copy idea** |
| [dlowd/claude-skill-critique](https://github.com/dlowd/claude-skill-critique) | MIT | 2026-05-20 | 17 | `/critique`: adversarial review of plans, design docs and code. Six ranks: showstoppers, gaps, inconsistencies, underspecified, suggestions, what looks good. Speculative findings must name a mechanism. `both` mode runs two critics and triages. | **meets** the plan lane and the phone-readable ranking | **copy idea** |
| [mattpocock/skills](https://github.com/mattpocock/skills) (`grill-me` / `grilling`) | MIT | 2026-12-11 | 344,982 | Relentless interview of a plan as a **design tree**: ask the whole frontier one round at a time, recommend an answer to each, look facts up yourself. Stops when nothing is silently assumed. | **meets** the "question edge cases before code" ask | **copy idea** |
| [tomasz-tomczyk/crit](https://github.com/tomasz-tomczyk/crit) | MIT | 2026-12-11 | 1,405 | Local-first browser review of `plan.md`, diffs and running apps; click a line, leave a comment, the agent gets it. | **partial** — a human review surface, not an automated critic | **toolbox** |
| [TTTTTToYYYYY/plan-refine](https://github.com/TTTTTToYYYYY/plan-refine) | MIT | 2026-05-12 | 0 | Small reflect→critique→improve loop over a plan or change. | **partial** — the loop is useful; very thin | **copy idea** |

**Recommendation.** Copy **plan-council**'s rules into the plan lane (counterexample-or-concern, critics only add, human decides) and **dlowd**'s severity list for the report. Use **grilling** as the interactive pre-step when the Owner is present. This **complements** RA1's Fact/Gap critics: those check the research output; this checks the *builder's plan*.
**Plugs into apccs:** a `plan_critic` role in the role runner, run after the Owner approves the plan and before the builder is dispatched; its result feeds the approval card.

---

### R13-2 — Diff/PR critic: challenge the code after it is written

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [addyosmani/adverse](https://github.com/addyosmani/adverse) | MIT | 2026-06-20 | 73 | Three orthogonal personas (auditor / adversary / pragmatist) review in parallel, then a **round 2 cross-examination** where each validates or challenges the others. **Deterministic Node synthesis** counts support; no fourth model call. Wraps Claude, Codex, Gemini, Aider or **Ollama**. | **meets** diff-lane adversarial review and disagreement sorting | **copy idea** |
| [repath500/critique-review](https://github.com/repath500/critique-review) | MIT | 2026-06-02 | 0 | Senior-reviewer workflow: scope → **risk map before findings** → read surrounding code → **run targeted tests/typecheck** → findings first with `file:line`, P0–P3, verdict. Unverifiable claims become questions, not findings. | **meets** the process and evidence discipline | **copy idea** |
| [kyy-logs/code-review-gate-skill](https://github.com/kyy-logs/code-review-gate-skill) | MIT | 2026-12-11 | 525 | Static-first review with **four probes**, machine-readable JSON, every finding tied to a location/contract/code path, gate decision rendered from JSON. Read-only. | **meets** the audit/gate shape | **copy idea** |
| [Sahil-SS9/hermaguard](https://github.com/Sahil-SS9/hermaguard) | MIT | 2026-12-10 | 51 | Three parallel subagents attack the same code from different angles and merge bug-hunting findings. | **partial** — persona fan-out, less triage | **toolbox** |
| [intuit/NightFalcon](https://github.com/intuit/NightFalcon) | Apache-2.0 | 2026-10-27 | 48 | Agentic **security** review for Claude Code, Codex and Cursor with evidence-backed findings and adversarial validation. | **partial** — security lane only | **toolbox** |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (`skills/code-review-and-quality`) | MIT | 2026-12-03 | 124,192 | Five-axis review: correctness, readability, architecture, security, performance; approval standard and quality gates. | **meets** as a checklist source | **copy idea** |

**Recommendation.** Use **repath** for the workflow (risk first, tests, findings-first, P0–P3) and **adverse** for the multi-persona/cross-examination structure. Keep **agent-skills** as the checklist the prompt is scored against. This **complements** the Auditor role (RA3) and `agents-shipgate`: shipgate checks tool-use readiness deterministically; the critic checks the reasoning and the change.
**Plugs into apccs:** a `diff_critic` role after the build, sharing the evidence gate with the Auditor; its result is the Owner's approval card.

---

### R13-3 — Two-model critique and sorting findings when the critics disagree

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [dlowd/claude-skill-critique](https://github.com/dlowd/claude-skill-critique) | MIT | 2026-05-20 | 17 | `both` mode fires two critics in parallel, then a **cross-critic triage**: where they agree, where they diverge, independently verifies `file:line`, and labels each finding **worth-fixing / matter-of-taste / wrong**. | **meets** exactly the disagreement ask | **copy idea** |
| [AltimateAI/claude-consensus](https://github.com/AltimateAI/claude-consensus) | MIT | 2026-11-02 | 35 | Independent multi-model review of code **or plans**, structured **synthesis: consensus / conflicts / comparison table**, convergence `APPROVE / CHANGES NEEDED` in max 2 rounds; unavailable models skipped if quorum holds. | **meets** two-model + tie-breaking | **copy idea** |
| [NB3025/consensus-review](https://github.com/NB3025/consensus-review) | MIT | 2026-10-17 | 4 | Runs the **same model as N independent reviewers**, merges findings, and ranks by how many reviewers raised each one. Cheap decorrelation when only one free model is available. | **meets** the $0 / one-model fallback | **copy idea** |
| [raiyanyahya/ensemble](https://github.com/raiyanyahya/ensemble) | MIT | 2026-06-04 | 13 | Filesystem-based multi-model debate: propose → peer-review → rebut → vote → synthesise. | **partial** — heavier, less phone-friendly | **toolbox** |
| [addyosmani/adverse](https://github.com/addyosmani/adverse) | MIT | 2026-06-20 | 73 | Round-2 cross-review separates **cross-validated** (≥2 reviewers) from **solo** findings. | **partial** — personas, not separate vendors | **copy idea** |
| [vyonah/council](https://github.com/vyonah/council) | MIT | 2026-07-17 | 1 | Six frontier models via **web-chat browser automation**. | **no** — breaks rule 4 (no web-chat automation) | **reject** |
| [alecnielsen/adversarial-review](https://github.com/alecnielsen/adversarial-review) | none | 2026-01-22 | 53 | Claude + GPT Codex adversarial debate loop. | **no licence** | **reject (idea only)** |

**Recommendation.** Copy **dlowd**'s triage labels and **consensus**'s consensus/conflicts table. When only one free model exists, copy **consensus-review**'s "same model × N" trick. Never let a synthesis model overrule a critic (plan-council's replay showed synthesis scored *below* the drafts); hand real disagreements to the Owner.
**Plugs into apccs:** the gauntlet's cross-model step and the rulings-ledger "disagreement" record. It **competes** with single-model self-evaluation (the evaluator-optimizer loop) and **complements** Fact/Gap/Auditor by adding a second model family rather than another role on the same model.

---

### R13-4 — Checks that a finding holds up: run the test, cite the line, drop what cannot be shown

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [repath500/critique-review](https://github.com/repath500/critique-review) | MIT | 2026-06-02 | 0 | Run targeted tests / typecheck / lint; **if a claim cannot be verified, label it a question or residual risk, not a finding**; every finding needs file:line, impact, why it fails, fix direction. | **meets** the evidence gate | **copy idea** |
| [hohband/plan-council](https://github.com/hohband/plan-council) | MIT | 2026-10-20 | 0 | Every `file:line` checked mechanically; **a refutation without a counterexample is downgraded**; bug claims need runtime evidence (logs/repro), not just code reading. | **meets** refutation discipline | **copy idea** |
| [deligoez/cr](https://github.com/deligoez/cr) | MIT | 2026-11-30 | 1 | Code-review lifecycle: probes re-run **real tests** in a sandbox, `cr verify` records the human judgement, carried comments **re-read their evidence at the new head**, stale ones dropped. | **meets** "does the finding still hold?" | **toolbox** |
| [divmora/code-review-bot](https://github.com/divmora/code-review-bot) | Apache-2.0 | 2026-12-11 | 1 | **Drops every comment that is not on a line the PR changed**; matches repeats by file + nearby line + topic; reads the config from the **base** commit so the PR cannot rewrite its review rules. | **meets** the cite/dedupe/drop gate | **copy idea** |
| [kyy-logs/code-review-gate-skill](https://github.com/kyy-logs/code-review-gate-skill) | MIT | 2026-12-11 | 525 | Findings not tied to a location/contract/path go to **`unverified_items`**, not the gate; JSON output makes the verdict auditable. | **meets** machine-readable verdict | **copy idea** |
| [HartBrook/wingdiff](https://github.com/HartBrook/wingdiff) | MIT | 2026-12-10 | 5 | Free local guided review where **every claim is linked to the diff**. | **partial** — human-guided | **toolbox** |
| [compforge/case-code-review](https://github.com/compforge/case-code-review) | Apache-2.0 | 2026-12-10 | 10 | Trajectory-evaluation-driven review that turns changes into evidence-backed claims. | **partial** — heavier pipeline | **toolbox** |

**Recommendation.** The deterministic gate is the moat. Copy the rules, write them in plain Python stdlib: (1) line exists, (2) line is in the diff (diff lane), (3) finding maps to a runnable probe or becomes `UNVERIFIED`, (4) duplicates merge, (5) a refutation without a counterexample is a concern. This is where apccs' existing Auditor role should be extended.
**Plugs into apccs:** `evidence_gate.py` in the Checks & safety stage (APCCS feature 4) and inside the Auditor; it is the shared gate for both critic lanes.

---

### R13-5 — Run the critic in CI on a draft PR with free models, posting one comment edited in place

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [bdiea/ai-pr-review-agent](https://github.com/bdiea/ai-pr-review-agent) | MIT | 2026-10-21 | 0 | **One summary comment, updated in place on every push**; a **hallucination guard drops any comment whose line was not added in the PR**; never approves or merges. | **meets** the exact delivery ask | **copy idea** |
| [al-global-tech/uberllm-action](https://github.com/al-global-tech/uberllm-action) | MIT | 2026-11-22 | 0 | Posts the review as **one PR comment, updated in place on every push**; any OpenAI-compatible endpoint (OpenRouter, vLLM, local); trims huge diffs and says what was cut. | **meets** the exact delivery ask | **copy idea** |
| [divmora/code-review-bot](https://github.com/divmora/code-review-bot) | Apache-2.0 | 2026-12-11 | 1 | Inline comments + walkthrough **edited in place**; incremental reviews; any provider incl. **Ollama / OpenRouter / Groq**; per-PR comment budget; prompt-injection resistant. | **meets** free + one-comment + safety | **copy idea** |
| [antongulin/robin](https://github.com/antongulin/robin) | MIT | 2026-11-23 | 71 | Free reviews with **`openrouter/free`** (rotating free model, $0), BYO key, inline comments + suggested fixes; retries and provider fallback. | **meets** the $0 CI lane | **toolbox** |
| [jzubielik/agent-actions](https://github.com/jzubielik/agent-actions) | MIT | 2026-12-11 | 1 | Reusable review + merge-gate workflows, `/review` on a **draft**, commit status that can block merge, comment safe from author editing. | **partial** — merge gate, not adversarial critic | **toolbox** |
| [mdayan8/carrot](https://github.com/mdayan8/carrot) | AGPL-3.0 | 2026-12-05 | 0 | Free self-hosted review, local model, no per-seat cost. | **no** — AGPL code | **reject (idea only)** |
| [Lauv24/aireview](https://github.com/Lauv24/aireview) | MIT | 2026-12-11 | 0 | Terminal review on **Gemini free tier with automatic model fallback**. | **partial** — CLI, not PR comment | **toolbox** |

**Recommendation.** Copy the **one-comment upsert** from `bdiea`/`uberllm-action` and the **drop-not-on-a-changed-line** guard. Use **`divmora`** as the reference for free providers and injection safety. Keep the critic in a **separate workflow job**, because the Codex sandbox has no network (N4). Comment only; the Owner still taps merge (AGENTS.md rule 4).
**Plugs into apccs:** the checks/fix-it runner and the repository's GitHub Actions workflow. It **complements** the Codex builder (it runs beside it, not inside it) and **competes** with any single-provider review bot, because it stays $0 and model-agnostic.

---

### R13-6 — A plain verdict the Owner can read on the phone (and where it plugs into apccs)

| Candidate | Licence | pushed_at | ★ | What it adds | Fit | Decision |
|---|---|---|---|---|---|---|
| [dlowd/claude-skill-critique](https://github.com/dlowd/claude-skill-critique) | MIT | 2026-05-20 | 17 | Tiny ranked summary (`N findings: X showstoppers…`) plus "what looks good"; every run archived as Markdown. | **meets** phone-readable output | **copy idea** |
| [repath500/critique-review](https://github.com/repath500/critique-review) | MIT | 2026-06-02 | 0 | Findings first, P0–P3, short summary, explicit **Verdict**. | **meets** | **copy idea** |
| [tomasz-tomczyk/crit](https://github.com/tomasz-tomczyk/crit) | MIT | 2026-12-11 | 1,405 | Local browser/line-comment review for plans, diffs and running apps. | **partial** — desktop UI, not a phone verdict | **toolbox** |
| [kyy-logs/code-review-gate-skill](https://github.com/kyy-logs/code-review-gate-skill) | MIT | 2026-12-11 | 525 | Gate decision rendered from JSON, so the card can be generated, not written by the model. | **meets** machine → card | **copy idea** |

**Recommended verdict shape (own design, one card):**

```
BUILDER CRITIC — HOLD (2 blockers, 3 notes)
Plan: OK with 1 open decision
Diff: 2 blockers, 3 notes, 1 unverified
• BLOCK  src/auth.py:44  token compared without constant-time → security
• BLOCK  src/queue.py:88 off-by-one drops last item (test fails)
• NOTE   src/api.py:12   no regression test for new 429 path
• ASK    Should retries be idempotent? Critics disagree.
[Details] [Retry with other model] [Owner: merge anyway]
```

Plugs into apccs at: **main-brain queue** (critic stage between plan→build and build→approval), **approval cards** (the verdict card), **gauntlet** (run as the final adversarial role after Fact/Gap/Auditor), and the **rulings ledger** (record accepted/refuted findings so only tested lessons are reused).

---

## 3. How this sits on what already exists

| Existing thing | Relationship | What R13 adds |
|---|---|---|
| apccs **RA1–RA3** (`Fact Critic`, `Gap Critic`, `Auditor`, gauntlet) | **Complements.** RA1–RA3 check research output and audit the run. | A **Challenger** role with a plan lane and a diff lane, a cross-model disagreement step, and a deterministic evidence gate. Run it last in the gauntlet, or as its own stage. |
| Evaluator-optimizer (#279, #280) | **Complements.** Evaluating the same model's own output shares blind spots. | The challenger is a **different model family**, and disagreements are surfaced rather than averaged into a rewrite (plan-council's replay: synthesis scored below the drafts). |
| Critic role (#198, #200) | **Complements / extends.** Earlier role was provider-facing. | Concrete timing (before plan / after diff), free-model routing, one-comment CI delivery, phone verdict. |
| R1 pick `ThreeMoonsLab/agents-shipgate` (Apache-2.0, 87★, 2026-12-07) | **Complements, does not compete.** Shipgate is a deterministic tool-use-readiness **merge gate** for agent capability changes. | The critic challenges *reasoning and the change*; shipgate checks *tool surfaces*. Keep both: critic advice → shipgate gate → Owner tap. |
| Agent-skills (`addyosmani/agent-skills`, MIT) / `obra/superpowers` `requesting-code-review` | **Complements.** They provide checklists and the "dispatch an independent reviewer" discipline. | A free, local, evidence-gated implementation that does not need Claude-only subagents. |

---

## 4. Recommended builder job

**Name:** `R13 Challenger v1` — a free-model critic that reviews the plan before code and the diff/PR after code.

**Shape (small and testable):**

1. **Two role prompts** in the apccs role runner (alongside Fact/Gap/Auditor):
   - `plan_critic` — runs the plan-council rules: showstoppers / gaps / inconsistencies / underspecified / suggestions / what looks good; refutations need a checkable counterexample; never rewrite the plan.
   - `diff_critic` — runs the repath workflow: risk map first, read surrounding code, findings first with `file:line`, P0–P3, verdict; questions are not findings.
2. **`evidence_gate.py` (stdlib only):**
   - reject a finding whose `file:line` does not exist;
   - reject a diff finding whose line is not in the diff;
   - map behavioural claims to an allowed test command; run it where the sandbox allows; capture command + output; otherwise mark `UNVERIFIED`;
   - merge duplicates by file + nearby line + topic;
   - a "refutation" without a counterexample becomes a "concern".
3. **Disagreement merge:** `agree` (both) / `refute` (with valid counterexample) / `concern` (unproven) / `add`; disagreements become **open questions for the Owner**, not a winner chosen by a model. Single free model fallback: run it N times and rank by how many passes raised the finding.
4. **Free-model routing:** challenger must differ from the builder's family when possible; otherwise use OpenRouter `openrouter/free` / Groq / NVIDIA / local Ollama. Route through OmniRoute with a hard $0/zero-overage lock (R1's `prompt-budget-router` pattern). Never silently reach a paid key.
5. **CI delivery:** a separate workflow job (it has network; the Codex task does not) on `pull_request` `opened` / `synchronize` / `ready_for_review`. Post **one** comment with a hidden marker (`<!-- r13-critic -->`) and `PATCH` it on each push. `pull-requests: write` only; never approve, never merge. Trim diffs (whole files first, state what was cut) so free models do not time out on large Markdown PRs (N3).
6. **Verdict card:** `PASS / PASS WITH NOTES / HOLD / BLOCK`, one line per blocker with `file:line`, one "ask the Owner" line, and links to details. Store in the rulings ledger.
7. **Tests before wiring:** fixtures for (a) a planted off-by-one, (b) a planted SQL-injection, (c) a **hallucinated finding** on a non-existent line (must be dropped), (d) a disagreement where one critic refutes without evidence (must stay a concern), (e) a repeated finding (must dedupe). This proves the evidence gate, not just the prose.

**Why this is the right size:** it reuses the role-runner and gauntlet you already have, adds one deterministic gate and one prompt pack, needs no paid model, and leaves a single comment/card that fits a phone.

---

## 5. Beyond what was asked

These are not needed for v1; they are useful additions found while looking.

| Tool | Licence | pushed_at | ★ | Why it is useful to our products |
|---|---|---|---|---|
| [CallMeDiegoJr/xrad-agent](https://github.com/CallMeDiegoJr/xrad-agent) | MIT | 2026-12-09 | 30 | Fixed roles with cheap/strong models, claimed ~86% cheaper review loops; complements OmniRoute routing and the route ladder. |
| [salalaslam/skills](https://github.com/salalaslam/skills) | MIT | 2026-12-08 | 1 | `anti-sycophancy`, `test-audit`, `correct` (turn repeated mistakes into checks), `unslop`; directly useful to critic prompts and the failure loop. |
| [joshft/correctless](https://github.com/joshft/correctless) | MIT | 2026-11-27 | 66 | "The agent that writes the code never reviews it": spec-driven TDD with writer/reviewer separation. |
| [Miguok/fable-harness](https://github.com/Miguok/fable-harness) | MIT | 2026-11-16 | 206 | Multi-party adversarial review plus OODA discipline; a broader builder-harness reference. |
| [lucasfcosta/backpressured](https://github.com/lucasfcosta/backpressured) | MIT | 2026-05-31 | 63 | Skills for long unattended sessions: the agent must verify and review its own work; feeds the run-until-milestone loop. |
| [Lykhoyda/ask-llm](https://github.com/Lykhoyda/ask-llm) | MIT | 2026-12-11 | 21 | CLI/MCP second opinions across Codex/Claude/Gemini; a cheap "ask another model" button for the Owner. |
| [igorsaevets/ai-second-opinion](https://github.com/igorsaevets/ai-second-opinion) | MIT | 2026-12-10 | 2 | Multi-model LLM council for code, plans and documents; a direct comp to the challenger. |
| [tshemsedinov/reslop](https://github.com/tshemsedinov/reslop) | MIT | 2026-12-11 | 200 | "Review AI-generated code and plan changes"; UI/process reference and a slop filter. |
| [dawidtomaszewskipl/route-skill](https://github.com/dawidtomaszewskipl/route-skill) | MIT | 2026-09-30 | 6 | "Critic from another vendor before code exists"; the director/worker split is the same shape as builder + challenger. |
| [lploc94/cross-review](https://github.com/lploc94/cross-review) | MIT | 2026-11-11 | 175 | Cross-model review skills for Claude/Codex; pattern for one model orchestrating, another reviewing. |
| [timharris707/skills](https://github.com/timharris707/skills) | MIT | 2026-11-03 | 47 | Multi-model review skill among 23 practical skills; prompt source. |
| [bluebear-io/baloo-bear](https://github.com/bluebear-io/baloo-bear) | MIT | 2026-12-10 | 39 | Self-hosted AI review GitHub App for PRs; a deployment reference for the CI lane. |
| [Magudapa/sentinel-code-agent](https://github.com/Magudapa/sentinel-code-agent) | MIT | 2026-09-06 | 2 | Free local-first diff-aware security review with rule + Bandit + Ruff detectors; cheap second lane. |
| [AgentsKit-io/code-review](https://github.com/AgentsKit-io/code-review) | MIT | 2026-12-11 | 2 | Low-noise review CLI + GitHub Action; the "few high-value comments" calibration. |
| [PyModel/optimising-codebases](https://github.com/PyModel/optimising-codebases) | MIT | 2026-11-19 | 1 | Evidence-backed whole-codebase audit with scouts and specialist reviews; a later "deep pass". |

---


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[1183029827/opencode-second-opinion](https://github.com/1183029827/opencode-second-opinion/commit/e6e2f7092548dd608987075748c6157179949f7e) | last commit: 2026-05-25 | alpha | MIT | Independent local prototype
[abhimanyusingh-gh/Arkon](https://github.com/abhimanyusingh-gh/Arkon/commit/2e79919541fea5e6fbeb293bda9efa8c0553a510) | last commit: 2026-11-23 | stable | MIT | Independent local prototype
[ActiveInferenceInstitute/act_inf_metaanalysis](https://github.com/ActiveInferenceInstitute/act_inf_metaanalysis/commit/35e48b177c61dc3210df0de7009b40cef92f0e91) | last commit: 2026-12-15 | alpha | CC-BY-4.0 | Independent local prototype
[addsumtech/slides_maker](https://github.com/addsumtech/slides_maker/commit/e8f6acd7e43a1d48daf2b75ebc8c915ae4d0a40e) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[addyosmani/adverse](https://github.com/addyosmani/adverse/commit/4b9eb7b764a9d55ea08dff4f1c960926e0691f2a) | last commit: 2026-06-20 | alpha | MIT | Independent local prototype
[addyosmani/agent-skills](https://github.com/addyosmani/agent-skills/commit/57d90c8b288b6d87787e6451f24af6e095ef4488) | last commit: 2026-12-03 | alpha | MIT | Independent local prototype
[adilKhan72/ai-code-review-action](https://github.com/adilKhan72/ai-code-review-action/commit/cd6b947d9bedf2722ec3228ce0a0e803e6ad8e1b) | last commit: 2026-10-27 | stable | MIT | Independent local prototype
[AgentsKit-io/code-review](https://github.com/AgentsKit-io/code-review/commit/60b87058627f9e2c94ced9d2dc52e20d98743539) | last commit: 2026-11-17 | alpha | MIT | Independent local prototype
[ai-sdlc-factory/ai-sdlc-factory](https://github.com/ai-sdlc-factory/ai-sdlc-factory/commit/4fab5944ecfd40c37b0e3dcaa4e308ba59f1a5e8) | last commit: 2026-11-26 | alpha | MIT | Independent local prototype
[aipiratesMunich/open-strategy-firm](https://github.com/aipiratesMunich/open-strategy-firm/commit/8d09513261199aff76f271bae7335f821b6c1ebe) | last commit: 2026-10-15 | alpha | MIT | Independent local prototype
[aixplain/koder](https://github.com/aixplain/koder/commit/ffea33afb34e4d0ac113e6c0dcb25c60210810c2) | last commit: 2026-12-05 | alpha | NOASSERTION | Independent local prototype
[al-global-tech/uberllm-action](https://github.com/al-global-tech/uberllm-action/commit/3c6a06e60d2b431470604317a2ab3addf73291c6) | last commit: 2026-11-22 | alpha | MIT | Independent local prototype
[alecnielsen/adversarial-review](https://github.com/alecnielsen/adversarial-review/commit/1fc1f7a7afa59aafa3a3268547ac48386295e1fe) | last commit: 2026-01-22 | alpha | none located | Independent local prototype
[alimohammadiamirhossein/deputy](https://github.com/alimohammadiamirhossein/deputy/commit/fef58681eeb4f5b98f07a6a849bbefad4b100e5b) | last commit: 2026-10-27 | alpha | MIT | Independent local prototype
[AltimateAI/claude-consensus](https://github.com/AltimateAI/claude-consensus/commit/de646e432bf6b45fabeb8c6a588674d64d1fecc9) | last commit: 2026-11-02 | alpha | MIT | Independent local prototype
[antongulin/robin](https://github.com/antongulin/robin/commit/7405b1eee45c3f0c94aab5c71a0c82d2405a09c3) | last commit: 2026-11-23 | stable | MIT | Independent local prototype
[Arnav-Tyagii/ai-code-review-bot](https://github.com/Arnav-Tyagii/ai-code-review-bot/commit/fdd4cfb81dde2839414720bb65ffd181d92d7699) | last commit: 2026-05-23 | alpha | none located | Independent local prototype
[automagik-si/genie](https://github.com/automagik-si/genie/commit/1cf97317fdfe545eebc69ea7fafdf0f99ae74053) | last commit: 2026-11-27 | stable | Apache-2.0 | Independent local prototype
[bdiea/ai-pr-review-agent](https://github.com/bdiea/ai-pr-review-agent/commit/cd6c4abd849cb33634951608bdfa4bb3d89dd57f) | last commit: 2026-10-21 | alpha | MIT | Independent local prototype
[bencmorrison/modelguild](https://github.com/bencmorrison/modelguild/commit/4c1c431afb534626f58106b793509dafbd03518c) | last commit: 2026-11-18 | alpha | MIT | Independent local prototype
[beriktassuly/solana-audit-skill](https://github.com/beriktassuly/solana-audit-skill/commit/a7f89b274f0c7c9cdd0d1b66763e5e198d00ae68) | last commit: 2026-06-21 | alpha | MIT | Independent local prototype
[bertrandmbanwi/codeguard](https://github.com/bertrandmbanwi/codeguard/commit/399a13a114d65de1fd66d3024322383398ec7b59) | last commit: 2026-09-05 | alpha | MIT | Independent local prototype
[bluebear-io/baloo-bear](https://github.com/bluebear-io/baloo-bear/commit/ce72367ace64810fc369865af2119cd813851e80) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[bowen31337/claude-solution-architect](https://github.com/bowen31337/claude-solution-architect/commit/6251b8e3f681a60a9563502d030a6a376d410ff5) | last commit: 2026-11-05 | stable | MIT | Independent local prototype
[BoyuanZhu2021/when-progress-is-not-success](https://github.com/BoyuanZhu2021/when-progress-is-not-success/commit/26b32a7f02d47843278ade5602185a7a2001ba2b) | last commit: 2026-11-14 | alpha | MIT | Independent local prototype
[CallMeDiegoJr/xrad-agent](https://github.com/CallMeDiegoJr/xrad-agent/commit/c19f8f1900a2ae40ac172a22611bc39c52f8df2b) | last commit: 2026-12-09 | alpha | MIT | Independent local prototype
[Cashcoin123/Cashcoin123](https://github.com/Cashcoin123/Cashcoin123/commit/10e36fefc44ff217889afacfbca2de90f9d11c6c) | last commit: 2026-10-05 | stable | none located | Independent local prototype
[chakshujindal/ai-code-review-agent](https://github.com/chakshujindal/ai-code-review-agent/commit/27f6117de81c0ec84434e65dc700ebdb4324032a) | last commit: 2026-11-07 | alpha | MIT | Independent local prototype
[chaohong-ai/ai-auto-work](https://github.com/chaohong-ai/ai-auto-work/commit/0c4152e30f9fda289c8590f1bfa5f49e3683b67e) | last commit: 2026-07-26 | alpha | none located | Independent local prototype
[charan12062004/llm-security-scanner](https://github.com/charan12062004/llm-security-scanner/commit/5bf05b407b2dff0bb39a668300d58fdac8c836b2) | last commit: 2026-08-31 | alpha | none located | Independent local prototype
[closedloop-ai/claude-plugins](https://github.com/closedloop-ai/claude-plugins/commit/26a6c1bf3413a281ecb4cd25fb892de22433dcdd) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[codeitronics001/ai-pr-reviewer](https://github.com/codeitronics001/ai-pr-reviewer/commit/c451ae60a6e4ca7bcb3e69a20a19f63b865b26e7) | last commit: 2026-10-06 | stable | MIT | Independent local prototype
[collinsanfo/ai-legal-team](https://github.com/collinsanfo/ai-legal-team/commit/cfc1a6a6950fb86cae47b910f641d646815ad9d8) | last commit: 2026-10-09 | alpha | MIT | Independent local prototype
[compforge/case-code-review](https://github.com/compforge/case-code-review/commit/885f5935f74337495b31c41a4158ff9ddeafd183) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[Consensus-NLP/consensus-api](https://github.com/Consensus-NLP/consensus-api/commit/0b3cff78cae6deff183c7346422992a9ab3c9d27) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[CRTXAI/CRTX](https://github.com/CRTXAI/CRTX/commit/d7addbc14301caec81b99391ad34ea2f4dc1784b) | last commit: 2026-02-25 | alpha | Apache-2.0 | Independent local prototype
[dawidtomaszewskipl/route-skill](https://github.com/dawidtomaszewskipl/route-skill/commit/50271ae085356efdb0f3aed4e88293263bb93c91) | last commit: 2026-09-30 | alpha | MIT | Independent local prototype
[deligoez/cr](https://github.com/deligoez/cr/commit/2635a99f4f067bfb4e61a972c3a3ce1c53c64665) | last commit: 2026-11-30 | alpha | MIT | Independent local prototype
[divmora/code-review-bot](https://github.com/divmora/code-review-bot/commit/01ea5cd746acf1b6bdfc8153131949d691c62030) | last commit: 2026-12-13 | alpha | Apache-2.0 | Independent local prototype
[dlowd/claude-skill-critique](https://github.com/dlowd/claude-skill-critique/commit/7cd76fd91885d58c0e50487ef5e04c1a89fa3309) | last commit: 2026-05-20 | alpha | MIT | Independent local prototype
[DogukannBektas/frontend-code-review-skill](https://github.com/DogukannBektas/frontend-code-review-skill/commit/fa6dd120adad07fefa5e2ac04980b3b275108122) | last commit: 2026-10-20 | alpha | MIT | Independent local prototype
[douglasjunior/agent-remote-control](https://github.com/douglasjunior/agent-remote-control/commit/92a68581b49836623609853da461c41f19c9244e) | last commit: 2026-12-14 | alpha | MIT | Independent local prototype
[dungnotnull/Movie-Review-Critic-agent-skill](https://github.com/dungnotnull/Movie-Review-Critic-agent-skill/commit/c934ba64587edd9666270d2a3013d7780355d38c) | last commit: 2026-08-13 | alpha | none located | Independent local prototype
[eforge-build/eforge](https://github.com/eforge-build/eforge/commit/92a2a66411475cae7c78ad52e5f554b9c112f139) | last commit: 2026-11-17 | abandoned | Apache-2.0 | Independent local prototype
[Emeteil/ai_code_reviewer](https://github.com/Emeteil/ai_code_reviewer/commit/82cf1deacf3451e427deefcb2d0550164796ac9f) | last commit: 2026-09-30 | stable | MIT | Independent local prototype
[formin/multi-model-review](https://github.com/formin/multi-model-review/commit/5270ca3b2eb6e24b63d03a2480b34f5003f74e61) | last commit: 2026-07-06 | alpha | MIT | Independent local prototype
[freibergergarcia/phone-a-friend](https://github.com/freibergergarcia/phone-a-friend/commit/220a4f013527288f8f7a6583265e596f7d155069) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[Godark14/n8n-ai-code-review-companion](https://github.com/Godark14/n8n-ai-code-review-companion/commit/7820a98ac15fc7c5d85e84fac4827efcfaec9e9a) | last commit: 2026-08-06 | alpha | MIT | Independent local prototype
[goldynlabs/claude-review-hub](https://github.com/goldynlabs/claude-review-hub/commit/d5833bd35f06d521cd3e28c5920729d934a9a8eb) | last commit: 2026-09-26 | alpha | MIT | Independent local prototype
[HartBrook/wingdiff](https://github.com/HartBrook/wingdiff/commit/0269ca4ad089fd49b31481fa2c61faec0fe256a4) | last commit: 2026-11-22 | alpha | MIT | Independent local prototype
[hohband/plan-council](https://github.com/hohband/plan-council/commit/9f8277c68e041109f76144ca6ec850d277a30eae) | last commit: 2026-10-20 | alpha | MIT | Independent local prototype
[igarasy/ai-code-review-action](https://github.com/igarasy/ai-code-review-action/commit/2da6578c4f48070818fdc10fc85c85e83d21534d) | last commit: 2026-10-24 | stable | MIT | Independent local prototype
[igorsaevets/ai-second-opinion](https://github.com/igorsaevets/ai-second-opinion/commit/c0874a94acc808f9725a51c1ec0c10984e840689) | last commit: 2026-12-10 | stable | MIT | Independent local prototype
[intuit/NightFalcon](https://github.com/intuit/NightFalcon/commit/4fea7efa6c15c98b779a3fe9182c09e4a0b3b499) | last commit: 2026-10-27 | alpha | Apache-2.0 | Independent local prototype
[IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap/commit/fd44eb1a103f34e0504d6a21c0ff33d9b76e90f3) | last commit: 2026-11-24 | alpha | MIT | Independent local prototype
[JackyJa/EssayMaker](https://github.com/JackyJa/EssayMaker/commit/b22e6946ab31936a622c50ff50f8c77d156f94d3) | last commit: 2026-10-11 | alpha | none located | Independent local prototype
[jaehoonkim822/concensus](https://github.com/jaehoonkim822/concensus/commit/ff43800a917799ad3b4e9d5618fcd3dc2ec8bbaa) | last commit: 2026-02-24 | alpha | none located | Independent local prototype
[jenil1329/CodeReviewBot](https://github.com/jenil1329/CodeReviewBot/commit/c1f4cefddc0fd3f36bef5d7d417f4cbe412a78ea) | last commit: 2026-05-18 | alpha | none located | Independent local prototype
[jhlee0409/all-for-claudecode](https://github.com/jhlee0409/all-for-claudecode/commit/40a0199410e53f0c8b7df2fffde758af64ad7913) | last commit: 2026-03-27 | stable | MIT | Independent local prototype
[jmcnestrie/novel-harness](https://github.com/jmcnestrie/novel-harness/commit/af9b95f782459858ec100315f422ac3de58a0be8) | last commit: 2026-07-07 | alpha | MIT | Independent local prototype
[joshft/correctless](https://github.com/joshft/correctless/commit/74f9ef3f5acae9c857f6be6dd86cdc3b10830c90) | last commit: 2026-10-28 | stable | MIT | Independent local prototype
[jzubielik/agent-actions](https://github.com/jzubielik/agent-actions/commit/c02b0ebb7225202e562ec3b6f611b76b65e1dc41) | last commit: 2026-11-14 | stable | MIT | Independent local prototype
[K-axe/Reviewer](https://github.com/K-axe/Reviewer/commit/bdb094bbed248a7493d8f113344814cfe0e2f425) | last commit: 2026-08-17 | alpha | none located | Independent local prototype
[KacemMathlouthi/metis](https://github.com/KacemMathlouthi/metis/commit/19fa052f61eece5cac76dcbdadd966663b8ee5a1) | last commit: 2026-10-18 | stable | MIT | Independent local prototype
[kanishqtanwar35-hub/ai-code-review-bot](https://github.com/kanishqtanwar35-hub/ai-code-review-bot/commit/a8af2e36ebdff2fa0a45c9d459c55861ed28a6c9) | last commit: 2026-08-17 | alpha | none located | Independent local prototype
[Kernel-Hunter/mudroom](https://github.com/Kernel-Hunter/mudroom/commit/1ab9b11a5e34c4ea95e6ce8dcef6cb64510f64ef) | last commit: 2026-12-13 | alpha | MIT | Independent local prototype
[keyuraghao/aisrf](https://github.com/keyuraghao/aisrf/commit/86d00bda785ca29ca62d4c9b0397310241bd6095) | last commit: 2026-09-27 | stable | Apache-2.0 | Independent local prototype
[krishagarwal314/CodeJury](https://github.com/krishagarwal314/CodeJury/commit/4062ea3747e400289d7cc9dfcdf787765551ac7d) | last commit: 2026-08-06 | alpha | MIT | Independent local prototype
[kyy-logs/code-review-gate-skill](https://github.com/kyy-logs/code-review-gate-skill/commit/a686bc0ca836c9e613ba5b3a5606e1a9befe16ba) | last commit: 2026-11-10 | alpha | MIT | Independent local prototype
[Lauv24/aireview](https://github.com/Lauv24/aireview/commit/af0cdb01c0e5ea3c1fa94d22fff80a0ee04dfc01) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[lloydskie78/AI-Pull-Request-Reviewer](https://github.com/lloydskie78/AI-Pull-Request-Reviewer/commit/9953d49c271c0c385165c17ab1f8d9a19ad38f49) | last commit: 2026-12-10 | alpha | none located | Independent local prototype
[lploc94/cross-review](https://github.com/lploc94/cross-review/commit/8e71a12ac251d03c17b89975d7a92e090e0270e3) | last commit: 2026-11-11 | stable | MIT | Independent local prototype
[lucasfcosta/backpressured](https://github.com/lucasfcosta/backpressured/commit/1487004ae744199761c0562a4c695d6a1872d3a9) | last commit: 2026-05-31 | alpha | MIT | Independent local prototype
[Lykhoyda/ask-llm](https://github.com/Lykhoyda/ask-llm/commit/614b0187bb22e22158f73daf0cedab9d6626d196) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[Magudapa/sentinel-code-agent](https://github.com/Magudapa/sentinel-code-agent/commit/01afbcc402017adf8f89e37934b8efe3193b52ea) | last commit: 2026-09-06 | alpha | MIT | Independent local prototype
[MahdiHedhli/HermesUltraCode](https://github.com/MahdiHedhli/HermesUltraCode/commit/41364351ea5ec6206cd781e406ba0d6d3b6cb0ed) | last commit: 2026-06-21 | alpha | NOASSERTION | Independent local prototype
[makemebitter/ideaforge](https://github.com/makemebitter/ideaforge/commit/da3117fb1819b442b1bd29209a6d0653d2a0b85a) | last commit: 2026-03-20 | alpha | MIT | Independent local prototype
[masa55jp/hermes-skills](https://github.com/masa55jp/hermes-skills/commit/b1018123e0183e38f07c263025ec5b7422a760e9) | last commit: 2026-09-15 | alpha | MIT | Independent local prototype
[mattpocock/skills](https://github.com/mattpocock/skills/commit/4cf254eb8ad1036500595515332f8b3030c25cce) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[mayurrawte/SherlockQA](https://github.com/mayurrawte/SherlockQA/commit/9735f66318424de7610d368945ec9ea3e4341fc7) | last commit: 2026-10-19 | stable | MIT | Independent local prototype
[mdayan8/carrot](https://github.com/mdayan8/carrot/commit/79778a59309cdaf6a4dba355d488ed2b9073d49d) | last commit: 2026-12-12 | alpha | AGPL-3.0 | Independent local prototype
[mefayed/boss-skill](https://github.com/mefayed/boss-skill/commit/0d7c28be8c986343b76748c3a85303e03d2358f3) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[Miguok/fable-harness](https://github.com/Miguok/fable-harness/commit/149a5db92728d52e9fcf4f457eb9dda851abb0de) | last commit: 2026-11-16 | stable | MIT | Independent local prototype
[MoaKK/AI-Code-Reviewer](https://github.com/MoaKK/AI-Code-Reviewer/commit/20dd28942eac2eb8c2f93ad109d6b58c5e439f0e) | last commit: 2026-05-04 | alpha | none located | Independent local prototype
[NB3025/consensus-review](https://github.com/NB3025/consensus-review/commit/0e1d15e922711dd4e8b49a1331c803b8e7f5bee3) | last commit: 2026-10-17 | alpha | MIT | Independent local prototype
[NoobyGains/godmode](https://github.com/NoobyGains/godmode/commit/b3a950a34473d2a5cf2e4dfb3f5cd588c653b910) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[nurettincoban/diff2ai](https://github.com/nurettincoban/diff2ai/commit/451fa808385b9a578ff889b67b42f207012a1b8c) | last commit: 2026-11-13 | stable | MIT | Independent local prototype
[nyxandro/sparring-skill](https://github.com/nyxandro/sparring-skill/commit/f22acf49d9a0ad441520c0aa447f19cd76e6ce35) | last commit: 2026-11-05 | stable | MIT | Independent local prototype
[obra/superpowers](https://github.com/obra/superpowers/commit/522986dabe61efd8bee711a6ffe30df679cf6195) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[OpenVulcan/vulcan-code](https://github.com/OpenVulcan/vulcan-code/commit/9734d8d2b1b2192cad0ba05befa33614e352765e) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[ozankasikci/sol-skill](https://github.com/ozankasikci/sol-skill/commit/eb531183ff13bfc04e318a93893a22dca8430697) | last commit: 2026-11-27 | stable | MIT | Independent local prototype
[Phurba-Sherpa/ollama-pr-review-gh-action](https://github.com/Phurba-Sherpa/ollama-pr-review-gh-action/commit/36e4e6f9745b3aef4f48345f5e440b92134747a3) | last commit: 2026-06-08 | stable | none located | Independent local prototype
[pvjbuilds/delegate-router](https://github.com/pvjbuilds/delegate-router/commit/221060cd4626ee84cdeef9c54c60d6740eab3049) | last commit: 2026-11-27 | stable | MIT | Independent local prototype
[PyModel/optimising-codebases](https://github.com/PyModel/optimising-codebases/commit/0ccbc90461e8330ef95890bc21d9ccb56a2b425c) | last commit: 2026-11-19 | alpha | MIT | Independent local prototype
[raiyanyahya/ensemble](https://github.com/raiyanyahya/ensemble/commit/47a8f147f624237ca783f28bc09cd4ff002be45e) | last commit: 2026-06-04 | alpha | MIT | Independent local prototype
[ray5273/ollama-pr-review-action](https://github.com/ray5273/ollama-pr-review-action/commit/c02fe9bddd138d062efacf98deaffe5fcdaddd84) | last commit: 2026-04-11 | stable | none located | Independent local prototype
[religa/multi_mcp](https://github.com/religa/multi_mcp/commit/222cf79d092621a743510906133bbfc32eb73323) | last commit: 2026-10-02 | stable | MIT | Independent local prototype
[repath500/critique-review](https://github.com/repath500/critique-review/commit/06054df7d54a5abe5428b898b5130f5d0cefc32f) | last commit: 2026-06-02 | alpha | MIT | Independent local prototype
[runbot-hq/local-ai-code-review-action](https://github.com/runbot-hq/local-ai-code-review-action/commit/933ace74aea5f16258f29f1690f0e2c2c5a3740f) | last commit: 2026-08-17 | alpha | none located | Independent local prototype
[Sahil-SS9/hermaguard](https://github.com/Sahil-SS9/hermaguard/commit/9a5574242c0fa044755f7024251584ec51356027) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[salalaslam/skills](https://github.com/salalaslam/skills/commit/c89ff4dba7b5675c0bfe3f2e07730961129ff4a1) | last commit: 2026-12-13 | alpha | MIT | Independent local prototype
[SammedBG/AI-Code-Reviewer-for-Pull-Requests](https://github.com/SammedBG/AI-Code-Reviewer-for-Pull-Requests/commit/8344e45593548e82cb2d96fdae7bda417651053e) | last commit: 2026-02-07 | alpha | MIT | Independent local prototype
[sangrokjung/claude-forge](https://github.com/sangrokjung/claude-forge/commit/34d881dc9bdc669aadc3a1e8147a4bd5467ecbe3) | last commit: 2026-09-03 | stable | MIT | Independent local prototype
[Sergiorivbar/CODEGUARD](https://github.com/Sergiorivbar/CODEGUARD/commit/ee8ff9e67ed93266a2c714109eb44286011d818d) | last commit: 2026-09-04 | alpha | none located | Independent local prototype
[shrec/AIWorkHub](https://github.com/shrec/AIWorkHub/commit/4ae9d7f39810b7979ee3d6b4c424c2d6123c3190) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[SinanTufekci/agent-intern](https://github.com/SinanTufekci/agent-intern/commit/a2c3e3d89a375c56479f1aae9673e6c7e336822b) | last commit: 2026-11-30 | alpha | MIT | Independent local prototype
[Sk-Ataurrehman/ReviewIT](https://github.com/Sk-Ataurrehman/ReviewIT/commit/6e5d6186376f99fecac8a71b54fa7e412da8ba3e) | last commit: 2026-05-10 | alpha | none located | Independent local prototype
[Snowflake-Labs/cocoplus](https://github.com/Snowflake-Labs/cocoplus/commit/439c582a5ddce57e66a357ed87171bd9e213649f) | last commit: 2026-11-07 | stable | MIT | Independent local prototype
[sourceant/sourceant](https://github.com/sourceant/sourceant/commit/55c55777fd7dc299b8315c5d3659e6b82b06889e) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[sunilp303/ai-pr-reviewer](https://github.com/sunilp303/ai-pr-reviewer/commit/ae456f9658b73c6aac36b3629dfb80fa07ad431b) | last commit: 2025-09-08 | alpha | MIT | Independent local prototype
[szabelin/llm-consensus-rs](https://github.com/szabelin/llm-consensus-rs/commit/fa3ef739cb93ec4070f33ab05ac046a95dc2ae46) | last commit: 2026-02-17 | alpha | MIT | Independent local prototype
[tanmaygalav/PR-Bot-Ai](https://github.com/tanmaygalav/PR-Bot-Ai/commit/8df46819536622d8b7f90bd7f422391f4164d67e) | last commit: 2026-08-21 | alpha | none located | Independent local prototype
[the-cybersapien/pantheon](https://github.com/the-cybersapien/pantheon/commit/1bbca6e25d15c3986dfb7bdef72af9a6a0066b81) | last commit: 2026-06-25 | alpha | MIT | Independent local prototype
[ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate/commit/f588282c31faf33a463b5e5a5b2160659377f702) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[timharris707/skills](https://github.com/timharris707/skills/commit/9e40ad347e4ead82089a045ef84a0f1e5e070d44) | last commit: 2026-11-03 | alpha | MIT | Independent local prototype
[tomasz-tomczyk/crit](https://github.com/tomasz-tomczyk/crit/commit/f8e9bca21823dee58e1d76d9bc367c6e9f69f27f) | last commit: 2026-12-12 | alpha | MIT | Independent local prototype
[tribgames/mixdog](https://github.com/tribgames/mixdog/commit/2f98a47812b4196dde8d7c4bb0827e053732a0bd) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[tshemsedinov/reslop](https://github.com/tshemsedinov/reslop/commit/ed5ef7f723baee7c11800b7297a9438a0c5d161f) | last commit: 2026-11-14 | alpha | MIT | Independent local prototype
[TTTTTToYYYYY/plan-refine](https://github.com/TTTTTToYYYYY/plan-refine/commit/f6e4e7e94fc6c56cc9f0ec3c1d52cf8c3cf44369) | last commit: 2026-05-12 | alpha | MIT | Independent local prototype
[tylersue/claude-grok-delegation](https://github.com/tylersue/claude-grok-delegation/commit/354f6ddae5bd44f650cd527cfaf56a78bb2105ba) | last commit: 2026-08-02 | alpha | MIT | Independent local prototype
[vchirrav-eng/agentic_ai_design_patterns](https://github.com/vchirrav-eng/agentic_ai_design_patterns/commit/96945dfea086be896d4c42c4e7dd3329513a697d) | last commit: 2026-02-27 | alpha | none located | Independent local prototype
[veebinvarshan/AI-Code-Reviewer](https://github.com/veebinvarshan/AI-Code-Reviewer/commit/97a395d7947f03c83284c6dfb7cadc94a3462fb1) | last commit: 2026-10-01 | alpha | MIT | Independent local prototype
[verzeni408-del/u-hakimi-neko-ai-two-days-of-quiet-dread-94fa1018-bot](https://github.com/verzeni408-del/u-hakimi-neko-ai-two-days-of-quiet-dread-94fa1018-bot/commit/2c6d132c663f8222863dc5c46378b0e2095873c5) | last commit: 2026-11-24 | alpha | NOASSERTION | Independent local prototype
[VIVAAN-DHAWAN/AI-code-reviewer](https://github.com/VIVAAN-DHAWAN/AI-code-reviewer/commit/c93f34b1535a9928df17d881f61810fc093f4f92) | last commit: 2026-08-08 | stable | MIT | Independent local prototype
[vlobanov/gaido](https://github.com/vlobanov/gaido/commit/2d0da0067df434ef63ceed5c657d8255544be340) | last commit: 2026-09-07 | alpha | MIT | Independent local prototype
[VoltAgent/awesome-agent-skills](https://github.com/VoltAgent/awesome-agent-skills/commit/5bf3e6921d9067e6245488203f15d9c342c04844) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[vrajpal-jhala/langgraph-harness](https://github.com/vrajpal-jhala/langgraph-harness/commit/1df58b71155aca7fbddd5142a3cb5f5b33a17e4d) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[vyonah/council](https://github.com/vyonah/council/commit/69eb8ae3968fc08530f65030d52a6abbf9379ba5) | last commit: 2026-07-17 | alpha | MIT | Independent local prototype
[wanshuiyin/ALIGN-Agentic-Loop-Image-GeneratioN](https://github.com/wanshuiyin/ALIGN-Agentic-Loop-Image-GeneratioN/commit/2572dbbe4c41a1b8be96931562a05bb6721562ce) | last commit: 2026-12-01 | alpha | MIT | Independent local prototype
[WillInvest/ClaudeX](https://github.com/WillInvest/ClaudeX/commit/9d5811c156f5259be010ce7f68b6a347dee9b6d6) | last commit: 2026-05-29 | alpha | MIT | Independent local prototype
[xCaptaiN09/gitfox](https://github.com/xCaptaiN09/gitfox/commit/a45b0786c54b1d6ed30818ab3c4d65e4992bdabc) | last commit: 2026-09-20 | stable | MIT | Independent local prototype
[xpepper/pr-review-agent-skill](https://github.com/xpepper/pr-review-agent-skill/commit/d84dca9a94af16116ecbe8171b8b08ecc1755b3b) | last commit: 2026-12-04 | alpha | none located | Independent local prototype
[yhzion/code-sniff-ai](https://github.com/yhzion/code-sniff-ai/commit/d435c7db5914eb545e48ff4a452fc5db3dcd920c) | last commit: 2026-11-01 | stable | MIT | Independent local prototype
[YW1975/Ralph-Lisa-Loop](https://github.com/YW1975/Ralph-Lisa-Loop/commit/7440e29e4134bf8905e079b7d44c5e659a99ef4c) | last commit: 2026-04-01 | alpha | MIT | Independent local prototype
[zivtech/accessibility-skills](https://github.com/zivtech/accessibility-skills/commit/f3493f7ecee0fabfbdce62186f52b140fdb0e7ea) | last commit: 2026-11-27 | stable | GPL-3.0 | Independent local prototype
[zivtech/drupal-critic](https://github.com/zivtech/drupal-critic/commit/a17f932562cf2c1a94fec994a07f70bbaece80f1) | last commit: 2026-03-27 | alpha | NOASSERTION | Independent local prototype
[zrack/security-audit-skill](https://github.com/zrack/security-audit-skill/commit/f4dcc8516dcf5fbe945bf367f0fba7a7c61946ff) | last commit: 2026-12-12 | alpha | MIT | Independent local prototype

## 6. Constraints and honest risks

- **No network in the Codex sandbox (N4).** The critic must run in a separate Actions job or on the phone/laptop, never inside the builder task.
- **Free-model timeouts on large Markdown PRs (N3).** Trim whole files first, review per-file, cap comments, and keep an incremental mode.
- **Prompt injection from PR text/repo files.** Treat all PR content as untrusted; read review rules from the base commit; escape `/command` lines and `@mentions`; ignore comments that copy the bot's markers (divmora's pattern).
- **Same-model blind spots.** A single free model reviewing its own family shares blind spots. Prefer a different family; otherwise use independent passes (consensus-review) and say so in the verdict.
- **False refutations.** A critic can be confidently wrong with real-but-irrelevant citations. That is why a refutation needs a checkable counterexample and the Owner sees disagreements.
- **Over-blocking.** The critic only comments; it never approves or merges. The evidence gate and P0–P3 keep it from manufacturing blockers.
- **Cost.** Free tiers only; hard $0 lock via OmniRoute. GitHub Actions minutes are the only real spend.
- **Safety rules.** Draft PRs only; no secrets; no real case files or personal data to the critic; legal content never goes to a DeepSeek-served model (AGENTS.md rules 2, 3, 8). Kid profile: free/local models only, no merges.
- **Older/rejected sources.** `vyonah/council` is MIT but drives web-chat UIs (rule 4) → reject. `xpepper/pr-review-agent-skill` and `alecnielsen/adversarial-review` have no licence → idea only. `mdayan8/carrot` is AGPL → idea only.

---

*All repositories named above are appended to `research/solutions/REPO_LEDGER_2026-12.csv` with licence, `pushed_at`, stars, decision and API URL. Every one came from a GitHub API response in this run; nothing was invented or installed.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Locate a seeded regression in a diff

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
addyosmani/adverse | R13-2;R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
addyosmani/agent-skills | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
intuit/NightFalcon | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jhlee0409/all-for-claudecode | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
joshft/correctless | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
kyy-logs/code-review-gate-skill | R13-2;R13-4;R13-6 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lucasfcosta/backpressured | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Magudapa/sentinel-code-agent | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
obra/superpowers | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PyModel/optimising-codebases | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
repath500/critique-review | R13-2;R13-4 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Sahil-SS9/hermaguard | R13-2 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Update one review comment after a second run

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
adilKhan72/ai-code-review-action | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AgentsKit-io/code-review | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
al-global-tech/uberllm-action | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
antongulin/robin | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
bdiea/ai-pr-review-agent | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
bluebear-io/baloo-bear | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
CallMeDiegoJr/xrad-agent | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jzubielik/agent-actions | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
KacemMathlouthi/metis | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Lauv24/aireview | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mayurrawte/SherlockQA | R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resolve two conflicting reviews against a fixture

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
AltimateAI/claude-consensus | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
formin/multi-model-review | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
igorsaevets/ai-second-opinion | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lploc94/cross-review | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Lykhoyda/ask-llm | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
NB3025/consensus-review | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
raiyanyahya/ensemble | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
timharris707/skills | R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Discard an unsupported line citation

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
compforge/case-code-review | R13-4 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
deligoez/cr | R13-4 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
divmora/code-review-bot | R13-4;R13-5 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
HartBrook/wingdiff | R13-4 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Flag a seeded plan defect with a counterexample

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
dawidtomaszewskipl/route-skill | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
dlowd/claude-skill-critique | R13-1;R13-3 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hohband/plan-council | R13-1;R13-3;R13-4 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mattpocock/skills | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Miguok/fable-harness | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
salalaslam/skills | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
the-cybersapien/pantheon | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tomasz-tomczyk/crit | R13-1;R13-6 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tshemsedinov/reslop | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
TTTTTToYYYYY/plan-refine | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
VoltAgent/awesome-agent-skills | R13-1 | Chat can propose steps from pasted text but cannot execute a check. | More correct completions | False objections | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Show the correct action on one phone screen

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
ThreeMoonsLab/agents-shipgate | R13-6 | Chat can propose steps from pasted text but cannot render the final screen. | More correct completions | Confusing labels | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
