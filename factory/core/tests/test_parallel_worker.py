import threading

from factory.server import FactoryApp


def test_slow_lane_does_not_block_another_lane(config):
    config["workers"] = {"max_workers": 2, "lane_caps": {"github": 2, "local": 1}}
    app = FactoryApp(config)
    started = threading.Event()
    release = threading.Event()
    complete = threading.Event()

    def run(job):
        if job["id"] == "slow":
            started.set()
            release.wait(5)
        else:
            complete.set()

    app._run_job = run
    app.queue.enqueue({"id": "slow", "origin": "github"})
    app.queue.enqueue({"id": "same-lane", "origin": "github"})
    app.queue.enqueue({"id": "local", "target": "generic"})
    worker = app.start_worker(interval=0.01)
    try:
        assert started.wait(2)
        assert complete.wait(2)
        assert app.queue.depth() == 1
    finally:
        app._stop.set()
        release.set()
        worker.join(timeout=3)
    assert not worker.is_alive()


def test_failed_job_is_requeued_without_exception_details(config):
    app = FactoryApp(config)
    app.queue.enqueue({"id": "bad", "target": "generic"})
    job = app._claim()

    def fail(_):
        raise ValueError("private data")

    app._run_job = fail
    app._execute_claimed(job, 0.01)
    assert app.queue.pop()["id"] == "bad"
    assert "private data" not in repr(app.ledger.entries("bad"))
