import struct
import tempfile
import unittest
from pathlib import Path

import gguf_inspect


def _string(text):
    data = text.encode()
    return struct.pack("<Q", len(data)) + data


def write_gguf(path, metadata, tensors):
    """metadata: {key: (type, value)} with type in (str, u32, arr_str); tensors: {name: dims}."""
    out = [b"GGUF", struct.pack("<I", 3), struct.pack("<Q", len(tensors)),
           struct.pack("<Q", len(metadata))]
    for key, (kind, value) in metadata.items():
        out.append(_string(key))
        if kind == "str":
            out.append(struct.pack("<I", 8) + _string(value))
        elif kind == "u32":
            out.append(struct.pack("<I", 4) + struct.pack("<I", value))
        elif kind == "arr_str":
            out.append(struct.pack("<I", 9) + struct.pack("<I", 8)
                       + struct.pack("<Q", len(value)) + b"".join(_string(v) for v in value))
    for name, dims in tensors.items():
        out.append(_string(name))
        out.append(struct.pack("<I", len(dims)))
        for dim in dims:
            out.append(struct.pack("<Q", dim))
        out.append(struct.pack("<I", 0))  # tensor type F32
        out.append(struct.pack("<Q", 0))  # offset
    Path(path).write_bytes(b"".join(out))


class InspectTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / "base.gguf"
        write_gguf(self.base, {
            "general.architecture": ("str", "qwen4"),
            "general.name": ("str", "Qwen4-35B-A3B English-only test build"),
            "qwen4.block_count": ("u32", 40),
            "qwen4.embedding_length": ("u32", 2048),
            "tokenizer.ggml.tokens": ("arr_str", ["a", "b", "c"]),
        }, {
            "token_embd.weight": [3, 2048],
            "blk.0.attn_q.weight": [2048, 4096],
            "blk.0.attn_k.weight": [2048, 1024],
        })

    def test_summary(self):
        info = gguf_inspect.read_gguf(self.base)
        summary = gguf_inspect.base_summary(info)
        self.assertEqual(summary["layers"], 40)
        self.assertEqual(summary["hidden"], 2048)
        self.assertEqual(summary["vocab_size"], 3)
        self.assertEqual(summary["tensors"], 3)

    def test_adapter_matches_despite_vocab_cut(self):
        adapter = self.root / "adapter.gguf"
        write_gguf(adapter, {}, {
            "blk.0.attn_q.weight.lora_a": [2048, 16],
            "blk.0.attn_q.weight.lora_b": [16, 4096],
        })
        ok, problems = gguf_inspect.check_adapter(
            gguf_inspect.read_gguf(self.base), gguf_inspect.read_gguf(adapter))
        self.assertTrue(ok, problems)

    def test_adapter_mismatch_is_named(self):
        adapter = self.root / "adapter.gguf"
        write_gguf(adapter, {}, {
            "blk.0.attn_q.weight.lora_a": [1024, 16],   # wrong input width
            "blk.0.attn_q.weight.lora_b": [16, 4096],
            "blk.9.attn_q.weight.lora_a": [2048, 16],   # missing base tensor pair
        })
        ok, problems = gguf_inspect.check_adapter(
            gguf_inspect.read_gguf(self.base), gguf_inspect.read_gguf(adapter))
        self.assertFalse(ok)
        self.assertTrue(any("input width" in p for p in problems))
        self.assertTrue(any("blk.9" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
