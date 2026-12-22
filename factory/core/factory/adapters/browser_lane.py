"""Owner-voice DeepSeek handoff through the configured phone bridge."""

import re


_LEGAL_TEXT = re.compile(
    r"\b(?:legal|law(?:yer)?|attorney|court|contract|agreement|lawsuit|"
    r"litigation|subpoena|statute|regulation|plaintiff|defendant|"
    r"case[\W_]*law|case[-_\s]+file|counsel|litigant|courtroom|judgment|"
    r"appeal|compliance|liability|lease|deed|constitution|criminal|civil|"
    r"nda|non[-_\s]*disclosure|divorce|custody|eviction|immigration|"
    r"asylum|citizenship|patent|trademark|copyright|sue|sued|suing|"
    r"affidavit|indictment|legislation|ordinance|jurisdiction|tort|"
    r"arbitration|tribunal|jurisprudence|paralegal|prosecut\w*|litigat\w*|"
    r"self[\W_]*represented|civil[\W_]+rights|criminal[\W_]+charges|"
    r"bankruptcy|restraining[\W_]+order|probate|child[\W_]+support|"
    r"alimony|power[\W_]+of[\W_]+attorney|personal[\W_]+injury|"
    r"guardianship|deportation|foreclosure)\b",
    re.IGNORECASE,
)


class BrowserFallbackLane:
    def __init__(self, bridge, enabled=True):
        self.bridge = bridge
        self.enabled = enabled is True

    @staticmethod
    def refuses_legal(job):
        for key in ("kind", "engine", "model", "provider", "target", "route"):
            value = job.get(key)
            if isinstance(value, str) and "legal" in value.lower():
                return True
        resources = job.get("required_resources", [])
        if isinstance(resources, list) and any(
                isinstance(item, str) and "legal" in item.lower()
                for item in resources):
            return True
        return bool(_LEGAL_TEXT.search(BrowserFallbackLane._strings(job)))

    @staticmethod
    def _strings(value):
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            return " ".join(BrowserFallbackLane._strings(item)
                            for item in value.values())
        if isinstance(value, (list, tuple)):
            return " ".join(BrowserFallbackLane._strings(item) for item in value)
        return ""

    @staticmethod
    def _line(value):
        return isinstance(value, str) and bool(value.strip()) and not any(
            char in value for char in "\r\n"
        )

    def _envelope(self, job):
        job_id = job.get("id")
        text = job.get("text", "")
        if not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", job_id):
            raise ValueError("unsafe job id")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("prompt required")
        if len(text) > 36000:
            raise ValueError("over prompt char cap")
        kind = job.get("kind", "text")
        if kind not in ("code", "text"):
            raise ValueError("unknown job kind")
        title = "[Builder-Code]" if kind == "code" else "[Builder-Text]"
        lines = [
            "UNIVERSAL-BUILDER-JOB/1",
            "TASK: " + job_id,
            "PROVIDER: deepseek",
        ]
        if kind == "code":
            target, files = job.get("code_target"), job.get("files")
            if (not self._line(target) or not isinstance(files, list) or not files
                    or any(not self._line(path) or "," in path for path in files)):
                raise ValueError("code target and files required")
            lines.extend(["TARGET: " + target, "FILES: " + ", ".join(files)])
        return title, "\n".join(lines) + "\n\nPROMPT:\n" + text

    def submit(self, job):
        ticket = {"id": job.get("id", ""), "queued": False}
        if not self.enabled:
            return dict(ticket, reason="browser lane disabled")
        if self.refuses_legal(job):
            return dict(ticket, reason="legal content refused")
        if job.get("privacy") != "public":
            return dict(ticket, reason="browser handoff requires public content")
        try:
            title, body = self._envelope(job)
            repo = self.bridge._repo
            client = self.bridge._github()
            if (not isinstance(repo, str)
                    or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)):
                return dict(ticket, reason="bridge repository not configured")
            if client.is_private(repo) is not True:
                return dict(ticket, reason="bridge repository is not verified private")
            matches = [
                issue for issue in client.list_issues(repo)
                if isinstance(issue, dict)
                and isinstance(issue.get("body"), str)
                and issue["body"].split("\n", 2)[:2]
                == ["UNIVERSAL-BUILDER-JOB/1", "TASK: " + job["id"]]
            ]
            if matches:
                if (len(matches) != 1 or matches[0].get("title") != title
                        or matches[0].get("body") != body
                        or type(matches[0].get("number")) is not int
                        or matches[0]["number"] < 1):
                    return dict(ticket, reason="issue reconciliation conflict")
                number = matches[0]["number"]
            else:
                issue = client.create_issue(repo, title, body)
                number = issue.get("number") if isinstance(issue, dict) else None
                if type(number) is not int or number < 1:
                    return dict(ticket, reason="issue creation requires reconciliation")
            return dict(ticket, queued=True, issue_number=number, paste_only=True)
        except Exception:
            return dict(ticket, reason="bridge unavailable or reconciliation required")

    def poll_result(self, job, issue_number):
        if self.refuses_legal(job):
            return {"status": "refused"}
        return self.bridge.poll_result(job, issue_number)

    @staticmethod
    def complete(job_id, *, confirmed=False):
        return confirmed is True
