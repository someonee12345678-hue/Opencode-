import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bench import BUILD, CODER_RSS_LIMIT_KIB, WIRELESS, benchmark, parse_bigmoe, parse_result, summary


class ReportTests(unittest.TestCase):
    def test_coder_requires_full_workload_and_peak_rss_within_budget(self):
        timings = {
            "prompt_n": 4032, "predicted_n": 64,
            "prompt_per_second": 20, "predicted_per_second": 5,
        }
        quant = "UD-IQ2_XXS"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards = root / "models" / quant
            shards.mkdir(parents=True)
            for index in (1, 2):
                (shards / f"Qwen4-35B-A3B-{quant}-{index:05d}-of-00002.gguf").touch()
            with (patch("bench.subprocess.Popen") as launch,
                  patch("bench.generate", return_value=({"timings": timings}, None, None, None)) as generate,
                  patch("bench.proc_value") as proc_value):
                for peak, prompt, status in (
                    (CODER_RSS_LIMIT_KIB, 4032, "ok"),
                    (CODER_RSS_LIMIT_KIB + 1, 4032, "Over RSS budget"),
                    (None, 4032, "RSS unavailable"),
                    (CODER_RSS_LIMIT_KIB, 4031, "failed"),
                ):
                    with self.subTest(peak=peak, prompt=prompt):
                        proc_value.return_value = peak
                        timings["prompt_n"] = prompt
                        row = benchmark(root, quant, "none", 4, False, coder=True)
                        self.assertEqual(row["status"], status)
                        self.assertEqual(row["context_tokens"], 4096)
                command = launch.call_args.args[0]
                self.assertEqual(command[0], str(root / f"phone-llm-{BUILD}/bin/llama-server"))
                for flag, value in (("-c", "4096"), ("-t", "4"), ("-tb", "4"),
                                    ("--load-mode", "mmap"), ("--lazy-mode", "on")):
                    self.assertEqual(command[command.index(flag) + 1], value)
                self.assertEqual(generate.call_args.args[2], 4032)

    def test_bigmoe_session_telemetry(self):
        log = (
            'BMOE_READY {"arch":"qwen35moe","n_ctx":256}\n'
            'BMOE_PROGRESS {"step":1,"read_mb":1.0}\n'
            'BMOE_DONE {"id":1,"cancelled":false,"tokens":64,"n_prompt":121,'
            '"prefill_tps":15.5,"tok_s":4.75,"read_mib":128,"cache_hit_pct":72.5}\n'
        )
        row = parse_bigmoe(log, 2_097_152, 0)
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["prompt_tokens"], 121)
        self.assertEqual(row["prompt_tok_s"], 15.5)
        self.assertEqual(row["generation_tok_s"], 4.75)
        self.assertEqual(row["peak_rss_kib"], 2_097_152)
        self.assertAlmostEqual(row["generation_read_mb_per_token"], 2.097152)
        self.assertEqual(row["expert_cache_hit_pct"], 72.5)
        self.assertIsNone(parse_bigmoe(log.replace("72.5", "-1"), None, 0)["expert_cache_hit_pct"])
        self.assertEqual(parse_bigmoe(log.replace('"tokens":64', '"tokens":7'), None, 0)["status"], "failed")

    def test_bigmoe_unsupported_architecture(self):
        row = parse_bigmoe("error loading model: unknown model architecture: 'qwen4moe'", None, 1)
        self.assertEqual(row["status"], "unsupported architecture")
        self.assertIsNone(row["generation_tok_s"])
        self.assertIn("unknown model architecture", " ".join(row["errors"]))

    def test_timing_and_lazy_engram(self):
        timings = {
            "prompt_n": 128, "predicted_n": 64, "prompt_per_second": 40.25,
            "predicted_per_second": 12.5, "draft_n": 32, "draft_n_accepted": 24,
        }
        log = (
            "ggml-hex: Hexagon Arch version v79\n"
            "add: tensor per_layer_token_embd.weight (size = 10986 MiB) lazy read enabled\n"
            "load_tensors: offloaded 4/41 layers to GPU\n"
        )
        row = parse_result({"timings": timings}, log, 2_097_152, 10_000_000, 134_000_000, 2, None)
        row.update(quant="UD-IQ1_S", backend="HTP0", threads=4, mode="MTP")
        row = json.loads(json.dumps(row, allow_nan=False))
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["generation_read_mb_per_token"], 2)
        self.assertEqual(row["draft_tokens_accepted"], 24)
        self.assertTrue(row["engram_on_storage"])
        self.assertIn("40.25 | 12.50 | 2048.00 | 2.00 | file-backed", summary([row]))
        self.assertIn("Hexagon Arch version v79", summary([row]))
        self.assertNotIn(WIRELESS, summary([row]))

    def test_fastrpc_failure_and_missing_proc_counters(self):
        error = "ggml-hex: failed to open FastRPC session: libcdsprpc.so not found"
        row = parse_result(None, error, None, None, None, None, 1)
        row.update(quant="UD-IQ2_XXS", backend="HTP0", threads=4, mode="baseline")
        self.assertEqual(row["status"], "failed")
        self.assertIsNone(row["generation_read_mb_per_token"])
        self.assertIsNone(row["engram_on_storage"])
        self.assertIn(error, summary([row]))
        self.assertIn(WIRELESS, summary([row]))
        self.assertIn("MTP flag unavailable", summary([row], supports_mtp=False))

    def test_unavailable_io_does_not_turn_into_zero(self):
        timings = {
            "prompt_n": 128, "predicted_n": 64,
            "prompt_per_second": 20, "predicted_per_second": 5,
        }
        row = parse_result({"timings": timings}, "", 1024, None, None, None, None)
        self.assertEqual(row["status"], "ok")
        self.assertIsNone(row["generation_read_mb_per_token"])
        timings["predicted_n"] = 63
        row = parse_result({"timings": timings}, "", 1024, None, None, None, None)
        self.assertEqual(row["status"], "failed")
        self.assertIsNone(row["generation_tok_s"])


if __name__ == "__main__":
    unittest.main()
