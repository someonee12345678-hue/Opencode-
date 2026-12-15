# From Exploits to Guidelines: What LLMs Can and Cannot Automate in IoT Threat Intelligence

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.07019v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.07019v1). Results and release statements below are the authors’ reports.

### Setup

The authors separate three questions about 180 guidance documents. Did extraction preserve a recommendation? Did ranking surface it? Did a reviewer agree that it applied specifically? For the retrieval test, a human rated provisions of EN 303 645 against 75 examples before seeing the ranking. The coverage test used a separate selection of judge-positive examples.

### Key numbers

Of 56 examples with an applicable provision, 55 had a match in the combined candidate pools and 41 retained one in the top 100. In §5.2 the two reviewers confirmed specific support in 35 and 23 of 40 examples respectively. Only one cleared the prespecified bar of 32. The model’s 195 positive calls out of 204 therefore cannot establish coverage.

### What is released

The paper links [analysis code](https://github.com/sailab-vienna/exploits-to-guidelines) and a [Zenodo archive](https://doi.org/10.5281/zenodo.23773885). It describes extracted records, labels and model exchanges.

### Limitations the authors admit

Both reviewers knew the judge had accepted the test examples. Broad advice repeatedly split the reviewers on specificity. The catalogue also gives no frequency estimate and the authors evaluated a single model.

### Exact parts we can copy

For UCLRCDE, label applicable clauses before showing rankings. Record whether each survives candidate generation and final selection. Ask two reviewers to distinguish general relevance from direct support and publish both counts before adjudication.
