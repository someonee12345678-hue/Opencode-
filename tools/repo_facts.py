"""Repo facts robot: dates, licence and README signals for every tool in the tool tests.

Muse's tool tests (#490-#493) stopped part way because github.com rate-limited its
browser (HTTP 429), and DeepSeek is out of the rotation. These facts need no model:
this script reads them straight from GitHub inside an Actions run, so nobody taps
anything and no AI judges a date or a licence.

Per repo it makes ONE api.github.com call (archived, fork, last push, licence, stars,
language, topics) and reads three plain pages that don't count against the API limit:
commits.atom (last commit), releases.atom (latest release) and the raw README
(Windows / Ollama / OpenAI-compatible / MCP / Docker mentions). About 900 API calls
for the 868 tools, under the run token's 1,000 an hour; if GitHub says the limit is
reached, it waits for the reset instead of failing.

Usage: python3 tools/repo_facts.py --issues 490,491 --out research/facts/REPO_FACTS.csv
The issue bodies are read through the API; links are the source list, nothing else
in an issue is followed. Public facts only; the token is never printed.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

OWNER_REPO = "someonee12345678-hue/Opencode-"
_REPO_LINK = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
_NOT_REPOS = {"someonee12345678-hue"}  # our own repos are not tools under test
_ATOM_UPDATED = re.compile(r"<entry>.*?<updated>([^<]+)</updated>", re.S)
_ATOM_TITLE = re.compile(r"<entry>.*?<title>([^<]*)</title>", re.S)
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD", "Unlicense",
              "MPL-2.0", "Zlib", "BSL-1.0", "CC0-1.0", "Artistic-2.0", "PostgreSQL"}
COPYLEFT = {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0", "GPL-2.0-only",
            "GPL-3.0-only", "AGPL-3.0-only", "LGPL-3.0-only", "EUPL-1.2"}
SIGNALS = {
    "windows": re.compile(r"\bwindows\b|\bwin(?:32|64)\b|powershell|\.exe\b|winget|scoop install", re.I),
    "ollama": re.compile(r"\bollama\b", re.I),
    "openai_compatible": re.compile(r"openai[- ]compatible|OPENAI_BASE_URL|base_url|/v1/chat/completions|litellm", re.I),
    "mcp": re.compile(r"\bMCP\b|model context protocol", re.I),
    "docker": re.compile(r"\bdocker\b", re.I),
    "tests_or_benchmarks": re.compile(r"\bbenchmark|\bpytest\b|\btest suite\b|\bcoverage\b|\beval(?:uation)?s?\b", re.I),
}
FIELDS = ["area_issue", "repo", "found", "archived", "fork", "last_commit", "last_push",
          "latest_release", "release_date", "maintained", "licence", "licence_kind", "stars",
          "open_issues", "language", "topics", *SIGNALS.keys(), "read_at"]


def repos_in(text: str) -> list[str]:
    seen, out = set(), []
    for owner, repo in _REPO_LINK.findall(text or ""):
        repo = repo.removesuffix(".git").rstrip(".")
        key = f"{owner}/{repo}"
        if owner in _NOT_REPOS or key.lower() in seen:
            continue
        seen.add(key.lower())
        out.append(key)
    return out


def maintained(last: str, archived: bool, now: datetime) -> str:
    if archived:
        return "archived"
    if not last:
        return "unknown"
    try:
        when = datetime.fromisoformat(last.replace("Z", "+00:00"))
    except ValueError:
        return "unknown"
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    days = (now - when).days
    return "active" if days <= 183 else "slowing" if days <= 548 else "dormant"


def licence_kind(spdx: str) -> str:
    if not spdx or spdx in ("none", "NOASSERTION"):
        return "none or unclear"
    if spdx in PERMISSIVE:
        return "permissive"
    if spdx in COPYLEFT or spdx.startswith(("GPL", "AGPL", "LGPL")):
        return "copyleft"
    return "other"


class GitHub:
    def __init__(self, token: str | None, opener=urllib.request.urlopen, sleep=time.sleep):
        self.token, self.opener, self.sleep = token, opener, sleep
        self.api_calls = 0

    def _get(self, url: str, api: bool, limit: int = 400_000) -> tuple[int, str]:
        headers = {"User-Agent": "opencode-repo-facts"}
        if api:
            headers["Accept"] = "application/vnd.github+json"
            if self.token:
                headers["Authorization"] = "Bearer " + self.token
        for _attempt in range(3):
            try:
                if api:
                    self.api_calls += 1
                req = urllib.request.Request(url, headers=headers)
                with self.opener(req, timeout=30) as answer:
                    return answer.status, answer.read(limit).decode("utf-8", errors="replace")
            except urllib.error.HTTPError as err:
                reset = err.headers.get("x-ratelimit-reset") if err.headers else None
                left = err.headers.get("x-ratelimit-remaining") if err.headers else None
                if err.code in (403, 429) and (left == "0" or err.code == 429):
                    wait = max(5, int(reset) - int(time.time()) + 2) if reset and reset.isdigit() else 60
                    print(f"GitHub limit reached; waiting {min(wait, 3700)} s", file=sys.stderr)
                    self.sleep(min(wait, 3700))
                    continue
                return err.code, ""
            except (urllib.error.URLError, OSError, ValueError):
                self.sleep(5)
        return 0, ""

    def api(self, path: str):
        code, body = self._get("https://api.github.com/" + path, api=True)
        if code != 200:
            return None
        try:
            return json.loads(body)
        except ValueError:
            return None

    def page(self, url: str, limit: int = 400_000) -> str:
        code, body = self._get(url, api=False, limit=limit)
        return body if code == 200 else ""


def facts_for(gh: GitHub, repo: str, area: str, now: datetime) -> dict:
    row = {f: "" for f in FIELDS}
    row.update(area_issue=area, repo=repo, read_at=now.strftime("%Y-%m-%d"))
    info = gh.api(f"repos/{repo}")
    if not isinstance(info, dict) or "full_name" not in info:
        row.update(found="no (deleted, renamed or private)", maintained="missing")
        return row
    full = info["full_name"]
    commits = gh.page(f"https://github.com/{full}/commits.atom", 60_000)
    m = _ATOM_UPDATED.search(commits)
    last_commit = m.group(1)[:10] if m else ""
    releases = gh.page(f"https://github.com/{full}/releases.atom", 60_000)
    rt, ru = _ATOM_TITLE.search(releases), _ATOM_UPDATED.search(releases)
    readme = ""
    for name in ("README.md", "readme.md", "README.rst", "README"):
        readme = gh.page(f"https://raw.githubusercontent.com/{full}/HEAD/{name}")
        if readme:
            break
    spdx = (info.get("license") or {}).get("spdx_id") or "none"
    row.update(
        repo=full, found="yes", archived="yes" if info.get("archived") else "no",
        fork="yes" if info.get("fork") else "no", last_commit=last_commit,
        last_push=(info.get("pushed_at") or "")[:10],
        latest_release=(rt.group(1).strip() if rt else "none"),
        release_date=(ru.group(1)[:10] if ru else ""),
        maintained=maintained(last_commit or info.get("pushed_at") or "", bool(info.get("archived")), now),
        licence=spdx, licence_kind=licence_kind(spdx), stars=info.get("stargazers_count", ""),
        open_issues=info.get("open_issues_count", ""), language=info.get("language") or "",
        topics=" ".join(info.get("topics") or []),
    )
    for name, pattern in SIGNALS.items():
        row[name] = "no README" if not readme else ("yes" if pattern.search(readme) else "not mentioned")
    return row


def summary(rows: list[dict], areas: dict[str, str]) -> str:
    lines = ["# Repo facts for the tool tests", "",
             f"Read from GitHub on {rows[0]['read_at'] if rows else ''} by tools/repo_facts.py "
             "(no model). Full table: REPO_FACTS_2026-12.csv.", "",
             "| Area | Tools | Active | Slowing | Dormant | Archived or missing | Permissive | Copyleft | No licence | Windows named | Ollama named | OpenAI-compatible named |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for issue, title in areas.items():
        part = [r for r in rows if r["area_issue"] == issue]
        def count(field, *values):
            return sum(1 for r in part if r[field] in values)
        lines.append(
            f"| #{issue} {title} | {len(part)} | {count('maintained', 'active')} | {count('maintained', 'slowing')} "
            f"| {count('maintained', 'dormant')} | {count('maintained', 'archived', 'missing')} "
            f"| {count('licence_kind', 'permissive')} | {count('licence_kind', 'copyleft')} "
            f"| {count('licence_kind', 'none or unclear')} | {count('windows', 'yes')} "
            f"| {count('ollama', 'yes')} | {count('openai_compatible', 'yes')} |")
    lines += ["", "README columns only say whether the README mentions it; a mention is a lead, "
              "not a test. Dates come from the repo's commit and release feeds."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--issues", default="490,491,492,493,494,495,496")
    ap.add_argument("--out", default="research/facts/REPO_FACTS_2026-12.csv")
    args = ap.parse_args(argv)
    gh = GitHub(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    now = datetime.now(timezone.utc)
    rows, areas = [], {}
    for issue in [i.strip() for i in args.issues.split(",") if i.strip()]:
        data = gh.api(f"repos/{OWNER_REPO}/issues/{issue}") or {}
        areas[issue] = (data.get("title") or "")[:60]
        for repo in repos_in(data.get("body") or ""):
            rows.append(facts_for(gh, repo, issue, now))
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with open(os.path.splitext(args.out)[0] + ".md", "w") as fh:
        fh.write(summary(rows, areas))
    print(json.dumps({"repos": len(rows), "api_calls": gh.api_calls,
                      "found": sum(1 for r in rows if r["found"] == "yes")}))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
