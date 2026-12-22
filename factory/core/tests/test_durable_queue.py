"""Focused durability, fencing, and cross-process queue checks."""

import multiprocessing
import os
import time

import pytest

from factory.adapters import storage
from factory.adapters.storage import Fingerprints, Ledger
from factory.queue import JobQueue


def test_memory_lease_requeue_and_idempotent_completion(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("factory.queue.time.time", lambda: clock[0])
    queue = JobQueue()
    queue.enqueue({"id": "job"})
    first = queue.claim(5)
    assert queue.renew("job", first["lease_token"], 5)
    clock[0] += 6
    assert queue.requeue_expired() == 1
    second = queue.claim(5)
    assert not queue.complete("job", first["lease_token"], "stale")
    assert queue.complete("job", second["lease_token"], "done")
    assert queue.complete("job", second["lease_token"], "done")
    assert queue.enqueue({"id": "job"})["position"] == 0
    assert queue.get("job")["result"] == "done"
    assert [event["state"] for event in queue.events("job")].count("completed") == 1


def test_default_lane_caps_and_atomic_retry_update():
    from concurrent.futures import ThreadPoolExecutor

    queue = JobQueue()
    jobs = [
        {"id": "a", "target": "generic"},
        {"id": "b", "target": "generic"},
        {"id": "c", "target": "github"},
        {"id": "d", "target": "qwen4"},
        {"id": "e", "target": "qwen4"},
    ]
    for job in jobs:
        queue.enqueue(job)
    with ThreadPoolExecutor(max_workers=8) as pool:
        claims = list(pool.map(lambda _: queue.claim(lane_caps={}), range(8)))
    leases = {claim["lane"]: claim for claim in claims if claim}
    assert len(leases) == sum(claim is not None for claim in claims) == 3
    assert set(leases) == {"local", "github", "phone"}
    local = leases["local"]
    updated = dict(local["job"], _retry_after=123)
    assert queue.requeue(local["job"]["id"], local["lease_token"], job=updated)
    assert not queue.requeue(local["job"]["id"], local["lease_token"], job=updated)
    retry = queue.claim(lane="local")
    assert retry["job"]["_retry_after"] == 123
    assert queue.complete(retry["job"]["id"], retry["lease_token"], "done")
    assert queue.enqueue(jobs[0])["position"] == 0
    assert queue.claim(lane="local")["job"]["id"] == "b"
    with pytest.raises(ValueError):
        queue.claim(lane_caps={"local": 2})


def test_retry_update_is_fenced_and_cannot_change_identity_or_lane():
    queue = JobQueue()
    queue.enqueue({"id": "a"})
    claim = queue.claim()
    with pytest.raises(ValueError):
        queue.requeue("a", claim["lease_token"], job={"id": "other"})
    with pytest.raises(ValueError):
        queue.requeue("a", claim["lease_token"], job={"id": "a", "target": "github"})
    assert not queue.requeue("a", "stale", job={"id": "a", "_retry_after": 1})
    assert queue.get("a")["state"] == "leased"
    assert queue.requeue("a", claim["lease_token"], job={"id": "a", "_retry_after": 1})
    assert queue.claim()["job"]["_retry_after"] == 1


def test_first_claim_can_bind_caps_after_enqueue():
    queue = JobQueue()
    queue.enqueue({"id": "a"})
    queue.enqueue({"id": "b"})
    assert queue.claim(lane_caps={"local": 2})["job"]["id"] == "a"
    assert queue.claim()["job"]["id"] == "b"
    with pytest.raises(ValueError):
        queue.claim(lane_caps={"local": 1})


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_leases_fence_results_and_persist_idempotency(tmp_path, backend, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr("factory.queue.time.time", lambda: clock[0])
    path = tmp_path / "queue"
    first = JobQueue(path=path, backend=backend)
    first.enqueue({"id": "a", "text": "same"})
    assert first.enqueue({"id": "a", "text": "same"})["position"] == 1
    with pytest.raises(ValueError):
        first.enqueue({"id": "a", "text": "different"})
    lease = first.claim(5)
    clock[0] += 4
    assert first.renew("a", lease["lease_token"], 5)
    clock[0] += 4
    assert JobQueue(path=path, backend=backend).claim(5) is None
    clock[0] += 2
    second = JobQueue(path=path, backend=backend)
    replacement = second.claim(5)
    assert replacement["lease_token"] != lease["lease_token"]
    assert not first.complete("a", lease["lease_token"], "stale")
    assert second.complete("a", replacement["lease_token"], {"ok": True})
    assert second.complete("a", replacement["lease_token"], {"ok": True})
    assert not second.complete("a", replacement["lease_token"], {"ok": False})
    assert first.enqueue({"id": "a", "text": "same"})["position"] == 0
    assert first.get("a")["result"] == {"ok": True}
    assert [e["state"] for e in first.events("a")].count("completed") == 1


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_requeue_requires_current_lease(tmp_path, backend):
    queue = JobQueue(path=tmp_path / "queue", backend=backend)
    queue.enqueue({"id": "a"})
    first = queue.claim()
    assert queue.requeue("a", first["lease_token"])
    second = queue.claim()
    assert not queue.requeue("a", first["lease_token"])
    assert queue.complete("a", second["lease_token"], None)


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_read_only_queue_polls_do_not_rewrite_state(tmp_path, backend, monkeypatch):
    path = tmp_path / "queue"
    queue = JobQueue(path=path, backend=backend)
    queue.enqueue({"id": "a"})
    statements = []
    connect = queue._store._connect
    replacements = []

    def traced_connect():
        db = connect()
        db.set_trace_callback(statements.append)
        return db

    monkeypatch.setattr(queue._store, "_connect", traced_connect)
    if backend == "file":
        monkeypatch.setattr(storage, "_replace_json", lambda *_: replacements.append(True))
    queue.depth()
    queue.ticket("a")
    queue.get("a")
    queue.events("a")
    assert not any(statement.lstrip().upper().startswith("UPDATE") for statement in statements)
    if backend == "file":
        assert replacements == []


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_missing_or_corrupt_store_fails_closed(tmp_path, backend):
    path = tmp_path / "queue"
    queue = JobQueue(path=path, backend=backend)
    queue.enqueue({"id": "a"})
    path.unlink()
    with pytest.raises(FileNotFoundError):
        JobQueue(path=path, backend=backend)


def test_file_corruption_is_not_silently_reset(tmp_path):
    path = tmp_path / "queue"
    queue = JobQueue(path=path)
    queue.enqueue({"id": "a"})
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        queue.depth()
    with pytest.raises(ValueError):
        JobQueue(path=path)


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_ledger_and_fingerprints_are_shared(tmp_path, backend):
    path = tmp_path / "ledger"
    a = Ledger(path, backend)
    b = Ledger(path, backend)
    a.record("j", "queued")
    b.record("j", "completed")
    assert a.states("j") == ["queued", "completed"]
    fp = tmp_path / "fingerprints"
    Fingerprints(fp).record("one", "error", "fix")
    Fingerprints(fp).record("two", "error", "fix")
    assert Fingerprints(fp).seen("one")["fix"] == "fix"
    if os.name != "nt":
        for file in tmp_path.iterdir():
            assert file.stat().st_mode & 0o077 == 0


def _abandoned_claim(path, backend, signal):
    queue = JobQueue(path=path, backend=backend)
    lease = queue.claim(3)
    signal.send((lease["job"]["id"], lease["lease_until"]))
    signal.close()
    time.sleep(60)


def _drain(path, backend):
    queue = JobQueue(path=path, backend=backend)
    while True:
        lease = queue.claim(30)
        if lease is None:
            return
        job_id = lease["job"]["id"]
        if not queue.complete(job_id, lease["lease_token"], {"id": job_id}):
            raise RuntimeError("completion lost its lease")


def _claim_and_hold(path, backend, ready, release):
    queue = JobQueue(path=path, backend=backend)
    claim = queue.claim(lane_caps={"local": 2})
    ready.put(claim["lane"] if claim else None)
    release.wait(30)


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_lane_caps_are_atomic_across_processes(tmp_path, backend):
    path = str(tmp_path / "queue")
    queue = JobQueue(path=path, backend=backend, lane_caps={"local": 2})
    for lane, job in (("local", {"target": "generic"}),
                      ("github", {"target": "github"}),
                      ("phone", {"target": "qwen4"})):
        for n in range(5):
            queue.enqueue({"id": f"{lane}-{n}", **job})
    context = multiprocessing.get_context("spawn")
    ready = context.Queue()
    release = context.Event()
    workers = [context.Process(target=_claim_and_hold,
                               args=(path, backend, ready, release))
               for _ in range(10)]
    try:
        for worker in workers:
            worker.start()
        claims = [ready.get(timeout=30) for _ in workers]
        assert claims.count("local") == 2
        assert claims.count("github") == 1
        assert claims.count("phone") == 1
        assert claims.count(None) == 6
    finally:
        release.set()
        for worker in workers:
            worker.join(30)
            if worker.is_alive():
                worker.terminate()
                worker.join()
        ready.close()
    assert all(worker.exitcode == 0 for worker in workers)


@pytest.mark.parametrize("backend", ["file", "sqlite"])
def test_killed_workers_do_not_lose_or_double_complete_jobs(tmp_path, backend):
    path = str(tmp_path / "queue")
    queue = JobQueue(path=path, backend=backend,
                     lane_caps={f"test-{n}": 1 for n in range(4)})
    ids = [str(n) for n in range(80)]
    for job_id in ids:
        queue.enqueue({"id": job_id}, lane=f"test-{int(job_id) % 4}")
    context = multiprocessing.get_context("spawn")
    abandoned = []
    processes = []
    for _ in range(4):
        receive, send = context.Pipe(duplex=False)
        process = context.Process(target=_abandoned_claim, args=(path, backend, send))
        process.start()
        send.close()
        processes.append((process, receive))
    try:
        for process, receive in processes:
            assert receive.poll(20)
            abandoned.append(receive.recv())
            receive.close()
    finally:
        for process, receive in processes:
            receive.close()
            if process.is_alive():
                process.terminate()
            process.join(20)
            assert not process.is_alive()
    assert len({job_id for job_id, _ in abandoned}) == 4
    time.sleep(max(0, max(until for _, until in abandoned) - time.time()) + 0.1)
    workers = [context.Process(target=_drain, args=(path, backend)) for _ in range(4)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
        if worker.is_alive():
            worker.terminate()
            worker.join()
            pytest.fail("worker did not finish")
        assert worker.exitcode == 0
    assert queue.depth() == 0
    for job_id in ids:
        assert queue.get(job_id)["result"] == {"id": job_id}
        assert [e["state"] for e in queue.events(job_id)].count("completed") == 1
