# Hypersphere-Aware Modality Decomposition

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16796) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16796). Measurements and release claims come from the authors.

### Setup

SMDC separates each frozen embedding into a semantic direction and a modality-specific component. It reconstructs the vector with several small tangent-space steps instead of one global shift.

### Key numbers

In Table 1 the first COCO recall-at-one column rises from 38.20 with CLIP to 43.54 with SMDC. For SigLIP2 the corresponding change is 45.50 to 48.07. The starting encoder affects the size of the gain.

### What is released

The authors link [SMDC code](https://github.com/komjii2/SMDC-AAAI27).

### Limitations the authors admit

The authors report no clear semantic pattern by deviation for visual CLIP samples. The target-dataset training setting also limits inference about transfer.

### Exact parts we can copy

Freeze one paired image and caption index. Measure retrieval in both directions by initial deviation and hold out an entire dataset for transfer testing.
