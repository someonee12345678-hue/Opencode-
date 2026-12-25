"""Read GGUF metadata and check a LoRA adapter against a base model.

Issue #717, Part 2 asks what the phone's preferred Qwen4-35B-A3B file is
(the "8 GB English-only build" that phone/qwen4_backup_brain.sh picks as
the smallest matching GGUF on the phone) and whether a LoRA trained on
the full model's attention and gated-delta-net layers loads on it in
llama.cpp. That file lives on the phone, not in this repository, so this
tool answers it where the file is: it is a stdlib `gguf-dump` for the
fields that matter (name, architecture, layers, hidden size, vocabulary
size) plus a tensor-by-tensor adapter check.

    python3 gguf_inspect.py BASE.gguf [--adapter ADAPTER.gguf]

The adapter check is the llama.cpp `--lora` rule: every adapter tensor
`X.lora_a` / `X.lora_b` needs the base tensor `X` to exist, with the
LoRA's input width equal to the base tensor's input width and its output
width equal to the base tensor's output width. A build cut down only in
its vocabulary (token embedding / output rows) keeps every attention and
gated-delta-net tensor's name and shape, so an attention-only adapter
still matches; a build that changed the hidden size or the layer count
does not, and this tool says which tensors failed.
"""
import json
from pathlib import Path
import struct
import sys

_TYPES = {0: ("B", 1), 1: ("b", 1), 2: ("H", 2), 3: ("h", 2), 4: ("I", 4),
          5: ("i", 4), 6: ("f", 4), 7: ("?", 1), 10: ("Q", 8), 11: ("q", 8),
          12: ("d", 8)}
_STRING = 8
_ARRAY = 9


class Reader:
    def __init__(self, handle):
        self.handle = handle

    def read(self, count):
        data = self.handle.read(count)
        if len(data) != count:
            raise ValueError("Truncated GGUF file.")
        return data

    def scalar(self, fmt):
        return struct.unpack("<" + fmt, self.read(struct.calcsize(fmt)))[0]

    def string(self):
        return self.read(self.scalar("Q")).decode("utf-8", "replace")

    def value(self, kind):
        if kind == _STRING:
            return self.string()
        if kind == _ARRAY:
            elem = self.scalar("I")
            count = self.scalar("Q")
            if elem == _STRING:
                return [self.string() for _ in range(count)]
            fmt, size = _TYPES[elem]
            if elem in (4, 5) and count > 4096:  # large numeric arrays: count only
                self.handle.seek(count * size, 1)
                return f"<{count} values>"
            return [self.scalar(fmt) for _ in range(count)]
        return self.scalar(_TYPES[kind][0])


def read_gguf(path):
    """Header, metadata and tensor shapes of a GGUF file. No tensor data is read."""
    path = Path(path)
    with path.open("rb") as handle:
        reader = Reader(handle)
        if reader.read(4) != b"GGUF":
            raise ValueError(f"{path} is not a GGUF file.")
        version = reader.scalar("I")
        tensor_count = reader.scalar("Q")
        kv_count = reader.scalar("Q")
        metadata = {}
        for _ in range(kv_count):
            key = reader.string()
            kind = reader.scalar("I")
            value = reader.value(kind)
            if key == "tokenizer.ggml.tokens" and isinstance(value, list):
                metadata[key] = f"<{len(value)} tokens>"
                metadata["vocab_size"] = len(value)
            else:
                metadata[key] = value
        tensors = {}
        for _ in range(tensor_count):
            name = reader.string()
            dims = [reader.scalar("Q") for _ in range(reader.scalar("I"))]
            reader.scalar("I")  # tensor type
            reader.scalar("Q")  # offset
            tensors[name] = dims
    return {"file": str(path), "size": path.stat().st_size, "version": version,
            "metadata": metadata, "tensors": tensors}


def base_summary(info):
    meta = info["metadata"]
    arch = meta.get("general.architecture", "")
    return {
        "file": info["file"],
        "size_bytes": info["size"],
        "name": meta.get("general.name"),
        "architecture": arch,
        "layers": meta.get(f"{arch}.block_count"),
        "hidden": meta.get(f"{arch}.embedding_length"),
        "vocab_size": meta.get("vocab_size"),
        "tensors": len(info["tensors"]),
    }


def check_adapter(base, adapter):
    """(ok, problems): does every adapter LoRA tensor fit the base model?"""
    problems = []
    pairs = {}
    for name, dims in adapter["tensors"].items():
        if name.endswith(".lora_a"):
            pairs.setdefault(name[:-len(".lora_a")], {})["a"] = dims
        elif name.endswith(".lora_b"):
            pairs.setdefault(name[:-len(".lora_b")], {})["b"] = dims
        else:
            problems.append(f"adapter tensor {name} is not a LoRA tensor")
    if not pairs:
        problems.append("the adapter holds no LoRA tensors")
    for target, sides in sorted(pairs.items()):
        if "a" not in sides or "b" not in sides:
            problems.append(f"{target}: only one of lora_a/lora_b is present")
            continue
        base_dims = base["tensors"].get(target)
        if base_dims is None:
            problems.append(f"{target}: not in the base model")
            continue
        # GGUF dims are stored input-first: base [in, out], lora_a [in, r], lora_b [r, out].
        if len(base_dims) != 2 or len(sides["a"]) != 2 or len(sides["b"]) != 2:
            problems.append(f"{target}: unexpected tensor rank")
            continue
        if sides["a"][0] != base_dims[0]:
            problems.append(f"{target}: LoRA input width {sides['a'][0]} != base {base_dims[0]}")
        if sides["b"][1] != base_dims[1]:
            problems.append(f"{target}: LoRA output width {sides['b'][1]} != base {base_dims[1]}")
        if sides["a"][1] != sides["b"][0]:
            problems.append(f"{target}: LoRA rank differs between lora_a and lora_b")
    return not problems, problems


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    adapter = None
    if "--adapter" in args:
        index = args.index("--adapter")
        adapter = args[index + 1]
        del args[index:index + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    base = read_gguf(args[0])
    print(json.dumps(base_summary(base), indent=2))
    if adapter:
        other = read_gguf(adapter)
        ok, problems = check_adapter(base, other)
        print(f"Adapter {'MATCHES' if ok else 'DOES NOT MATCH'} the base model.")
        for problem in problems:
            print(f"- {problem}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
