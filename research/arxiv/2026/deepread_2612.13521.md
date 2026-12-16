# LoopWriter: Closed-Loop Requirement Learning for Generative Writing via Keypoint Mining and Ontology Evolution

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13521) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13521). Results and release details are author-reported.

### Setup

LoopWriter mines request-specific writing requirements and updates a reusable ontology. Ablations remove the ontology or keypoint guidance to separate the contribution of stored structure from the immediate writing instructions.

### Key numbers

The 4B writer scores 0.871 on WritingBench. Removing the ontology costs 0.023 and removing keypoints costs 0.049 (pp. 5–6). The larger drop makes direct guidance the first component worth testing independently.

### What is released

The authors link <https://github.com/Robot2050/LoopWriter>. The paper gives component ablations and sampling sweeps.

### Limitations the authors admit

Page 5 specifies a benchmark critic scoring request-specific criteria. The temperature sweep on p. 6 spans 0.823–0.868, so decoding choices can move scores by nearly the keypoint effect.

### Exact parts we can copy

For the prompt optimizer, freeze sampling settings and compare a plain prompt, a request checklist and a checklist backed by recurring requirements. Blind human reviewers to the variant.
