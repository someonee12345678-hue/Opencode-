# The Knowledge-Context Protocol for Chemistry

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16751) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16751). Measurements and release claims come from the authors.

### Setup

KCP packages an ontology with search, query and reasoning tools. Nine models answer 440 questions about conjugation and reaction classes, with tool traces checked against required ontology entities.

### Key numbers

The trace analysis reports accuracy of 0.842 when a needed witness identifier appears and 0.453 otherwise. This association could reflect which questions the model already finds easier.

### What is released

Section 5 links [study code and data](https://github.com/schwallergroup/KCP).

### Limitations the authors admit

The evaluation uses questions generated from chemistry ontologies. The authors identify transfer to other domains as an open direction.

### Exact parts we can copy

Require a supporting entity ID for each answer. Hide one required relation in a test copy and check whether the agent abstains or supplies an unsupported conclusion.
