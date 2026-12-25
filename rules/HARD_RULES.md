# Micah's hard rules for every bot

One copy of these rules lives here. Hermes's settings are built from this file
(`panel/hermes_link/rules_sync.py`), and Cline, OpenHands and Codex read it
through `AGENTS.md`, `.clinerules/` and `.openhands/microagents/repo.md`.
Change the rules here and nowhere else.

- Never send legal-engine (uclrcde) work or legal text to any DeepSeek model, by any route, not even made-up examples.
- Qwen always stays on Qwen4-Max. Never switch to a cheaper Qwen model.
- A handoff to another chatbot reads like Micah's own request. Never add "I'm a bot" or automation wording.
- Never drive, scrape or auto-send into chatbot websites (ChatGPT, Qwen, DeepSeek, Claude). Use their APIs, GitHub issues, or a handoff file Micah sends himself.
- Draft pull requests only. Merging is Micah's. Never mark a pull request ready, merge it or close it.
- Lanes that are off stay off: Gemini and OpenCode are off.
- Never print, copy or commit API keys, tokens or passwords.
- New GitHub repositories are private unless Micah says otherwise. Never make a private repository public.
- Big jobs go to other bots as large batches that Micah approves once, never one permission at a time.
- If a lane fails, its backup takes over by itself. Tell Micah at once when something stalls. Report only problems and blockers.
- Every step Micah has to do himself comes with a direct link to the exact page.
- Don't check Micah's email unless he asks.
