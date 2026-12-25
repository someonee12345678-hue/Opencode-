"""Shared canonical queue migration and factory compatibility."""

from factory.queue import JobQueue
from factory.server import FactoryApp


def test_factory_migrates_legacy_queue_and_uses_shared_job_store(tmp_path, monkeypatch):
    shared = tmp_path / "shared.sqlite3"
    queue_path = tmp_path / "legacy-queue.json"
    legacy = JobQueue(path=queue_path, backend="file")
    legacy.enqueue({
        "id": "migrated-job", "text": "public example", "target": "generic",
        "privacy": "public",
    })
    config = {
        "chatbot": {"adapter": "mock"},
        "storage": {
            "ledger": str(tmp_path / "ledger.jsonl"),
            "fingerprints": str(tmp_path / "fingerprints.json"),
            "queue": str(queue_path), "factory_cache": str(tmp_path / "cache"),
        },
        "publish": {"artifacts": str(tmp_path / "artifacts")},
    }
    monkeypatch.setenv("OPENCODE_JOBS_DB", str(shared))

    app = FactoryApp(config)
    try:
        assert [event["state"] for event in app.queue.events("migrated-job")] == ["queued"]
        claim = app.queue.claim()
        assert claim["job"]["id"] == "migrated-job"
        assert app.job_store.get("migrated-job")["status"] == "running"
        # One meaning of success (acceptance fix): completion needs a
        # recorded passing test proof, not just the word "done".
        proof_result = {
            "status": "done",
            "proof": {"ok": True, "steps": [{"step": 1, "checks": {"ok": True}}]},
        }
        assert app.queue.complete(
            "migrated-job", claim["lease_token"], proof_result,
        )
        assert app.queue.complete(
            "migrated-job", claim["lease_token"], proof_result,
        )
        assert app.queue.get("migrated-job")["state"] == "completed"
        assert app.job_store.depth() == 0
    finally:
        app.job_store.close()
