# B9 L1 — Laptop brain (kids' Windows laptop, offline-first)
Date checked: 2026-12-12. Research only; no third-party code run.

## Verdict
- **Win, with one hard blocker** vs plain cloud chatbots: privacy, offline
  continuity and per-child plain words are things a chatbot tab cannot do.
  Confidence: medium-high on design, low on today's model fit (below).
- Builds on merged B1 PR#467, B3 PR#469, R16 PR#392, free providers PR#466 —
  **NOT CHECKED** this run (not re-read); not redone. What changes now:
  brain = laptop (not phone/cloud), phone = separate Micah-only assistant,
  panel = controller (see C1). So routing, profiles and takeover move
  on-device; cloud becomes an optional helper, never the memory holder.

## Qwen4 — verified firsthand, and the catch
- Qwen4 **exists**. Official card `Qwen/Qwen4-35B-A3B` on Hugging Face:
  35B params, 3B activated, plus 20B n-gram embedding and 2B MTP, vision
  encoder, 1,048,576-token native context, MTP updated 2026-12-07, local
  engines listed: llama.cpp, ollama, unsloth, mlx-vlm, LiteRT-LM.
  https://huggingface.co/Qwen/Qwen4-35B-A3B?inference_api=true&inference_provider=primeintellect (2026-12-12)
- FP8 sibling card lists `license: apache-2.0` (free, commercial OK).
  https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8/blob/4d35041fcd017a5608bd83bb65388757919d029c/README.md (2026-12-12)
- **Blocker:** that is the only open size found; no small Qwen4 (4B/8B)
  was verified. 35B+20B at BF16 is ~110 GB; even 4-bit GGUF is roughly
  25–35 GB with embeddings — too big/slow for a typical kids' laptop and
  impossible on a phone. Secondary reports agree only Max (closed API)
  and 35B-A3B are out; treat smaller sizes as unannounced.
  https://glm5.app/blog/qwen4-release-date (2026-12-12, secondary)
- **Solution, no silent substitution:** design model-agnostic around a
  local OpenAI-compatible endpoint (`/v1/chat/completions`, `/v1/models`).
  Config names the exact model id; UI always shows it. Ship when a small
  Qwen4 lands, or Micah explicitly approves a named smaller stand-in —
  labelled as that model, never called Qwen4. Adapter spec: A1.

## Hardware detection (Windows, first run + weekly)
Plain code, no AI needed: read RAM, free disk, CPU cores/AVX2, GPU/VRAM
(DXGI), battery/AC, Windows build via Win32/PowerShell CIM queries.
Output a tier, in plain words to the child/parent:
- Tier A (≥32 GB RAM or ≥12 GB VRAM): quantized 35B trial, capped context.
- Tier B (16 GB): small-model slot only; 35B refused with reason shown.
- Tier C (<16 GB / low disk): helper mode — local rules, search of own
  files, queue hard jobs for panel/cloud; never fake an answer.
Re-check before every model download; downloads are resumable, hash-checked,
size shown first, parent approval required. Context capped (e.g. 8–32k)
despite 1M native — KV cache, not weights, is the usual laptop killer.

## One profile per child
- Separate Windows-user-mapped folders, encrypted at rest (DPAPI key per
  user), each: name/avatar, reading level, interests, projects, chat
  history, "words I know", allowed tools, bedtime/quiet hours.
- Profile data **never leaves the laptop**: no sync, no telemetry, no
  cloud prompts containing profile fields. Cloud helper (if enabled by
  parent) receives only the current question, stripped, with a visible
  "this will be sent" preview. Gemini free tier never for kid profile;
  owner-only models never in kid routes; legal never to DeepSeek.
- Not a censor: no topic blocklist beyond OS/parent safety settings.
  Instead: explain, offer safer wording, show sources, let parent set
  tool permissions (files, web, code-run) per child. Refusals, when the
  model itself makes them, are shown honestly, not disguised.

## Plain-word explanations
System prompt per profile: short sentences, define hard words in brackets,
one idea per line, example from child's interests, end with "want me to
show you in code?" Coding helper mode: explain → small snippet → child
runs it in a sandbox folder → brain reads the error and explains it.
Reading-level dial the child can move; brain mirrors, never talks down.

## Health-keeping (keeps the system running)
Watchdog service checks: model process alive, endpoint answers `/v1/models`,
disk >10% free, RAM pressure, temperature/battery, clock, queue stuck >N min.
Self-heal ladder: restart model → drop context size → drop to smaller
quant → helper mode → plain message "I'm resting, your work is saved".
All state in local SQLite; crash-safe journal so a flat battery loses
nothing. Updates: check weekly, parent approves, keep previous model
until new one passes a 5-question smoke test, then offer delete.

## Credit-out takeover and handback
- Brain tracks cloud helper budget/credits as reported by panel (C1);
  also detects 402/429/timeout itself. On credit-out it **takes over
  itself**: switches route to local, tells child in plain words
  ("Cloud helper is out of turns, I'm doing it here — a bit slower"),
  queues jobs too big for local with honest ETA = "when helper returns".
- Handback: when credits return (panel signal or successful probe),
  finish current local job first, replay queued jobs in order, summarise
  what was done offline. No job runs twice: idempotency key per job (A1).
- Offline is normal, not an error state: full coding help, files, and
  saved knowledge work with Wi-Fi off; web answers marked with fetch date.

## Background service: laptop vs phone
- Laptop: Windows Service (auto-start, delayed) for watchdog+endpoint,
  per-user tray app for UI. Microsoft: services run from boot, trigger-start
  preferred where possible; Task Scheduler for periodic maintenance.
  https://learn.microsoft.com/en-us/windows/win32/services/about-services (2026-12-12)
  https://learn.microsoft.com/en-us/windows/win32/taskschd/about-the-task-scheduler (2026-12-12)
  Service runs as LocalService, binds 127.0.0.1 only, LAN exposure off by
  default (panel pairing in C1 turns it on, token + TLS).
- Phone (Nothing Phone (3), Micah only, separate): Android foreground
  service + WorkManager-style scheduled night jobs; battery/thermal caps,
  charging-only for heavy runs. Same endpoint shape, different profile
  universe — no kid data ever syncs to phone, no phone data to laptop.

## Privacy summary
Local-first, loopback-only, per-child encryption, no telemetry, export/
delete per profile in one click (parent PIN), audit log on-device showing
every outbound call ever made. Free route: Apache-2.0 weights + MIT
llama.cpp/Ollama-class runtime; paid cloud helper optional and flagged.

## NOT CHECKED
B1/B3/R16/PR#466 contents; actual kids' laptop specs; Qwen4 small sizes;
GGUF quant sizes/speed on real hardware; Nothing Phone (3) sustained
thermals. Each needs the device or a named approval, not more web reading.

## Build order (smallest first)
1. Hardware probe + tier report (plain script, testable on any Windows PC).
2. Local endpoint wrapper + profile folders + plain-word prompt pack.
3. Watchdog + journal + helper mode. 4. Takeover/handback state machine
   with fake credit signals. 5. Panel pairing (C1) via adapter (A1).
Each step works alone; model slot stays empty until size blocker clears.
