# Learning to Act from Unified Visual Experience

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13253) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13253). Results and release details are author-reported.

### Setup

The policy takes past execution, demonstrations and depth as visual context. The authors test transfer from VITRA history pretraining to demonstration-conditioned tasks and separately add depth under visual perturbations.

### Key numbers

At 8,000 steps, the pretrained policy succeeds 60% of the time against 44% from scratch. Adding depth moves LIBERO from 93.5% to 95.6% but LIBERO-PLUS from 67.6% to 73.5%. Under noise alone the change is 57.8% to 82.4% (p. 5).

### What is released

The paper describes the visual interface and reports checkpoint, backbone and perturbation comparisons. I could not confirm a separate checkpoint release.

### Limitations the authors admit

Page 5 scopes the transfer test to execution-history pretraining and the depth comparison to benchmark inputs. The gain under noise depends on having another visual channel available.

### Exact parts we can copy

For visual agent evaluations, keep the training budget fixed and remove one input channel at a time. Report early learning speed separately from final performance under noise.
