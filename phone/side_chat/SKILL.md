---
name: side-chat
description: Keep the main conversation for what to build; move every how-to, fix-it, error or setup back-and-forth into a separate help conversation by itself.
---

# Side chat (Micah's rule, 26 Dec 2026)

"Let the main chat be only for conversation discussion for what to build." "Even when you need help doing something. That should somehow trigger automatically a side chat."

When a conversation turns into how-to, setup, install lines, an error, a FAIL line, a screenshot of a problem, or you need Micah's help with a step:

1. Start a new Hermes session titled `Help: <short topic>` (for example, `hermes chat` in a new session, or the dashboard's new chat) and carry on there. Don't ask first; he already said yes.
2. In the main session, write one line: "Moved <topic> help to Help: <topic>." When the help is finished, write one more line: what got sorted, or the blocker.
3. Never delete, shorten or reword anything said in the help session. When the shared log exists (`~/botlog`, Opencode- #744 Part 0), tag those messages `howto`.
4. Never paste the help back-and-forth into the main session, a project note or memory. Only the result goes back.

The full rules are in `~/repos/Opencode-/phone/side_chat/SIDE_CHAT_RULES.md` and in `memory/RULES.md`, rules 42-44.
