import tempfile
import unittest
from pathlib import Path

from panel.api import PanelData


class Job795UsageTests(unittest.TestCase):
    def test_codex_limit_starts_empty_and_survives_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            def codex(data):
                return next(lane for lane in data.usage()["lanes"] if lane["lane"] == "codex")

            data = PanelData(controller_state_dir=directory, meters={})
            self.assertFalse(any(entry["source"] == "owner" and entry["value"] is not None
                                 for entry in codex(data)["limits_v2"]))
            data.set_codex_limit(42)
            reopened = PanelData(controller_state_dir=directory, meters={})
            self.assertTrue(any(entry["source"] == "owner" and entry["value"] == 42
                                for entry in codex(reopened)["limits_v2"]))

    def test_bad_limit_does_not_create_register(self):
        with tempfile.TemporaryDirectory() as directory:
            data = PanelData(controller_state_dir=directory, meters={})
            with self.assertRaises(ValueError):
                data.set_codex_limit(True)
            self.assertFalse((Path(directory) / "owner-register.json").exists())

    def test_usage_write_requires_existing_panel_sign_in(self):
        from http.client import HTTPConnection
        from threading import Thread

        from panel.api import create_server

        with tempfile.TemporaryDirectory() as directory:
            data = PanelData(controller_state_dir=directory, meters={})
            server = create_server(port=0, data=data, write_token="synthetic-test")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for headers, expected in (({}, 401), ({"X-Panel-Token": "synthetic-test"}, 200)):
                    connection = HTTPConnection("localhost", server.server_port, timeout=5)
                    try:
                        connection.request("POST", "/v1/usage/codex-limit", '{"value": 42}', headers)
                        response = connection.getresponse()
                        response.read()
                        self.assertEqual(response.status, expected)
                    finally:
                        connection.close()
            finally:
                server.shutdown()
                thread.join()
                server.server_close()

    def test_controller_uses_injected_connection_only_after_approval(self):
        from panel.controller import Controller
        from panel.register import load_register
        from panel.tests.test_panel import fixture_register, job
        from panel.tests.test_router_executors import FakeGitHub

        with tempfile.TemporaryDirectory() as directory:
            github = FakeGitHub()
            lanes = [lane for lane in fixture_register() if lane["name"] == "chatgpt"]
            controller = Controller(directory, lanes=lanes, meters={},
                                    status_path=Path(directory) / "status.md",
                                    approval_verifier=lambda _, proof: proof == "synthetic")
            try:
                task = job(approval="micah", payload={
                    "title": "Example", "text": "Add a small calculator",
                    "files": ["panel/example.py"], "acceptance_test": "calculator passes",
                })
                controller.submit(task)
                controller.run_queue(github_connection=github, legal=False)
                self.assertEqual(github.posts, 0)
                controller.decide(task["id"], approve=True, proof="synthetic")
                controller.run_queue(github_connection=github, legal=False)
                self.assertEqual(github.posts, 1)
                controller.run_queue(github_connection=github, legal=False)
                self.assertEqual(github.posts, 1)
            finally:
                controller.close()
