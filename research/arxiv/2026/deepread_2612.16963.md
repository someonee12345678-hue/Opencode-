# MedHorizon-SAGE

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16963) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16963). Measurements and release claims come from the authors.

### Setup

A sampler selects evidence units and then frames within each unit. Training first links observations to medical language and then teaches the reader to answer from those findings.

### Key numbers

With uniform 64-frame inputs the curriculum raised accuracy from 35.99% to 45.17%. Holding the reader fixed, sampling raised evidence hit rate from 40.75% to 69.43%. Figure 5 reports accuracy gains of 4.1–10.2 points across three readers.

### What is released

The paper provides curriculum and sampling ablations. I could not confirm a separate release of videos or weights.

### Limitations the authors admit

Accuracy peaks in the 60–80% evidence group for the trained reader. The authors caution that density alone cannot explain answers.

### Exact parts we can copy

On annotated nonclinical videos, log the selected intervals and evidence hits. Score answers conditional on an evidence hit to distinguish sampling failures from reading failures.
