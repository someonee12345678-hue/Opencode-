"""Fail closed on incomplete GitHub coding requests."""

import hashlib
import re


_FIELD = re.compile(
    r"(?im)^\s*(?:[-*]\s*)?(?:#{1,6}\s*)?"
    r"(target|files|acceptance(?:\s+tests?)?)\s*:\s*(\S.*)$"
)


def missing_fields(job, text):
    fields = {name.lower().split()[0]: value.strip()
              for name, value in _FIELD.findall(text or "")}
    target = job.get("code_target") or fields.get("target")
    files = job.get("files") or fields.get("files")
    acceptance = job.get("acceptance_test") or fields.get("acceptance")
    missing = []
    if (not isinstance(target, str) or not target.strip()
            or fields.get("target") and fields["target"] != target):
        missing.append("target repository")
    if not (isinstance(files, str) and files.strip()
            or isinstance(files, list) and files
            and all(isinstance(item, str) and item.strip() for item in files)):
        missing.append("files to change")
    if not isinstance(acceptance, str) or not acceptance.strip():
        missing.append("acceptance test")
    return missing


def clarify(lane, job):
    """Reconcile a clarification comment and only trust later owner replies."""
    number = job.get("number")
    if not isinstance(number, int) or isinstance(number, bool) or number <= 0:
        return "missing issue"
    marker = "<!-- factory-questions:%s -->" % hashlib.sha256(
        str(job["id"]).encode("utf-8")
    ).hexdigest()
    entries = lane._ledger.entries(str(job["id"]))
    posted = [entry.get("detail") for entry in entries
              if entry.get("state") == "clarification-posted"]
    attempted = any(entry.get("state") == "clarification-attempted" for entry in entries)
    if not attempted and not missing_fields(job, job.get("text")):
        return None
    comments = lane._json([
        "api", "--paginate", "--slurp",
        "repos/%s/issues/%s/comments?per_page=100" % (lane._repo, number),
    ])
    if not isinstance(comments, list) or not all(isinstance(page, list) for page in comments):
        return "clarification comments unavailable"
    comments = [item for page in comments for item in page if isinstance(item, dict)]
    questions = [item for item in comments
                 if marker in str(item.get("body") or "")
                 and isinstance(item.get("id"), int)]
    if len(questions) > 1:
        return "ambiguous clarification"
    if attempted and not posted and questions:
        question = questions[0]
        lane._ledger.record(str(job["id"]), "clarification-posted", str(question["id"]))
        posted = [str(question["id"])]
    elif posted:
        questions = [item for item in questions if str(item["id"]) in posted]
        if len(questions) > 1:
            return "ambiguous clarification"
    if posted and not questions:
        return "clarification comment unavailable"
    if questions:
        question_id = questions[0]["id"]
        replies = [item for item in comments
                   if isinstance(item.get("id"), int) and item["id"] > question_id
                   and item.get("author_association") == "OWNER"
                   and isinstance(item.get("body"), str)]
        text = "\n".join([str(job.get("text") or "")] +
                         [item["body"] for item in sorted(replies, key=lambda x: x["id"])])
    else:
        text = str(job.get("text") or "")
    missing = missing_fields(job, text)
    if not missing:
        return None
    if not questions:
        body = marker + "\nPlease clarify:\n" + "\n".join(
            "- What is the %s?" % item for item in missing
        ) + "\n\nPlease reply using Target:, Files:, and Acceptance test: fields."
        if not attempted:
            lane._ledger.record(str(job["id"]), "clarification-attempted", "")
        result = lane.create_comment(lane._repo, number, body)
        if not result or not str(result.get("id", "")).isdigit():
            return "clarification comment unconfirmed"
        lane._ledger.record(str(job["id"]), "clarification-posted", str(result["id"]))
    return "awaiting owner clarification"
