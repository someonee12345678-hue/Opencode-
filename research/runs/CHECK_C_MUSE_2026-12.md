# Run C · Independent cross-check

[All 84 comparisons and commands](CHECK_C_MUSE_2026-12.csv) · [Original results](RUN_C_CODEX_2026-12.csv) · [#534](https://github.com/someonee12345678-hue/Opencode-/issues/534) · [#542](https://github.com/someonee12345678-hue/Opencode-/issues/542) · 2026-12-13 UTC

## The 47 previous failures

**16 checks passed this time**, including 8 narrower reruns. Of the other 31, 26 failed or stopped after setup, 2 stopped in setup and 3 had no local target. The CSV keeps the original results intact and identifies the commands, retries and limits behind each comparison.

| Outcome | Count | Repositories |
| --- | ---: | --- |
| Passing rerun | 8 | deepdive, verascite, evidport, citation-binder, ethresearch-rag, agent-memkit, warrantos, dsh-research-report |
| Narrower check passed | 8 | ThinkWatch-Lite, gobby, loushang, elsium-ai, nextlaw607, ollama, neo4j-graphrag-python, fontes |
| Concrete test or fixture failure | 7 | xstitch, ai-rulebook, international-law-corpus, verifiable-deep-research-harness, free-legal-assist, RegRAG, research-evidence-agent |
| Unresolved test and environment factors | 7 | dromo2, korean-law-mcp, lumen, uae-labour-law-rag, legal-case-research-assistant, txtai, DeepLaw |
| Environment or time limit | 11 | OmniRoute, langfuse, Academic_Guardrail_Agent, flash-1-mini, nanomneme, agenda-intelligence-md, prompt-tower, Verdex, Amber, opencaselaw, molao |
| Platform mismatch | 1 | PhoneClaw |
| Missing runtime configuration | 1 | plano |
| Credentials required | 1 | future-agi |
| No local executable | 3 | ai-rechtshulp-mcp, macau-law-mcp, latam-legal-research-citations-ai |

A successful rerun shows that the listed command can work in this environment. A narrower run leaves the wider suite unresolved. For example, Ollama passed its Go API tests without loading a model. Evidport passed 573 checks with two skips after adding PDF dependencies. WarrantOS passed 767 with ten skips. A concrete failure means an observed assertion, collection defect or missing required fixture. The underlying cause can differ from the first run.

RegRAG’s corpus checks confirmed a missing PDF after the larger run ran out of memory. Free Legal Assist again failed two CLI checks. Verdex could fetch packages but still could not fetch its external font. Timing conditions and incomplete runs remain uncertain on a shared machine.

## The 37 previous passes

All five spot checks confirmed the earlier result. RLM MCP passed 104 tests after pinning MCP below 2. East-West Gate passed 113, AFT Gauntlet passed 19 with 16 subtests, and Spancheck passed 72. Déjà Vu printed its CLI help. The other 32 rows were reviewed for compatibility only in this cross-check. Any overlapping work for the T2–T4 briefs is reported separately.

Windows evidence comes from documentation, release targets and CI configurations. A configured target alone cannot establish a working Windows installation. Five projects show a configurable compatible model endpoint — AI-Atomic-Framework, East-West Gate, agentic-rag-verified-citations, opencodex and LexEuropa. Déjà Vu documents an embeddings endpoint. The CSV distinguishes client settings from proxy servers and native Ollama routes. An unverified setting or an absent reference leaves support open.

Codex used temporary Linux sandboxes with public network access during setup and checks, the package managers’ default handling of install scripts and a budget of about ten minutes per tool, without credentials or accounts. Timings include download and retries and exclude queue time. Windows execution and live provider calls remain untested.
