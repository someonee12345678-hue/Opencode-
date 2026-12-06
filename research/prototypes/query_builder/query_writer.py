#!/usr/bin/env python3
"""Write the same research idea in the syntax each source actually accepts.

CanLII and A2AJ allow parentheses. bccourts.ca does not, so its writer never
emits them. All writers preserve the `*` suffix wildcard and quote phrases.
"""

from model import Query


def _term(term):
    term = (term or "").strip()
    if not term:
        return ""
    if term.endswith("*"):
        return term
    if " " in term:
        return '"' + term + '"'
    return term


def canlii_term(term):
    return _term(term)


def bccourts_term(term):
    return _term(term)


def _render_groups(groups, proximity=None, operator="AND"):
    rendered = []
    for group in groups:
        words = [_term(term) for term in group if term]
        if not words:
            continue
        if len(words) == 1:
            rendered.append(words[0])
        else:
            rendered.append("(" + " OR ".join(words) + ")")
    if not rendered:
        return ""
    if proximity:
        return f" {proximity} ".join(rendered)
    return f" {operator} ".join(rendered)


def _add_exclude(query, exclude):
    words = [_term(term) for term in exclude if term]
    if words:
        query += " NOT " + " NOT ".join(words)
    return query


def canlii_query(groups, operator="AND", proximity=None, exclude=()):
    """CanLII: AND/OR/NOT, /s /p /n, * truncation, and "phrases"."""
    query = _render_groups(groups, proximity=proximity, operator=operator)
    return _add_exclude(query, exclude)


def bccourts_query(terms, operator="AND", proximity=None, exclude=()):
    """bccourts.ca: AND/OR/NOT, w/n, *, no parentheses, space = phrase."""
    words = [_term(term) for term in terms if term]
    if not words:
        return ""
    if proximity:
        query = f" w/{proximity} ".join(words)
    else:
        query = f" {operator} ".join(words)
    exclude_words = [_term(term) for term in exclude if term]
    if exclude_words:
        query += " AND NOT " + " AND NOT ".join(exclude_words)
    return query


def a2aj_query(groups, operator="AND", proximity=None, exclude=()):
    """A2AJ: AND/OR/NOT, phrases, parentheses, * and NEAR/n."""
    query = _render_groups(groups, proximity=proximity, operator=operator)
    return _add_exclude(query, exclude)


def a2aj_params(query, dataset="BCCA,BCSC", start_date=None, end_date=None,
                size=10, sort_results="default", search_type="full_text",
                doc_type="cases", search_language="en"):
    """The documented /search fields A2AJ accepts."""
    params = {
        "query": query,
        "search_type": search_type,
        "doc_type": doc_type,
        "size": min(int(size), 50),
        "search_language": search_language,
        "sort_results": sort_results,
        "dataset": dataset,
    }
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return params


def _dedupe(terms):
    seen = set()
    result = []
    for term in terms:
        key = term.term.strip().lower()
        if key and key not in seen:
            seen.add(key)
            result.append(term)
    return result


def _names(terms, default):
    names = [term.term if hasattr(term, "term") else term for term in terms]
    return names or [default]


def _round_robin(terms):
    """Take one term from each document before taking a second from any."""
    by_doc = {}
    for term in terms:
        by_doc.setdefault(term.source_doc, []).append(term.term)
    ordered = []
    index = 0
    while True:
        added = False
        for names in by_doc.values():
            if index < len(names):
                ordered.append(names[index])
                added = True
        if not added:
            return ordered
        index += 1


def _pick(names, index, default):
    if not names:
        return default
    return names[index % len(names)]


def build_queries(terms, max_total=36):
    """Build 12 broad-to-narrow ideas per source, rank them, cap the run."""
    terms = _dedupe(terms or [])
    issues = _names(_round_robin([t for t in terms if t.kind == "issue"]),
                    "family law")
    legal = _names(_round_robin([t for t in terms if t.kind == "legal_term"]),
                   "best interests of the child")
    statutes = _names(_round_robin([t for t in terms if t.kind == "statute"]),
                      "Family Law Act")
    facts = _names(_round_robin([t for t in terms if t.kind == "fact"]),
                   "British Columbia")
    variants = _names(_round_robin([t for t in terms if t.kind == "variant"]),
                      "family")

    issue1 = issues[0]
    issue2 = _pick(issues, 1, issue1)
    issue3 = _pick(issues, 2, issue1)
    legal1 = legal[0]
    legal2 = _pick(legal, 1, legal1)
    statute1 = statutes[0]
    section1 = _pick(statutes, 1, statute1)
    fact1 = facts[0]
    variant1 = variants[0]
    variant2 = _pick(variants, 1, variant1)

    specs = [
        dict(groups=[[issue1, variant1, variant2]], operator="OR",
             proximity=False, exclude=(), narrowness=1,
             label="broad issue + variants"),
        dict(groups=[[issue1], [legal1]], operator="AND",
             proximity=False, exclude=(), narrowness=2,
             label="issue + legal term"),
        dict(groups=[[issue1], [legal1]], operator="AND",
             proximity=True, exclude=(), narrowness=3,
             label="same-sentence proximity"),
        dict(groups=[[issue2], [legal2]], operator="AND",
             proximity=False, exclude=(), narrowness=4,
             label="second issue + second legal term"),
        dict(groups=[[statute1], [issue1]], operator="AND",
             proximity=False, exclude=(), narrowness=5,
             label="statute + issue"),
        dict(groups=[[section1], [issue1]], operator="AND",
             proximity=False, exclude=(), narrowness=6,
             label="section + issue"),
        dict(groups=[[legal1], [legal2]], operator="AND",
             proximity=False, exclude=(), narrowness=7,
             label="two legal terms"),
        dict(groups=[[issue2], [issue3]], operator="AND",
             proximity=False, exclude=(), narrowness=8,
             label="two issues"),
        dict(groups=[[issue1], [legal1]], operator="AND",
             proximity=False, exclude=(variant1,), narrowness=9,
             label="issue + legal term, exclude a variant"),
        dict(groups=[[issue1], [legal1], [issue3]], operator="AND",
             proximity=False, exclude=(), narrowness=10,
             label="three-term narrow query"),
        dict(groups=[[statute1], [legal1], [issue1]], operator="AND",
             proximity=False, exclude=(), narrowness=11,
             label="statute + legal + issue"),
        dict(groups=[[fact1], [issue1]], operator="AND",
             proximity=False, exclude=(), narrowness=12,
             label="fact + issue"),
    ]

    queries = []
    for spec in specs:
        flat = tuple(term for group in spec["groups"] for term in group)
        source_doc = ""
        for term in terms:
            if term.term in flat:
                source_doc = term.source_doc
                break

        # CanLII
        queries.append(Query(
            rank=0,
            source="canlii",
            text=canlii_query(
                spec["groups"],
                operator=spec["operator"],
                proximity="/s" if spec["proximity"] else None,
                exclude=spec["exclude"],
            ),
            terms=flat,
            narrowness=spec["narrowness"],
            label=spec["label"],
            source_doc=source_doc,
        ))

        # bccourts.ca: no parentheses. Keep every term only when there is one
        # OR-group; otherwise use the first term from each group.
        if len(spec["groups"]) == 1:
            bcc_terms = spec["groups"][0]
        else:
            bcc_terms = [group[0] for group in spec["groups"]]
        queries.append(Query(
            rank=0,
            source="bccourts",
            text=bccourts_query(
                bcc_terms,
                operator=spec["operator"],
                proximity=5 if spec["proximity"] else None,
                exclude=spec["exclude"],
            ),
            terms=tuple(bcc_terms),
            narrowness=spec["narrowness"],
            label=spec["label"],
            source_doc=source_doc,
        ))

        # A2AJ API
        a2aj_text = a2aj_query(
            spec["groups"],
            operator=spec["operator"],
            proximity="NEAR/5" if spec["proximity"] else None,
            exclude=spec["exclude"],
        )
        queries.append(Query(
            rank=0,
            source="a2aj",
            text=a2aj_text,
            terms=flat,
            narrowness=spec["narrowness"],
            label=spec["label"],
            source_doc=source_doc,
            params=a2aj_params(
                a2aj_text,
                dataset="BCCA,BCSC" if spec["narrowness"] >= 5 else "BCCA,BCSC,SCC",
                start_date="2015-01-01" if spec["narrowness"] >= 7 else None,
                size=10,
            ),
        ))

    source_order = {"a2aj": 0, "bccourts": 1, "canlii": 2}
    queries.sort(key=lambda q: (q.narrowness, source_order.get(q.source, 9)))
    for rank, query in enumerate(queries[:max_total], start=1):
        query.rank = rank
    return queries[:max_total]
