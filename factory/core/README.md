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

GitHub polling is enabled for open, labeled issues in `config.json`. Set the
environment variable named by `github_lane.token_env` to enable polling; without
that variable the server reports `GitHub lane waiting for token` and continues
serving other lanes. GitHub is only an intake and reconciliation lane: the
queue is shared with webhook and folder jobs, it is not preserved on restart,
and one issue lane job may be in flight.

When an issue is eligible, the factory creates or reconciles it by a stable
hidden job marker in the issue body, never by title. The expected issue title
is only a convenience for creation. It assigns the existing issue to Copilot
with explicit target-repository and base-branch agent metadata, while refusing
or waiting if another Copilot issue is already in flight or assignment remains
unconfirmed. Before assignment or reconciliation, missing `Files:` or
`Acceptance test:` information is treated as clarification work and waits for
an owner comment. The lines may be on the issue or in a confirmed reply; an
unconfirmed comment stays manual reconciliation, not proof.

Copilot, not the factory, creates and updates the branch and draft PR. The
factory never turns a local mock result into a pull request. It observes only
a unique open draft that closes the exact issue, belongs to the configured
repository, and is authored/associated as the trusted Copilot implementation.
It rechecks that association and the PR's exact `headRefOid` before proof:
the `Factory` commit status and `Tests` check must both succeed at that same
head, changed files must pass protected/high-risk path policy, and the test
manifest check must agree with the job and PR when configured. The result is
marked `proof-green` only after a last stale-state check confirms the PR is
still open and draft at the exact head. A proof label is revoked if the head
changes or current proof is lost. The factory requests an independent review
for a reconciled proof-green draft; only the repository owner can make a draft
ready or merge it. Local mock checks are not GitHub proof.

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
submits public jobs through the same queue and reads its persisted results.
The queue defaults to a file named `queue.json` beside the configured ledger.
Set `storage.backend` to `sqlite` to use SQLite for both queue and ledger;
`storage.queue_backend` and `storage.ledger_backend` can override them
independently. `storage.queue` selects a shared queue path. Every worker
sharing a queue must use the same path and backend. The local, GitHub and phone
lanes each have a shared cap of one, with overrides from `workers.lane_caps`.
For panel/factory interoperability, set `OPENCODE_JOBS_DB` in both services
to the same absolute SQLite path outside the repository and inside a private
directory. The factory imports existing queue rows once and then backs its
queue API and leases with the canonical records. See
`../../panel/INTEROP.md` for the HTTP/MCP protocol, per-step routing, and
public-only workspace checkpoints.
`workers.lease_seconds` defaults to 60; workers renew claims while running.
Waiting jobs retain their retry time and handoff state. Lost leases cannot
complete or requeue work, but external side effects remain at-least-once:
lease loss during an external call cannot undo it, so handoffs and publication
must be idempotent and reconciled before retry.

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
export FACTORY_WEBHOOK_SECRET="<webhook signing secret>"
curl -X POST localhost:8085/webhook \
  -H "X-Factory-Signature: $FACTORY_WEBHOOK_SECRET" \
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

For multi-step work, `job["steps"]` is an ordered list of descriptions. Each
step asks for the complete updated Python artifact, checks it, and repairs a
failure before advancing. `pipeline.step_checks` is an optional list of
trusted argument arrays, for example
`[["python", "-c", "import ast,sys; ast.parse(sys.stdin.read())"]]`;
each command receives the candidate source on stdin. Commands are not shell
strings and run after the candidate. A nonzero exit stops that step. They run
for every candidate, including best-of-N candidates. The retry cap applies to
failed rounds across the whole job. With no configured commands, existing
candidate checks remain unchanged. Mock mode cannot execute configured
commands and fails closed rather than reporting them green.

## Trust boundaries and limitations

- Docker lane order on a Linux job: checks run (a) in local Docker when
  `docker info` works and `sandbox.docker_image` is pinned, then (b) in the
  hosted `ubuntu` Docker lane (`Factory ubuntu`, runner `ubuntu-latest`,
  pinned image, no network), then (c) nowhere: the job records
  `sandbox-unavailable: no Docker lane` with each lane's reason and is
  reported stalled. Candidate code never falls back to the host.
- Phone integration: the phone is a worker node, not the factory. There is no
  Docker on unrooted Android, so no hard sandboxes there; a phone pass does not
  prove a CI pass (different chip); Android may kill long background jobs. The
  phone bridge sends an issue handoff; it cannot prove a CI pass.
- Code-execution sandbox: mock mode never executes generated code on the host.
  Real execution requires `"sandbox": {"allow_host_exec": true, ...}` and runs
  subprocesses with a wall-clock cap and resource limits (RLIMIT_CPU/AS). Linux
  host checks require `unshare` user and network namespaces and libseccomp;
  they fail closed if isolation cannot be installed. The network namespace
  and seccomp filter deny network sockets, including Unix sockets. A nonempty
  `sandbox.network_allowlist` uses Docker only when `allow_host_exec` is true,
  `docker` and its daemon are reachable, and `sandbox.docker_image` is a
  configured immutable image reference (`name@sha256:<digest>`). Candidate
  checks run in read-only containers on an internal bridge with Docker's
  isolated IPv4 gateway mode; only the restricted CONNECT/GET proxy container
  has an external interface. Daemons without that network mode fail closed. Host
  network checks receive only `PATH`; proxy-enabled candidate containers
  receive only proxy settings. Docker setup failures fail closed, with no host
  execution fallback. Do not mount the Docker socket or host files into a
  candidate container. Docker isolation still depends on the host daemon and
  is not a substitute for a separately isolated machine. Mock checks are
  static and are not execution proof. A model call itself is not interrupted
  by the pipeline deadline. The demo makes
  persisted ledger/fingerprint resets opt-in via
  `python -m factory.demo --reset`.
- Platform jobs: `runner/factory-platform.yml` is the template; the live copy is `.github/workflows/factory-platform.yml`
  `platform_checks` must name the repository, a trusted workflow branch
  (`workflow_ref`), the exact 40-character candidate/workflow-helper commit
  SHA, workflow and runner-script Git blob IDs, set
  `allow_public_payload: true`, and name a factory-only credential environment
  variable with Actions write and Contents read. This explicit opt-in permits
  public candidate source and check argv to appear in the workflow run. The
  factory dispatches that SHA as an input along with public candidate source
  and check argv; its
  credential is never passed to the workflow. The workflow itself has
  `contents: read`, no secrets or deployment environment, a timeout, and
  uploads a small result artifact. The factory verifies the exact SHA, unique
  dispatch/run, platform job conclusion, and artifact contents before the
  pipeline can package a Windows/macOS result. GitHub-hosted runs are bounded
  and do not receive the factory credential.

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
