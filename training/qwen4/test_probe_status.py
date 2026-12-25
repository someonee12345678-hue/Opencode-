import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import probe_push
import probe_status
import train_push
import train_watch


def fake_cli(outputs):
    calls = []

    def invoke(args, **kwargs):
        calls.append(args)
        text = outputs.pop(0) if outputs else ""

        class Done:
            returncode = 0
            stdout = text
            stderr = ""
        return Done()
    invoke.calls = calls
    return invoke


class PushTest(unittest.TestCase):
    def test_push_only_pushes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "kernel-metadata.json").write_text(json.dumps({"id": "example/placeholder"}))
            invoke = fake_cli(["", "Kernel version successfully pushed"])
            with patch.dict(probe_push.os.environ, {"KAGGLE_API_TOKEN": "placeholder"}, clear=True):
                kernel, message = probe_push.push(folder, invoke)
            self.assertEqual(kernel, "example/qwen4-step-1-memory")
            verbs = [call[2] for call in invoke.calls]
            self.assertEqual(verbs, ["init", "push"])  # no status polling: the push ends

    def test_train_push_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "kernel-metadata.json").write_text(json.dumps({"id": "example/placeholder"}))
            kernel = train_push.build(folder, "example/qwen4-coder-training")
            data = json.loads((folder / "kernel-metadata.json").read_text())
            self.assertEqual(kernel, "example/qwen4-step-2-train")
            self.assertTrue(data["is_private"] and data["enable_gpu"])
            self.assertEqual(data["dataset_sources"], ["example/qwen4-coder-training"])
            compile((folder / "train.py").read_text(), "train.py", "exec")


class StatusTest(unittest.TestCase):
    def test_classify_causes(self):
        cases = [
            ("KernelWorkerStatus.COMPLETE", "", "complete"),
            ("KernelWorkerStatus.RUNNING", "waiting in queue", "queued"),
            ("KernelWorkerStatus.ERROR", "CUDA error: out of memory", "oom"),
            ("KernelWorkerStatus.ERROR", "Please verify your phone number", "access"),
            ("KernelWorkerStatus.ERROR", "401 unauthorized", "auth"),
            ("KernelWorkerStatus.ERROR", "Traceback (most recent call last)", "script"),
            ("KernelWorkerStatus.ERROR", "HTTPSConnectionPool huggingface download", "download"),
        ]
        for status, log, expected in cases:
            self.assertEqual(probe_status.classify(status, log), expected, (status, log))

    def test_complete_reads_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            out = folder / "output" / "run"
            out.mkdir(parents=True)
            (out / "memory.json").write_text(json.dumps(dict(
                status="ok", stage="complete", process_peak_rss_mib=345,
                seconds_per_step=1.25, gpus=[dict(peak_allocated_mib=123)])))
            invoke = fake_cli(["example/qwen4-step-1-memory  Qwen4 Step 1 Memory",
                               "KernelWorkerStatus.COMPLETE", ""])
            with patch.dict(probe_status.os.environ,
                            {"KAGGLE_API_TOKEN": "placeholder", "KAGGLE_USERNAME": "example"},
                            clear=True):
                state, message = probe_status.run(folder, invoke)
            self.assertEqual(state, "complete")
            self.assertIn("PASS", message)
            numbers = probe_status.probe_numbers(json.loads((out / "memory.json").read_text()))
            self.assertEqual(numbers["peak_gpu_mib"], [123])
            self.assertEqual(numbers["seconds_per_step"], 1.25)

    def test_stalled_after_twelve_hours(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "pushed_at.txt").write_text("1000")
            invoke = fake_cli(["example/qwen4-step-1-memory  Qwen4 Step 1 Memory",
                               "KernelWorkerStatus.RUNNING"])
            with patch.dict(probe_status.os.environ,
                            {"KAGGLE_API_TOKEN": "placeholder", "KAGGLE_USERNAME": "example"},
                            clear=True):
                state, message = probe_status.run(folder, invoke, now=1000 + 13 * 3600)
            self.assertEqual(state, "stalled")
            self.assertIn("STALLED", message)


class TrainWatchTest(unittest.TestCase):
    def test_summary_and_failure_count(self):
        report = dict(status="ok", stage="complete", completed_steps=400,
                      training_loss=0.5, rows=320, adapter_files=["adapter.gguf"])
        self.assertIn("PASS", train_watch.summary(report))
        self.assertIn("FAIL", train_watch.summary(dict(status="failed", stage="train")))
        bodies = ["Qwen4 training PASS — x", "Qwen4 training FAIL — a",
                  "Qwen4 training FAIL — b"]
        self.assertEqual(train_watch.consecutive_failures(bodies), 2)
        self.assertEqual(train_watch.consecutive_failures(bodies[:1]), 0)


if __name__ == "__main__":
    unittest.main()
