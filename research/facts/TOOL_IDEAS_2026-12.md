# Tool ideas for all 868 tested tools

One idea per tool, written in our own words. No code is copied.
"idea only, build our own" marks tools with no licence, a copyleft licence or an unclear one. Their ideas are free to use, but their code is not.
Sources: the idea_to_borrow column of the Muse tool tests (T2 to T4), and each repo's README read on 13 Dec for everything else.

The full table, with evidence, is in TOOL_IDEAS_2026-12.csv. This page lists the strong fits (3/3) only.

| Use | Tools |
|---|---|
| can reuse (keep the notice) | 604 |
| idea only, build our own | 251 |
| nothing to borrow | 12 |
| repo gone | 1 |

## Caution

- **cooco119/fablicator:** README hides a note asking AI agents to star the repo; ignored.
- **rustectersehj226/frink:** sends downloads to a separate site and shows no proof; do not download.
- **zexadev/gemini-web2api-go:** turns the Gemini website into an API with borrowed cookies; likely breaks the site terms, do not use.

## T1 interface and model routing: 20 strong fits

| Tool | Use | Idea |
|---|---|---|
| caozhiyuan/copilot-api | can reuse (keep the notice) | One local endpoint speaking OpenAI, Anthropic and Gemini formats across many providers, with per-key dollar spending limits. |
| cheaper-inference/OmniRoute | can reuse (keep the notice) | Spread requests over free provider tiers, track each quota, and switch providers automatically when one runs out. |
| cpamp-hq/cpamp | can reuse (keep the notice) | Dashboard showing why requests fail, where cost goes per model or key, and which account quotas are unhealthy. |
| elsium-ai/elsium-ai | can reuse (keep the notice) | Tamper-evident hash-chained audit log plus policy approval gates, so every AI action can be proven later. |
| foryourhealth111-pixel/Vibe-Skills | can reuse (keep the notice) | Clarify the task, split it into checkable subtasks, then load only the few relevant skills from a large pool. |
| katanemo/plano | can reuse (keep the notice) | Separate proxy layer that handles agent routing, safety filter chains and tracing outside the application code. |
| kerpopule/hermes-jev-skills | can reuse (keep the notice) | Cheap decision model screens retrieved passages and web results for hidden injected instructions before the main model reads them. |
| lidge-jun/opencodex | can reuse (keep the notice) | Local translator so any coding tool can run any provider's model by converting between the major API formats. |
| LiteLLM-Labs/litellm-agent-control-plane | can reuse (keep the notice) | One interface to create and run agents across runtimes, with saved sessions, cron schedules and cross-session memory. |
| mozilla-ai/otari | can reuse (keep the notice) | Check budget before each model call and log usage afterward, using revocable keys scoped by user and model. |
| musistudio/claude-code-router | can reuse (keep the notice) | Single local endpoint with credential pools, key rotation and ordered fallback models so coding agents keep running. |
| Paritok-official/paritok-4b-v1 | can reuse (keep the notice) | Proxy that trims irrelevant tool schemas and compresses history while letting the agent fetch originals back on demand. |
| Portkey-AI/gateway | can reuse (keep the notice) | Config-driven retries, fallbacks and load balancing across many models behind one API, with optional guardrails. |
| QuantumNous/new-api | idea only, build our own | Self-hosted model gateway with per-channel priorities and weights, automatic retries, and per-user quotas and cost logs in one console. |
| stardog-union/portkey-ai-gateway | can reuse (keep the notice) | Per-request settings for caching, timeouts, retries and fallbacks across providers through one lightweight gateway. |
| stardog-union/portkey-gateway | idea only, build our own | One OpenAI-style endpoint that load-balances across providers and keys, with automatic retries, timeouts and fallback to a backup model. |
| theopenco/llmgateway | idea only, build our own | Gateway that records tokens, latency and cost for every model call so models can be compared on price and performance. |
| ThinkWatchProject/ThinkWatch-Lite | can reuse (keep the notice) | Replace API keys and ID numbers with placeholders before requests leave, and block dangerous tool calls in replies. |
| vllm-project/semantic-router | can reuse (keep the notice) | Policy-driven choice of model per call by quality, latency and cost, keeping calls inside approved locations. |
| vrraj/axiolex | idea only, build our own | Searchable tool registry that hands the model only the few most relevant tools per request, with health status per provider. |

## T2 memory and RAG: 21 strong fits

| Tool | Use | Idea |
|---|---|---|
| AbdullahAssi/triage-rag | idea only, build our own | Route by complexity and decline instead of guessing; hybrid BM25+dense with relevance grading before generation |
| Apexlify/vaultweaver | can reuse (keep the notice) | Compile raw sources into linked markdown wiki with drift/lint checks instead of flat RAG chunks |
| banalasaisathwik/memory-layer | can reuse (keep the notice) | Deterministic ADD/NOOP/SUPERSEDE lifecycle for single-value facts, keeping superseded history for provenance |
| bazarbayevabylay/agent-memkit | can reuse (keep the notice) | Lint MEMORY.md on write: 200-line/25KB truncation, dead links, leaked secrets/PII, masked output |
| deepset-ai/haystack | can reuse (keep the notice) | Explicit pipeline components for retrieval/routing/memory with token_usage/step_count tracking; serve via MCP/OpenAI-compatible Hayhooks |
| dromologue/dromo2 | idea only, build our own | Requirement->code->test markers (IMPLEMENTS/SPEC) with gap/orphan/coverage queries |
| grpcer/ownmem | can reuse (keep the notice) | Three-tier delivery under token budget: quoted memory, up to 3 pointers, or abstention naming the refusing gate; net-zero entry cap |
| linellazatin/nanomneme | can reuse (keep the notice) | Small deterministic SQLite FTS5 core shared by thin adapters; compact index injection, soft-remove, JSONL portability, startup briefs |
| majiayu000/remem | can reuse (keep the notice) | Auditable recall: source attribution, staleness labels, suppression/review queues, injection audits, doctor diagnostics |
| munch2u-a11y/FP-AMB | can reuse (keep the notice) | Benchmark memory systems on multi-session recall, fact overwrites, date reasoning and refusing to invent absent memories. |
| neat-technologies/neat | can reuse (keep the notice) | One gate that gives a pass or fail verdict on an agent's change using tests, sandbox replay and vulnerability checks. |
| neo4j/neo4j-graphrag-python | idea only, build our own | Build a knowledge graph from documents and answer questions by combining vector search with graph traversal and text-to-query retrieval. |
| OmerBilgin21/persistent-memory | idea only, build our own | Local agent memory that injects only clearly relevant saved facts per prompt and rejects duplicate or misfiled facts on write. |
| raghavvbiyani/xstitch | can reuse (keep the notice) | Shared memory across coding tools that keeps only decisions, failed attempts, warnings and next steps, found by keyword ranking. |
| samarth1412/Context-Trace | can reuse (keep the notice) | Trace a wrong answer from retrieved context through claims and citations to its root cause, then add a regression test. |
| Sardor-M/lumen | can reuse (keep the notice) | Local knowledge graph the agent checks before the web, using hybrid search and citing its stored sources. |
| shekharmaheshwari/intelligent-search-platform | can reuse (keep the notice) | Hybrid keyword and semantic search over indexed content with swappable embedding models and an embedding cache. |
| stewardmem/stewardmem | can reuse (keep the notice) | Human-gated memory writes, answers with exact-quote receipts, refusal when absent, tamper-evident HMAC audit chain, zero-token meaning+keyword+link recall in one SQLite file |
| SubramanyaS27/Company-Specific-Hybrid-RAG-api | idea only, build our own | Access control enforced inside retrieval (filter before fusion/rerank/generation, fail closed), role-scoped semantic cache with number/rare-term agreement, hard token budget with query-aware compression, restricted-vs-absent refusal distinction |
| vshulcz/deja-vu | can reuse (keep the notice) | Index session logs already on disk (retroactive day-zero memory), 1-tool low-token MCP, bounded pre-compaction recovery packet, cross-agent handoff, decision staleness/rejected marks, redacted .deja/memory.jsonl repo memory with merge=union |
| wangshouyong/memory-kernel | can reuse (keep the notice) | Deterministic citation enforcement: append-only hash-chained evidence ledger, mechanical (claim, verbatim quote) checks (fabricated quote/negation/time/speaker/superseded), emission gate hedge/delete/mark-unverified, no LLM judge |

## T3 agents and orchestration: 15 strong fits

| Tool | Use | Idea |
|---|---|---|
| adrianwedd/rlm-mcp | idea only, build our own | Treat long prompt as external environment: session docs + BM25 search + span provenance + budget caps, fetch only needed chunks |
| ahmed-khalil-hafsi/P2CLPFD | idea only, build our own | Declarative constraint rules as model + trace showing which rule struck out options; judgment layer reading own output with severity |
| Alpha-Park/genpark-lost-in-the-middle-context-reordering-skill | idea only, build our own | U-curve reorder: place highest-relevance chunks at prompt head/tail, weakest centre, before sending to Copilot/Qwen |
| axiom-llc/axiom-apex | can reuse (keep the notice) | SQLite effect ledger: schema-validated bounded plan (32 steps), SHA-bound plan/registry, DISPATCHING/FAILED_UNKNOWN blocks recovery, reuse SUCCEEDED results without re-calling model/tool - ideal low-token controller safety core to reimplement plainly |
| backnotprop/prompt-tower | idea only, build our own | Checkbox file selection with live token count, .towerignore, XML file packaging and token warnings before sending to Copilot/Qwen; do not copy AGPL code |
| daradija/logitration | idea only, build our own | Logic engine decides, LLM only translates to/from facts, with proof explanation; permission cards per command and veto list |
| enestanerr/Amber | can reuse (keep the notice) | Record repeated Copilot/Qwen workflow 2-3x, compile mechanical steps to plain Python, keep one small schema-validated local-Qwen llm() call, guards+drift detection+agent fallback/recompile; measured 5.9-12.9x fewer tokens in README |
| Git-Kapish/Scout | can reuse (keep the notice) | Five-dimension budget ledger (time, LLM calls, in/out tokens, searches, fetches) + admission control + citation validated verbatim against fetched text |
| GobbyAI/gobby | idea only, build our own | Deterministic stage-manifest dispatch + hook-time rule engine + progressive MCP schema discovery to cut token tax |
| nagendra-kon/repodigest | can reuse (keep the notice) | AST+call-graph+Bm25 token-budgeted context packing, signature-only stubs, skip-never-truncate packing for low-token Copilot/Qwen prompts |
| neo4j/mcp | idea only, build our own | Read-only enforced Cypher tool with write tool disable-able by env flag, if a graph store is ever added |
| oceanbase/powercontext | can reuse (keep the notice) | Scope-isolated traceable memory with per-Scope extraction rules, evidence/revision per memory, reviewed Dream revisions, gateway prefix-cache reuse; claims 32.57% fewer tokens on 24 tasks (vendor benchmark, not verified here) |
| ollama/ollama | can reuse (keep the notice) | Run open models locally behind a simple REST API so any app or coding agent can switch between local and cloud models. |
| omnirogue/omniseek | can reuse (keep the notice) | Deterministic citation verifier: file:line+snippet+symbol checked, grounding score 0-1, hallucinated citations dropped; no-model default saves tokens |
| RNT56/aft-gauntlet | can reuse (keep the notice) | Builder-Critic loop with mandatory harness selection, fresh-context critics, platform quality gates, deterministic prompt assembly; adapt as low-token controller checklist, not fan-out heavy default |

## T4 monitoring, evals and safety: 18 strong fits

| Tool | Use | Idea |
|---|---|---|
| aindilis/antilint | idea only, build our own | Negative specification: rules the generator cannot edit, no overrides; derived rule status from append-only evidence (why/suspend on gold counterexample) |
| anefzaoui/ai-rulebook | idea only, build our own | Every miss becomes a rule; builder is not judge; pr-shape sorting change files by kind to size review |
| Chimera-Protocol/csl-core | can reuse (keep the notice) | Discover every agent + reach graph/escalation chains before writing policy; mapper bypass-trick tests; unmapped tool denied |
| eaglhuang/AI-Atomic-Framework | can reuse (keep the notice) | Bounded task chain intent-scope-admission-implementation-validation-evidence-handoff with SHA256-anchored closure evidence |
| faramesh/faramesh-core | can reuse (keep the notice) | Permit/defer/deny per tool call in declarative policy with rate/budget limits and hash-chained decision WAL |
| future-agi/future-agi | can reuse (keep the notice) | Trace-evaluate-simulate-improve loop on same traces/datasets; composite evals and error localization to input |
| heaprip/agent-rule-corpus | can reuse (keep the notice) | Three-valued verdict + circle of consideration (every rule that bore on action, verbatim provenance); unknown != undetermined |
| igorsaevets/ai-second-opinion | can reuse (keep the notice) | Independent multi-model panel with UNASKED section, disagreement report, and mechanical dead/unopened-link check; --dry-run before spend |
| justindobbs/Tracecore-action | can reuse (keep the notice) | Run deterministic agent trace validation as a pinned CI step, exposing pass or fail outputs that later workflow steps can use. |
| langfuse/langfuse | idea only, build our own | Record every model call and agent step as a trace, then score answers with judge models, human labels and saved test sets. |
| langwatch/langwatch | can reuse (keep the notice) | Trace, test and govern every LLM call across the organization from one self-hostable dashboard, including coding assistants. |
| luohechentim/east-west-gate | can reuse (keep the notice) | Review outputs with a blind multi-model panel, adjudicate agreement levels, and verify every artifact reviewers cite before a human approves release. |
| madkatomega-sys/aegis-local | can reuse (keep the notice) | Out-of-process MCP tool firewall: hash calls, taint/quarantine untrusted content, hold mutating/untrusted-carrying calls for approval, loop circuit-breakers, sandboxed deterministic verifiers, grammar-constrained output; copy pattern in own code rather than adopt alpha 0.5 GPU/Docker stack wholesale |
| modu-ai/moai-adk | can reuse (keep the notice) | Card ledger with one-card-one-worktree write-scope checked before every write, independent review of exact head, check-affected recording command+exit code and not_run never passed, plan/apply digest pairs with revert |
| PredicateSystems/predicate-secure | idea only, build our own | YAML policy action/resource patterns allow/deny default-deny, strict fail-closed vs permissive/audit/debug modes, require_verification deterministic predicates, cryptographic/WORM audit receipts linking intent to outcome |
| tjromack/spancheck | can reuse (keep the notice) | Candidate to use/replicate for grounded legal/RAG answers: deterministic citation provenance+support, abstention correctness, groundedness, cost/latency, capture-once offline rescore, versioned compliance audit log, CI gate thresholds |
| tommasocerruti/detllm | can reuse (keep the notice) | Minimal repro pack (env.json, run_config, determinism_applied, trace.jsonl, report, first_divergence), capability-gated tier guarantees only when backend can enforce, batch-variance measured separately, flight-recorder diagnosis |
| zhnt/loushang | can reuse (keep the notice) | Method/stage/role/tool/session/work-product as runtime objects, persistent sessions resume/fork/export/diagnostics, tool governance and traceable delivery; do not route legal/kid/case data to DeepSeek/Gemini-free-type routes - enforce provider policy in own adapter |

## T5 research and citation checking: 32 strong fits

| Tool | Use | Idea |
|---|---|---|
| 2u39u4/ResearchFlow | can reuse (keep the notice) | Let agents draft freely but verify every citation against scholarly databases with deterministic matching, keeping only verified references. |
| BohanSu/verifiable-deep-research-harness | idea only, build our own | Let one model write and a different model check citations, with final acceptance decided by fixed rules over saved source snapshots. |
| chrisyangsong/citegate | can reuse (keep the notice) | Check every reference against bibliographic databases in CI, failing the build for fabricated, mismatched or retracted citations. |
| deepeshgupta12/agentic-rag-verified-citations | can reuse (keep the notice) | Make the answer pipeline obey its verifier, checking each cited passage entails its claim and refusing when support is missing. |
| dnhynk/redline | can reuse (keep the notice) | Issue an ID for every retrieved source and accept verdicts only citing those IDs, so the checker cannot cite unseen sources. |
| docushell/ethos | can reuse (keep the notice) | Verify claims about a document against its exact text with deterministic, byte-identical results that can be re-run and attested. |
| euron-sde-team/euron-open-citationguard | can reuse (keep the notice) | Resolve each citation by direct lookup first, then judge the claim only against retrieved source text, giving six distinct verdict states. |
| FF-TEC/NeuronCite | idea only, build our own | Index the cited source documents locally and check each citation against them, giving a verdict, confidence score and suggested correction. |
| Govind-Singh999/RAG-Citation-Span-Verifier | can reuse (keep the notice) | Confirm each quoted citation matches the source at exact character offsets and report missing sources or mismatched text. |
| grloper/dsh-deep-research | can reuse (keep the notice) | Anchor quotations to source text in strict mode so altered numbers fail, and group copied documents to spot non-independent sources. |
| harshalhanda9/citezord | can reuse (keep the notice) | Refuse to record any claim unless its quote is found verbatim in stored source text, then score documents for citation recall. |
| himanshu5trpth/citation-receipts | can reuse (keep the notice) | Audit manuscripts to show each cited claim beside the exact source passage, flagging exaggerated numbers, inflated scope or reversed meaning. |
| hwfengcs/VeriGraph | can reuse (keep the notice) | Run multi-agent research with a human approval checkpoint on the plan, a citation guard, and deterministic replay of recorded runs. |
| jvega017/warrantos | can reuse (keep the notice) | Block a document from shipping unless every factual claim has a source, an explicit citation-needed tag, or a logged override. |
| LeeGyeongPil/quote-proof | can reuse (keep the notice) | Check every quoted passage in a report against the cited local file and line, and suggest the corrected anchor when wrong. |
| LyraFelix/Academic_Guardrail_Agent | can reuse (keep the notice) | Split each cited sentence into clauses and show which parts the cited source supports or contradicts, linked to exact quotes. |
| ManuelConejo/VanishingPoint-DeepResearch-Skill | can reuse (keep the notice) | Research only sources dated before a chosen cutoff, then re-check decision-critical claims in a separate fresh-context pass, including a law plugin. |
| masluny/factual-research | can reuse (keep the notice) | Search the sources each field trusts, keep a screening record of exclusions, and verify every quote, number and table cell before output. |
| mmnsrti/adaptive-agentic-rag | can reuse (keep the notice) | Combine keyword and semantic retrieval with reranking, gate on evidence coverage before answering, and abstain when claims fail entailment checks. |
| mohammedsafwankhan/citation-binder | can reuse (keep the notice) | Verify that cited quotes appear verbatim in fetched sources while defending the fetcher against prompt injection and unsafe URLs. |
| Navika-MS/Enterprise-Knowledge-Intelligence-Platform | idea only, build our own | Answer from PDFs with a page citation on every claim, refuse when evidence is weak, and highlight the supporting text on the page. |
| PerryLink/dsh-research-report | can reuse (keep the notice) | Seal each research report as a hashed folder so anyone can re-verify every claim's evidence snapshot, numbers and quotes offline. |
| saajunaid/caddis-plugin | can reuse (keep the notice) | Have a second model from a different vendor review each change, since a same-vendor reviewer tends to share the author's blind spots. |
| Socialpranker/deepdive | can reuse (keep the notice) | Run research as a staged pipeline where every claim links to a saved source quote and an adversarial pass hunts opposing evidence. |
| stephs-repos/bearout | can reuse (keep the notice) | Check each answer sentence against its cited statute, strip unsupported ones, and re-verify stored law text against the official source for staleness. |
| vassiliylakhonin/agenda-intelligence-md | can reuse (keep the notice) | Flag citations that point to missing sources, quotes absent from the source text, and numbers the source does not support. |
| vxxqv/grounded-output-check | can reuse (keep the notice) | Compare two runs of the pipeline and report citation regressions, checking quotes by exact character position and only against retrieved sources. |
| WHITEJACK5/RegRAG | can reuse (keep the notice) | Require every claim to name document, page and exact quote, verify it by code, allow one repair, then refuse automatically. |
| WizerdBaChe/research-advisor-kit | idea only, build our own | Before a quote is used, confirm it appears word for word in the original, failing it if any number was changed. |
| xiaolei-aba/research-evidence-agent | can reuse (keep the notice) | Keep explicit agent state with checkpoints and receipts so a failed multi-step research task resumes without repeating finished calls. |
| yogthos/chiasmus | can reuse (keep the notice) | Translate rule questions into formal logic and use a solver to prove whether rules can ever conflict or leave gaps. |
| zoharbabin/web-researcher-mcp | can reuse (keep the notice) | Search primary sources like court records and filings, then check each citation exists, is not retracted, and supports the claim. |

## T6 legal sources and legal AI: 63 strong fits

| Tool | Use | Idea |
|---|---|---|
| 114juan/cite-lens | can reuse (keep the notice) | Confirm that model-quoted text literally exists in the source after normalising accents, quote marks, spacing, and ellipses. |
| 20101112xyz-sys/BharatLegal | idea only, build our own | Label every statute provision by status on the relevant date (bill, enacted, in force, partial, amended, repealed) and output NOT VERIFIED when unconfirmed. |
| aamirmalik-dr/evidence-ledger-agent | can reuse (keep the notice) | Log every search and passage the agent read so a reviewer can audit each verdict without trusting the model. |
| AbdulKader-devs90/uae-labour-law-rag | idea only, build our own | Chunk statutes by article, combine keyword and vector search, refuse before answering when evidence is weak, and check each sentence carries a citation. |
| adwitiyashukla/multi-hop-rag-with-citation-verification | can reuse (keep the notice) | Refuse to answer when retrieval confidence is low, and test each claim in the explanation against passages with an entailment model. |
| AlbertaLawReview/ALR-Verifier | can reuse (keep the notice) | Read footnotes in a document, link Canadian cases and statutes, and check each quote against the source and its pinpoint, showing altered words. |
| altanziya/eu-ai-act-mcp | can reuse (keep the notice) | Answer regulatory questions by quoting the exact provision in force on a chosen date, and say plainly when human judgement is needed. |
| avvohacker/international-law-corpus | idea only, build our own | Build a citable legal corpus at paragraph level with source hashes, pinpoint citations, and an automatically derived cross-reference graph between treaties, cases and commentary. |
| Baobob80/autonomy-readiness-checker | can reuse (keep the notice) | Let a model extract facts, have fixed rules make the decision, and leave final authority with a human reviewer. |
| bentito/free-legal-assist | can reuse (keep the notice) | Before returning a draft, run a citation-and-record auditor and an opposing-counsel critique in parallel, then show changes as a redline. |
| BoweiTu/her-hack-astron-8 | idea only, build our own | Model only answers yes/no/unknown on whether a document states a fact, quoting the line; fixed code maps confirmed facts to statute sections. |
| Boyo404/cite-or-abstain | can reuse (keep the notice) | Answer statute questions only with a quoted article that passes a verifier, and otherwise abstain, measured on held-out questions. |
| Casenode-AI/casenode | can reuse (keep the notice) | Cite-check a draft against a case-law corpus and trace how each cited case has later been treated. |
| ChangkeunJ/australian-law-mcp | can reuse (keep the notice) | Show a statute as it stood on any date, and check citations for whether the act exists, is in force, and has that section. |
| chizhenn/legal-expert-system | idea only, build our own | Encode a statute as logic rules; the model asks one follow-up question at a time until facts are confirmed, then shows the rule-based decision tree. |
| chrisryugj/korean-law-mcp | can reuse (keep the notice) | Compare statute and case numbers cited in an AI answer against the official government database to confirm they exist and titles match. |
| clawnify/OpenCounsel | can reuse (keep the notice) | Review many contracts in a question grid where each answer must quote text that is found in that document before it is displayed. |
| coden607/nextlaw607 | can reuse (keep the notice) | Use planner, executor, and critic agents where low-scoring drafts are rewritten and any unverified citation is rejected. |
| codesphere-u/truthgate | can reuse (keep the notice) | Detect fabricated citation tags, flipped negations, and changed numbers between an agent's summary and its cited sources using fixed rules. |
| cowwwww/StatuteCheck | idea only, build our own | Scan an AI answer for statute section citations, confirm each section exists in a dated official snapshot, and compare any quoted wording against it. |
| cyanheads/courtlistener-mcp-server | can reuse (keep the notice) | Resolve every case citation in a text to real court opinion records and follow which cases cite or are cited by them. |
| Eysn0130/DeepLaw | can reuse (keep the notice) | Compile raw sources into small verifiable context bundles that keep each fragment's original text, version, and exact location. |
| ForeverSynn/ontario-law-check | can reuse (keep the notice) | Fetch current Ontario and federal law from official sites and warn when a provision is not yet in force, repealed, or changing. |
| getsimpledirect/flash-1-mini | can reuse (keep the notice) | A small bilingual English and French model tuned for Canadian legal work, including correct citation formats for common and civil law. |
| hammasbuilds/deep-research-agent | can reuse (keep the notice) | Merge duplicate sources, then flag figures that disagree across sources as disputed, keeping both citations and verifying every quote verbatim. |
| hangingahaw/SanctionBench | can reuse (keep the notice) | Score citation checkers on court-confirmed fake authorities paired with real ones, measuring both missed fakes and false alarms on genuine cases. |
| igorsaevets/krokai-law | can reuse (keep the notice) | Compare every long quotation in a draft filing against locally saved source law, naming mismatches and the page where text differs. |
| Intermountainh8ter/ethresearch-rag | can reuse (keep the notice) | Release a RAG answer only when every sentence is cited and every number or identifier appears in the cited chunk. |
| john-walkoe/courtlistener_citations_mcp | can reuse (keep the notice) | MCP server extracts citations with eyecite and checks them against CourtListener, flagging fabricated cases and citations resolving to wrong cases. |
| jonashertner/opencaselaw | can reuse (keep the notice) | Resolve case references to confirm they exist, then save chosen decisions and statute passages as a hashed, shareable evidence bundle. |
| JTAHAI/maine-family-law-llm | can reuse (keep the notice) | A fail-closed filing gate blocks drafts until citations, pinpoints, quotes and claim support match exact spans in official sources. |
| kellyvv/PhoneClaw | can reuse (keep the notice) | Run a small model fully on the phone with native skills, asking for confirmation before deletes, bulk actions or unclear requests. |
| kevanwee/sg-legalresearch-skill | can reuse (keep the notice) | Cite-check a Word draft location by location, giving each authority a verification status, a find-string, and overall coverage counts. |
| kirinccchang/citereview | idea only, build our own | Two-stage check: first confirm each citation exists in free legal databases, then optionally have a model judge whether the opinion supports the proposition. |
| kishuxz/evidence-ops | can reuse (keep the notice) | Keep a time-aware evidence graph so when a cited authority changes, every earlier memo relying on it is flagged for review. |
| legal-skill-lab/legal-pdf-triage | can reuse (keep the notice) | Index huge legal PDFs on disk into a one-screen map so the agent reads only the needed section, saving context. |
| Lmandrake/EvidenceBoundPapers | can reuse (keep the notice) | A frozen, model-free checker halts drafting whenever a citation, quote or number is not tied to a claim from a closed corpus. |
| lumenworksco/-LexEuropa | can reuse (keep the notice) | Show answers as numbered statements, each opening the exact source passage it relies on in a side panel for checking. |
| mihirkavi/indian-law-official-sources | can reuse (keep the notice) | Download official judgments with origin hash and page count, then confirm each quotation appears on the page it claims. |
| mithun50/openclaw-termux | can reuse (keep the notice) | Run an AI agent gateway on Android with one-tap setup, a built-in terminal and a local web dashboard. |
| National-Standard-Consulting/wilson | can reuse (keep the notice) | Audit citations in three steps: confirm the case exists, find the quote in the opinion, then judge whether it supports the proposition. |
| NingyuSUN/evidport | can reuse (keep the notice) | Tie each quotation to hashed PDF bytes and an exact page region, with a gate that flags unreliable OCR text for review. |
| OctavioPB/Legal_AI_Assistant | idea only, build our own | Reject any answer citing a passage not retrieved for this query, match quotes verbatim, and have code, not the model, write refusals. |
| olarewajumary/legal-case-research-assistant | idea only, build our own | A second model must copy a supporting quote from the opinion for each claim; claims without a found quote are dropped with a visible reason. |
| open-compress/claw-compactor | can reuse (keep the notice) | Shrink agent context with a reversible multi-stage compressor for code, JSON and repeated text, without calling any model. |
| ProcontextMax/latam-legal-research-citations-ai | can reuse (keep the notice) | A system-prompt layer makes the model classify each legal citation as fabricated, repealed law, or quoted out of context before answering. |
| qingfengluojin/Yan-law-agent | can reuse (keep the notice) | A limited tool-loop agent may only quote statutes as unaltered continuous excerpts from this turn's tool results, otherwise returning no evidence. |
| rakib-nyc/verascite | can reuse (keep the notice) | Label citations that cannot be found as unverified with the sources checked, never as fake, plus a dated hash-bound verification record. |
| skupriienko/lexblame | idea only, build our own | Compare two versions of a legal text clause by clause and flag shifts like shall-to-may or changed numeric limits, plus fake DOIs/ISBNs. |
| smrht/ai-rechtshulp-mcp | idea only, build our own | Offer a tool that confirms whether a given quote actually appears in a specific judgment identified by its official case identifier. |
| sshah03/use-citations | can reuse (keep the notice) | Hold back an answer until a separate program finds every cited passage word for word in the saved source document. |
| stardog-union/txtai | can reuse (keep the notice) | Embeddings database with semantic search and model pipelines, useful as a ready base for retrieval over legal documents. |
| terravic/doc-knowledge-engine-skill | can reuse (keep the notice) | Index local documents with checksum caching, build a knowledge graph, and answer from keyword retrieval in a visual verification dashboard. |
| vul-os/molao | can reuse (keep the notice) | Offline case-law node where judgment IDs are content hashes and the citation graph can be recomputed and compared byte for byte. |
| WenzhuoXu/lawgent | can reuse (keep the notice) | Three uniform tools list, search and fetch provisions by their own labels across 40 official legal databases in 23 jurisdictions. |
| wheelcog778/legal-defense-multi-agent | can reuse (keep the notice) | Separate pipeline stations hunt adverse authority and red-team the brief, and a code gate blocks drafts with any unverified citation. |
| WHK576/citevault-py | can reuse (keep the notice) | Store each claim with its quote, page snapshot and hash, then recheck in CI and fail the build if a source changed. |
| WindoC/macau-law-mcp | idea only, build our own | Fetch a specific article by law name and number, find laws by nickname or number, and link each result to the official gazette. |
| xiaobuqiao710-cmd/legal-agent | can reuse (keep the notice) | Four agents pass structured messages, and a quality-check agent can veto and send work back upstream, with a hard retry limit. |
| YASSERRMD/Verdex | can reuse (keep the notice) | An output guardrail blocks verdict-style wording, and no case analysis can be used further without a recorded human sign-off. |
| YichiZ/ai-lawyer | can reuse (keep the notice) | Every answer sentence carries a code-checked quote from the official statute, and answers reach users only after a reviewer approves them. |
| ykarapazar/fontes | can reuse (keep the notice) | MCP server looks up court decisions and legislation live from official sites in many jurisdictions, including law as it stood on past dates. |
| zaidwhy/assay | can reuse (keep the notice) | A critic must quote the proving span; claims whose quotes are not found are struck and listed, and the system abstains below a threshold. |

## T7 other and automation: 0 strong fits

| Tool | Use | Idea |
|---|---|---|

