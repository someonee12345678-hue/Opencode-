"""Live usage readings from GitHub; unavailable or incomplete data stays unknown."""

import json
import math
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


MUSE_CAP = 200_000_000
_NUMBER = r"(\d[\d,]*(?:\.\d+)?)\s*(million|thousand|[mk])?"
_TOKENS = re.compile(r"(?im)^\s*(?:[-*]\s*)?(?:\*\*)?tokens\s+used(?:\*\*)?\s*:\s*"
                     + _NUMBER + r"(?=\s|[.!]|$)")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHubUsage:
    def __init__(self, *, token=None, repository=None, username=None, clock=None, fetch=None,
                 premium_limit=None):
        self.token = token if token is not None else os.environ.get("PANEL_GITHUB_TOKEN")
        self.repository = repository or os.environ.get("PANEL_GITHUB_REPOSITORY", "someonee12345678-hue/Opencode-")
        self.username = username or os.environ.get("PANEL_GITHUB_USER")
        self.premium_limit = premium_limit if premium_limit is not None else os.environ.get("PANEL_COPILOT_MONTHLY_LIMIT")
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.fetch = fetch or self._fetch

    def _fetch(self, path, params=None):
        if not self.token:
            raise ValueError("GitHub credentials unavailable")
        url = "https://api.github.com" + path
        if params:
            url += "?" + urlencode(params)
        request = Request(url, headers={"Accept": "application/vnd.github+json",
                                       "Authorization": "Bearer " + self.token,
                                       "X-GitHub-Api-Version": "2022-11-28"})
        with build_opener(_NoRedirect()).open(request, timeout=10) as response:
            return json.load(response)

    def _pages(self, path, params):
        for page in range(1, 101):
            batch = self.fetch(path, {**params, "per_page": 100, "page": page})
            if not isinstance(batch, list):
                raise ValueError("invalid GitHub page")
            yield from batch
            if len(batch) < 100:
                return
        raise ValueError("incomplete GitHub pages")

    def copilot(self):
        result = {"lane": "copilot-agent", "allowance": "unknown", "used": "unknown",
                  "left": "unknown", "sessions_used": "unknown", "sessions_left": "unknown",
                  "premium_requests_used": "unknown", "premium_requests_left": "unknown",
                  "warning": "unknown"}
        try:
            username = self.username or self.fetch("/user")["login"]
            if not isinstance(username, str) or not re.fullmatch(r"[A-Za-z0-9-]+", username):
                return result
            now = self.clock().astimezone(timezone.utc)
            data = self.fetch(f"/users/{quote(username, safe='')}/settings/billing/premium_request/usage",
                              {"year": now.year, "month": now.month})
            items = data["usageItems"]
            if not isinstance(items, list):
                return result
            quantities = []
            for item in items:
                if item.get("product") == "Copilot" and (
                    item.get("sku") != "Copilot Premium Request" or item.get("unitType") != "requests"
                ):
                    return result
                if item.get("product") == "Copilot" and item.get("sku") == "Copilot Premium Request" and item.get("unitType") == "requests":
                    quantity = item["grossQuantity"]
                    if isinstance(quantity, bool) or not isinstance(quantity, (int, float)) or not math.isfinite(quantity) or quantity < 0:
                        return result
                    quantities.append(quantity)
            result["premium_requests_used"] = result["used"] = sum(quantities)
            if self.premium_limit is not None and re.fullmatch(r"[1-9][0-9]*", str(self.premium_limit)):
                limit = int(self.premium_limit)
                used = result["used"]
                result.update(allowance=f"{limit} premium requests per month (configured)",
                              left=max(0, limit - used), premium_requests_left=max(0, limit - used),
                              warning="exhausted" if used >= limit
                              else "80 percent" if used >= limit * 0.8 else "none")
        except Exception:
            pass
        return result

    def muse(self):
        result = {"lane": "muse", "allowance": "about 200000000 research tokens",
                  "used": "unknown", "left": "unknown", "tokens_today": "unknown",
                  "tokens_month": "unknown", "warning": "unknown"}
        try:
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository):
                return result
            now = self.clock().astimezone(timezone.utc)
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            base = "/repos/" + self.repository + "/issues"
            issues = {}
            for label in ("for-muse", "muse-taken"):
                for issue in self._pages(base, {"state": "all", "labels": label}):
                    if "pull_request" not in issue:
                        issues[issue["number"]] = issue
            today = month = total = 0
            for number in issues:
                comments = self._pages(f"{base}/{int(number)}/comments", {})
                for comment in comments:
                    if comment["user"]["login"].lower().endswith("[bot]"):
                        continue
                    match = _TOKENS.search(comment["body"] or "")
                    if not match:
                        if re.search(r"(?im)^\s*(?:[-*]\s*)?(?:\*\*)?tokens\s+used", comment["body"] or ""):
                            raise ValueError("unreadable token count")
                        continue
                    stamp = datetime.fromisoformat(comment["created_at"].replace("Z", "+00:00"))
                    if stamp.tzinfo is None:
                        raise ValueError("missing timezone")
                    stamp = stamp.astimezone(timezone.utc)
                    number_text, unit = match.groups()
                    amount = float(number_text.replace(",", ""))
                    amount *= {"m": 1_000_000, "million": 1_000_000,
                               "k": 1_000, "thousand": 1_000}.get((unit or "").lower(), 1)
                    if not math.isfinite(amount) or amount < 0 or not amount.is_integer():
                        raise ValueError("invalid token count")
                    if stamp <= now:
                        total += int(amount)
                        if start <= stamp:
                            month += int(amount)
                        if stamp.date() == now.date():
                            today += int(amount)
                    break
            result.update(used=total, left=max(0, MUSE_CAP - total), tokens_today=today,
                          tokens_month=month, warning="exhausted" if total >= MUSE_CAP
                          else "80 percent" if total >= MUSE_CAP * 0.8 else "none")
        except Exception:
            pass
        return result
