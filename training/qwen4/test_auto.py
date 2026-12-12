import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import auto


class ProbeTest(unittest.TestCase):
    def test_errors(self):
        with patch.dict(auto.os.environ, {}, clear=True):
            self.assertIn("missing", auto.run(None))
        for detail, expected in [("phone verification required", "verify your phone"),
                                 ("401", "rejected API token"), ("quota", "refused")]:
            message = auto.refusal(detail + " private detail")
            self.assertIn(expected, message)
            self.assertNotIn("private detail", message)
            self.assertIn("https://www.kaggle.com/", message)

    def test_failed_summary(self):
        message = auto.summary(dict(status="failed", stage="train", error="private detail"))
        self.assertIn("FAIL", message)
        self.assertIn("train", message)
        self.assertNotIn("private detail", message)

    @patch.object(auto.time, "sleep")
    @patch.object(auto.subprocess, "run")
    def test_probe(self, invoke, sleep):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            metadata = folder / "kernel-metadata.json"
            metadata.write_text(json.dumps({"id": "example/placeholder"}))
            output = folder / "qwen4-memory-example"
            output.mkdir()
            (output / "memory.json").write_text(json.dumps(dict(
                status="ok", stage="complete", process_peak_rss_mib=345,
                seconds_per_step=1.25, gpus=[dict(peak_allocated_mib=i) for i in (123, 234)])))
            invoke.side_effect = [auto.subprocess.CompletedProcess([], 0, value, "") for value in
                                  ("", "successfully pushed", "running", "KernelWorkerStatus.COMPLETE", "")]
            with patch.dict(auto.os.environ, {"KAGGLE_API_TOKEN": "placeholder"}, clear=True):
                message = auto.run(folder)
            for expected in ("PASS", "GPU 0", "GPU 1", "123", "234", "345", "1.25", "complete"):
                self.assertIn(expected, message)
            data = json.loads(metadata.read_text())
            self.assertTrue(data["is_private"] and data["enable_gpu"] and data["enable_internet"])
            self.assertEqual(data["machine_shape"], "NvidiaTeslaT4")
            compile((folder / "probe.py").read_text(), "probe.py", "exec")
