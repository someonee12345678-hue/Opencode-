# Towards Training Compact Encoders on Large Language Model Annotated Labels to Check Disclosures in Financial Reports

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14819v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14819v1). Results and release statements below are the authors’ reports.

### Setup

The authors convert a statutory checklist into a matching task over German financial report elements. A model labels complete and partial matches offline. Ten compact encoders then rank duties, with a frequent-duty predictor as a baseline.

### Key numbers

Supervised training with two or three hard negatives reaches sensitivity at five of 0.98–0.99. The limitations section reports that normalizing digits exposes training matches for 12–14% of test elements on a reconstructed split. Exact hashing missed this repetition.

### What is released

Figure 1 describes the labeling pipeline and the paper reports comparisons across encoder configurations. I could not confirm a public archive of the labeled elements.

### Limitations the authors admit

The authors used one run per configuration and split elements within the corpus. Near-identical reports can cross partitions. The target labels come from GPT-4.1, so agreement with professional reviewers remains a separate question.

### Exact parts we can copy

Group synthetic documents by originating template before splitting. Repeat the overlap audit after masking numbers and dates. Compare the encoder to a frequency baseline before interpreting small differences among models.
