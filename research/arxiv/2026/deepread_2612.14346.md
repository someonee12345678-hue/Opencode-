# HomeAsk

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14346) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14346). Measurements and release claims come from the authors.

### Setup

The system aligns ambient sensor sequences with language, retrieves likely activity intervals and checks whether the home can observe the requested behavior before aggregating events.

### Key numbers

Independent raters accepted 76% of question–home pairs when both supported answers and justified refusals counted. The result therefore includes questions for which no activity estimate was possible.

### What is released

The paper supplies worked reports and instructions for handling unobservable concepts. I could not confirm a standalone HomeAsk release.

### Limitations the authors admit

Page 13 says the similarity threshold used held-out labels. A deployment still needs a way to choose it automatically.

### Exact parts we can copy

Give each data source an explicit capability list. Test the same question with one required sensor removed and score correct refusals separately.
