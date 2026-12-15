# ATLAS for interactive log search

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14245) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14245). Measurements and release claims come from the authors.

### Setup

ATLAS indexes templates to reduce duplicate log hits, reformulates natural-language requests and reranks candidates. TEMPLAR supplies public test cases alongside internal evaluations.

### Key numbers

Page 17 reports different leaders for low-level queries. Gemma18 reaches 0.9746 on NLP Avg and Nomic reaches 0.9370 on IR average precision. Table 21 reports 0.68 s search API latency in the operational setting.

### What is released

The paper documents TEMPLAR construction and operational measurements. I could not confirm public access to internal bundles.

### Limitations the authors admit

Page 6 cautions that public datasets miss some proprietary failure patterns and that larger models add cost.

### Exact parts we can copy

Keep links from each template to raw events. Measure distinct relevant templates in the first ten results, then time the jump to the original event.
