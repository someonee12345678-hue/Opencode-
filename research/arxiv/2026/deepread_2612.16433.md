# Screenshot or Text Memory for GUI Agents?

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16433) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16433). Measurements and release claims come from the authors.

### Setup

The authors audit whether benchmark steps require remembering a past visual detail. Controlled product probes compare retained images with textual histories when the target is no longer visible.

### Key numbers

On p. 39 product images beat text alone by 60.9 points with a 95% interval of 53.5–72.7, resampling chains and probes. This is a conditional advantage on visual probes, separate from how often benchmarks require them.

### What is released

Page 9 describes public benchmark and model inputs under their respective terms, including previously released MemU-Bench histories.

### Limitations the authors admit

Page 26 excludes DMV-Bench and MemEye because their questions occur after interaction ends. The audit therefore concerns in-task recall.

### Exact parts we can copy

Build paired tasks where two products share the same description but differ visually. Remove the earlier screen and compare text, OCR and cropped image memory.
