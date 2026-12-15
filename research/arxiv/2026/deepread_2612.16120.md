# EpiParamAgent: Automating Systematic Reviews of Epidemiological Parameters

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16120) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16120). Results and release details are author-reported.

### Setup

The authors reconstruct published systematic reviews and compare automated screening and parameter extraction against the studies and estimates those reviews report. LEADS provides a second automated baseline.

### Key numbers

For fatality estimates, mean absolute error against the reference is 0.20 versus 9.88 percentage points for COVID-19 and 0.58 versus 4.46 for mpox (p. 7). These are differences in agreement with the selected reviews.

### What is released

The authors link code and evaluation data at <https://github.com/Flesymeb/EpiParamAgent>, including candidate records and reference inclusions (pp. 9–11).

### Limitations the authors admit

Published reviews can omit eligible studies. The disagreement audit on p. 27 illustrates why counting every extra inclusion as an error can penalize useful retrieval.

### Exact parts we can copy

For the library, retain rejected records with reasons. Audit a sample of disagreements before treating the existing bibliography as ground truth.
