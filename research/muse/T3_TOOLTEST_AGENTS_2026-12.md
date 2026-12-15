# T3 · Context budgets and background agents

[All 155 tools](T3_TOOLTEST_AGENTS_2026-12.csv) · [Original brief](https://github.com/someonee12345678-hue/Opencode-/issues/492) · [Follow-up](https://github.com/someonee12345678-hue/Opencode-/issues/542) · 2026-12-13 UTC

**Pilot [Culi](https://github.com/hung12ct/culi/tree/9296c6185e60d0572789f5428983075093cfa854) as a context selector.** Index its fixture store before evaluating it. With no indexed cards it returned nothing. After indexing, the shipped 38-case suite reported a 91% hit rate, 87% recall, 64% strict precision, mean reciprocal rank of 0.89 and correct abstention on all six negatives. It used 68 tokens per case. That is the size of the returned context on this sample. There was no full-prompt control for measuring savings.

## How the pieces fit

1. Put Culi behind a prompt budget and adapter. Retain card IDs and the reason for each inclusion. At 64% strict precision, review extra cards before enabling automatic injection everywhere.
2. For explicit file selection, [Catclip](https://github.com/tigreau/catclip/tree/c6bb3f1e35dae8062c7b773164050cfd1625e9b7) reduced its own 9,372-byte help sample to 712 output bytes with a nominal 128-token limit. This measures serialized size only. Compare [RepoDigest](https://github.com/nagendra-kon/repodigest/tree/a0c7c6d33115abd90ba8231cf164a90c4edece6a) on the same source tree before selecting a default packer.
3. Keep long material outside the prompt. The [RLM MCP](https://github.com/adrianwedd/rlm-mcp/tree/74e7dcc734a749b7cc0249dbc6cbbe1e9a2f6e29) suite passed 104 tests with MCP 1.x. A fresh MCP 2.x install failed on an import. Confirm reuse rights before adopting the code. No root licence file was visible.
4. Use a single policy file across agents. [Airules](https://github.com/tang-vu/airules/tree/c092eaf30c24e6735522284ce7c798071d4e64b0) passed 27 tests after installing from its own npm lockfile. [Bricks AI](https://github.com/hemipaska-maker/bricks-ai/tree/293e0758060c74197c8d3ccbc111964eb60139f1) passed 1,209 with 21 skips after installing its optional dependencies, but the DSL comparison failed, so there is no measured saving from that workflow.
5. Keep model serving separate. The [Ollama API](https://github.com/ollama/ollama/tree/e6d2dbc2842c67bbb5d5c3fa84139e7c226fe694) package passed with Go module downloads enabled. That test does not establish Windows inference speed or whether the intended model fits the laptop. Benchmark SGLang if the controller needs concurrent requests.

For persistent project memory, [PowerContext](https://github.com/oceanbase/powercontext/tree/e1dc57bde66153fafbeebc4c35c0cb0e83f840df) passed 191 atomic memory tests with three skips after installing the server and built-in extras. Keep storage separate from the repeatable selection step that runs before the model sees the request. For the first laptop experiment, compare full context and selected cards on the same tasks. Record input tokens, useful cards, false injections and answer correctness. Keep Copilot and local Ollama behind the same adapter.

## Choosing the next step

| Need | First choice and fallback |
| --- | --- |
| Verify code context | [Omniseek](https://github.com/omnirogue/omniseek/tree/f07a67c28ede372efa4fb9dc5d8288c8c6873062) passed 53 tests. Check the path and quoted snippet before attaching a file. Retrieve a wider span if the snippet is insufficient. |
| Route a simple choice | [NotJEV](https://github.com/9pings/notjev/tree/ec50d9804e9a03712c0832237513e20897b924db) passed 187 tests. Use it only when the endpoint returns log probabilities. Otherwise defer the choice. [Llev](https://github.com/thesyedyahya/llev/tree/5466f3e8e1adbdf84859527c91763f865f75104a) is a standalone alternative, but its llama.cpp binding failed to build here. |
| Restart interrupted work | Borrow [Scout](https://github.com/Git-Kapish/Scout/tree/c3fd19938ad8588baf03278c8ba1cd87ee3cb83c)’s independent time, token and search budgets and [Axiom Apex](https://github.com/axiom-llc/axiom-apex/tree/0fa8ffc92d09d13821b4ae0d041ecebf7c94236d)’s record of completed side effects. Require review when the outcome of a previous write is unknown. |

Review the Business Source terms on [Logitration](https://github.com/daradija/logitration/tree/0fb4815358fbcb88bf089236da4fe7d3464aaf50) and [octeract-context](https://github.com/miguelguerra200022-sudo/octeract-context/tree/05130f544f9060705f230c175faff87feb9a3478) and the copyleft terms on [Prompt Tower](https://github.com/backnotprop/prompt-tower/tree/03502c99233db5b516f488460aa46293460c7f77) and [P2CLPFD](https://github.com/ahmed-khalil-hafsi/P2CLPFD/tree/80abff4e172d6ff81d37a7919c32046e43a0a14d) before using their code. Keep the adapter independent of the workflow engine.

## Coverage and limits

This follow-up covers 64 rows. It revisits 44 previously inaccessible pages and includes all 15 strong-fit tools and 6 previously shortlisted 2/3 tools for local checks. Some tools appear in both groups.

| Selected | Passed | Failed or stopped | Setup blocked | No standalone target |
| ---: | ---: | ---: | ---: | ---: |
| 21 | 14 | 4 | 3 | 0 |

Across all 155 rows, 3 are marked **use** for a pilot, 129 **borrow idea** and 23 **skip**. The count above uses the last check for each selected tool. Setup blocked means no check could start.

Rows dated 2026-12-13 give the default branch tip, latest stable release, archive status and open and closed issue counts from GitHub. Counts exclude pull requests. Each source link and file path identifies the revision inspected. The tested tag or package may differ from the latest commit. Other rows retain the earlier review and its date.

The runs used temporary Linux sandboxes, public downloads and no credentials. Timings include extraction and startup on two shared CPU cores. Windows and endpoint findings come from documentation, CI or source. Windows execution and live Copilot or Ollama inference remain untested. Check licence terms before integration.

The earlier 404 for robbiecalvin/codexmaster was separate from the 44 rate-limited or inaccessible rows. Its original entry is unchanged.
