# Paper search list v2 (24 Dec 2026)

Replaces the seven-topic search from 2 December and the topic 8 and 9 words added later. Built from every requirement on file: P1-P12, D1-D18, N1-N43, K1-K62, R1-R32, the legal-engine points of 16 December and H1 (state digest).

## What was wrong with the old search

- **Holes:** it had no words for stale memory, prompt cache, canaries, quotes, clarifying questions, privacy, prompt injection, handoffs or children learning to code.
- **Too loose:** a paper was kept if one word such as "device", "evaluat" or "inference" appeared anywhere. That let in papers on video try-on and cyclones.
- **Too few:** it kept the newest 150 per topic, so January to October is nearly empty.

## How v2 was tested

Checked on the 3,245 papers in the library, using the relevance notes the bots wrote on the cards as the answer key (411 marked directly relevant, 440 marked not relevant; the other 1,794 cards were unclear and left out).

| Cut-off | Relevant papers found | Not-relevant papers let in | Share of kept papers that are relevant |
|---|---|---|---|
| old search | all, by definition | all | 48% |
| score 1 and up | 72% | 21% | 76% |
| score 3 and up | 59% | 12% | 81% |
| score 6 and up | 32% | 3% | 91% |

Limits: the answer key is itself rough (some robot papers are marked relevant). The list was tuned on these same papers, so expect somewhat lower numbers on new ones. It finds only what the abstract says.

## Files

- `keywords_v2.json`: 30 questions, 663 phrases, the requirements each one serves.
- `score_papers.py`: ranks any index file. Plain code, no AI.
- `READ_FIRST.csv`: the best papers per question that we already have and have not read in full.

## Changes from the B18 spot check (24 Dec 2026)

Bundle B18 downloaded all of 2026 with this list (56,696 new papers), ranked
the old and new indexes together, then opened 60 abstracts at random: 30 from
the ranked list and 30 near-miss rejects (score 2 or more, matched a question,
but not in the top 10 for any question; the reject pool held 21,805 papers).

- **Listed sample: 7 of 30 were judged not relevant to their question.**
- **Reject sample: 16 of 30 were judged relevant** to a question they matched.
  With 21,805 papers passing the score floor for 300 slots, most near-miss
  rejects are relevant papers the per-question cap of 10 leaves out; that is
  the cap working, not a scoring error. The fixes below come from the listed
  side, where a wrong keep costs a reading slot.

Phrases removed because the sample showed they clearly pull the wrong sense:

| Phrase | Question | What it pulled instead |
|---|---|---|
| state tracking | Q03 | state-space model architectures; web-navigation state |
| knowledge update, knowledge updates | Q07 | model weight editing |
| knowledge conflict, knowledge conflicts | Q07 | model weight editing |
| evidence conflict, evidence conflicts, conflicting evidence | Q07 | RAG evidence-conflict QA (belongs to Q13/Q14/Q16) |
| fault tolerance, fault-tolerant | Q09 | RL training infrastructure |
| introductory programming | Q25 | university CS1 courses, not children |

Left alone on purpose: Q01's weak "multi-turn" matches (the weak-word rule
working as designed) and Q24's "continual learning" (one borderline sample
only). After these removals the list was ranked once more into READ_NEXT.csv.

## The 30 questions

| | Question | Serves |
|---|---|---|
| Q01 | Does a late message override earlier rules, and what stops it? | P3 D1 D6 |
| Q02 | How long can the context get before quality drops, per model? | D2 D4 K17 |
| Q03 | Can saved state be proven unchanged so an agent stops re-reading? (H1) | N17 K34 H1 |
| Q04 | What does caching save, and what breaks it? | P9 N14 |
| Q05 | How do you cut context without losing facts or rules? | N14 K8 K31 |
| Q06 | How should several AIs share one lasting memory? | S5 D16 K37 K56 |
| Q07 | How is a search index kept current without upkeep? | N36 K38 D11 |
| Q08 | When should a job move to a stronger or cheaper model? | D4 D14 S6 K3 |
| Q09 | How do agents recover from failure instead of stalling? | P10 S2 N1 N21 K24 K34 |
| Q10 | How is quality drift caught early, and when is a drop real? | D5 N13 D3 |
| Q11 | Can one AI reliably check another, and what fools it? | D7 N14 N15 K54 |
| Q12 | Are quotes, citations and numbers really in the source? | P2 D8 D9 K54 |
| Q13 | When should it say "I can't answer"? | D3 D4 D9 |
| Q14 | How is the right passage found in long documents? | P3 P4 D11 |
| Q15 | What works for legal questions, rules in force, and self-represented people? | D8 D10 P2 K51-K54 R29-R32 |
| Q16 | Is the information in a document relevant, slanted or missing? | D10 legal 16 Dec |
| Q17 | What do rules in plain code buy over asking the model? | K4-K6 K36 S4 |
| Q18 | How do instructions get followed, and can rules be shown as patterns? | K39 S5 K8 D6 |
| Q19 | How does hidden text in a page or file hijack a bot, and what contains it? | P10 K42 N33 security |
| Q20 | When do many agents beat one, and how should they coordinate? | S8 N14 K7 K9 |
| Q21 | How do coding agents build, test and repair without supervision? | N16 N20 K19-K22 K36 |
| Q22 | How much does the harness itself cost or add? | N32 N19 S3 N22 |
| Q23 | What runs well on a phone or an ordinary laptop? | P11 D13 K46 K48 K57 |
| Q24 | How is a small model taught from a stronger one, and kept from slipping? | P12 K59 N18 |
| Q25 | How is AI made safe and useful for children learning to build? | N11 N18 K57-K62 |
| Q26 | Does the feature beat a plain chatbot, tested as people really use it? | S7 K18 K36 B1-B5 |
| Q27 | How is private case data hidden while keeping answers good? | D15 P6 K28 K49 |
| Q28 | Which newer model designs remove problems we work around? | K17 diffusion |
| Q29 | How does a research agent find out if it was already done? | K10 K14 K40 research agent |
| Q30 | How much does it help to think longer or try more than once? | D3 D14 S7 |
