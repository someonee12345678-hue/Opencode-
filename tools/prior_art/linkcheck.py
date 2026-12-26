"""Check one shared link before it goes on the map (B30 part `linkcheck`).

Copy of the *ideas* behind vet-this and freeCodeCamp's GitHub search
guide, not of either tool. For one GitHub repository link this answers
three questions:

1. Does it do what the post claims? — keyword overlap between the
   claim and the repo's own description + README (the same plain
   scoring `check.py` uses for prior art; no AI).
2. Is it safe? — licence, last push, stars, whether it is archived,
   and a list of the outside hosts its code contacts, read from the
   README and a bounded sample of its source files.
3. Does it fit one of our projects? — plain rules over those facts:
   a permissive licence, signs of life, and no surprise hosts.

Reads only public pages and the free official GitHub API, with no
keys (GH_TOKEN is honoured when present, exactly as in check.py, and
is never printed). Sampling is bounded and stated in the report: at
most MAX_SAMPLE_FILES source files, each truncated, from the repo's
own file tree.

Also ships the saved GitHub search queries for the "Has this been
made before?" screen (stars, last-push, path and filename filters),
in saved_queries.json beside this file.
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as prior_art  # noqa: E402

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
MAX_SAMPLE_FILES = 25
MAX_FILE_BYTES = 200_000
STALE_DAYS = 730
PERMISSIVE_LICENCES = {
    "MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC",
    "PSF-2.0", "Python-2.0", "MPL-2.0", "Unlicense", "0BSD",
}
COPYLEFT_LICENCES = {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0"}
CODE_SUFFIXES = {
    ".py", ".js", ".ts", ".sh", ".go", ".rb", ".java", ".json", ".yml",
    ".yaml", ".toml", ".cfg", ".ini", ".md",
}
URL_RE = re.compile(r"https?://([A-Za-z0-9._~-]+)")
GITHUB_URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+)", re.I)


def parse_github_url(url):
    """Return (owner, repo) for a GitHub repo URL, else None."""
    if not isinstance(url, str):
        return None
    match = GITHUB_URL_RE.search(url.strip())
    if not match:
        return None
    owner, repo = match.group(1), match.group(2)
    if repo.endswith(".git"):
        repo = repo[:-4]
    return owner, repo


def _headers(extra=None):
    headers = prior_art.request_headers("github")
    if extra:
        headers.update(extra)
    return headers


def fetch_text(url, headers, opener=None, timeout=30):
    request = urllib.request.Request(url, headers=headers or {})
    open_url = opener or urllib.request.urlopen
    with open_url(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def repo_facts(owner, repo, opener=None):
    """The safety facts GitHub's free API states about one repo."""
    payload = prior_art.fetch_json(
        f"{API}/repos/{owner}/{repo}", _headers(), opener=opener)
    licence_info = payload.get("license") or {}
    return {
        "full_name": payload.get("full_name"),
        "description": payload.get("description") or "",
        "licence": licence_info.get("spdx_id"),
        "licence_name": licence_info.get("name"),
        "stars": payload.get("stargazers_count"),
        "last_push": payload.get("pushed_at"),
        "archived": bool(payload.get("archived")),
        "default_branch": payload.get("default_branch") or "main",
        "url": payload.get("html_url"),
    }


def readme_text(owner, repo, opener=None):
    try:
        return fetch_text(
            f"{API}/repos/{owner}/{repo}/readme",
            _headers({"Accept": "application/vnd.github.raw"}),
            opener=opener,
        )
    except Exception:
        return ""


def sample_source_hosts(owner, repo, branch, opener=None):
    """Hosts found in the README + a bounded sample of source files.

    Returns (hosts, files_sampled). The tree listing comes from the
    free API; file bodies come from raw.githubusercontent.com. The
    sample is capped and the cap is reported, never hidden.
    """
    hosts = set()
    sampled = 0
    readme = readme_text(owner, repo, opener=opener)
    hosts.update(URL_RE.findall(readme))
    try:
        tree = prior_art.fetch_json(
            f"{API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1",
            _headers(), opener=opener)
    except Exception:
        return sorted(hosts), sampled
    candidates = [
        item["path"] for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and Path(item["path"]).suffix.lower() in CODE_SUFFIXES
    ]
    for path in candidates[:MAX_SAMPLE_FILES]:
        try:
            text = fetch_text(
                f"{RAW}/{owner}/{repo}/{branch}/{urllib.parse.quote(path)}",
                _headers(), opener=opener)
        except Exception:
            continue
        sampled += 1
        hosts.update(URL_RE.findall(text[:MAX_FILE_BYTES]))
    hosts.discard("github.com")
    hosts.discard("www.github.com")
    return sorted(hosts), sampled


def claim_check(claim, facts, readme):
    """Does it do what the post claims? Plain keyword overlap, 0-100."""
    if not claim:
        return {"score": None,
                "verdict": "no claim supplied — not checked"}
    score = prior_art.match_score(claim, facts["full_name"] or "",
                                  facts["description"])
    if readme:
        score = max(score, prior_art.match_score(
            claim, facts["full_name"] or "", readme[:5000]))
    if score >= 60:
        verdict = "the repo's own words support the claim"
    elif score >= 30:
        verdict = "partly supported — read the repo before trusting the post"
    else:
        verdict = "the repo's own words do not support the claim"
    return {"score": score, "verdict": verdict}


def fit_check(facts, hosts, now=None):
    """Plain rules: does it fit one of our projects? Reasons, not vibes."""
    now = time.time() if now is None else now
    reasons = []
    flags = []
    licence_id = facts.get("licence")
    if licence_id in PERMISSIVE_LICENCES:
        reasons.append(f"licence {licence_id} is permissive — code may be copied in")
    elif licence_id in COPYLEFT_LICENCES:
        flags.append(f"licence {licence_id} is copyleft — copying code in "
                     "would bind the project; link or reimplement instead")
    elif licence_id:
        flags.append(f"licence {licence_id} is not on the known-permissive list")
    else:
        flags.append("no licence stated — treat as all-rights-reserved "
                     "until the owner says otherwise")
    if facts.get("archived"):
        flags.append("repository is archived — no upstream fixes coming")
    pushed = facts.get("last_push")
    if pushed:
        try:
            stamp = time.mktime(time.strptime(pushed, "%Y-%m-%dT%H:%M:%SZ"))
            if now - stamp > STALE_DAYS * 86400:
                flags.append(f"last push {pushed[:10]} is over two years old")
            else:
                reasons.append(f"last push {pushed[:10]} — signs of life")
        except (ValueError, OverflowError):
            pass
    if hosts:
        reasons.append("outside hosts are listed in this report — "
                       "check them before running anything")
    if flags:
        verdict = "FIT WITH FLAGS"
    elif reasons:
        verdict = "FIT"
    else:
        verdict = "NOT ENOUGH DATA"
    return {"verdict": verdict, "reasons": reasons, "flags": flags}


def check_link(url, claim="", opener=None, now=None):
    """The three answers for one shared link, as one report dict."""
    parsed = parse_github_url(url)
    if parsed is None:
        return {"url": url, "error": "not a GitHub repository link — "
                "this check covers GitHub repos only"}
    owner, repo = parsed
    facts = repo_facts(owner, repo, opener=opener)
    readme = readme_text(owner, repo, opener=opener)
    hosts, sampled = sample_source_hosts(
        owner, repo, facts["default_branch"], opener=opener)
    return {
        "url": facts["url"] or url,
        "repo": facts["full_name"],
        "does_it_do_what_claimed": claim_check(claim, facts, readme),
        "safety": {
            "licence": facts["licence"],
            "licence_name": facts["licence_name"],
            "last_push": facts["last_push"],
            "stars": facts["stars"],
            "archived": facts["archived"],
            "outside_hosts": hosts,
            "files_sampled_for_hosts": sampled,
            "sample_cap": MAX_SAMPLE_FILES,
        },
        "fit": fit_check(facts, hosts, now=now),
    }


def saved_search_queries():
    """The saved queries for the 'Has this been made before?' screen."""
    path = Path(__file__).resolve().parent / "saved_queries.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _render_text(report):
    if "error" in report:
        return "Link check: " + report["error"]
    claim = report["does_it_do_what_claimed"]
    safety = report["safety"]
    fit = report["fit"]
    lines = [
        f"Link check: {report['repo']} ({report['url']})",
        "",
        "Does it do what the post claims?",
        f"  score: {claim['score']} — {claim['verdict']}",
        "",
        "Is it safe?",
        f"  licence: {safety['licence_name'] or 'none stated'}"
        f" ({safety['licence'] or 'no SPDX id'})",
        f"  last push: {safety['last_push']}   stars: {safety['stars']}"
        f"   archived: {safety['archived']}",
        f"  outside hosts (README + {safety['files_sampled_for_hosts']} "
        f"sampled files, cap {safety['sample_cap']}): "
        + (", ".join(safety["outside_hosts"]) or "none found"),
        "",
        "Does it fit one of our projects?",
        f"  verdict: {fit['verdict']}",
    ]
    lines += [f"  + {reason}" for reason in fit["reasons"]]
    lines += [f"  ! {flag}" for flag in fit["flags"]]
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--queries" in argv:
        for entry in saved_search_queries():
            print(f"{entry['name']}: {entry['query']}")
            print(f"  {entry['why']}")
        return 0
    if not argv:
        print("usage: linkcheck.py <github-repo-url> [--claim \"...\"] [--json]")
        return 2
    url = argv[0]
    claim = ""
    if "--claim" in argv:
        claim = argv[argv.index("--claim") + 1]
    report = check_link(url, claim=claim)
    if "--json" in argv:
        print(json.dumps(report, indent=1))
    else:
        print(_render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
