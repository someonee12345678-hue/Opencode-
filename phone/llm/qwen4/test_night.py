import json
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import Mock, patch

import night_bench as n


class NightTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / ".qwen4-runtime"
        self.battery = dict(temperature=39, plugged="PLUGGED_AC")
        self.wifi = dict(supplicant_state="COMPLETED")
        for obj, name, value in [
            (n.owner, "ROOT", self.root),
            (n, "reading", Mock(side_effect=lambda cmd: self.wifi if "wifi" in cmd else self.battery)),
            (n.socket, "create_connection", Mock(side_effect=ConnectionRefusedError)),
            (n.results_issue, "post", Mock()),
            (n.subprocess, "Popen", Mock()),
            (n.os, "killpg", Mock()),
        ]:
            context = patch.object(obj, name, value)
            context.start()
            self.addCleanup(context.stop)
        self.log = Mock()

    def night(self, date="first"):
        n.night(date, self.log, Mock(), "repo", lambda: False)

    def test_gates(self):
        for field, value in [("temperature", 40), ("plugged", "UNPLUGGED"),
                             ("supplicant_state", "DISCONNECTED")]:
            with patch.dict(self.wifi if field in self.wifi else self.battery, {field: value}):
                self.night()
        with n.owner.lease(self.state / "owner.lease"):
            self.night()
        for readings in ([FileNotFoundError()], [self.battery, FileNotFoundError()]):
            n.reading.side_effect = readings
            self.night()
            self.log.assert_called_with(n.API)
        n.subprocess.Popen.assert_not_called()

    def test_stops(self):
        process = n.subprocess.Popen.return_value
        process.poll.return_value = None
        for reason, rss, battery, wifi in [
            ("RSS exceeded", 8192 * 1024 + 1, {}, {}),
            ("too hot", 0, {"temperature": 43}, {}),
            ("unplugged", 0, {"plugged": "UNPLUGGED"}, {}),
            ("Wi-Fi disconnected", 0, {}, {"supplicant_state": "DISCONNECTED"}),
        ]:
            with self.subTest(reason=reason), patch.object(n, "peak_kib", return_value=rss):
                n.reading.side_effect = [self.battery, self.wifi] * 2 + [{**self.battery, **battery}, wifi]
                self.night(reason)
                n.os.killpg.assert_called_once_with(process.pid, signal.SIGKILL)
                n.os.killpg.reset_mock()
                self.assertIn(reason, n.results_issue.post.call_args.args[-1])
                self.assertFalse((self.state / "owner.pause").exists())
                self.night(reason)

    def test_pass_and_retry_post(self):
        def run(directory, stopped):
            self.assertTrue((self.state / "owner.pause").exists())
            self.assertTrue(n.owner.running(self.state / "owner.lease"))
            return True, "complete"
        with patch.object(n, "supervise", side_effect=run) as supervisor:
            n.results_issue.post.side_effect = [RuntimeError, None]
            with self.assertRaises(RuntimeError):
                self.night()
            self.night()
            self.night("second")
            supervisor.assert_called_once()
            self.assertNotIn("pending", json.loads((self.state / "night.json").read_text()))
