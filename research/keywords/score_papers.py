#!/usr/bin/env python3
"""Rank papers against keywords_v2.json. Plain code, standard library, no AI.

    python3 research/keywords/score_papers.py [index.csv] [out.csv] [per_question]

Input needs the columns arxiv_id, date, title, abstract.
Output: the best papers per question, highest score first.
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def load(path=os.path.join(HERE, "keywords_v2.json")):
    with open(path, encoding="utf-8") as f:
        k = json.load(f)
    left = r"(?<![a-z0-9])"
    k["_ctx"] = [re.compile(r"(?<![a-z])" + re.escape(c)) for c in k["context_words"]]
    k["_off"] = [re.compile(r"(?<![a-z])" + re.escape(c)) for c in k["off_topic_words"]]
    k["_weak"] = set(k["weak_words"])
    k["_q"] = {
        q: [(p, re.compile(left + re.escape(p) + ("" if p.endswith("-") else r"(?![a-z0-9])")))
            for p in v["phrases"]]
        for q, v in k["questions"].items()
    }
    return k


def score(paper, k):
    """Return (score, {question: [phrases]}) for one paper."""
    title = " ".join((paper.get("title") or "").lower().split())
    abstract = " ".join((paper.get("abstract") or "").lower().split())
    text = title + " . " + abstract
    if not any(c.search(text) for c in k["_ctx"]):
        return 0, {}
    matched, total = {}, 0
    for q, phrases in k["_q"].items():
        hits = [(p, 3 if rx.search(title) else 1) for p, rx in phrases if rx.search(text)]
        strong = any(p not in k["_weak"] or w == 3 for p, w in hits)
        if hits and (strong or len(hits) > 1):
            matched[q] = [p for p, _ in hits]
            total += min(6, sum(w for _, w in hits))
    total -= 3 * sum(1 for o in k["_off"] if o.search(title))
    total -= sum(1 for o in k["_off"] if o.search(abstract))
    return total, matched


def rank(papers, k, per_question=10):
    """Best papers per question, by how squarely each fits that question.

    A paper is listed once, under the question it fits best that still has room.
    """
    fits = []
    for p in papers:
        s, m = score(p, k)
        if not m or s < 2:
            continue
        title = (p.get("title") or "").lower()
        for q, hits in m.items():
            fit = sum((3 if h in title else 1) * (1 if h in k["_weak"] else 2) for h in hits)
            fits.append((fit, s, q, p, m))
    fits.sort(key=lambda z: (-z[0], -z[1], z[3]["arxiv_id"], z[2]))
    room = {q: per_question for q in k["questions"]}
    used, rows = set(), []
    for fit, s, q, p, m in fits:
        if room[q] and p["arxiv_id"] not in used:
            room[q] -= 1
            used.add(p["arxiv_id"])
            rows.append([q, fit, p["arxiv_id"], p.get("date", ""), p["title"],
                         ";".join(sorted(m)), ";".join(m[q])])
    rows.sort(key=lambda r: (r[0], -r[1], r[2]))
    return rows


def main(argv):
    src = argv[1] if len(argv) > 1 else os.path.join(ROOT, "research/arxiv/2026/index.csv")
    out = argv[2] if len(argv) > 2 else os.path.join(HERE, "READ_FIRST.csv")
    n = int(argv[3]) if len(argv) > 3 else 10
    skip = set()
    folder = os.path.join(ROOT, "research/arxiv/2026")
    for name in os.listdir(folder):  # papers already read in full
        if name.startswith("deepread_"):
            skip.add(name[9:-3])
        elif name.startswith("phase2_"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                skip |= set(re.findall(r"^#+.*?(\d{4}\.\d{5})", f.read(), re.M))
    with open(src, newline="", encoding="utf-8") as f:
        papers = [r for r in csv.DictReader(f) if r["arxiv_id"] not in skip]
    rows = rank(papers, load(), n)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["question", "fit", "arxiv_id", "date", "title", "all_questions", "matched_phrases"])
        w.writerows(rows)
    print("%d papers checked, %d listed in %s" % (len(papers), len(rows), out))


if __name__ == "__main__":
    main(sys.argv)
