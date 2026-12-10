# TOOLS G8 — Uber's agent-skills optimization: does it help UCLRCDE / APCCS?

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-10**. This is **group G8** (the 9 Dec queue), the single link Micah sent on 9 Dec 09:49. It is one vendor engineering post, not a repository. Every claim below comes from the official page opened on that date. **Nothing was run:** no eval suite was built, no telemetry pipeline was started, no account was created and no paid key was used. Free lanes only. Each quoted snippet below is under 15 words.

The question is Micah's: *"What are the results from research all the links I gave"* — judged against what UCLRCDE and APCCS are building now. The theme is agent skills (reusable instruction packs for coding agents) and **how Uber measured and optimized them**, so the judge is the certification suite (#229, `research/prototypes/certification/STANDARD_v0.md`), the pipeline steps in `AGENTS.md` / the runbook, the Superpowers and skill-pack research (`TOOLS_2026-12-02_SUMMARY.md`), and the cost files (`research/tools/CASELAW_COST_2026-12.md`, PR #223).

**One-line answer.** **WIN — copy the playbook, not a dependency.** There is no code or licence to adopt; the value is four specific, testable mechanisms: (1) the **5% golden / 80% trajectory / 15% author-judged** eval split, (2) **ablation with a blind judge**, (3) **cost-per-invocation from telemetry snapshots**, and (4) **Code Mode** to stop MCP tool definitions from eating the context window. The rest — the marketplace tiers, the `aifx` config layering, the "papercut" bug loop — is a governance pattern worth copying into APCCS.

## Summary table

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| [uber.com/…/optimizing-ubers-agent-skills](https://www.uber.com/us/en/blog/optimizing-ubers-agent-skills/) | Vendor engineering post (23 Nov 2026): how Uber runs 5,000+ skills, 1M+ invocations/month, its eval suite, ablation and cost levers | **WIN — copy the playbook** | UCLRCDE #229 certification/ablation; APCCS skill packs, cost caps and builder self-filed bugs |

Day-of-health snapshot: it is a published blog post, so stars/commits/releases do not apply. Article date **2026-11-23**, page opened and read **2026-12-10**. No code, no repo, no licence file: **the ideas are copyable; the text is not** (see licence check).

---

## 1. Uber, "How Uber Evals 1 Million Agent Skill Invocations a Month" — https://www.uber.com/us/en/blog/optimizing-ubers-agent-skills/

### What it is and what it actually does

This is a first-person engineering write-up of Uber's internal **skills platform**, not a tool you install. It describes what a skill is, how Uber distributes and discovers skills, how it **measures and improves** them, and how it cut their token cost. The headline scale: the shared skills marketplace grew from "**1 skill in October 2025 to more than 5,000**" in a year, and agents "**invoked skills more than 1 million times in just one month**" across Claude Code, OpenCode, Codex and Uber's internal agent ([the post](https://www.uber.com/us/en/blog/optimizing-ubers-agent-skills/), checked 2026-12-10).

A skill on disk is a directory with a `SKILL.md` (name, description, body of instructions) plus optional scripts and reference files. Uber loads it in three stages so thousands of skills stay cheap:

- **Always loaded:** the name and description, "**about 100 tokens**" — the agent uses it to decide whether the skill applies.
- **Loaded when the skill runs:** the body, "**kept under 500 lines**".
- **Loaded on demand:** scripts and references, read only by the step that needs them.

The marketplace is split into three quality tiers — **Domain** (any team, one peer approval plus CI), **Core** (widely used, platform team reviews every change) and **Always-on** (**about 100** broadly useful skills on for everyone). One CLI, `aifx`, installs a plugin or a single skill and records it in one config file that applies to whichever agent starts next, so an engineer switching between Claude Code, Codex and OpenCode keeps the same skills. `aifx` merges six config layers — company defaults, team/program, repository, working directory, user, local override — and "**later layers add plugins and never remove them**".

### How Uber measured whether a skill helps (the numbers)

- **Telemetry:** agents send usage events through OpenTelemetry hooks (session start, tool call). A skill event records "the skill, its version, and whether the agent chose it or the user typed its command" — and "**Events carry no prompt text and no file contents**". From these, Uber computes "**12 measures for each skill**": usage, retention, reach, co-use, cost, context, latency, errors, tools, versions, agent and installs.
- **Eval suite composition:** "**about 5% golden cases**" with fixed input and expected output plus tool mocks, "**80% real prompts graded on trajectory**", and "**15% judged by the author**". *Trajectory* means the agent used the right skills and tools in the right order, independent of the final wording.
- **Evals passing 70–90% are more useful than 100%:** "evals that pass 70%-90% of runs can be more useful" because a perfect score may mean the eval misses meaningful changes; judges vary like models do.
- **Ablation with a blind judge:** Uber replays real prompts "once with the skill and once without", and "a blind judge picks the better answer"; it also tests **removing words** from a skill. "skills made the session more successful and cost less" in a majority of cases. The biggest wins came from skills that give the agent something it cannot find alone — internal documents or warehouse queries.
- **One concrete before/after:** for a warehouse-query skill, sessions without it made "**13% more tool calls**", had "**six times as many tool errors**", took "**31% longer**", and the answer *with* the skill "**won 87% of the comparisons**".

### How Uber cut tokens and cost

Uber measures a skill's cost from **runtime telemetry**, not estimates: when a skill is invoked, it takes the last session-total snapshot before the call and the first after, subtracts, and divides the summed daily cost by the call count to get **cost per invocation**. Then it pulls four levers:

1. **Use code over LLMs (Code Mode)** — deterministic steps run in scripts. The default MCP install loads every tool's full description into every call; with "**more than 100 tools**" those definitions were "**50,000 to 70,000 tokens before the user typed anything**". Moving flows to utility scripts that call tools through a gateway avoided preloading them; the post's Figure 14 estimates a 50-row query at "**1.4M vs 900**" tokens between an installed tool server and code mode. Uber now blocks `.mcp.json` inside skills and plugins, and publishes code-mode skills as packages other skills call by name.
2. **Run the skill in a worker on a cheaper model** — one subagent does the work, the caller picks its model, and only a bounded summary returns, so the large tool result stays in the worker's context. Result: "**cost per invocation of a tracing skill fell 46%**". (A deployment skill showed no drop its first week — a reminder to measure each change, not assume it.)
3. **Run the script when the skill loads** — when the output is small and always needed, put it straight into the prompt and skip a model turn. "four turns to three, and its mean cost fell 32%".
4. **Move polling out of the main session** — in the 20 highest-spend sessions, notification turns were about a third of spend; Uber moved PR-monitoring polling to a background agent on a cheaper model in September.

### How Uber chose which skill loads when

Discovery is itself a skill: a `find-skills` skill finds, downloads and runs a quality skill for a workflow, backed by skills "classified and ranked with evals and run counts" and a **skill quality score**. Loading is governed by the three-stage design above (description always, body on run, files on demand), the Domain/Core/Always-on tiers, and `aifx`'s additive config layers. The post's "what's next" names A/B testing, per-model skill compiling, trace indexing, skill recommendations and **"a task router"** — so this is still an open problem, not solved.

### Six checks

- **Real job:** yes, two. For **UCLRCDE** it names the **step-7 verify / certification** work (#229): a golden/real/author-judged split, trajectory scoring, and with-vs-without ablation are exactly how to prove a prompt or pipeline change helps. For **APCCS** it names **skill packs** (the `AGENTS.md`/runbook/Superpowers layer), a **telemetry-based cost meter** for the child-panel caps, and a **self-filed bug** loop.
- **Where it runs:** nowhere as code — it is a write-up of Uber's internal stack. The **ideas run on any lane**: the eval split, ablation and cost accounting need only prompts, a judge and a hook, so they fit GitHub Actions, a free server, or the phone. Code Mode's idea (replace chatty tool loops with one script read) is directly portable to a free local script.
- **Verified source:** quotes above, from the official page, checked 2026-12-10 (article dated 2026-11-23).
- **Licence:** **no licence, no code.** It is a copyrighted blog post; the prose and images are Uber's, so **do not copy text**. The *methods* are unpatented technique and can be re-implemented freely. Treat it like the darwin-router "no licence" case: copy the idea, not the asset.
- **Stable or alpha:** not a package, so version/stars are moot. The article is current and its claims are internally sourced (telemetry, ablation). Uber itself calls the remaining work "the open problem", so treat the "what's next" items as unproven.
- **Adds something:** yes, four things we do not have in one place: the **5/80/15 eval split**, **trajectory eval**, **blind-judge ablation**, and **per-invocation cost from live telemetry**. We have per-step certification bars (#229) and static cost models (`CASELAW_COST_2026-12.md`), but not a repeatable "did this skill/prompt change actually help, and at what cost?" harness.

**Verdict: WIN — copy the playbook.** Copy these concrete mechanisms:

- **#229 certification / UCLRCDE:** add a **trajectory** dimension (did the answer use the right search → tap → quote steps in order?) beside the outcome check; score prompt/skill changes with a **blind with-vs-without ablation**; keep the 70–90% "useful but not perfect" norm rather than chasing 100%.
- **UCLRCDE costs (`CASELAW_COST_2026-12.md`, #223):** instrument **cost per invocation from before/after session totals**, so each pipeline step's real cost is measured, not modelled. It makes the "step 5 is 75–90% of the bill" finding checkable per run.
- **APCCS skill packs:** adopt the **three-stage load** (short description always, body on run, files on demand) and the **Domain/Core/Always-on** tiers for our skills, and copy the **`aifx` additive config layering** into how `opencode.json` + `AGENTS.md` compose.
- **APCCS cost caps:** copy **Code Mode** — one deterministic script that reads only the rows it needs, instead of loading 50k–70k tokens of tool definitions — and the **worker-subagent on a cheaper model returning a bounded summary**.
- **APCCS feedback loop:** a **`log-papercut` always-on skill** so a builder files a structured report (tried / expected / actual / fix) when it hits friction, feeding one dashboard grouped by skill. This is the same "builder files its own issue" idea as the harvest/card lanes.

**Competes or complements.** It **complements** `AGENTS.md`/the runbook and the Superpowers skill packs in `TOOLS_2026-12-02_SUMMARY.md`: Superpowers ships the *skills*, Uber supplies the *measurement and governance* they lack. It **complements** the certification suite (#229): #229 certifies a *model per step* with fixed bars and a cross-vendor critic; Uber's harness evaluates a *skill/prompt change* over messy real prompts — the two are different jobs and fit together (fixed bars for go/no-go, trajectory+ablation for iteration). It **complements** `TOOLS_E3_checks-review.md`'s LLM-as-judge material. It does **not compete** with any tool we plan to install; it is a method, not a runtime.

### What we should not copy

- **Do not copy the text or images** — no licence. Re-implement.
- **Do not copy the "100% is suspicious" rule blindly** onto #229: certification bars (catch ≥90% of planted errors, ≤10% false alarms) are deliberate go/no-go gates, not noisy skill evals, so keep the strict bars there and apply the 70–90% norm only to the softer skill/prompt iteration loop.
- **Do not build a 5,000-skill marketplace.** For our scale, the win is the *eval and cost* discipline, not the catalog. Keep the skill set small (the existing Superpowers shortlist).

## What this group changes for the projects

- **UCLRCDE:** add trajectory scoring and blind with/without ablation to the #229 eval harness; measure real cost per pipeline step from session totals to validate `CASELAW_COST_2026-12.md`.
- **APCCS:** adopt the three-stage skill load and Domain/Core/Always-on tiers for our skill packs; add a `log-papercut` self-filing skill; use Code Mode and a cheap worker-subagent with bounded summaries against the child-panel cost caps.
- **Costs / #192 / #223:** the concrete gain is *measured* per-step cost instead of modelled, and a repeatable test that a prompt/skill change actually lowers cost without lowering quality. None of it replaces the certification numbers until it is run.

## Verification note

Every quote above is from the official Uber engineering page linked beside it, checked on 2026-12-10 (article dated 2026-11-23). No source was run, no account was created, and no paid key was used. The post names no licence; its methods are re-implementable but its text is not, so this file paraphrases and quotes only short snippets. A separate bot run will reopen the source; where the page has changed, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. The draft pull request is opened for you; review it and merge only if you agree. A separate bot run will re-open the source and check every claim.
