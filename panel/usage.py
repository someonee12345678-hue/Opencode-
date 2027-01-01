"""Live usage readings from GitHub; unavailable or incomplete data stays unknown."""

import json
import math
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from panel.register import _validated_measurement


MUSE_CAP = 200_000_000
_NUMBER = r"(\d[\d,]*(?:\.\d+)?)\s*(million|thousand|[mk])?"
_TOKENS = re.compile(r"(?im)^\s*(?:[-*]\s*)?(?:\*\*)?tokens\s+used(?:\*\*)?\s*:\s*"
                     + _NUMBER + r"(?=\s|[.!]|$)")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LaneMeasurementUsage:
    """Expose recent router/factory measurements without presenting them as quota."""

    def __init__(self, score_store, *, ledger_path=None):
        self.score_store = score_store
        self.ledger_path = ledger_path

    def _ledger_available(self):
        if self.ledger_path is None:
            return "unknown"
        try:
            with open(self.ledger_path, encoding="utf-8"):
                return True
        except (OSError, UnicodeError):
            return "unknown"

    def readings(self):
        ledger_available = self._ledger_available()
        if self.score_store is not None and self.ledger_path is not None:
            try:
                ledger_available = self.score_store.ingest_ledger(self.ledger_path)["available"]
            except Exception:
                ledger_available = "unknown"
        try:
            measurements = self.score_store.summaries() if self.score_store is not None else "unknown"
        except Exception:
            measurements = "unknown"
        try:
            merge_readiness = (
                self.score_store.merge_readiness()
                if self.score_store is not None else "unknown"
            )
        except Exception:
            merge_readiness = "unknown"
        try:
            calibration = (
                self.score_store.calibration_summaries()
                if self.score_store is not None else "unknown"
            )
        except Exception:
            calibration = "unknown"
        try:
            honesty = (
                self.score_store.honesty_summaries()
                if self.score_store is not None else "unknown"
            )
        except Exception:
            honesty = "unknown"
        return {
            "measurements": measurements,
            "ledger_available": ledger_available,
            "merge_readiness": merge_readiness,
            "calibration": calibration,
            "honesty": honesty,
        }

    def morning_report(self, since, now=None):
        if self.ledger_path is None:
            return {"available": "unknown", "measurements": None}
        if not isinstance(since, datetime) or since.tzinfo is None:
            raise ValueError("since must be a timezone-aware datetime")
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("now must be a timezone-aware datetime")
        since = since.astimezone(timezone.utc)
        now = now.astimezone(timezone.utc)
        if since > now:
            return {"available": True, "measurements": []}

        records = {}
        try:
            with open(self.ledger_path, encoding="utf-8") as source:
                for line in source:
                    try:
                        item = json.loads(line)
                        if (not isinstance(item, dict)
                                or item.get("event") != "lane_measurement"
                                or item.get("privacy") not in {"public", "micah"}):
                            continue
                        stamp = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))
                        if stamp.tzinfo is None:
                            continue
                        stamp = stamp.astimezone(timezone.utc)
                        if not since <= stamp <= now:
                            continue
                        lane, kind, outcome = item.get("lane"), item.get("kind"), item.get("error")
                        if (not isinstance(lane, str) or not lane
                                or not isinstance(kind, str) or not kind
                                or outcome not in {"passed", "failed", "unknown"}):
                            continue
                        values = _validated_measurement(item.get("measurement"))
                        key = (item.get("reference"), lane, kind)
                        records[key] = {
                            "time": stamp.isoformat(),
                            "lane": lane,
                            "kind": kind,
                            "outcome": outcome,
                            "duration_seconds": values[0] if values[0] is not None else "unknown",
                            "reported_tokens": values[1] if values[1] is not None else "unknown",
                            "reported_requests": values[2] if values[2] is not None else "unknown",
                            "retries": values[3] if values[3] is not None else "unknown",
                        }
                    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                        continue
        except (OSError, UnicodeError):
            return {"available": "unknown", "measurements": None}
        return {
            "available": True,
            "measurements": sorted(
                records.values(), key=lambda item: (item["time"], item["lane"], item["kind"]),
            )[-1000:],
        }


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


def structured_allowance(lane, ledger, *, now=None):
    """Conservative quota view from explicit limits plus measured local usage.

    Historical throughput observations and context/concurrency constraints
    are not balances. A ledger is not a provider meter; incomplete counts do
    not become zero. For unknown calendar boundaries use a full rolling
    window (never a guessed reset timestamp).
    """
    from datetime import timedelta
    from panel.register import validate_limits_v2
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("clock must include timezone")
    now = now.astimezone(timezone.utc)
    entries = validate_limits_v2(lane.get("limits_v2", []))
    caps = [e for e in entries if e.get("role", "limit") == "limit"
            and e.get("value") is not None and e["kind"] in {"tokens", "requests", "messages"}
            and e.get("window") is not None]
    if not caps:
        return None
    records = ledger.allowance_records(lane["name"], now)
    if records is None:
        return None
    duration = {"minute": timedelta(minutes=1), "hour": timedelta(hours=1),
                "3h": timedelta(hours=3), "day": timedelta(days=1),
                "week": timedelta(days=7)}
    usage = []
    for cap in caps:
        window = duration[cap["window"]]
        rule = cap.get("reset_rule", "unknown")
        if cap.get("resets_at"):
            end = datetime.fromisoformat(cap["resets_at"].replace("Z", "+00:00"))
            if now >= end or now < end - window:
                return None  # a stale reset is not new allowance
            start = end - window
        elif rule == "utc_day" and cap["window"] == "day":
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif rule in {"rolling", "unknown"}:
            start = now - window
        else:
            return None
        field = {"requests": "reported_requests", "tokens": "reported_tokens"}.get(cap["kind"])
        if field is None:
            return None  # request and message counts are not interchangeable
        blocked = any(stamp >= start and item["event"] == "limit_observed"
                      and item.get("error") in (429, "Free usage limit reached")
                      for stamp, item in records)
        amounts = []
        for stamp, item in records:
            if stamp < start or item["event"] != "lane_measurement":
                continue
            count = item.get("measurement", {}).get(field)
            if type(count) is not int or count < 0:
                if blocked:
                    amounts = None
                    break
                return None
            amounts.append(count)
        # A measured lane may have no events in this window, but no evidence
        # ever having been measured is not evidence of a zero balance.
        if not any(item["event"] == "lane_measurement" for _, item in records):
            return None
        usage.append({"kind": cap["kind"], "limit": cap["value"],
                      "used": sum(amounts) if amounts is not None else None, "blocked": blocked,
                      "window": cap["window"]})
    return {"structured_usage": usage, "projected_tokens": None, "reserve_tokens": None}


def owner_configured_lanes(lanes, register_path):
    from panel.register import load_register
    if register_path is None or not register_path.exists():
        return lanes
    if register_path.is_symlink():
        raise ValueError("register cannot be a symlink")
    saved_codex = next(lane for lane in load_register(register_path) if lane["name"] == "codex")
    limits = [entry for entry in saved_codex["limits_v2"] if entry["source"] == "owner"]
    return [
        {**lane, "limits_v2": [
            entry for entry in lane.get("limits_v2", []) if entry["source"] != "owner"
        ] + limits} if lane["name"] == "codex" else lane
        for lane in lanes
    ]


def write_owner_limit(register_path, lane_name, *, kind, value, window, reset_rule,
                      approved_by):
    """Persist an explicit owner edit for a local Usage screen, atomically.

    This is a storage helper, not an authentication endpoint. The calling
    screen must authenticate the owner first and pass the verified identity.
    """
    import fcntl
    import tempfile
    from pathlib import Path
    from panel.register import load_register, with_owner_limit
    if approved_by != "micah":
        raise PermissionError("owner approval required")
    path = Path(register_path)
    if path.is_symlink():
        raise ValueError("register cannot be a symlink")
    with path.with_suffix(path.suffix + ".lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        source = path if path.exists() else Path(__file__).with_name("register.json")
        load_register(source)
        data = json.loads(source.read_text(encoding="utf-8"))
        matches = [i for i, lane in enumerate(data["lanes"]) if lane["name"] == lane_name]
        if len(matches) != 1:
            raise ValueError("unknown lane")
        index = matches[0]
        data["lanes"][index] = with_owner_limit(data["lanes"][index], kind=kind,
            value=value, window=window, reset_rule=reset_rule)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             delete=False) as output:
                temporary = Path(output.name)
                json.dump(data, output, ensure_ascii=False, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            load_register(temporary)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return data["lanes"][index]["limits_v2"]
