"""Replay engine (spec section 9 step 2).

Runs a saved recipe as plain web calls: no AI, no browser.  Uses
arazzo-runner when it is importable, else this stdlib runner.  The
transport is injected, so tests replay offline from the recipe's
`tests/` files with no network.

Gate rule: the final answer is validated against expect.json and its
shape hash is compared to meta.json's saved shape_hash.  A mismatch
closes the gate: no result passes on, only which check failed.
Per-site pacing (meta.pacing) is enforced before every request.
"""

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:  # optional dependency; the stdlib runner below is the fallback
    import arazzo_runner  # noqa: F401
    HAS_ARAZZO_RUNNER = True
except ImportError:
    HAS_ARAZZO_RUNNER = False

from panel.web_recipes import yaml_mini

RETRY_LIMIT = 3


class ReplayError(ValueError):
    """The recipe could not be replayed; message names the failing check."""


def shape_hash(value):
    """Hash of an answer's structure: keys and JSON types, not values."""
    def stub(node):
        if isinstance(node, dict):
            return {name: stub(child) for name, child in sorted(node.items())}
        if isinstance(node, list):
            return [stub(node[0])] if node else []
        if isinstance(node, bool):
            return "bool"
        if isinstance(node, (int, float)):
            return "number"
        if isinstance(node, str):
            return "string"
        return "null"
    return hashlib.sha256(json.dumps(stub(value), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


class Pacer:
    """Per-site pacing from meta.pacing; clock and sleep are injectable."""

    def __init__(self, site, min_seconds_between, max_per_hour, *,
                 state_path=None, clock=time.time, sleep=time.sleep):
        self.site = site
        self.min_seconds_between = min_seconds_between
        self.max_per_hour = max_per_hour
        self.state_path = Path(state_path) if state_path else None
        self.clock = clock
        self.sleep = sleep
        self._sent = self._load()

    def _load(self):
        if self.state_path is None:
            return []
        try:
            return json.loads(self.state_path.read_text())["timestamps"]
        except (OSError, ValueError, KeyError):
            return []

    def _save(self):
        if self.state_path is not None:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps({"timestamps": self._sent[-200:]}))

    def wait(self):
        now = self.clock()
        hour_ago = now - 3600
        recent = [stamp for stamp in self._sent if stamp > hour_ago]
        if recent and self.min_seconds_between:
            gap = now - max(recent)
            if gap < self.min_seconds_between:
                self.sleep(self.min_seconds_between - gap)
        now = self.clock()
        recent = [stamp for stamp in self._sent if stamp > now - 3600]
        if len(recent) >= self.max_per_hour:
            wait = 3600 - (now - min(recent))
            self.sleep(max(wait, 0.0))
            now = self.clock()
            recent = [stamp for stamp in self._sent if stamp > now - 3600]
        self._sent = recent + [now]
        self._save()


class CookieJar:
    """Local cookie jar; cookies never go into git (owner rule 4)."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._cookies = {}
        if self.path is not None:
            try:
                self._cookies = json.loads(self.path.read_text())
            except (OSError, ValueError):
                self._cookies = {}

    def headers_for(self, url):
        host = urllib.parse.urlsplit(url).netloc
        jar = self._cookies.get(host, {})
        if not jar:
            return {}
        return {"Cookie": "; ".join("%s=%s" % kv for kv in jar.items())}

    def store(self, url, headers):
        host = urllib.parse.urlsplit(url).netloc
        jar = self._cookies.setdefault(host, {})
        for value in headers.get("set-cookie", "").split(","):
            pair = value.split(";", 1)[0]
            if "=" in pair:
                name, _, val = pair.partition("=")
                jar[name.strip()] = val.strip()
        if self.path is not None and jar:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._cookies))


def urllib_transport(method, url, *, params, headers, body, operation_id=None,
                     step_id=None):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            status = response.status
            set_cookie = response.headers.get("Set-Cookie", "")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
        set_cookie = exc.headers.get("Set-Cookie", "") if exc.headers else ""
    parsed = json.loads(raw.decode("utf-8")) if raw else None
    return status, parsed, {"set-cookie": set_cookie}


class SavedTransport:
    """Offline transport: replays saved responses from the recipe's tests/.

    Files are keyed by stepId (tests/<stepId>.json); the operationId is
    accepted as a fallback key.
    """

    def __init__(self, recipe_dir):
        self.responses = {}
        tests = Path(recipe_dir) / "tests"
        if tests.is_dir():
            for path in sorted(tests.glob("*.json")):
                self.responses[path.stem] = json.loads(path.read_text())
        self.calls = []

    def __call__(self, method, url, *, params, headers, body, operation_id=None,
                 step_id=None):
        self.calls.append((method, url, params, headers))
        key = step_id if step_id in self.responses else operation_id
        if key not in self.responses:
            raise ReplayError("no saved response for %r" % (step_id or operation_id))
        return 200, self.responses[key], {}


class Replay:
    """One recipe replay: steps in order, values fed forward, gate at the end."""

    def __init__(self, recipe_dir, *, transport=None, cookie_jar=None,
                 retry_limit=RETRY_LIMIT):
        self.recipe_dir = Path(recipe_dir)
        self.transport = transport or urllib_transport
        self.cookie_jar = cookie_jar
        self.retry_limit = retry_limit
        self.arazzo = yaml_mini.loads(
            (self.recipe_dir / "recipe.arazzo.yaml").read_text())
        self.openapi = yaml_mini.loads(
            (self.recipe_dir / "api.openapi.yaml").read_text())
        self.meta = json.loads((self.recipe_dir / "meta.json").read_text())
        self.expect = json.loads((self.recipe_dir / "expect.json").read_text())
        self.workflow = self.arazzo["workflows"][0]
        self.base_url = self.openapi["servers"][0]["url"]

    # -- expression language -------------------------------------------
    def _resolve(self, value, context):
        if not isinstance(value, str) or not value.startswith("$"):
            return value
        return _lookup(value, context)

    def _operation(self, dotted):
        source_name, _, operation_id = dotted.partition(".")
        for path, methods in self.openapi["paths"].items():
            for method, spec in methods.items():
                if spec.get("operationId") == operation_id:
                    return path, method, spec
        raise ReplayError("operationId %r not found" % dotted)

    def _url_for(self, path, params):
        url = self.base_url + path
        query = {}
        for param in params:
            location = param.get("in")
            if location == "path":
                url = url.replace("{%s}" % param["name"],
                                  urllib.parse.quote(str(param["_value"])))
            elif location == "query":
                query[param["name"]] = param["_value"]
            elif location == "header":
                pass  # headers handled in the call
        return url, query

    def _run_step(self, step, context, checks):
        path, method, spec = self._operation(step["operationId"])
        params = []
        for param in step.get("parameters", []):
            param = dict(param)
            param["_value"] = self._resolve(param.get("value"), context)
            params.append(param)
        url, query = self._url_for(path, params)
        headers = {"Accept": "application/json"}
        for param in params:
            if param.get("in") == "header":
                headers[param["name"]] = str(param["_value"])
        if self.cookie_jar is not None:
            headers.update(self.cookie_jar.headers_for(url))
        body = None
        if "requestBody" in step:
            body = json.dumps(
                {name: self._resolve(value, context)
                 for name, value in step["requestBody"].items()}).encode()

        operation_id = step["operationId"].split(".", 1)[1]
        status, payload, extra = self._request_with_retries(
            method, url, params=params, headers=headers, body=body,
            operation_id=operation_id, step_id=step["stepId"])
        if self.cookie_jar is not None:
            self.cookie_jar.store(url, extra)
        context["steps"][step["stepId"]] = {
            "statusCode": status, "body": payload, "headers": extra}
        context["response"] = context["steps"][step["stepId"]]
        context["statusCode"] = status
        for criterion in step.get("successCriteria", []):
            checks.append({"step": step["stepId"],
                           "condition": criterion.get("condition", ""),
                           "passed": _criterion_passes(criterion, context)})
        for name, expression in step.get("outputs", {}).items():
            context["steps"][step["stepId"]].setdefault("outputs", {})[name] = \
                self._resolve(expression, context)
        return context["steps"][step["stepId"]]

    def _request_with_retries(self, method, url, *, params, headers, body,
                              operation_id, step_id=None):
        attempts = 0
        last_error = None
        while attempts < self.retry_limit:
            attempts += 1
            try:
                status, payload, extra = self.transport(
                    method, url, params=params, headers=headers, body=body,
                    operation_id=operation_id, step_id=step_id)
                if isinstance(status, int) and 200 <= status < 300:
                    return status, payload, extra
                last_error = "status %s" % status
            except ReplayError:
                raise
            except Exception as exc:  # network trouble: retry, then fail
                last_error = "transport error"
                payload = None
                extra = {}
            if attempts < self.retry_limit:
                time.sleep(0.1 * attempts)
        raise ReplayError("step %r failed after %d tries: %s"
                          % (operation_id, attempts, last_error))

    # -- gate ------------------------------------------------------------
    def _gate(self, outputs, checks):
        failed = [c for c in checks if not c["passed"]]
        if failed:
            return {"gate": "closed", "failed_check": failed[0],
                    "error_code": "RECIPE-001"}
        if "post" in outputs:
            answer = outputs["post"]
        elif "posts" in outputs:
            answer = outputs["posts"]
        elif len(outputs) == 1:
            answer = next(iter(outputs.values()))
        else:
            answer = outputs
        try:
            _check_against(self.expect, answer, path="answer")
        except ReplayError as exc:
            return {"gate": "closed", "failed_check": {"check": str(exc)},
                    "error_code": "RECIPE-002"}
        digest = shape_hash(answer)
        saved = self.meta.get("shape_hash")
        if saved and saved != digest:
            return {"gate": "closed",
                    "failed_check": {"check": "shape changed: %s != %s"
                                     % (digest, saved)},
                    "error_code": "RECIPE-002"}
        return {"gate": "open", "shape_hash": digest}

    # -- entry point ------------------------------------------------------
    def run(self, inputs=None, *, pacer=None):
        inputs = inputs or {}
        context = {"inputs": inputs, "steps": {}, "response": None}
        declared = self.workflow.get("inputs", {})
        for name in declared.get("required", []):
            if name not in inputs:
                raise ReplayError("missing required input %r" % name)
        checks = []
        for step in self.workflow["steps"]:
            if pacer is not None:
                pacer.wait()
            self._run_step(step, context, checks)
        outputs = {name: self._resolve(expression, context)
                   for name, expression in self.workflow.get("outputs", {}).items()}
        result = {"outputs": outputs, "checks": checks}
        result.update(self._gate(outputs, checks))
        return result


def _lookup(expression, context):
    # $inputs.q / $steps.<id>.outputs.<name> / $response.body#/ptr / $statusCode
    parts = expression[1:].split(".")
    node = context
    pointer = None
    for i, part in enumerate(parts):
        if "#" in part:
            base, _, raw_pointer = part.partition("#")
            if isinstance(node, dict) and base in node:
                node = node[base]
            pointer = raw_pointer
            parts_remaining = parts[i + 1:]
            for extra in parts_remaining:
                pointer += "/" + extra
            break
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list):
            node = node[int(part)]
        else:
            raise ReplayError("cannot resolve expression %r at %r"
                              % (expression, part))
    if pointer is not None:
        for part in pointer.split("/"):
            if part == "":
                continue
            if isinstance(node, list):
                node = node[int(part)]
            elif isinstance(node, dict) and part in node:
                node = node[part]
            else:
                raise ReplayError("pointer %r misses in %r" % (expression, pointer))
    return node


def _criterion_passes(criterion, context):
    condition = criterion.get("condition", "")
    match = _CONDITION.match(condition.replace(" ", ""))
    if not match:
        return False
    left, operator, right = match.groups()
    actual = _lookup(left, context) if left.startswith("$") else left
    try:
        expected = int(right)
    except ValueError:
        expected = right.strip("'\"")
    if operator == "==":
        return actual == expected
    if operator == "!=":
        return actual != expected
    return False


_CONDITION = re.compile(r"^(\$[A-Za-z0-9_.#/]+)(==|!=)(.+)$")


def _check_against(schema, value, path="root"):
    expected_type = schema.get("type")
    ok = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "null": lambda v: v is None,
    }
    if expected_type in ok and not ok[expected_type](value):
        raise ReplayError("%s: expected %s, got %s"
                          % (path, expected_type, type(value).__name__))
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                raise ReplayError("%s: missing %r" % (path, name))
        allowed = set(schema.get("properties", {}))
        if schema.get("additionalProperties") is False and allowed:
            extra = set(value) - allowed
            if extra:
                raise ReplayError("%s: unexpected fields %s" % (path, sorted(extra)))
        props = schema.get("properties", {})
        for name, child in value.items():
            if name in props:
                _check_against(props[name], child, path + "." + name)
    if isinstance(value, list) and "items" in schema:
        for i, child in enumerate(value):
            _check_against(schema["items"], child, "%s[%d]" % (path, i))
