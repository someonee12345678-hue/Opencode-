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
