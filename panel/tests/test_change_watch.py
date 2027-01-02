import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from factory.core.factory.change_watch import ChangeWatcher


class ChangeWatchTests(unittest.TestCase):
    def test_baseline_change_retry_and_measured_result(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.json"
            url = "https://example.invalid/releases"
            path.write_text(json.dumps({"lanes": [{
                "name": "sample", "tested": "tested", "limits_v2": [],
                "capability_profile": {"bars_version": "v0", "measured": {
                    "T9": {"score": 1, "run_id": "CERT-old", "hard_gates_passed": True}
                }},
                "watch": [{"kind": "page", "url": url}],
            }]}))
            page = ["<main>Version one</main><footer>One</footer>"]
            jobs = {}
            watcher = ChangeWatcher(path, lambda _: page[0], lambda job: jobs.setdefault(job["id"], job))
            self.assertEqual(watcher.run_nightly(date(2027, 1, 1)), [])
            page[0] = "<main>Version one</main><footer>Two</footer>"
            self.assertEqual(watcher.run_nightly(date(2027, 1, 2)), [])
            page[0] = "<main>Version two</main>"
            ids = watcher.run_nightly(date(2027, 1, 3))
            self.assertEqual(len(ids), 1)
            self.assertEqual(watcher.run_nightly(date(2027, 1, 3)), [])
            self.assertEqual(json.loads(path.read_text())["lanes"][0]["tested"], "untested")
            limit = {"kind": "requests", "value": 30, "window": "day", "reset_rule": "rolling",
                     "source": f"measured: {ids[0]}", "confidence": "high", "error": None}
            watcher.record_result(ids[0], [limit])
            watcher.record_result(ids[0], [limit])
            self.assertEqual(json.loads(path.read_text())["lanes"][0]["limits_v2"], [limit])
            # The retest only measured limits, not task certification.
            self.assertEqual(json.loads(path.read_text())["lanes"][0]
                             ["capability_profile"]["measured"], {})

    def test_feed_and_release_metadata_does_not_trigger_retest(self):
        from factory.core.factory.change_watch import source_digest

        first = "<rss><channel><title>First</title><item><title>v1</title></item></channel></rss>"
        self.assertEqual(source_digest("rss", first),
                         source_digest("rss", first.replace("First", "Feed")))
        self.assertNotEqual(source_digest("rss", first),
                            source_digest("rss", first.replace("v1", "v2")))
        first = '[{"tag_name":"v1","body":"fixed","download_count":1}]'
        self.assertEqual(source_digest("github_releases", first),
                         source_digest("github_releases", first.replace('count":1', 'count":2')))
        with self.assertRaises(ValueError):
            source_digest("atom", "<!DOCTYPE feed><feed/>")

    def test_failed_enqueue_is_retried_from_durable_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.json"
            path.write_text(json.dumps({"lanes": [{
                "name": "sample", "tested": "tested",
                "watch": [{"kind": "status", "url": "https://example.invalid/status"}],
            }]}))
            page = ["Available"]
            attempts = []

            def enqueue(job):
                attempts.append(job["id"])
                if len(attempts) == 1:
                    raise OSError("synthetic queue outage")

            watcher = ChangeWatcher(path, lambda _: page[0], enqueue)
            watcher.run_nightly(date(2027, 1, 1))
            page[0] = "Maintenance"
            with self.assertRaises(OSError):
                watcher.run_nightly(date(2027, 1, 2))
            self.assertEqual(watcher.run_nightly(date(2027, 1, 2)), attempts[:1])
            self.assertEqual(attempts[0], attempts[1])
