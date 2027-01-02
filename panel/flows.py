"""Flow/1 validation and conservative n8n workflow import."""

import ipaddress
import json
import math
import re
from collections import defaultdict, deque
from urllib.parse import urlsplit

from panel.envelope import KINDS


FLOW_VERSION = "flow/1"
TASK_KINDS = KINDS - {"control"}
TASK_PRIVACY = {"public", "kid", "micah"}
TASK_TARGETS = {"any", "panel", "phone", "laptop"}
APPROVALS = {"none", "panel", "micah"}
TRIGGER_KINDS = frozenset({
    "trigger_manual", "trigger_schedule", "trigger_webhook",
    "trigger_github_label", "trigger_folder_drop", "trigger_phone_state",
})

NODE_OUTPUTS = {
    **{kind: {"triggered"} for kind in TRIGGER_KINDS},
    "lane_select": {"selected", "manual", "stalled"},
    "task": {"success", "failed", "needs_approval", "stalled"},
    "http_request": {"success", "failed", "stalled"},
    "check": {"passed", "failed"},
    "if": {"true", "false"},
    "fallback": {"primary", "fallback", "stalled"},
    "join": {"success", "stalled"},
    "approval": {"approved", "rejected", "stalled"},
    "merge": {"success", "failed", "needs_approval", "stalled"},
    "publish": {"success", "failed", "needs_approval", "stalled"},
    "retry": {"retry", "exhausted"},
    "output": set(),
    "parallel": set(),
}
NODE_KINDS = frozenset(NODE_OUTPUTS)
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_N8N_TYPE = re.compile(r"^[A-Za-z0-9_.-]{1,200}$")
_WEBHOOK_PATH = re.compile(r"^/[A-Za-z0-9/_-]{1,99}$")
_CRON_PART = r"(?:\*|\*/[1-9][0-9]*|[0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*)"
_CRON = re.compile(rf"^{_CRON_PART}(?: {_CRON_PART}){{4}}$")
_FORBIDDEN_PAYLOAD_KEYS = {
    "action", "command", "shell", "exec", "executable", "tool", "tools",
    "url", "endpoint", "headers", "method", "merge", "publish", "push",
    "write", "destination", "lane", "provider",
}


def _string(value, *, pattern=None, max_length=200):
    return (
        isinstance(value, str)
        and bool(value)
        and len(value) <= max_length
        and not any(ord(char) < 32 or ord(char) == 127 for char in value)
        and (pattern is None or pattern.fullmatch(value) is not None)
    )


def _is_json(value):
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
        return True
    except (TypeError, ValueError, UnicodeError, RecursionError):
        return False


def _outputs_for(node):
    if node["kind"] == "parallel":
        branches = node["config"]["branches"]
        return {f"branch_{branch}" for branch in branches}
    return NODE_OUTPUTS[node["kind"]]


def flow_outputs(node):
    """Return the supported output labels for a validated flow node."""
    return _outputs_for(node)


def _has_unsafe_payload_key(value):
    if isinstance(value, dict):
        return any(
            not isinstance(key, str)
            or key.casefold() in _FORBIDDEN_PAYLOAD_KEYS
            or _has_unsafe_payload_key(child)
            for key, child in value.items()
        )
    if isinstance(value, list):
        return any(_has_unsafe_payload_key(child) for child in value)
    return False


def _valid_http_url(value):
    if not _string(value, max_length=2048):
        return False
    try:
        parts = urlsplit(value)
        host = parts.hostname
        labels = host.casefold().split(".") if host else []
        if (
            parts.scheme != "https"
            or not host
            or parts.username is not None
            or parts.password is not None
            or parts.query
            or parts.fragment
            or (parts.port not in (None, 443))
            or not re.fullmatch(r"[A-Za-z0-9.-]+", host)
            or len(labels) < 2
            or any(not label or label.startswith("-") or label.endswith("-") for label in labels)
            or not labels[-1].isalpha()
            or len(labels[-1]) < 2
            or all(label.isdigit() for label in labels)
            or any(re.fullmatch(r"0x[0-9a-f]+", label) for label in labels)
            or host.casefold() in {"localhost", "localhost.localdomain"}
            or host.casefold().endswith((".local", ".internal", ".localhost"))
            or any(word in parts.path.casefold() for word in ("token", "secret", "credential", "auth"))
            or (parts.path and not re.fullmatch(r"/[A-Za-z0-9._~/-]*", parts.path))
            or ".." in parts.path
        ):
            return False
        try:
            ipaddress.ip_address(host)
            return False
        except ValueError:
            pass
        return bool(parts.path == "" or parts.path.startswith("/"))
    except ValueError:
        return False


def _valid_cron(value):
    if not _string(value, max_length=128) or not _CRON.fullmatch(value):
        return False
    bounds = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
    for field, (minimum, maximum) in zip(value.split(), bounds):
        for part in field.split(","):
            if part == "*":
                continue
            if part.startswith("*/"):
                step = part[2:]
                if not step.isdigit() or not minimum <= int(step) <= maximum:
                    return False
                continue
            endpoints = part.split("-")
            if len(endpoints) > 2 or any(not item.isdigit() for item in endpoints):
                return False
            numbers = [int(item) for item in endpoints]
            if any(number < minimum or number > maximum for number in numbers):
                return False
            if len(numbers) == 2 and numbers[0] > numbers[1]:
                return False
    return True


def _safe_webhook_path(path):
    if not _string(path, pattern=_WEBHOOK_PATH, max_length=100) or ".." in path:
        return False
    return not any(word in path.casefold() for word in ("token", "secret", "credential", "auth"))


def _safe_repository(value):
    if not isinstance(value, str) or value.count("/") != 1:
        return False
    owner, repository = value.split("/")
    component = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_.-]{0,98}[A-Za-z0-9])?$")
    return bool(component.fullmatch(owner) and component.fullmatch(repository))


def _check_declarations(config):
    if "engine" in config and config["engine"] != "legal-engine":
        raise ValueError("unsupported engine declaration")
    if "job" in config and config["job"] != "legal":
        raise ValueError("unsupported job declaration")


def _check_config(node):
    kind = node["kind"]
    config = node["config"]
    if not _is_json(config):
        raise ValueError("node config must contain finite JSON values")

    if kind in {"trigger_manual", "fallback", "merge", "publish"}:
        if config:
            raise ValueError("node config has unsupported fields")
        return

    if kind == "trigger_schedule":
        if set(config) != {"cron", "timezone"}:
            raise ValueError("schedule trigger requires cron and timezone")
        if not _valid_cron(config["cron"]):
            raise ValueError("schedule cron expression is invalid")
        if config["timezone"] != "UTC":
            raise ValueError("schedule timezone must be UTC")
        return

    if kind == "trigger_webhook":
        if set(config) != {"path", "method"}:
            raise ValueError("webhook trigger requires path and method")
        if not _safe_webhook_path(config["path"]):
            raise ValueError("webhook path is invalid")
        if not isinstance(config["method"], str) or config["method"] not in {"GET", "POST"}:
            raise ValueError("webhook method is invalid")
        return

    if kind == "trigger_github_label":
        if set(config) != {"repository", "label"}:
            raise ValueError("GitHub label trigger requires repository and label")
        if (
            not _safe_repository(config["repository"])
            or not _string(config["label"], max_length=100)
        ):
            raise ValueError("GitHub label trigger values are invalid")
        return

    if kind == "trigger_folder_drop":
        if (
            set(config) != {"folder"}
            or not isinstance(config["folder"], str)
            or config["folder"] not in {"inbox", "uploads"}
        ):
            raise ValueError("folder trigger must use an allowed logical folder")
        return

    if kind == "trigger_phone_state":
        if (
            set(config) != {"charging", "wifi"}
            or config["charging"] is not True
            or config["wifi"] is not True
        ):
            raise ValueError("phone trigger requires charging and Wi-Fi")
        return

    if kind == "lane_select":
        allowed = {"lane", "kind", "privacy", "target"}
        if set(config) - allowed or not {"lane", "kind"} <= set(config):
            raise ValueError("lane selection requires a lane and job kind")
        if not _string(config["lane"], max_length=128):
            raise ValueError("lane name is invalid")
        if not isinstance(config["kind"], str) or config["kind"] not in TASK_KINDS:
            raise ValueError("lane selection job kind is invalid")
        if not isinstance(config.get("privacy", "public"), str) or config.get("privacy", "public") not in TASK_PRIVACY:
            raise ValueError("lane selection privacy is invalid")
        if not isinstance(config.get("target", "any"), str) or config.get("target", "any") not in TASK_TARGETS:
            raise ValueError("lane selection target is invalid")
        if config.get("privacy", "public") == "kid" and config.get("target", "any") != "laptop":
            raise ValueError("kid lane selection must target the laptop")
        return

    if kind == "task":
        allowed = {"kind", "payload", "privacy", "target", "approval", "engine", "job", "task_type"}
        if set(config) - allowed or not {"kind", "payload"} <= set(config):
            raise ValueError("task config requires kind and payload")
        _check_declarations(config)
        if not isinstance(config["kind"], str) or config["kind"] not in TASK_KINDS:
            raise ValueError("task kind is unsupported")
        from panel.task_types import task_type
        task_type(config)
        payload = config["payload"]
        if (
            not isinstance(payload, dict)
            or set(payload) != {"prompt"}
            or not _string(payload.get("prompt"), max_length=64 * 1024)
            or len(payload["prompt"].encode("utf-8")) > 64 * 1024
        ):
            raise ValueError("task payload must contain only a nonempty prompt")
        if _has_unsafe_payload_key(payload):
            raise ValueError("task payload contains an unsupported action field")
        if not isinstance(config.get("privacy", "public"), str) or config.get("privacy", "public") not in TASK_PRIVACY:
            raise ValueError("task privacy is invalid")
        if not isinstance(config.get("target", "any"), str) or config.get("target", "any") not in TASK_TARGETS:
            raise ValueError("task target is invalid")
        if config.get("privacy", "public") == "kid" and config.get("target", "any") != "laptop":
            raise ValueError("kid tasks must target the laptop")
        if not isinstance(config.get("approval", "none"), str) or config.get("approval", "none") not in APPROVALS:
            raise ValueError("task approval is invalid")
        return

    if kind == "http_request":
        if set(config) != {"method", "url"} or config["method"] != "GET" or not isinstance(config["method"], str):
            raise ValueError("HTTP requests are restricted to static GET requests")
        if not _valid_http_url(config["url"]):
            raise ValueError("HTTP URL is not an allowed public HTTPS URL")
        return

    if kind == "check":
        if not isinstance(config.get("kind"), str) or config["kind"] not in TASK_KINDS:
            raise ValueError("check requires a supported job kind")
        if not isinstance(config.get("field"), str) or config["field"] not in {"status", "passed"}:
            raise ValueError("check field is invalid")
        if config.get("operator") == "exists":
            if set(config) != {"kind", "field", "operator"}:
                raise ValueError("exists checks do not accept a value")
        elif config.get("operator") == "equals":
            if set(config) != {"kind", "field", "operator", "value"}:
                raise ValueError("equals checks require a value")
            if config["field"] == "status" and (
                not isinstance(config["value"], str) or config["value"] not in {"success", "failed"}
            ):
                raise ValueError("check status value is invalid")
            if config["field"] == "passed" and type(config["value"]) is not bool:
                raise ValueError("check passed value must be a boolean")
        else:
            raise ValueError("check operator is invalid")
        return

    if kind == "if":
        if set(config) != {"field", "equals"}:
            raise ValueError("if config requires field and equals")
        if not isinstance(config["field"], str) or config["field"] not in {"status", "passed"}:
            raise ValueError("if field is invalid")
        if config["field"] == "status":
            if not isinstance(config["equals"], str) or config["equals"] not in {"success", "failed"}:
                raise ValueError("if status value is invalid")
        elif type(config["equals"]) is not bool:
            raise ValueError("if passed value must be a boolean")
        return

    if kind == "parallel":
        if set(config) != {"branches"}:
            raise ValueError("parallel config requires branches")
        branches = config["branches"]
        if (
            not isinstance(branches, list)
            or not 2 <= len(branches) <= 8
            or any(not _string(branch, pattern=_ID, max_length=32) for branch in branches)
            or len(set(branches)) != len(branches)
        ):
            raise ValueError("parallel branches must be 2 to 8 unique identifiers")
        return

    if kind == "join":
        if set(config) != {"branches"} or type(config["branches"]) is not int or not 2 <= config["branches"] <= 8:
            raise ValueError("join branches must be between 2 and 8")
        return

    if kind == "approval":
        if set(config) != {"approval"} or not isinstance(config["approval"], str) or config["approval"] not in {"panel", "micah"}:
            raise ValueError("approval config requires panel or micah approval")
        return

    if kind == "output":
        if set(config) != {"kind"} or not isinstance(config["kind"], str) or config["kind"] not in TASK_KINDS:
            raise ValueError("output requires a supported job kind")
        return

    if kind == "retry":
        if set(config) != {"max_attempts"}:
            raise ValueError("retry config requires max_attempts")
        attempts = config["max_attempts"]
        if type(attempts) is not int or not 1 <= attempts <= 5:
            raise ValueError("retry max_attempts must be between 1 and 5")


def _validate_lanes(nodes, lanes):
    if lanes is None:
        if any(node["kind"] == "lane_select" for node in nodes):
            raise ValueError("lane data is required to validate lane selection")
        return
    try:
        lane_list = list(lanes)
    except TypeError as exc:
        raise ValueError("lanes must be an iterable of lane records") from exc
    for node in nodes:
        if node["kind"] == "lane_select":
            config = node["config"]
            lane = next(
                (item for item in lane_list
                 if isinstance(item, dict) and item.get("name") == config["lane"]),
                None,
            )
            if lane is None:
                raise ValueError("lane selection references an unknown lane")
            job = {
                "kind": config["kind"],
                "target": config.get("target", "any"),
                "privacy": config.get("privacy", "public"),
            }
            from panel.router import Router
            try:
                # This checks only whether the lane could serve the task. The
                # trusted runtime classifier must still enforce legal routing.
                eligible = Router._eligible(None, lane, job, legal=False, measured=False)
            except (KeyError, TypeError):
                eligible = False
            if not eligible:
                raise ValueError("selected lane is not eligible for this job")


def _validate_declared_legal_routes(flow, start_id, nodes_by_id, adjacency, lanes):
    lane_by_name = {
        lane["name"]: lane for lane in (lanes or [])
        if isinstance(lane, dict) and isinstance(lane.get("name"), str)
    }
    pending = deque([(start_id, "engine" in flow, "job" in flow)])
    visited = set()
    while pending:
        source, engine, legal = pending.popleft()
        if (source, engine, legal) in visited:
            continue
        visited.add((source, engine, legal))
        node = nodes_by_id[source]
        config = node["config"]
        if node["kind"] == "task":
            engine = engine or "engine" in config
            legal = legal or "job" in config
        if node["kind"] == "lane_select":
            selected = next(target for target, output in adjacency[source] if output == "selected")
            selected_config = nodes_by_id[selected]["config"]
            declared_engine = engine or "engine" in selected_config
            declared_legal = legal or "job" in selected_config
            lane_name = config["lane"]
            lane = lane_by_name.get(lane_name, {})
            if (declared_engine or declared_legal) and (
                "deepseek" in lane_name.casefold()
                or str(lane.get("provider", "")).casefold() == "deepseek"
            ):
                raise ValueError("declared legal work cannot select a DeepSeek lane")
            if declared_legal and lane_name.casefold() in {"qwen-paste", "qwen-web"}:
                raise ValueError("declared legal content cannot select a Qwen paste lane")
        for target, _ in adjacency[source]:
            pending.append((target, engine, legal))


def _acyclic_after_retry_caps(nodes, adjacency):
    """After retry budgets exhaust, no retry edge can be traversed again."""
    indegree = {node["id"]: 0 for node in nodes}
    graph = defaultdict(list)
    for node in nodes:
        source = node["id"]
        for target, output in adjacency[source]:
            if node["kind"] == "retry" and output == "retry":
                continue
            graph[source].append(target)
            indegree[target] += 1
    queue = deque(node_id for node_id, degree in indegree.items() if degree == 0)
    visited = 0
    while queue:
        source = queue.popleft()
        visited += 1
        for target in graph[source]:
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    if visited != len(nodes):
        raise ValueError("retry exhaustion paths must be acyclic")


def _approval_dominates_effects(start_id, nodes_by_id, adjacency):
    pending = deque([(start_id, False)])
    visited = {(start_id, False)}
    while pending:
        source, approved = pending.popleft()
        node = nodes_by_id[source]
        if node["kind"] in {"merge", "publish"} and not approved:
            raise ValueError("merge and publish require an owner-approved path")
        for target, output in adjacency[source]:
            next_approved = approved
            if node["kind"] == "approval":
                next_approved = output == "approved" and node["config"]["approval"] == "micah"
            state = (target, next_approved)
            if state not in visited:
                visited.add(state)
                pending.append(state)


def validate_flow(flow, lanes=None):
    """Validate a Flow/1 graph, raising ValueError without echoing input values.

    User-authored flow data cannot classify work as non-legal. Lane eligibility
    here does not authorize dispatch; runtime routing must fail closed when no
    trusted classification is available, including fallback and resumed runs.
    """
    required = {"id", "name", "version", "nodes", "connections"}
    if (not isinstance(flow, dict) or not required <= set(flow)
            or set(flow) - required - {"engine", "job"}):
        raise ValueError("flow must contain exactly the Flow/1 fields")
    _check_declarations(flow)
    if (not _string(flow["id"], pattern=_ID, max_length=64)
            or not _string(flow["name"], max_length=120) or not flow["name"].strip()):
        raise ValueError("flow id and name must be nonempty strings")
    if flow["version"] != FLOW_VERSION:
        raise ValueError("unsupported flow version")
    nodes = flow["nodes"]
    connections = flow["connections"]
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 500:
        raise ValueError("flow must contain nodes")
    if not isinstance(connections, list) or len(connections) > 2000:
        raise ValueError("flow connections must be a list")

    nodes_by_id = {}
    triggers = []
    for node in nodes:
        if (
            not isinstance(node, dict)
            or set(node) != {"id", "kind", "config", "position"}
            or not _string(node["id"], pattern=_ID, max_length=64)
            or not isinstance(node["kind"], str)
            or node["kind"] not in NODE_KINDS
            or not isinstance(node["config"], dict)
        ):
            raise ValueError("invalid flow node")
        if node["id"] in nodes_by_id:
            raise ValueError("flow node ids must be unique")
        position = node["position"]
        if (
            not isinstance(position, dict)
            or set(position) != {"x", "y"}
            or any(
                not isinstance(position[key], (int, float))
                or isinstance(position[key], bool)
                or not math.isfinite(position[key])
                for key in ("x", "y")
            )
        ):
            raise ValueError("node position must contain finite numeric coordinates")
        _check_config(node)
        nodes_by_id[node["id"]] = node
        if node["kind"] in TRIGGER_KINDS:
            triggers.append(node["id"])

    if len(triggers) != 1:
        raise ValueError("flow must contain exactly one trigger")

    adjacency = defaultdict(list)
    output_edges = set()
    incoming = defaultdict(list)
    for connection in connections:
        if (
            not isinstance(connection, dict)
            or set(connection) != {"source", "target", "output"}
            or not isinstance(connection["source"], str)
            or not isinstance(connection["target"], str)
            or not isinstance(connection["output"], str)
        ):
            raise ValueError("invalid flow connection")
        source = connection["source"]
        target = connection["target"]
        output = connection["output"]
        if source not in nodes_by_id or target not in nodes_by_id:
            raise ValueError("flow connection references an unknown node")
        if output not in _outputs_for(nodes_by_id[source]):
            raise ValueError("flow connection uses an unsupported output")
        edge_key = (source, output)
        if edge_key in output_edges:
            raise ValueError("each node output may have only one connection")
        output_edges.add(edge_key)
        adjacency[source].append((target, output))
        incoming[target].append(source)

    start_id = triggers[0]
    if incoming[start_id]:
        raise ValueError("trigger cannot have incoming connections")
    terminal_kinds = {"output", "merge", "publish"}
    for node in nodes:
        outputs = {output for _, output in adjacency[node["id"]]}
        if outputs and outputs != _outputs_for(node):
            raise ValueError("every output of a connected node must have a connection")
        if not outputs and node["kind"] not in terminal_kinds:
            raise ValueError("all paths must terminate at output, merge, or publish")
        if node["kind"] == "join" and len(set(incoming[node["id"]])) != node["config"]["branches"]:
            raise ValueError("join inputs must match its configured branch count")

    reachable = {start_id}
    pending = deque([start_id])
    while pending:
        source = pending.popleft()
        for target, _ in adjacency[source]:
            if target not in reachable:
                reachable.add(target)
                pending.append(target)
    if len(reachable) != len(nodes):
        raise ValueError("all flow nodes must be reachable from the trigger")

    for node in nodes:
        if node["kind"] != "lane_select":
            continue
        selected_targets = [
            target for target, output in adjacency[node["id"]] if output == "selected"
        ]
        selected_task = nodes_by_id[selected_targets[0]]
        task_config = selected_task["config"]
        lane_config = node["config"]
        if (
            selected_task["kind"] != "task"
            or task_config["kind"] != lane_config["kind"]
            or task_config.get("privacy", "public") != lane_config.get("privacy", "public")
            or task_config.get("target", "any") != lane_config.get("target", "any")
        ):
            raise ValueError("lane selection must match the selected task's routing needs")

    _acyclic_after_retry_caps(nodes, adjacency)
    _approval_dominates_effects(start_id, nodes_by_id, adjacency)
    if lanes is not None:
        try:
            lanes = list(lanes)
        except TypeError as exc:
            raise ValueError("lanes must be an iterable of lane records") from exc
    _validate_lanes(nodes, lanes)
    _validate_declared_legal_routes(flow, start_id, nodes_by_id, adjacency, lanes)


def _schedule_cron(node):
    parameters = node.get("parameters", {})
    if not isinstance(parameters, dict) or set(parameters) != {"rule"}:
        return None
    rule = parameters.get("rule") if isinstance(parameters, dict) else None
    if not isinstance(rule, dict):
        return None
    if set(rule) == {"cronExpression"} and isinstance(rule["cronExpression"], str):
        cron = rule["cronExpression"]
    elif set(rule) == {"interval"} and isinstance(rule["interval"], list) and len(rule["interval"]) == 1:
        interval = rule["interval"][0]
        if not isinstance(interval, dict):
            return None
        field = interval.get("field")
        if field == "minutes" and set(interval) == {"field", "minutesInterval"}:
            amount = interval["minutesInterval"]
            cron = f"*/{amount} * * * *" if type(amount) is int and amount > 0 else ""
        elif field == "hours" and set(interval) == {"field", "hoursInterval"}:
            amount = interval["hoursInterval"]
            cron = f"0 */{amount} * * *" if type(amount) is int and amount > 0 else ""
        elif field == "days" and set(interval) == {"field", "daysInterval"}:
            amount = interval["daysInterval"]
            cron = f"0 0 */{amount} * *" if type(amount) is int and amount > 0 else ""
        else:
            return None
    else:
        return None
    return cron if _valid_cron(cron) else None


def _mapped_n8n_node(node):
    node_type = node.get("type")
    parameters = node.get("parameters", {})
    if not isinstance(parameters, dict) or "credentials" in node:
        return None
    if node_type == "n8n-nodes-base.manualTrigger" and not parameters:
        return "trigger_manual", {}
    if node_type == "n8n-nodes-base.scheduleTrigger":
        if node.get("timezone", "UTC") != "UTC":
            return None
        cron = _schedule_cron(node)
        if cron is not None:
            return "trigger_schedule", {"cron": cron, "timezone": "UTC"}
    if node_type == "n8n-nodes-base.webhook":
        path = parameters.get("path")
        if isinstance(path, str) and not path.startswith("/"):
            path = f"/{path}"
        method = parameters.get("httpMethod", "GET")
        if (
            set(parameters) <= {"path", "httpMethod", "responseMode"}
            and parameters.get("responseMode", "onReceived") == "onReceived"
            and _safe_webhook_path(path)
            and isinstance(method, str)
            and method in {"GET", "POST"}
        ):
            return "trigger_webhook", {"path": path, "method": method}
    if node_type == "n8n-nodes-base.httpRequest":
        method = parameters.get("method", "GET")
        url = parameters.get("url")
        if set(parameters) <= {"method", "url"} and method == "GET" and _valid_http_url(url):
            return "http_request", {"method": "GET", "url": url}
    if node_type == "n8n-nodes-base.if":
        if set(parameters) != {"conditions"}:
            return None
        conditions = parameters.get("conditions")
        if isinstance(conditions, dict):
            items = conditions.get("conditions")
            if isinstance(items, list) and len(items) == 1 and set(conditions) <= {"conditions", "combinator"}:
                condition = items[0]
                if isinstance(condition, dict):
                    left = condition.get("leftValue")
                    right = condition.get("rightValue")
                    operator = condition.get("operator")
                    operation = operator.get("operation") if isinstance(operator, dict) else None
                    field = {"={{$json.status}}": "status", "={{$json.passed}}": "passed"}.get(left)
                    if (
                        field is not None
                        and operation == "equals"
                        and set(condition) <= {"leftValue", "rightValue", "operator"}
                        and (
                            (field == "status" and isinstance(right, str) and right in {"success", "failed"})
                            or (field == "passed" and type(right) is bool)
                        )
                    ):
                        return "if", {"field": field, "equals": right}
    if node_type == "n8n-nodes-base.merge":
        mode = parameters.get("mode", "append")
        branches = parameters.get("numberInputs", 2)
        if mode == "append" and type(branches) is int and 2 <= branches <= 8:
            return "join", {"branches": branches}
    if node_type == "n8n-nodes-base.noOp" and not parameters:
        return "output", {"kind": "report"}
    return None


def _n8n_position(node, index):
    position = node.get("position")
    if (
        isinstance(position, (list, tuple))
        and len(position) == 2
        and all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in position
        )
    ):
        return {"x": position[0], "y": position[1]}
    return {"x": index * 200, "y": 0}


def import_n8n(workflow):
    """Import supported portions of a raw n8n export.

    Returns ``(flow, unmapped)``. Each unmapped record contains only a safe
    node id (or ``None``) and the n8n type, never node names, credentials, or
    unsupported parameters.
    """
    if not isinstance(workflow, dict):
        raise ValueError("n8n workflow must be an object")
    source_nodes = workflow.get("nodes")
    source_connections = workflow.get("connections", {})
    if not isinstance(source_nodes, list) or not isinstance(source_connections, dict):
        raise ValueError("n8n workflow nodes and connections are malformed")

    flow_nodes = []
    names_to_ids = {}
    source_by_name = {}
    unmapped = []

    def note_unmapped(source_node):
        source_id = source_node.get("id")
        safe_id = source_id if _string(source_id, pattern=_ID, max_length=64) else None
        record = {"id": safe_id, "type": source_node["type"]}
        if record not in unmapped:
            unmapped.append(record)

    seen_ids = set()
    for index, source_node in enumerate(source_nodes):
        if not isinstance(source_node, dict):
            raise ValueError("n8n workflow contains an invalid node")
        name = source_node.get("name")
        node_type = source_node.get("type")
        source_id = source_node.get("id")
        if (
            not _string(name)
            or not _string(node_type, pattern=_N8N_TYPE, max_length=200)
        ):
            raise ValueError("n8n node identity is invalid")
        if name in source_by_name:
            raise ValueError("n8n node names must be unique")
        source_by_name[name] = source_node
        mapping = _mapped_n8n_node(source_node)
        if mapping is None:
            note_unmapped(source_node)
            continue
        kind, config = mapping
        candidate_id = (
            source_id
            if _string(source_id, pattern=_ID, max_length=64)
            else f"node-{index + 1}"
        )
        if candidate_id in seen_ids:
            candidate_id = f"node-{index + 1}"
        while candidate_id in seen_ids:
            candidate_id += "-x"
        seen_ids.add(candidate_id)
        names_to_ids[name] = candidate_id
        flow_nodes.append({
            "id": candidate_id,
            "kind": kind,
            "config": config,
            "position": _n8n_position(source_node, index),
        })

    id_to_source = {node_id: source_by_name[name] for name, node_id in names_to_ids.items()}
    flow_connections = []
    http_node_ids = {
        node["id"] for node in flow_nodes if node["kind"] == "http_request"
    }
    safe_http_node_ids = set()
    drop_node_ids = set()
    for source_name, channels in source_connections.items():
        if source_name not in names_to_ids or not isinstance(channels, dict):
            continue
        source_node = source_by_name[source_name]
        mapping = _mapped_n8n_node(source_node)
        if mapping is None:
            continue
        if set(channels) - {"main"}:
            note_unmapped(source_node)
            drop_node_ids.add(names_to_ids[source_name])
            continue
        source_kind = mapping[0]
        main_outputs = channels.get("main", [])
        if not isinstance(main_outputs, list):
            continue
        for output_index, targets in enumerate(main_outputs):
            if not isinstance(targets, list):
                continue
            if source_kind == "http_request":
                if output_index != 0 or len(targets) != 1:
                    note_unmapped(source_node)
                    drop_node_ids.add(names_to_ids[source_name])
                    continue
                candidate = targets[0]
                candidate_name = candidate.get("node") if isinstance(candidate, dict) else None
                candidate_id = names_to_ids.get(candidate_name)
                candidate_node = next(
                    (item for item in flow_nodes if item["id"] == candidate_id),
                    None,
                )
                if (
                    candidate_node is None
                    or candidate_node["kind"] != "if"
                    or candidate_node["config"]["field"] != "status"
                ):
                    note_unmapped(source_node)
                    drop_node_ids.add(names_to_ids[source_name])
                    continue
                safe_http_node_ids.add(names_to_ids[source_name])
            output_name = {
                "if": {0: "true", 1: "false"},
                "trigger_manual": {0: "triggered"},
                "trigger_schedule": {0: "triggered"},
                "trigger_webhook": {0: "triggered"},
                "trigger_event": {0: "triggered"},
                "trigger_poll": {0: "triggered"},
                "trigger_interval": {0: "triggered"},
                "http_request": {0: "success"},
                "join": {0: "success"},
                "output": {},
            }.get(source_kind, {}).get(output_index)
            if output_name is None:
                note_unmapped(source_node)
                continue
            for target_item in targets:
                if not isinstance(target_item, dict):
                    continue
                target_name = target_item.get("node")
                if target_name not in names_to_ids:
                    continue
                target_node = next(
                    (item for item in flow_nodes if item["id"] == names_to_ids[target_name]),
                    None,
                )
                flow_connections.append({
                    "source": names_to_ids[source_name],
                    "target": names_to_ids[target_name],
                    "output": output_name,
                })
                if (
                    source_kind == "http_request"
                    and output_name == "success"
                    and target_node is not None
                    and target_node["kind"] == "if"
                    and target_node["config"]["field"] == "status"
                ):
                    for error_output in ("failed", "stalled"):
                        flow_connections.append({
                            "source": names_to_ids[source_name],
                            "target": names_to_ids[target_name],
                            "output": error_output,
                        })

    for node_id in http_node_ids - safe_http_node_ids:
        note_unmapped(id_to_source[node_id])
        drop_node_ids.add(node_id)

    duplicate_sources = set()
    seen_outputs = set()
    for connection in flow_connections:
        key = (connection["source"], connection["output"])
        if key in seen_outputs:
            duplicate_sources.add(connection["source"])
        seen_outputs.add(key)
    if duplicate_sources:
        for node_id in duplicate_sources:
            note_unmapped(id_to_source[node_id])
        drop_node_ids.update(duplicate_sources)
    if drop_node_ids:
        flow_nodes = [node for node in flow_nodes if node["id"] not in drop_node_ids]
        flow_connections = [
            connection for connection in flow_connections
            if connection["source"] not in drop_node_ids
            and connection["target"] not in drop_node_ids
        ]

    workflow_id = workflow.get("id")
    if not isinstance(workflow_id, str) or not workflow_id:
        workflow_id = "imported-flow"
    workflow_name = workflow.get("name")
    if not _string(workflow_name):
        workflow_name = "Imported n8n workflow"
    flow = {
        "id": workflow_id,
        "name": workflow_name,
        "version": FLOW_VERSION,
        "nodes": flow_nodes,
        "connections": flow_connections,
    }
    if not unmapped:
        validate_flow(flow)
    return flow, unmapped
