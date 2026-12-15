# Finding and Reading the Right Evidence

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.17191) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.17191). Measurements and release claims come from the authors.

### Setup

Choquet fusion combines lexical and dense retrieval, model relevance and a document prior. For explanatory questions the reader sees six selected sentences again near the question.

### Key numbers

Spotlighting moved correct answers from 14 to 16 of 25 organizer examples and 55 to 59 of 69 held-out explanatory questions. The latter gain covers four answers within the gated subset.

### What is released

The author links [competition source code](https://github.com/Nasser-Alkhulaifi/IEEE-CIS-2026-DSQA) and describes six rejected variants.

### Limitations the authors admit

The arithmetic verifier handles recognized expressions only. Equation 4 excludes apparent unit conversions near powers of ten, leaving those cases unresolved.

### Exact parts we can copy

Freeze retrieval and question types before testing evidence repetition. Report changed answers in both directions and isolate arithmetic edits in a separate run.
