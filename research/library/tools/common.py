#!/usr/bin/env python3
"""Shared paths, loaders and scoring for the research library.

Standard library only. Safe to import on Termux and GitHub runners.
"""

import csv
import datetime as dt
import os
import re
import tempfile
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
LIBRARY_DIR = TOOLS_DIR.parent
RESEARCH_DIR = LIBRARY_DIR.parent
REPO_ROOT = RESEARCH_DIR.parent

INDEX_CSV = RESEARCH_DIR / "arxiv" / "2026" / "index.csv"
STATUS_CSV = LIBRARY_DIR / "status.csv"
CARDS_DIR = LIBRARY_DIR / "cards"
DB_PATH = LIBRARY_DIR / "library.db"

INDEX_FIELDS = ["arxiv_id", "date", "title", "first_author", "categories",
                "topics", "link", "github_links", "abstract"]
STATUS_FIELDS = ["arxiv_id", "tier", "reason", "updated"]
TIERS = ("unread", "abstract", "deep", "skip")

# Keyword weights mirror research/arxiv/recon.py so next_batch ranks papers
# the same way the recon shortlist did. No model reading is involved.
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


def today():
    return dt.date.today().isoformat()


def load_index(path=INDEX_CSV):
    """Load index.csv as a list of dicts; topics become a list of ints."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row = dict(row)
            raw = row.get("topics", "") or ""
            topics = []
            for part in raw.replace(",", ";").split(";"):
                part = part.strip()
                if part:
                    try:
                        topics.append(int(part))
                    except ValueError:
                        pass
            row["topics"] = topics
            rows.append(row)
    return rows


def load_status(path=STATUS_CSV):
    """Load status.csv as an ordered dict keyed by arxiv_id."""
    status = {}
    if not Path(path).exists():
        return status
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            status[row["arxiv_id"]] = row
    return status


def write_status_atomic(path, status):
    """Write status rows atomically so a failed run never truncates the file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=STATUS_FIELDS,
                                    extrasaction="ignore")
            writer.writeheader()
            for row in status.values():
                writer.writerow({k: row.get(k, "") for k in STATUS_FIELDS})
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _count(keyword, text):
    # Left word boundary only, matching recon.py: "quantiz" matches
    # "quantization" while "rag" does not match "storage".
    return len(re.findall(r"(?<![a-z])" + re.escape(keyword), text))


def score_for_topic(row, topic):
    title = (row.get("title") or "").lower()
    abstract = (row.get("abstract") or "").lower()
    total = 0
    for keyword in SCORE_KEYWORDS.get(topic, []):
        total += 3 * _count(keyword, title) + _count(keyword, abstract)
    if (row.get("github_links") or "").strip():
        total += 2
    return total


def keyword_score(row):
    """Best keyword score over the paper's recon topics."""
    topics = row.get("topics") or []
    if not topics:
        return 0
    return max(score_for_topic(row, topic) for topic in topics)
