#!/usr/bin/env python3
"""The night harvester: find new papers through free APIs and feed the library.

Plain Python 3, standard library only. It runs on Micah's phone in Termux
while the phone sleeps, plugged in, on Wi-Fi. It finds new papers through
free APIs, filters them with keywords only (no model reads anything), and
appends the survivors to:

    research/arxiv/2026/index.csv
    research/library/status.csv
    research/arxiv/2026/seen_ids.txt

The topic rules are the ones in ``research/arxiv/recon.py``: the library's
topics and the same keyword table. The arXiv parser is recon.py's own
parser, reused as it is.

Nothing here downloads a PDF, writes an email address into the repository,
or reads a key from anywhere but the environment.
"""

import argparse
import csv
import datetime as dt
import email.utils
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
for _extra in (REPO_ROOT / "research" / "arxiv", REPO_ROOT / "phone" / "llm"):
    if str(_extra) not in sys.path:
        sys.path.insert(0, str(_extra))

import recon  # noqa: E402

INDEX_REL = "research/arxiv/2026/index.csv"
STATUS_REL = "research/library/status.csv"
LEDGER_REL = "research/arxiv/2026/seen_ids.txt"
CHECKPOINT_NAME = "checkpoint.json"

INDEX_HEADER = list(recon.HEADER)
STATUS_HEADER = ["arxiv_id", "tier", "reason", "updated"]

MAX_NEW_PAPERS = 300
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
BATTERY_FLOOR = 30
NIGHT_START_HOUR = 1
NIGHT_END_HOUR = 6
DEFAULT_DAYS = 7
UNKNOWN_GUARD_TEXT = "battery/network unknown (Termux:API is not installed)"

ARXIV_PAGE_SIZE = 50
ARXIV_PAGES = 25
OPENALEX_PAGE_SIZE = 25
S2_LIMIT = 20
NIGHTLY_TOPIC_LIMIT = 7  # requests per API per night, the count before topics 8/9
S2_GAP = 1.0
S2_SHARED_GAP = 3.0
HOST_GAPS = {
    "export.arxiv.org": 3.0,
    "api.semanticscholar.org": 1.0,
    "api.openalex.org": 0.5,
    "huggingface.co": 0.5,
}
SOURCE_HOSTS = {
    "arxiv": "export.arxiv.org",
    "openalex": "api.openalex.org",
    "s2": "api.semanticscholar.org",
    "hf": "huggingface.co",
}
HOST_SOURCES = {host: source for source, host in SOURCE_HOSTS.items()}
RATE_LIMIT_CODES = (429, 503)
SERVER_CODES = (500, 502, 504)
MAX_RETRIES = 3
BACKOFF_SECONDS = (10.0, 30.0, 90.0)
SERVER_BACKOFF_SECONDS = (3.0, 6.0)
RETRY_AFTER_CAP = 120.0
PROJECT_URL = "https://github.com/someonee12345678-hue/Opencode-"
USER_AGENT = "opencode-night-harvester/1.0 (+%s)" % PROJECT_URL
DEFAULT_REPO = "someonee12345678-hue/Opencode-"
LOCAL_MODEL_URL = "http://127.0.0.1:8099"
LOCAL_MODEL_TIMEOUT = 60

LLM_BASE_URL = "http://127.0.0.1:8099"
LLM_HEALTH_TIMEOUT = 2.0
LLM_REQUEST_TIMEOUT = 30.0
SHORTLIST_TAG_LIMIT = 20


class HarvestError(RuntimeError):
    """Raised when a source cannot be reached or a command fails."""


class RateLimitedError(HarvestError):
    """Raised when a source stays rate-limited after all its retries."""

    def __init__(self, source, message):
        super().__init__(message)
        self.source = source


class HarvestStopped(HarvestError):
    """Raised when charging or Wi-Fi is no longer available."""

ARXIV_API = "https://export.arxiv.org/api/query"
OPENALEX_API = "https://api.openalex.org/works"
S2_API = "https://api.semanticscholar.org/graph/v1/paper/search"
HF_API = "https://huggingface.co/api/daily_papers"

SOURCES = ("arxiv", "openalex", "s2", "hf")
SOURCE_ALIASES = {
    "arxiv": "arxiv",
    "openalex": "openalex",
    "s2": "s2",
    "semanticscholar": "s2",
    "hf": "hf",
    "huggingface": "hf",
    "all": "all",
}

ARXIV_ID_RE = re.compile(r"\d{4}\.\d{4,5}")
ARXIV_URL_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", re.I)
ARXIV_DOI_RE = re.compile(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})", re.I)
DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.I)
WS_RE = re.compile(r"\s+")
NON_WORD_RE = re.compile(r"[^a-z0-9]+")


def normalize_doi(doi):
    """Return a DOI in one shape, or an empty string."""
    text = (doi or "").strip().lower()
    if not text:
        return ""
    return DOI_PREFIX_RE.sub("", text).strip()


def title_hash(title):
    """Return a stable hash of a title, ignoring case and punctuation."""
    text = NON_WORD_RE.sub(" ", (title or "").lower()).strip()
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def count_keyword(keyword, text):
    """Count a keyword in text, with a left word boundary only.

    This is recon.py's counting rule: "quantiz" matches "quantization",
    while "rag" does not match "storage" and "law" does not match "flaw".
    """
    return len(re.findall(r"(?<![a-z])" + re.escape(keyword), text))


def keyword_score(paper, topic):
    """Score a paper for one topic with keywords only. No model is involved."""
    title = (paper.get("title") or "").lower()
    abstract = (paper.get("abstract") or "").lower()
    total = 0
    for keyword in recon.SCORE_KEYWORDS.get(topic, []):
        total += 3 * count_keyword(keyword, title) + count_keyword(keyword, abstract)
    return total


def assign_topics(paper):
    """Return the library topics a paper belongs to, by keyword only."""
    return sorted(topic for topic in recon.TOPICS if keyword_score(paper, topic) > 0)


def paper_keys(paper):
    """Return the de-duplication keys of a paper: arXiv ID, DOI and title."""
    keys = []
    if paper.get("arxiv_id"):
        keys.append("arxiv:" + paper["arxiv_id"])
    doi = normalize_doi(paper.get("doi"))
    if doi:
        keys.append("doi:" + doi)
    keys.append("title:" + title_hash(paper.get("title")))
    return keys


def seen_keys(text):
    """Read the seen ledger and return every key in it."""
    keys = set()
    for line in (text or "").splitlines():
        for part in line.split():
            if part:
                keys.add(part)
    return keys


def _openalex_arxiv_id(work):
    """Return the arXiv ID of an OpenAlex work, or an empty string."""
    for value in (work.get("doi"), (work.get("ids") or {}).get("doi")):
        match = ARXIV_DOI_RE.search(normalize_doi(value))
        if match:
            return match.group(1)
    locations = list(work.get("locations") or [])
    primary = work.get("primary_location")
    if primary:
        locations.append(primary)
    for location in locations:
        location = location or {}
        url = "%s %s" % (
            location.get("landing_page_url") or "",
            location.get("pdf_url") or "",
        )
        match = ARXIV_URL_RE.search(url)
        if match:
            return match.group(1)
    return ""


def _openalex_abstract(inverted_index):
    """Turn an OpenAlex inverted abstract index back into plain text."""
    if not isinstance(inverted_index, dict):
        return ""
    words = []
    for word, places in inverted_index.items():
        for place in places or []:
            try:
                words.append((int(place), word))
            except (TypeError, ValueError):
                continue
    words.sort()
    return " ".join(word for _position, word in words)


def parse_arxiv(raw):
    """Parse an arXiv Atom feed into papers. recon.py's parser does the work."""
    entries, _total = recon.parse_feed(raw)
    papers = []
    for entry in entries:
        arxiv_id = entry.get("arxiv_id") or ""
        papers.append(
            {
                "arxiv_id": arxiv_id,
                "date": entry.get("date") or "",
                "title": entry.get("title") or "",
                "first_author": entry.get("first_author") or "",
                "categories": entry.get("categories") or "",
                "topics": [],
                "link": entry.get("link") or "",
                "github_links": entry.get("github_links") or "",
                "abstract": entry.get("abstract") or "",
                "doi": normalize_doi("10.48550/arXiv." + arxiv_id),
                "source": "arxiv",
            }
        )
    return papers


def parse_openalex(payload):
    """Parse an OpenAlex works response into papers."""
    results = payload.get("results") if isinstance(payload, dict) else None
    papers = []
    for work in results or []:
        work = work or {}
        arxiv_id = _openalex_arxiv_id(work)
        doi = normalize_doi(work.get("doi"))
        authors = []
        for authorship in work.get("authorships") or []:
            name = ((authorship or {}).get("author") or {}).get("display_name")
            if name:
                authors.append(str(name))
        if arxiv_id:
            link = "https://arxiv.org/abs/" + arxiv_id
        elif doi:
            link = "https://doi.org/" + doi
        else:
            link = work.get("id") or ""
        papers.append(
            {
                "arxiv_id": arxiv_id,
                "date": work.get("publication_date") or "",
                "title": work.get("title") or "",
                "first_author": authors[0] if authors else "",
                "categories": "",
                "topics": [],
                "link": link,
                "github_links": "",
                "abstract": _openalex_abstract(work.get("abstract_inverted_index")),
                "doi": doi,
                "source": "openalex",
            }
        )
    return papers


def parse_semanticscholar(payload):
    """Parse a Semantic Scholar paper search response into papers."""
    data = payload.get("data") if isinstance(payload, dict) else None
    papers = []
    for item in data or []:
        item = item or {}
        external = item.get("externalIds") or {}
        raw_id = str(external.get("ArXiv") or "").strip()
        raw_id = re.sub(r"v\d+$", "", raw_id)
        arxiv_id = raw_id if ARXIV_ID_RE.fullmatch(raw_id) else ""
        doi = normalize_doi(external.get("DOI"))
        authors = []
        for author in item.get("authors") or []:
            name = (author or {}).get("name")
            if name:
                authors.append(str(name))
        if arxiv_id:
            link = "https://arxiv.org/abs/" + arxiv_id
        elif doi:
            link = "https://doi.org/" + doi
        else:
            link = ""
        papers.append(
            {
                "arxiv_id": arxiv_id,
                "date": item.get("publicationDate") or "",
                "title": item.get("title") or "",
                "first_author": authors[0] if authors else "",
                "categories": "",
                "topics": [],
                "link": link,
                "github_links": "",
                "abstract": item.get("abstract") or "",
                "doi": doi,
                "source": "s2",
            }
        )
    return papers


def parse_hf_daily(payload):
    """Parse the Hugging Face daily papers board into papers."""
    papers = []
    for item in payload or []:
        item = item or {}
        paper = item.get("paper") or {}
        raw_id = str(paper.get("id") or "")
        match = ARXIV_ID_RE.search(raw_id)
        if not match:
            continue
        arxiv_id = match.group(0)
        authors = []
        for author in paper.get("authors") or []:
            name = (author or {}).get("name")
            if name:
                authors.append(str(name))
        github = paper.get("githubRepo") or ""
        papers.append(
            {
                "arxiv_id": arxiv_id,
                "date": (paper.get("publishedAt") or "")[:10],
                "title": paper.get("title") or "",
                "first_author": authors[0] if authors else "",
                "categories": "",
                "topics": [],
                "link": "https://arxiv.org/abs/" + arxiv_id,
                "github_links": ("https://github.com/" + github) if github else "",
                "abstract": paper.get("summary") or "",
                "doi": normalize_doi("10.48550/arXiv." + arxiv_id),
                "source": "hf",
            }
        )
    return papers


class Filter:
    """Keeps the papers the library wants and counts everything it drops."""

    def __init__(self, today, days=7, seen=None, known_ids=None, limit=300):
        self.today = today
        self.days = max(1, int(days))
        self.seen = set(seen or ())
        self.known_ids = set(known_ids or ())
        self.limit = int(limit)
        self.kept = 0
        self.reasons = {}

    def start_date(self):
        return self.today - dt.timedelta(days=self.days - 1)

    def in_window(self, date_text):
        try:
            date = dt.date.fromisoformat((date_text or "")[:10])
        except ValueError:
            return False
        return self.start_date() <= date <= self.today + dt.timedelta(days=1)

    def skip(self, reason):
        self.reasons[reason] = self.reasons.get(reason, 0) + 1

    def check(self, paper):
        """Return (paper, reason). The paper is None when it is dropped."""
        if self.kept >= self.limit:
            self.skip("cap reached")
            return None, "cap reached"
        arxiv_id = paper.get("arxiv_id") or ""
        if not ARXIV_ID_RE.fullmatch(arxiv_id):
            self.skip("no arXiv ID")
            return None, "no arXiv ID"
        if not self.in_window(paper.get("date")):
            self.skip("outside the date window")
            return None, "outside the date window"
        keys = paper_keys(paper)
        if arxiv_id in self.known_ids or any(key in self.seen for key in keys):
            self.skip("already seen")
            return None, "already seen"
        topics = assign_topics(paper)
        if not topics:
            self.skip("no topic match")
            return None, "no topic match"
        paper["topics"] = topics
        self.kept += 1
        self.seen.update(keys)
        self.known_ids.add(arxiv_id)
        return paper, ""


def _nth_weekday(year, month, weekday, number):
    """Return the day of the month of the n-th weekday (weekday: Monday is 0)."""
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return 1 + offset + 7 * (number - 1)


def manual_vancouver_offset(moment):
    """Return America/Vancouver's UTC offset in hours, by its own rule.

    Daylight time runs from 02:00 on the second Sunday in March to 02:00 on
    the first Sunday in November, which is 10:00 UTC to 09:00 UTC.
    """
    moment = moment.astimezone(dt.timezone.utc)
    year = moment.year
    start = dt.datetime(
        year, 3, _nth_weekday(year, 3, 6, 2), 10, 0, tzinfo=dt.timezone.utc
    )
    end = dt.datetime(
        year, 11, _nth_weekday(year, 11, 6, 1), 9, 0, tzinfo=dt.timezone.utc
    )
    return -7 if start <= moment < end else -8


def vancouver_offset(moment):
    """Return America/Vancouver's UTC offset in hours for that moment.

    The rule is worked out here instead of read from a timezone database, so
    the phone needs no extra package and the answer is the same everywhere.
    """
    return manual_vancouver_offset(moment)


def local_now(moment=None):
    """Return the time in America/Vancouver, with no timezone attached."""
    moment = moment or dt.datetime.now(dt.timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    offset = vancouver_offset(moment)
    return (moment + dt.timedelta(hours=offset)).replace(tzinfo=None)


def in_night_window(moment=None):
    """True between 01:00 and 06:00 in America/Vancouver."""
    hour = local_now(moment).hour
    return NIGHT_START_HOUR <= hour < NIGHT_END_HOUR


def night_name(moment=None):
    """Return the Vancouver date of the night, as 2026-12-06."""
    return local_now(moment).date().isoformat()


def read_battery():
    """Return the battery readings, or unknown ones when Termux:API is absent."""
    unknown = {"percent": None, "charging": None, "source": "unknown"}
    try:
        import bench
    except Exception:
        return unknown
    try:
        state = bench.battery_state()
    except Exception:
        return unknown
    if not isinstance(state, dict):
        return unknown
    return {
        "percent": state.get("percent"),
        "charging": state.get("charging"),
        "source": state.get("source") or "unknown",
    }


def read_network():
    """Return "wifi", "mobile" or "unknown" for the phone's network."""
    try:
        import bench
    except Exception:
        return "unknown"
    try:
        network = bench.network_type()
    except Exception:
        return "unknown"
    return network if network in ("wifi", "mobile") else "unknown"


def battery_stop_reason(battery):
    """Return why the run must stop for the battery, or None."""
    percent = (battery or {}).get("percent")
    if percent is None:
        return None
    if (battery or {}).get("charging") is True:
        return None
    if percent < BATTERY_FLOOR:
        return "the battery is at %d%% and the phone is not charging" % percent
    return None


def guard_line(battery, network):
    """Return the summary line about the battery and the network."""
    battery = battery or {}
    percent = battery.get("percent")
    charging = battery.get("charging")
    network_text = network if network and network != "unknown" else "unknown"
    if percent is None and charging is None:
        return "%s; network: %s" % (UNKNOWN_GUARD_TEXT, network_text)
    percent_text = "%d%%" % percent if percent is not None else "unknown"
    if charging is True:
        charging_text = "charging"
    elif charging is False:
        charging_text = "not charging"
    else:
        charging_text = "charging unknown"
    return "Battery: %s, %s; network: %s" % (percent_text, charging_text, network_text)


def guard_stop_reason(moment, battery, force=False, network=None):
    """Return why the run must not start, or None when it may go ahead."""
    if (battery or {}).get("charging") is not True:
        return "the phone is not charging"
    if network != "wifi":
        return "the phone is not on Wi-Fi"
    return None


class ByteBudget:
    """Caps how much one night may download."""

    def __init__(self, limit=MAX_DOWNLOAD_BYTES):
        self.limit = int(limit)
        self.used = 0

    def add(self, count):
        self.used += int(count)
        return self.used

    def room(self):
        return max(0, self.limit - self.used)

    def exhausted(self):
        return self.used >= self.limit


def fresh_state(night):
    """Return an empty checkpoint state for a night."""
    return {
        "night": night,
        "sources": {},
        "papers": [],
        "bytes": 0,
        "kept": 0,
        "phrase_index": 0,
    }


def default_checkpoint_path():
    """Return the checkpoint file the phone keeps between runs."""
    return Path.home() / ".harvest" / CHECKPOINT_NAME


def load_checkpoint(path):
    """Read the checkpoint file, or return an empty state when it is unusable."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError:
        return fresh_state("")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return fresh_state("")
    if not isinstance(data, dict):
        return fresh_state("")
    state = fresh_state(str(data.get("night") or ""))
    if isinstance(data.get("sources"), dict):
        state["sources"] = data["sources"]
    if isinstance(data.get("papers"), list):
        state["papers"] = data["papers"]
    try:
        state["bytes"] = int(data.get("bytes") or 0)
        state["kept"] = int(data.get("kept") or 0)
        state["phrase_index"] = int(data.get("phrase_index") or 0)
    except (TypeError, ValueError):
        state["bytes"] = 0
        state["kept"] = 0
        state["phrase_index"] = 0
    return state


def save_checkpoint(path, state):
    """Write the checkpoint file atomically, so a cut-off run keeps its place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temporary, path)


def resume_state(state, night):
    """Return the state to carry on with, for the night in question.

    A run that is restarted in the same night keeps its place and the phrase
    it started with. A new night starts with the next phrase in each topic's
    list, so the search wording changes from night to night.
    """
    if (state or {}).get("night") == night:
        return state
    previous = int((state or {}).get("phrase_index") or 0)
    started = bool((state or {}).get("night"))
    resumed = fresh_state(night)
    resumed["phrase_index"] = previous + 1 if started else 0
    return resumed


def source_of_host(host):
    """Return the source name of a host, or the host itself."""
    return HOST_SOURCES.get(host, host)


def user_agent(mailto=""):
    """Return the User-Agent, with the contact address only when there is one."""
    if not mailto:
        return USER_AGENT
    return "%s; mailto:%s" % (USER_AGENT, mailto)


def _utc_now():
    """Return the current time in UTC."""
    return dt.datetime.now(dt.timezone.utc)


def retry_after_seconds(headers, now=None):
    """Return the wait the Retry-After header asks for, or None.

    The header is either a number of seconds or an HTTP date. A date in the
    past asks for no wait at all.
    """
    value = headers.get("Retry-After") if headers else None
    if value is None:
        return None
    text = str(value).strip()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        stamp = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if stamp is None:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=dt.timezone.utc)
    moment = now or _utc_now()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    return max(0.0, (stamp - moment).total_seconds())


class Fetcher:
    """Fetches URLs politely, counts the bytes and keeps the hosts apart."""

    def __init__(
        self,
        sleeper=time.sleep,
        clock=time.monotonic,
        budget=None,
        opener=None,
        now=None,
    ):
        self.sleeper = sleeper
        self.clock = clock
        self.budget = budget if budget is not None else ByteBudget()
        self.opener = opener or urllib.request.urlopen
        self.now = now or _utc_now
        self.requests = 0
        self.gaps = dict(HOST_GAPS)
        self.rate_limited = set()
        self._last = {}
        self.stop_check = None

    def _check_stop(self):
        if self.stop_check is None:
            return
        reason = self.stop_check()
        if reason:
            raise HarvestStopped(reason)

    def _sleep(self, seconds):
        if self.stop_check is None:
            self.sleeper(seconds)
            return
        remaining = seconds
        while remaining > 0:
            self._check_stop()
            interval = min(1.0, remaining)
            self.sleeper(interval)
            remaining -= interval
        self._check_stop()

    def set_gap(self, host, seconds):
        """Set the wait between two requests to one host."""
        self.gaps[host] = float(seconds)

    def _wait(self, host):
        gap = self.gaps.get(host, 0.0)
        if gap <= 0:
            return
        last = self._last.get(host)
        if last is None:
            self._sleep(gap)
            return
        wait = gap - (self.clock() - last)
        if wait > 0:
            self._sleep(wait)

    def _retry_delay(self, error, attempt):
        """Return the wait before the next try: the header, or the backoff."""
        delay = retry_after_seconds(error.headers, self.now())
        if delay is None:
            return BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]
        return min(delay, RETRY_AFTER_CAP)

    def get(self, url, headers=None):
        """Return the bytes at a URL, or raise HarvestError."""
        self._check_stop()
        host = urllib.parse.urlparse(url).netloc
        source = source_of_host(host)
        if source in self.rate_limited:
            raise RateLimitedError(
                source, "%s is rate-limited for the rest of this run" % source
            )
        request_headers = {"User-Agent": USER_AGENT}
        request_headers.update(headers or {})
        for attempt in range(MAX_RETRIES + 1):
            self._wait(host)
            self._check_stop()
            request = urllib.request.Request(url, headers=request_headers)
            try:
                with self.opener(request, timeout=60) as response:
                    raw = response.read()
                self.requests += 1
                self._last[host] = self.clock()
                self.budget.add(len(raw))
                self._check_stop()
                return raw
            except urllib.error.HTTPError as error:
                self._last[host] = self.clock()
                error.close()
                if error.code in RATE_LIMIT_CODES:
                    if attempt < MAX_RETRIES:
                        self._sleep(self._retry_delay(error, attempt))
                        continue
                    self.rate_limited.add(source)
                    raise RateLimitedError(
                        source,
                        "%s returned HTTP %s and stays rate-limited"
                        % (host, error.code),
                    )
                if error.code in SERVER_CODES and attempt < len(SERVER_BACKOFF_SECONDS):
                    self._sleep(SERVER_BACKOFF_SECONDS[attempt])
                    continue
                raise HarvestError("%s returned HTTP %s" % (host, error.code))
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                self._last[host] = self.clock()
                if attempt < len(SERVER_BACKOFF_SECONDS):
                    self.sleeper(SERVER_BACKOFF_SECONDS[attempt])
                    continue
                raise HarvestError(
                    "%s could not be reached (%s)" % (host, type(error).__name__)
                )
        raise HarvestError("%s could not be reached" % host)


def nightly_topics(phrase_index=0, limit=NIGHTLY_TOPIC_LIMIT):
    """Return the topics to ask OpenAlex and Semantic Scholar about tonight.

    Adding topics must not add requests, so at most ``limit`` topics are asked
    each night. Topics 8 and 9 are asked every night so their first phrase goes
    out first and each night advances it. The remaining slots rotate through
    the original topics with ``phrase_index``, so every one is reached again
    within a week.
    """
    newest = [topic for topic in sorted(recon.TOPICS) if topic > 7]
    core = [topic for topic in sorted(recon.TOPICS) if topic <= 7]
    slots = max(0, limit - len(newest))
    if len(core) <= slots:
        return newest + core
    start = int(phrase_index) % len(core)
    rotated = [core[(start + offset) % len(core)] for offset in range(slots)]
    return newest + rotated


def topic_phrase(topic, phrase_index=0):
    """Return one search phrase of a topic, without the quote marks.

    The phrases are used in order: each night's phrase_index picks the next
    one, wrapping around when the list is exhausted.
    """
    phrases = recon.TOPICS.get(topic, {}).get("phrases") or []
    if not phrases:
        return ""
    index = int(phrase_index) % len(phrases)
    return str(phrases[index]).strip().strip('"')


def topic_query(topic, source, phrase_index=0):
    """Return the phrase to ask a source for."""
    phrase = topic_phrase(topic, phrase_index)
    if source in ("openalex", "s2"):
        return phrase.replace("-", " ")
    return phrase


def arxiv_url(start_date, end_date, start=0, page_size=ARXIV_PAGE_SIZE):
    """Return the arXiv API URL for one page of the date window."""
    query = "%s AND submittedDate:[%s TO %s]" % (
        recon.CAT_QUERY,
        start_date.strftime("%Y%m%d") + "0000",
        end_date.strftime("%Y%m%d") + "2359",
    )
    return ARXIV_API + "?" + urllib.parse.urlencode(
        {
            "search_query": query,
            "start": start,
            "max_results": page_size,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )


def openalex_url(topic, start_date, end_date, mailto="", page_size=OPENALEX_PAGE_SIZE,
                 phrase_index=0):
    """Return the OpenAlex URL for one topic and the date window."""
    filters = [
        "from_publication_date:%s" % start_date.isoformat(),
        "to_publication_date:%s" % end_date.isoformat(),
        "title_and_abstract.search:%s" % topic_query(topic, "openalex", phrase_index),
    ]
    params = {
        "filter": ",".join(filters),
        "per-page": page_size,
        "page": 1,
        "sort": "publication_date:desc",
    }
    if mailto:
        params["mailto"] = mailto
    return OPENALEX_API + "?" + urllib.parse.urlencode(params)


def s2_url(topic, limit=S2_LIMIT, phrase_index=0):
    """Return the Semantic Scholar URL for one topic."""
    params = {
        "query": topic_query(topic, "s2", phrase_index),
        "fields": "title,abstract,authors,externalIds,publicationDate,venue",
        "limit": limit,
        "offset": 0,
    }
    return S2_API + "?" + urllib.parse.urlencode(params)


def hf_url():
    """Return the Hugging Face daily papers URL."""
    return HF_API


def _decode_json(raw, source):
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise HarvestError("%s did not answer with JSON: %s" % (source, error))


def collect_source(
    fetcher,
    source,
    start_date,
    end_date,
    mailto="",
    s2_key="",
    max_pages=ARXIV_PAGES,
    phrase_index=0,
):
    """Fetch one source and return its papers.

    A source that goes rate-limited stops there. The papers it gave before
    that are kept, and the other sources carry on. ``max_pages`` caps how
    many arXiv result pages are fetched, for a short test run.
    ``phrase_index`` picks which phrase of each topic is sent, so the wording
    changes from night to night without adding requests. It also rotates the
    topics: OpenAlex and Semantic Scholar get at most
    ``NIGHTLY_TOPIC_LIMIT`` topics a night, the same count as before topics
    8 and 9 were added.
    """
    papers = []
    try:
        if source == "arxiv":
            headers = {"User-Agent": user_agent(mailto)}
            for page in range(max_pages):
                url = arxiv_url(start_date, end_date, start=page * ARXIV_PAGE_SIZE)
                raw = fetcher.get(url, headers=headers)
                entries = parse_arxiv(raw)
                papers.extend(entries)
                if len(entries) < ARXIV_PAGE_SIZE:
                    break
            return papers
        if source == "openalex":
            for topic in nightly_topics(phrase_index):
                url = openalex_url(
                    topic, start_date, end_date, mailto, phrase_index=phrase_index
                )
                raw = fetcher.get(url)
                papers.extend(parse_openalex(_decode_json(raw, source)))
            return papers
        if source == "s2":
            fetcher.set_gap(SOURCE_HOSTS["s2"], S2_GAP if s2_key else S2_SHARED_GAP)
            headers = {"x-api-key": s2_key} if s2_key else None
            for topic in nightly_topics(phrase_index):
                url = s2_url(topic, phrase_index=phrase_index)
                raw = fetcher.get(url, headers=headers)
                papers.extend(parse_semanticscholar(_decode_json(raw, source)))
            return papers
        if source == "hf":
            raw = fetcher.get(hf_url())
            return parse_hf_daily(_decode_json(raw, source))
        raise HarvestError("unknown source: %s" % source)
    except RateLimitedError:
        return papers


def collect_papers(
    fetcher,
    sources,
    window,
    mailto="",
    s2_key="",
    on_source=None,
    max_pages=ARXIV_PAGES,
    phrase_index=0,
):
    """Fetch every source and return (papers, errors, by_source).

    One source failing does not stop the others; the failure is returned in
    the errors list instead. A source that stays rate-limited is left for
    the rest of the run and is not an error. ``max_pages`` is passed to
    arXiv only. ``phrase_index`` chooses the phrase sent to OpenAlex and
    Semantic Scholar for each topic and rotates which topics are asked, so
    the nightly request count stays at ``NIGHTLY_TOPIC_LIMIT``.
    """
    start_date, end_date = window
    papers = []
    errors = []
    by_source = {}
    for source in sources:
        if fetcher.budget.exhausted():
            errors.append("%s: the night's download cap was reached" % source)
            by_source[source] = []
            continue
        if source in fetcher.rate_limited:
            by_source[source] = []
            continue
        try:
            found = collect_source(
                fetcher,
                source,
                start_date,
                end_date,
                mailto,
                s2_key,
                max_pages=max_pages,
                phrase_index=phrase_index,
            )
        except RateLimitedError:
            by_source[source] = []
            continue
        except HarvestStopped:
            raise
        except HarvestError as error:
            errors.append("%s: %s" % (source, error))
            by_source[source] = []
            continue
        papers.extend(found)
        by_source[source] = found
        if on_source is not None:
            on_source(source, found)
    return papers, errors, by_source


def index_row(paper):
    """Return one row for research/arxiv/2026/index.csv."""
    return [
        paper.get("arxiv_id", ""),
        paper.get("date", ""),
        paper.get("title", ""),
        paper.get("first_author", ""),
        paper.get("categories", ""),
        ";".join(str(topic) for topic in paper.get("topics") or []),
        paper.get("link", ""),
        paper.get("github_links", ""),
        paper.get("abstract", ""),
    ]


def status_row(paper, updated):
    """Return one row for research/library/status.csv, at tier unread."""
    return [paper.get("arxiv_id", ""), "unread", "", updated]


def _append_csv(path, rows):
    """Append rows to a CSV file, leaving the rows already there alone."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    needs_newline = False
    if path.exists() and path.stat().st_size:
        with open(path, "rb") as handle:
            handle.seek(-1, os.SEEK_END)
            needs_newline = handle.read(1) != b"\n"
    with open(path, "a", newline="", encoding="utf-8") as handle:
        if needs_newline:
            handle.write("\n")
        writer = csv.writer(handle)
        for row in rows:
            writer.writerow(row)


def append_index_rows(path, papers):
    """Append new papers to the arXiv index."""
    _append_csv(path, [index_row(paper) for paper in papers])


def append_status_rows(path, papers, updated):
    """Append new papers to the library status ledger, at tier unread."""
    _append_csv(path, [status_row(paper, updated) for paper in papers])


def append_ledger(path, papers):
    """Append the papers to the seen ledger, one line per paper."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        for paper in papers:
            handle.write(" ".join(paper_keys(paper)) + "\n")


def read_index_ids(path):
    """Return the arXiv IDs already in the library's index."""
    path = Path(path)
    ids = set()
    if not path.exists():
        return ids
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            arxiv_id = (row.get("arxiv_id") or "").strip()
            if arxiv_id:
                ids.add(arxiv_id)
    return ids


def read_library_state(root):
    """Return the seen keys and the arXiv IDs the library already holds."""
    root = Path(root)
    seen = set()
    ledger = root / LEDGER_REL
    if ledger.exists():
        seen = seen_keys(ledger.read_text(encoding="utf-8"))
    return seen, read_index_ids(root / INDEX_REL)


def apply_rows(root, papers, updated):
    """Write the new papers into the library files. Papers already there are skipped."""
    root = Path(root)
    existing = read_index_ids(root / INDEX_REL)
    fresh = [paper for paper in papers if paper.get("arxiv_id") not in existing]
    if not fresh:
        return []
    append_index_rows(root / INDEX_REL, fresh)
    append_status_rows(root / STATUS_REL, fresh, updated)
    append_ledger(root / LEDGER_REL, fresh)
    return fresh


def _format_counts(counts, order=None, separator=" "):
    if not counts:
        return "none"
    keys = list(order) if order else sorted(counts)
    parts = []
    for key in keys:
        if key in counts:
            parts.append("%s%s%d" % (key, separator, counts[key]))
    for key in sorted(counts):
        if order and key not in order:
            parts.append("%s%s%d" % (key, separator, counts[key]))
    return ", ".join(parts)


def summary_lines(result):
    """Return the morning summary, as the lines of the pull request body."""
    lines = ["Night harvest %s (America/Vancouver)" % result.get("night", ""), ""]
    if result.get("stopped"):
        lines.append("Stopped: %s" % result["stopped"])
        lines.append("")
    lines.append("New papers: %d" % int(result.get("new_papers") or 0))
    lines.append(
        "By source: %s"
        % _format_counts(result.get("counts_by_source") or {}, order=list(SOURCES))
    )
    lines.append(
        "By topic: %s" % _format_counts(result.get("counts_by_topic") or {}, separator=": ")
    )
    skipped = result.get("skipped") or {}
    total_skipped = sum(skipped.values())
    detail = ", ".join(
        "%s %d" % (reason, count) for reason, count in sorted(skipped.items())
    )
    lines.append("Skipped: %d (%s)" % (total_skipped, detail or "none"))
    rate_limited = result.get("rate_limited") or []
    if rate_limited:
        lines.append("Rate-limited: %s" % ", ".join(rate_limited))
    else:
        lines.append("Rate-limited: none")
    for note in result.get("notes") or []:
        lines.append(note)
    errors = result.get("errors") or []
    if errors:
        lines.append("Errors:")
        for error in errors:
            lines.append("- %s" % error)
    else:
        lines.append("Errors: none")
    suggested = result.get("suggested_topics") or {}
    if suggested:
        pairs = []
        for arxiv_id in sorted(suggested):
            topic = suggested[arxiv_id]
            name = recon.TOPICS.get(topic, {}).get("name", "")
            suffix = " (%s)" % name if name else ""
            pairs.append("%s -> %s%s" % (arxiv_id, topic, suffix))
        lines.append("Suggested topics (local model): " + ", ".join(pairs))
    lines.append(
        guard_line(result.get("battery") or {}, result.get("network") or "unknown")
    )
    used = int(result.get("bytes") or 0)
    lines.append(
        "Downloaded: %.1f MB of %.1f MB"
        % (used / (1024 * 1024), MAX_DOWNLOAD_BYTES / (1024 * 1024))
    )
    if result.get("pull_request"):
        lines.append("Pull request: %s" % result["pull_request"])
    return lines


def summary_text(result):
    """Return the morning summary as one piece of text."""
    return "\n".join(summary_lines(result))


def resolve_sources(name):
    """Return the source names a --source value stands for."""
    key = (name or "all").strip().lower()
    if key not in SOURCE_ALIASES:
        raise ValueError("unknown source: %s" % name)
    if key == "all":
        return list(SOURCES)
    return [SOURCE_ALIASES[key]]


def topic_menu():
    """Return the library's topic numbers and names, for the local model."""
    return "; ".join(
        "%d=%s" % (number, recon.TOPICS[number]["name"])
        for number in sorted(recon.TOPICS)
    )


def topic_number(text):
    """Return the first topic number in a model answer, or None."""
    match = re.search(r"\b(\d+)\b", text or "")
    if not match:
        return None
    number = int(match.group(1))
    return number if 1 <= number <= len(recon.TOPICS) else None


class LocalTagger:
    """Ask the optional local llama server for a shortlist topic suggestion.

    The server belongs to ``phone/llm`` and listens on 127.0.0.1:8099. If it
    is not running, or it answers slowly or badly, the harvest simply skips
    the suggestions and carries on.
    """

    def __init__(
        self,
        base_url=LLM_BASE_URL,
        opener=None,
        health_timeout=LLM_HEALTH_TIMEOUT,
        request_timeout=LLM_REQUEST_TIMEOUT,
    ):
        self.base_url = (base_url or LLM_BASE_URL).rstrip("/")
        self.opener = opener or urllib.request.urlopen
        self.health_timeout = health_timeout
        self.request_timeout = request_timeout

    def available(self):
        """True when the local server answers its health check."""
        try:
            with self.opener(
                self.base_url + "/health", timeout=self.health_timeout
            ) as response:
                return getattr(response, "status", 200) == 200
        except Exception:
            return False

    def suggest(self, paper):
        """Return a topic number for the library, or None."""
        messages = [
            {
                "role": "system",
                "content": "You sort AI papers into one topic. Answer with the topic number only.",
            },
            {
                "role": "user",
                "content": "Topics: %s\nTitle: %s\nAbstract: %s\n"
                "Answer with the topic number listed above."
                % (
                    topic_menu(),
                    paper.get("title") or "",
                    (paper.get("abstract") or "")[:1500],
                ),
            },
        ]
        body = json.dumps(
            {
                "model": "local",
                "messages": messages,
                "temperature": 0.0,
                "max_tokens": 8,
                "chat_template_kwargs": {"enable_thinking": False},
                "reasoning_format": "none",
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + "/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with self.opener(request, timeout=self.request_timeout) as response:
            payload = json.load(response)
        choices = payload.get("choices") or []
        if not choices:
            return None
        message = (choices[0] or {}).get("message") or {}
        return topic_number(message.get("content") or "")


def tag_shortlist(papers, tagger=None, limit=SHORTLIST_TAG_LIMIT):
    """Add a suggested topic to the shortlist, when the local model is there.

    Papers already tagged are left alone. Any problem with the server stops
    the tagging and returns what was done so far; it never stops the harvest.
    """
    tagger = tagger if tagger is not None else LocalTagger()
    try:
        if not tagger.available():
            return 0
    except Exception:
        return 0
    tagged = 0
    for paper in papers:
        if tagged >= max(0, int(limit)):
            break
        if paper.get("suggested_topic"):
            continue
        try:
            topic = tagger.suggest(paper)
        except Exception:
            break
        if isinstance(topic, int) and 1 <= topic <= len(recon.TOPICS):
            paper["suggested_topic"] = topic
            tagged += 1
    return tagged


def harvest_night(args, fetcher=None, battery=None, network=None, now=None, tagger=None):
    """Fetch and filter one night. Returns (result, papers to add)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    night = args.date or night_name(now)
    root = Path(args.repo_root)
    battery = read_battery() if battery is None else battery
    network = read_network() if network is None else network
    result = {
        "night": night,
        "dry_run": bool(args.dry_run),
        "new_papers": 0,
        "counts_by_source": {},
        "counts_by_topic": {},
        "skipped": {},
        "errors": [],
        "rate_limited": [],
        "notes": [],
        "bytes": 0,
        "battery": battery,
        "network": network,
        "stopped": None,
        "night_window": in_night_window(now),
        "pull_request": "",
    }

    reason = guard_stop_reason(
        now, battery, force=args.force or args.dry_run, network=network
    )
    if reason:
        result["stopped"] = reason
        return result, []

    uses_default_fetcher = fetcher is None
    fetcher = fetcher if fetcher is not None else Fetcher()
    if uses_default_fetcher:
        fetcher.stop_check = lambda: guard_stop_reason(
            dt.datetime.now(dt.timezone.utc), read_battery(), network=read_network()
        )
    state = resume_state(load_checkpoint(args.checkpoint), night)
    done_sources = {
        name
        for name, info in (state.get("sources") or {}).items()
        if (info or {}).get("done")
    }
    resumed = []
    for name in done_sources:
        resumed.extend((state["sources"][name] or {}).get("papers") or [])

    today = dt.date.fromisoformat(night)
    start = today - dt.timedelta(days=max(1, args.days) - 1)
    sources = args.sources
    todo = [source for source in sources if source not in done_sources]

    def remember(source, found):
        state["sources"][source] = {"done": True, "papers": found}
        save_checkpoint(args.checkpoint, state)

    s2_key = os.environ.get("S2_API_KEY", "")
    try:
        papers, errors, by_source = collect_papers(
            fetcher,
            todo,
            (start, today),
            mailto=os.environ.get("HARVEST_MAILTO", ""),
            s2_key=s2_key,
            on_source=remember,
            max_pages=args.max_pages,
            phrase_index=state.get("phrase_index", 0),
        )
    except HarvestStopped as stopped:
        result["stopped"] = str(stopped)
        return result, []
    if uses_default_fetcher:
        try:
            fetcher._check_stop()
        except HarvestStopped as stopped:
            result["stopped"] = str(stopped)
            return result, []
    result["errors"].extend(errors)
    result["rate_limited"] = sorted(fetcher.rate_limited)
    if "s2" in todo and not s2_key:
        result["notes"].append("Semantic Scholar: no key: shared pool")
    result["bytes"] = fetcher.budget.used

    seen, known_ids = read_library_state(root)
    flt = Filter(
        today=today,
        days=args.days,
        seen=seen,
        known_ids=known_ids,
        limit=args.limit,
    )
    kept = []
    for paper in resumed + papers:
        kept_paper, _reason = flt.check(paper)
        if kept_paper:
            kept.append(kept_paper)

    try:
        tag_shortlist(kept, tagger=tagger)
    except Exception:
        pass

    if uses_default_fetcher:
        try:
            fetcher._check_stop()
        except HarvestStopped as stopped:
            result["stopped"] = str(stopped)
            return result, []

    counts_by_source = {}
    counts_by_topic = {}
    for paper in kept:
        source = paper.get("source") or "unknown"
        counts_by_source[source] = counts_by_source.get(source, 0) + 1
        for topic in paper.get("topics") or []:
            counts_by_topic[topic] = counts_by_topic.get(topic, 0) + 1
    result["new_papers"] = len(kept)
    result["counts_by_source"] = counts_by_source
    result["counts_by_topic"] = counts_by_topic
    result["skipped"] = dict(flt.reasons)
    result["fetched"] = {name: len(found) for name, found in by_source.items()}
    result["suggested_topics"] = {
        paper.get("arxiv_id"): paper["suggested_topic"]
        for paper in kept
        if paper.get("suggested_topic")
    }

    for source in todo:
        if source not in state["sources"]:
            state["sources"][source] = {"done": True, "papers": []}
    state["papers"] = kept
    state["kept"] = len(kept)
    state["bytes"] = fetcher.budget.used
    save_checkpoint(args.checkpoint, state)
    return result, kept


def run_command(args, cwd=None):
    """Run one command and return the completed process."""
    return subprocess.run(
        list(args),
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=False,
    )


def git(args, cwd, run=None):
    """Run one git command in a checkout, or raise HarvestError."""
    run = run or run_command
    result = run(["git"] + list(args), cwd=cwd)
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip().splitlines()
        raise HarvestError(
            "git %s failed: %s" % (args[0], message[0] if message else "unknown")
        )
    return result


def prepare_branch(repo_root, branch, run=None):
    """Make the harvest branch from the newest main, before anything is written."""
    root = Path(repo_root)
    git(["fetch", "origin"], root, run)
    git(["checkout", "main"], root, run)
    git(["merge", "--ff-only", "origin/main"], root, run)
    git(["checkout", "-B", branch, "origin/main"], root, run)


def pull_request_title(night, count):
    """Return the title of the harvest pull request."""
    return "Library: harvest %s (%d new papers)" % (night, count)


def open_pull_request(repo_root, repo, branch, title, body, run=None):
    """Commit the rows, push the branch and open one draft pull request."""
    run = run or run_command
    root = Path(repo_root)
    git(["add", "--", INDEX_REL, STATUS_REL, LEDGER_REL], root, run)
    git(["commit", "-m", title], root, run)
    git(["push", "--set-upstream", "origin", branch], root, run)
    created = run(
        [
            "gh",
            "pr",
            "create",
            "--draft",
            "--repo",
            repo,
            "--base",
            "main",
            "--head",
            branch,
            "--title",
            title,
            "--body",
            body,
        ],
        cwd=root,
    )
    if created.returncode != 0:
        message = (created.stderr or created.stdout or "").strip().splitlines()
        raise HarvestError(
            "could not open the pull request: %s"
            % (message[0] if message else "unknown")
        )
    lines = (created.stdout or "").strip().splitlines()
    return lines[-1] if lines else ""


def topic_list():
    """Return the library's topics as a list for a prompt."""
    return ", ".join(
        "%d: %s" % (topic, recon.TOPICS[topic]["name"]) for topic in sorted(recon.TOPICS)
    )


def parse_topic_answer(text):
    """Return the topic number in the local model's answer, or None."""
    cleaned = (text or "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(cleaned[start:end + 1])
        except ValueError:
            data = None
        if isinstance(data, dict):
            value = data.get("topic")
            if isinstance(value, bool):
                return None
            if isinstance(value, int):
                return value if 1 <= value <= len(recon.TOPICS) else None
            if isinstance(value, str) and value.strip().isdigit():
                number = int(value.strip())
                return number if 1 <= number <= len(recon.TOPICS) else None
    if cleaned.isdigit():
        number = int(cleaned)
        return number if 1 <= number <= len(recon.TOPICS) else None
    return None


class LocalTagger:
    """Asks the phone's local model for one topic for a paper.

    The server is the one from ``phone/llm``. When it is not running, or when
    it answers with something odd, the harvest simply carries on without a
    suggestion. The local model never decides what enters the library; the
    keyword filter does that.
    """

    def __init__(self, base_url=LOCAL_MODEL_URL, timeout=LOCAL_MODEL_TIMEOUT):
        self.base_url = base_url
        self.timeout = timeout

    def available(self):
        """True when the local model server answers."""
        try:
            with urllib.request.urlopen(
                self.base_url + "/health", timeout=2
            ) as response:
                return response.status == 200
        except Exception:
            return False

    def suggest(self, paper):
        """Return the topic the local model suggests, or None."""
        try:
            import bench
        except Exception:
            return None
        messages = [
            {
                "role": "system",
                "content": (
                    "You sort papers into one topic. You answer with one JSON "
                    "object and nothing else."
                ),
            },
            {
                "role": "user",
                "content": (
                    "/no_think\n"
                    "Topics: %s\n"
                    "Title: %s\n"
                    "Abstract: %s\n"
                    'Answer with JSON only: {"topic": <number>}'
                    % (
                        topic_list(),
                        paper.get("title") or "",
                        (paper.get("abstract") or "")[:1200],
                    )
                ),
            },
        ]
        try:
            response = bench.chat(
                self.base_url,
                messages,
                max_tokens=32,
                temperature=0.0,
                timeout=self.timeout,
            )
        except Exception:
            return None
        return parse_topic_answer(bench.answer_of(response))


def tag_shortlist(papers, tagger=None, limit=MAX_NEW_PAPERS):
    """Ask the local model for a topic for the shortlist.

    The shortlist is the papers that already passed the keyword filter. The
    suggestion is only a hint: it never changes what enters the library. A
    model that is not running, or that fails, is not waited for.
    """
    if tagger is None:
        return 0
    try:
        if not tagger.available():
            return 0
    except Exception:
        return 0
    count = 0
    for paper in papers:
        if count >= limit:
            break
        if "suggested_topic" in paper:
            continue
        try:
            topic = tagger.suggest(paper)
        except Exception:
            continue
        if isinstance(topic, bool) or not isinstance(topic, int):
            continue
        if not 1 <= topic <= len(recon.TOPICS):
            continue
        paper["suggested_topic"] = topic
        count += 1
    return count


def parse_args(argv=None):
    """Read the command line."""
    parser = argparse.ArgumentParser(
        description="Find new papers through free APIs and feed the research library."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="fetch and report, but change nothing",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=MAX_NEW_PAPERS,
        help="how many new papers to keep at most",
    )
    parser.add_argument(
        "--source",
        default="all",
        help="arxiv, openalex, s2, hf or all",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help="how many days back to look",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=ARXIV_PAGES,
        help="cap how many arXiv result pages to fetch (default %d)" % ARXIV_PAGES,
    )
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="the checkout")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="owner/name")
    parser.add_argument(
        "--checkpoint",
        default=None,
        help="the checkpoint file, default ~/.harvest/checkpoint.json",
    )
    parser.add_argument(
        "--branch",
        default=None,
        help="the branch to use, default harvest/<date>",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="the Vancouver date of the night, default today",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="legacy option; never bypasses charging or Wi-Fi requirements",
    )
    args = parser.parse_args(argv)
    try:
        args.sources = resolve_sources(args.source)
    except ValueError as error:
        parser.error(str(error))
    if args.checkpoint is None:
        args.checkpoint = str(default_checkpoint_path())
    if args.limit < 1:
        parser.error("--limit must be a positive number")
    if args.max_pages < 1:
        parser.error("--max-pages must be a positive number")
    return args


def main(argv=None):
    """Run one harvest session and print its summary."""
    args = parse_args(argv)
    result, papers = harvest_night(args)
    if papers and not args.dry_run:
        reason = guard_stop_reason(
            dt.datetime.now(dt.timezone.utc), read_battery(), network=read_network()
        )
        if reason:
            result["stopped"] = reason
            papers = []
    if papers and not args.dry_run:
        branch = args.branch or "harvest/%s" % result["night"]
        try:
            prepare_branch(args.repo_root, branch)
            apply_rows(args.repo_root, papers, result["night"])
            title = pull_request_title(result["night"], len(papers))
            result["pull_request"] = open_pull_request(
                args.repo_root,
                args.repo,
                branch,
                title,
                summary_text(result),
            )
        except HarvestError as error:
            result["errors"].append("publish: %s" % error)
    print(summary_text(result))
    if result.get("stopped"):
        return 1
    if any(error.startswith("publish:") for error in result["errors"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

