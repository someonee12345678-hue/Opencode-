#!/usr/bin/env python3
"""arXiv 2026 recon, phase 1.

Standard library only. Queries the official arXiv API, keeps every paper
submitted in 2026, scores it with keywords only, and writes:

    research/arxiv/2026/index.csv
    research/arxiv/2026/shortlist.md
    research/arxiv/2026/RECON.md

Files are written after every topic so a timed-out run keeps its progress.
"""

import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

API = "https://export.arxiv.org/api/query"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "2026")
INDEX_CSV = os.path.join(OUT, "index.csv")
SHORTLIST = os.path.join(OUT, "shortlist.md")
RECON = os.path.join(OUT, "RECON.md")
PROGRESS = os.path.join(OUT, "_progress.json")

MAX_PER_TOPIC = 150          # hard cap requested for this fast run
PAGE = 50                    # arXiv API page size
REQUEST_GAP = 3.0            # arXiv API terms: at most one request every 3 s
TODAY = dt.date.today()
START = "202601010000"
END = TODAY.strftime("%Y%m%d") + "2359"

CATS = ["cs.CL", "cs.AI", "cs.LG", "cs.IR", "cs.SE", "cs.MA", "cs.CY",
        "cs.PL", "cs.HC"]
CAT_QUERY = "(" + " OR ".join("cat:" + c for c in CATS) + ")"

TOPICS = {
    1: {
        "name": "Recency bias and lost context",
        "phrases": [
            '"lost in the middle"', '"context rot"', '"positional bias"',
            '"attention sink"', '"lost in conversation"', '"instruction drift"',
            '"prompt order"', '"long-context"', '"context compression"',
            '"context engineering"', '"recency bias"', '"primacy bias"',
            '"multi-turn degradation"',
        ],
        "project": "UCLRCDE retrieval/Prepare packets and APCCS prompt handling",
    },
    2: {
        "name": "RAG accuracy",
        "phrases": [
            '"retrieval-augmented generation"', '"hybrid retrieval"', "BM25",
            '"reranking"', '"chunking"', '"faithfulness"', '"attribution"',
            '"hallucination detection"', '"RAG evaluation"', '"RAG"',
            '"citation accuracy"',
        ],
        "project": "UCLRCDE retrieval accuracy and citation badges",
    },
    3: {
        "name": "Legal AI",
        "phrases": [
            '"legal question answering"', '"statute retrieval"',
            '"legal hallucination"', '"case-law citation"',
            '"legal reasoning benchmark"', '"access to justice"',
            '"self-represented litigant"', '"family law"', '"legal AI"',
            '"legal reasoning"', '"legal citation"',
        ],
        "project": "UCLRCDE BC family-law research engine",
    },
    4: {
        "name": "Agents and coding agents",
        "phrases": [
            '"coding agent"', '"coding agents"', '"multi-agent orchestration"',
            '"agent reliability"', '"tool use"', '"cost-aware routing"',
            '"model routing"', '"automated code review"', '"agent evaluation"',
            '"multi-agent"', '"LLM routing"',
        ],
        "project": "APCCS multi-bot building, fallbacks and auto-merge gates",
    },
    5: {
        "name": "Evals and guardrails",
        "phrases": [
            '"LLM-as-a-judge"', '"LLM as judge"', '"abstention"',
            '"calibration"', '"over-refusal"', '"uncertainty"',
            '"groundedness evaluation"', '"groundedness"', '"guardrails"',
            '"abstain"', '"confidence calibration"',
        ],
        "project": "APCCS auto-merge gates and UCLRCDE cite-or-abstain",
    },
    6: {
        "name": "Memory and prompts",
        "phrases": [
            '"agent memory"', '"conversation memory"', '"prompt optimization"',
            '"prompt compression"', '"instruction hierarchy"',
            '"memory management"', '"prompt engineering"', '"context memory"',
        ],
        "project": "APCCS prompt optimizer and agent memory",
    },
    7: {
        "name": "Small and on-device models",
        "phrases": [
            '"on-device LLM"', '"mobile inference"', '"quantization"',
            '"small language model"', '"small language models"', '"distillation"',
            '"on-device"', '"edge inference"', '"mobile LLM"',
        ],
        "project": "UCLRCDE phone core and the later local model server",
    },
    8: {
        "name": "Software factory: automated, self-repairing coding pipelines",
        "phrases": [
            '"automated program repair"', '"software engineering agent"',
            '"SWE-bench"', '"self-healing"', '"continuous integration"',
            '"test generation"', '"fault localization"', '"issue resolution"',
            '"sandboxed execution"', '"code verification"', '"agentic coding"',
            '"repository-level"', '"flaky tests"', '"build failure"',
            '"end-user programming"', '"child-computer interaction"',
        ],
        "project": "APCCS software factory (R15): sandboxed jobs, tests before PR, "
                   "self-repair, scale, child-friendly building",
    },
    9: {
        "name": "Offline brain: local controller, project memory and automatic "
                "context management",
        "phrases": [
            '"context management"', '"memory compaction"',
            '"context summarization"', '"agent supervisor"',
            '"hierarchical agents"', '"LLM cascade"', '"query routing"',
            '"local-first"', '"on-device agent"', '"long-term memory"',
            '"session memory"', '"agent operating system"',
            '"personalized assistant"', '"user modeling"',
        ],
        "project": "APCCS main controller on the phone: offline routing, project "
                   "RAG, context pruning and rotation, agent supervision, "
                   "per-child profiles",
    },
}

# Keyword weights used by the keyword-only scorer (no model reading).
SCORE_KEYWORDS = {
    1: ["lost in the middle", "context rot", "positional bias", "attention sink",
        "lost in conversation", "instruction drift", "prompt order", "long-context",
        "long context", "context compression", "context engineering", "recency bias",
        "primacy bias", "multi-turn"],
    2: ["retrieval-augmented", "retrieval augmented", "hybrid retrieval", "bm25",
        "rerank", "chunk", "faithful", "attribution", "citation", "hallucinat",
        "rag", "retrieval"],
    3: ["legal", "statute", "case law", "case-law", "citation", "court",
        "access to justice", "self-represented", "family law", "law"],
    4: ["coding agent", "software engineering", "multi-agent", "agent", "tool use",
        "routing", "router", "code review", "orchestrat", "reliab"],
    5: ["judge", "abstain", "abstention", "calibrat", "over-refusal", "refusal",
        "uncertainty", "grounded", "guardrail", "faithful", "evaluat"],
    6: ["agent memory", "conversation memory", "memory", "prompt optimization",
        "prompt compression", "instruction hierarchy", "prompt", "compress"],
    7: ["on-device", "device", "mobile", "quantiz", "small language", "distill",
        "edge", "inference"],
    8: ["program repair", "patch generation", "fault locali", "swe-bench",
        "software engineering agent", "agentic coding", "issue resolution",
        "repository-level", "test generation", "unit test generation",
        "flaky test", "continuous integration", "ci/cd", "build failure",
        "self-heal", "self-repair", "sandbox", "container",
        "reproducible build", "verification", "formal verification",
        "token-efficient", "cost-efficient", "devops", "end-user programming",
        "novice programmer", "block-based programming",
        "natural language programming", "child-computer interaction", "children"],
    9: ["context management", "context window", "compaction", "compress",
        "summariz", "prune", "pruning", "memory hierarchy", "long-term memory",
        "session", "handoff", "supervisor", "orchestrat", "cascade", "router",
        "routing", "local-first", "on-device agent", "offline", "small model",
        "personaliz", "user model", "child profile", "children"],
}

HEADER = ["arxiv_id", "date", "title", "first_author", "categories",
          "topics", "link", "github_links", "abstract"]

NS = {"a": "http://www.w3.org/2005/Atom",
      "arxiv": "http://arxiv.org/schemas/atom",
      "os": "http://a9.com/-/spec/opensearch/1.1/"}

GH_RE = re.compile(r"https?://github\.com/[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)?")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def log(msg):
    print(msg, flush=True)


def clean(text):
    if not text:
        return ""
    text = TAG_RE.sub(" ", text)
    return WS_RE.sub(" ", text).strip()


def build_query(topic):
    phrases = TOPICS[topic]["phrases"]
    body = "(" + " OR ".join("abs:" + p for p in phrases) + ")"
    return "%s AND %s AND submittedDate:[%s TO %s]" % (CAT_QUERY, body, START, END)


def fetch(url):
    last = None
    for attempt in range(4):
        if attempt:
            time.sleep(REQUEST_GAP * (attempt + 2))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "arxiv-recon/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 503):
                log("  API %s, backing off" % exc.code)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            log("  network error (%s), retrying" % type(exc).__name__)
            continue
    raise RuntimeError("API request failed: %s" % last)


def parse_feed(raw):
    root = ET.fromstring(raw)
    total = root.findtext("os:totalResults", default="0", namespaces=NS)
    entries = []
    for e in root.findall("a:entry", NS):
        arxiv_id = clean(e.findtext("a:id", default="", namespaces=NS))
        if "/abs/" in arxiv_id:
            arxiv_id = arxiv_id.split("/abs/", 1)[1]
        # strip version suffix
        arxiv_id = re.sub(r"v\d+$", "", arxiv_id)
        published = clean(e.findtext("a:published", default="", namespaces=NS))
        date = published[:10]
        title = clean(e.findtext("a:title", default="", namespaces=NS))
        authors = [clean(a.findtext("a:name", default="", namespaces=NS))
                   for a in e.findall("a:author", NS)]
        cats = [c.get("term", "") for c in e.findall("a:category", NS)]
        summary = clean(e.findtext("a:summary", default="", namespaces=NS))
        comment = clean(e.findtext("arxiv:comment", default="", namespaces=NS))
        link = "https://arxiv.org/abs/" + arxiv_id
        gh = sorted(set(u.rstrip(".,;)") for u in GH_RE.findall(summary + " " + comment)))
        entries.append({
            "arxiv_id": arxiv_id,
            "date": date,
            "title": title,
            "first_author": authors[0] if authors else "",
            "categories": ";".join(cats),
            "topics": set(),
            "link": link,
            "github_links": ";".join(gh),
            "abstract": summary,
        })
    return entries, int(total)


def load_state():
    if os.path.exists(PROGRESS):
        try:
            with open(PROGRESS, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"done": [], "counts": {}, "totals": {}, "errors": {}}


def save_state(state):
    os.makedirs(OUT, exist_ok=True)
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def load_papers():
    papers = {}
    if os.path.exists(INDEX_CSV):
        with open(INDEX_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                row["topics"] = set(int(t) for t in row["topics"].split(";") if t)
                papers[row["arxiv_id"]] = row
    return papers


def write_index(papers):
    os.makedirs(OUT, exist_ok=True)
    tmp = INDEX_CSV + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for p in sorted(papers.values(),
                        key=lambda r: (r["date"], r["arxiv_id"]), reverse=True):
            w.writerow([
                p["arxiv_id"], p["date"], p["title"], p["first_author"],
                p["categories"], ";".join(str(t) for t in sorted(p["topics"])),
                p["link"], p["github_links"], p["abstract"],
            ])
    os.replace(tmp, INDEX_CSV)


def _count(kw, text):
    # Left word boundary only, so stems like "quantiz" match "quantization"
    # but "rag" does not match "storage" and "law" does not match "flaw".
    return len(re.findall(r"(?<![a-z])" + re.escape(kw), text))


def score(p, topic):
    text_t = p["title"].lower()
    text_a = p["abstract"].lower()
    total = 0
    for kw in SCORE_KEYWORDS[topic]:
        total += 3 * _count(kw, text_t) + _count(kw, text_a)
    if p.get("github_links"):
        total += 2
    return total


def matched_keywords(p, topic):
    text = (p["title"] + " " + p["abstract"]).lower()
    return [kw for kw in SCORE_KEYWORDS[topic] if _count(kw, text)]


def write_shortlist(papers, counts, totals):
    lines = ["# arXiv 2026 recon shortlist", ""]
    lines.append("Keyword-only scoring this run (no model reading of abstracts). "
                 "Generated %s. Papers per topic are unique to that topic query."
                 % TODAY.isoformat())
    lines.append("")
    lines.append("| Topic | Name | Papers found | Capped at %d? |" % MAX_PER_TOPIC)
    lines.append("|---|---|---|---|")
    for t in sorted(TOPICS):
        found = counts.get(str(t), counts.get(t, 0))
        raw = totals.get(str(t), totals.get(t, 0))
        capped = "yes" if raw > MAX_PER_TOPIC else "no"
        lines.append("| %d | %s | %d | %s |"
                     % (t, TOPICS[t]["name"], found, capped))
    lines.append("")
    for t in sorted(TOPICS):
        topic_papers = [p for p in papers.values() if t in p["topics"]]
        topic_papers.sort(key=lambda p: score(p, t), reverse=True)
        lines.append("## Topic %d: %s" % (t, TOPICS[t]["name"]))
        lines.append("")
        lines.append("Found %d papers. Top %d by keyword score. Area: %s."
                     % (len(topic_papers), min(25, len(topic_papers)),
                        TOPICS[t]["project"]))
        lines.append("")
        for i, p in enumerate(topic_papers[:25], 1):
            kws = matched_keywords(p, t)
            kw_text = ", ".join(kws[:6]) if kws else "topic phrase"
            code = ""
            if p.get("github_links"):
                first = p["github_links"].split(";")[0]
                code = " Code: %s." % first
            lines.append("%d. **%s** (%s, %s) — %s. Why it may help us: matches "
                         "%s for %s.%s"
                         % (i, p["title"], p["arxiv_id"], p["date"],
                            p["link"], kw_text, TOPICS[t]["project"], code))
        lines.append("")
    with open(SHORTLIST, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_recon(state, papers, counts, totals):
    lines = ["# arXiv 2026 recon (phase 1)", ""]
    lines.append("Run date: %s. Window: %s-01-01 to %s. "
                 "Cap: %d results per topic. Scoring: keywords only."
                 % (TODAY.isoformat(), START[:4], TODAY.isoformat(), MAX_PER_TOPIC))
    lines.append("")
    lines.append("## Queries used")
    lines.append("")
    lines.append("Categories: %s." % ", ".join(CATS))
    lines.append("Date filter: `submittedDate:[%s TO %s]`." % (START, END))
    lines.append("")
    for t in sorted(TOPICS):
        lines.append("**Topic %d — %s**" % (t, TOPICS[t]["name"]))
        lines.append("")
        lines.append("```")
        lines.append(build_query(t))
        lines.append("```")
        lines.append("")
    lines.append("## Counts")
    lines.append("")
    lines.append("| Topic | Name | Kept (deduped) | Raw API total | Status |")
    lines.append("|---|---|---|---|---|")
    for t in sorted(TOPICS):
        found = counts.get(str(t), counts.get(t, 0))
        raw = totals.get(str(t), totals.get(t, 0))
        if str(t) in state.get("errors", {}):
            status = "partial: " + state["errors"][str(t)]
        elif raw > MAX_PER_TOPIC:
            status = "capped at %d" % MAX_PER_TOPIC
        else:
            status = "complete"
        lines.append("| %d | %s | %d | %d | %s |"
                     % (t, TOPICS[t]["name"], found, raw, status))
    lines.append("")
    total_unique = len(papers)
    lines.append("Unique papers in `index.csv`: %d." % total_unique)
    if state.get("errors"):
        lines.append("")
        lines.append("API errors (partial data kept): %s"
                     % json.dumps(state["errors"]))
    lines.append("")
    lines.append("## What was missed or capped")
    lines.append("")
    capped = [t for t in sorted(TOPICS)
              if totals.get(str(t), totals.get(t, 0)) > MAX_PER_TOPIC]
    if capped:
        lines.append("These topics hit the %d cap, so relevant papers beyond the "
                     "newest %d per query were not saved: %s."
                     % (MAX_PER_TOPIC, MAX_PER_TOPIC,
                        ", ".join("Topic %d" % t for t in capped)))
    else:
        lines.append("No topic hit the cap.")
    lines.append("")
    lines.append("Queries are OR-combined seed phrases, so a paper only enters a "
                 "topic if its abstract matches one of that topic's phrases. "
                 "Papers behind unrelated wording are missed. "
                 "Scoring is substring keyword counting only; no abstract was read "
                 "by a model, so ranks are a coarse first pass, not a judgement.")
    lines.append("")
    lines.append("## Suggested phase 2 reading plan (batches of ~10)")
    lines.append("")
    lines.append("Read the shortlist topic by topic, newest/highest score first, "
                 "about 10 papers per batch. Stop a topic early if the first batch "
                 "adds nothing new.")
    lines.append("")
    batch = 0
    for t in sorted(TOPICS):
        topic_papers = [p for p in papers.values() if t in p["topics"]]
        topic_papers.sort(key=lambda p: score(p, t), reverse=True)
        picks = topic_papers[:25]
        for start in range(0, len(picks), 10):
            batch += 1
            chunk = picks[start:start + 10]
            ids = ", ".join(p["arxiv_id"] for p in chunk)
            lines.append("- **Batch %d — Topic %d (%s), %d papers:** %s"
                         % (batch, t, TOPICS[t]["name"], len(chunk), ids))
    lines.append("")
    with open(RECON, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    os.makedirs(OUT, exist_ok=True)
    state = load_state()
    papers = load_papers()
    counts = {k: v for k, v in state.get("counts", {}).items()}
    totals = {k: v for k, v in state.get("totals", {}).items()}

    for t in sorted(TOPICS):
        if t in state["done"]:
            log("Topic %d already done, skipping." % t)
            continue
        query = build_query(t)
        url = API + "?" + urllib.parse.urlencode({
            "search_query": query, "start": 0, "max_results": PAGE,
            "sortBy": "submittedDate", "sortOrder": "descending",
        })
        log("Topic %d: %s" % (t, TOPICS[t]["name"]))
        topic_ids = set()
        raw_total = 0
        try:
            start = 0
            while start < MAX_PER_TOPIC:
                page_url = API + "?" + urllib.parse.urlencode({
                    "search_query": query, "start": start,
                    "max_results": min(PAGE, MAX_PER_TOPIC - start),
                    "sortBy": "submittedDate", "sortOrder": "descending",
                })
                raw = fetch(page_url)
                entries, total = parse_feed(raw)
                raw_total = total
                if not entries:
                    break
                for e in entries:
                    if not e["date"].startswith("2026"):
                        continue
                    if e["arxiv_id"] in papers:
                        papers[e["arxiv_id"]]["topics"].add(t)
                    else:
                        e["topics"].add(t)
                        papers[e["arxiv_id"]] = e
                    topic_ids.add(e["arxiv_id"])
                start += len(entries)
                # save after every page
                counts[str(t)] = len(topic_ids)
                totals[str(t)] = raw_total
                state["counts"] = counts
                state["totals"] = totals
                write_index(papers)
                save_state(state)
                log("  got %d/%d (raw total %d)" % (len(topic_ids), MAX_PER_TOPIC, total))
                if len(entries) < PAGE or start >= total:
                    break
                time.sleep(REQUEST_GAP)
        except Exception as exc:  # keep partial results
            log("  topic %d failed: %s" % (t, exc))
            state.setdefault("errors", {})[str(t)] = str(exc)
            save_state(state)
        counts[str(t)] = len(topic_ids)
        totals[str(t)] = raw_total
        state["counts"] = counts
        state["totals"] = totals
        state["done"] = sorted(set(state["done"]) | {t})
        write_index(papers)
        save_state(state)
        write_shortlist(papers, counts, totals)
        write_recon(state, papers, counts, totals)
        time.sleep(REQUEST_GAP)

    write_index(papers)
    write_shortlist(papers, counts, totals)
    write_recon(state, papers, counts, totals)
    log("Done: %d unique papers." % len(papers))


if __name__ == "__main__":
    main()
