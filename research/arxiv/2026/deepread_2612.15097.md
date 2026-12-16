# WeMM-Embedding-Omni: Pushing the Embedding Frontier Across Modalities, Tasks, and Scales

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15097v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15097v1). Results and release statements below are the authors’ reports.

### Setup

WeMM-Embedding-Omni uses one bi-encoder for text, images, documents, audio and video. The official MMEB-v3 comparison and the additional audio-video experiment use different inputs, which changes what each result can establish.

### Key numbers

The 35B-A3B variant scores 65.4 across 190 MMEB-v3 tasks. Table 3 assigns zero for unsupported modalities. Its 18 video tasks supply sampled frames only. Section 4.2.3 separately evaluates adding sound, so the overall score cannot isolate its contribution.

### What is released

The authors link [code and weights](https://github.com/Tencent/WeMM-Embedding) for a family ranging from 0.9B to 35B-A3B.

### Limitations the authors admit

Table 3 flags baselines with only partial public results and mixes published scores with author evaluations. Model coverage affects the average alongside accuracy.

### Exact parts we can copy

For local embedding comparisons, report supported task counts and a score on the common subset. Compare the same clips with audio present and muted before budgeting for audio processing.
