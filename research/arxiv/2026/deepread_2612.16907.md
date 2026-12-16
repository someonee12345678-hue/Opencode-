# MatScout

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16907) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16907). Measurements and release claims come from the authors.

### Setup

The pipeline separates document discovery, property extraction and repair. Comparing manually supplied sources with search results exposes how much missing evidence limits extraction.

### Key numbers

Across 14 bulk properties, completeness reached 93.5% with manual sources plus repair, 68.5% with search plus repair and 72.0% with GPT-5.6 (p. 9). A targeted repair test recovered five missing properties (p. 11).

### What is released

The paper includes property-level comparisons and a repair ablation. I could not verify an independent corpus release.

### Limitations the authors admit

Page 11 notes that numerical agreement changes with the reference condition. The manually judged retrieval and claim sets still need expansion.

### Exact parts we can copy

Store the unit, method, reference condition and source passage beside every value. Re-run missing fields against a fixed source set before changing retrieval.
