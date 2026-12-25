#!/usr/bin/env python3
"""Bundle B18, part download: all of 2026 with the keywords_v2 search list.

Standard library only, no AI. Reuses `fetch` and `parse_feed` from
research/arxiv/recon.py. Searches arXiv titles and abstracts for every
phrase in research/keywords/keywords_v2.json that is NOT in weak_words,
about 12 phrases per query, in recon.py's categories plus cs.CR and cs.DC.

Month by month, 1 January to 24 December 2026, no per-topic cap: page
until each month is done; if one query passes the paging limit, split
that month by week. At most one arXiv request every 3 seconds, back off
on errors (recon.fetch already retries), save after each chunk and each
month so a stop loses nothing.

Output: research/arxiv/2026/index_v2.csv (same columns as index.csv),
holding only ids that are not already in index.csv. index.csv is never
touched. Progress and counts live in research/arxiv/2026/_progress_v2.json.
"""

import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import recon  # noqa: E402  (fetch, parse_feed, CATS, HEADER, API, REQUEST_GAP)

ROOT = os.path.dirname(os.path.dirname(HERE))
KEYWORDS = os.path.join(ROOT, "research", "keywords", "keywords_v2.json")
OUT_DIR = os.path.join(HERE, "2026")
INDEX_CSV = os.path.join(OUT_DIR, "index.csv")
INDEX_V2 = os.path.join(OUT_DIR, "index_v2.csv")
PROGRESS = os.path.join(OUT_DIR, "_progress_v2.json")

CATS = recon.CATS + ["cs.CR", "cs.DC"]
CAT_QUERY = "(" + " OR ".join("cat:" + c for c in CATS) + ")"
PAGE = 100
PAGING_LIMIT = 3000        # past this, split the month by week
CHUNK = 12                 # phrases per query
FIRST = dt.date(2026, 1, 1)
LAST = dt.date(2026, 12, 24)


def log(msg):
    print(msg, flush=True)


def months():
    out = []
    y, m = FIRST.year, FIRST.month
    while (y, m) <= (LAST.year, LAST.month):
        start = dt.date(y, m, 1)
        nxt = dt.date(y + (m == 12), (m % 12) + 1, 1)
        end = min(nxt - dt.timedelta(days=1), LAST)
        out.append((start, end))
        y, m = nxt.year, nxt.month
    return out


def weeks(start, end):
    out = []
    cur = start
    while cur <= end:
        wend = min(cur + dt.timedelta(days=6), end)
        out.append((cur, wend))
        cur = wend + dt.timedelta(days=1)
    return out


def date_range(start, end):
    return "submittedDate:[%s TO %s]" % (
        start.strftime("%Y%m%d") + "0000", end.strftime("%Y%m%d") + "2359")


def phrase_query(phrases, start, end):
    parts = []
    for p in phrases:
        p = p.replace('"', "").strip()
        if p:
            parts.append('(ti:"%s" OR abs:"%s")' % (p, p))
    body = "(" + " OR ".join(parts) + ")"
    return "%s AND %s AND %s" % (CAT_QUERY, body, date_range(start, end))


def load_keywords():
    with open(KEYWORDS, encoding="utf-8") as f:
        k = json.load(f)
    weak = set(k["weak_words"])
    plan = {}   # question -> list of phrase chunks (non-weak phrases only)
    for q in sorted(k["questions"]):
        phrases = [p for p in k["questions"][q]["phrases"] if p not in weak]
        plan[q] = [phrases[i:i + CHUNK] for i in range(0, len(phrases), CHUNK)]
    return k, plan


def load_existing_ids():
    ids = set()
    with open(INDEX_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ids.add(row["arxiv_id"])
    return ids


def load_v2():
    papers = {}
    if os.path.exists(INDEX_V2):
        with open(INDEX_V2, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row["topics"] = set()
                papers[row["arxiv_id"]] = row
    return papers


def write_v2(papers):
    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = INDEX_V2 + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(recon.HEADER)
        for p in sorted(papers.values(),
                        key=lambda r: (r["date"], r["arxiv_id"]), reverse=True):
            w.writerow([p["arxiv_id"], p["date"], p["title"], p["first_author"],
                        p["categories"], "", p["link"], p["github_links"],
                        p["abstract"]])
    os.replace(tmp, INDEX_V2)


def append_v2(new_papers):
    """Append freshly found papers to index_v2.csv at once, so a killed
    run loses nothing even mid-month. write_v2 still re-sorts the whole
    file at each month end."""
    if not new_papers:
        return
    os.makedirs(OUT_DIR, exist_ok=True)
    need_header = not os.path.exists(INDEX_V2) or os.path.getsize(INDEX_V2) == 0
    with open(INDEX_V2, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if need_header:
            w.writerow(recon.HEADER)
        for p in new_papers:
            w.writerow([p["arxiv_id"], p["date"], p["title"], p["first_author"],
                        p["categories"], "", p["link"], p["github_links"],
                        p["abstract"]])


def load_progress():
    if os.path.exists(PROGRESS):
        try:
            with open(PROGRESS, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"done": [], "errors": {}}


def save_progress(state):
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


class Fetcher:
    """Enforces the 3-second gap between arXiv requests."""

    def __init__(self):
        self.last = 0.0
        self.requests = 0

    def get(self, query, start):
        url = recon.API + "?" + urllib.parse.urlencode({
            "search_query": query, "start": start, "max_results": PAGE,
            "sortBy": "submittedDate", "sortOrder": "descending",
        })
        wait = recon.REQUEST_GAP - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        raw = recon.fetch(url)
        self.last = time.time()
        self.requests += 1
        return recon.parse_feed(raw)


def run_window(fetcher, phrases, start, end, papers, existing, depth=0,
               added=None):
    """Page one phrase chunk over one date window. Returns (found, total)."""
    query = phrase_query(phrases, start, end)
    found, total, offset = 0, 0, 0
    while True:
        entries, total = fetcher.get(query, offset)
        if offset == 0 and total > PAGING_LIMIT and depth == 0:
            log("  total %d over paging limit, splitting %s..%s by week"
                % (total, start, end))
            for ws, we in weeks(start, end):
                f2, _ = run_window(fetcher, phrases, ws, we, papers,
                                   existing, depth=1, added=added)
                found += f2
            return found, total
        if not entries:
            break
        for e in entries:
            d = e["date"]
            if not d:
                continue
            day = dt.date.fromisoformat(d)
            if day < FIRST or day > LAST or day < start or day > end:
                continue
            aid = e["arxiv_id"]
            if aid in existing or aid in papers:
                continue
            papers[aid] = e
            if added is not None:
                added.append(e)
            found += 1
        offset += len(entries)
        if offset >= total:
            break
    return found, total


def question_counts(papers, k):
    """Plain-code count of new papers matching each question's searched
    (non-weak) phrases, title or abstract, word-boundary match."""
    weak = set(k["weak_words"])
    counts = {}
    pats = {}
    for q in sorted(k["questions"]):
        pats[q] = []
        for p in k["questions"][q]["phrases"]:
            if p in weak:
                continue
            tail = "" if p.endswith("-") else r"(?![a-z0-9])"
            pats[q].append(re.compile(r"(?<![a-z0-9])" + re.escape(p.lower()) + tail))
        counts[q] = 0
    for paper in papers.values():
        text = (paper["title"] + " . " + paper["abstract"]).lower()
        for q, rxs in pats.items():
            if any(rx.search(text) for rx in rxs):
                counts[q] += 1
    return counts


def main():
    k, plan = load_keywords()
    n_chunks = sum(len(v) for v in plan.values())
    log("Plan: %d questions, %d phrase chunks of <=%d, %d months"
        % (len(plan), n_chunks, CHUNK, len(months())))
    existing = load_existing_ids()
    log("index.csv already holds %d ids (skipped)" % len(existing))
    papers = load_v2()
    state = load_progress()
    done = set(state["done"])
    fetcher = Fetcher()

    for start, end in months():
        mkey = start.strftime("%Y-%m")
        new_this_month = 0
        for q in sorted(plan):
            for ci, chunk in enumerate(plan[q]):
                key = "%s:%s:%d" % (mkey, q, ci)
                if key in done:
                    continue
                try:
                    added = []
                    found, total = run_window(fetcher, chunk, start, end,
                                              papers, existing, added=added)
                    append_v2(added)
                    new_this_month += found
                    done.add(key)
                    log("%s %s chunk %d: +%d new (api total %d), "
                        "requests %d, saved total %d"
                        % (mkey, q, ci, found, total, fetcher.requests,
                           len(papers)))
                except Exception as exc:
                    log("%s %s chunk %d FAILED: %s" % (mkey, q, ci, exc))
                    state["errors"][key] = str(exc)
                state["done"] = sorted(done)
                save_progress(state)
        write_v2(papers)
        save_progress(state)
        log("Month %s saved: %d new this month, %d unique new papers so far"
            % (mkey, new_this_month, len(papers)))

    write_v2(papers)
    per_month = {}
    for p in papers.values():
        per_month[p["date"][:7]] = per_month.get(p["date"][:7], 0) + 1
    per_q = question_counts(papers, k)
    state["summary"] = {
        "unique_new_papers": len(papers),
        "requests": fetcher.requests,
        "per_month": per_month,
        "per_question": per_q,
        "errors": state["errors"],
    }
    save_progress(state)
    log("DONE. %d unique new papers, %d requests."
        % (len(papers), fetcher.requests))
    log("Per month: %s" % json.dumps(per_month, sort_keys=True))
    log("Per question: %s" % json.dumps(per_q, sort_keys=True))
    if state["errors"]:
        log("Errors: %s" % json.dumps(state["errors"]))


if __name__ == "__main__":
    main()
