# Research library

The research library is the memory of all the arXiv research in `research/`.
It keeps one short card per paper and a searchable index, so a long research
effort can keep growing without losing earlier work.

It is plain Python with no extra packages, so it runs on a phone with Termux as
well as on GitHub.

## What is here

- `cards/<arxiv_id>.md` — one card per paper. Each card says what the paper
  claims, the evidence and limits, why it matters to UCLRCDE, APCCS, the prompt
  optimizer and the local model server, its techniques, code links, and who
  wrote it. Start every new card from `CARD_TEMPLATE.md`.
- `status.csv` — one row for every paper in
  `research/arxiv/2026/index.csv`. The tier is `unread`, `abstract`, `deep` or
  `skip`. Every paper starts as `unread`.
- `library.db` — the search index. It is rebuilt automatically and is ignored by
  git, so never edit or commit it.

## Topics 8 and 9

- Topic 8 — Software factory: automated, self-repairing coding pipelines.
- Topic 9 — Offline brain: local controller, project memory and automatic context management.

## Cards in plain words

A card is a short note that saves you from reading the same paper twice. Write
the abstract card first: read only the abstract, fill in the card, and mark the
paper `abstract`. If the card then says `deep-read candidate`, the deep tier
will pick it up later for a full read. Mark a paper `skip` when it is not useful,
with a short reason.

Every card ends with who wrote it (bot and model) and the date, so we always know
where a claim came from.

## Ask a question

```
python3 research/library/tools/ask_library.py "how do I stop context rot?" --k 8
```

The tool rebuilds `library.db` if the cards or the arXiv index changed, then
prints the best matches: title, arXiv link, card path and a two-line snippet.
Use those links when you cite a paper in a report.

## Work through the papers

Show the next 50 unread abstract cards (topic 1 first, then by keyword score):

```
python3 research/library/tools/next_batch.py 50 --tier abstract
```

Show the next papers whose cards say `deep-read candidate`:

```
python3 research/library/tools/next_batch.py 10 --tier deep
```

Mark a paper after you make its card:

```
python3 research/library/tools/mark.py 2612.02448 abstract "abstract card written"
```

Rebuild the index by hand (normally not needed):

```
python3 research/library/tools/build_index.py
```

## Tests

```
python3 -m unittest discover -s research/library/tests -v
```

The tests use only the standard library and made-up sample data.
