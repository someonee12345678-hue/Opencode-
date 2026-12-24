"""Single narrow gate: FIFO, position + ETA on entry."""

from factory.queue import JobQueue


def test_every_job_gets_a_ticket_with_eta():
    queue = JobQueue(eta_seconds_per_job=40.0)
    first = queue.enqueue({"id": "a"})
    second = queue.enqueue({"id": "b"})
    assert first == {
        "id": "a",
        "position": 1,
        "eta_seconds": 40.0,
        "queued_at": first["queued_at"],
    }
    assert second["position"] == 2
    assert second["eta_seconds"] == 80.0


def test_fifo_order_and_depth():
    queue = JobQueue()
    queue.enqueue({"id": "a"})
    queue.enqueue({"id": "b"})
    assert queue.depth() == 2
    assert queue.pop()["id"] == "a"
    assert queue.pop()["id"] == "b"
    assert queue.pop() is None
    assert queue.depth() == 0


def test_ticket_lookup_after_enqueue():
    queue = JobQueue(eta_seconds_per_job=10.0)
    queue.enqueue({"id": "x"})
    queue.enqueue({"id": "y"})
    ticket = queue.ticket("y")
    assert ticket["position"] == 2
    assert queue.ticket("missing")["position"] == 0


def test_snapshot_omits_unrepresentable_queue_timestamp():
    queue = JobQueue()
    queue.enqueue({"id": "out-of-range", "_queued": 1e300})
    snapshot = queue.snapshot()
    assert len(snapshot) == 1
    assert snapshot[0]["job_id"].startswith("factory-")
    assert snapshot[0]["queued_at"] is None


def test_pop_skips_busy_lane_without_reordering_it():
    queue = JobQueue()
    queue.enqueue({"id": "a", "target": "busy"})
    queue.enqueue({"id": "b", "target": "ready"})
    assert queue.pop(lambda job: job["target"] == "ready")["id"] == "b"
    assert queue.pop()["id"] == "a"


def test_concurrent_queue_operations_do_not_lose_jobs():
    from concurrent.futures import ThreadPoolExecutor

    queue = JobQueue()
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda number: queue.enqueue({"id": str(number)}), range(200)))
        jobs = list(pool.map(lambda _: queue.pop(), range(200)))
    assert len({job["id"] for job in jobs}) == 200
    assert queue.depth() == 0
