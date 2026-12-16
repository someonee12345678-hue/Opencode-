Goal: continue the research library's abstract tier. Write one card per paper for the next 25 papers, from the abstract only.

Steps:
1. Run `python3 research/library/tools/next_batch.py 25 --tier abstract` and use exactly the 25 papers it prints.
2. For each paper, copy `research/library/CARD_TEMPLATE.md` to `research/library/cards/<arxiv_id>.md` and fill it in **from that paper's row in `research/arxiv/2026/index.csv` only** (title, date, topics, abstract, github_links). Do not open web pages. Set Tier to `abstract`.
3. Evidence and Limits: use only what the abstract says. If the abstract gives no numbers, models or datasets, write "Not in the abstract." Never guess.
4. Deep-read decision: write `deep-read candidate` when the paper directly tests any of these:
   - long multi-turn chats, the model favouring the last message or losing earlier context, instructions or rules fading over a conversation, memory across sessions, retrieval or citation accuracy, or hand-offs between agents;
   - automated program repair or self-repairing builds;
   - coding agents on SWE-bench or a similar benchmark, with pass rates;
   - test generation or verification before merge;
   - sandboxed or containerized agent execution;
   - token or cost efficiency of agent loops;
   - scaling coding agents to many users;
   - programming tools for children or novices;
   - an on-device controller, automatic context pruning, compaction or session rotation, agent supervision, or per-user (per-child) memory and personalization.
   Otherwise write `not a deep-read candidate` with one short reason.
5. Written by: Bot OpenCode, Model opencode/deepseek-v4.1-flash-free, Date the day you write the card.
6. Write all 25 cards first. Then mark them in one shell loop: `python3 research/library/tools/mark.py <arxiv_id> abstract "abstract card written"` for each of the 25.
7. Run `python3 -m unittest discover -s research/library/tests` and confirm it passes.
8. Change only `research/library/cards/` and `research/library/status.csv` (change a test only if a test truly needs fixing, and say why in the PR). Do not commit `library.db`. Open one pull request.

Rules: follow AGENTS.md. Made-up data only; no secrets.
