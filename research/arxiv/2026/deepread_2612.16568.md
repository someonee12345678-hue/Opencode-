# Beyond Asset Recurrence

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16568) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16568). Measurements and release claims come from the authors.

### Setup

The study splits repeated assets by whether the next recorded action continues or reverses the previous side. This separates item retrieval from predicting what happens to that item.

### Key numbers

In the five-day cohort 99.70% of targets appeared before, yet 44.85% of the repeats switched side. On p. 4 a stricter target definition drops random precision at ten from .3292 to .0890.

### What is released

The authors link [reproduction code and instructions](https://anonymous.4open.science/r/Beyond-Asset-Recurrence/).

### Limitations the authors admit

Page 6 covers one market, horizon and observation unit. Predictive accuracy does not establish investment value.

### Exact parts we can copy

For a recurring task list, split evaluation into new items, repeats with the same action and repeats with a changed action. Publish each denominator alongside precision.
