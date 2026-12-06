# RULES.md — what each source allows

**Checked 6 December 2026.** This file records what the source itself says. It is
not legal advice. The prototype follows this rule:

> Automatic search only through a documented API whose own terms allow
> programmatic searching at a polite rate. Everything else is a tap-to-search
> link that a person opens in a normal browser. No scraping, no bulk download.

## Decision table

| Source | Decision | Short reason |
| --- | --- | --- |
| **A2AJ Canadian Legal Data API** (`api.a2aj.ca`) | **Automatic search allowed** | Public search API, no key, documented fields, published rate limits, and a direct instruction to use the bulk dataset instead of the API for bulk work. |
| **bccourts.ca judgment search** | **Tap-to-search link only** | There is no public search API. The judgment search is a POST/ASP.NET WebForms page with no GET query-string shortcut. The Court blocks search-engine indexing of the judgment database and gives no permission for automated searches. |
| **CanLII** | **Tap-to-search link only; API not used** | Terms prohibit systematic downloading "including via programmatic means". The API is read-only metadata and has no keyword-search endpoint. A normal browser search is the one-tap route. |

The runner enforces this table in `runner.py`. Only `a2aj` can make automatic
requests.

---

## 1. A2AJ Canadian Legal Data API — automatic search allowed

Links checked 6 Dec 2026:

- API documentation: <https://api.a2aj.ca/docs>
- Public API/source README: <https://github.com/a2aj-ca/a2aj-api-public>
- Data page and terms: <https://a2aj.ca/data/>
- Dataset README (fields and licences):
  <https://github.com/a2aj-ca/canadian-legal-data>
- Access notebook (parameter list):
  <https://github.com/a2aj-ca/canadian-legal-data/blob/main/access-via-api.ipynb>

### What it is and where it lives

The README says:

> "API and MCP server for searching and retrieving Canadian case law and
> legislation. Maintained by Sean Rehaag as part of A2AJ (Access to
> Algorithmic Justice)."

> "A2AJ hosts a public instance of this API at api.a2aj.ca/docs and
> mcp.a2aj.ca/mcp on infrastructure provided by the Digital Research Alliance of
> Canada."

The data page says the API has:

> "`/search` — Full-text and name search across cases and laws, with filters for
> date, dataset, and language"
>
> "`/fetch` — Retrieve a specific document by citation (e.g. `2023 SCC 17` or
> `RSC 1985, c C-46`)"
>
> "`/coverage` — List available datasets with document counts and date ranges"

### Endpoint and search fields

- Endpoint: `GET https://api.a2aj.ca/search`
- Required: `query`
- `search_type`: `full_text` or `name` (default `full_text`)
- `doc_type`: `cases` or `laws` (default `cases`)
- `size`: optional, maximum 50
- `search_language`: `en` or `fr` (default `en`)
- `sort_results`: `default`, `newest_first`, or `oldest_first`
- `dataset`: optional comma-separated dataset codes (for example `BCCA,BCSC`)
- `start_date` and `end_date`: optional `YYYY-MM-DD`

Source: the notebook's parameter block, checked 6 Dec 2026. The OpenAPI
description at <https://api.a2aj.ca/openapi.json> lists the same fields.

There is **no separate citation field on `/search`**. Citation retrieval is the
separate `GET /fetch?citation=...&doc_type=cases` endpoint. Jurisdiction is
selected with the `dataset` field (for example `BCCA` or `BCSC`), not a free-text
jurisdiction field.

A2AJ coverage includes:

> "BC Court of Appeal 1999–present"
>
> "BC Supreme Court 2000–present"

Source: <https://a2aj.ca/data/>, checked 6 Dec 2026.

### Search syntax

The notebook says:

> "Supports advanced operators. - Boolean (AND, OR, NOT) or (ET, OU, NON) -
> Phrases: \"Smith v. Jones\" - Grouping: (Smith OR Jones) AND Roe - Wildcards:
> Smith* - Proximity: \"Smith Jones\"~3 or Smith NEAR/3 Jones or Smith /3 Jones"

The OpenAPI description says:

> "Boolean operators ( `AND/OR/NOT` or `ET/OU/NON` )
> - Phrases in quotes
> - Grouping with parentheses
> - Wildcards ( `*` suffix )
> - Proximity ( `NEAR/n` or `"words"~n` or `/n` )"

Source: <https://api.a2aj.ca/openapi.json>, checked 6 Dec 2026.

The prototype uses the `AND`, `OR`, `NOT`, quoted-phrase, `*`, and `NEAR/n`
forms.

### Rate limits and bulk-use rule

The README says:

> "## Rate Limits
>
> - 1,000 requests/hour per IP
> - 5,000 requests/day per IP
> - Exempt: `/mcp`, `/docs`, `/redoc`, `/openapi.json`, `/health`
>
> For bulk access, use the HuggingFace datasets directly: https://a2aj.ca/data/"

The OpenAPI description says:

> "**Rate limits:** 1,000 requests/hour and 5,000 requests/day per IP.
> **Systematic scraping prohibited:** For bulk access, see https://a2aj.ca/data/"

The access notebook says:

> "This API is designed for searching and retrieving small numbers of documents.
> If you need to access bulk data for large-scale analysis, consider downloading
> the Hugging Face dataset or parquet files instead, as described in the
> accompanying notebooks."

The prototype therefore sends at most 40 automatic queries per run, at least
5 seconds apart, and backs off on HTTP 429. It does not page through results or
download documents in bulk.

### Licences, per document

The data page says:

> "Courts, tribunals and government jurisdictions impose different terms on the
> uses of their documents. These terms vary widely, and attach to each document,
> not the dataset as a whole. For example, some source publishers prohibit
> commercial use without permission. Others do not impose such restrictions."

> "A2AJ passes those terms unchanged on to users of the data."

The dataset README says:

> "Users must also comply with upstream licenses found in the `upstream_license`
> field in the dataset for each document, which reflects the licenses through
> which the A2AJ obtained the document. These upstream licenses may include
> limits on commercial use, as well as other limitations."

The prototype copies `upstream_license` into its result records when the API
returns it. It does not reproduce the document text in the report.

---

## 2. bccourts.ca judgment search — tap-to-search link only

Links checked 6 Dec 2026:

- Judgment search: <https://www.bccourts.ca/search_judgments.aspx>
- Search help PDF: <https://www.bccourts.ca/Search%20Help.pdf>
- Terms of use/privacy: <https://www.bccourts.ca/Privacy%20Statement.html>
- `robots.txt`: <https://www.bccourts.ca/robots.txt>
- About judgments: <https://www.bccourts.ca/court_of_appeal/about_judgments.aspx>

### No API; the search is a form

The judgment search page is an ASP.NET WebForms page. Its visible fields are:

- `TabContainer$search$txtCitation`
- `TabContainer$search$txtCaseName`
- `TabContainer$search$txtFullText`
- `TabContainer$search$txtFrom` / `txtTo`
- `TabContainer$search$type` (`radBCCA`, `radBCSC`, `radBoth`)
- `TabContainer$search$txtJudge`
- `TabContainer$search$txtDocket`
- `TabContainer$search$ddlLocation`

The page uses `__VIEWSTATE` and a POST submit. A GET with the field names in the
query string returns the empty form, not results (tested 6 Dec 2026). There is no
public JSON/REST API.

The Search Help PDF says:

> "This website offers a simple, basic search tool. It follows typical Boolean
> methodology, but is not as powerful as some other search tools."

### Query syntax

The Search Help PDF says:

> "The search engine treats a space between search terms as a phrase (explained
> below). Thus, the search car theft is treated as \"car theft\" not as car and
> theft nor as car or theft."

> "Parentheses are not recognized and will not alter the order of operations."

> "Asterisks (*) can be used as a wildcard character and can replace zero, one,
> or more characters at the start, middle, end of a word."

> "To combine or exclude terms, use the AND, OR, and NOT operators, in capital
> letters, between your query terms, for example: collision AND truck, collision
> OR truck, collision AND NOT truck."

> "The only proximity operator recognized by this search engine is w/n, which
> finds the keywords within n terms from another (w/n). For instance, the query
> accident w/3 pedestrian will find judgments containing the word \"accident\"
> separated by three words or less from \"pedestrian\"."

> "There will be maximum of 50 results displayed on the page at one time."

The prototype's bccourts writer follows those rules: no parentheses, a space
means a phrase, `w/n` for proximity, `*` for wildcards, and `AND NOT` for
exclusion.

### robots.txt and indexing

`robots.txt` (fetched 6 Dec 2026) includes:

> `Disallow:/supreme_court/Recent_Judgments.aspx`
>
> `Disallow:/Court_of_Appeal/Recent_Judgments.aspx`

It does **not** list `/search_judgments.aspx`, but `robots.txt` is not a grant of
permission.

The Court's About Judgments page says:

> "Search Engine Indexing The policy of the Court is to block search engines such
> as Google from indexing the judgment database. However, reasons for judgment
> are sometimes republished by third parties (e.g., other websites) where such
> indexing is allowed."

### Terms of use

The website terms say:

> "No permission is required to use court decisions for a scholarly,
> journalistic, or government purpose, provided users exercise due diligence to
> ensure the accuracy and currency of any court decisions used, identify the
> Court by name as the source of any information that uses published court
> decisions, and do not suggest that court decisions have been used in
> affiliation with or with the endorsement of the Courts."

> "Permission is required to use published court decisions for a primarily
> commercial activity such as commercial redistribution of court decisions,
> developing and/or providing user-pay legal research tools or software, and/or
> developing and/or providing user-pay judgment analytics."

The terms do not state a numeric limit on automated searches. They also do not
grant permission for automated searching. Combined with the absence of an API,
the deliberate block on search-engine indexing, and the site's own instruction
to use the search form, the prototype does not auto-submit this form. It produces
a link to the judgment-search page and the query to paste into its **Full Text**
field. One tap opens the normal search page; the person performs the normal
search.

---

## 3. CanLII — tap-to-search link only; API not used

Links checked 6 Dec 2026:

- Terms of use: <https://www.canlii.org/en/info/terms.html> (page says
  "Last updated: 2026-06-03")
- `robots.txt`: <https://www.canlii.org/robots.txt>
- API documentation: <https://github.com/canlii/API_documentation/blob/master/EN.md>
- Search help: <https://www.canlii.org/info/search.html>

### Terms prohibit systematic/programmatic downloading

The preamble says:

> "The published documents are obtained directly from originating bodies such as
> courts, tribunals, official publishers and other providers, under arrangements
> that may limit CanLII's ability to redistribute them to third parties.
> Organizations and individuals seeking automated or large-scale retrieval of
> these documents should do so from the original sources or through other
> authorized channels."

Section 5.1 says:

> "Notwithstanding the reproduction rights granted in the preceding section, the
> following uses of the CanLII Websites are prohibited:
>
> ...
>
> 3. Systematic downloading of published documents, including via programmatic
> means such as, but not limited to, crawlers, plug-ins, extensions, connectors,
> bots, or, for greater certainty, the hiring of human resources used to manually
> download documents; and
>
> 4. Storing, reproducing, redistributing, or otherwise using published documents
> for purposes other than the User's legal research and the practice, study or
> teaching of law."

Section 5.2 says:

> "CanLII reserves the right to block, at its discretion and without prior notice,
> any User from accessing the CanLII Websites if the User misuses a website or
> uses it for illegal purposes."

### robots.txt

`robots.txt` (fetched 6 Dec 2026) ends with:

> `User-agent: *`
>
> `Disallow: /`

The named-bot sections also include:

> `Disallow: /en/search`
>
> `Disallow: /fr/search`
>
> `Disallow: /search`

### API: metadata only, no keyword search

The API documentation says:

> "CanLII maintains an API that allows authorized developers to programmatically
> access metadata about the CanLII collection."

> "The API is a read-only REST HTTP API. All request parameters are specified in
> the URLs used to make the calls. Information will be returned in the form of
> JSON structures."

Endpoints that exist (confirmed in the documentation):

| Endpoint family | What it does | Keyword search? |
| --- | --- | --- |
| `GET /v1/caseBrowse/{language}/` | Lists courts/tribunals and `databaseId`s | No |
| `GET /v1/caseBrowse/{language}/{databaseId}/` | Lists decisions in a database, with date filters | No |
| `GET /v1/caseBrowse/{language}/{databaseId}/{caseId}/` | Metadata for one decision | No |
| `GET /v1/caseCitator/en/{databaseId}/{caseId}/{metadataType}` | `citedCases`, `citingCases`, or `citedLegislations` | No |
| `GET /v1/legislationBrowse/{language}/` and sub-paths | Lists legislation/regulation databases and metadata | No |

The API documentation describes metadata such as title, citation, docket number,
decision date, keywords, and citation links. It does **not** document a
full-text or keyword-search endpoint. It also says:

> "In addition, transfers larger than 10MB are not supported."

The prototype therefore does not call the CanLII API. It produces a normal
one-tap CanLII search URL in the form used by CanLII itself:

`https://www.canlii.org/en/#search/type=decision&text=<encoded query>`

The search syntax the writer targets is from CanLII's Search Help:

> "`*` — Replaces zero, one or more characters at the end of a word."
>
> "`\" \"` — Groups words to form a phrase."
>
> "`/ n` — Retrieves documents containing the two terms placed within n terms of
> one another."
>
> "`/s` — Retrieves documents containing both terms in the same sentence."
>
> "`/p` — Retrieves documents containing both terms in the same paragraph."
>
> "`NOT`, `NON` or `–` — Retrieves only documents that do not contain the term
> that follows."
>
> "`AND` or `ET` — Retrieves documents that contain all the terms."

Source: <https://www.canlii.org/info/search.html>, checked 6 Dec 2026.

---

## What this prototype does not do

- It does not scrape a page.
- It does not download a judgment, a statute, or a CanLII document.
- It does not bypass a robots exclusion file, a block, or a rate limit.
- It does not send automated requests to bccourts.ca or CanLII.
- It does not reproduce full judgment text. A2AJ results are metadata, citation,
  snippet and URL only.
