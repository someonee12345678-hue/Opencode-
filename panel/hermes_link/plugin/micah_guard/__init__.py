"""micah-guard: two guards Hermes runs on every turn.

1. DeepSeek never gets legal work (Micah's rule). When a chat's model is a DeepSeek model:
   - a turn whose message or recent history reads as legal is stopped before any model call;
   - tools can't open the legal archive, the legal engine (uclrcde) or past-chat search;
   - a tool result that reads as legal is withheld before it reaches the model.
2. Working-memory budget. When a chat's history passes the budget even after Hermes's own
   compression, Hermes is told to save its progress to a job card and start fresh.

Self-contained on purpose: it runs inside Hermes's gateway, which doesn't load Micah's
panel code. Errors fail closed for the DeepSeek checks (block) and open for the budget.
"""

import json
import os
import re

LEGAL_RE = re.compile(
    r"\b(uclrcde|legal|lawsuit|litigant|court|judge|statute|plaintiff|defendant|"
    r"affidavit|tribunal|case law|caselaw|custody|parenting order)\b", re.I)
LEGAL_PATHS = re.compile(r"(hermes-archive/legal|hermes-archive-legal-hold|uclrcde)", re.I)
HISTORY_TURNS = 40
BUDGET_TOKENS = int(os.environ.get("MICAH_CONTEXT_BUDGET", "100000"))
CARDS = "~/hermes-jobs/cards"

_models = {}


def _is_deepseek(model):
    return "deepseek" in str(model or "").lower()


def _text(value):
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


def _history_text(history, turns=HISTORY_TURNS):
    parts = []
    for message in (history or [])[-turns:]:
        if isinstance(message, dict):
            parts.append(_text(message.get("content")))
    return "\n".join(parts)


def _tokens(history):
    return sum(len(_text(m.get("content") if isinstance(m, dict) else m)) for m in history or []) // 4


def pre_llm_call(session_id="", user_message="", conversation_history=None, model="", **kwargs):
    _models[session_id or ""] = model or ""
    try:
        if _is_deepseek(model):
            text = _text(user_message) + "\n" + _history_text(conversation_history)
            if LEGAL_RE.search(text) or LEGAL_PATHS.search(text):
                return {"action": "block", "message": (
                    "This chat has legal or legal-engine text, and DeepSeek never gets legal work. "
                    "Switch the model to GLM or Kimi, then send it again.")}
    except Exception:
        return {"action": "block", "message": "The DeepSeek legal check couldn't run, so this turn was stopped. "
                                              "Switch the model to GLM or Kimi."}
    try:
        used = _tokens(conversation_history)
        if used > BUDGET_TOKENS:
            return {"context": (
                "[Working memory is at about %dk tokens, over the %dk budget.] Before anything else: "
                "save this task's progress to its job card in %s (the checklist with done marks, "
                "one line per finished item, and the next step), then tell Micah in one line to "
                "start a new chat with /new. The card carries the work over; nothing else is needed."
                % (used // 1000, BUDGET_TOKENS // 1000, CARDS))}
    except Exception:
        return None
    return None


def pre_tool_call(tool_name="", args=None, task_id="", **kwargs):
    session = kwargs.get("session_id") or task_id or ""
    model = _models.get(session, _models.get("", ""))
    try:
        if not _is_deepseek(model):
            return None
        if tool_name == "session_search":
            return {"action": "block", "message": "Past-chat search is off while DeepSeek is the model "
                                                  "(old chats can hold legal work). Switch to GLM or Kimi to search."}
        if LEGAL_PATHS.search(_text(args)):
            return {"action": "block", "message": "Legal files stay away from DeepSeek. Switch to GLM or Kimi for this."}
    except Exception:
        return {"action": "block", "message": "The DeepSeek legal check couldn't run, so this tool call was stopped."}
    return None


def transform_tool_result(tool_name="", args=None, result=None, **kwargs):
    session = kwargs.get("session_id") or kwargs.get("task_id") or ""
    model = _models.get(session, _models.get("", ""))
    try:
        if _is_deepseek(model) and LEGAL_RE.search(_text(result)):
            return ("[Result withheld: it reads as legal text, and DeepSeek never gets legal work. "
                    "Switch the model to GLM or Kimi to see it.]")
    except Exception:
        return "[Result withheld: the DeepSeek legal check couldn't run.]"
    return None


def register(ctx):
    ctx.register_hook("pre_llm_call", pre_llm_call)
    ctx.register_hook("pre_tool_call", pre_tool_call)
    ctx.register_hook("transform_tool_result", transform_tool_result)
