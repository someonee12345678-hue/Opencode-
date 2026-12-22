# Software Factory (MVP)

A small, standalone factory program: every job gets a plan, works in a sandbox,
passes proof gates, and only then becomes a packaged artifact. Nothing unverified
reaches the artifact. A failing job repairs itself through capped retries,
consulting failure fingerprints, and never waits on a human by default.

## Setup and run

```bash
pip install -r requirements.txt
pytest
python -m factory.demo
python -m factory.server
```

Runs and passes with zero external credentials, zero paid accounts, zero human
interaction. No frameworks: Python stdlib plus pytest only.

GitHub polling is enabled for labeled issues in `config.json`. Set the
environment variable named by `github_lane.token_env` to enable it; without
that variable the server reports `GitHub lane waiting for token` and continues
serving other lanes. A labeled issue enters the queue; before assignment the
factory asks for missing files or an acceptance test and waits for an owner
comment. Use `Files:` and `Acceptance test:` lines in the issue or reply; the
configured repository is the target. An unconfirmed comment leaves the job
waiting for manual reconciliation. The queue is not preserved on restart.
Copilot, not the factory, creates its own draft PR. The
factory looks for a uniquely linked draft and checks the `Factory` status and
`Tests` check on its exact head before applying `proof-green`. It requests an
independent review; only the owner can make a draft ready or merge it. Local
mock checks are not GitHub proof.

The private phone-bridge repository is configured separately under
`phone_bridge.repo`; its token is read from the named environment variable.
Qwen jobs are issue handoffs for manual paste; DeepSeek is disabled. Code
handoffs need a target repository and explicit, unprotected file paths. Set
`phone_bridge.owner` to the bridge comment author's GitHub login. The factory
accepts results only from that author on a closed issue with the matching
result marker. Code results must link to the configured target repository and
the expected issue-numbered branch. Their draft PRs use the same CI proof and
review checks. Jobs with no progress for a day are reported as stalled.

The worker pool defaults to roughly half the detected CPU cores (at least two
workers to keep lanes independent). `workers.lane_caps` limits concurrent
dispatches; individual bots are never double-booked. The panel factory adapter
submits public jobs through the same queue and reads its results. Panel client
state is in-memory and is not preserved on restart.

## Swapping in real adapters (configuration only, no rewrites)

Edit `config.json`:

```json
{
  "chatbot": {
    "adapter": "chat_completions",
    "base_url": "https://any-vendor.example/v1",
    "model": "any-model",
    "api_key_env": "FACTORY_LLM_KEY"
  },
  "telephony": {
    "adapter": "twilio",
    "account_sid_env": "TWILIO_SID",
    "auth_token_env": "TWILIO_TOKEN",
    "from_number": "+15550001234"
  }
}
```

Vendor-specific code lives only in `factory/adapters/`. The core never imports
a vendor.

## API examples

```bash
curl -X POST localhost:8085/webhook \
  -H "X-Factory-Signature: test-secret" \
  -H "X-Event-Id: evt-1" \
  -d '{"text": "build a quote checker"}'

curl localhost:8085/queue
curl localhost:8085/health
```

Duplicate `evt-1` returns 409 (event deduplication); a bad signature returns 401.

## Folder-watcher usage

Drop JSON job files into `data/inbox/`. The watcher debounces partially-written
files (mtime must be stable), deduplicates by content hash, and quarantines
malformed files into `data/quarantine/`. See `factory/adapters/watcher.py`.

## Pipeline demo

`python -m factory.demo` exercises the full loop:

```
intake -> plan -> generate -> cheap deterministic checks
-> model escalation on real errors -> proof -> polish -> packaged artifact
```

including a self-repair scenario: the first attempt fails, the failure is
fingerprinted, and the retry consults that fingerprint and succeeds — then the
policy gate auto-approves and packages the artifact. The mock demo shows the
primary lane fall back to the fingerprint-aware retry lane when a real check
fails.

## Trust boundaries and limitations

- Phone integration: the phone is a worker node, not the factory. There is no
  Docker on unrooted Android, so no hard sandboxes there; a phone pass does not
  prove a CI pass (different chip); Android may kill long background jobs. The
  phone bridge sends an issue handoff; it cannot prove a CI pass.
- Code-execution sandbox: mock mode never executes generated code on the host.
  Real execution requires `"sandbox": {"allow_host_exec": true, ...}` and runs
  subprocesses with a wall-clock cap and resource limits (RLIMIT_CPU/AS).
  Network isolation is not implemented in this MVP: keep host execution disabled
  for network-sensitive jobs, and do not treat the host adapter as a network
  sandbox. The demo makes persisted ledger/fingerprint resets opt-in via
  `python -m factory.demo --reset`.

## Where the policy gates are ENFORCED in code (not just documented)

- Auto-approve / escalate: `factory/gates.py :: PolicyGate.decide`
- Auto-rollback on failure: `factory/gates.py :: PolicyGate.rollback`
- Unverified never packaged: `factory/pipeline.py :: Pipeline.run`
  (gate check precedes artifact write; test
  `test_unverified_change_never_reaches_artifact`)
- Retry cap + clean termination: `factory/pipeline.py :: Pipeline.run`
  (budget check each round; test `test_budget_termination_is_clean`)
- Failure fingerprints: `factory/adapters/storage.py :: Fingerprints`
  (consulted before retry, updated after every outcome)

## The publish rule (enforced in code)

No bot may publish unless the rules pass: the job must be packed, proof must be
green, and a rollback plan must exist — otherwise `Publisher.publish` raises
`PublishRefused` and the ledger records `publish-refused`.

- Rule text: `factory/publish.py :: Publisher.RULE`
- Enforcement: `factory/publish.py :: Publisher.publish`
- Server wiring: `factory/server.py :: FactoryApp.drain_once` (worker loop)
- Watcher wiring: `factory/server.py :: FactoryApp.poll_watcher_once`
- Tests: `tests/test_publish.py`, `tests/test_worker.py`

## Phone bridge lane and the one folder gate

- `factory/adapters/phone_bridge.py` sends the public job-envelope format to
  the configured private bridge repository. Unknown targets and DeepSeek are
  refused; Qwen variants are pinned to Qwen4 and remain paste-only. One handoff
  per bot is allowed and text is capped. No live process or app is modified.
- `factory/adapters/folder_watch_lane.py` is the single folder gate, replacing
  ad-hoc watcher scripts. Accepted jobs enter the same `JobQueue` as webhook
  jobs with one ledger and ETA at entry.
- Untagged folder jobs default to the `generic` lane and are never silently
  routed to a vendor bot.

## v2 additions

- `AGENTS.md`: the 15 rules every bot reads.
- `factory/best_of_n.py`: best-of-N generation, cap 4, first green candidate
  wins.
- `factory/github_lane.py`: labeled GitHub issues enter the queue and proof-gated
  draft PRs are the only GitHub output.
- `factory/self_audit.py`: repeated failure patterns become queued improvement
  proposals through the same gate.
- `tests/test_v2.py`: best-of-N, GitHub, and self-audit coverage.
- Suite now: **56 tests** in offline mock mode.
