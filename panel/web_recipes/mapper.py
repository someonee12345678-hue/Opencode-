"""HAR mapper (spec section 9 step 4).

HAR + goal + one example expected value -> a recipe draft:

- find the response holding the expected value (the answer),
- mark every dynamic value in the answer's request,
- trace each one to an earlier response (graph, leaf to root),
- emit recipe.arazzo.yaml + api.openapi.yaml + expect.json,
- save the responses under tests/ so the draft replays offline.

Deterministic: no AI.  Own code only (the Integuru idea, not its AGPL code).
"""

import hashlib
import json
from pathlib import Path

from panel.web_recipes import yaml_mini


class MapperError(ValueError):
    pass


def _deep_find(document, wanted, path=""):
    """All JSON pointers (string form) whose leaf value equals `wanted`."""
    found = []
    if isinstance(document, dict):
        for name, child in document.items():
            if child == wanted and not isinstance(child, (dict, list)):
                found.append(path + "/" + name)
            found.extend(_deep_find(child, wanted, path + "/" + name))
    elif isinstance(document, list):
        for index, child in enumerate(document):
            if child == wanted and not isinstance(child, (dict, list)):
                found.append("%s/%d" % (path, index))
            found.extend(_deep_find(child, wanted, "%s/%d" % (path, index)))
    return found


def _parse_har(har):
    entries = []
    for entry in har.get("log", {}).get("entries", []):
        request = entry.get("request", {})
        response = entry.get("response", {})
        url = request.get("url", "")
        base = _base_url(url)
        path_only = url[len(base):].split("?")[0] if base else url.split("?")[0]
        text = response.get("content", {}).get("text")
        try:
            body = json.loads(text) if text else None
        except ValueError:
            body = None
        entries.append({
            "method": request.get("method", "GET"),
            "url": url,
            "path": path_only,
            "query": _parse_query(url),
            "headers": {h["name"]: h["value"]
                        for h in request.get("headers", [])
                        if h["name"].lower() not in ("cookie", "authorization")},
            "body": _parse_body((request.get("postData") or {}).get("text", "")),
            "status": response.get("status", 0),
            "json": body,
        })
    return entries


def _parse_query(url):
    out = []
    if "?" not in url:
        return out
    for pair in url.split("?", 1)[1].split("&"):
        name, _, value = pair.partition("=")
        out.append((name, value))
    return out


def _parse_body(text):
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


def _request_inputs(entry):
    """The request's scalar inputs: (where, name, value)."""
    inputs = []
    for i, segment in enumerate([s for s in entry["path"].split("/") if s]):
        inputs.append(("path", str(i), segment))
    for name, value in entry["query"]:
        inputs.append(("query", name, value))
    body = entry["body"]
    if isinstance(body, dict):
        for name, value in body.items():
            if not isinstance(value, (dict, list)):
                inputs.append(("body", name, value))
    return inputs


def _trace_chain(entries, answer_index):
    """Leaf to root: each entry plus where its inputs came from."""
    chain = []

    def trace(index):
        entry = entries[index]
        sources = {}
        candidates = _request_inputs(entry) + [
            ("header", name, value)
            for name, value in sorted(entry["headers"].items())
            if name.lower() not in ("accept", "host", "user-agent",
                                    "content-type", "connection")]
        for where, name, value in candidates:
            for j in range(index - 1, -1, -1):
                if entries[j]["json"] is None:
                    continue
                pointers = _deep_find(entries[j]["json"], value)
                if not pointers and isinstance(value, str) and value.lstrip("-").isdigit():
                    pointers = _deep_find(entries[j]["json"], int(value))
                if not pointers and value == "":
                    continue
                if pointers:
                    sources[(where, name)] = (j, pointers[-1])
                    break
        chain.append({"index": index, "sources": sources, "outputs": {}})
        for j, _pointer in sorted(set(sources.values()), reverse=True):
            if not any(node["index"] == j for node in chain):
                trace(j)

    trace(answer_index)
    chain.reverse()
    return chain


def _pointer_name(pointer):
    return pointer.split("/")[-1] or "value"


def map_har(har, goal=None, expected_example=None, title="learned-recipe"):
    """Return {"arazzo", "openapi", "expect", "answer_index", "chain"}."""
    entries = _parse_har(har)
    if not entries:
        raise MapperError("HAR has no JSON responses")
    answer_index = None
    if expected_example is not None:
        for i, entry in enumerate(entries):
            if entry["json"] is not None \
                    and _deep_find(entry["json"], expected_example):
                answer_index = i
        if answer_index is None:
            raise MapperError("expected value %r not found in any response"
                              % (expected_example,))
    else:
        answer_index = len(entries) - 1

    chain = _trace_chain(entries, answer_index)
    by_index = {node["index"]: node for node in chain}

    # every referenced (source entry, pointer) becomes one named output
    for node in chain:
        for (where, name), (source_index, pointer) in node["sources"].items():
            source = by_index[source_index]
            out_name = _pointer_name(pointer)
            source["outputs"].setdefault(out_name, pointer)
            node["sources"][(where, name)] = (source_index, pointer,
                                              "%s%s" % (_STEP_OF(by_index, source_index), out_name))

    # steps, root first
    steps = []
    openapi_paths = {}
    for order, node in enumerate(chain):
        entry = entries[node["index"]]
        step_id = "step%d" % order
        path_template = _template_path(entry["path"], node, by_index)
        method = entry["method"].lower()
        operation_id = _operation_id(method, path_template)
        parameters = []
        body_inputs = {}
        for (where, name), (source_index, pointer, ref) in sorted(node["sources"].items()):
            expression = "$steps.%s.outputs.%s" % tuple(ref.split("."))
            if where == "path":
                continue  # already templated into the path
            elif where == "query":
                parameters.append({"name": name, "in": "query",
                                   "value": expression})
            elif where == "header":
                parameters.append({"name": name, "in": "header",
                                   "value": expression})
            elif where == "body":
                body_inputs[name] = expression
        outputs = {}
        for out_name, pointer in node["outputs"].items():
            outputs[out_name] = "$response.body#%s" % pointer
        if not outputs:
            outputs = {"answer": "$response.body"}
        step = {"stepId": step_id, "operationId": "api.%s" % operation_id}
        if parameters:
            step["parameters"] = parameters
        if body_inputs:
            step["requestBody"] = body_inputs
        step["successCriteria"] = [{"condition": "$statusCode == 200"}]
        step["outputs"] = outputs
        openapi_paths.setdefault(path_template, {})[method] = {
            "operationId": operation_id,
            "responses": {"200": {"description": "ok"}},
        }
        steps.append(step)

    final_step = steps[-1]
    workflow_outputs = {"%s_%s" % (final_step["stepId"], name):
                        "$steps.%s.outputs.%s" % (final_step["stepId"], name)
                        for name in final_step["outputs"]}
    arazzo = {
        "arazzo": "1.1.0",
        "info": {"title": title, "version": 1},
        "sourceDescriptions": [{"name": "api", "url": "./api.openapi.yaml",
                                "type": "openapi"}],
        "workflows": [{"workflowId": "main", "steps": steps,
                       "outputs": workflow_outputs}],
    }
    openapi = {
        "openapi": "3.1.0",
        "info": {"title": title, "version": 1},
        "servers": [{"url": _base_url(entries[chain[0]["index"]]["url"])}],
        "paths": openapi_paths,
    }
    expect = _expect_from_shape(entries[answer_index]["json"])
    return {"arazzo": arazzo, "openapi": openapi, "expect": expect,
            "answer_index": answer_index,
            "chain": [node["index"] for node in chain]}


_STEP_PREFIX = "step"


def _STEP_OF(by_index, source_index):
    return _STEP_PREFIX + str(list(by_index).index(source_index)) + "."


def _template_path(path, node, by_index):
    segments = path.split("/")
    # path entries in the url include scheme://host, keep them verbatim
    positional = [i for i, s in enumerate(segments) if s]
    out = list(segments)
    for order, i in enumerate(positional):
        source = node["sources"].get(("path", str(order)))
        if source is not None and segments[i].isdigit():
            out[i] = "{%s}" % source[2].split(".")[1]
    return "/".join(out)


def _operation_id(method, path_template):
    words = [segment for segment in path_template.split("/")
             if segment and not segment.startswith("{")
             and not segment.startswith(("http:", "https:"))]
    camel = "".join(part.replace("-", " ").title().replace(" ", "")
                    for part in words)
    return "%s%s" % (method, camel or "root")


def _base_url(path_or_url):
    split = path_or_url.split("/")
    if len(split) >= 3 and split[0] in ("http:", "https:"):
        return "%s//%s" % (split[0], split[2])
    return ""


def _expect_from_shape(value):
    """expect.json from the answer's shape (keys and types, not values)."""

    def stub(node):
        if isinstance(node, dict):
            return {"type": "object",
                    "required": sorted(node),
                    "additionalProperties": False,
                    "properties": {name: stub(child)
                                   for name, child in node.items()}}
        if isinstance(node, list):
            return {"type": "array", "items": stub(node[0]) if node else {}}
        if isinstance(node, bool):
            return {"type": "boolean"}
        if isinstance(node, (int, float)):
            return {"type": "number"}
        if isinstance(node, str):
            return {"type": "string"}
        return {"type": "null"}

    return stub(value)


def write_draft(draft, out_dir, har=None):
    """Write the draft as a replayable recipe folder (meta.json + tests/)."""
    out_dir = Path(out_dir)
    (out_dir / "tests").mkdir(parents=True, exist_ok=True)
    (out_dir / "recipe.arazzo.yaml").write_text(_to_yaml(draft["arazzo"]))
    (out_dir / "api.openapi.yaml").write_text(_to_yaml(draft["openapi"]))
    (out_dir / "expect.json").write_text(
        json.dumps(draft["expect"], indent=2, sort_keys=True) + "\n")
    server = _base_url(draft["openapi"]["servers"][0]["url"])
    site = server.split("://", 1)[-1] if "://" in server else server
    meta = {
        "site": site,
        "task": draft["arazzo"]["info"]["title"],
        "terms_checked": {"date": "2026-12-26", "url": "about:blank",
                          "allows_automation": True,
                          "note": "draft; terms check still required"},
        "access": "public",
        "legal": False,
        "pacing": {"min_seconds_between": 2, "max_per_hour": 60},
        "learned_by": "har-mapper",
        "learned_at": "2026-12-26T00:00:00Z",
        "last_clean_run": None,
        "fail_count": 0,
        "status": "relearning",
        "lanes_allowed": ["recipe_http"],
        "shape_hash": None,
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    # saved responses under tests/ so the draft replays offline
    if har is not None:
        entries = _parse_har(har)
        for order, index in enumerate(draft["chain"]):
            entry = entries[index]
            if entry["json"] is not None:
                (out_dir / "tests" / ("step%d.json" % order)).write_text(
                    json.dumps(entry["json"]))
    return out_dir


def _to_yaml(node, indent=0):
    pad = "  " * indent
    lines = []
    if isinstance(node, dict):
        for name, value in node.items():
            lines.extend(_entry_lines(pad, name, value, indent))
    return "\n".join(lines) + "\n"


def _entry_lines(pad, name, value, indent):
    if isinstance(value, dict) and value and len(json.dumps(value)) > 60:
        lines = ["%s%s:" % (pad, name)]
        for k, v in value.items():
            lines.extend(_entry_lines(pad + "  ", k, v, indent + 1))
        return lines
    if isinstance(value, dict):
        return ["%s%s: %s" % (pad, name, _scalar(value))]
    if isinstance(value, list) and value:
        lines = ["%s%s:" % (pad, name)]
        for item in value:
            if isinstance(item, dict) and len(json.dumps(item)) > 60:
                items = list(item.items())
                for i, (k, v) in enumerate(items):
                    prefix = pad + "  - " if i == 0 else pad + "    "
                    if isinstance(v, dict) and len(json.dumps(v)) > 60:
                        lines.append("%s%s:" % (prefix, k))
                        for k2, v2 in v.items():
                            lines.extend(_entry_lines(prefix + "  ", k2, v2,
                                                      indent + 2))
                    else:
                        lines.append("%s%s: %s" % (prefix, k, _scalar(v)))
            else:
                lines.append("%s  - %s" % (pad, _scalar(item)))
        return lines
    return ["%s%s: %s" % (pad, name, _scalar(value))]


def _scalar(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(", ", ": "))
    if isinstance(value, str):
        if any(ch in value for ch in ":#,{}[]") or not value:
            return json.dumps(value)
        return value
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


def draft_id(draft):
    raw = json.dumps(draft["arazzo"], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:12]
