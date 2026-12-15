# T2 · Local memory and retrieval

[All 134 tools](T2_TOOLTEST_MEMORY_2026-12.csv) · [Original brief](https://github.com/someonee12345678-hue/Opencode-/issues/491) · [Follow-up](https://github.com/someonee12345678-hue/Opencode-/issues/542) · 2026-12-13 UTC

**Pilot [Ownmem](https://github.com/grpcer/ownmem/tree/978b46d72e6ec55e1601a84251b0e7bb62c0d3f2) for retrieval. Keep [vshulcz/deja-vu](https://github.com/vshulcz/deja-vu/tree/3bc6d373dc95976e6512aa2b8fbc47f4e18ba0fb) as the session index candidate.** Ownmem ranked the expected result first on all 128 positive queries in its public benchmark. It also returned nothing for all 40 negatives. This gives the controller a measurable rule for when to leave the prompt alone. The separate public self-test missed a five-second condition, so investigate that before depending on it at startup.

The benchmark spans 40 topics and reported a 63 ms 95th-percentile lookup time. Mean reciprocal rank was 1.000. The fixed-string comparison scored 3.9% at rank one. No embedding service ran. The benchmark did not run enough iterations for its own performance gate. Test on a second corpus before predicting laptop recall or latency.

## How the pieces fit

1. Keep session history in a local index, exposed through a narrow lookup call. The vshulcz/deja-vu CLI printed help on Linux. The project documents compatible embeddings, but we have no retrieval measurement for it. The separate [focaxisdev/deja-vu](https://github.com/focaxisdev/deja-vu/tree/7d9bc80179382e76414e34f62edb998d077ddacf) package passed its Node checks. Try that smaller decision index if full session history is unnecessary. [Nanomneme](https://github.com/linellazatin/nanomneme/tree/7343e56499128db15403aecc137850b124d10b4a) offers another SQLite option. Its Node tests timed out.
2. Return a short passage, source, revision and confidence. [Context-Trace](https://github.com/samarth1412/Context-Trace/tree/88b263bbd0d992bf5428ac002afddea6f2d90ce0) passed 33 API tests. Use that trace to separate a bad retrieval from a bad answer.
3. Put a write check before indexing untrusted text. [Memwall](https://github.com/gbayerv26/memwall/tree/101dce5571eadd0e1b03e3c63d1407a6bc2eb850) flagged none of five observations in the benign fixture and two of six in the poisoned fixture. One subprocess timed out in the broader suite. Label each observation before estimating recall. [Axme Code](https://github.com/AxmeAI/axme-code/tree/7ab78f231bd7975c8c7f01c38529bfe5ea0a8b31) passed 649 tests. Borrow its practice of checking recorded decisions before acting.
4. Tune chunk size with [rag-benchmark](https://github.com/praneethvardhan11/rag-benchmark/tree/5fa5019eb8dca625483e98acc7dc56ae7175cb5a). On its 10 documents and 30 questions, BM25 at size 800 without overlap and size 400 with overlap 80 both reported 97% hit rate and 95% recall in the top three. Mean reciprocal rank was 0.933 and 0.928 respectively. This sample differs from Ownmem’s, so the two headline scores cannot rank the products.
5. Keep graph search optional. Haystack and Neo4j add integration dependencies. Add a graph only if it recovers links that the text baseline misses.

A chat session can summarize supplied notes. The additional capability here is a persistent cross-agent index with explicit abstention and a replayable evidence trail. Start offline. Add Ollama embeddings only after the same held-out queries show a gain.

## Keeping the index current

Start with SQLite full-text search and an MCP lookup tool. On a file change, compare its revision with the indexed revision. Reindex only changed passages and remove stale passages on deletion. Return source IDs with every result so Copilot and local Qwen can verify the same evidence.

For durable facts, borrow the update rules from [memory-layer](https://github.com/banalasaisathwik/memory-layer/tree/80fa4d2c31a50c257dd7420c798eeb626c221185). Preserve prior values when a fact changes. Its tests recorded 237 passes and 170 skips. Run [agent-memkit](https://github.com/bazarbayevabylay/agent-memkit/tree/34aff275500f31babd41dd0d9bbc3b7a4d247eeb) on write to flag oversized notes or broken links. It passed 135 tests. Keep writes subject to approval until a replay of the same changes produces the same index.

## Coverage and limits

This follow-up covers 85 rows. It revisits 60 previously inaccessible pages and includes all 21 strong-fit tools and 12 previously shortlisted 2/3 tools for local checks. Some tools appear in both groups.

| Selected | Passed | Failed or stopped | Setup blocked | No standalone target |
| ---: | ---: | ---: | ---: | ---: |
| 33 | 21 | 11 | 0 | 1 |

Across all 134 rows, 9 are marked **use** for a pilot, 119 **borrow idea** and 6 **skip**. The count above uses the last check for each selected tool. Setup blocked means no check could start.

Rows dated 2026-12-13 give the default branch tip, latest stable release, archive status and open and closed issue counts from GitHub. Counts exclude pull requests. Each source link and file path identifies the revision inspected. The tested tag or package may differ from the latest commit. Other rows retain the earlier review and its date.

The runs used temporary Linux sandboxes, public downloads and no credentials. Timings include extraction and startup on two shared CPU cores. Windows and endpoint findings come from documentation, CI or source. Windows execution and live Copilot or Ollama inference remain untested. Check licence terms before integration.
