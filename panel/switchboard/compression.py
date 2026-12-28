"""Compression protocol: compact keys (yaml_mini style) + gzip over a threshold.

Bot-to-bot messages and handoff records are packed by software and unwrapped
locally by software; nothing a human reads raw is ever compressed (use
``pack(..., for_human=True)`` for that path - plain compact text, no gzip).
"""

import base64
import gzip
import json
import re

from ..web_recipes import yaml_mini

DEFAULT_THRESHOLD = 512

# Fixed vocabulary: long frequent keys -> 1-2 letter codes. Invertible.
VOCAB = {
    "message": "m",
    "job_id": "j",
    "lane": "l",
    "payload": "p",
    "target": "t",
    "status": "s",
    "error": "e",
    "created": "c",
    "kind": "k",
    "version": "v",
    "result": "r",
    "summary": "sm",
    "snapshot": "sn",
    "handoff": "h",
    "priority": "pr",
    "idempotency_key": "ik",
    "reply_to": "rt",
    "payload_ref": "pf",
    "approval": "ap",
    "deadline": "dl",
    "note": "n",
    "source": "src",
}
_SHORT_TO_LONG = {v: k for k, v in VOCAB.items()}
# A short code may not itself be a long key, or the map would not invert.
assert not (_SHORT_TO_LONG.keys() & VOCAB.keys()), "vocabulary is not invertible"

_BARE = re.compile(r"^[A-Za-z_][A-Za-z0-9_./\-]*$")
_BARE_UNSAFE = {"true", "false", "null"}


def shrink(obj, changed=None):
    """Apply the compact key vocabulary recursively; returns a copy.

    Short codes that were actually substituted are collected into ``changed``
    so unpacking can restore exactly those keys and nothing else.
    """
    changed = set() if changed is None else changed

    def walk(value):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                short = VOCAB.get(key, key)
                if short != key:
                    changed.add(short)
                out[short] = walk(item)
            return out
        if isinstance(value, list):
            return [walk(v) for v in value]
        return value

    return walk(obj)


def grow(obj, keymap=None):
    mapping = _SHORT_TO_LONG if keymap is None else (keymap or {})
    if isinstance(obj, dict):
        return {mapping.get(k, k): grow(v, keymap) for k, v in obj.items()}
    if isinstance(obj, list):
        return [grow(v, keymap) for v in obj]
    return obj


def _dump_value(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, str):
        if _BARE.match(value) and value not in _BARE_UNSAFE:
            return value
        return json.dumps(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = repr(round(value, 6))
        if re.fullmatch(r"-?\d+\.\d+", text):
            return text
        return json.dumps(str(value))
    if isinstance(value, dict):
        return "{%s}" % ", ".join(
            "%s: %s" % (_dump_value(k), _dump_value(v))
            for k, v in value.items()
        )
    if isinstance(value, list):
        return "[%s]" % ", ".join(_dump_value(v) for v in value)
    raise TypeError("compact encoding supports scalars/dicts/lists, got %r"
                    % type(value).__name__)


def encode_compact(obj):
    """Encode to the yaml_mini-supported compact subset (decoded by yaml_mini)."""
    if not isinstance(obj, dict):
        raise TypeError("top level must be a mapping")
    return "\n".join(
        "%s: %s" % (_dump_value(k), _dump_value(v)) for k, v in obj.items()
    ) + "\n"


def decode_compact(text):
    """Decode compact text back to Python values (yaml_mini does the parsing)."""
    return yaml_mini.loads(text)


def pack(obj, threshold=DEFAULT_THRESHOLD, compress=True, for_human=False):
    """Pack a payload into a transfer envelope.

    Over ``threshold`` bytes the compact text is gzipped and base64-wrapped
    (software unwraps it locally).  ``for_human=True`` never compresses: a
    human always reads plain compact text.  The envelope carries ``km``, the
    exact key map that was applied, so unpacking is lossless.
    """
    changed = set()
    body = encode_compact(shrink(obj, changed))
    raw = body.encode("utf-8")
    envelope = {"v": 1, "enc": "mini", "d": body}
    if changed:
        envelope["km"] = {c: _SHORT_TO_LONG[c] for c in sorted(changed)}
    if not for_human and compress and len(raw) > threshold:
        envelope["enc"] = "mini+gzip"
        envelope["d"] = base64.b64encode(gzip.compress(raw)).decode("ascii")
    return envelope


def unpack(envelope):
    """Inverse of pack. Raises ValueError on anything it cannot unwrap."""
    if not isinstance(envelope, dict) or envelope.get("v") != 1:
        raise ValueError("unknown envelope")
    enc = envelope.get("enc")
    data = envelope.get("d")
    keymap = envelope.get("km") or {}
    if not isinstance(keymap, dict):
        raise ValueError("bad key map")
    if enc == "mini" and isinstance(data, str):
        return grow(decode_compact(data), keymap)
    if enc == "mini+gzip" and isinstance(data, str):
        try:
            raw = gzip.decompress(base64.b64decode(data))
        except (OSError, ValueError) as exc:
            raise ValueError("bad gzip payload") from exc
        return grow(yaml_mini.loads(raw.decode("utf-8")), keymap)
    raise ValueError("unknown encoding %r" % (enc,))


def pack_message(message, threshold=DEFAULT_THRESHOLD, compress=True):
    """Bot-to-bot message: compact keys, then gzip over the threshold."""
    return pack(message, threshold=threshold, compress=compress)


def unpack_message(envelope):
    return unpack(envelope)


def pack_handoff(record, threshold=DEFAULT_THRESHOLD, compress=True):
    """Handoff record: same protocol; the next bot loads only the record."""
    return pack(record, threshold=threshold, compress=compress)


def unpack_handoff(envelope):
    return unpack(envelope)
