# T2 tool test: memory, RAG and the brain's own library — 2026-12-12

Issue: someonee12345678-hue/Opencode-#491 (134 tools: 21 rated 3/3, 113 rated 2/3).
Checked firsthand 2026-12-12 by opening each tool's GitHub page: **74 of 134 opened; 60 NOT CHECKED** (browser HTTP 429 rate limit, 1 safety-check read failure — listed at the end; their CSV verdict "skip" means no evidence, not a quality judgement). **Installed/run: 0 of 134 — NOT CHECKED** (third-party code is not executed in this environment); every measured number below is repo-reported, labelled as such. Last-commit dates were generally not shown on fetched pages, so `alive` records commit/release counts and marks the date NOT CHECKED. This is a partial result (GRAY), not a pass: recheck the 60 and install/run the shortlist before adopting.

## Main pick
**vshulcz/deja-vu (MIT, 3/3) — use.** The only checked tool that fits all of: Windows (Scoop/winget/zip), Copilot CLI skill plus hooks/MCP, Qwen and Hermes among 53 harnesses, zero LLM calls, one Go binary, SQLite FTS5, optional Ollama/OpenAI-compatible embeddings. Repo-reported: 477-token MCP schema, 18.6 MB binary, 97.2% R@5 LongMemEval-S. Against plain chatbots (ChatGPT/Gemini/DeepSeek/Claude/Muse): they have no durable cross-session, cross-agent local memory on Micah's laptop; deja-vu adds exactly that, offline, at near-zero token cost. Install/run NOT CHECKED.

## Complements (use)
- **grpcer/ownmem** (Apache-2.0, 3/3): deterministic no-model local recall, MCP, token-budgeted delivery with abstention — the retrieval discipline to pair with deja-vu.
- **linellazatin/nanomneme** (MIT, 3/3): small SQLite FTS5 core, offline, CLI + MCP (Hermes listed), JSONL portability.
- **pnmcguire480/cairntir** (MIT): SQLite MCP memory naming Copilot CLI + Qwen Code, budgeted verbatim handoff; Windows NOT CHECKED.
- **gbayerv26/memwall** (MIT) and **yksanjo/agent-memory-scan** (MIT): offline memory-poisoning scanners/quarantine — the guard layer.
- **praneethvardhan11/rag-benchmark** (MIT): BM25/dense/hybrid eval on own files via Ollama/OpenAI base_url — measure before adding rerankers/embeddings.
- Also use-verdict: AxmeAI/axme-code, focaxisdev/deja-vu, juraj-jumic/memdebug, kuitos/opencode-claude-memory, robfromboulder/mini-brain-toolkit, sismax01/GroundCheck, skupriienko/bm25-sieve, writerslogic/warm (Windows NOT CHECKED for several — see CSV).

## Competitors / borrow instead
- Haystack (Apache-2.0, 3/3) and the Neo4j family: mature but heavy for a small Windows controller — borrow pipeline/graph-provenance patterns, not the stack. Neo4j core is GPL-3.0 (flagged, not dropped).
- 28naem-del/mnemosyne, alirng/recall, ang-XWBWZ/Pwiki (no licence found — design only), poudelsubhan/engram (cloud keys, no licence shown): borrow trust lifecycle, git-backed markdown notes, BM25F+RRF hybrid lanes, provenance quarantine cascade — reimplement on SQLite/plain files.
- Verdict counts (134 rows): use 15, borrow idea 54, skip 65 (incl. the 60 NOT CHECKED).

## Ideas to borrow from the rest
Bounded recall packets with abstention; corrections retiring dependent memories; evidence/trust tier per record; as-of replay and bisect blame; write-path admission gates (assay-gate, Apache-2.0); deterministic citation enforcement (memory-kernel); Markdown truth + disposable SQLite index; tamper-evident ledgers and snapshot rollback (memdebug, soulguard); mark-and-sweep memory GC/decay (myelingc — commercial-tier licence flagged); harness-enforced injection doctrine without inject-every-prompt cost. Licence flags in CSV: several no-licence repos (design only), AGPL-3.0 memlineage, GPL-3.0 persistent-memory/neo4j — flagged, never a rejection reason; free path is reimplementing the idea.

## Dependencies and branches
Controller shape: deja-vu (memory) + ownmem/nanomneme-style deterministic recall + memwall/agent-memory-scan guard + rag-benchmark eval, all behind the swappable adapter layer (MCP first; n8n/Hermes are examples only). No paid keys needed for the shortlist; optional Ollama embeddings stay local. Next branches: (1) recheck the 60 NOT CHECKED, (2) install/run deja-vu + ownmem + nanomneme on Windows and measure recall/token cost, (3) ChatGPT critique in #497.

## NOT CHECKED (60, recheck needed)
munch2u-a11y/FP-AMB, neat-technologies/neat, neo4j/neo4j-graphrag-python, OmerBilgin21/persistent-memory, raghavvbiyani/xstitch, samarth1412/Context-Trace, Sardor-M/lumen, shekharmaheshwari/intelligent-search-platform, 2boysfromtown/claude-never-forgets, aamaragones/frankenst-ai, admiralpunk/Provena, aeldarian1/vellum, AHMADALIPARR/sovereign-nexus, BernydotJar/Rag_Abogados_Col, bh3r1th/ragbolt, boolybmc/agent-memory-poison-guard, cainstudio/cain-42-benchmark-memory-sanitizer, chuhaijian/memguard-agent, codebit-hub/RAG-against-the-machine, CSOAI-ORG/memory-poisoning-axis, D0shi-Eng/ANA-ECC, dbbaskette/herald, Debiddo0506/paper-library-kit, DheerajPranav/mnemo-ir, Glucksberg/cristalina-v4, govinargo-labs/cheesedb, goweft/ratine, grimmerk/memsaga, hyxhhh1013/GrainScript, illien-dev/muninn, iluxu/memory-integrity-benchmark, inboxpraveen/relock, Itz-Agasta/kintsugi, JordyZomer/lemmalog, jose-compu/logosdb, LARIkoz/eidetic, lavkaznahara-lgtm/memtrace, lianmatsuo/remcycle, LILFEDE126/BOTTEGA-, mac146/memxray, maddycode5/RAG_implementation, marikeiske/literature-review-agent, mat-mgm/humanist, neuml/txtai, Nodlshire/jitjat-core, olgavasilievaveg-hash/continuum, omerfarooq223/Cairn, OWASP/www-project-agent-memory-guard, pham-canh/amd-web-retrieval-agent, ssmurfgg04-gif/context-m, stardog-union/knowledge-kits, stardog-union/pystardog, stardog-union/stardog-langchain, stardog-union/stardog.js, uncensored-waterford179/mguard, utsavsaxena2004/Synapse, varshith-Git/Valori-Kernel, vmitsaras/raveldex, VrajAshah/RepoSense, WhiteJadeWolf/QueryBoost

AUDIT_LOG_MUSE line: 2026-12-12 for-muse Opencode-#491 T2 partly done — 74/134 opened firsthand, 60 NOT CHECKED (429), 0 installed (NOT CHECKED), draft PR from muse/491.
