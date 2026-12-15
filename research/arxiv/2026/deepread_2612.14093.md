# Living, Governed Agent Memory in PostgreSQL (post-graph-rag) - Continuous-Time Decaying Signals, Concept Overlays, and Self-Auditing Ontologies

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14093) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14093). Results and release details are author-reported.

### Setup

The PostgreSQL memory system weights relations by recency and trust. The diagnostic experiment compares this with also suppressing older source chunks, separating current-state queries from questions about change.

### Key numbers

Relation weighting alone scores 76/78, including 57/58 current-state answers. Suppressing older chunks cuts historical and comparative accuracy from 14/14 to 4/14 (p. 11). The aggregate obscures which requests need old evidence.

### What is released

The authors point to <https://github.com/crajah/post-graph-rag> and give the three-judge protocol and query breakdown.

### Limitations the authors admit

Section 8 flags small samples and single runs. It also calls for session boundaries when using passive salience across topics.

### Exact parts we can copy

Keep prior evidence addressable when a fact changes. Add paired tests asking for the latest value and the difference from the previous value before enabling decay.
