import json
import unittest
from pathlib import Path

from panel.flows import (
    NODE_KINDS,
    NODE_OUTPUTS,
    TRIGGER_KINDS,
    flow_outputs,
    import_n8n,
    validate_flow,
)


FIXTURES = Path(__file__).parents[1] / "fixtures" / "flows"


def node(node_id, kind, config=None, *, x=0, y=0):
    return {
        "id": node_id,
        "kind": kind,
        "config": {} if config is None else config,
        "position": {"x": x, "y": y},
    }


def make_flow(nodes, connections):
    return {
        "id": "test-flow",
        "name": "Test flow",
        "version": "flow/1",
        "nodes": nodes,
        "connections": connections,
    }


def edge(source, target, output):
    return {"source": source, "target": target, "output": output}


class FlowTests(unittest.TestCase):
    def test_starter_fixtures_validate(self):
        for path in FIXTURES.glob("starter-*.json"):
            with self.subTest(path=path.name):
                validate_flow(json.loads(path.read_text(encoding="utf-8")))

    def test_six_triggers_have_strict_configs_and_common_output(self):
        configurations = {
            "trigger_manual": {},
            "trigger_schedule": {"cron": "0 9 * * 1", "timezone": "UTC"},
            "trigger_webhook": {"path": "/events/ready", "method": "POST"},
            "trigger_github_label": {"repository": "example/project", "label": "ready"},
            "trigger_folder_drop": {"folder": "inbox"},
            "trigger_phone_state": {"charging": True, "wifi": True},
        }
        self.assertEqual(set(configurations), set(TRIGGER_KINDS))
        for kind, config in configurations.items():
            flow = make_flow(
                [node("start", kind, config), node("result", "output", {"kind": "report"})],
                [edge("start", "result", "triggered")],
            )
            with self.subTest(kind=kind):
                validate_flow(flow)

        invalid_phone = make_flow(
            [
                node("start", "trigger_phone_state", {"charging": True, "wifi": False}),
                node("result", "output", {"kind": "report"}),
            ],
            [edge("start", "result", "triggered")],
        )
        with self.assertRaises(ValueError):
            validate_flow(invalid_phone)

    def test_supported_kinds_are_explicit(self):
        self.assertEqual(
            NODE_KINDS,
            {
                "trigger_manual", "trigger_schedule", "trigger_webhook",
                "trigger_github_label", "trigger_folder_drop", "trigger_phone_state",
                "lane_select", "task", "http_request", "check", "if", "fallback",
                "parallel", "join", "approval", "merge", "publish", "retry", "output",
            },
        )
        self.assertTrue(all(NODE_OUTPUTS[kind] == {"triggered"} for kind in TRIGGER_KINDS))
        self.assertEqual(NODE_OUTPUTS["output"], set())
        self.assertEqual(flow_outputs(node("fork", "parallel", {"branches": ["a", "b"]})),
                         {"branch_a", "branch_b"})

    def test_lane_selection_checks_registered_lane_eligibility(self):
        lane = {
            "name": "safe-lane",
            "on": True,
            "owner_only": False,
            "capabilities": {"code": "ok"},
            "target": "panel",
            "kid_safe": False,
            "provider": "example",
        }
        selected = node("select", "lane_select", {"lane": "safe-lane", "kind": "code"})
        outputs = [
            edge("start", "select", "triggered"),
            edge("select", "task", "selected"),
            edge("select", "result", "manual"),
            edge("select", "result", "stalled"),
            *[
                edge("task", "result", output)
                for output in ("success", "failed", "needs_approval", "stalled")
            ],
        ]
        nodes = [
            node("start", "trigger_manual"),
            selected,
            node("task", "task", {"kind": "code", "payload": {"prompt": "Prepare a change."}}),
            node("result", "output", {"kind": "code"}),
        ]
        validate_flow(make_flow(nodes, outputs), lanes=[lane])

        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, outputs))
        unsafe = dict(lane, provider="deepseek")
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, outputs), lanes=[unsafe])
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, outputs), lanes=[])
        nodes[2]["config"]["kind"] = "report"
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, outputs), lanes=[lane])

    def test_task_payload_cannot_encode_side_effect_or_legal_override(self):
        base = json.loads((FIXTURES / "starter-report.json").read_text(encoding="utf-8"))
        base["nodes"][1]["config"]["payload"]["prompt"] = "x" * 300
        validate_flow(base)
        base["nodes"][1]["config"]["legal"] = False
        with self.assertRaises(ValueError):
            validate_flow(base)
        base["nodes"][1]["config"].pop("legal")
        base["nodes"][1]["config"]["payload"]["action"] = "publish"
        with self.assertRaises(ValueError):
            validate_flow(base)
        base["nodes"][1]["config"]["payload"] = {"prompt": "Prepare a report."}
        base["nodes"][1]["config"]["merge"] = True
        with self.assertRaises(ValueError):
            validate_flow(base)

    def test_check_and_output_are_typed(self):
        nodes = [
            node("start", "trigger_manual"),
            node("check", "check", {
                "kind": "report", "field": "status", "operator": "equals", "value": "success",
            }),
            node("result", "output", {"kind": "report"}),
        ]
        connections = [
            edge("start", "check", "triggered"),
            edge("check", "result", "passed"),
            edge("check", "result", "failed"),
        ]
        validate_flow(make_flow(nodes, connections))
        nodes[-1]["config"] = {}
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, connections))

    def test_approval_must_dominate_effect_through_approved_edge(self):
        nodes = [
            node("start", "trigger_manual"),
            node("gate", "approval", {"approval": "micah"}),
            node("merge", "merge"),
            node("result", "output", {"kind": "code"}),
        ]
        connections = [
            edge("start", "gate", "triggered"),
            edge("gate", "merge", "approved"),
            edge("gate", "merge", "rejected"),
            edge("gate", "result", "stalled"),
            *[
                edge("merge", "result", output)
                for output in ("success", "failed", "needs_approval", "stalled")
            ],
        ]
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, connections))

    def test_only_bounded_retry_cycles_are_allowed_and_exhaustion_exits(self):
        nodes = [
            node("start", "trigger_manual"),
            node("retry", "retry", {"max_attempts": 3}),
            node("task", "task", {"kind": "report", "payload": {"prompt": "Write a report."}}),
            node("result", "output", {"kind": "report"}),
        ]
        bounded = [
            edge("start", "retry", "triggered"),
            edge("retry", "task", "retry"),
            edge("retry", "result", "exhausted"),
            *[
                edge("task", "retry", output)
                for output in ("success", "failed", "needs_approval", "stalled")
            ],
        ]
        validate_flow(make_flow(nodes, bounded))

        unbounded_exhaustion = list(bounded)
        unbounded_exhaustion[2] = edge("retry", "task", "exhausted")
        with self.assertRaises(ValueError):
            validate_flow(make_flow(nodes, unbounded_exhaustion))

    def test_all_paths_are_reachable_and_end_at_allowed_sink(self):
        unreachable = make_flow(
            [node("start", "trigger_manual"), node("result", "output", {"kind": "report"}),
             node("orphan", "output", {"kind": "report"})],
            [edge("start", "result", "triggered")],
        )
        with self.assertRaises(ValueError):
            validate_flow(unreachable)
        no_output = make_flow(
            [node("start", "trigger_manual")],
            [],
        )
        with self.assertRaises(ValueError):
            validate_flow(no_output)

    def test_n8n_if_and_supported_triggers_import_without_copying_unknown_data(self):
        raw = json.loads((FIXTURES / "n8n-if-example.json").read_text(encoding="utf-8"))
        flow, unmapped = import_n8n(raw)
        self.assertEqual(unmapped, [])
        validate_flow(flow)
        self.assertEqual(
            [item["kind"] for item in flow["nodes"]],
            ["trigger_manual", "if", "output", "output"],
        )
        self.assertEqual(flow["connections"][0]["output"], "triggered")

    def test_n8n_http_import_is_read_only_and_rejects_unsafe_urls(self):
        raw = {
            "id": "http-import",
            "name": "Read-only import",
            "nodes": [
                {"id": "manual", "name": "Start", "type": "n8n-nodes-base.manualTrigger",
                 "parameters": {}, "position": [0, 0]},
                {"id": "request", "name": "Request", "type": "n8n-nodes-base.httpRequest",
                 "parameters": {"method": "GET", "url": "https://example.org/status"},
                 "position": [1, 0]},
                {"id": "branch", "name": "Branch", "type": "n8n-nodes-base.if",
                 "parameters": {"conditions": {"conditions": [{
                     "leftValue": "={{$json.status}}", "rightValue": "success",
                     "operator": {"operation": "equals"},
                 }], "combinator": "and"}}, "position": [2, 0]},
                {"id": "ok", "name": "Success", "type": "n8n-nodes-base.noOp",
                 "parameters": {}, "position": [3, 0]},
                {"id": "error", "name": "Other", "type": "n8n-nodes-base.noOp",
                 "parameters": {}, "position": [3, 1]},
            ],
            "connections": {
                "Start": {"main": [[{"node": "Request"}]]},
                "Request": {"main": [[{"node": "Branch"}]]},
                "Branch": {"main": [[{"node": "Success"}], [{"node": "Other"}]]},
            },
        }
        flow, unmapped = import_n8n(raw)
        self.assertEqual(unmapped, [])
        validate_flow(flow)
        request = next(item for item in flow["nodes"] if item["kind"] == "http_request")
        self.assertEqual(request["config"], {
            "method": "GET", "url": "https://example.org/status",
        })
        request_edges = [
            item for item in flow["connections"] if item["source"] == "request"
        ]
        self.assertEqual(
            {item["output"] for item in request_edges},
            {"success", "failed", "stalled"},
        )

        raw["nodes"][1]["parameters"]["method"] = "POST"
        _, unmapped = import_n8n(raw)
        self.assertIn({"id": "request", "type": "n8n-nodes-base.httpRequest"}, unmapped)
        raw["nodes"][1]["parameters"] = {
            "method": "GET", "url": "https://example.org/status?value=hidden",
        }
        imported, unmapped = import_n8n(raw)
        self.assertIn({"id": "request", "type": "n8n-nodes-base.httpRequest"}, unmapped)
        self.assertFalse(any("url" in item["config"] for item in imported["nodes"]))
        raw["nodes"][1]["parameters"] = {
            "method": "GET", "url": "https://1234567890/status",
        }
        _, unmapped = import_n8n(raw)
        self.assertIn({"id": "request", "type": "n8n-nodes-base.httpRequest"}, unmapped)

    def test_n8n_schedule_and_webhook_import(self):
        for trigger, params in (
            (
                "n8n-nodes-base.scheduleTrigger",
                {"rule": {"interval": [{"field": "hours", "hoursInterval": 2}]}},
            ),
            (
                "n8n-nodes-base.webhook",
                {"path": "events/ready", "httpMethod": "POST", "responseMode": "onReceived"},
            ),
        ):
            raw = {
                "nodes": [
                    {"id": "trigger", "name": "Trigger", "type": trigger,
                     "parameters": params, "position": [0, 0]},
                    {"id": "branch", "name": "Branch", "type": "n8n-nodes-base.if",
                     "parameters": {"conditions": {"conditions": [{
                         "leftValue": "={{$json.status}}", "rightValue": "success",
                         "operator": {"operation": "equals"},
                     }], "combinator": "and"}}, "position": [1, 0]},
                    {"id": "next", "name": "Unmapped", "type": "n8n-nodes-base.noOp",
                     "parameters": {}, "position": [2, 0]},
                ],
                "connections": {
                    "Trigger": {"main": [[{"node": "Branch"}]]},
                    "Branch": {"main": [[{"node": "Unmapped"}], [{"node": "Unmapped"}]]},
                },
            }
            flow, _ = import_n8n(raw)
            self.assertEqual(flow["nodes"][0]["kind"], {
                "n8n-nodes-base.scheduleTrigger": "trigger_schedule",
                "n8n-nodes-base.webhook": "trigger_webhook",
            }[trigger])
            self.assertEqual(flow["connections"][0]["output"], "triggered")

    def test_n8n_schedule_and_webhook_http_if_paths_cover_all_http_outputs(self):
        trigger_cases = (
            (
                "n8n-nodes-base.scheduleTrigger",
                {"rule": {"interval": [{"field": "minutes", "minutesInterval": 15}]}},
                "trigger_schedule",
            ),
            (
                "n8n-nodes-base.webhook",
                {"path": "events/run", "httpMethod": "POST", "responseMode": "onReceived"},
                "trigger_webhook",
            ),
        )
        for trigger_type, parameters, expected_kind in trigger_cases:
            raw = {
                "name": "Safe import",
                "nodes": [
                    {"id": "trigger", "name": "Trigger", "type": trigger_type,
                     "parameters": parameters, "position": [0, 0]},
                    {"id": "request", "name": "Request", "type": "n8n-nodes-base.httpRequest",
                     "parameters": {"method": "GET", "url": "https://example.org/status"},
                     "position": [1, 0]},
                    {"id": "branch", "name": "Branch", "type": "n8n-nodes-base.if",
                     "parameters": {"conditions": {"conditions": [{
                         "leftValue": "={{$json.status}}", "rightValue": "success",
                         "operator": {"operation": "equals"},
                     }], "combinator": "and"}}, "position": [2, 0]},
                    {"id": "ok", "name": "Success", "type": "n8n-nodes-base.noOp",
                     "parameters": {}, "position": [3, 0]},
                    {"id": "other", "name": "Other", "type": "n8n-nodes-base.noOp",
                     "parameters": {}, "position": [3, 1]},
                ],
                "connections": {
                    "Trigger": {"main": [[{"node": "Request"}]]},
                    "Request": {"main": [[{"node": "Branch"}]]},
                    "Branch": {"main": [[{"node": "Success"}], [{"node": "Other"}]]},
                },
            }
            with self.subTest(trigger=trigger_type):
                flow, unmapped = import_n8n(raw)
                self.assertEqual(unmapped, [])
                validate_flow(flow)
                self.assertEqual(flow["nodes"][0]["kind"], expected_kind)
                request_outputs = {
                    connection["output"]
                    for connection in flow["connections"]
                    if connection["source"] == "request"
                }
                self.assertEqual(request_outputs, {"success", "failed", "stalled"})


if __name__ == "__main__":
    unittest.main()
