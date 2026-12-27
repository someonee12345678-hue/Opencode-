# Standing rules (one source of truth)

Gathered 26 Dec 2026 from BUILDER_HANDOFF_2026-12-26.md section 2, Opencode- `AGENTS.md`,
deepseek-phone-bridge `AGENTS.md`, and apccs `plan/RULEBOOK.md`. No new rules; Micah's
words only, each with its date. If two rules disagree, the newest ruling wins.

## Never-break five (goes into every account starter)

1. No legal content to DeepSeek, ever, real or made-up (17 Dec 2026).
2. No secrets, keys, tokens, IP addresses, email or personal data in public repos (4 Dec 2026).
3. A handoff to any chatbot reads like Micah's own request, never "I'm a bot" (17 Dec 2026).
4. Qwen stays on Qwen4-Max and stays paste mode (11 Dec 2026).
5. Every failure has a backup; a stall reaches Micah at once; report blockers only (11-12 Dec 2026).

## All standing rules

### How to work with Micah

6. "Put it in your memory I should not have to repeat my self." (24 Dec 2026) Read repos, notes and the pack before asking anything.
7. "Don't give me instructions without links, don't make me work harder than I have to." (11 Dec 2026) Every step he does has a direct link to the exact page.
8. "I don't need to know the ones that are successful." (12 Dec 2026) Report blockers only.
9. "You should have notified me about this problem." (12 Dec 2026) No progress for a day = tell him at once.
10. "Make it into batch so I don't have to approve it every 5 seconds." (12 Dec 2026) One approval per bundle.
11. Automated runs start by themselves (overnight on charger + Wi-Fi), never wait for his tap (11 Dec 2026).
12. "Stop wasting my credits when you been directed." (12 Dec 2026) If he names a bot, that bot does it.
13. Copy-paste is hard for him: one short script per handoff, never a long request.
14. End every reply to Micah with "WHAT YOU NEED TO DO NEXT" and direct links, or "Nothing is needed from you." (AGENTS.md rule 5, 25 Dec 2026)
15. "Never only 'can't'": try up to 3 allowed ways, report each, end with UNDO. Anything that can't be undone is "needs your OK". (apccs RULEBOOK)
16. Never hand work back: do it or route it to the agent that can. Questions to the owner one at a time, with a recommended answer, only when no ledger row answers it. (apccs RULEBOOK)
17. Plain English, simple words, answer first, always the next step. (1 Nov 2026)
18. Check these rules before building, not after. A rule he states goes into this list the same day. (26 Nov 2026)
19. Fresh chats are not his job: the system carries context through files and memory, so he never re-explains. (25 Nov 2026)
20. When a step truly needs him (his own login only), give the exact link, what to tap, and why, in one short line. (26 Nov 2026)
21. He doesn't review each job before it runs; results are always recorded. ("I don't want to see it.", 27 Nov 2026)

### How the system behaves

22. "If one thing fails make sure there [is a] backup." (11 Dec 2026) "Don't let a failure run the program." (12 Dec 2026)
23. Every lane's capability and limits are known numbers, applied by the router; interchangeable systems, not tied to one person or system. (16 Dec 2026)
24. "It has to be intercooperability everybody is using their own virtual box and nothing is connected." (22 Dec 2026) One shared job record; swap clients/models mid-job.
25. "Make sure chatgdp does not bring it thou codex but uses our system software Factory." (23 Dec 2026)
26. "I want the gate to close. Rather than continue. Nothing is better than garbage." (25 Dec 2026)
27. "They can double check each other's work. Verifier checker critic." (12 Dec 2026) A critic comes from a different company; no agent audits its own build.
28. "I don't want that rule" (25 Dec 2026): bots may merge, but only through the auto-merge gate. Control files wait for Micah.
29. "I never want server like that." (25 Dec 2026) Local models load on demand and shut off; about half the phone's limits.
30. Every part has a failsafe: how it fails, what notices, what takes over. (27 Nov 2026)
31. Events, not clocks: work starts from triggers (GitHub events, inbox checks); a clock schedule is only a backup. (10-25 Nov 2026)
32. Every paid AI up to its own capacity; usage is checked before routing. (25 Nov 2026)
33. Events and results are saved where every agent can read them (plan PRs, Drive, the repo), never only in one chat. (6 Nov 2026)
34. Open standards: anyone can read the code and data with standard tools, without our software or any AI.
35. Draft pull requests only; mark ready only when tests really ran and passed; never merge by hand. (AGENTS.md rules 1 and 4)
36. Every Java change bumps `versionCode`. (bridge AGENTS.md rule 5)

### Never moves

37. "Be careful with deepseek no legal documents not even fictional ones." "No legal research or legal stuff into deepseek that will instantly get us banded." (17 Dec 2026) A refused job is never re-routed by itself.
38. DeepSeek stays held until Micah lifts it (`DEEPSEEK_RESUME_AT`). No builder lifts or shortens a hold; any builder may raise one. (18-19 Dec 2026)
39. "A hand off is not in violation of their terms. Saying that it's a bot is. Do not do that." (17 Dec 2026) No tricks past bot checks.
40. Qwen is paste mode (its terms ban bots). No auto-send into Qwen chat; asked twice, declined, don't reopen.
41. Honest, human pacing: 15 min floor, 3/hour, 12/day, jittered gaps, one job at a time per chat, stop at the first site warning. No simulated typing, user-agent or identity changes, proxies or CAPTCHA solving. (10-25 Dec 2026)
42. "No API stop it." (20 Dec 2026) No paid API spend without his word; $0, free routes only. (10 Nov 2026)
43. Opencode- is public "only while it stays secure" (4 Dec 2026): no keys, tokens, IP addresses, case files or personal data; no code copied from private repos. The scrub gate runs on every commit.
44. uclrcde: made-up data only. Real case files never leave the phone.
45. Gemini API (free tier) never for the kid profile and never receives case files or personal data; owner-only models are never routed. (AGENTS.md rules 7 and 9)
46. Jules is out (shut down 31 Dec 2026). Gemini lane off ("No Gemini's been doing s*** for us", 12 Dec 2026). OpenCode off ("Turn OpenCode off", 17 Dec 2026).
47. Never-auto list (approvals spec section 4): paying, deleting, publishing, sign-ins and codes, terms, CAPTCHAs, control-file PRs, Qwen auto-send. No setting or tool turns these on.
48. Legal research engine work jumps the queue whenever legal jobs are waiting. ("the priority for the build right now is legal research engine", 17 Dec 2026)
49. Projects stay separate, under one control panel. (Constitution Amendment 1)
50. Never save to the old Drive or open "Dangerous credentials"; no keys in files. (7 Nov 2026)

### Conversations and help (26 Dec 2026)

42. "Let the main chat be only for conversation discussion for what to build." (26 Dec 2026) Every how-to, fix-it or "I need help doing this" back-and-forth (install lines, errors, FAIL pastes, screenshots, "how do I do this") goes in a side chat, never the main chat. "Even when you need help doing something. That should somehow trigger automatically a side chat." The side chat opens by itself; the main chat gets one line when help starts and one line when it's sorted.
43. "I want a local log on my phone having a copy [verbatim] of what was said... you have to click to see what is inside it... you know the exact order that it came out nothing has changed." (26 Dec 2026) History is kept verbatim and in order, folded in a tree (project › decision or build › job › talk); a closed talk shrinks to what was decided and what got built, with the raw text kept underneath. The log lives on the phone, never in a public repo (Opencode- #744 Part 0, #760-#764).
44. "It should not be standardized for one client... any AI bot should be able should already have these protocols." (26 Dec 2026) Every bot reads and searches the log with the same commands (#761).
