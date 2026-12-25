"""Backup layer of micah-guard, run by Hermes as a shell hook (a separate process per event).

It runs the same DeepSeek legal checks as the micah-guard plugin, from the plugin's own file,
so the two can't drift apart. It exists because the plugin can be left switched off on Termux
(turning a plugin on rebuilds Hermes's packages, and that rebuild can fail on the phone).

Only the legal checks run here; the plugin alone gives the working-memory nudge, so nothing is
said twice. Hermes passes the event as JSON on stdin; this prints a JSON answer.
"""

import importlib.util
import json
import os
import sys
import time

HERMES_HOME = os.environ.get("HERMES_HOME") or os.path.expanduser("~/.hermes")
PLUGIN = os.path.join(HERMES_HOME, "plugins", "micah-guard", "__init__.py")
STATE = os.path.join(HERMES_HOME, "agent-hooks", ".micah-guard-models.json")
KEEP_SECONDS = 2 * 24 * 3600
NO_CHECK = ("The DeepSeek legal check couldn't run, so this was stopped. "
            "Switch the model to GLM or Kimi.")


def answer(value):
    print(json.dumps(value or {}))
    sys.exit(0)


def load_guard():
    spec = importlib.util.spec_from_file_location("micah_guard_copy", PLUGIN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_models():
    try:
        with open(STATE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def remember_model(session, model):
    now = time.time()
    data = {k: v for k, v in read_models().items()
            if isinstance(v, dict) and now - float(v.get("at", 0)) < KEEP_SECONDS}
    entry = {"model": model or "", "at": now}
    data[session or ""] = entry
    if not str(session).startswith("micah-guard-test"):
        data[""] = entry
    tmp = STATE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.chmod(tmp, 0o600)
        os.replace(tmp, STATE)
    except OSError:
        pass


def model_for(session):
    data = read_models()
    entry = data.get(session or "") or data.get("") or {}
    return str(entry.get("model", "")) if isinstance(entry, dict) else ""


def main(argv):
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    event = payload.get("hook_event_name") or (argv[1] if len(argv) > 1 else "")
    extra = payload.get("extra") if isinstance(payload.get("extra"), dict) else {}
    session = str(payload.get("session_id") or "")

    if event == "pre_llm_call":
        model = str(extra.get("model") or "")
        remember_model(session, model)
        if "deepseek" not in model.lower():
            answer(None)
        try:
            guard = load_guard()
            result = guard.pre_llm_call(session_id=session, user_message=extra.get("user_message", ""),
                                        conversation_history=extra.get("conversation_history"), model=model)
        except Exception:
            answer({"action": "block", "message": NO_CHECK})
        answer(result if isinstance(result, dict) and result.get("action") == "block" else None)

    if event == "pre_tool_call":
        model = model_for(session)
        if "deepseek" not in model.lower():
            answer(None)
        try:
            guard = load_guard()
            guard._models[session] = model
            result = guard.pre_tool_call(tool_name=payload.get("tool_name") or "",
                                         args=payload.get("tool_input"), session_id=session)
        except Exception:
            answer({"action": "block", "message": NO_CHECK})
        answer(result if isinstance(result, dict) and result.get("action") == "block" else None)

    answer(None)


if __name__ == "__main__":
    main(sys.argv)
