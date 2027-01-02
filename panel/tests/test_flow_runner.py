import json
import tempfile
import threading
import unittest
from pathlib import Path
from uuid import uuid4

from panel.controller import Controller
from panel.flow_runner import FlowRunner
from panel.register import load_register
from panel.tests.test_panel import certified_fixture, fixture_register


def node(node_id, kind, config):
    return {
        "id": node_id,
        "kind": kind,
        "config": config,
        "position": {"x": 0, "y": 0},
    }


def edge(source, target, output):
    return {"source": source, "target": target, "output": output}


def task_flow(*, privacy="public", approval="none", task_id="task"):
    nodes = [
        node("manual", "trigger_manual", {}),
        node(task_id, "task", {
            "kind": "chat",
            "payload": {"prompt": "ordinary test prompt"},
            "privacy": privacy,
            "target": "laptop" if privacy == "kid" else "any",
            "approval": approval,
        }),
        node("output", "output", {"kind": "chat"}),
    ]
    connections = [edge("manual", task_id, "triggered")]
    connections.extend(
        edge(task_id, "output", output)
        for output in ("success", "failed", "needs_approval", "stalled")
    )
    return {
        "id": "runner-flow",
        "name": "Runner test",
        "version": "flow/1",
        "nodes": nodes,
        "connections": connections,
    }


class FlowRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.controller = self.make_controller()
        self.runner = FlowRunner(None, self.controller)
        self.addCleanup(self.close)

    def make_controller(self, **kwargs):
        lanes = kwargs.pop("lanes", [])
        return Controller(
            self.root / "controller",
            lanes=lanes,
            status_path=self.root / "status.md",
            **kwargs,
        )

    def close(self):
        if self.runner is not None:
            self.runner.close()
            self.runner = None
        if self.controller is not None:
            self.controller.close()
            self.controller = None

    def test_task_submission_is_durable_idempotent_and_does_not_copy_flow_json(self):
        flow = task_flow()
        run_id = str(uuid4())
        first = self.runner.start(flow, run_id=run_id)
        self.assertEqual(first["status"], "waiting")
        self.assertEqual(len(self.controller.jobs()), 1)

        second = self.runner.start(flow, run_id=run_id)
        self.assertEqual(second["status"], "waiting")
        self.assertEqual(len(self.controller.jobs()), 1)
        self.assertNotIn(
            b"ordinary test prompt",
            (self.root / "controller" / "flow_runs.sqlite3").read_bytes(),
        )

        job_id = self.controller.jobs()[0]["id"]
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='done' WHERE id=?", (job_id,),
            )
        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["nodes"][1]["output"], "success")
        self.assertNotIn("prompt", str(result))

    def test_private_prompt_is_not_submitted_and_stalls(self):
        result = self.runner.start(task_flow(privacy="kid"))
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(result["reason"], "private_payload_reference_required")
        self.assertEqual(self.controller.jobs(), [])
        self.assertNotIn("ordinary test prompt", str(result))

    def test_user_flow_cannot_override_trusted_legal_classification(self):
        flow = task_flow()
        flow["nodes"][1]["config"]["legal"] = False
        with self.assertRaisesRegex(ValueError, "^invalid flow$"):
            self.runner.start(flow)
        self.assertEqual(self.controller.jobs(), [])

    def test_runner_rejects_repository_local_persistent_state(self):
        with self.assertRaisesRegex(ValueError, "^flow state must be outside the repository$"):
            FlowRunner(Path(__file__).resolve().parents[1] / ".flow-runner-state", self.controller)

    def test_restart_with_uncertain_controller_job_never_resubmits(self):
        flow = task_flow()
        run_id = str(uuid4())
        self.runner.start(flow, run_id=run_id)
        job_id = self.controller.jobs()[0]["id"]
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='running' WHERE id=?", (job_id,),
            )

        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller()
        self.runner = FlowRunner(None, self.controller)

        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(len(self.controller.jobs()), 1)
        self.assertEqual(self.controller.jobs()[0]["state"], "uncertain")

    def test_retry_does_not_reexecute_failure_without_retry_safe_evidence(self):
        flow = {
            "id": "retry-flow",
            "name": "Retry safety",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "retry safety test"},
                }),
                node("retry", "retry", {"max_attempts": 2}),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "task", "triggered"),
                edge("task", "output", "success"),
                edge("task", "retry", "failed"),
                edge("task", "output", "needs_approval"),
                edge("task", "output", "stalled"),
                edge("retry", "task", "retry"),
                edge("retry", "output", "exhausted"),
            ],
        }
        run_id = str(uuid4())
        self.runner.start(flow, run_id=run_id)
        job_id = self.controller.jobs()[0]["id"]
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='failed' WHERE id=?", (job_id,),
            )
        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["reason"], "retry_safety_unavailable")
        self.assertEqual(len(self.controller.jobs()), 1)

    def test_approval_uses_controller_verifier_and_effect_still_fails_closed(self):
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(
            approval_verifier=lambda _job_id, proof: proof == "verified",
        )
        alerts = []
        self.runner = FlowRunner(None, self.controller, stall_alert=alerts.append)

        flow = {
            "id": "approval-flow",
            "name": "Approval test",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "approval test prompt"},
                    "approval": "micah",
                }),
                node("approval", "approval", {"approval": "micah"}),
                node("merge", "merge", {}),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "task", "triggered"),
                *[
                    edge("task", "approval", output)
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
                edge("approval", "merge", "approved"),
                edge("approval", "output", "rejected"),
                edge("approval", "output", "stalled"),
                edge("merge", "output", "success"),
                edge("merge", "output", "failed"),
                edge("merge", "output", "needs_approval"),
                edge("merge", "output", "stalled"),
            ],
        }
        run_id = str(uuid4())
        result = self.runner.start(flow, run_id=run_id)
        self.assertEqual(result["status"], "needs_approval")
        job_id = self.controller.approvals()[0]
        approval = self.controller.approval_items()[0]
        self.assertEqual(approval["requested_by"], "Flow approval-flow")
        self.assertEqual(approval["approval_effect"], "Run the approved flow task.")
        with self.assertRaises(PermissionError):
            self.controller.decide(job_id, approve=True, proof="unverified")
        self.controller.decide(job_id, approve=True, proof="verified")
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='done' WHERE id=?", (job_id,),
            )

        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(result["reason"], "effect_approval_binding_unavailable")
        self.assertEqual(len(self.controller.jobs()), 1)
        self.assertTrue(alerts)

    def test_denied_approval_never_traverses_approved_edge(self):
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(
            approval_verifier=lambda _job_id, proof: proof == "verified",
        )
        self.runner = FlowRunner(None, self.controller)
        flow = {
            "id": "denied-flow",
            "name": "Denied approval",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "approval test prompt"},
                    "approval": "micah",
                }),
                node("approval", "approval", {"approval": "micah"}),
                node("merge", "merge", {}),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "task", "triggered"),
                *[
                    edge("task", "approval", output)
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
                edge("approval", "merge", "approved"),
                edge("approval", "output", "rejected"),
                edge("approval", "output", "stalled"),
                edge("merge", "output", "success"),
                edge("merge", "output", "failed"),
                edge("merge", "output", "needs_approval"),
                edge("merge", "output", "stalled"),
            ],
        }
        run_id = str(uuid4())
        self.assertEqual(self.runner.start(flow, run_id=run_id)["status"], "needs_approval")
        job_id = self.controller.approvals()[0]
        self.controller.decide(job_id, approve=False, proof="verified")
        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("merge", [entry["node_id"] for entry in result["nodes"]])

    def test_check_does_not_treat_controller_done_as_independent_check(self):
        flow = {
            "id": "check-flow",
            "name": "Check gate",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "checker test prompt"},
                }),
                node("check", "check", {
                    "kind": "chat",
                    "field": "status",
                    "operator": "equals",
                    "value": "success",
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "task", "triggered"),
                *[
                    edge("task", "check", output)
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
                edge("check", "output", "passed"),
                edge("check", "output", "failed"),
            ],
        }
        run_id = str(uuid4())
        self.runner.start(flow, run_id=run_id)
        job_id = self.controller.jobs()[0]["id"]
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='done' WHERE id=?", (job_id,),
            )
        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(result["reason"], "trusted_checker_unavailable")

    def test_lane_selection_and_http_never_claim_unenforced_execution(self):
        self.runner.close()
        self.runner = None
        self.controller.close()
        lane = {
            "name": "cloud",
            "on": True,
            "owner_only": False,
            "capabilities": {"chat": "ok"},
            "target": "panel",
            "kid_safe": False,
            "provider": "openai",
            "automatic": True,
            "tier": "standard",
        }
        self.controller = self.make_controller(lanes=[certified_fixture(lane)])
        self.runner = FlowRunner(None, self.controller)
        flow = {
            "id": "lane-flow",
            "name": "Lane selection",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("lane", "lane_select", {"lane": "cloud", "kind": "chat"}),
                node("task", "task", {
                    "kind": "chat",
                    "payload": {"prompt": "ordinary test prompt"},
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "lane", "triggered"),
                edge("lane", "task", "selected"),
                edge("lane", "output", "manual"),
                edge("lane", "output", "stalled"),
                *[
                    edge("task", "output", output)
                    for output in ("success", "failed", "needs_approval", "stalled")
                ],
            ],
        }
        result = self.runner.start(flow)
        self.assertEqual(result["status"], "waiting")
        self.assertEqual(result["nodes"][1]["output"], "selected")
        self.assertNotIn("cloud", str(result))
        self.assertEqual(len(self.controller.jobs()), 1)
        self.controller.run_once()
        self.assertEqual(self.controller.jobs()[0]["lane"], "cloud")

        http_flow = {
            "id": "http-flow",
            "name": "HTTP request",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("request", "http_request", {
                    "method": "GET",
                    "url": "https://example.com/status",
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "request", "triggered"),
                edge("request", "output", "success"),
                edge("request", "output", "failed"),
                edge("request", "output", "stalled"),
            ],
        }
        jobs_before_http = len(self.controller.jobs())
        result = self.runner.start(http_flow)
        self.assertEqual(result["status"], "stalled")
        self.assertEqual(result["reason"], "http_executor_unavailable")
        self.assertEqual(len(self.controller.jobs()), jobs_before_http)

    def test_nonmanual_triggers_require_a_trusted_adapter(self):
        flow = {
            "id": "schedule-flow",
            "name": "Schedule trigger",
            "version": "flow/1",
            "nodes": [
                node("schedule", "trigger_schedule", {
                    "cron": "0 * * * *",
                    "timezone": "UTC",
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [edge("schedule", "output", "triggered")],
        }
        with self.assertRaisesRegex(PermissionError, "^trigger identity is not verified$"):
            self.runner.start(flow, trigger="schedule")

        self.runner.close()
        self.runner = None
        self.runner = FlowRunner(
            None, self.controller,
            trigger_verifier=lambda trigger, _flow: (
                "schedule-event-1" if trigger == "schedule" else None
            ),
        )
        result = self.runner.start(flow, trigger="schedule")
        self.assertEqual(result["status"], "completed")
        repeated = self.runner.start(flow, trigger="schedule")
        self.assertEqual(repeated["run_id"], result["run_id"])

    def test_starter_fixtures_wait_for_work_instead_of_claiming_success(self):
        fixture_dir = Path(__file__).parents[1] / "fixtures" / "flows"
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(lanes=fixture_register())
        self.runner = FlowRunner(None, self.controller)

        for path in sorted(fixture_dir.glob("starter-*.json")):
            flow = json.loads(path.read_text(encoding="utf-8"))
            trigger_kind = next(
                node["kind"] for node in flow["nodes"]
                if node["kind"].startswith("trigger_")
            )
            trigger = {
                "trigger_manual": "manual",
                "trigger_phone_state": "phone_state",
            }[trigger_kind]
            with self.subTest(fixture=path.name):
                if trigger == "phone_state":
                    jobs_before = self.controller.jobs()
                    with self.assertRaisesRegex(
                        PermissionError, "^trigger identity is not verified$",
                    ):
                        self.runner.start(flow, trigger=trigger)
                    self.assertEqual(self.controller.jobs(), jobs_before)
                    continue
                result = self.runner.start(flow, trigger=trigger)
                self.assertEqual(result["status"], "waiting")
                self.assertNotEqual(result["status"], "completed")
                self.assertEqual(result["node_id"], next(
                    node["id"] for node in flow["nodes"] if node["kind"] == "task"
                ))
        jobs = self.controller.jobs()
        self.assertEqual(len(jobs), 2)
        self.assertTrue(all(job["state"] == "queued" for job in jobs))

    def test_all_three_starters_run_end_to_end(self):
        # Every starter flow runs to completion with the outside world
        # mocked: controller jobs execute, phone jobs reconcile as done,
        # manual-lane jobs are finished with proof, the owner approval is
        # granted, and the merge effect goes to a recording mock sink
        # (never a real merge).
        from panel.tests.test_panel import available

        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(
            lanes=fixture_register(),
            approval_verifier=lambda _job_id, proof: proof == "verified",
            heartbeat_verifier=lambda _heartbeat: True,
            completion_verifier=lambda *_args: True,
        )
        self.controller.heartbeat({
            "node_id": "phone", "model_id": "example", "tier": "local",
            "queue_depth": 0, "current_job": None, "power": "ac",
            "disk": "ok", "ram": "ok", "last_error": None,
            "allowance_state": "unknown", "sequence": 1,
            "progress_version": 1, "signature": "example-signature",
        })
        effects = []
        self.runner = FlowRunner(
            None, self.controller,
            trigger_verifier=lambda trigger, _flow: (
                "phone-event-1" if trigger == "phone_state" else None
            ),
            effect_executor=lambda kind, _node, _flow: (
                effects.append(kind) or {"status": "success"}
            ),
        )
        fixture_dir = Path(__file__).parents[1] / "fixtures" / "flows"
        triggers = {
            "starter-copilot-issue.json": "manual",
            "starter-legal-engine-build.json": "manual",
            "starter-phone-coding-scraping-report.json": "phone_state",
        }
        for name, trigger in sorted(triggers.items()):
            flow = json.loads((fixture_dir / name).read_text(encoding="utf-8"))
            with self.subTest(fixture=name):
                result = self.runner.start(flow, trigger=trigger)
                for _ in range(30):
                    if result["status"] in {"completed", "failed", "stalled"}:
                        break
                    for job_id in list(self.controller.approvals()):
                        self.controller.decide(
                            job_id, approve=True, proof="verified")
                    for job in self.controller.jobs():
                        if job["state"] == "manual":
                            self.controller.finish(
                                job["id"], succeeded=True, proof="test")
                    self.controller.run_queue(
                        execute=lambda *_args: "ok",
                        allowance=available,
                        reconcile=lambda _lane, _job: {"status": "done"},
                    )
                    result = self.runner.resume(result["run_id"], flow)
                self.assertEqual(result["status"], "completed")
        # The copilot starter's merge ran exactly once, through the mock.
        self.assertEqual(effects, ["merge"])

    def test_http_and_check_execute_through_mock_callbacks(self):
        calls = []
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(lanes=[])
        self.runner = FlowRunner(
            None, self.controller,
            http_executor=lambda config: (calls.append(("http", config["url"])) or
                                         {"status": "success"}),
            check_executor=lambda node, previous: (
                calls.append(("check", node["id"], previous)) or {"passed": True}
            ),
        )
        flow = {
            "id": "mocked-nodes",
            "name": "Mocked nodes",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("request", "http_request", {
                    "method": "GET", "url": "https://example.com/status",
                }),
                node("check", "check", {
                    "kind": "chat", "field": "status",
                    "operator": "equals", "value": "success",
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "request", "triggered"),
                edge("request", "check", "success"),
                edge("request", "output", "failed"),
                edge("request", "output", "stalled"),
                edge("check", "output", "passed"),
                edge("check", "output", "failed"),
            ],
        }
        result = self.runner.start(flow)
        self.assertEqual(result["status"], "completed")
        self.assertIn(("http", "https://example.com/status"), calls)
        self.assertEqual(calls[-1][0:2], ("check", "check"))

    def test_parallel_split_and_join_execute_all_branch_outputs(self):
        flow = {
            "id": "parallel-flow",
            "name": "Parallel flow",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("parallel", "parallel", {"branches": ["left", "right"]}),
                node("left", "check", {
                    "kind": "chat", "field": "status",
                    "operator": "equals", "value": "success",
                }),
                node("right", "check", {
                    "kind": "chat", "field": "status",
                    "operator": "equals", "value": "success",
                }),
                node("join", "join", {"branches": 2}),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "parallel", "triggered"),
                edge("parallel", "left", "branch_left"),
                edge("parallel", "right", "branch_right"),
                edge("left", "join", "passed"),
                edge("left", "join", "failed"),
                edge("right", "join", "passed"),
                edge("right", "join", "failed"),
                edge("join", "output", "success"),
                edge("join", "output", "stalled"),
            ],
        }
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(lanes=[])
        self.runner = FlowRunner(
            None, self.controller,
            check_executor=lambda _node, _previous: {"passed": True},
        )
        result = self.runner.start(flow)
        self.assertEqual(result["status"], "completed")
        join = next(item for item in result["nodes"] if item["node_id"] == "join")
        self.assertEqual(join["output"], "success")

    def test_retry_is_capped_and_reset_is_durable(self):
        flow = {
            "id": "retry-flow",
            "name": "Retry flow",
            "version": "flow/1",
            "nodes": [
                node("manual", "trigger_manual", {}),
                node("task", "task", {
                    "kind": "chat", "payload": {"prompt": "retry once"},
                }),
                node("retry", "retry", {"max_attempts": 1}),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [
                edge("manual", "task", "triggered"),
                edge("task", "retry", "failed"),
                edge("task", "output", "success"),
                edge("task", "output", "needs_approval"),
                edge("task", "output", "stalled"),
                edge("retry", "task", "retry"),
                edge("retry", "output", "exhausted"),
            ],
        }
        run_id = str(uuid4())
        first = self.runner.start(flow, run_id=run_id)
        self.assertEqual(first["status"], "waiting")
        job_id = self.controller.jobs()[0]["id"]
        with self.controller.db:
            self.controller.db.execute(
                "UPDATE jobs SET state='failed' WHERE id=?", (job_id,),
            )
            self.controller.db.execute(
                "INSERT OR REPLACE INTO flow_job_policy "
                "(job_id,classification,declared_engine,declared_job_legal,"
                "requested_lane,retry_safe) VALUES(?,?,?,?,?,1)",
                (job_id, "unknown", 0, 0, None),
            )
        result = self.runner.resume(run_id, flow)
        self.assertEqual(result["status"], "waiting")
        retry = next(item for item in result["nodes"] if item["node_id"] == "retry")
        self.assertEqual(retry["output"], "retry")

    def test_schedule_trigger_requires_stable_verified_event_id(self):
        flow = {
            "id": "schedule-flow",
            "name": "Schedule flow",
            "version": "flow/1",
            "nodes": [
                node("schedule", "trigger_schedule", {
                    "cron": "0 9 * * *", "timezone": "UTC",
                }),
                node("output", "output", {"kind": "chat"}),
            ],
            "connections": [edge("schedule", "output", "triggered")],
        }
        self.runner.close()
        self.runner = None
        self.controller.close()
        self.controller = self.make_controller(lanes=[])
        self.runner = FlowRunner(
            None, self.controller,
            trigger_verifier=lambda trigger, _flow, context:
                context["event_id"] if trigger == "schedule"
                and isinstance(context, dict) else None,
            trigger_executor=lambda trigger, _context: trigger == "schedule",
        )
        first = self.runner.start(
            flow, trigger="schedule",
            trigger_context={"event_id": "schedule-event-1"},
        )
        repeated = self.runner.start(
            flow, trigger="schedule",
            trigger_context={"event_id": "schedule-event-1"},
        )
        self.assertEqual(first["run_id"], repeated["run_id"])
        with self.assertRaises(PermissionError):
            self.runner.start(
                flow, trigger="schedule",
                trigger_context={"event_id": "schedule-event-2"},
                run_id=str(uuid4()),
            )

    def test_status_reads_are_thread_safe_but_execution_stays_on_owner_thread(self):
        result = self.runner.start(task_flow())
        run_id = result["run_id"]
        read_results = []
        thread = threading.Thread(target=lambda: read_results.append(self.runner.get_run(run_id)))
        thread.start()
        thread.join()
        self.assertEqual(read_results[0]["status"], "waiting")

        errors = []
        thread = threading.Thread(
            target=lambda: self._capture_error(errors, lambda: self.runner.start(task_flow())),
        )
        thread.start()
        thread.join()
        self.assertIsInstance(errors[0], RuntimeError)

    @staticmethod
    def _capture_error(errors, operation):
        try:
            operation()
        except Exception as exc:
            errors.append(exc)
