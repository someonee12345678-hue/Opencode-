# B30 android-test — Artemis trial report

Date: 2026-12-26. Batch: Opencode- issue #732, part `android-test`.
Subject: Google's Artemis, https://github.com/google/artemis — turns
plain-language instructions into Android automation over ADB, with an
MCP server. It runs on a computer, not on the phone.

## Licence and requirements (checked firsthand)

- Licence: **Apache License 2.0** (read from the repo's own LICENSE
  file, 2026-12-26) — allows this use.
- Repo facts the same day (via this batch's own link check): 19,752
  stars, last push 2026-10-01, not archived; claim check 83/100 —
  the repo's own words support "turns plain-language instructions
  into Android automation".
- Requirements: Python 3.12+, an Android device or emulator with USB
  debugging (ADB and friends auto-install via `uv`), and one
  vision-capable model key. Its `.env.example` names the providers:
  Gemini/Google, OpenAI, Anthropic, OpenRouter, xAI.

## The trial: STOPPED before running, as the issue instructs

The issue says: use only a key Micah already has as a repository
secret; no new accounts, no purchases, never Gemini; if none of his
existing keys works, stop the part and say which model it would need.

The live emulator trial did **not** run in this batch, for two plain
reasons:

1. **No route to start it from here.** GitHub Actions only runs
   files in `.github/workflows/`. This repository's rule 6 puts new
   workflow files under `runner/` — they are moved into place in a
   reviewed pull request — and the connector Muse builds with
   cannot write `.github/workflows/` at all (403, seen in earlier
   batches). The ready-to-run workflow is in this PR at
   `runner/artemis-trial.yml`: manual dispatch only, emulator on
   ubuntu-latest, three plain-language steps against the AOSP
   Settings app (already on every emulator), wall time echoed at the
   end.
2. **No existing key could be verified.** The tools available to
   this batch cannot list or test a repository's secrets, and keys
   are never requested in chat. So no existing key is *known* to
   work, which is the issue's stop condition.

**Which model it would need:** one vision-capable model key saved as
a repository secret — `ANTHROPIC_API_KEY` (Claude vision) or
`OPENAI_API_KEY` (GPT-4o class). Gemini is excluded by the issue's
own rule, even though Artemis supports it. With one of those secrets
present and the workflow moved into `.github/workflows/`, the trial
is one manual dispatch.

**Not measured (nothing is claimed):** whether the three steps pass,
the wall time, and the Actions minutes used. The emulator job is
capped at 60 minutes in the workflow file; a first real run records
the true numbers in its log.

The three trial steps, as written in the workflow:

1. "Open Settings, find Battery and tell me the current level"
2. "Open Settings, go to About phone and tell me the Android version"
3. "Open Settings, search for Wi-Fi and tell me whether Wi-Fi is on"

Safety lines kept: never run against Micah's own phone (the trial
targets a throwaway CI emulator), and never pointed at the DeepSeek
or Qwen chat sites. The Folder Agent repo was not touched.

## Plan: Artemis on each Folder Agent build, before the phone gate

From the Folder Agent 0.8.8 lesson — a build can be merged, installed
and still fail at the first tap — the check that matters is the tap
layer, and that is exactly what Artemis exercises.

1. When a Folder Agent build's Factory run goes green, its APK is an
   artifact. A dispatch of this trial workflow (extended with the
   APK as an input) installs that APK on the CI emulator instead of
   testing Settings.
2. Plain-language steps for the first-run path that failed by hand:
   "Open Folder Agent. Tap START WATCHING and tell me what the status
   line says." / "Open the MORE menu, tap 'Choose prompts + replies
   folder' and tell me whether a folder picker opened." / "Open the
   Chatbot menu and tell me which chatbots are listed."
3. The run's screenshots and step results attach to the build's PR.
   A step that fails blocks the phone gate: the APK is not offered
   for install until the emulator run passes — built, installable,
   installed, running and visibly working stay separate claims, and
   Artemis covers the last one before a person has to.
4. Cost control: manual dispatch only, one emulator job per build,
   the 60-minute cap stays. This step is for later — it needs the
   same repository secret named above, and the Folder Agent repo
   itself is not changed by this plan.
