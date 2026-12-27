# Lanes

Generated from `panel/register.json` (pack version 2026-12-26) by `memory/build_starters.py --lanes-md`. Do not hand-edit; regenerate instead.

## On

| Lane | On | Runs by itself | Backup | Uses | Notes |
|---|---|---|---|---|---|
| codex | on | yes | chatgpt | build, review | At its limit; allowance unknown so the router skips it. |
| folder-agent | on | no | codex | handoff files | Phone app; slow; site character limits differ; never for legal content to DeepSeek. |
| chatgpt | on | no | muse | review, research | Woken by standing PR #701; 25 wakes/hour, 600/day. |
| copilot-agent | on | yes | codex | build from GitHub issues | Out of credits until January. |
| factory | on | yes | copilot-agent | public build jobs | Inject the existing factory queue client. |
| qwen-paste | on | no | folder-agent | code | Qwen stays Qwen4-Max; paste mode only; no auto-send. |
| muse | on | no | chatgpt | review | Benched by Micah 26 Dec 2026; build its executor, keep it off. |
| phone | on | yes | codex | night coding, scrape | Use the router backup when a safe failure is reported. |

## Off

webhook-engine, agent-framework, nvidia-minimax, zen-deepseek, groq, opencode-mimo, opencode-nemotron, deepseek-web, claude-web, qwen-web, glm-5.3, phone-qwen3, local-olmo, claude-opus-reference, claude-haiku-reference, gpt-reference, gemini, oathbreaker-glm-5.3, oathbreaker-glm-5.4, oathbreaker-glm-5.3-flash, oathbreaker-kimi-k3.1-pro, oathbreaker-deepseek-v4.1-flash-1214, oathbreaker-deepseek-v4.1-flash-fast, oathbreaker-qwen4-35b, kado-deepseek, zai-glm-5.3-flash, zai-glm-4.7-flash-free, cerebras-free, openrouter-free, sambanova, cloudflare-workers-ai, mistral-experiment, hermes, hermes-backup
