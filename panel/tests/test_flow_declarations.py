import copy
import unittest

from panel.flows import validate_flow
from panel.tests.test_flows import edge, make_flow, node


LANE = {
    "name": "example-deepseek", "provider": "deepseek", "on": True,
    "owner_only": False, "capabilities": {"code": "ok"},
    "target": "panel", "kid_safe": False,
}


def declared_flow():
    nodes = [
        node("start", "trigger_manual"),
        node("first", "task", {"kind": "code", "payload": {"prompt": "Prepare code."}}),
        node("select", "lane_select", {"lane": LANE["name"], "kind": "code"}),
        node("second", "task", {"kind": "code", "payload": {"prompt": "Prepare code."}}),
        node("result", "output", {"kind": "code"}),
    ]
    connections = [
        edge("start", "first", "triggered"),
        edge("first", "select", "success"),
        *[edge("first", "result", output) for output in ("failed", "needs_approval", "stalled")],
        edge("select", "second", "selected"),
        edge("select", "result", "manual"),
        edge("select", "result", "stalled"),
        *[edge("second", "result", output)
          for output in ("success", "failed", "needs_approval", "stalled")],
    ]
    return make_flow(nodes, connections)


class FlowDeclarationTests(unittest.TestCase):
    def test_deepseek_is_allowed_only_when_no_legal_declaration_reaches_it(self):
        flow = declared_flow()
        validate_flow(flow, lanes=[LANE])
        for field, value in (("engine", "legal-engine"), ("job", "legal")):
            for index in (None, 1, 3):
                restricted = copy.deepcopy(flow)
                target = restricted if index is None else restricted["nodes"][index]["config"]
                target[field] = value
                with self.subTest(field=field, node=index), self.assertRaises(ValueError):
                    validate_flow(restricted, lanes=[LANE])

    def test_declarations_cannot_claim_nonlegal_or_unknown_values(self):
        for field, value in (("engine", "other"), ("job", "nonlegal"),
                             ("engine", None), ("job", False)):
            for target in ("flow", "task"):
                flow = declared_flow()
                (flow if target == "flow" else flow["nodes"][1]["config"])[field] = value
                with self.subTest(field=field, target=target), self.assertRaises(ValueError):
                    validate_flow(flow, lanes=[LANE])

    def test_declared_legal_engine_can_select_eligible_qwen(self):
        flow = declared_flow()
        flow["engine"] = "legal-engine"
        flow["nodes"][2]["config"]["lane"] = "qwen-paste"
        qwen = dict(LANE, name="qwen-paste", provider="qwen")
        validate_flow(flow, lanes=[qwen])
        flow["job"] = "legal"
        with self.assertRaises(ValueError):
            validate_flow(flow, lanes=[qwen])

    def test_declaration_is_retained_across_retry_cycle(self):
        flow = declared_flow()
        flow["nodes"].extend([
            node("third", "task", {
                "kind": "code", "payload": {"prompt": "Prepare code."},
                "engine": "legal-engine",
            }),
            node("retry", "retry", {"max_attempts": 2}),
        ])
        for connection in flow["connections"]:
            if connection["source"] == "second":
                connection["target"] = "third"
        flow["connections"].extend([
            *[edge("third", "retry", output)
              for output in ("success", "failed", "needs_approval", "stalled")],
            edge("retry", "select", "retry"),
            edge("retry", "result", "exhausted"),
        ])
        with self.assertRaises(ValueError):
            validate_flow(flow, lanes=[LANE])

    def test_declaration_propagates_through_join(self):
        flow = declared_flow()
        flow["nodes"][1:2] = [
            node("fork", "parallel", {"branches": ["a", "b"]}),
            node("legal", "task", {
                "kind": "code", "payload": {"prompt": "Prepare code."}, "job": "legal",
            }),
            node("join", "join", {"branches": 2}),
        ]
        flow["connections"] = [
            edge("start", "fork", "triggered"),
            edge("fork", "legal", "branch_a"),
            edge("fork", "join", "branch_b"),
            *[edge("legal", "join", output)
              for output in ("success", "failed", "needs_approval", "stalled")],
            edge("join", "select", "success"),
            edge("join", "result", "stalled"),
            *[connection for connection in flow["connections"]
              if connection["source"] in {"select", "second"}],
        ]
        # A join has two distinct incoming edges, not four task outcomes.
        flow["nodes"].insert(2, node("combine", "if", {"field": "passed", "equals": True}))
        flow["connections"] = [
            dict(connection, target="combine")
            if connection["source"] == "legal" else connection
            for connection in flow["connections"]
        ]
        flow["connections"].extend([
            edge("combine", "join", "true"),
            edge("combine", "result", "false"),
        ])
        safe = copy.deepcopy(flow)
        next(n for n in safe["nodes"] if n["id"] == "select")["config"]["lane"] = "safe"
        validate_flow(safe, lanes=[dict(LANE, provider="example", name="safe")])
        with self.assertRaises(ValueError):
            validate_flow(flow, lanes=[LANE])


if __name__ == "__main__":
    unittest.main()
