# Project: Folder Agent + phone bridge

- **Goal:** Micah's Android app hands work to chat sites (DeepSeek, Qwen, Claude) like
  he typed it himself, with every safety rule enforced inside the app, and turns code
  answers into draft PRs.
- **Repos:** deepseek-phone-bridge (private). Its code never goes into public repos.
- **Allowed lanes:** folder-agent, phone; codex as backup.
- **Sensitive: no** (this public project file only).
- **State:** pipeline works end to end (GitHub issue → bridge.py → app → answer → PR);
  MCP layer 0.9.5 has had no live run yet; door lacks in-app safety checks and a
  whole-answer wait (build steps A1-A6 in the Folder Agent spec, Dec 26 2026).
- **Blockers:** GitHub billing stop blocks checks on the private repo; Qwen jobs held
  because Qwen4-Max is not in Qwen's model list.
- **Never:** no legal content to DeepSeek, ever, real or made-up; DeepSeek stays held
  until Micah lifts it; Qwen stays Qwen4-Max and paste mode; every Java change bumps
  `versionCode`.
- **Updated:** 2026-12-26.
