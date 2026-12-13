# SAHM for Arabic query expansion

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16540) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16540). Measurements and release claims come from the authors.

### Setup

SAHM expands Arabic search terms using semantic relationships, including category information from DBpedia. The evaluation compares retrieval before and after expansion and against other rankers.

### Key numbers

Query 2 moves from 50% to 90% MAP in the p. 18 example. The BM25 comparison on p. 22 reports 94% MAP and 87% mean average recall for that baseline. The single query cannot establish the aggregate gain.

### What is released

Page 5 links the [ARCD input file](https://github.com/husseinmozannar/SOQAL/blob/master/data/arcd-test.json). I could not confirm a separate SAHM implementation.

### Limitations the authors admit

The authors flag scarcity of Arabic semantic resources. Expansion depends on whether those resources cover the intended sense.

### Exact parts we can copy

Log each added term with its source relation. Compare unchanged queries, category expansion alone and full expansion on ambiguous terms, retaining examples where precision falls.
