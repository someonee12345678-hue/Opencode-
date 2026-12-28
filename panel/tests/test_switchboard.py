import base64
import gzip
import json
import os
import tempfile
import threading
import unittest

from panel.switchboard import (
    DEFAULT_THRESHOLD,
    SnapshotStore,
    SeenHashCache,
    pack,
    pack_handoff,
    pack_message,
    savings_from_ledger,
    send_once,
    unpack,
    unpack_handoff,
    unpack_message,
)
from panel.switchboard.hashcache import digest_bytes, digest_file
from panel.switchboard.compression import (
    decode_compact,
    encode_compact,
    grow,
    shrink,
)


class CompressionTest(unittest.TestCase):
    def test_roundtrip_small_message(self):
        message = {
            "version": "adapter/1",
            "job_id": "job-1",
            "lane": "qwen",
            "payload": {"text": "hello", "n": 3, "flag": True},
        }
        envelope = pack_message(message, threshold=10_000)
        self.assertEqual(envelope["enc"], "mini")
        self.assertEqual(unpack_message(envelope), message)

    def test_compact_keys_shrink_and_grow(self):
        shrunk = shrink({"job_id": 1, "payload": {"target": "x"}})
        self.assertEqual(shrunk, {"j": 1, "p": {"t": "x"}})
        self.assertEqual(grow(shrunk), {"job_id": 1, "payload": {"target": "x"}})

    def test_encode_compact_decodes_via_yaml_mini(self):
        text = encode_compact({"m": "hi", "n": 2, "p": {"t": "a b"}})
        self.assertEqual(decode_compact(text), {"m": "hi", "n": 2, "p": {"t": "a b"}})

    def test_big_payload_is_gzipped_and_smaller(self):
        payload = {"payload": " ".join(["token"] * 400), "job_id": "j"}
        raw = json.dumps(payload).encode()
        envelope = pack_message(payload, compress=True)
        self.assertEqual(envelope["enc"], "mini+gzip")
        self.assertLess(len(base64.b64decode(envelope["d"])), len(raw))
        self.assertEqual(unpack_message(envelope), payload)

    def test_under_threshold_not_compressed(self):
        envelope = pack({"m": "tiny"})
        self.assertEqual(envelope["enc"], "mini")
        self.assertEqual(unpack(envelope), {"m": "tiny"})

    def test_human_payload_is_never_compressed(self):
        body = " ".join(["word"] * 4000)
        envelope = pack({"payload": body}, threshold=10, for_human=True)
        self.assertEqual(envelope["enc"], "mini")
        self.assertEqual(unpack(envelope), {"payload": body})

    def test_gzip_envelope_is_really_gzip(self):
        envelope = pack({"payload": "x" * 2000})
        decoded = gzip.decompress(base64.b64decode(envelope["d"]))
        self.assertTrue(decoded.startswith(b"p: "))

    def test_handoff_roundtrip(self):
        record = {"handoff": "step-2", "job_id": "j9", "summary": "done",
                  "source": "a.py"}
        envelope = pack_handoff(record)
        self.assertEqual(unpack_handoff(envelope), record)

    def test_bad_envelope_raises(self):
        with self.assertRaises(ValueError):
            unpack({"v": 2, "enc": "mini", "d": "x"})
        with self.assertRaises(ValueError):
            unpack({"v": 1, "enc": "mini+gzip", "d": "!!not-base64!!"})

    def test_default_threshold_value(self):
        self.assertEqual(DEFAULT_THRESHOLD, 512)


class DiffSnapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SnapshotStore(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_snapshot_sends_full_text(self):
        result = self.store.update("page:home", "alpha\nbeta\n")
        self.assertTrue(result["first_seen"])
        self.assertEqual(result["diff"], "alpha\nbeta\n")

    def test_unchanged_costs_zero(self):
        self.store.update("page:home", "alpha\nbeta\n")
        result = self.store.update("page:home", "alpha\nbeta\n")
        self.assertFalse(result["changed"])
        self.assertEqual(result["diff"], "")
        self.assertEqual(result["bytes_diff"], 0)

    def test_small_change_costs_only_the_diff(self):
        big = "\n".join("line %d unchanged" % i for i in range(200))
        self.store.update("page:big", big)
        changed = big.replace("line 100 unchanged", "line 100 CHANGED")
        result = self.store.update("page:big", changed)
        self.assertTrue(result["changed"])
        self.assertFalse(result["first_seen"])
        self.assertIn("-line 100 unchanged", result["diff"])
        self.assertIn("+line 100 CHANGED", result["diff"])
        self.assertLess(result["bytes_diff"], result["bytes_full"] / 10)

    def test_snapshot_persists_across_instances(self):
        self.store.update("page:home", "one\ntwo\n")
        reopened = SnapshotStore(self.tmp.name)
        self.assertEqual(reopened.load("page:home"), "one\ntwo\n")
        result = reopened.update("page:home", "one\nTWO\n")
        self.assertIn("-two", result["diff"])
        self.assertIn("+TWO", result["diff"])

    def test_non_string_rejected(self):
        with self.assertRaises(TypeError):
            self.store.update("k", 42)


class HashSkipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = SeenHashCache(os.path.join(self.tmp.name, "seen.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_send_goes_through_then_skipped(self):
        sent = []
        first = send_once(self.cache, "aa", "payload", sent.append)
        self.assertFalse(first["skipped"])
        self.assertEqual(sent, ["payload"])
        second = send_once(self.cache, "aa", "payload", sent.append)
        self.assertTrue(second["skipped"])
        self.assertEqual(sent, ["payload"])  # AI never re-read it

    def test_cache_persists(self):
        self.cache.mark("hash-1")
        reopened = SeenHashCache(os.path.join(self.tmp.name, "seen.json"))
        self.assertTrue(reopened.seen("hash-1"))

    def test_digest_helpers(self):
        path = os.path.join(self.tmp.name, "f.txt")
        with open(path, "wb") as handle:
            handle.write(b"hello")
        self.assertEqual(digest_file(path), digest_bytes(b"hello"))

    def test_cache_is_capped(self):
        tiny = SeenHashCache(os.path.join(self.tmp.name, "tiny.json"),
                             max_entries=2)
        tiny.mark("a")
        tiny.mark("b")
        tiny.mark("c")
        self.assertFalse(tiny.seen("a"))
        self.assertTrue(tiny.seen("c"))


class SavingsTest(unittest.TestCase):
    def test_estimate_tokens(self):
        self.assertEqual(savings_from_ledger.__module__,
                         "panel.switchboard.savings")

    def test_ledger_parse_and_aggregate(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            path = os.path.join(tmp.name, "ledger.jsonl")
            rows = [
                {"at": "t", "job": "j1", "state": "queued", "detail": "x"},
                {"at": "t", "job": "j1", "state": "tokens",
                 "detail": json.dumps({"in_bytes": 400, "out_bytes": 100,
                                       "in_tokens": 100, "out_tokens": 25,
                                       "saved_bytes": 300})},
                {"at": "t", "job": "j2", "state": "tokens",
                 "detail": json.dumps({"in_bytes": 800, "out_bytes": 200,
                                       "in_tokens": 200, "out_tokens": 50,
                                       "saved_bytes": 600})},
                {"at": "t", "job": "j2", "state": "tokens", "detail": "junk"},
            ]
            with open(path, "w") as handle:
                for row in rows:
                    handle.write(json.dumps(row) + "\n")
            report = savings_from_ledger(path)
            self.assertTrue(report["available"])
            self.assertEqual(report["jobs"], 2)
            self.assertEqual(report["sends"], 2)
            self.assertEqual(report["tokens_raw_total"], 300)
            self.assertEqual(report["tokens_sent_total"], 75)
            self.assertEqual(report["saved_tokens"], 225)
            self.assertEqual(len(report["per_job"]), 2)
        finally:
            tmp.cleanup()

    def test_missing_ledger_is_not_available(self):
        report = savings_from_ledger("/nonexistent/ledger.jsonl")
        self.assertFalse(report["available"])
        self.assertIn("reason", report)


class SavingsEndpointTest(unittest.TestCase):
    def setUp(self):
        from panel.api import PanelData, create_server
        from panel.control_api import ControlStore
        tmp = tempfile.TemporaryDirectory()
        self.tmp = tmp
        path = os.path.join(tmp.name, "ledger.jsonl")
        row = {"at": "2026-12-28T00:00:00Z", "job": "j1", "state": "tokens",
               "detail": json.dumps({"in_bytes": 400, "out_bytes": 100,
                                     "in_tokens": 100, "out_tokens": 25,
                                     "saved_bytes": 300})}
        with open(path, "w") as handle:
            handle.write(json.dumps(row) + "\n")
        control = ControlStore(state_dir=os.path.join(tmp.name, "state"),
                               ledger_path=path)
        self.server = create_server(port=0, data=PanelData(),
                                    write_token="paired-example",
                                    control=control)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def test_savings_endpoint_serves_ledger_numbers(self):
        from urllib.request import urlopen
        with urlopen(
            "http://127.0.0.1:%d/v1/savings" % self.server.server_address[1]
        ) as response:
            body = json.loads(response.read())
        self.assertEqual(body["total_tokens"], 25)
        self.assertEqual(body["per_job"].get("j1"), 25)
        self.assertEqual(body["per_bot"].get("factory"), 25)
        self.assertEqual(len(body["series"]), 1)
        self.assertEqual(body["series"][0]["raw_tokens"], 100)

    def test_savings_endpoint_without_token_entries_is_empty(self):
        from urllib.request import urlopen
        empty = os.path.join(self.tmp.name, "empty.jsonl")
        open(empty, "w").close()
        self.server.control.ledger_path = empty
        with urlopen(
            "http://127.0.0.1:%d/v1/savings" % self.server.server_address[1]
        ) as response:
            body = json.loads(response.read())
        self.assertEqual(body["total_tokens"], 0)
        self.assertEqual(body["series"], [])


if __name__ == "__main__":
    unittest.main()
