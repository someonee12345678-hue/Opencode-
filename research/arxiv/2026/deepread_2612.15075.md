# Graph-Based Evidence Retrieval and System 1 Decisions for Insurance Question Answering in Persian and English

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15075v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15075v1). Results and release statements below are the authors’ reports.

### Setup

The insurance QA study uses 200 questions per corpus in Persian and English. P1 retrieves ten passages independently. P2 follows reviewed links from five starting passages to clauses and tables. The evaluation separates finding the main passage from retrieving every required piece.

### Key numbers

Complete evidence recall rises from 53.0% to 81.5% in Persian and 32.5% to 60.5% in English despite lower primary passage recall. The English gain of 28 percentage points measures completion of evidence sets, not the increase in correct answers.

### What is released

The paper describes the four pipelines and identifies source documents. I could not confirm a public download of the annotated graphs from the PDF.

### Limitations the authors admit

The discussion points out that expansion also lengthened the prompt. The observed answer gains cannot be attributed solely to following graph links.

### Exact parts we can copy

Build synthetic clause, exception and schedule triples. Hold starting passages and token budget fixed, then compare linked expansion with ordinary additional retrieval. Score complete triples and answer accuracy independently.
