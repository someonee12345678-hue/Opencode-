# Lane limits: what each agent can and can't do (measured, 2–9 Dec 2026)

Micah, 9 Dec: "note what the limitations of these different agents are … engineer around the failures."
Every job is sized and routed by this table **before** it is dispatched. Update it when a run proves a number wrong.

## Cloud lanes (GitHub Actions, OpenCode)

| Lane | Model | Measured | Hard limit | Use it for | Don't use it for |
|---|---|---|---|---|---|
| **Zen** | opencode/deepseek-v4.1-flash-free (DeepSeek) | ~2.5–3 model calls/min; 53–66 calls in 20 min | Daily free cap ("Free usage limit reached", 429); reset time not published | Author lane: fast work that fits ~45 min | Reviewing DeepSeek-web or Zen work (same company) |
| **NVIDIA** | nvidia/minimaxai/minimax-m3.1-flash (MiniMax) | 1–4 min per call under load; 14–20 calls in 35 min; 429s with 2+ runs at once | Time | Reviews of Zen/DeepSeek work (60 min); small author jobs | Big author jobs; more than one run at a time |
| **Groq** | groq/openai/gpt-oss-120b | Every OpenCode request is 9.3–10k tokens | 8,000 tokens/min (413), 200k/day | Nothing in OpenCode (off since #276) | Any OpenCode job or review |
| **Gemini free** | gemini 3.8 Flash | ~20 requests/day (forum reports) | Requests/day | One-shot big-context reads | Agent jobs (30–60 calls each) |

## Chat lanes (phone, Folder Agent)

| Lane | Strength | Limits | Use it for |
|---|---|---|---|
| **DeepSeek web** | Strong code; no per-minute cap; free | App must be open and signed in; it can't run tests (the bridge applies its diff and CI tests it); code targets are limited to apccs, uclrcde, omniguide, corolla-obd and Opencode- (from 0.5.6 / bridge #71); 28 Nov jobs looped in "recovery held"; a dirty checkout on the phone blocks jobs | Builder for code jobs, reviewed by NVIDIA (different company) |
| **Qwen web (Qwen4-Max)** | #6 CodeArena | Qwen's terms ban bots (as quoted in #272); email sign-in only; selectors unproven | Code-only jobs; never case text |
| **Claude web** | Strong | Same app limits as DeepSeek | Reviews of DeepSeek/NVIDIA work |

## Phone (Termux, local model)

| Measured (night bench, 4 Dec, #124) | Qwen3-4B Q4_K_M: prompt 11 tok/s, generation **2.6 tok/s**, sorting 15/20 correct (75%) |
|---|---|
| Good for | Sorting, tagging, short summaries (paper cards): about 1–1.5 min per card, so ~300 cards a night |
| Not good for | Writing code: a 300-line change is ~4,000 tokens, which is 25+ min of typing alone, at 4B quality |

## Plumbing limits (engineered around)

- **GITHUB_TOKEN** PRs don't trigger workflows. The author job starts the PR tests itself (#259).
- **Bots can't push workflow files.** They stage them in `runner/`, and Claude moves them (Micah merges).
- **Claude's issue bodies get a footer.** Exact-body issues (Build-APK) go through phone jobs instead.
- **Claude can't merge its own PRs** (classifier). Micah merges runner and control-file PRs.
- **Runner self-update:** a failed check used to skip that code forever. #281 checks twice.
- **Phone network** drops for 20–40 s about every few minutes. The runner retries.
- **One OpenCode run at a time.** At most 12 queue dispatches a day.

## Dispatch rules (from the table)

1. **Size every job to fit ~45 min on Zen:** about 10 links, or one feature with its tests. Split anything bigger before dispatching.
2. **Author order:** NVIDIA 45 → Zen 60 (#276). Review by the lane that didn't write the work: Zen-written → NVIDIA (60 min); NVIDIA-written → Zen (40 min).
3. **Never run two NVIDIA jobs at once.** One run at a time.
4. **Code that needs no web browsing goes to DeepSeek web first** (free, no cap), with NVIDIA reviewing. Research that needs browsing stays on OpenCode.
5. **Paper cards go to the phone at night** (charging + Wi-Fi) once the night lane exists. They take 35% of cloud run time today.
6. **A failed run is read before it's re-dispatched:** timeout → split the job; 429 → wait and change lane; 413 → don't use that lane.
