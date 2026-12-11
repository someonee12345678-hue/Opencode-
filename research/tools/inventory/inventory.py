import base64
import csv
import argparse
import html
import json
import math
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urldefrag, urljoin, urlsplit


PROJECT_WORDS = [
    "legal",
    "law",
    "court",
    "case",
    "citation",
    "statute",
    "regulation",
    "rules",
    "family",
    "canada",
    "retrieval",
    "rag",
    "quote",
    "verification",
    "critic",
    "evaluator",
    "agent",
    "agentic",
    "workflow",
    "orchestrat",
    "router",
    "routing",
    "review",
    "optimizer",
    "skill",
    "github actions",
    "ci",
    "queue",
    "termux",
    "android",
    "phone",
    "llm",
    "fine-tune",
    "training",
    "small model",
    "local",
]


REQUIRED_ROW_FIELDS = [
    "source",
    "name",
    "url",
    "description",
    "stars",
    "last_push_date",
    "archived",
    "spdx_license",
    "topics",
]


def _keyword_pattern(word):
    escaped = re.escape(word)
    if word == "orchestrat":
        return re.compile(r"\borchestrat\w*", re.IGNORECASE)
    return re.compile(rf"\b{escaped}\b", re.IGNORECASE)


def _matched_words(text):
    matches = []
    for word in PROJECT_WORDS:
        if _keyword_pattern(word).search(text):
            matches.append(word)
    return matches


def score_row(row):
    text = " ".join(
        str(row.get(field) or "")
        for field in ("name", "description", "topics")
    )
    matched = _matched_words(text)
    score = 2 * len(matched)

    reasons = []
    if matched:
        reasons.append("+".join(matched))
    else:
        reasons.append("no project words")

    last_push = str(row.get("last_push_date") or "")
    if last_push.startswith("2026-"):
        score += 4
        reasons.append(f"pushed {last_push[:7]}")
    elif last_push:
        reasons.append(f"last push {last_push[:4]}")
    else:
        reasons.append("no last push date")

    stars = int(row.get("stars") or 0)
    if stars > 0:
        star_points = min(5, math.floor(math.log10(stars + 1)))
        score += star_points
        reasons.append(f"{stars} stars")

    if row.get("archived"):
        score -= 5
        reasons.append("archived")

    return score, "; ".join(reasons)


def _clean_link(value):
    value = html.unescape(value.strip())
    return value.rstrip(".,;!:")


def extract_readme_links(markdown):
    pattern = re.compile(
        r"\[[^\]]*\]\(\s*<?(?P<markdown>https?://[^\s)>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)"
        r"|<[^>]+\bhref\s*=\s*[\"'](?P<html>https?://[^\"']+)[\"'][^>]*>"
        r"|^\s*\[[^\]]+\]:\s*<?(?P<reference>https?://[^\s>]+)>?"
        r"|(?<![\w@])(?P<bare>https?://[^\s<>\"'\]\)]+)",
        re.IGNORECASE | re.MULTILINE,
    )
    links = []
    seen = set()
    for match in pattern.finditer(markdown):
        value = next(
            value
            for value in match.groupdict().values()
            if value is not None
        )
        value = _clean_link(value)
        if value and value not in seen:
            seen.add(value)
            links.append(value)
    return links


class _AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.links.append(value)


def extract_page_links(page_html, page_url):
    parser = _AnchorParser()
    parser.feed(page_html)
    page_host = (urlsplit(page_url).hostname or "").lower()
    links = []
    seen = set()
    for href in parser.links:
        value = urldefrag(urljoin(page_url, href.strip()))[0]
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https"):
            continue
        if (parts.hostname or "").lower() == page_host:
            continue
        if value not in seen:
            seen.add(value)
            links.append(value)
    return links


def normalize_repository(repo):
    license_data = repo.get("license") or {}
    topics = repo.get("topics") or []
    pushed_at = str(repo.get("pushed_at") or "")
    return {
        "source": str(repo.get("source") or "github"),
        "name": str(repo.get("full_name") or repo.get("name") or ""),
        "url": str(repo.get("html_url") or repo.get("url") or ""),
        "description": str(repo.get("description") or ""),
        "stars": int(repo.get("stargazers_count") or 0),
        "last_push_date": pushed_at[:10],
        "archived": bool(repo.get("archived")),
        "spdx_license": str(license_data.get("spdx_id") or ""),
        "topics": "; ".join(str(topic) for topic in topics),
    }


SEARCH_CAP = 1000
SEARCH_START = date(2008, 1, 1)
SEARCH_SLEEP_SECONDS = 2.1
PER_PAGE = 100
API_ROOT = "https://api.github.com"


@dataclass
class InventoryResult:
    source: str
    link: str
    rows: list
    reported_total: int
    total_matches: bool


class GitHubClient:
    def __init__(self, token=None, timeout=30):
        self.token = os.environ.get("GITHUB_TOKEN", "") if token is None else token
        self.timeout = timeout

    def _open(self, url, authorize):
        request = urllib.request.Request(url)
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("User-Agent", "directory-inventory")
        if authorize and self.token:
            request.add_header("Authorization", "Bearer " + self.token)
        return urllib.request.urlopen(request, timeout=self.timeout)

    def get_json(self, path, query=None):
        url = API_ROOT + path
        if query:
            url += "?" + urlencode(query)
        with self._open(url, authorize=True) as response:
            return json.loads(response.read().decode("utf-8"))

    def get_text(self, url):
        try:
            with self._open(url, authorize=False) as response:
                return response.read().decode("utf-8", "replace"), response.status
        except urllib.error.HTTPError as exc:
            return "", exc.code
        except urllib.error.URLError:
            return "", 0


def split_date_range(start, end, total, threshold=SEARCH_CAP):
    if total < threshold or start >= end:
        return [(start, end)]
    midpoint = start + timedelta(days=(end - start).days // 2)
    return [(start, midpoint), (midpoint + timedelta(days=1), end)]


def _search_page(name, start, end, page, client):
    return client.get_json("/search/repositories", {
        "q": f"topic:{name} created:{start.isoformat()}..{end.isoformat()}",
        "per_page": PER_PAGE,
        "page": page,
    })


def _with_score(row):
    scored = dict(row)
    score, reason = score_row(scored)
    scored["score"] = score
    scored["reason"] = reason
    return scored


def _repo_from_link(url):
    parts = urlsplit(url)
    if (parts.hostname or "").lower() not in ("github.com", "www.github.com"):
        return None
    segments = [segment for segment in parts.path.split("/") if segment]
    if len(segments) < 2:
        return None
    return "/".join(segments[:2])


def _generic_row(source, url):
    parts = urlsplit(url)
    name = parts.hostname or url
    path = parts.path.strip("/")
    if path:
        name = name + "/" + path
    return _with_score({
        "source": source,
        "name": name,
        "url": url,
        "description": "",
        "stars": 0,
        "last_push_date": "",
        "archived": False,
        "spdx_license": "",
        "topics": "",
    })


def _collect_topic_range(name, start, end, client, sleep, rows, seen=None):
    if seen is None:
        seen = set()
    response = _search_page(name, start, end, 1, client)
    total = int(response.get("total_count") or 0)
    if total > PER_PAGE and start < end:
        subtotal = 0
        for sub_start, sub_end in split_date_range(
            start, end, total, threshold=PER_PAGE + 1
        ):
            sleep(SEARCH_SLEEP_SECONDS)
            subtotal += _collect_topic_range(
                name, sub_start, sub_end, client, sleep, rows, seen
            )
        return subtotal
    items = list(response.get("items") or [])
    page = 1
    while len(items) < total:
        sleep(SEARCH_SLEEP_SECONDS)
        page += 1
        page_items = list(
            _search_page(name, start, end, page, client).get("items") or []
        )
        if not page_items:
            break
        items.extend(page_items)
    for item in items:
        row = normalize_repository(item)
        key = row["url"] or row["name"]
        if key in seen:
            continue
        seen.add(key)
        row["source"] = f"topic:{name}"
        rows.append(_with_score(row))
    return total


def collect_topic(name, client, sleep=time.sleep):
    rows = []
    reported = _collect_topic_range(
        name, SEARCH_START, date.today(), client, sleep, rows
    )
    return InventoryResult(
        source=f"topic:{name}",
        link=f"https://github.com/topics/{name}",
        rows=rows,
        reported_total=reported,
        total_matches=len(rows) == reported,
    )


def collect_org(name, client, sleep=time.sleep):
    rows = []
    page = 1
    while True:
        page_items = client.get_json(f"/orgs/{name}/repos", {
            "per_page": PER_PAGE,
            "page": page,
            "type": "public",
        })
        if not page_items:
            break
        for item in page_items:
            row = normalize_repository(item)
            row["source"] = f"org:{name}"
            rows.append(_with_score(row))
        page += 1
    return InventoryResult(
        source=f"org:{name}",
        link=f"https://github.com/{name}",
        rows=rows,
        reported_total=len(rows),
        total_matches=True,
    )


def collect_awesome(repo, client, sleep=time.sleep):
    source = f"awesome:{repo}"
    readme = client.get_json(f"/repos/{repo}/readme")
    markdown = base64.b64decode(readme.get("content") or "").decode(
        "utf-8", "replace"
    )
    links = extract_readme_links(markdown)
    rows = []
    for url in links:
        slug = _repo_from_link(url)
        data = None
        if slug:
            try:
                data = client.get_json(f"/repos/{slug}")
            except Exception:
                data = None
        if data:
            row = normalize_repository(data)
            row["source"] = source
            rows.append(_with_score(row))
        else:
            rows.append(_generic_row(source, url))
    return InventoryResult(
        source=source,
        link=f"https://github.com/{repo}",
        rows=rows,
        reported_total=len(links),
        total_matches=len(rows) == len(links),
    )


def collect_page(url, client, sleep=time.sleep):
    source = f"page:{url}"
    text, status = client.get_text(url)
    if status != 200:
        row = _generic_row(source, url)
        row["name"] = url
        row["score"] = 0
        row["reason"] = f"could not open: HTTP {status}"
        return InventoryResult(
            source=source, link=url, rows=[row],
            reported_total=1, total_matches=True,
        )
    links = extract_page_links(text, url)
    rows = [_generic_row(source, link) for link in links]
    return InventoryResult(
        source=source,
        link=url,
        rows=rows,
        reported_total=len(links),
        total_matches=len(rows) == len(links),
    )


CSV_FIELDS = [
    "source",
    "name",
    "url",
    "description",
    "stars",
    "last_push_date",
    "archived",
    "spdx_license",
    "topics",
    "score",
    "reason",
]


DIRECTORIES = [
    {"type": "topic", "value": "evaluator-optimiser"},
    {"type": "topic", "value": "agentic-patterns"},
    {"type": "topic", "value": "neuro-symbolic"},
    {"type": "topic", "value": "neurosymbolic"},
    {"type": "topic", "value": "prolog"},
    {"type": "topic", "value": "bm25-search"},
    {"type": "topic", "value": "data-cleaning-automation"},
    {"type": "topic", "value": "automatic-data-entry"},
    {"type": "org", "value": "neo4j"},
    {"type": "org", "value": "stardog-union"},
    {"type": "awesome", "value": "yenanjing/awesome-model-routing"},
    {
        "type": "page",
        "value": "https://openrouter.ai/collections/free-models",
        "slug": "page-openrouter-free-models",
    },
    {
        "type": "page",
        "value": "https://www.rezolve.ai/blog/jev-alternatives",
        "slug": "page-rezolve-jev-alternatives",
    },
    {
        "type": "page",
        "value": "https://pinggy.io/blog/best_open_source_jev_alternatives_self_hosted_decision_models/",
        "slug": "page-pinggy-jev-alternatives",
    },
    {"type": "topic", "value": "prompt-generator"},
    {"type": "topic", "value": "legal-research"},
    {"type": "topic", "value": "legal-document-review"},
    {"type": "topic", "value": "citation-verification"},
    {"type": "topic", "value": "legal-citation"},
    {"type": "topic", "value": "jev-alternative"},
    {"type": "topic", "value": "deterministic-ai"},
    {"type": "topic", "value": "deterministic-verification"},
    {"type": "topic", "value": "attention-curve"},
    {"type": "topic", "value": "governed-memory"},
    {"type": "topic", "value": "memory-poisoning"},
    {"type": "topic", "value": "claude-code-memory"},
    {"type": "topic", "value": "context-memory-benchmark"},
    {"type": "topic", "value": "coding-rules"},
]


def slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def directory_label(entry):
    return f"{entry['type']}:{entry['value']}"


def directory_slug(entry):
    if entry.get("slug"):
        return entry["slug"]
    return slugify(f"{entry['type']}-{entry['value']}")


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CSV_FIELDS, lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in CSV_FIELDS})


def _top_rows(rows, limit=10):
    return sorted(
        rows,
        key=lambda row: (
            -int(row.get("score") or 0),
            str(row.get("source") or ""),
            str(row.get("name") or ""),
        ),
    )[:limit]


def write_summary(path, results, cutoff):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Directory inventory summary",
        "",
        f"Cut-off: a row is relevant when its score is at least {cutoff}.",
        "Scores are deterministic keyword, activity, star and archived rules.",
        "",
        "| Directory | Link | Entries found | Reported total | "
        f"Score >= {cutoff} | Count check | Top 10 |",
        "|---|---|---|---|---|---|---|",
    ]
    for result in results:
        above = [
            row for row in result.rows
            if int(row.get("score") or 0) >= cutoff
        ]
        top = "<br>".join(
            f"{row.get('name', '')} ({row.get('score', 0)})"
            for row in _top_rows(result.rows)
        ) or "-"
        count_check = "ok" if result.total_matches else "MISMATCH"
        lines.append(
            "| {source} | {link} | {found} | {reported} | {above} | "
            "{check} | {top} |".format(
                source=result.source,
                link=result.link,
                found=len(result.rows),
                reported=result.reported_total,
                above=len(above),
                check=count_check,
                top=top,
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def collect_entry(entry, client, sleep=time.sleep):
    source_type = entry["type"]
    value = entry["value"]
    if source_type == "topic":
        return collect_topic(value, client, sleep=sleep)
    if source_type == "org":
        return collect_org(value, client, sleep=sleep)
    if source_type == "awesome":
        return collect_awesome(value, client, sleep=sleep)
    if source_type == "page":
        return collect_page(value, client, sleep=sleep)
    raise ValueError(f"unknown source type: {source_type}")


def main(argv=None, client_factory=GitHubClient):
    parser = argparse.ArgumentParser(
        description="Inventory and score every entry in a directory link."
    )
    parser.add_argument(
        "--output-dir", default="research/tools/inventory",
        help="directory for one CSV per source and SUMMARY.md",
    )
    parser.add_argument(
        "--cutoff", type=int, default=8,
        help="score at or above which a row counts as relevant",
    )
    parser.add_argument(
        "--only", nargs="+", default=None,
        help="limit the run to these directory labels (for example topic:legal)",
    )
    args = parser.parse_args(argv)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    client = client_factory()
    selected = [
        entry for entry in DIRECTORIES
        if not args.only or directory_label(entry) in args.only
    ]
    results = []
    for entry in selected:
        result = collect_entry(entry, client)
        results.append(result)
        write_csv(output_dir / f"{directory_slug(entry)}.csv", result.rows)
    write_summary(output_dir / "SUMMARY.md", results, args.cutoff)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
