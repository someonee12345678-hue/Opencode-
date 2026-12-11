"""Exercise installation, process policy and the owner switch with local fakes."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import owner_assets as assets
import owner_mode as mode


class OwnerAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.contents = {name: name.encode() for name in assets.PATHS}
        self.lock = {
            "version": 1, "revision": "a" * 40, "recompute_readme": "Alternative build.",
            "files": {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                      for name, data in self.contents.items()},
        }

    def test_install_only_fetches_selected_files(self):
        def fetch(url, output, network, resume=False):
            if url == assets.LOCK_URL:
                output.write_text(json.dumps(self.lock))
            else:
                name = url.split("/resolve/" + self.lock["revision"] + "/")[1]
                output.write_bytes(self.contents[name])

        with patch.object(assets, "curl", side_effect=fetch) as curl:
            assets.install(self.root, False, [])
            self.assertEqual(curl.call_count, 2)
            self.assertEqual(assets.installed(self.root)[1:], (assets.ADAPTER, 1.8))
            with self.assertRaises(FileNotFoundError):
                assets.installed(self.root, True)
            curl.reset_mock()
            assets.install(self.root, True, [])
            self.assertEqual(curl.call_count, 3)
            self.assertEqual(assets.installed(self.root, True)[0].name, assets.FALLBACK[0])

    def test_manifest_and_replacement_selection(self):
        self.assertEqual(assets.parse_lock(json.dumps(self.lock)), self.lock)
        self.assertEqual(assets.selection("This replaces the published adapter. Recommended scale: 1.5."),
                         (assets.RECOMPUTE, 1.5))
        self.assertEqual(assets.selection("The published scale-1.8 files are unchanged."),
                         (assets.ADAPTER, 1.8))
        del self.lock["files"][assets.FALLBACK[0]]
        with self.assertRaises(ValueError):
            assets.parse_lock(json.dumps(self.lock))


class SwitchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_shared_command_contains_no_adapter_or_owner_files(self):
        model = mode.model_path(self.root, "UD-IQ2_XXS")
        command = mode.server_command("llama-server", model, "localhost", 8080)
        self.assertFalse(any(argument.startswith("--lora") for argument in command))
        self.assertNotIn("owner", model.parts)
        with self.assertRaises(ValueError):
            mode.model_path(self.root, "owner")

    def test_ram_budget(self):
        self.assertTrue(mode.needs_pause(self.root, "UD-IQ2_XXS", "adapter", 1.8, 10**12))
        (self.root / "owner-bench.json").write_text(json.dumps({"runs": [
            {"quant": "UD-IQ2_XXS", "adapter": "adapter", "scale": 1.8,
             "status": "ok", "peak_rss_kib": 1024},
        ]}))
        threshold = 1024 * 1024 + 1_000_000_000
        self.assertTrue(mode.needs_pause(self.root, "UD-IQ2_XXS", "adapter", 1.8, threshold - 1))
        self.assertFalse(mode.needs_pause(self.root, "UD-IQ2_XXS", "adapter", 1.8, threshold))

    def test_shared_pauses_and_restores_same_command(self):
        state = self.root
        process = Mock()
        process.poll.return_value = None
        resumed = Mock()
        resumed.poll.return_value = None

        def tick(_seconds):
            if (state / "shared.paused").exists():
                (state / "owner.pause").unlink()
            elif not (state / "owner.pause").exists() and launch.call_count == 1:
                (state / "owner.pause").touch()
            else:
                (state / "shared.stop").touch()

        with patch.object(mode, "runtime", return_value=(Path("llama-server"), {})), \
             patch.object(mode, "start_process", side_effect=[process, resumed]) as launch, \
             patch.object(mode, "running", return_value=True), \
             patch.object(mode.time, "sleep", side_effect=tick):
            mode.shared(self.root, state, Path("base.gguf"))
        self.assertEqual(launch.call_count, 2)
        self.assertEqual(launch.call_args_list[0], launch.call_args_list[1])
        process.terminate.assert_called_once()
        resumed.terminate.assert_called_once()

    def test_idle_timer_defers_shutdown_while_request_runs(self):
        with patch.object(mode.time, "monotonic", return_value=0) as clock:
            activity = mode.Activity()
            with activity.request():
                clock.return_value = 3600
                self.assertFalse(activity.expired())
            clock.return_value = 7199
            self.assertFalse(activity.expired())
            clock.return_value = 7200
            self.assertTrue(activity.expired())

    def test_gateway_rejects_unauthorized_and_adapter_control(self):
        activity = mode.Activity()
        with patch.object(mode, "ThreadingHTTPServer") as server:
            mode.owner_proxy(0, b"Bearer fixture", 1, "fixture", activity)
        handler_type = server.call_args.args[1]
        handler = object.__new__(handler_type)
        handler.send_error = Mock()
        handler.relay = Mock()
        handler.command = "GET"
        handler.headers = {}
        handler.path = "/v1/models"
        handler.forward()
        handler.send_error.assert_called_once_with(401)
        handler.send_error.reset_mock()
        handler.headers = {"Authorization": "Bearer fixture"}
        handler.path = "/lora-adapters"
        handler.forward()
        handler.send_error.assert_called_once_with(404)
        handler.relay.assert_not_called()

    def test_status_and_off_use_live_lease(self):
        with patch.object(mode, "ROOT", self.root), \
             patch.object(mode, "running", side_effect=[False, True, False, False]), \
             patch("builtins.print") as output:
            with patch("sys.argv", ["qwen4-owner", "status"]):
                mode.main()
            output.assert_called_with("owner off")
            with patch("sys.argv", ["qwen4-owner", "off"]):
                mode.main()
            self.assertTrue((self.root / ".qwen4-runtime/owner.stop").is_file())

    def test_on_loads_adapter_and_cleans_up(self):
        state = self.root
        asset = state / "adapter.gguf"
        process = Mock()
        process.poll.return_value = None
        proxy = Mock()
        proxy.__enter__ = Mock(return_value=proxy)
        proxy.__exit__ = Mock(return_value=False)

        def request():
            self.assertEqual(json.loads((state / "owner.json").read_text())["adapter"], "adapter")
            (state / "owner.stop").touch()

        proxy.handle_request.side_effect = request
        with patch.object(mode.sys.stdin, "isatty", return_value=True), \
             patch.object(mode.sys.stderr, "isatty", return_value=True), \
             patch.object(mode.getpass, "getpass", return_value="fixture-passphrase"), \
             patch.object(mode, "installed", return_value=(asset, "adapter", 1.8)), \
             patch.object(mode, "runtime", return_value=(Path("llama-server"), {})), \
             patch.object(mode, "needs_pause", return_value=True), \
             patch.object(mode, "running", return_value=False), \
             patch.object(mode.socket, "create_connection", side_effect=ConnectionRefusedError), \
             patch.object(mode, "owner_proxy", return_value=proxy), \
             patch.object(mode, "free_port", return_value=8001), \
             patch.object(mode, "readiness", return_value=True), \
             patch.object(mode, "start_process", return_value=process) as launch:
            mode.owner(self.root, state, Path("base.gguf"), "UD-IQ2_XXS", False)
        self.assertIn(f"{asset}:1.8", launch.call_args.args[0])
        self.assertFalse((state / "owner.json").exists())
        self.assertFalse((state / "owner.pause").exists())
        process.terminate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
