# Side chat rules (Micah, 26 Dec 2026)

Every bot follows these: Claude, Hermes, Oathbreaker, ChatGPT, the Folder Agent and any new one.

## The rules, his words

- "Let the main chat be only for conversation discussion for what to build."
- "Even when you need help doing something. That should somehow trigger automatically a side chat."
- "I want a local log on my phone having a copy [verbatim] of what was said... you have to click to see what is inside it... you know the exact order that it came out nothing has changed."

## What that means in practice

1. **Main chat = what to build and decisions.** Plans, choices, results, one line per outcome.
2. **Help goes to a side chat, by itself.** Move the talk into a separate help conversation the moment it turns into any of these:
   - "How do I...", "I can't figure out...", "what do I tap"
   - install lines, commands to paste, setup steps
   - an error, a FAIL line, a crash or a screenshot of one
   - a bot needing Micah's help to do a step

   Name the side chat `Help: <short topic>`. Don't ask first, because Micah already said yes.
3. **Two lines in the main chat, no more:** one when help starts ("Moved the Termux install help to Help: Termux install"), and one when it's sorted ("Termux install is done"), or the blocker if it isn't.
4. **Nothing is deleted or reworded.** The side chat stays complete and in order. It's folded under its job in the history tree, and the log keeps it verbatim (Opencode- #744 Part 0). When the help is finished, it shrinks to what was decided and what got built, with the raw text underneath.
5. **Tag it.** When you write to the shared log, tag side chat messages `howto`, so the tree folds them and the AI side skips them unless asked (#763).
6. **Back in the main chat, only the result.** Never paste the help back-and-forth into the main chat or a project note.
