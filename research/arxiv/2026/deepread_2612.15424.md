# OmniSyntax: Code as a Unified Multimodal Representation for Agents

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15424v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15424v1). Results and release statements below are the authors’ reports.

### Setup

OmniSyntax asks a reconstructor to encode a multimodal observation as a program before seeing the downstream query. A separate solver reads that representation. Crossing three writers with three readers helps distinguish information lost during reconstruction from errors made while answering.

### Key numbers

On audio-video questions GPT-6-Astra scores 62% reading its own programs and 68% reading Claude Opus 5.5 programs. The native Gemini 4 Argon comparison scores 64%. Table 6 separately holds the robot policy fixed across 24 tasks and substitutes ground-truth code to isolate perception error.

### What is released

The paper provides OmniRead component descriptions in Table 2 and implementation details and task prompts in Appendix B. I could not confirm an external benchmark download from the PDF.

### Limitations the authors admit

Appendix A reports only three agents in the writer and reader roles. Failed calls and context refusals count as errors, so aggregate task accuracy includes service failures.

### Exact parts we can copy

For a handoff benchmark, freeze the question set before generating packets and hide it from the writer. Run each reader on each packet and a human-checked reference. Separate incomplete packets from reader mistakes and failed calls.
