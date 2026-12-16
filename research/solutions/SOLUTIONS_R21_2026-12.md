# R21 — Token cost: harness overhead, bulk reader, other coding agents

Bundle: Opencode- issue #462, bundle B3 item 2 (old #418)
Date read for every source below: 2026-12-12
Method: every cited link opened firsthand via browser.search + browser.open,
or verified via the GitHub API (licence, stars, pushed_at) on 2026-12-12.
Nothing below is guessed. Where a page could not be opened or a number
could not be verified firsthand, it is marked NOT CHECKED with the reason.
Paid/licence flags are named, with the free path beside them.
Verdicts are win / toolbox / loser versus plain chatbots, with confidence.

## Short answer

- The harness, not the model, is often the bill. Holding the model fixed, HarnessTax (arXiv:2612.05657,
  submitted 2026-12-03, page exists and was read firsthand) found cost gaps in most same-model
  comparisons and success gaps in almost none. Median harness tax 1.33x, up to 5.1x where success was
  similar (secondary summaries of the paper, read 2026-12-12).
- A four-tool harness (Pi: read/write/edit/bash, system prompt + tool definitions under 1,000 tokens by
  design) sat on the cost-success Pareto frontier on every benchmark in that study.
- Sub-agents are the single most expensive switch measured: enabling subagents in Codex raised cost 3.0x
  on Terminal-Bench 2.0 with no success improvement (HarnessTax abstract, read firsthand).
- The bulk-reader pattern is real and replicated: Spotify reported ~90% mean saving on delegated file
  reads; an independent reproduction got 85.7% on files of 350+ lines. It does not delegate editing or
  reasoning.
- Prompt caching is now near-90% read discount on most paid providers, 50% automatic on Groq's GPT-OSS
  models, and implicit on Gemini free-tier models where available. Prefix stability decides the bill, not
  the headline discount.
- Free coding agents can take many Codex jobs today (Pi, mini-swe-agent, aider, OpenCode, Cline, Qwen
  Code, Goose, Crush, OpenHands), but the free *model* behind them, not the harness, is the quality
  ceiling. SWE-bench Verified numbers quoted by projects are almost all with paid frontier models;
  free-model scores are mostly NOT CHECKED / unpublished.

## Q1. Measured harness overhead

### HarnessTax — claim checked, page exists

- Source: https://arxiv.org/abs/2612.05657 — read 2026-12-12.
- Title: "HarnessTax: How Much Does the Harness Matter for Coding Agents?" Authors: Melissa Z. Pan, Shuo
  Yang, Negar Arabzadeh, Wei-Lin Chiang, Ion Stoica, Matei Zaharia. Submitted 3 Dec 2026. Licence icon:
  CC BY 4.0.
- Design (abstract, firsthand): eight models in three production harnesses (Claude Code, Codex, Pi) on
  four benchmarks: SWE-bench Lite, Terminal-Bench 2.0 and 4.0, Terminal-Bench Science 0.1.
- Headline (abstract, firsthand): for a fixed model, harness has little effect on success rate but a much
  larger effect on cost. Claude Fable 5 on Terminal-Bench 4.0: Claude Code costs 2.1x Pi, no
  statistically detectable success gap. Pi, with only four tools, is on the cost-success Pareto frontier
  on every benchmark.
- Mechanism (abstract, firsthand): "Much of the extra cost comes from the system prompt, tool
  definitions, and accumulated context that the harness re-sends with every model call, including
  definitions of tools the model never calls."
- Sub-agents (abstract, firsthand): "Enabling subagents in Codex ... increases the cost by 3.0x on
  Terminal-Bench 2.0 without improving the success rate."
- Extra numbers from secondary summaries read 2026-12-12 (i10x.ai, explainx.ai, max.nardit.com — treat as
  summaries, not the paper): cost gaps detectable in 51 of 72 same-model comparisons, success gaps in 2
  of 72, none surviving correction; median tax 1.33x, max 5.1x (Claude Code vs Pi, GPT-5.6 Luna,
  SWE-bench Lite); Fable 5 TB4.0 per-run $26.26 Claude Code / $23.32 Codex / $12.24 Pi.
- Limits stated by summarists: public benchmarks (contamination possible), 30-63 tasks per cell so a true
  10-point success gap is detected only about half the time; user experience, safety and interactive
  sessions not measured. Full PDF tables: NOT CHECKED — abstract and three independent summaries read;
  PDF not opened line-by-line in this run.
- Verdict: win (as evidence). Confidence: high for direction, medium for exact ratios on Micah's
  workloads.

### Tool-list and system-prompt overhead, measured by proxy

- Source: https://bestagent.dev/claude-code-token-overhead-2026/ — read 2026-12-12, reporting a July 2026
  logging-proxy measurement (Systima) on the same model/machine.
- Claude Code cold start ~33,000 tokens before the user prompt: ~6,500 system prompt, ~24,000
  tool-definition schemas for 27 tools, ~2,000 scaffolding/reminder blocks.
- OpenCode cold start ~7,000 tokens: ~2,000 system prompt, ~4,800 tool schemas for 10 tools, no
  scaffolding. Ratio ~4.7x on first turn.
- Real-world Claude Code start 75,000-85,000 tokens with MCP servers and CLAUDE.md files loaded — over
  40% of a 200k window, every request.
- Cache churn is the leak, not size alone: a stable prefix is written once at 1.25x-2x and read at ~0.1x,
  but Claude Code emitted several request shapes per session and wrote up to 54x more cache-creation
  tokens than OpenCode in one test (53,839 vs 1,003 on one task).
- Whole-task cost is roughly baseline x request count + conversation growth, so a big-baseline harness
  that batches parallel tool calls can converge with a lean serial one. Per-request tax is not whole-task
  tax.
- A second measurement (hammadabbasi.com, search result read 2026-12-12, page NOT CHECKED in full):
  28,000-token Claude Code baseline (2.4k system + 25.6k tool schemas), cut to 5,600 by denying unused
  tools. Consistent direction, different version/config.
- Pi comparison point: system prompt plus all tool definitions below 1,000 tokens (multiple secondary
  sources read 2026-12-12; Pi repo itself verified via GitHub API, README claims NOT CHECKED
  line-by-line).
- Lesson for APCCS/Opencode-: count tools before counting models. Every unused tool definition is re-sent
  on every call, cached at best, rewritten at worst. Progressive disclosure / tool search, project-scoped
  MCP, and lean AGENTS.md are the first cuts.

### Re-sent context and sub-agents

- Every model call re-sends system prompt + tool definitions + all kept conversation/tool outputs until
  compaction. On long tasks cumulative context cost grows roughly with the square of the number of calls
  (HarnessTax summary, read 2026-12-12).
- Each sub-agent starts with its own fresh baseline (system prompt, tool set, instruction files), so
  fan-out multiplies fixed cost. Measured: one task at 121,000 tokens direct ballooned to 513,000 across
  two subagents (~4x) in the Systima measurement reported above.
- That does not make sub-agents useless: they keep bulk reading out of the main context (Q2). It makes
  *reflexive* fan-out expensive. Delegate when work genuinely splits or reading dominates; do not
  delegate a question the main model could answer from one targeted read.
- Solution per blocker: if a harness cannot cap tool outputs, cap them in our own wrapper before they
  enter history, and never re-trim old outputs (re-trimming breaks the cache prefix — see Q3).

### Minimal harnesses with free models

- Pi (earendil-works/pi, MIT, 126,900 stars, pushed 2026-12-12, GitHub API): four tools, <1,000-token
  prompt+tools, 15+ providers including Groq, Cerebras, OpenRouter, Ollama (secondary sources). Free
  path: Pi + Groq/Gemini free tier or local Ollama. Paid flag: optional Earendil hosted layers; core MIT
  per RFC 0015 summary.
- mini-swe-agent (SWE-agent/mini-swe-agent, MIT, 10,527 stars, pushed 2026-12-08): ~100 lines of Python
  agent class, bash only, no tool-calling interface needed, LiteLLM for any model. Claims >74% SWE-bench
  Verified (project claim, model not stated in snippet read — treat as paid-model number, NOT CHECKED for
  free models).
- aider (Aider-AI/aider, Apache-2.0, 50,452 stars, pushed 2026-05-22 — development slowed): repo map
  default 1,024 tokens, architect/editor two-model mode, any LiteLLM provider incl. local. Free path:
  aider + Gemini/Groq free tier or Ollama.
- OpenCode (anomalyco/opencode, MIT, 232,639 stars, pushed 2026-12-12): ~7,000-token cold start measured
  above, 75+ providers, free models included in its gateway (rotating/limited-time per secondary source).
  Paid flag: Zen/Go gateways ($10/mo Go etc.); agent itself free.
- Others in picks below: Cline, Qwen Code, Gemini CLI, Goose, Crush, OpenHands, Kilo Code. All
  bring-your-own-model; none makes a weak free model strong, but lean ones waste less of its context.

## Q2. Bulk-reader pattern

### Who does it, with numbers

- Spotify (primary source read firsthand 2026-12-12):
  https://engineering.atspotify.com/2026/9/portal-by-spotify-cut-my-claude-code-token-usage-by-90 Two
  modes on Gemini 2.5 Flash at temperature 0.2: bulk-reader (answer a focused question from large files,
  structured bullets only) and code-writer (spec + required reference file, code only, written to disk so
  the main model never reads it). Plugin "shunt" enforces routing with two PreToolUse hooks: block
  whole-file Read over 350 lines (configurable SHUNT_MIN_LINES) and block cat/head/tail/less/more on
  large files; targeted offset/limit reads and piped grep pass through.
- Spotify measurement: Java monorepo, four scenarios, tokens the main model reads directly vs summary.
  Mean bulk-read saving ~90%. Code-write unmeasured. Cheap model's cost excluded; not a money figure.
- Independent reproduction (bestagent.dev, read firsthand 2026-12-12): 12 files, 43-678 lines, Claude
  Haiku 4.5 worker, token counts from Claude Code's own usage, control baseline 23,624 tokens. Files
  >=350 lines: 27,597 direct tokens -> 3,939 summary tokens = 85.7% reduction. Delegating all 12 files
  scored worse (73.2%).
- Break-even: summaries have a floor (~610-1,384 tokens in that test, near-flat across file sizes), so
  delegation loses below ~49-87 lines and only wins on tokens above that; latency (~10-30s Spotify,
  19-20s reproduced) is why 350 lines is the sane threshold: ~121 seconds per 1,000 tokens saved at 87
  lines vs ~2.5 at 470+.
- Open-source copies: spotify/portal-ai-plugins (Apache-2.0, 3,558 stars, pushed 2026-10-23, GitHub API)
  — needs a Portal instance, so copy the pattern, not the dependency. yasmanycastillo/model-shunt (MIT, 0
  stars, pushed 2026-09-28) claims a universal version; NOT CHECKED beyond PyPI/search snippet — do not
  adopt unreviewed, reimplement the hook.
- Aider architect/editor is the cousin pattern (strong model proposes, cheap model edits). Worked example
  read 2026-12-12 (routed.sh): cheap editor saves ~40% versus strong editor, but does not beat the strong
  model alone in plain mode, because the editor re-reads files and proposal from scratch. Quality split,
  not a pure cost win.
- Subagent-as-reader measurements (search snippets read 2026-12-12, pages NOT CHECKED in full): one test
  cut orchestrator input 88% (33,791 -> 4,118 tokens), cost/task $0.087 -> $0.020, same 10/10, ~2x
  slower; cheap model alone also 10/10 for $0.004. Another: eight ~22,300-token contracts, $1.08 direct
  vs $0.18-0.20 delegated, break-even ~2,500 tokens/document, cheap-alone 11/13 vs delegated 10/10.

### Reported accuracy / failure modes

- No controlled accuracy percentage for bulk-reader summaries was found in sources read. Spotify is
  explicit about the ceiling instead: summaries do not carry reliable line numbers, so editing still
  needs a direct targeted read (delegated read + edit = paid twice); the worker missed a subtle
  thread-safety bug the main model caught in seconds.
- Rule that follows: bulk reader for lookup ("which functions, what do they call, is this file
  relevant"), never for verdicts ("is this safe, is this correct"). A wrong summary makes the main model
  confidently decide on incomplete information.
- Accuracy guardrails that cost little: require exact names/paths in bullets, forbid guessed line numbers
  (say "direct read needed"), hard-cap summary tokens, temperature low, question written by the expensive
  model, and spot-check one claim per summary with grep.
- Free-model fit: Gemini Flash free tier, Groq GPT-OSS, or a local model can be the reader; the expensive
  model only writes the question and reads ~1k tokens back. That is the cheapest large saving in this
  file.
- Verdict: win. Confidence: high on token saving, medium on accuracy (anecdotal limits, no benchmark
  found).

## Q3. Prompt caching / context reuse on free providers

- Providers compared (Vercel guide read firsthand 2026-12-12): Anthropic explicit cache_control, 90% read
  discount, write 1.25x (5m) / 2x (1h), min prefix 512-4,096 by model; OpenAI GPT-5.6 implicit + explicit
  breakpoints, up to 90%, write 1.25x, 30m, min 1,024; Gemini automatic implicit, ~90% on Vertex,
  explicit caches carry storage fee, min ~4,096 by model; DeepSeek automatic disk-based, ~98% read
  discount, no write premium; Groq fully automatic, ~50%, no premium, ~2h expiry.
- Groq primary docs read firsthand 2026-12-12 (https://console.groq.com/docs/prompt-caching): automatic,
  no code change, no extra fee, 50% discount on cached input, expires after 2 hours without use, exact
  prefix match only, minimum 128-1,024 tokens by model, cached tokens do not count toward rate limits
  (subtracted after processing, so parallel bursts can still hit limits). Supported models listed:
  openai/gpt-oss-20b, openai/gpt-oss-120b, openai/gpt-oss-safeguard-20b only. Free plan limits from
  secondary sources: GPT-OSS 120B 30 req/min, 1,000 req/day, 8,000 tok/min, 200,000 tok/day (read
  2026-12-12, NOT CHECKED on Groq limits page).
- Gemini: implicit caching default-on; secondary pricing summaries read 2026-12-12 list free tier for
  Gemini 4 Hydrogen and Flash family with cached input free on free tier / $0.075 per 1M paid, min prefix
  4,096 on Neon (paid only). Google's own pricing page: NOT CHECKED firsthand in this run — verify before
  budgeting. Explicit context caching on some Flash models carries storage $/1M/hour; avoid explicit
  caches on free tier, rely on implicit.
- OpenRouter: passes provider caching through (reads 0.1x-0.5x, writes free to 2x by provider); free
  models exist ($0 prompt/completion, count varies) but cache behaviour on free routes is NOT CHECKED.
  Sticky routing matters: cache lives on the endpoint that served first.
- The one-line lesson, measured (OpenRouter replay summary read 2026-12-12): a timestamp line at the top
  of the system prompt took a ~260k-token session from 95% cache hit / $0.084 to 0% / $0.658 (7.8x), same
  tokens. Cap each tool result once when it enters history and never touch it again beat compaction in
  that test ($0.054 vs $0.068).
- Design rules for our harnesses: static first (system, tools, rules), dynamic last (timestamp, user,
  question); freeze tool-definition serialisation order; no session IDs in the prefix; log
  cache_read/cache_creation (or cached_tokens) every call; a hit rate under 60% on stable-prefix work is
  a prompt-architecture bug.
- Free-provider reality: caching saves quota/rate-limit headroom more than money when the tier is already
  $0 — Groq cached tokens not counting toward limits is the concrete win. On paid tiers it is the
  difference between harness tax being annoying and being the bill.
- Verdict: win. Confidence: high (primary Groq docs + convergent guides).

## Q4. Free coding agents that can take Codex jobs

- What "take Codex jobs" means here: read an issue, edit a repo, run tests, open a PR, unattended or
  semi-attended, on a free model or free tier. Harness quality is necessary; model quality decides.
- SWE-bench-like evidence, honestly labelled: - mini-swe-agent: >74% SWE-bench Verified claimed by
  project; later leaderboard summaries read 2026-12-12 put mini-SWE-agent v2 at 76.8% (Claude Opus 4.5),
  75.8% (Gemini 3 Flash high), 75.8% (MiniMax M2.5) — paid/strong models, not free tiers. - Qwen Code
  README read firsthand 2026-12-12: 76.40%-77.80% average SWE-bench Verified across seven versions with
  Qwen 3.7 Max (500 tasks, three trials). Paid subscription model; free Qwen OAuth quota ended 2026-04-15
  per secondary source. Harness Apache-2.0, free path is local/third-party model. - OpenHands: ~68-77.6%
  SWE-bench Verified in secondary sources, all with Claude Opus/Sonnet-class paid models. MIT, Docker
  sandbox. - aider: polyglot leaderboard (225 Exercism exercises) GPT-5 high 88.0% at $29.08/run vs
  DeepSeek-V3.2-Exp 74.2% at $1.30 (secondary source, Nov 2025 table). Cheap-model editing is credible;
  free-tier rate limits are the constraint, NOT CHECKED per provider. - SWE-agent (original): 12.47% full
  SWE-bench with GPT-4 Turbo in 2024, ablations show interface matters (18.0% Lite full ACI vs 11.0%
  shell-only). Superseded by mini-swe-agent per maintainers. - Pi / OpenCode / Cline / Goose / Crush /
  Kilo / Gemini CLI: no SWE-bench Verified score with a free model found in sources read. NOT CHECKED =
  not published/found, not zero.
- Gemini CLI warning: free personal-account tier (1,000 req/day) stopped 2026-06-18 per secondary source
  read 2026-12-12, replaced by Antigravity CLI for unpaid users; paid API keys and Code Assist
  Standard/Enterprise still work. Do not build a free route on the old quota without rechecking Google's
  page firsthand.
- Practical ranking for Codex-shaped jobs on free models: 1. mini-swe-agent or Pi for unattended
  issue->patch (lean, scriptable, any LiteLLM/OpenAI-compatible free endpoint, easy to audit). 2. aider
  for supervised edits with repo map + architect/editor split. 3. OpenCode/Cline/Qwen Code when a human
  is in the loop and wants UI, permissions, checkpoints. Heavier baselines, better ergonomics. 4.
  OpenHands when Docker-sandboxed autonomy matters more than tokens.
- Blockers and solutions: free-tier rate limits -> queue jobs, cache prefixes, bulk-read first, one issue
  per run; weak free model -> narrow task, tests as verifier, retry with feedback, escalate only the
  failing step to a stronger model; no permission system (Pi) -> run in a worktree/container with draft
  PRs only, never merge.

## Picks (12)

### 1. earendil-works/pi — win, confidence high
- https://github.com/earendil-works/pi — MIT, 126,900 stars, pushed 2026-12-12 (GitHub API, read 2026-12-12).
- Four tools, <1,000-token prompt+tools, Pareto frontier in HarnessTax. Free path: Groq/Gemini free tier,
  OpenRouter free, local Ollama. Paid flag: optional hosted layers. Blocker: no built-in permissions —
  solution: sandbox/worktree + draft PRs. Beats plain chatbots by acting in the repo at a fraction of a
  fat harness's token cost.

### 2. SWE-agent/mini-swe-agent — win, confidence high
- https://github.com/SWE-agent/mini-swe-agent — MIT, 10,527 stars, pushed 2026-12-08 (GitHub API, read 2026-12-12).
- ~100-line agent, bash only, LiteLLM any model, >74% Verified claimed (paid models). Free path: any free
  endpoint via LiteLLM. Blocker: no UI/guardrails — solution: wrap with our claim/test/PR checks. Best
  copy-the-idea candidate: reimplement the loop in plain reviewable code.

### 3. Aider-AI/aider — win, confidence medium-high
- https://github.com/Aider-AI/aider — Apache-2.0, 50,452 stars, pushed 2026-05-22 (GitHub API, read 2026-12-12). Development slowed.
- Repo map 1,024-token default, architect/editor split, git commits per edit. Free path: free-tier/local
  models. Blocker: stale releases, Python 3.10-3.12 — solution: pin version, or copy repo-map idea.

### 4. anomalyco/opencode — win, confidence high
- https://github.com/anomalyco/opencode — MIT, 232,639 stars, pushed 2026-12-12 (GitHub API, read 2026-12-12).
- ~7k cold start measured vs ~33k Claude Code, 75+ providers, plan/build agents. Paid flag: Zen/Go
  gateways; free path: own free keys/local. Blocker: local server advisories in 2026 (secondary) — update
  often, do not expose the server.

### 5. spotify/portal-ai-plugins (shunt / bulk-reader pattern) — win, confidence high
- https://github.com/spotify/portal-ai-plugins — Apache-2.0, 3,558 stars, pushed 2026-10-23 (GitHub API, read 2026-12-12).
- Pattern proven ~90% / replicated 85.7% on delegated reads. Blocker: needs Portal — solution:
  reimplement hook + bulk-read script against a free Flash/Groq/local reader; 350-line threshold; lookup
  only.

### 6. OpenHands/OpenHands — toolbox, confidence medium-high
- https://github.com/OpenHands/OpenHands — MIT, 95,429 stars, pushed 2026-12-12 (GitHub API, read 2026-12-12).
- Strong autonomous agent, Docker sandbox, high Verified scores with paid models. Heavier harness;
  enterprise dir source-available per secondary source. Free path: self-host + free/local model, accept
  lower success. Use when sandboxing beats token cost.

### 7. cline/cline — toolbox, confidence medium
- https://github.com/cline/cline — Apache-2.0, 72,206 stars, pushed 2026-12-12 (GitHub API, read 2026-12-12).
- Plan/Act, checkpoints, human approval per edit/command, BYO key. Paid flag: ClinePass/credits; free
  path: free provider keys/local. Heavier VS Code harness; good supervised Codex-job substitute, not the
  leanest unattended runner.

### 8. QwenLM/qwen-code — toolbox, confidence medium
- https://github.com/QwenLM/qwen-code — Apache-2.0, 31,327 stars, pushed 2026-12-12; README read
  firsthand 2026-12-12 (76.4-77.8% Verified with Qwen 3.7 Max, paid). Free OAuth quota ended 2026-04-15
  (secondary). Free path: local Ollama/vLLM or other free keys. Blocker: daemon defaults (loopback, no
  token) — set auth, never expose.

### 9. google-gemini/gemini-cli — loser as a free route, confidence medium
- https://github.com/google-gemini/gemini-cli — Apache-2.0, 109,920 stars, pushed 2026-12-12 (GitHub API, read 2026-12-12).
- Harness is fine; the free personal tier it was famous for stopped 2026-06-18 (secondary source; Google
  page NOT CHECKED firsthand). Paid flag: API key / Code Assist. Free path: use Gemini models via
  Pi/aider/OpenCode on free API tier instead of this CLI's old quota.

### 10. aaif-goose/goose — toolbox, confidence medium
- https://github.com/aaif-goose/goose — Apache-2.0, 57,569 stars, pushed 2026-12-11 (GitHub API, read 2026-12-12).
- General MCP-native agent (Block -> AAIF/Linux Foundation), any provider incl. local. MCP tool schemas
  can recreate the harness tax — solution: enable only needed extensions per project.

### 11. charmbracelet/crush — toolbox, confidence medium-low
- https://github.com/charmbracelet/crush — licence NOASSERTION via GitHub API (secondary source says MIT
  + FSL-1.1 trademark; verify LICENSE before reuse), 29,612 stars, pushed 2026-12-12.
- Multi-model, switch mid-session keeping context, LSP context, MCP. Paid flag: Hyper provider; free
  path: Groq/OpenRouter/local keys. No benchmark found: NOT CHECKED.

### 12. microsoft/LLMLingua — toolbox, confidence medium
- https://github.com/microsoft/LLMLingua — MIT, 7,018 stars, pushed 2026-11-30 (GitHub API, read 2026-12-12).
- Prompt compression up to 20x claimed with minimal loss (project README via search, read 2026-12-12);
  LongLLMLingua for RAG. Blocker: compressed text is lossy and hard to audit — solution: use only on bulk
  context, never on rules/code that must be exact; prefer bulk-reader + repo map first. Plain chatbots
  win on exactness.

- Also verified, not picked: SWE-agent/SWE-agent (MIT, 20,971 stars, superseded by mini),
  Kilo-Org/kilocode (MIT, 28,293 stars, Cline/Roo successor, heavier UI harness),
  yasmanycastillo/model-shunt (MIT, 0 stars, unreviewed — copy idea only).

## NOT CHECKED list

- HarnessTax full PDF tables/appendices: NOT CHECKED (abstract + three summaries read). Ratios beyond the
  abstract are summary-sourced.
- Google Gemini pricing/free-tier page firsthand: NOT CHECKED.
- Groq free-plan rate-limit page firsthand: NOT CHECKED.
- Free-model SWE-bench scores for Pi/OpenCode/Cline/Goose/Crush/Kilo: NOT CHECKED — none found in sources
  read.
- Bulk-reader summary accuracy benchmark: NOT CHECKED — none found; only Spotify's stated limits and
  small reproductions.
- Crush LICENSE file firsthand: NOT CHECKED (API NOASSERTION).
- Pi README claims firsthand: NOT CHECKED line-by-line (repo verified via API; <1,000-token claim from
  multiple secondary sources).


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[aaif-goose/goose](https://github.com/aaif-goose/goose/commit/c9605c738564da7cdf2c4409a01faefa4587a08c) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[Aider-AI/aider](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c) | last commit: 2026-05-22 | stable | Apache-2.0 | Independent local prototype
[anomalyco/opencode](https://github.com/anomalyco/opencode/commit/4e97712e1cc135002f861dbcff9dfd75ebedb836) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[charmbracelet/crush](https://github.com/charmbracelet/crush/commit/e814c9858408bb3ed87e7885bb8a1715cefdd649) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[cline/cline](https://github.com/cline/cline/commit/df56020eed56a6f375e39f04746968d41d0b4df6) | last commit: 2026-12-13 | stable | Apache-2.0 | Independent local prototype
[earendil-works/pi](https://github.com/earendil-works/pi/commit/f3c297dedc632de392c49b2f826fe0f0c6408255) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[google-gemini/gemini-cli](https://github.com/google-gemini/gemini-cli/commit/a9b6c75ccb3c6ebed5c5118d290657dccf10a2fe) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[microsoft/LLMLingua](https://github.com/microsoft/LLMLingua/commit/2c6af3f84b9a8f85d6b0903ec13dbed26b7dccf8) | last commit: 2026-11-24 | stable | MIT | Independent local prototype
[OpenHands/OpenHands](https://github.com/OpenHands/OpenHands/commit/484c5984b6c58ddf3ba132a4c525bb4356ebcbe0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[QwenLM/qwen-code](https://github.com/QwenLM/qwen-code/commit/5091f3fd2d7c4feb563bf6c70e651a03f5e561c9) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[spotify/portal-ai-plugins](https://github.com/spotify/portal-ai-plugins/commit/85ce28d091385c90ce1acf883603d848560aea52) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent/commit/04d809ceab9df28f9adaed044884180159172930) | last commit: 2026-09-03 | stable | MIT | Independent local prototype

## Build first — three picks

1. Bulk-reader hook + reader script (pick 5 pattern, free Flash/Groq/ local reader, 350-line threshold,
lookup-only, capped summaries). Ties map rows N19, N22 and apccs #424, #425 as named in the task:
cheapest token cut, no new harness, measurable in one week.
2. Lean runner in the Pi / mini-swe-agent shape (picks 1-2): four tools or bash-only, <1,000-token
prefix, static-first cache-stable prompt, draft PRs, tests as verifier, free model first with escalation
only on failure. Ties map rows N31, N32 and apccs #427 as named.
3. Cache-and-cost meter (Q3 rules): log cached/read/write tokens, tool count, baseline size and sub-agent
fan-out per job; alert on prefix churn and unused tools. Ties apccs #429/#415 as named. Without this
meter, harness tax stays invisible and every other saving is a guess.

Plain-chatbot baseline note: a chatbot with pasted files has near-zero
harness tax and full human control, and still wins for one-off questions
and exact-text work. Every win above wins by acting in the repo,
enforcing routing, or not re-sending context — not by being a chatbot
with more tools.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Measure how much of the budget is spent before the task

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
earendil-works/pi | N19;N22;N31;N32 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Aider-AI/aider | N19;N22 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
spotify/portal-ai-plugins | N19;N22 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
microsoft/LLMLingua | N19;N22 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Fit a fixed patch task into a short input budget

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
SWE-agent/mini-swe-agent | N31;N32 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anomalyco/opencode | N31;N32 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OpenHands/OpenHands | N31 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cline/cline | N31 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
QwenLM/qwen-code | N31 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aaif-goose/goose | N31 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
charmbracelet/crush | N31 | Chat can propose steps from pasted text but cannot meter hidden overhead. | More correct completions | Omitted context | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
