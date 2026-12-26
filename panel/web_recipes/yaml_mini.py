"""Tiny YAML subset parser (stdlib only; PyYAML is not a dependency).

Supports exactly what recipe files in this repo use: nested mappings,
block sequences, inline flow maps/sequences, quoted strings, numbers,
booleans, null and comments.  No anchors, tags or multi-line scalars.
"""

import json
import re


class YAMLError(ValueError):
    pass


def _scalar(text):
    text = text.strip()
    if text.startswith("{") or text.startswith("["):
        return _flow(text)
    if text.startswith('"') and text.endswith('"') and len(text) >= 2:
        return json.loads(text)
    if text.startswith("'") and text.endswith("'") and len(text) >= 2:
        return text[1:-1].replace("''", "'")
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if text in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def _split_flow(text):
    """Split a flow body on top-level commas."""
    parts, depth, quote, current = [], 0, None, ""
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
            current += char
        elif char in "[{":
            depth += 1
            current += char
        elif char in "]}":
            depth -= 1
            current += char
        elif char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    if current.strip():
        parts.append(current)
    return parts


_BARE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_BARE_WORD = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-/]*$")


def _flow(text):
    """Parse an inline {..} or [..] value."""
    body = text[1:-1].strip()
    if not body:
        return {} if text.startswith("{") else []
    parts = _split_flow(body)
    if text.startswith("["):
        return [_flow_or_scalar(part) for part in parts]
    out = {}
    for part in parts:
        key, sep, value = part.partition(":")
        if not sep:
            raise YAMLError("bad flow map entry %r" % part)
        key = key.strip().strip('"').strip("'")
        out[key] = _flow_or_scalar(value)
    return out


def _flow_or_scalar(text):
    text = text.strip()
    if text.startswith("{") or text.startswith("["):
        return _flow(text)
    if text.startswith(('"', "'")):
        return _scalar(text)
    if _BARE_WORD.match(text) and text not in ("true", "false", "null"):
        return text  # unquoted word stays a string inside flow style
    return _scalar(text)


def _strip_comment(raw):
    quote = None
    for i, char in enumerate(raw):
        if quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "#" and (i == 0 or raw[i - 1] in " \t"):
            return raw[:i]
    return raw


def loads(text):
    """Parse the supported YAML subset into Python values."""
    lines = [_strip_comment(raw).rstrip()
             for raw in text.replace("\t", "  ").splitlines()]
    value, index = _block(lines, 0, 0)
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index != len(lines):
        raise YAMLError("unparsed content at line %d: %r" % (index + 1, lines[index]))
    return value


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _skip_blank(lines, index):
    while index < len(lines) and not lines[index].strip():
        index += 1
    return index


def _block(lines, index, indent):
    index = _skip_blank(lines, index)
    if index >= len(lines) or _indent(lines[index]) < indent:
        return None, index
    if lines[index].lstrip().startswith("- "):
        return _sequence(lines, index, indent)
    return _mapping(lines, index, indent)


def _sequence(lines, index, indent):
    items = []
    while True:
        index = _skip_blank(lines, index)
        if index >= len(lines):
            break
        line = lines[index]
        if _indent(line) != indent or not line.lstrip().startswith("- "):
            break
        body = line.lstrip()[2:].strip()
        index += 1
        if body:
            # "- key: value" starts a mapping inline; deeper keys follow
            if ":" in body and not body.startswith(("{", "[")):
                key, _, rest = body.partition(":")
                mapping = {}
                index = _mapping_body(lines, index, indent + 2, mapping,
                                      key.strip().strip('"'), rest.strip())
                items.append(mapping)
            else:
                items.append(_scalar(body))
        else:
            value, index = _block(lines, index, indent + 1)
            items.append(value)
    return items, index


def _mapping(lines, index, indent):
    mapping = {}
    index = _mapping_body(lines, index, indent, mapping, None, None)
    return mapping, index


def _mapping_body(lines, index, indent, mapping, pending_key, pending_value):
    index = _set_entry(lines, index, indent, mapping, pending_key, pending_value)
    while True:
        index = _skip_blank(lines, index)
        if index >= len(lines):
            break
        line = lines[index]
        if _indent(line) != indent or line.lstrip().startswith("- "):
            break
        key, _, rest = line.strip().partition(":")
        key = key.strip().strip('"').strip("'")
        rest = rest.strip()
        index += 1
        index = _set_entry(lines, index, indent, mapping, key, rest)
    return index


def _set_entry(lines, index, indent, mapping, key, value):
    if key is None:
        return index
    if value:
        mapping[key] = _scalar(value)
        return index
    # nested block: the child's indent is whatever the next non-blank line uses
    probe = _skip_blank(lines, index)
    if probe < len(lines) and _indent(lines[probe]) > indent:
        child, index = _block(lines, probe, _indent(lines[probe]))
    elif probe < len(lines) and _indent(lines[probe]) == indent \
            and lines[probe].lstrip().startswith("- "):
        child, index = _sequence(lines, probe, indent)
    else:
        mapping[key] = None
        return index
    mapping[key] = child
    return index
