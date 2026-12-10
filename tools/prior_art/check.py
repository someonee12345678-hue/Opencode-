"""Check free public APIs for work that resembles an idea."""

import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
TAG_RE = re.compile(r"<[^>]+>")
STOP_WORDS = {
    "a",
    "about",
    "after",
    "all",
    "also",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "been",
    "before",
    "being",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "just",
    "make",
    "me",
    "my",
    "of",
    "on",
    "or",
    "our",
    "out",
    "should",
    "so",
    "some",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "to",
    "up",
    "use",
    "was",
    "we",
    "were",
    "what",
    "when",
    "which",
    "who",
    "why",
    "will",
    "with",
    "would",
    "you",
    "your",
}


def tokenize(text):
    return {
        word
        for word in WORD_RE.findall((text or "").casefold())
        if word not in STOP_WORDS
    }


def match_score(idea, name, description):
    idea_words = tokenize(idea)
    if not idea_words:
        return 0
    result_words = tokenize("%s %s" % (name or "", description or ""))
    matched = len(idea_words & result_words)
    return round(100 * matched / len(idea_words))


def clean_description(value, limit=300):
    text = html.unescape(str(value or ""))
    text = TAG_RE.sub(" ", text)
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _metric(result, field, value):
    if value is not None:
        result[field] = value


def parse_github(payload):
    results = []
    for item in (payload or {}).get("items", []):
        if not isinstance(item, dict):
            continue
        name = item.get("full_name") or ""
        result = {
            "source": "github",
            "name": name,
            "url": item.get("html_url")
            or ("https://github.com/%s" % name if name else ""),
            "description": clean_description(item.get("description")),
            "last_updated": item.get("updated_at") or "",
        }
        _metric(result, "stars", item.get("stargazers_count"))
        results.append(result)
    return results


def parse_npm(payload):
    results = []
    for entry in (payload or {}).get("objects", []):
        package = entry.get("package") if isinstance(entry, dict) else None
        if not isinstance(package, dict):
            continue
        name = package.get("name") or ""
        links = package.get("links") or {}
        npm_url = links.get("npm") if isinstance(links, dict) else None
        results.append(
            {
                "source": "npm",
                "name": name,
                "url": npm_url
                or ("https://www.npmjs.com/package/%s" % name if name else ""),
                "description": clean_description(package.get("description")),
                "last_updated": package.get("date") or "",
            }
        )
    return results


def parse_huggingface_models(payload):
    results = []
    for item in payload or []:
        if not isinstance(item, dict):
            continue
        name = item.get("modelId") or item.get("id") or ""
        result = {
            "source": "huggingface-models",
            "name": name,
            "url": "https://huggingface.co/%s" % name if name else "",
            "description": clean_description(
                item.get("description") or item.get("pipeline_tag")
            ),
            "last_updated": item.get("lastModified") or "",
        }
        _metric(result, "likes", item.get("likes"))
        results.append(result)
    return results


def parse_huggingface_spaces(payload):
    results = []
    for item in payload or []:
        if not isinstance(item, dict):
            continue
        name = item.get("id") or ""
        result = {
            "source": "huggingface-spaces",
            "name": name,
            "url": "https://huggingface.co/spaces/%s" % name if name else "",
            "description": clean_description(item.get("description")),
            "last_updated": item.get("lastModified") or "",
        }
        _metric(result, "likes", item.get("likes"))
        results.append(result)
    return results


def parse_hackernews(payload):
    results = []
    for hit in (payload or {}).get("hits", []):
        if not isinstance(hit, dict):
            continue
        result = {
            "source": "hackernews",
            "name": hit.get("title") or hit.get("story_title") or "",
            "url": hit.get("story_url") or hit.get("url") or "",
            "description": clean_description(hit.get("story_text")),
            "last_updated": hit.get("created_at") or "",
        }
        _metric(result, "points", hit.get("points"))
        results.append(result)
    return results


SOURCES = (
    "github",
    "npm",
    "huggingface-models",
    "huggingface-spaces",
    "hackernews",
)

PARSERS = {
    "github": parse_github,
    "npm": parse_npm,
    "huggingface-models": parse_huggingface_models,
    "huggingface-spaces": parse_huggingface_spaces,
    "hackernews": parse_hackernews,
}

CACHE_MAX_AGE = 24 * 60 * 60
DEFAULT_TIMEOUT = 10


class SourceError(Exception):
    """A source could not be reached after a retry."""


def source_url(source, idea):
    query = urllib.parse.quote_plus(idea or "")
    if source == "github":
        return "https://api.github.com/search/repositories?q=%s" % query
    if source == "npm":
        return "https://registry.npmjs.org/-/v1/search?text=%s" % query
    if source == "huggingface-models":
        return "https://huggingface.co/api/models?search=%s" % query
    if source == "huggingface-spaces":
        return "https://huggingface.co/api/spaces?search=%s" % query
    if source == "hackernews":
        return "https://hn.algolia.com/api/v1/search?query=%s" % query
    raise ValueError("unknown source: %s" % source)


def request_headers(source):
    headers = {"Accept": "application/json", "User-Agent": "prior-art-checker"}
    if source == "github":
        token = os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = "Bearer %s" % token
    return headers


def fetch_json(url, headers, opener=None, timeout=DEFAULT_TIMEOUT):
    request = urllib.request.Request(url, headers=headers or {})
    open_url = opener or urllib.request.urlopen
    with open_url(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _cache_path(source, idea, cache_dir):
    digest = hashlib.sha256(("%s\n%s" % (source, idea or "")).encode("utf-8")).hexdigest()
    return Path(cache_dir) / ("%s-%s.json" % (source, digest))


def _read_cache(path, now):
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
        cached_at = entry["cached_at"]
        results = entry["results"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    age = now - cached_at
    if 0 <= age < CACHE_MAX_AGE:
        return results
    return None


def _write_cache(path, results, now):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"cached_at": now, "results": results})
    handle = tempfile.NamedTemporaryFile(
        "w", dir=str(path.parent), delete=False, encoding="utf-8"
    )
    try:
        handle.write(payload)
        handle.close()
        os.replace(handle.name, str(path))
    except OSError:
        try:
            os.unlink(handle.name)
        except OSError:
            pass


def fetch_source(source, idea, opener=None, cache_dir=None, now=None):
    clock = now or time.time
    current = clock()
    if cache_dir is None:
        cache_dir = Path.home() / ".cache" / "prior_art"
    path = _cache_path(source, idea, cache_dir)
    cached = _read_cache(path, current)
    if cached is not None:
        return cached

    url = source_url(source, idea)
    headers = request_headers(source)
    last_error = None
    for _ in range(2):
        try:
            payload = fetch_json(url, headers, opener=opener)
        except Exception as error:  # noqa: BLE001 - any failure is a source failure
            last_error = error
            continue
        results = PARSERS[source](payload)
        _write_cache(path, results, current)
        return results
    raise SourceError(str(last_error) if last_error else "request failed")


def verdict_for(results):
    scores = [result.get("score", 0) for result in results]
    top = max(scores) if scores else 0
    if top >= 80:
        return "this already exists"
    if top >= 50:
        return "similar things exist"
    return "looks new"


def search(idea, limit=10, opener=None, cache_dir=None, now=None):
    combined = []
    failed_sources = []
    failures = {}
    for source in SOURCES:
        try:
            results = fetch_source(
                source,
                idea,
                opener=opener,
                cache_dir=cache_dir,
                now=now,
            )
        except SourceError as error:
            failed_sources.append(source)
            failures[source] = str(error)
            continue
        for item in results:
            result = dict(item)
            result["score"] = match_score(
                idea, result.get("name", ""), result.get("description", "")
            )
            combined.append(result)
    combined.sort(key=lambda item: (-item["score"], item["source"], item["name"]))
    top = combined[:limit]
    return {
        "idea": idea,
        "results": top,
        "failed_sources": failed_sources,
        "failures": failures,
        "verdict": verdict_for(top),
    }


def _format_result(result):
    metric = result.get("stars", result.get("likes", result.get("points")))
    metric_text = "" if metric is None else " [%s]" % metric
    return "%3d%%  %-8s  %s%s\n       %s\n       %s" % (
        result["score"],
        result["source"],
        result["name"] or "(untitled)",
        metric_text,
        result.get("url", ""),
        result.get("description", ""),
    )


def _render_text(report):
    lines = ["Prior art for: %s" % report["idea"], ""]
    if report["results"]:
        lines.extend(_format_result(result) for result in report["results"])
    else:
        lines.append("No matching results.")
    if report["failed_sources"]:
        lines.append("")
        lines.append("Failed sources: %s" % ", ".join(report["failed_sources"]))
        for source in report["failed_sources"]:
            reason = report["failures"].get(source, "")
            if reason:
                lines.append("  %s: %s" % (source, reason))
    lines.append("")
    lines.append("Verdict: %s" % report["verdict"])
    return "\n".join(lines)


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        prog="check.py",
        description="Check free public APIs for prior art before building an idea.",
    )
    parser.add_argument("idea", nargs="+", help="the idea to check")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument(
        "--limit", type=int, default=10, help="maximum results to show (default 10)"
    )
    args = parser.parse_args(argv)

    if args.limit < 1:
        parser.print_usage(sys.stderr)
        print("check.py: error: --limit must be at least 1", file=sys.stderr)
        return 2

    idea = " ".join(args.idea)
    report = search(idea, limit=args.limit)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(_render_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
