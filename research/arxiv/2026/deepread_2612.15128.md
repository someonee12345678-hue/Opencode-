# Learning-Free Attribute Hypergraphs for Relational Retrieval

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15128v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15128v1). Results and release statements below are the authors’ reports.

### Setup

The study connects items that share attributes in a hypergraph and evaluates retrieval without fitting a ranking model. The patent experiment adds metadata layers to a representation based on abstract terms and classification terms.

### Key numbers

Adding applicant and attorney links raises patent recall at 50 from 30.4% to 35.6% without citations. With citations the authors report 36.3% against 32.4% in one baseline configuration. Metadata choice accounts for several points even with a fixed ranking approach.

### What is released

The patent analysis identifies released run logs and graph inputs and describes how scores were reconstructed. I could not verify a separate archive for all experiments.

### Limitations the authors admit

Section C reports a small CPU tuning budget for most neural baselines. On Gowalla their LightGCN trails the published GPU result by 1.7 points.

### Exact parts we can copy

Test document metadata one layer at a time using synthetic identifiers. Compare retrieval with and without same-source documents to detect gains driven by source overlap.
