import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from panel.controller import Controller, send_heartbeats
from panel.tests.test_panel import available, job, lane


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        score_env = patch.dict(
            os.environ,
            {"PANEL_LANE_SCORE_PATH": str(self.path / "lane-scores.sqlite")},
        )
        score_env.start()
        self.addCleanup(score_env.stop)
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.lanes = [lane("laptop", target="laptop", kid_safe=True),
                      lane("phone", target="phone"), lane("cloud")]
        self.controller = self.make_controller()
        self.addCleanup(lambda: self.controller.close() if self.controller else None)

    def make_controller(self, **kwargs):
        return Controller(self.path / "state", lanes=self.lanes, status_path=self.path / "status.md",
                          clock=lambda: self.now, **kwargs)

    def heartbeat(self, **changes):
        value = {"node_id": "phone", "model_id": "example", "tier": "local",
                 "queue_depth": 0, "current_job": None, "power": "ac", "disk": "ok",
                 "ram": "ok", "last_error": None, "allowance_state": "unknown",
                 "sequence": 1, "progress_version": 1, "signature": "example-signature"}
        value.update(changes)
        return value

    def test_queue_routes_privacy_and_persists_without_output(self):
        self.controller.close()
        self.controller = self.make_controller(heartbeat_verifier=lambda _: True)
        self.controller.heartbeat(self.heartbeat(node_id="laptop"))
        self.controller.heartbeat(self.heartbeat())
        kid = job(target="laptop", privacy="kid", payload_ref="local-reference")
        owner = job(privacy="micah", payload_ref="local-reference")
        self.controller.submit(kid)
        self.controller.submit(owner)
        self.controller.run_queue(execute=lambda *_: "private-result", allowance=available)
        jobs = {row["id"]: row for row in self.controller.jobs()}
        self.assertEqual((jobs[kid["id"]]["state"], jobs[kid["id"]]["lane"]), ("done", "laptop"))
        self.assertEqual(jobs[owner["id"]]["lane"], "phone")
        self.assertNotIn("private-result", (self.path / "state" / "controller.sqlite3").read_bytes().decode("latin1"))
        self.controller.close()
        self.controller = self.make_controller()
        self.assertEqual(len(self.controller.jobs()), 2)
        with self.assertRaises(ValueError):
            self.controller.submit(kid)

    def test_silent_local_node_is_not_selected(self):
        task = job(target="laptop", privacy="kid", payload_ref="local-reference")
        self.controller.submit(task)
        self.controller.run_queue(execute=lambda *_: self.fail("silent node"), allowance=available)
        self.assertEqual(self.controller.jobs()[0]["state"], "blocked")
        self.controller.close()
        self.controller = self.make_controller(heartbeat_verifier=lambda _: True)
        self.controller.heartbeat(self.heartbeat(node_id="laptop"))
        self.controller.run_queue()
        self.assertEqual(self.controller.jobs()[0]["state"], "queued")
        self.assertEqual(self.controller.jobs()[0]["lane"], "laptop")
        self.now += timedelta(seconds=90)
        second = job(target="laptop", privacy="kid", payload_ref="local-reference")
        self.controller.submit(second)
        self.controller.run_queue()
        self.assertEqual(self.controller.jobs()[1]["state"], "blocked")

    def test_private_inline_content_is_rejected(self):
        with self.assertRaises(ValueError):
            self.controller.submit(job(privacy="kid", target="laptop", payload={"text": "example"}))

    def test_owner_approval_is_required_for_deletion(self):
        self.controller.close()
        self.lanes[2]["capabilities"]["control"] = "ok"
        self.controller = self.make_controller(approval_verifier=lambda _, proof: proof == "approved")
        delete = job(kind="control", payload={"action": "delete_model"}, sig="signature")
        self.assertEqual(self.controller.submit(delete), "approval")
        self.assertEqual(self.controller.approvals(), [delete["id"]])
        self.assertEqual(self.controller.approval_items()[0]["requested_by"],
                         "unknown — not recorded")
        self.assertEqual(self.controller.approval_items()[0]["approval_effect"],
                         "Run the delete_model control action.")
        self.controller.run_queue(execute=lambda *_: self.fail("unapproved"), allowance=available,
                                  verify_signature=lambda _: True)
        with self.assertRaises(PermissionError):
            self.controller.decide(delete["id"], approve=True, proof="no")
        self.controller.decide(delete["id"], approve=True, proof="approved")
        self.controller.run_queue(verify_signature=lambda _: True)
        self.assertEqual(self.controller.jobs()[0]["state"], "queued")
        with self.assertRaises(ValueError):
            self.controller.submit(job(kind="control", payload={"action": "unclassified"}, sig="signature"))

    def test_approval_metadata_survives_restart_and_legacy_rows_stay_unknown(self):
        task = job(approval="micah")
        self.controller.submit(task)
        expected = self.controller.approval_items()[0]
        self.controller.close()
        self.controller = self.make_controller()
        self.assertEqual(self.controller.approval_items()[0], expected)

        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET requested_by=NULL,approval_effect=NULL WHERE id=?",
                (task["id"],),
            )
        self.controller.close()
        self.controller = self.make_controller()
        legacy = self.controller.approval_items()[0]
        self.assertEqual(legacy["requested_by"], "unknown — not recorded")
        self.assertEqual(legacy["approval_effect"], "unknown — not recorded")

    def test_approval_metadata_does_not_mutate_signed_envelope(self):
        self.controller.close()
        for item in self.lanes:
            item["capabilities"]["control"] = "ok"
        self.controller = self.make_controller(
            approval_verifier=lambda _job_id, proof: proof == "verified",
        )
        task = job(kind="control", payload={"action": "pause_queue"},
                   sig="signed-example", approval="micah")
        self.controller.submit(task)
        stored = self.controller.db.execute(
            "SELECT envelope FROM jobs WHERE id=?", (task["id"],),
        ).fetchone()[0]
        self.assertEqual(json.loads(stored), task)
        self.controller.decide(task["id"], approve=True, proof="verified")
        self.controller.run_queue(
            execute=lambda *_: "done", allowance=available,
            verify_signature=lambda candidate: candidate == task,
        )
        self.assertEqual(self.controller.jobs()[0]["state"], "done")

    def test_ordinary_work_does_not_wait_for_approval(self):
        self.assertEqual(self.controller.submit(job()), "queued")
        self.assertEqual(self.controller.approvals(), [])

    def test_job_stays_queued_without_executor_then_runs_later(self):
        task = job()
        self.controller.submit(task)
        self.controller.run_once()
        self.assertEqual(self.controller.jobs()[0]["state"], "queued")
        self.controller.close()
        self.controller = self.make_controller()
        calls = []
        self.controller.run_once(execute=lambda lane, _: calls.append(lane["name"]) or "ok",
                                 allowance=available)
        self.assertEqual(calls, ["cloud"])
        self.assertEqual(self.controller.jobs()[0]["state"], "done")

    def test_stalled_takeover_resumes_on_validated_lane_with_ledger_note(self):
        self.controller.meters = {"cloud": lambda: {"warning": "exhausted"}}
        task = job()
        self.controller.submit(task)
        self.controller.run_queue(execute=lambda *_: self.fail("exhausted lane executed"),
                                  allowance=available)
        self.assertEqual(self.controller.jobs()[0]["state"], "blocked")
        self.controller.router.ledger.append(
            event="decision", lane="cloud", kind="code", privacy="public",
            error="allowance_exhausted", next_action="stalled", reference=task["id"],
        )
        self.assertTrue(self.controller.takeover(task["id"], "cloud"))
        self.controller.meters = {}
        handoffs = []
        self.controller.run_queue(
            execute=lambda lane_info, resumed: handoffs.append(
                (lane_info["name"], resumed["payload"].get("handoff_note"))
            ) or "complete",
            allowance=available,
        )
        self.assertEqual(self.controller.jobs()[0]["state"], "done")
        self.assertEqual(handoffs[0][0], "cloud")
        self.assertIn("allowance_exhausted", handoffs[0][1])

    def test_live_takeover_fences_the_running_job(self):
        task = job()
        self.controller.submit(task)
        seen = []

        def execute(lane_info, current):
            seen.append(lane_info["name"])
            if len(seen) == 1:
                # Owner-approved takeover lands while the job is running.
                self.assertTrue(self.controller.takeover(task["id"], "cloud"))
                return "old-lane-result"
            return "new-lane-result"

        self.controller.run_queue(execute=execute, allowance=available)
        row = self.controller.jobs()[0]
        # The in-flight result was fenced off: not done, re-queued for the
        # takeover lane with its handoff note kept.
        self.assertEqual(row["state"], "queued")
        fence = self.controller.db.execute(
            "SELECT takeover_lane FROM jobs WHERE id=?", (task["id"],),
        ).fetchone()
        self.assertEqual(fence[0], "cloud")
        self.controller.run_queue(execute=execute, allowance=available)
        row = self.controller.jobs()[0]
        self.assertEqual(row["state"], "done")
        self.assertEqual(row["lane"], "cloud")
        self.assertEqual(seen, ["cloud", "cloud"])

    def test_takeover_refused_for_queued_job(self):
        task = job()
        self.controller.submit(task)
        self.assertFalse(self.controller.takeover(task["id"], "cloud"))

    def test_unrun_job_stays_in_stalled_list_after_a_day(self):
        self.controller.submit(job())
        self.now += timedelta(days=1)
        self.controller.run_once()
        self.assertEqual(self.controller.jobs()[0]["state"], "queued")
        self.assertEqual(len(self.controller.stalled()), 1)

    def test_restart_requeues_legacy_selected_job(self):
        task = job()
        self.controller.submit(task)
        with self.controller.db:
            self.controller.db.execute("UPDATE jobs SET state='selected' WHERE id=?", (task["id"],))
        self.controller.close()
        self.controller = self.make_controller()
        self.assertEqual(self.controller.jobs()[0]["state"], "queued")

    def test_heartbeat_verification_replay_and_silence(self):
        with self.assertRaises(PermissionError):
            self.controller.heartbeat(self.heartbeat())
        self.assertEqual(self.controller.nodes(["phone"])["phone"]["status"], "grey")
        self.controller.close()
        self.controller = self.make_controller(heartbeat_verifier=lambda _: True)
        self.controller.heartbeat(self.heartbeat())
        self.assertEqual(self.controller.nodes()["phone"]["status"], "green")
        self.assertNotIn("signature", self.controller.nodes()["phone"]["heartbeat"])
        with self.assertRaises(ValueError):
            self.controller.heartbeat(self.heartbeat())
        self.controller.heartbeat(self.heartbeat(sequence=2, last_error="offline"))
        self.assertEqual(self.controller.nodes()["phone"]["status"], "amber")
        self.now += timedelta(seconds=90)
        self.assertEqual(self.controller.nodes()["phone"]["status"], "grey")

    def test_phone_heartbeat_optional_telemetry(self):
        self.controller.close()
        self.controller = self.make_controller(heartbeat_verifier=lambda _: True)
        self.controller.heartbeat(self.heartbeat(battery=75, charging=True, wifi=False))
        value = self.controller.nodes()["phone"]["heartbeat"]
        self.assertEqual((value["battery"], value["charging"], value["wifi"]),
                         (75, True, False))
        for field, invalid in (("battery", True), ("battery", -1), ("battery", 101),
                               ("charging", 1), ("wifi", None)):
            with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                self.controller.heartbeat(self.heartbeat(sequence=2, **{field: invalid}))
        with self.assertRaises(ValueError):
            self.controller.heartbeat(self.heartbeat(sequence=2, unexpected=True))

    def test_stalled_after_a_day_even_with_heartbeats(self):
        self.controller.close()
        self.controller = self.make_controller(heartbeat_verifier=lambda _: True)
        task = job()
        self.controller.submit(task)
        self.controller.expect_node("laptop")
        self.controller.heartbeat(self.heartbeat())
        self.now += timedelta(hours=24) - timedelta(seconds=1)
        self.controller.heartbeat(self.heartbeat(sequence=2))
        self.assertEqual(self.controller.stalled(), [])
        self.now += timedelta(seconds=1)
        stalled = self.controller.stalled()
        self.assertIn({"type": "node", "id": "phone"}, stalled)
        self.assertIn({"type": "node", "id": "laptop"}, stalled)
        self.assertIn({"type": "lane", "id": task["id"], "job_id": task["id"]}, stalled)
        self.controller.heartbeat(self.heartbeat(sequence=3, progress_version=2))
        self.assertNotIn({"type": "node", "id": "phone"}, self.controller.stalled())

    def test_usage_sources_and_unknown(self):
        self.controller.usage_sources = {"phone": lambda: {"used": 4, "left": 6},
                                         "cloud": lambda: {"used": -1, "left": 0}}
        self.controller.run_once()
        page = (self.path / "status.md").read_text()
        self.assertIn("| phone | 4 | 6 |", page)
        self.assertIn("| laptop | unknown | unknown |", page)
        self.assertIn("| cloud | unknown | 0 |", page)

    def test_notifier_receives_stalled_work(self):
        alerts = []
        self.controller.close()
        for item in self.lanes:
            item["on"] = False
        self.controller = self.make_controller(notifier=alerts.append)
        task = job()
        self.controller.submit(task)
        self.controller.run_once()
        self.assertEqual(alerts, [[{
            "type": "lane", "id": task["id"], "job_id": task["id"],
        }]])
        self.now += timedelta(hours=24)
        self.controller.run_once()
        self.assertEqual(alerts, [self.controller.stalled()])

    def test_stall_notification_is_cleared_when_node_progress_resumes(self):
        class Notifier:
            def __init__(self):
                self.stalls = []
                self.recoveries = []

            def __call__(self, items):
                self.stalls.extend(items)

            def cleared(self, item):
                self.recoveries.append(item)

        notifier = Notifier()
        self.controller.close()
        self.controller = self.make_controller(
            heartbeat_verifier=lambda _: True, notifier=notifier
        )
        self.controller.expect_node("phone")
        self.now += timedelta(days=1)
        self.controller.run_once()
        self.assertEqual(notifier.stalls, [{"type": "node", "id": "phone"}])
        self.controller.heartbeat(self.heartbeat())
        self.assertEqual(notifier.recoveries, [{"type": "node", "id": "phone"}])

    def test_queued_executor_result_remains_pending(self):
        task = job()
        self.controller.submit(task)
        self.controller.run_queue(execute=lambda *_: {"status": "queued"}, allowance=available)
        queued = self.controller.jobs()[0]
        self.assertEqual(queued["state"], "queued")
        self.assertEqual(queued["lane"], "cloud")

    def test_scrape_completion_is_recorded_without_result_content(self):
        self.lanes[2]["capabilities"]["scrape"] = "ok"
        task = job(kind="scrape")
        self.controller.submit(task)
        self.controller.run_queue(
            execute=lambda *_: {"status": "done", "result": "fictional scrape content"},
            allowance=available,
        )
        ledger = (self.path / "state" / "routing.jsonl").read_text()
        record = json.loads(ledger.splitlines()[-1])
        self.assertEqual(record["event"], "scrape_result")
        self.assertEqual(record["reference"], task["id"])
        self.assertNotIn("fictional scrape content", ledger)

    def test_crash_recovery_does_not_replay_and_requires_verified_completion(self):
        task = job()
        self.controller.submit(task)
        with self.controller.db:
            self.controller.db.execute("UPDATE jobs SET state='running'")
        self.controller.close()
        self.controller = self.make_controller(completion_verifier=lambda _, proof: proof == "confirmed")
        self.controller.run_queue(execute=lambda *_: self.fail("replayed"), allowance=available)
        self.assertEqual(self.controller.jobs()[0]["state"], "uncertain")
        with self.assertRaises(PermissionError):
            self.controller.finish(task["id"], succeeded=True, proof="no")
        self.controller.finish(task["id"], succeeded=True, proof="confirmed")
        self.assertEqual(self.controller.jobs()[0]["state"], "done")

    def test_execution_failure_is_not_replayed_without_retry_safe(self):
        task = job()
        self.controller.submit(task)
        calls = []

        def execute(item, _):
            calls.append(item["name"])
            raise RuntimeError("unknown outcome")

        self.controller.run_queue(execute=execute, allowance=available)
        self.assertEqual(calls, ["cloud"])
        self.assertEqual(self.controller.jobs()[0]["state"], "uncertain")
        self.controller.run_queue(execute=execute, allowance=available)
        self.assertEqual(calls, ["cloud"])

    def test_explicit_safe_failure_uses_backup(self):
        self.lanes.extend([lane("backup")])
        self.controller.close()
        self.controller = self.make_controller()
        task = job()
        self.controller.submit(task)
        calls = []

        def execute(item, _):
            calls.append(item["name"])
            return {"status": "failed", "retry_safe": True} if item["name"] == "cloud" else "ok"

        self.controller.run_queue(execute=execute, allowance=available)
        self.assertEqual(calls, ["cloud", "backup"])
        self.assertEqual(self.controller.jobs()[0]["state"], "done")

    def test_failed_or_rejected_result_requires_reconciliation(self):
        for result in ({"status": "failed"}, {"passed": False}):
            task = job()
            self.controller.submit(task)
            self.controller.run_queue(execute=lambda *_: result, allowance=available)
            state = next(row["state"] for row in self.controller.jobs() if row["id"] == task["id"])
            self.assertEqual(state, "uncertain")

    def test_state_directory_is_single_writer(self):
        with self.assertRaises(RuntimeError):
            self.make_controller()

    def test_existing_nonprivate_directory_is_not_modified(self):
        state = self.path / "shared"
        state.mkdir(mode=0o755)
        state.chmod(0o755)
        with self.assertRaises(ValueError):
            Controller(state, lanes=self.lanes)
        self.assertEqual(state.stat().st_mode & 0o777, 0o755)

    def test_sender_signs_and_sends_every_30_seconds(self):
        sent = []

        class Stop:
            def is_set(self):
                return False

            def wait(self, seconds):
                self.seconds = seconds
                return True

        stop = Stop()
        send_heartbeats(lambda: {"node_id": "phone"}, lambda _: "signed", sent.append, stop)
        self.assertEqual(sent, [{"node_id": "phone", "signature": "signed"}])
        self.assertEqual(stop.seconds, 30)

    def test_verified_job_progress_resets_stall_clock(self):
        self.controller.close()
        self.lanes[2]["automatic"] = False
        self.controller = self.make_controller(completion_verifier=lambda _, proof: proof == "confirmed")
        task = job()
        self.controller.submit(task)
        self.controller.run_queue()
        self.now += timedelta(hours=24)
        self.assertTrue(self.controller.stalled())
        with self.assertRaises(PermissionError):
            self.controller.progress(task["id"], proof="no")
        self.controller.progress(task["id"], proof="confirmed")
        self.assertEqual(self.controller.stalled(), [])

    def test_pruning_removes_terminal_envelope_but_retains_deduplication(self):
        task = job(payload={"text": "example"})
        self.controller.submit(task)
        self.controller.run_queue(execute=lambda *_: "ok", allowance=available)
        self.now += timedelta(days=30)
        self.controller.prune()
        self.assertEqual(self.controller.db.execute("SELECT envelope FROM jobs").fetchone()[0], "{}")
        self.assertEqual(self.controller.job_store.get(task["id"])["job"], {})
        with self.assertRaises(ValueError):
            self.controller.submit(task)


if __name__ == "__main__":
    unittest.main()
