# M12 — Brain keeps its RAG index current on its own

Date: 2026-12-12. Research item M12, Opencode- issue #456, in bundle #460.
Store fixed by R16 and not re-picked here: SQLite FTS5 + sqlite-vec, one
database file per child profile. This file answers only how that index stays
fresh by itself — no separate sessions, threads, or manual setup, light on
tokens, low profile — on a laptop (Windows, macOS, or Linux) or on Android
under Termux, at about half the machine's limits.

## Main choice first

Build a small plain-Python indexer inside the brain itself. Do not adopt a
framework. The indexer is a loop with five cheap stages — notice, queue,
chunk, embed, check — and every stage is driven by hashes, so unchanged work
is never repeated and no LLM token is ever spent on maintenance.

The one-sentence design: **FTS5 is written first and is always current;
embeddings are a background upgrade applied only to chunks whose content
hash is new; a canary set proves the index still answers correctly, and a
failed canary triggers a shadow rebuild and atomic swap, never a repair in
place.**

Why this shape:

- Keyword search (FTS5) needs no model, no download, and no CPU burst. A
  changed document is searchable by its exact words within one small slice
  of work, even on a nearly dead phone battery.
- Semantic search (sqlite-vec) is filled in afterwards, in small slices,
  only for chunks never embedded before. A chunk that moves, is copied, or
  survives an edit elsewhere in its file keeps its old embedding for free,
  because embeddings are cached by chunk content hash, not by file.
- Nothing in the loop calls a chatbot. Indexing costs zero tokens. Tokens
  are spent only when a question is asked, and then only on the few chunks
  retrieved. Plain chatbots cannot do any of this: they have no persistent
  local index, no view of what changed since yesterday, and no way to prove
  a deleted document is really gone. Verdict for the design as a whole:
  **win**, confidence high (0.85). The remaining uncertainty is packaging on
  Termux, named under NOT CHECKED, not the design.

Two rules govern everything below. First, **the periodic reconcile is the
truth; watchers and events are only hints.** File watchers drop events,
GitHub events expire, laptops sleep. A slow, cheap re-check against stored
hashes catches everything the hints missed, so a missed hint costs freshness,
never correctness. Second, **every write is one small transaction per
document**, so power loss, a killed Termux process, or a closed laptop lid
can only lose the document being written, and the next run redoes it because
its hash was never recorded as done.

## Pipeline sketch

```text
SOURCES                    NOTICE (cheap)              QUEUE (in the same DB)
local folders  ──►  watcher hint + mtime/size scan ─┐
git repos      ──►  blob ids / diff since indexed  ├─► jobs table:
GitHub issues/ ──►  ETag poll, since= watermark    │   doc id, priority,
  PRs/comments                                      │   state, lease, tries
other adapters ──►  list(cursor) with version ids  ┘        │
                                                            ▼
WORKER (one thread, small slices, idle/charging aware)
  take 1 doc ─► hash confirm ─► chunk (stable boundaries)
             ─► diff chunk hashes vs stored ─► delete stale chunks
             ─► write FTS5 rows now (transaction) ─► mark doc done
             ─► new chunk hashes only ─► embed queue (lower priority)
  embed slice: static model first; ONNX model only when allowed
             ─► insert vec rows keyed by chunk hash + model id
                                                            │
SELF-CHECK (daily / after big batches)                      ▼
  integrity-check, orphan counts, canary queries ─► pass: log one line
                                                  └► fail: shadow rebuild,
                                                     canary again, swap files
```

Tables per profile file (plain SQL, no ORM): `sources` (kind, location,
cursor/watermark, last indexed commit, ETag), `docs` (source, external id,
path, size, mtime, content hash, version), `chunks` (chunk hash, text,
token count), `doc_chunks` (doc, position, chunk hash, heading path),
`embeddings` bookkeeping (chunk hash, model id, state), the FTS5 virtual
table over chunk text, one `vec0` table per embedding model, `jobs`, and
`canaries` (query, expected chunk hash, kind). Keeping the queue and the
watermarks inside the same file as the index is deliberate: backup, move, or
delete of a profile is still one file, and a crash cannot split "what is
indexed" from "what remains to do".

## 1. Change detection: notice cheaply, confirm by hash

### Local files

Three layers, cheapest first.

1. **Watcher hint.** The `watchdog` library maps to inotify on Linux,
   FSEvents/kqueue on macOS, and ReadDirectoryChangesW on Windows, with a
   polling fallback it itself calls slow and not recommended. It is
   Apache-2.0 and plain Python. Use it only to enqueue a path sooner; never
   trust it as the record. Editors that save by rename-swap can defeat
   modify events (watchdog's own README warns about Vim), and Android may
   kill the watcher process entirely. Verdict: **toolbox**, confidence high.
   It buys freshness on a laptop; the reconcile below buys correctness.
2. **Stat scan.** On a timer (for example every 15 minutes on a laptop,
   hourly on a phone, jittered), walk the watched folders and compare
   `(size, mtime_ns, inode where available)` against `docs`. Unchanged
   stat means skip without opening the file. This is the workhorse: stating
   a few thousand files is milliseconds of disk metadata, no reads.
3. **Hash confirm.** Only when stat differs, read the file and hash it
   (BLAKE3 if available, else SHA-256 from the standard library; the choice
   is a speed detail, recorded in the DB header so it is never mixed). If
   the hash matches the stored hash, the file was merely touched — update
   stat fields and stop. If it differs, enqueue for chunking. A file that
   vanished becomes a delete job; a rename shows up as delete + add, and
   because chunks are content-addressed (section 2) the add side reuses
   every chunk and embedding, so a rename costs almost nothing.

Traps and their solutions: mtime granularity and clock changes can hide a
same-size edit inside one timestamp tick — solution, treat any file whose
mtime is within two seconds of the last scan as suspect and hash it anyway,
and hash-verify a rotating 1% sample of "unchanged" files each day so silent
drift is found within a quarter. Files still being written (a download in
progress) must not be indexed half-way — solution, require size and mtime
stable across two stats a few seconds apart, or index now and let the next
scan redo it; the hash ledger makes the redo safe either way. Symlink loops
and huge binaries: follow no symlinks out of the watched root, cap file size
(for example 5 MB of text), and skip by extension allow-list plus a
null-byte sniff.

### Git repositories

Git already did the hashing. Store, per repo and branch, the last indexed
commit. On each cycle:

- If HEAD equals the indexed commit and the working tree is clean, do
  nothing. This is the common case and costs one `git rev-parse`.
- Otherwise run `git diff --name-status -M -z <indexed>..HEAD` to get
  added/modified/deleted/renamed paths, plus `git status --porcelain` for
  uncommitted and untracked files if the profile indexes the working tree.
  Only listed paths are read.
- Even cheaper and more robust: `git ls-tree -r HEAD` lists every file with
  its blob id, which is a content hash. Comparing blob ids against `docs`
  finds every change without diff parsing, and survives force-pushes and
  rebases, where `<indexed>..HEAD` may not even be a valid range. Use blob
  comparison as the reconcile, and diff as the fast path when the indexed
  commit is an ancestor.
- Renames detected by `-M` are a hint only; correctness comes from chunk
  hashes, so a missed rename is still cheap.

Verdict: **win**, confidence high. No chatbot and no generic RAG tool gets
change detection this exact for free; it falls out of using git as the
source of truth. One caution: index a named branch or the working tree, not
both into the same doc set, or the same path will fight itself. Record which
in `sources`.

### GitHub issues, pull requests, comments

Poll, but poll in the way GitHub designed for. GitHub's REST best-practices
page says most endpoints return an `etag`, a conditional GET with
`if-none-match` returns `304 Not Modified` when nothing changed, and an
authenticated 304 does not count against the primary rate limit. It also
warns to keep requests stable and specific, because changing parameters
changes the ETag, and that `sort=updated` reorders pages so polls return new
data instead of 304s. Design around that:

- One stable URL per repo per kind, parameters never varied, ETag stored in
  `sources`. Poll every 5–15 minutes with jitter. A 304 costs one tiny
  request and zero rate limit; that is the low-profile steady state.
- When a poll returns 200, fetch only the delta: issues with
  `state=all&since=<watermark minus 5 minutes overlap>`, comments with
  `since=` likewise, pull requests sorted by updated descending and stop
  paging once past the watermark. Dedupe by `(id, updated_at)` and by
  content hash of title+body, so the overlap window is harmless.
- Each issue/PR/comment is a "doc" whose external id is its GitHub id, so an
  edit updates one doc, a deletion (rare, but comments can be deleted)
  becomes a delete job when a periodic full-id reconcile notices it missing.
  Run that reconcile weekly, not per poll, because listing all ids is the
  expensive call.
- Repository events (`/repos/{owner}/{repo}/events`) are a wake-up hint
  only: GitHub documents that events are optimized for ETag polling with an
  `X-Poll-Interval` header to obey, but the timeline holds at most 300
  events from the past 30 days, and public-event latency can be 30 seconds
  to 6 hours. Anything older or busier than that is silently absent, so
  events can trigger an early poll but can never replace the `since=`
  watermark. Webhooks are better still where the brain has a reachable
  address, but a phone or a laptop behind NAT usually does not; polling with
  ETags is the free path that always works.

Verdict: **win** for ETag + watermark polling, confidence high; **loser**
for events-only sync, confidence high — it looks live and loses data
quietly. Price/terms flag: none for polling your own repos with your own
token; the token is a secret and lives outside the index file, never in it.

### Other sources

Every source adapter implements one small interface: `list(cursor)` yielding
`(external_id, version_or_etag, size, updated_at)` and `fetch(id)` yielding
text. Drive files, web pages, mail folders, and chat exports then reuse the
same queue, chunker, and checker. If an adapter cannot supply a version id,
fall back to stat/hash of fetched text and poll it rarely. The interface is
the product; adapters are disposable.

## 2. Incremental indexing: chunks that survive edits

### Chunk identity

A chunk's id is the hash of its normalized text (Unicode NFC, whitespace
collapsed at edges, heading path excluded). The same paragraph appearing in
two documents, or moving within one, is one chunk row, one FTS entry per
occurrence through `doc_chunks`, and one embedding. Deleting a document
deletes its `doc_chunks` rows; chunk rows with no occurrences are garbage
collected in the maintenance slice. This is the same idea CocoIndex builds
its engine on — memoized functions cached by hash of input plus hash of
code, "only the changed files re-embed", stale rows retired — copied as a
plain idea into ~200 lines of Python instead of adopted as a Rust-backed
framework with its own target stores. CocoIndex itself: **toolbox**,
confidence medium-high. It proves the pattern at scale (12,038 stars,
Apache-2.0, read 2026-12-12), but it wants Postgres/LanceDB-style targets
and a declarative pipeline; the brain's store is already fixed as one SQLite
file, and plain code the owner can read beats a framework here. If the
corpus ever outgrows one machine, CocoIndex is the named upgrade path.

### Boundaries that survive edits

Fixed-size windows (every 1,000 characters) are the enemy: insert one
sentence at the top and every later chunk changes hash, so everything
re-embeds. Use boundaries anchored to the document's own structure:

- Markdown/notes: split at headings, then at blank lines; pack paragraphs
  up to a target (about 300–500 tokens), never across a heading. Store the
  heading path on the occurrence for citations and for prefixing the
  embedded text ("Guide > Install: …") — note the prefix goes into the
  embedding input, not into the chunk hash, or moving a paragraph to another
  heading would force a re-embed for no semantic gain. Actually keep two
  hashes straight: chunk hash over raw text for identity; embedding cache
  key over chunk hash + model id + prefix-template version.
- Code: split at top-level definitions where a cheap parser exists
  (Python `ast` is standard library), else at blank-line blocks with a
  size cap. Function-sized chunks match how code questions are asked.
- Unstructured long text: group sentences to target size. Sentence splits
  are stable under edits elsewhere in the document.
- Content-defined chunking (FastCDC-style rolling hash) is the textbook
  answer for byte streams: boundaries depend on content, so an edit only
  reshapes nearby chunks. A current Go implementation reports about
  974 MiB/s single-threaded at 1 MiB average chunks (pkg.go.dev, read
  2026-12-12; non-preferred domain, noted). But byte chunks cut mid-sentence
  and mid-word, which hurts retrieval quality, and CDC shines at megabyte
  scale for deduplication, not at 400-token semantic chunks. Verdict:
  **toolbox**, confidence medium — keep it for the one job it fits, namely
  splitting a huge structureless file (a log, a dump) where any boundary is
  as good as another; use structural boundaries everywhere else. Copying the
  idea in plain Python is about 30 lines of rolling hash; no dependency.

Overlap: do not bake overlap into chunk text, or identity breaks. Instead,
at query time, expand a hit with its neighbouring chunks from `doc_chunks`
position. Retrieval gets context; storage keeps clean identity.

### The update transaction

For one changed document, in one transaction: compute new chunk hashes;
insert new chunk rows; delete this doc's old `doc_chunks`; insert new
occurrences; update FTS5 (triggers on the chunk/occurrence tables, or
explicit writes — triggers are less code to keep in sync, and FTS5 external
content tables need exactly those triggers or the index drifts invisibly);
enqueue embedding jobs only for chunk hashes with no embedding under the
current model; update the doc's hash/stat; mark the job done. Stale chunks
disappear from search in the same instant the new text appears, because FTS
and occurrences commit together. A reader never sees half a document.

### Small slices, idle and charging

The worker is a budget loop, not a batch job: run until a budget expires
(for example 3 seconds of work or 20 documents or 50 embeddings, whichever
first), then sleep. Budgets shrink when the machine is busy and grow when it
is idle and on AC power. Detect state cheaply: laptop AC/battery and idle
time from the OS where available; on Android, WorkManager is the platform
answer — its constraints include RequiresCharging, DeviceIdle,
BatteryNotLow, StorageNotLow, and unmetered network, and work is deferred
until all constraints hold (developer.android.com, read 2026-12-12;
non-preferred domain, noted). But WorkManager belongs to a native app, not
to Termux. Solution for the Termux brain: check battery/charging through
Termux:API if present, else assume "not charging" and use the smallest
budget; schedule wake-ups with termux-job-scheduler or a simple sleep loop
inside the brain's existing background service (M11's territory). The design
must not depend on any of these being present: with no signals at all, the
fallback is tiny slices on a timer, which is still correct, just slower.
Priority order inside the queue: deletes first (stale answers are worse
than missing ones), then FTS writes for changed docs, then embeddings for
new chunks, then garbage collection and maintenance. One thread, nice/ionice
where available, and a hard rule: indexing never preempts answering. If a
question arrives mid-slice, the slice finishes its current document
transaction (milliseconds) and yields.

Freshness targets to state plainly: FTS current within one poll/scan cycle
plus one slice; embeddings current within the hour on a charging laptop,
overnight on a phone that is only sometimes plugged in. Search always works;
it just gets semantically smarter as the embedding queue drains. That
degradation curve is the honest answer to "low profile".

## 3. Embeddings at $0 on the phone

### Tier 1 (default): static embeddings, Model2Vec

A static model is a lookup table: one vector per token, mean-pooled. No
transformer runs at index time. MinishLab's Model2Vec README (MIT, read
2026-12-12) claims up to 30,000× faster than transformer embeddings on CPU —
a vendor number, treat as "orders of magnitude", not a promise — with its
best dense model `blink-8M` at 7.7M parameters and about 30 MB on disk, base
package needing only numpy, tokenizers, and a Rust backend, no torch. The
`blink-8M` model card (Hugging Face, read 2026-12-12) is precise: a single
30,000 × 256 token table, 31 MB in float32, mean pooling, MTEB(eng, v2) mean
55.35 and retrieval 38.86 across 41 tasks at 256 dimensions. That retrieval
score is well below a good transformer embedder, and the card says so by
comparison; what you buy is speed and size. An independent arXiv systems
paper on the older potion-base-8M (30k tokens, 384 dims, 32 MB) measured
1.12 ms p50 single-text latency and 50,000 requests/second — on a 12-thread
AMD EPYC server, not a phone — with retrieval nDCG@10 42.1 against
Sentence-BERT's 51.4, about 82%, while duplicate detection actually beat the
transformer. Read those numbers as: static embeddings are plenty for
"find the note about X" over a personal corpus, weaker for hard semantic
retrieval, and effectively free to compute. At 256 dimensions, one chunk
vector is 1 KB in float32, 256 bytes as int8 — sqlite-vec stores float,
int8, and binary vectors in `vec0` tables (its README, read 2026-12-12;
pre-v1, breaking changes expected, so pin the version). A 50,000-chunk
profile is about 50 MB of float vectors or 13 MB int8. Verdict: **win** as
the phone/laptop default, confidence medium-high (0.75); the open risk is
Termux packaging of the Rust backend, below.

Blocker and solution: if `model2vec` wheels do not install in Termux, do not
fight pip. A static model is just a table plus a tokenizer. Ship the table
as a `.npy` file and the tokenizer vocabulary as JSON, and write the
WordPiece tokenizer and mean-pooling in plain Python with numpy — a few
hundred lines, fully reviewable, no compiled dependency beyond numpy. That
is the plain-code-preferred path and it removes the packaging risk entirely.
Whether the official package installs cleanly in current Termux is
NOT CHECKED (reason: no Termux device in this run); the fallback makes the
answer not matter.

### Tier 2 (when plugged in): small ONNX transformer

Where quality matters and power is available, a small transformer embedder
through ONNX Runtime is the step up. FastEmbed (Qdrant, Apache-2.0, read
2026-12-12) is the reference shape: ONNX Runtime instead of PyTorch, no GPU,
default model BAAI/bge-small-en-v1.5 producing 384-dimension vectors, model
downloaded once into a cache directory with an offline `local_files_only`
mode — exactly the behaviour a background brain needs, because a surprise
download mid-index is a profile and cost bug. The bge-small model card
(Hugging Face, read 2026-12-12) confirms English, retrieval instruction
optional for v1.5, passages embedded without instruction. Exact quantized
download size and phone CPU speed are NOT CHECKED (reason: the model card
page read did not state them and no device benchmark was run); do not quote
a size until measured on the target phone. all-MiniLM-L6-v2 is the other
usual candidate; its direct model card was NOT CHECKED in this run (reason:
fetch rate-limited), so it is named only as a candidate to measure, with no
numbers claimed.

Rules for tier 2: it runs only on AC power or a laptop, in the same small
slices, one ONNX thread by default (FastEmbed exposes thread count; half the
machine's limits means start at 1–2). Its vectors live in a separate `vec0`
table keyed by model id — never mix dimensions or models in one table.
Switching the active model is a background migration: build the new table
while the old one serves queries, canary-check, then flip a pointer row.
The old table is dropped in maintenance. Because embeddings are cached by
chunk hash, a model switch re-embeds each distinct chunk once, not each
occurrence.

Verdict: **toolbox**, confidence medium. It is a quality upgrade to schedule,
not a default to depend on. Price flag: $0 local; the paid alternative
(hosted embedding APIs) is flagged and not needed — it would also break the
offline requirement and leak profile text, so the free path is also the
correct path.

### Tier 0: FTS5 alone, and when it is the right answer

Fall back to keyword-only when: the embedding model file is missing or
fails to load; battery is low and not charging; the corpus is mostly exact
identifiers (error codes, names, dates, SKUs) where BM25 beats semantics;
the language is not covered by the static model; or during the first minutes
after a big import while embeddings drain. Hybrid ranking when both exist:
take top-k from FTS5 (BM25 rank) and top-k from vec, merge by reciprocal
rank, then expand neighbours. Exact-phrase and quoted queries should weight
FTS5 heavily; vague "the note about feeling stuck" queries weight vec.
FTS5 alone is not a failure mode — for code, logs, and legal-style exact
terms it is often the better tool. Verdict: **win** as the always-on floor,
confidence high.

## 4. Self-maintenance: compaction, health, canaries, rebuild

### Routine compaction, in slices

FTS5 stores its index as b-tree segments; deletes and updates add
delete-keys rather than erasing entries, so churn bloats the file until
segments merge. The official FTS5 documentation (sqlite.org, read
2026-12-12; non-preferred domain, noted) gives the exact tools:
`INSERT INTO ft(ft) VALUES('optimize')` merges everything into one b-tree —
minimum space, fastest queries, but it "can take a long time"; the `merge`
command does the same work in bounded steps of roughly N pages, resumable
across calls and transactions, stopping when the change count drops below
two. So the brain never runs `optimize` in the foreground: maintenance
slices run `merge` with a small page budget until it reports no work.
`integrity-check` (with rank=1 to also compare against the external content
table) verifies the index and fails with SQLITE_CORRUPT_VTAB on mismatch;
`rebuild` deletes and recreates the FTS index from the content table.
Privacy note from the same page: deleted FTS entries remain recoverable from
the file until merged, unless the `secure-delete` option is set, which is
slower. For child profiles, set FTS5 secure-delete on and accept the cost,
and run merges promptly after bulk deletes; a deleted document must actually
be gone. That is a correctness requirement, not hygiene.

For the database file itself: create each profile with
`PRAGMA auto_vacuum = INCREMENTAL` before any table exists — the pragma
documentation (read 2026-12-12) is explicit that auto-vacuum must be chosen
before tables are created, that incremental mode reclaims only when
`PRAGMA incremental_vacuum(N)` is invoked, and that auto-vacuum truncates
the freelist without defragmenting the way full `VACUUM` does. Maintenance
slices call `incremental_vacuum` with a small N when `freelist_count /
page_count` exceeds a threshold (say 15%). Full `VACUUM` is reserved for
the shadow rebuild, where its cost is paid once, off to the side. WAL mode
with periodic checkpoint slices keeps readers unblocked while the worker
writes; cap the WAL size so a busy day cannot grow it without bound.

### Health checks

Cheap, scheduled, logged as one line each: `PRAGMA quick_check` weekly and
full `integrity_check` monthly or after any crash; FTS `integrity-check`
rank=1 after bulk changes; orphan counts (occurrences pointing at missing
chunks, embeddings for chunks with no occurrence, docs whose source vanished);
freshness lag (oldest queued job age, embedding backlog count); size ratios
(file size vs chunk text size; freelist ratio). Any count that should be
zero and is not becomes a repair job, not a message to the owner. The owner
is told only when the brain cannot heal itself — which, by design, means
the shadow rebuild also failed.

### Canary queries

Health checks prove structure; canaries prove answers. Maintain 20–50
canary queries per profile, generated from the corpus itself plus a few
hand-set ones: a distinctive phrase from a known document must return that
chunk in top 3 by FTS; a paraphrase must return it in top 5 by vec; a
deleted-document canary must return nothing (this catches stale-index bugs,
the worst kind); an exact identifier must rank first. Store expected chunk
hashes, not document names, so renames do not break canaries; when a canary
document is legitimately edited, regenerate that canary from the new text
and log it. Run canaries after every bulk batch, after any model switch,
and daily. Track recall@k as a number over time; a slow decline is a signal
(chunking change, model drift, corpus shift) before it is a failure.

### Automatic rebuild ladder

On canary or integrity failure, escalate in order, cheapest first, each step
verified by canaries before stopping: (1) FTS `rebuild` from content;
(2) re-embed missing/stale chunk hashes; (3) full shadow rebuild — create
`profile.db.new`, replay sources from the stored doc/chunk text (no network
needed; the text is in the file), build FTS and vec, run canaries against
the shadow, then swap by rename and keep the old file as `.bak` until the
next successful cycle. The live file is never repaired in place under
queries. If the shadow also fails canaries, keep serving the old index,
mark the profile degraded in the log, and stop retrying until sources change
— a loop that rebuilds forever is worse than a stale index. Verdict for the
ladder: **win**, confidence high. It is the difference between "the brain
maintains itself" and "the brain usually maintains itself".

## 5. Real projects that keep a local index fresh

- **CocoIndex** (github.com/cocoindex-io/cocoindex, read 2026-12-12):
  incremental engine, Rust core, Python declarative API, Apache-2.0,
  12,038 stars. Memoization keyed by hash of input and code; re-running
  re-embeds only changed files; stale rows retired automatically. Numbers
  are adoption numbers, not speed numbers — the README read gave no
  benchmark figures, so none are claimed. Lesson copied: hash-keyed
  memoization and retire-stale-rows as first-class behaviour. Not adopted:
  target stores and framework weight. **Toolbox**, confidence medium-high.
- **AnythingLLM document sync** (docs.useanything.com, read 2026-12-12;
  non-preferred domain, noted): watched documents are re-embedded
  automatically; remote files checked hourly and refreshed when stale after
  7 days; desktop local files checked every 10 minutes; whole directories
  cannot be watched; sync stops when the app closes; a moved file becomes
  "Not Found" and its old embeddings stay. This is the cautionary tale: a
  real product whose freshness is weekly, per-file, and silently stale on
  moves. The brain's design beats it on every axis that matters here —
  directory-level, hash-exact, delete-aware. **Loser** as a model to copy,
  confidence high; useful only as proof users want this feature.
- **Khoj** (github.com/khoj-ai/khoj, read 2026-12-12): self-hostable
  personal AI over notes/PDFs/Notion, semantic search, local or cloud LLMs,
  38,430 stars, AGPL-3.0 — licence flag: AGPL is a real constraint on copying
  code into a differently-licensed product; copying ideas is fine, copying
  code is not, and the free path here is to write plain code anyway. The
  README read did not state indexing performance numbers, so none are
  claimed; older indexing-time figures seen in search snippets were not
  opened firsthand and are NOT CHECKED. Lesson: a local-first second brain
  is a proven shape users keep running. **Toolbox** for shape, **loser** for
  code reuse under AGPL, confidence medium.
- **txtai** (github.com/neuml/txtai, read 2026-12-12): embeddings database
  uniting vector, sparse, graph, and relational stores, Apache-2.0, 13,842
  stars, Python 3.11+ with Hugging Face Transformers and Sentence
  Transformers. Heavier than this design needs (transformer stack by
  default), and its store would replace the fixed SQLite choice, which this
  item must not re-pick. **Toolbox**, confidence medium — a reference for
  hybrid sparse+dense ranking ideas, not a component.
- **watchdog** (github.com/gorakhargosh/watchdog, read 2026-12-12):
  cross-platform filesystem events, Apache-2.0, 7,470 stars. Covered in
  section 1. **Toolbox**, confidence high.
- **sqlite-vec** (github.com/asg017/sqlite-vec, read 2026-12-12): pure C, no
  dependencies, float/int8/binary vectors in `vec0`, runs anywhere SQLite
  runs; explicitly pre-v1 with breaking changes expected. Pin the version,
  store the version in the DB, and treat an upgrade as a shadow rebuild.
  Already chosen by R16; noted here because self-maintenance must survive
  its upgrades. **Win** within the fixed store, confidence medium-high.
- **Model2Vec / blink-8M** and **FastEmbed / bge-small**: covered in
  section 3 with their numbers. Static default **win**, ONNX tier
  **toolbox**.

What plain chatbots add here: nothing. ChatGPT, Gemini, DeepSeek, Claude,
or Muse in a chat window cannot watch a folder, hold a hash ledger, prove a
deletion, or spend zero tokens staying current. Their role starts after
retrieval, with a few cited chunks. Every pick above is rated against that
baseline.

## Risks and open edges

- **Termux packaging** of sqlite-vec extension loading, model2vec, and
  ONNX Runtime is the biggest unknown. Solutions are already designed
  (plain-Python static embedder; FTS5-only floor; ONNX only where it
  installs), but each must be proven on the actual phone before promises
  are made. NOT CHECKED below.
- **sqlite-vec pre-v1**: a breaking upgrade could strand a profile file.
  Mitigation: chunk text and hashes are plain tables; vectors are always
  rebuildable from text. Never let the vec table be the only copy of
  anything.
- **Silent source changes**: a source that edits in place without changing
  size, mtime, version id, or updated_at defeats every cheap check.
  Mitigation: rotating hash sample (local), weekly id reconcile (GitHub),
  and canaries that notice answers going wrong.
- **Clock and timezone** errors corrupt watermarks. Mitigation: overlap
  windows plus id/hash dedupe everywhere; watermarks are hints with slack,
  never exact boundaries.
- **Corpus growth**: brute-force vec scan is fine to roughly hundreds of
  thousands of chunks at 256 dims on a phone; beyond that, int8 vectors,
  FTS pre-filtering, or a laptop tier are the escalations, in that order.
  The exact crossover on the target hardware is NOT CHECKED.
- **Privacy**: one file per profile, secure-delete on, embeddings derived
  only from that profile's text, no network calls except source polls with
  the owner's own credentials, tokens stored outside the index. A shared
  embedding cache across profiles would leak chunk existence across
  children — do not build one, however tempting the deduplication.
- **Battery and heat**: embedding slices are the only real CPU load; cap by
  time, not count, and re-check charging state between slices. A warm phone
  that stops charging must stop indexing within one slice.

## NOT CHECKED

- Whether `model2vec`, `sqlite-vec`, and `onnxruntime` install and load
  cleanly in current Termux on the target phone. Reason: no Termux device
  in this run. Fallbacks are designed above; verification is a device task.
- Exact quantized size and phone CPU speed of bge-small-en-v1.5 ONNX, and
  all-MiniLM-L6-v2 model-card numbers. Reason: card read did not state size;
  MiniLM card fetch was rate-limited. No numbers claimed for either.
- Khoj indexing-time figures and CocoIndex throughput benchmarks. Reason:
  not stated on the pages opened; search snippets alone do not count.
- Zoekt and Continue codebase indexing. Reason: only search snippets were
  seen; their repos were not opened firsthand in this run, so they are not
  cited as evidence.
- GitHub `since=` behaviour on every endpoint variant (comments vs issues
  vs reviews). Reason: design uses documented ETag/event behaviour read
  firsthand; per-endpoint `since` semantics must be confirmed against the
  live API with made-up data during the build.

## Sources (all opened firsthand, read 2026-12-12)

Preferred domains first (github.com, arxiv.org, huggingface.co):

- https://github.com/MinishLab/model2vec — static embeddings, sizes, deps, MIT.
- https://huggingface.co/minishlab/blink-8M — 30,000 × 256 table, 31 MB, MTEB.
- https://arxiv.org/html/2510.24793 — static embedding latency/quality, server numbers.
- https://github.com/qdrant/fastembed — ONNX embedder, bge-small default, offline cache.
- https://huggingface.co/BAAI/bge-small-en-v1.5 — model card, instruction use.
- https://github.com/asg017/sqlite-vec — vec0, float/int8/binary, pre-v1 warning.
- https://github.com/cocoindex-io/cocoindex — hash memoization, delta-only re-embed.
- https://github.com/khoj-ai/khoj — self-hosted second brain, AGPL-3.0.
- https://github.com/neuml/txtai — embeddings database shape, Apache-2.0.
- https://github.com/gorakhargosh/watchdog — inotify/FSEvents/ReadDirectoryChangesW.

Other domains (noted as such): docs.github.com REST best practices (ETag,
304, stable requests) and REST events (300 events/30 days, X-Poll-Interval);
a1.sqlite.org FTS5 documentation (optimize, merge, integrity-check, rebuild,
secure-delete); system.data.sqlite.org pragma documentation (auto_vacuum,
incremental_vacuum); developer.android.com WorkManager constraints
(charging/idle/battery/storage); docs.useanything.com automatic document
sync (hourly/7-day, 10-minute local, no directory watch); pkg.go.dev
fastcdc-go (content-defined chunking throughput).

## Bottom line

Hash everything, queue everything, embed only what is new, write keyword
search first, prove it with canaries, rebuild in shadow when proof fails.
That loop, in plain Python inside the brain, keeps the R16 index current on
a laptop or a phone with no sessions, no manual setup, and zero maintenance
tokens — and every part of it degrades gracefully to FTS5-only search
instead of breaking.
