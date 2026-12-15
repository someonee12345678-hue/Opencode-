# M13 — Local Qwen4 as the last automatic backup in every lane, on any hardware

Research date: 2026-12-12. Every source cited below was opened and read on
2026-12-12 unless it is listed under NOT CHECKED. A search snippet was never
used as evidence.

## Main choice first

**Build the fallback slot around llama.cpp serving one pinned Qwen4 GGUF
behind an OpenAI-compatible endpoint on 127.0.0.1, with our own small
circuit-breaker router in front of every lane. Do not build it around
Ollama, LM Studio, LocalAI, or Jan; use those as install-time helpers and
fit checkers only.**

**And the loud warning that decides everything else: Qwen4 exists, but
today there is exactly one open Qwen4 size, and it is big. On a typical
16 GB laptop, on any normal phone, and on an unknown kids' computer, it
does not fit inside Micah's "about half the device's limits" rule. On
those machines the correct behaviour is a loud, recorded
`NO_QWEN4_FIT` — never a silent switch to Qwen3, a smaller model, or a
cheaper model. The slot stays ready for a smaller Qwen4 size if Qwen
ships one, and for bigger hardware if the machine changes.**

That is the design working as ordered: stay on Qwen4, run at about
half the limits, tell Micah right away when something stalls. A
fallback that quietly becomes a different model, or eats the whole
machine a child needs for school, breaks two rules to satisfy a
third.

Verdict against plain chatbots: **win, high confidence.** ChatGPT,
Gemini, DeepSeek, Claude, and Muse are somebody else's computer and
credits; none can take over by itself, offline, at $0, when credits
run out. A local Qwen4 slot can — on hardware that fits it.

## 1. Qwen4 facts first: what actually exists today

### Existence verdict

**Yes, Qwen4 is real.** Two Qwen4 models are verified from official
pages opened firsthand:

1. **Qwen4-Max** — the flagship, closed weights, reached through Qwen's
   own services. Qwen's official blog post describes a
   2.4-trillion-parameter backbone, 71B activated per token, an extra
   328B of n-gram embedding parameters, native vision, and a
   one-million-token context window. It cannot be downloaded, so it can
   never be the local backup. It matters here only because it proves
   the generation exists and because a hosted Qwen4-Max lane could sit
   *above* the local slot in a fallback chain.
   Source: https://qwen.ai/blog?id=qwen4-max (read 2026-12-12).

2. **Qwen4-35B-A3B** — the one open size. The official model card in
   Qwen's own Hugging Face organisation describes a causal language
   model with a vision encoder, post-trained, compatible with
   Transformers, vLLM, SGLang, and TokenSpeed, with local deployment
   through llama.cpp, Ollama, Unsloth, mlx-vlm, and LiteRT-LM named on
   the card. The card also says "the Qwen4 open model series is now on
   its way," which is a promise of more sizes, not a list of them. No
   other open Qwen4 size is named on any official page opened for this
   item. Anyone selling a "Qwen4-4B" or "Qwen4-27B" download today is
   not Qwen, and the installer must reject it.
   Source: https://huggingface.co/Qwen/Qwen4-35B-A3B (read 2026-12-12).

An official FP8 sibling, Qwen4-35B-A3B-FP8, is linked from Ollama's
Qwen4 page; its own card was NOT CHECKED (see the end), so nothing in
this design depends on it. FP8 is a server format anyway, not a laptop
format.

### The numbers that matter

From the official card, read firsthand:

- **35B parameters in the main model, about 3B activated per token**
  (mixture of experts: 256 experts, 8 routed + 1 shared per token,
  40 layers).
- **Plus 20B of n-gram embedding** (a lookup table of 10,000,000
  bigram/trigram entries at layer 2) **plus a 2B multi-token
  prediction (MTP) module.** Stored total is therefore about **57B
  parameters**, not 35B. This one line explains every confusing file
  size below.
- **Context length 1,048,576 tokens natively.** That is the
  architecture's ceiling, not a laptop setting. Nobody should default
  a fallback lane to 1M context; the cache and prefill time would eat
  the machine. Working contexts of 32K–128K are the realistic band,
  with 65,536 a good default (see the measured run in section 4).
- **Text, image, and video in; text out.** Vision needs a separate
  projector file in GGUF setups. For a text fallback lane, skip the
  projector, save the memory, and say so in the config.
- **Thinking control:** `reasoning_effort` of `xhigh`, `high`
  (default), `low`, or `off`. Qwen warns that lower effort can
  *increase* total time on agentic tasks through failures and retries.
  For fallback triage jobs, `low` or `off`; for small code fixes,
  `high`; `xhigh` only when the job is worth the wait.
- **Licence: Apache 2.0.** Ollama's Qwen4 page and LM Studio's Qwen4
  page both state Apache 2.0, and LM Studio links the licence from the
  official card. No licence problem, no paid gate, free to bundle,
  copy to a USB stick, and install on the kids' computer.
  Sources: https://ollama.com/library/qwen4 and
  https://lmstudio.ai/models/qwen4 (both read 2026-12-12).
- **Tokenizer warning:** the card says the reference tokenizer needs
  `trust_remote_code=True` in Transformers, and the bundled Jinja chat
  template is "backward compatibility only" with possibly different
  token IDs. For our slot this is another reason to use GGUF +
  llama.cpp, where the template travels inside the file and no remote
  code ever runs. Never enable `trust_remote_code` on an unseen
  machine.

### Quantised builds and real sizes

The official weights are BF16 safetensors: about 57B parameters ×
2 bytes ≈ 114 GB, which matches Ollama's listed BF16 tags at 114 GB.
Nobody runs that on a laptop. The usable builds are community GGUF
quantisations of the Apache-2.0 weights, plus Ollama's and LM Studio's
packaged versions:

- **Ollama `qwen4` (default / `35b-a3b` / `35b-a3b-q4_K_M`): 36–37 GB
  download, 1M context listed, text + image.** Ollama lists 8 tags in
  total, all the same single size at different precisions (Q4_K_M,
  NVFP4/MLX at 36 GB, BF16 at 114 GB). There is no small Ollama tag.
  Source: https://ollama.com/library/qwen4 (read 2026-12-12).
- **LM Studio `qwen/qwen4-35b-a3b`: 21.50 GB GGUF download, "at least
  22 GB of RAM" for the smallest Qwen4, with the explicit warning
  that the minimum does not cover a full 1M context.** LM Studio also
  states the key fact plainly: the active parameter count is not the
  memory requirement, and the n-gram table can be offloaded in
  supporting runtimes. Source: https://lmstudio.ai/models/qwen4
  (read 2026-12-12).
- **Unsloth GGUF (the widely used community ladder):** the 4-bit
  UD-Q4_K_XL file is 36.24 GB on disk, of which about 11.5 GB is the
  n-gram table in a separate shard that llama.cpp reads from SSD on
  demand. In a measured run on a 64 GB Apple M5 Pro, resident memory
  stayed at 10.8–13.6 GiB during coding tasks at 65,536 context,
  because the table stayed on disk. That is the single most important
  sizing fact in this whole item: **download size, resident size, and
  the "35B" in the name are three different numbers.**
  Source: https://www.devolute.org/en/insights/open-source/qwen4-35b-local-coding-mac
  (read 2026-12-12; it reports Holon's 2026-12-06 measurements).
  The Unsloth repository page itself was NOT CHECKED firsthand
  (rate-limited, see the end), so exact per-quant file sizes below
  the 4-bit point are treated as estimates to be verified against
  the pinned manifest at install time, never trusted from memory.

Estimated resident memory for the main weights with the n-gram table
left on SSD, by simple arithmetic on 35B main parameters plus cache
and runtime overhead — estimates, to be replaced by measured numbers
from the installer's own probe run:

| Quant level | Approx. resident | Notes |
|---|---|---|
| ~2-bit (IQ2 class) | 10–13 GB | Quality visibly reduced; last resort |
| ~3-bit (IQ3/Q3 class) | 14–18 GB | Workable fallback quality |
| ~4-bit (Q4_K_M / IQ4 class) | 19–25 GB if fully resident; ~11–14 GiB measured when the table streams from SSD and experts are partly offloaded | The sweet spot where it fits |
| 6–8-bit | 30–45 GB | Workstation only; no fallback benefit |
| BF16 / FP8 | 57–114 GB | Server only |

The spread inside each row is real: context length, KV cache
precision, vision projector, MTP on or off, and how much the runtime
offloads all move the number. That is exactly why section 2 probes
instead of guessing.

### Which machines are realistic

Applying Micah's rule as a hard budget — resident memory at most
about half of RAM, at most about half of VRAM, at most half the CPU
cores — the honest table is:

- **Phone (8–16 GB RAM): NO FIT, loud.** Even a 2-bit build wants
  roughly the whole phone. The card names LiteRT-LM as a supported
  engine, but support is not fit. Do not install, do not substitute a
  small non-Qwen4 model and call it the Qwen4 slot. A phone can still
  be a *client* of a Qwen4 slot running on a bigger machine on the
  same network, if Micah ever wants that; it is not itself the slot.
- **Laptop CPU only, 16 GB RAM: NO FIT at half limits.** Budget is
  8 GB; the smallest credible resident size is above that. It might
  physically load a 2-bit build if the rule were ignored — that is
  precisely what the rule forbids. Loud `NO_QWEN4_FIT`, recorded,
  with the numbers that prove it.
- **Laptop CPU only, 32 GB RAM: fits at 2–3 bit.** Budget 16 GB.
  A 3-bit build at 32K–65K context, half the cores, table on SSD.
  Slow but real: this is the smallest honest "brain on a laptop"
  configuration today.
- **Laptop GPU 8–12 GB VRAM + 16–32 GB RAM: fits split.** Half the
  VRAM holds attention, shared expert, and cache; routed experts
  spill to RAM (llama.cpp MoE offload). Workable at 3–4 bit if RAM is
  32 GB; marginal and loud-flagged if RAM is 16 GB.
- **Laptop/desktop GPU 16–24 GB VRAM + 32 GB+ RAM: fits well.**
  4-bit, 65K context, fast enough for real coding help (measured
  evidence in section 4). This is the target machine class.
- **Apple silicon 24 GB unified: borderline.** LM Studio's own floor
  is 22 GB RAM for the smallest build, which already breaks the
  half rule on a 24 GB Mac. Loud marginal; only with Micah's explicit
  say-so, never by default.
- **Apple silicon 48–64 GB unified: fits well.** 4-bit at 65K–131K
  context inside half the memory, per the measured 64 GB run.
- **Kids' unseen computer: assume NO FIT until the probe proves
  otherwise.** Section 5.

If Qwen ships a smaller open Qwen4 size later — the card says the
series is on its way, with no names or dates on any page opened — the
slot design below picks it up by adding one row to the quant ladder.
Until then, no invented sizes, no substitutes.

## 2. Hardware detection and picking the biggest build that fits at half limits

### What to detect, and how

One small probe program, run at install and again at every start,
writing a plain JSON report that Micah (or the log) can read:

- **OS and arch:** platform APIs (`platform` in Python, `uname`,
  Windows version APIs). Decides which binary, which service
  mechanism, which paths.
- **CPU:** core count (physical and logical), model name, instruction
  set (AVX2 / AVX-512 / NEON). Budget = half the physical cores,
  minimum 2, and the thread count is pinned to that budget.
- **RAM:** total and available. Budget = half of total, and the load
  is refused if available memory at start is below the chosen
  build's resident estimate plus headroom.
- **GPU and VRAM:** NVIDIA via `nvidia-smi`, AMD via `rocm-smi`,
  Intel via sysfs/`lspci`, Apple silicon as unified memory
  (VRAM = system RAM, so the half rule applies once, not twice).
  This is the same detection list llmfit documents, and it is the
  right list. Budget = half of VRAM per GPU.
- **Disk:** free space must cover download + table shard + logs with
  room to spare; the n-gram table lives on SSD and is read during
  generation, so a spinning disk or a nearly full disk is a loud
  warning, and flash storage on a phone-class device is a wear and
  heat concern that reinforces the phone NO FIT.
- **Battery and thermals:** plugged in or not, charge percent,
  temperature where the OS exposes it. On Android the platform
  BatteryManager exposes capacity, charging state, health including
  overheat, and plugged source; on desktop, psutil-class libraries
  expose battery and sensors where supported. Where a sensor is
  absent, the probe says `unknown` and the safe default applies
  (treat as battery, treat as warm) rather than assuming the best.
- **Existing runtimes:** is Ollama / LM Studio / Jan already present,
  and is a Qwen4 file already on disk with a matching hash? Reuse
  beats re-download, especially offline.

### Real projects that already do fit decisions

- **llmfit** — the closest thing to a ready-made brain for this
  section. It detects RAM, CPU cores, and GPUs (NVIDIA via
  `nvidia-smi`, AMD via `rocm-smi`, Intel Arc via sysfs/`lspci`,
  Apple silicon unified memory via `system_profiler`), then scores
  models on quality, speed, fit, and context; it walks a quantisation
  hierarchy from Q8_0 down to Q2_K picking the highest quality that
  fits, retries at half context, understands MoE offload run modes
  (GPU / MoE / CPU+GPU / CPU), and can emit JSON for scripts
  (`llmfit recommend --json`, `llmfit --json system`). Its fit
  "sweet spot" is 50–80% of available memory — **we would cap it at
  our 50% budget instead of accepting its sweet spot.** Two cautions:
  its model database is compiled in and may not know Qwen4's
  n-gram-table trick, so its Qwen4 numbers must be checked against
  our measured manifest before trusting them; and it is a picker,
  not a server or a fallback router.
  Source: https://docs.rs/crate/llmfit/0.7.1 (read 2026-12-12).
  Verdict: **toolbox, high confidence** — borrow its detection list
  and JSON shape; do not depend on its database for Qwen4 sizing.
- **Jan** — fit labels done right for humans: every model in its Hub
  shows **Fits / May be slow / Won't fit** based on the machine,
  computed without downloading anything, with quantisations grouped
  Small / Balanced / Large and one marked Recommended. That three-word
  vocabulary is exactly what our installer should print, with our
  half-limits budget behind it. Jan itself is a desktop chat app on
  llama.cpp, not a headless fallback service.
  Source: https://docs.jan.ai/desktop/manage-models (read 2026-12-12).
  Verdict: **toolbox, high confidence** for the labelling pattern;
  **loser** as the serving layer for an unattended brain.
- **LM Studio** — publishes the honest floor (22 GB RAM) and, per its
  model page, GGUF and MLX builds with tool use, vision, and
  reasoning. Its CLI memory estimator was NOT CHECKED firsthand
  (rate-limited), so this design does not rely on it; the probe does
  its own estimate and then verifies with a real load.
  Source: https://lmstudio.ai/models/qwen4 (read 2026-12-12).
  Verdict: **toolbox, medium confidence** — good human installer on a
  machine Micah can see; not the unattended default.
- **Ollama** — one command (`ollama run qwen4`), but the only sizes
  are 36–37 GB and 114 GB, with no small tag and no half-limits
  control. On a big machine it is the fastest path to a working
  endpoint; on the machines this item worries about, it will happily
  try to load a model that eats the machine.
  Source: https://ollama.com/library/qwen4 (read 2026-12-12).
  Verdict: **toolbox, high confidence** for big machines and quick
  tests; **loser** as the auto-installer on unknown hardware.
- **llama.cpp's own fit logic** — the engine can shrink context and
  move layers/experts to CPU to fit device memory. That is useful as
  a safety net under our probe, but its goal is "fit at all," not
  "fit at half," and silent context shrinkage would quietly change
  what the lane can do. Our config therefore pins context, threads,
  GPU layers / MoE offload, and table-on-SSD flags explicitly, and
  treats any engine-side reduction as a loud event in the log.
  (Engine behaviour described from the measured runs and model pages
  opened; the llama.cpp server README itself was NOT CHECKED
  firsthand.) Verdict: **win, high confidence** as the engine;
  its auto-fit is a seatbelt, not the driver.

### The picking rule

1. Compute budgets: RAM/2, VRAM/2 per GPU, cores/2, context target
   65,536 (32,768 on the smallest fitting tier).
2. Walk the Qwen4 quant ladder from best to smallest (4-bit → 3-bit
   → 2-bit). A rung fits only if estimated resident ≤ RAM budget
   **and** the GPU-resident part ≤ VRAM budget **and** disk fits
   **and** a short probe load + 20-token generation succeeds inside
   the budgets with the machine otherwise idle.
3. First fitting rung wins. Record model name, quant, file hashes,
   context, thread count, and the probe numbers in the config and
   the log. The lane's identity is that record; if it changes, that
   is a loud event.
4. **If no rung fits: `NO_QWEN4_FIT`, loud, recorded, with the
   measured budgets and the smallest rung's needs side by side.**
   No substitute model. No "temporary" smaller model. The slot
   reports itself unavailable to the router, jobs that need it wait
   or go to a credited lane, and Micah is told right away through
   the usual stall path. Re-probe on hardware change, on a new
   Qwen4 size appearing in the pinned manifest, or on Micah's order —
   not silently every night.

## 3. Serving it: one endpoint that looks like every other lane

**Choice: llama.cpp server (`llama serve` / `llama-server`), pinned
version, one model, bound to 127.0.0.1 only, OpenAI-compatible
`/v1/chat/completions`, with an API key even on localhost.** Reasons:
it is the engine the GGUF ladder is built for; it supports the
table-on-SSD and MoE-offload flags the sizing depends on; it is a
single binary with no account, no telemetry-by-default account
surface, and no GUI; and every other lane already speaks
OpenAI-compatible HTTP, so the router treats the local slot as just
another lane with a base URL, a model name (`qwen4-local`), and a
health check. The official card names llama.cpp as a supported local
engine, which removes the "unsupported hack" risk.

Alternatives, honestly rated:

- **Ollama:** OpenAI-compatible subset at `localhost:11434/v1`,
  including chat, streaming, JSON mode, vision, tools, and
  reasoning-effort control, per its own docs. Easiest install on a
  known-big machine. But model management is opaque, sizes are
  fixed and huge, and context size needs a Modelfile workaround.
  Source: https://docs.ollama.com/api/openai-compatibility
  (read 2026-12-12). **Toolbox, high confidence.**
- **LocalAI:** an OpenAI/Anthropic-format server with many backends
  and GPU auto-detection. Its repository page was NOT CHECKED
  firsthand (rate-limited), so no claim here depends on it. On
  shape alone it is more machinery than one fallback slot needs:
  galleries, backends, and a web UI are attack and breakage surface
  on an unattended machine. **Toolbox, low-medium confidence** —
  revisit only if the brain grows many local model types.
- **LM Studio / Jan:** human-facing apps. Fine for Micah to poke the
  model; wrong shape for a boot-started, headless, half-limits
  service. **Loser for serving, toolbox for inspection** (Jan's fit
  labels, LM Studio's honest floor), high confidence.

### Start on boot, stop when busy, hot, or on battery

- **Start at login/boot with no admin:** Windows — a per-user Task
  Scheduler task at logon, run only when the user is logged on, no
  highest privileges; macOS — a LaunchAgent in
  `~/Library/LaunchAgents`; Linux — a systemd **user** service
  (`~/.config/systemd/user/`), with lingering only if it is already
  enabled or Micah approves, since boot-before-login is a bigger
  promise than a kids' computer should make silently. Android — no
  Qwen4 slot (NO FIT), so no service; Termux-style background
  daemons are not part of this design. The supervisor (the brain)
  starts the server, waits for `/health` and a 1-token probe, and
  only then marks the slot available. A server that is running but
  not answering is "down," loudly.
- **Idle behaviour:** the model stays loaded only while the slot is
  armed. If no fallback has fired and no job is queued, the
  supervisor may unload after a long idle (freeing the half-budget
  for the human) and reload on demand, accepting the load delay as
  the price. On a dedicated brain laptop, keep it loaded; on a
  shared/kids' machine, unload-when-idle is the safe default.
- **Stop/pause rules, checked before every job and during long
  generations:** on battery below a set charge (default: any
  discharge on a shared machine; below 50% on a dedicated one) —
  finish the current short job, refuse new ones, say why; thermal
  pressure or sustained high temperature — same; human actively
  using the machine (high non-ours CPU/GPU load, or a fullscreen/
  game-class process) — yield: pause between jobs, never fight the
  human for the machine; memory pressure from other apps — refuse
  to load rather than swap the machine to death. Every refusal is a
  named, logged state (`LOCAL_PAUSED_BATTERY`, `LOCAL_PAUSED_HOT`,
  `LOCAL_PAUSED_BUSY`), not a mysterious timeout, and the router
  treats a paused slot exactly like a down lane.
- **Safety defaults:** localhost only, API key required, no vision
  projector unless a job needs images, max output tokens capped per
  job class, thinking effort set per job class, request log kept
  locally with model/quant identity on every line.

## 4. Fallback wiring: detect the dead lane, hand over, hand back

### The router we actually need

The main choice is a **small circuit-breaker router owned by the
brain**, because the rules are ours and unusual: stay on Qwen4, half
limits, loud stalls, $0. Per lane it keeps a state —
`healthy / cooling-down(until) / out-of-credits / down` — and per
job a class (section below). A request goes to the best healthy lane
for its class; failures move the job, not just the request, so a
half-finished multi-step job resumes on the next lane with its
state file, rather than restarting or silently changing model
mid-thought without a record.

Failure detection, in order of trust:

1. **Explicit credit/quota errors** (402-style, "insufficient
   balance," quota-exceeded bodies): lane → `out-of-credits`,
   long cooldown, tell Micah right away, hand the job to the next
   lane immediately. No retries against an empty wallet.
2. **429 rate limit:** honour `Retry-After` if present; short
   cooldown with exponential backoff and jitter; the *job* may
   proceed on the next lane at once if it is time-sensitive, while
   the lane cools. Repeated 429s escalate the cooldown.
3. **Timeouts / 5xx / connection failure:** a small number of
   retries with backoff (they are often transient), then cooldown
   and hand over. A lane that times out mid-generation is not
   retried with the same huge prompt blindly; the job state records
   where it stopped.
4. **Auth errors (401/403):** not a fallback-and-forget event. Hand
   the job over so work continues, but flag loudly: a broken key
   will not heal itself.
5. **Success after cooldown = hand back.** Cooldowns expire; the
   next suitable job probes the recovered lane first (or a cheap
   health call does), and on success the lane returns to `healthy`
   and takes its normal place. Hand-back is automatic and logged;
   jobs already running locally are not yanked mid-job unless their
   class says a stronger lane must redo them (below).

Every hand-over writes one log line: job, from-lane, to-lane,
reason class, and — for the local slot — model + quant identity.
That line is what makes "the backup took over by itself" auditable
instead of folklore.

### What the named routers teach, and their verdicts

- **9Router** — the closest existing shape to Micah's lanes: a local
  OpenAI-compatible proxy with tiered fallback
  (subscription → cheap → free), real-time quota tracking, reset
  countdowns, budget limits that trigger tier switches, and
  automatic switching on quota exhaustion, rate limiting, and
  provider 503s. That quota-and-reset awareness is exactly right
  and our router should copy it. But its tiers are built to fall
  back to *other companies' cheap/free models*, which Micah's
  stay-on-Qwen4 rule forbids for the last slot, and it is a
  dashboard app holding many providers' credentials — a big trust
  surface. Source:
  https://9router.github.io/en/features/smart-routing/
  (read 2026-12-12). Verdict: **toolbox, high confidence** — copy
  the quota tracking and tier logic; do not adopt it as the brain's
  router without a credential-handling review.
- **RouteLLM** — routes each query between a strong and a weak model
  by a learned strong-win probability against a cost threshold,
  calibrated to a target share of strong-model calls; it can serve
  an OpenAI-compatible endpoint and can route to local models.
  Useful idea for *job-class thresholds* (which jobs are worth a
  credited lane at all), but it is a cost optimiser trained on
  preference data, not a failure detector: it does not know a lane
  is out of credits. Its default routers also want an OpenAI key
  for embeddings, which is a silly dependency for an offline slot.
  Source: https://pypi.org/project/routellm/0.2.0/
  (read 2026-12-12). Verdict: **toolbox, medium-high confidence**
  for the threshold idea; **loser** as the fallback mechanism.
- **LiteLLM and OpenRouter fallbacks:** NOT CHECKED firsthand —
  their documentation pages were rate-limited during this research
  and, per the rules, snippets do not count. No design claim above
  depends on them. What must be verified before adopting either:
  exact fallback triggers (does a 402 count? a timeout?), cooldown
  and hand-back behaviour, whether a localhost OpenAI-compatible
  endpoint can be a first-class fallback target, and what
  credentials and telemetry the proxy holds. Until then:
  **toolbox, low confidence, unverified** — our own breaker covers
  the need without them.

### Which jobs the local Qwen4 can do, and which wait

Evidence, from pages opened: on Qwen's release chart Qwen4-35B-A3B
scores DeepSWE v1.1 **61.8** (ahead of the larger Qwen3.8-Flash-Next
at 58.7 and dense Qwen3.8-27B at 42.2) and NL2Repo **51.7**, but
Terminal Bench 4.1 only **21.2** and FrontierCode-AA **16.1**, with
GPQA **86.9**; independent long-horizon terminal results are likewise
weak (13 of 77 strict solves in one public run). In a measured local
run (64 GB M5 Pro, 4-bit, 65K context), it passed 22/24 isolated
coding tasks at about 54 tokens/second decode; on a 24 GB RTX 3090
the same weights passed 24/24 faster, sitting on the VRAM ceiling.
Misses came from output-token caps cutting tool calls, fixed by a
16,384-token output budget. Source:
https://www.devolute.org/en/insights/open-source/qwen4-35b-local-coding-mac
(read 2026-12-12). Read plainly: **strong at bounded repository work,
weak at long unsupervised terminal work, and roughly four in ten
hard agentic tasks still fail.** Quantisation below 4-bit will shave
that further; the 2-bit rung is a triage model, not a builder.

Job classes for the router:

- **Local can finish alone:** wording and rewrites, summaries,
  triage and classification, log/issue sorting, critic checks
  against a written checklist, small code fixes with tests to prove
  them, draft replies and reports, data reshaping. These are
  bounded, checkable, and cheap to redo.
- **Local can start, stronger lane must check:** medium code changes,
  multi-file patches, research drafts, anything whose output will
  be merged, sent, or relied on. Local output is marked
  `local-draft` in the job record; when a credited lane returns, it
  reviews before the job closes. This is the hand-back that matters
  most.
- **Wait for a stronger lane (local may only prepare):** long
  unsupervised terminal/agent runs, architecture and ruling
  decisions, security-sensitive changes, anything irreversible,
  and any job whose context genuinely needs more than the local
  slot's pinned window. Local Qwen4 may gather files, summarise
  state, and write the brief — then the job waits, loudly, instead
  of pretending.

That split is also the answer to "what does this add over plain
chatbots": a chatbot can do the first class when it has credits and
a network. Only the local slot does it at $0, offline, automatically,
at 3 a.m., with its identity in the log.

## 5. The kids' computer: install and run with nobody looking

Assume the machine is unknown, shared, possibly old, possibly
offline, and owned by someone who did not ask for a 36 GB download.
What must be true:

1. **Probe before promises.** The installer first runs the section-2
   probe and prints the Jan-style verdict — **Fits / May be slow /
   Won't fit** — with the numbers. `Won't fit` is a complete,
   successful outcome: nothing is downloaded, nothing is installed
   beyond the probe report, and the report says exactly what would
   have to change (more RAM, a smaller future Qwen4 size) for the
   answer to change. Given today's single big size, expect this to
   be the common result, and treat it as the system protecting the
   kids' machine, not failing.
2. **No admin steps.** Everything lives in the user's own folders:
   per-user install directory, per-user logon task / LaunchAgent /
   systemd user service, localhost-only port, no drivers, no system
   services, no firewall changes. If any step would need admin, the
   installer stops and reports instead of prompting a child for a
   password.
3. **Offline install.** One self-contained bundle (USB stick or a
   single folder copy): pinned llama.cpp binary for the detected
   OS/arch, the one chosen GGUF quant with its table shard, config,
   and a manifest of SHA-256 hashes verified before first run. No
   package manager, no model-hub login, no `trust_remote_code`, no
   phone-home. Updates are a new bundle with a new manifest, applied
   the same way, never a silent background download of tens of
   gigabytes on a metered or shared connection.
4. **Safe defaults.** Half-limits budgets enforced; unload when
   idle; pause on battery, heat, and human use; localhost + API key;
   output and context caps; thinking effort capped; logs local,
   small, and rotated; a single obvious off switch (stop the user
   task / delete the folder) that fully removes it. The slot never
   starts a download, never spends money, and never switches models
   on its own.
5. **Loud, kind failure.** Every refusal names itself in plain words
   in the report Micah sees — no fit, on battery, machine busy,
   disk too full, hash mismatch — with the measured numbers. A
   silent stall on a child's computer is the one unforgivable
   outcome; a clear "not on this machine, and here is why" is a
   fine one.

## Ratings summary (against plain chatbots)

| Pick | Verdict | Confidence | Why |
|---|---|---|---|
| Local Qwen4 slot itself | **win** | high | $0, offline, automatic takeover; no chatbot offers that |
| llama.cpp server as the engine | **win** | high | GGUF ladder, table-on-SSD, MoE offload, single binary |
| Own circuit-breaker router | **win** | high | Encodes stay-on-Qwen4, half limits, loud stalls |
| llmfit (detection/picking ideas) | toolbox | high | Right detection list; database unproven for Qwen4 |
| Jan (fit labels) | toolbox | high | Fits / May be slow / Won't fit, computed pre-download |
| 9Router (quota/tier ideas) | toolbox | high | Quota + reset tracking; wrong last-tier models for our rule |
| RouteLLM (threshold idea) | toolbox | medium-high | Job-class thresholds; not a failure detector |
| Ollama | toolbox | high | Fast on big machines; no small tag, no half-limits control |
| LM Studio | toolbox | medium | Honest floor; human app, estimator unverified here |
| LocalAI | toolbox | low-medium | Unverified here; more machinery than one slot needs |
| LiteLLM / OpenRouter fallbacks | toolbox | low | NOT CHECKED firsthand; verify before any adoption |
| Any silent substitute model | **loser** | high | Breaks the stay-on-Qwen4 rule and hides stalls |
| Qwen4 on a phone / 16 GB laptop at half limits | **loser** | high | Does not fit today; loud NO FIT is the correct result |

Price and licence note, per the rules: nothing above was rejected
for price or terms. Qwen4-35B-A3B is Apache 2.0 and free to bundle;
the tools named are free/open or free-tier for this use; hosted
Qwen4-Max is paid and closed, which is flagged, and it is simply not
a local candidate. The free path is the whole design.

## Sources opened firsthand (all read 2026-12-12)

- Qwen4-Max official post — https://qwen.ai/blog?id=qwen4-max
- Qwen4-35B-A3B official model card — https://huggingface.co/Qwen/Qwen4-35B-A3B
- Ollama Qwen4 library page (sizes, tags, Apache 2.0) — https://ollama.com/library/qwen4
- Ollama OpenAI compatibility docs — https://docs.ollama.com/api/openai-compatibility
- LM Studio Qwen4 page (21.50 GB, 22 GB RAM floor) — https://lmstudio.ai/models/qwen4
- Local coding measurements and benchmark table — https://www.devolute.org/en/insights/open-source/qwen4-35b-local-coding-mac
- llmfit documentation (detection, quant ladder, JSON) — https://docs.rs/crate/llmfit/0.7.1
- Jan model management (fit labels) — https://docs.jan.ai/desktop/manage-models
- 9Router smart routing docs — https://9router.github.io/en/features/smart-routing/
- RouteLLM package page (threshold routing) — https://pypi.org/project/routellm/0.2.0/

## NOT CHECKED, with reasons

- **Unsloth Qwen4 GGUF repository page** — page open was
  rate-limited (HTTP 429 from the reading service). Exact per-quant
  file sizes below 4-bit are therefore estimates in this draft and
  must be pinned from the manifest at build time.
- **LiteLLM fallback documentation, OpenRouter model-fallback
  documentation, LM Studio `lms load` estimator page, LocalAI
  repository** — same rate limit on firsthand open. Their sections
  above are marked unverified and no design claim depends on them.
- **Qwen4-35B-A3B-FP8 official card** — linked from Ollama's page,
  not opened; FP8 is not a laptop format and nothing depends on it.
- **Full Qwen organisation model list** — not enumerated firsthand.
  The "one open size" verdict rests on the official card naming no
  other size and describing the open series as still on its way,
  plus Ollama and LM Studio each listing only the 35B-A3B. If a
  smaller official Qwen4 size exists, the ladder gains a row and
  the NO FIT verdicts must be recomputed — loudly, in the open.
- **llama.cpp server README and fit flags** — described from
  measured runs on opened pages, not from the README itself. Pin
  exact flag names against the chosen llama.cpp version at build
  time.
- **No hardware was run for this item.** All speeds and resident
  sizes are other people's published measurements, attributed
  above, plus labelled arithmetic. The probe-load step in the
  design exists precisely so the real machine replaces these
  numbers with its own before the slot is trusted.
