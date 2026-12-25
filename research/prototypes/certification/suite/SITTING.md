# How a sitting works

Added for B25 job 7 (apccs issue #603), spec step 4. The code that enforces
these rules is `tools/sitting.py`; the code that scores a sitting is
`tools/scoring.py`. All data is made up.

## The paper

The model gets the paper only. The paper is the seed items for each step
with every `expected` block removed — that block is the answer key, and the
key is private: it is never shown to a model, never asked for, never guessed
at, and never written into this repository or into an answer file.
`sitting.make_paper(items)` produces the paper for a step. For step 7 the
paper carries each question's own made-up rule and its own statement, and
nothing else: the sitter answers FLAG or OK for each one.

No paper, or any other legal-looking text from this suite, goes to a
DeepSeek-served model, by any route (repository rule 8).

## The answer file

A sitting produces one answer file per model version:

```
answers/<model name>__<model version>__<YYYY-MM-DD>.json
```

The file name carries the model's exact name, its version and the date of
the sitting (characters a file name cannot hold are replaced by `-`), and
the record inside the file carries all three exactly, in its `model`,
`model_version` and `sat_on` fields, alongside the model's answers in
`steps`. `sitting.answer_filename(...)` builds the name,
`sitting.build_answer_record(...)` builds the record, and
`sitting.validate_sitting(record, filename)` refuses a file that does not
follow these rules or that carries an answer key.

## A new version sits again

A model is its provider × model name × prompt version (STANDARD_v0 §0),
and the answer file adds the sitting date. A new version of the model — a
new snapshot, a new prompt version — has to sit again, in a new answer
file, and is certified or not on that sitting alone. An old version's
record says nothing about a new version. A price change is not a new
version: it re-ranks the cost report and does not need a new sitting.

## Who marks, and when

The scorer makes no model call. After a sitting's answer file is in place,
`scoring.evaluate_run(seed_dir, answer_file)` marks it against the key the
sitter never saw, and the bars in `tools/bars.py` decide certification —
for step 7, catching at least 90% of the flags and wrongly flagging at
most 10%.

The first real sitting is not part of the repair job: when the repair has
merged, the suite's owner posts "ready for the paper" on the issue, the
paper (without its answers) is posted, every running lane sits it, and the
answers are marked. Until then every candidate-model number in this suite
is `NOT CHECKED`.
