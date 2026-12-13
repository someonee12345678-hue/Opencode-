"""Muse feeder: keep Muse busy, move stalled work down the lane chain, track Muse's tokens.

Built for apccs #430 (Owner, 12 Dec 2026: "Make sure muse is busy doing research", "a stall is
reported, not discovered", "make it into batches"). Runs from .github/workflows/muse-feeder.yml.

Lane chain for research jobs (Owner, 12 Dec 2026, apccs #445): Muse (`for-muse`) ->
ChatGPT (`for-chatgpt`, Micah pastes it) -> DeepSeek via Kado (`for-deepseek`,
tools/deepseek_lane.py, runs by itself). Gemini is out of every lane; gemini-research.yml
stays disabled, not deleted. OpenCode is never a lane.

What one run does, in order:
  1. Reads Muse's "tokens used / running total" from its replies into the ledger issue
     ("Muse feeder ledger", label `muse-ledger`), which holds TOKENS.csv as a table.
  2. Stall: a `for-muse` job Muse took (`muse-taken`) with no new push on `muse/<n>`, no reply and
     no PR for 2 hours inside 09:00-22:00 Vancouver (the clock pauses outside those hours) moves to
     ChatGPT: `muse-stalled` + `for-chatgpt`, `for-muse` off, and one notice on the ledger
     issue that mentions the Owner. If Muse takes nothing for 2 working hours while jobs
     wait, the Owner is told once that day and the oldest waiting job goes to ChatGPT.
  3. DeepSeek: a research job Muse stalled or refused on (`muse-stalled`/`muse-refused`)
     that sits in `for-chatgpt` 3 working hours with no result moves to `for-deepseek`
     and the DeepSeek run starts, one notice per move -- but only while the lane is ready
     (the `deepseek-ready` flag its live test writes on the ledger issue), at most 2
     DeepSeek jobs at once, and never for legal, child-profile/private or build jobs:
     those stay with ChatGPT and the notice says why.
  4. Cap: from a running total of 190 million tokens, no more work goes to Muse; new work
     goes to ChatGPT, with one notice. Overflow: more than 5 research jobs waiting
     untaken -> the newest extras go to ChatGPT.
  5. Feed: research waiting in `waiting-lane` and apccs jobs Codex handed to Muse (`muse-lane`)
     join Muse's queue (`muse-queue`); parked build jobs get `for-muse` back only when no research
     job waits untaken, up to 5 waiting; new problem and requirement issues become gap rows in the
     research map (Opencode- #411), and gap rows become a new bundle when Muse has no research waiting.

Writes that Muse should see as the Owner's (new issues, label swaps) use QUEUE_TOKEN. Without it
the feeder still does steps 1-4 with the workflow's own token and tells the Owner once a day.
Notices always use the workflow's own token, because GitHub doesn't email you about your own posts.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

OWNER = "someonee12345678-hue"
REPO = "Opencode-"
APCCS = "apccs"
MAP_ISSUE = 411
VANCOUVER = ZoneInfo("America/Vancouver")
WORK_START, WORK_END = 9, 22  # Muse's working hours, Vancouver

FOR_MUSE, TAKEN, QUEUE, STALLED = "for-muse", "muse-taken", "muse-queue", "muse-stalled"
LANE, BUILD, LEDGER, WAITING = "muse-lane", "muse-build", "muse-ledger", "waiting-lane"
FOR_CHATGPT, FOR_DEEPSEEK, REFUSED = "for-chatgpt", "for-deepseek", "muse-refused"
DEEPSEEK_QUEUED = "deepseek-queued"  # checker jobs waiting for a DeepSeek slot
DEEPSEEK_READY = "deepseek-ready"  # flag label the live test writes on the ledger issue
NEEDS_CLAUDE = "needs-claude"
MUSE_LABELS = {FOR_MUSE, TAKEN, QUEUE, STALLED, LANE, BUILD, LEDGER,
               FOR_CHATGPT, FOR_DEEPSEEK, REFUSED, DEEPSEEK_READY, DEEPSEEK_QUEUED, "for-gemini"}

STALL_MINUTES = 120
IDLE_MINUTES = 120
KEEP_WAITING = 5
OVERFLOW_ABOVE = 5
DEEPSEEK_MAX = 2
DEEPSEEK_SOURCES = 15  # tools/deepseek_lane.py reads at most this many links per job
NOT_SOURCES = ("https://claude.ai/code",)  # footer links; tools/deepseek_lane.py skips them too
CHATGPT_MINUTES = 180  # 3 working hours in ChatGPT with no result, then DeepSeek
DEEPSEEK_RUN_MINUTES = 45  # a lane run ends within 30 minutes (workflow timeout); older means it waited or died
DEEPSEEK_RETRIES = 2  # a stuck DeepSeek job starts again this many times, then goes to ChatGPT
TOKEN_CAP = 190_000_000
# Micah, 12 Dec 2026: Gemini is out of every lane. The chain is Muse -> ChatGPT ->
# DeepSeek via Kado (apccs #445). DeepSeek stays off until its live test passes and
# writes the deepseek-ready flag on the ledger issue.
MAX_BATCH = 50_000_000   # one Muse batch is well under this; bigger numbers are allowances, not usage
PARSER_VERSION = 3
MUSE_ALLOWANCE = 500_000_000   # Muse's weekly allowance; Micah reads "N% used" on Muse's own meter
# Micah's reading on 12 Dec 2026, 4:28 PM: "It only used 7%".
FIRST_METER = {"tokens": 35_000_000, "at": "2026-12-12T23:28:37Z", "from": "Micah, Muse meter 7%"}
_METER = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*used|used\s*(?:only\s*)?(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
WAITING_HOURS = 48
NEW_ROWS_PER_RUN = 5
BUNDLE_ROWS = 5
LEDGER_TITLE = "Muse feeder ledger"
QUEUE_TOKEN_LINE = ("Owner: add QUEUE_TOKEN at https://github.com/someonee12345678-hue/Opencode-/settings/"
                    "secrets/actions/new (a fine-grained token with Issues: read and write on Opencode-)")

PROBLEM_LABELS = {"bug", "codex-failed", "factory-repair", NEEDS_CLAUDE}
PRIVATE_LABELS = {"private", "child-data", "kid-profile"}
_PRIVATE_TEXT = re.compile(
    r"\b(?:child|kid|son|daughter)'?s?\s+(?:own\s+)?(?:profile|personal|private)\s+(?:data|details|record)"
    r"|\bpersonal data of\b|\bprofile data\b", re.IGNORECASE)
_URL = re.compile(r"https?://[^\s<>()\[\]\"'`]+", re.IGNORECASE)
_NUM = r"(\d[\d,]*(?:\.\d+)?)\s*(million|thousand|[mk])?\b"
_STATE = re.compile(r"<!-- feeder-state (\{.*?\}) -->", re.DOTALL)


# ---------------------------------------------------------------- small helpers

def parse_time(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_clock(dt):
    return dt.astimezone(VANCOUVER).strftime("%-I:%M %p")


def working_minutes(start, end):
    """Minutes between start and end that fall inside 09:00-22:00 Vancouver."""
    if not start or end <= start:
        return 0.0
    total = 0.0
    day = start.astimezone(VANCOUVER).date()
    last = end.astimezone(VANCOUVER).date()
    while day <= last:
        open_at = datetime(day.year, day.month, day.day, WORK_START, tzinfo=VANCOUVER)
        close_at = datetime(day.year, day.month, day.day, WORK_END, tzinfo=VANCOUVER)
        lo, hi = max(start, open_at), min(end, close_at)
        if hi > lo:
            total += (hi - lo).total_seconds() / 60
        day += timedelta(days=1)
    return total


def _amount(number, unit):
    value = float(number.replace(",", ""))
    unit = (unit or "").lower()
    if unit in ("m", "million"):
        value *= 1_000_000
    elif unit in ("k", "thousand"):
        value *= 1_000
    return int(value)


def _sane_total(text, m):
    after = (text or "")[m.end():m.end() + 25].lower()
    return not any(w in after for w in ("cap", "limit", "allowance", "left"))


def parse_tokens(text):
    """Return (batch tokens, running total) from a Muse reply; either may be None.

    Muse's replies also quote allowances ("94% left of 500 million tokens", "the 200 million cap");
    numbers like those are never usage, so they are skipped.
    """
    batch = total = None
    for m in re.finditer(r"running total[^0-9]{0,25}" + _NUM, text or "", re.IGNORECASE):
        if _sane_total(text, m):
            total = _amount(m.group(1), m.group(2))
    for m in re.finditer(r"tokens?\s*used[^0-9]{0,15}" + _NUM, text or "", re.IGNORECASE):
        value = _amount(m.group(1), m.group(2))
        if value <= MAX_BATCH:
            batch = value
            break
    if batch is None:
        for m in re.finditer(_NUM + r"\s*tokens", text or "", re.IGNORECASE):
            around = (text or "")[max(0, m.start() - 30):m.end() + 25].lower()
            if any(w in around for w in ("total", "cap", "budget", "left", "allowance", "limit", "%")):
                continue
            value = _amount(m.group(1), m.group(2))
            if value <= MAX_BATCH:
                batch = value
                break
    return batch, total


def parse_budget(body):
    m = re.search(r"about\s*\**\s*" + _NUM + r"\s*tokens", body or "", re.IGNORECASE)
    value = _amount(m.group(1), m.group(2)) if m else None
    return value if value and value <= MAX_BATCH else None


_LEGAL_TERMS = """
legal illegal law laws courtroom courthouse court courts lawsuit lawsuits
attorney attorneys lawyer lawyers paralegal paralegals judge judges judicial
jurisprudence statute statutes statutory plaintiff plaintiffs defendant defendants
subpoena subpoenas affidavit affidavits indictment indictments legislation
ordinance ordinances jurisdiction contract contracts tort torts arbitration
legaltech legalese uclrcde canlii tribunal tribunals citator pipeda
""".split()
_LEGAL_TEXT = re.compile(
    r"\b(?:" + "|".join(_LEGAL_TERMS) + r"|case[\W_]*law|litigat\w*|prosecut\w*"
    r"|civil[\W_]+rights|criminal[\W_]+charges|self[\W_]*represented)\b",
    re.IGNORECASE)


def deepseek_ok(issue):
    """DeepSeek takes research only: never legal work, never a child's profile/private data.

    The legal terms mirror phone/legal_matcher.py (AGENTS.md rule 8: legal content never
    goes to a DeepSeek-served model). Build jobs never go either.
    """
    text = f"{issue.get('title', '')}\n{issue.get('body') or ''}"
    if is_build(issue):
        return False, "it is a build job, and the DeepSeek lane takes research only"
    if {"hold-legal", WAITING} & set(issue["labels"]) or _LEGAL_TEXT.search(text):
        return False, "it is legal work, which never goes to DeepSeek"
    if PRIVATE_LABELS & set(issue["labels"]) or _PRIVATE_TEXT.search(text):
        return False, "it holds a child's profile or private data"
    if not _URL.search(issue.get("body") or ""):
        return False, "it lists no source pages"
    return True, ""


def source_urls(issue):
    """The pages a DeepSeek job would read: links in the body, minus footer links."""
    return {u for u in _URL.findall(issue.get("body") or "") if not u.startswith(NOT_SOURCES)}


def is_build(issue):
    """Build jobs wait behind research. They carry `muse-build` or a "Muse build" title."""
    return BUILD in issue["labels"] or issue["title"].lower().startswith("muse build")


def first_paragraph(body):
    for block in re.split(r"\n\s*\n", body or ""):
        line = " ".join(block.split())
        if line and not line.lower().startswith("repository:"):
            return line[:200].replace("|", "/")
    return ""


# ---------------------------------------------------------------- research map (Opencode- #411)

def map_rows(body):
    """Yield (line index, cells) for every data row in the map's tables."""
    lines = body.split("\n")
    for i, line in enumerate(lines):
        if not line.startswith("|") or set(line.replace("|", "").strip()) <= set("-: "):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0] != "ID":
            yield i, cells


def gap_rows(body):
    return [(i, cells) for i, cells in map_rows(body) if "❗" in cells[-1]]


def next_row_id(body):
    nums = [int(n) for n in re.findall(r"\bN(\d+)\b", body)]
    return f"N{max(nums, default=0) + 1}"


def add_map_rows(body, rows):
    """rows: list of (section letter, cells). Adds each at the end of its section's table."""
    lines = body.split("\n")
    for section, cells in rows:
        start = next((i for i, l in enumerate(lines) if l.startswith(f"## {section}.")), None)
        if start is None:
            continue
        end = start + 1
        last_row = None
        while end < len(lines) and not lines[end].startswith("## "):
            if lines[end].startswith("|"):
                last_row = end
            end += 1
        if last_row is None:
            continue
        lines.insert(last_row + 1, "| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def mark_rows(body, indexes, mark):
    lines = body.split("\n")
    for i in indexes:
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        cells[-1] = mark
        lines[i] = "| " + " | ".join(cells) + " |"
    return "\n".join(lines)


def referenced(body, repo, number):
    if repo == APCCS:
        return re.search(rf"apccs #{number}\b", body) is not None
    return re.search(rf"(?<!apccs )#{number}\b", body) is not None


# ---------------------------------------------------------------- GitHub through `gh api`

class GitHub:
    """The few GitHub calls the feeder needs. One instance per token."""

    def __init__(self, token):
        self.env = dict(os.environ, GH_TOKEN=token)

    def _api(self, path, method="GET", fields=None, ok_missing=False):
        cmd = ["gh", "api", "-X", method, path, "-H", "Accept: application/vnd.github+json"]
        data = None
        if fields is not None:
            cmd += ["--input", "-"]
            data = json.dumps(fields)
        run = subprocess.run(cmd, input=data, capture_output=True, text=True, env=self.env)
        if run.returncode != 0:
            if ok_missing and ("404" in run.stderr or "Not Found" in run.stdout):
                return None
            raise RuntimeError(f"gh api {method} {path} failed: {run.stderr.strip()[:300]}")
        return json.loads(run.stdout) if run.stdout.strip() else None

    def _pages(self, path):
        out, page = [], 1
        sep = "&" if "?" in path else "?"
        while True:
            batch = self._api(f"{path}{sep}per_page=100&page={page}") or []
            out += batch
            if len(batch) < 100:
                return out
            page += 1

    @staticmethod
    def _issue(raw):
        return {"number": raw["number"], "title": raw.get("title") or "", "body": raw.get("body") or "",
                "labels": [l["name"].lower() for l in raw.get("labels") or []],
                "created_at": raw.get("created_at"), "closed_at": raw.get("closed_at"),
                "updated_at": raw.get("updated_at"), "state": raw.get("state")}

    def issues(self, repo, labels=None, state="open", since=None):
        q = f"repos/{OWNER}/{repo}/issues?state={state}"
        if labels:
            q += f"&labels={labels}"
        if since:
            q += f"&since={since}"
        return [self._issue(r) for r in self._pages(q) if "pull_request" not in r]

    def issue(self, repo, number):
        return self._issue(self._api(f"repos/{OWNER}/{repo}/issues/{number}"))

    def comments(self, repo, number):
        return [{"user": (c.get("user") or {}).get("login", ""), "body": c.get("body") or "",
                 "created_at": c.get("created_at")}
                for c in self._pages(f"repos/{OWNER}/{repo}/issues/{number}/comments")]

    def label_added_at(self, repo, number, label):
        when = None
        for e in self._pages(f"repos/{OWNER}/{repo}/issues/{number}/events"):
            if e.get("event") == "labeled" and (e.get("label") or {}).get("name", "").lower() == label:
                when = e.get("created_at")
        return when

    def branch_date(self, repo, branch):
        raw = self._api(f"repos/{OWNER}/{repo}/branches/{branch}", ok_missing=True)
        return raw and raw["commit"]["commit"]["committer"]["date"]

    def has_pr(self, repo, branch):
        return bool(self._api(f"repos/{OWNER}/{repo}/pulls?state=all&head={OWNER}:{branch}"))

    def add_labels(self, repo, number, labels):
        self._api(f"repos/{OWNER}/{repo}/issues/{number}/labels", "POST", {"labels": list(labels)})

    def remove_label(self, repo, number, label):
        self._api(f"repos/{OWNER}/{repo}/issues/{number}/labels/{label}", "DELETE", ok_missing=True)

    def comment(self, repo, number, body):
        self._api(f"repos/{OWNER}/{repo}/issues/{number}/comments", "POST", {"body": body})

    def create_issue(self, repo, title, body, labels):
        return self._api(f"repos/{OWNER}/{repo}/issues", "POST",
                         {"title": title, "body": body, "labels": list(labels)})["number"]

    def edit_body(self, repo, number, body):
        self._api(f"repos/{OWNER}/{repo}/issues/{number}", "PATCH", {"body": body})

    def ensure_label(self, repo, name):
        if self._api(f"repos/{OWNER}/{repo}/labels/{name}", ok_missing=True) is None:
            self._api(f"repos/{OWNER}/{repo}/labels", "POST", {"name": name, "color": "5319e7"})

    def dispatch(self, repo, workflow, inputs):
        self._api(f"repos/{OWNER}/{repo}/actions/workflows/{workflow}/dispatches", "POST",
                  {"ref": "main", "inputs": inputs})


# ---------------------------------------------------------------- the feeder

class Feeder:
    def __init__(self, gh, queue=None, now=None, log=print):
        self.gh = gh            # the workflow's own token: labels, notices, DeepSeek starts
        self.queue = queue      # QUEUE_TOKEN (Owner's account) or None
        self.owner_side = queue or gh
        self.now = now or datetime.now(timezone.utc)
        self.log = log
        self.today = self.now.astimezone(VANCOUVER).date().isoformat()
        self.notices = []

    # -------------------------------------------------- ledger issue and state
    def load_ledger(self):
        found = [i for i in self.gh.issues(REPO, labels=LEDGER) if i["title"] == LEDGER_TITLE]
        self.deepseek_ready = bool(found and DEEPSEEK_READY in found[0]["labels"])
        if found:
            self.ledger = found[0]["number"]
            m = _STATE.search(found[0]["body"])
            self.state = json.loads(m.group(1)) if m else {}
        else:
            self.gh.ensure_label(REPO, LEDGER)
            self.ledger = self.gh.create_issue(REPO, LEDGER_TITLE, "Starting.", [LEDGER])
            self.state = {}
        for key in ("tokens", "stall_notices", "daily", "handoffs", "apccs_links", "waiting_moved",
                    "deepseek_notices"):
            self.state.setdefault(key, {})
        if self.state.get("parser") != PARSER_VERSION:
            # Counts read by the old parser took allowances for usage; read them again.
            self.state["tokens"] = {}
            self.state["stall_notices"].pop("cap", None)
            self.state["parser"] = PARSER_VERSION

    def save_ledger(self):
        rows = sorted(self.state["tokens"].items(), key=lambda kv: kv[1].get("date", ""))
        csv = ["issue,batch_tokens,running_total,date,note"]
        csv += [f"{n},{r.get('batch', '')},{r.get('total', '')},{r.get('date', '')},{r.get('note', '')}"
                for n, r in rows]
        body = "\n".join([
            "Muse feeder ledger (apccs #430). The feeder edits this issue; notices are its comments.",
            "",
            f"- Last run: {local_clock(self.now)} Vancouver, {self.today}",
            f"- Muse's running total: **{self.running_total():,}** of a {TOKEN_CAP:,}-token research cap "
            f"(from {self.state.get('meter', FIRST_METER)['from']} plus counts Muse reported since). "
            "To correct it, comment here like `Muse meter 12% used`.",
            f"- Jobs handed down the chain: {len(self.state['handoffs'])}",
            f"- DeepSeek lane: {'ready (live test passed)' if self.deepseek_ready else 'off until its live test passes'}",
            "",
            "TOKENS.csv",
            "```csv", *csv, "```",
            "",
            f"<!-- feeder-state {json.dumps(self.state, sort_keys=True)} -->",
        ])
        self.gh.edit_body(REPO, self.ledger, body)

    def notify(self, text):
        """One comment on the ledger issue, from the workflow's account, so GitHub emails the Owner."""
        self.gh.comment(REPO, self.ledger, f"@{OWNER} {text}")
        self.notices.append(text)
        self.log("notice: " + text)

    def once_today(self, key):
        if self.state["daily"].get(key) == self.today:
            return False
        self.state["daily"][key] = self.today
        return True

    def running_total(self):
        """Real counts only: Muse's meter as Micah read it, plus counts Muse reported after that.

        Planned budgets are never usage, so they never push the total toward the cap.
        """
        meter = self.state.get("meter") or FIRST_METER
        rows = [r for r in self.state["tokens"].values() if r.get("at", "") >= meter["at"]]
        totals = [r["total"] for r in rows if r.get("total")]
        summed = meter["tokens"] + sum(r.get("batch") or 0 for r in rows)
        return max(totals + [summed])

    def read_meter(self):
        """Micah can comment "Muse meter 7% used" on the ledger; the newest reading wins."""
        meter = self.state.get("meter") or dict(FIRST_METER)
        for c in self.gh.comments(REPO, self.ledger):
            if c["user"].endswith("[bot]") or c["created_at"] <= meter["at"]:
                continue
            m = _METER.search(c["body"])
            if m:
                pct = float(m.group(1) or m.group(2))
                meter = {"tokens": int(MUSE_ALLOWANCE * pct / 100), "at": c["created_at"],
                         "from": f"Muse meter {pct:g}%"}
        self.state["meter"] = meter

    # -------------------------------------------------- 1. tokens
    def read_tokens(self):
        since = iso(self.now - timedelta(days=14))
        for issue in self.gh.issues(REPO, labels=TAKEN, state="all", since=since):
            key = str(issue["number"])
            if key in self.state["tokens"]:
                continue
            for c in self.gh.comments(REPO, issue["number"]):
                if c["user"].endswith("[bot]") or "token" not in c["body"].lower():
                    continue
                batch, total = parse_tokens(c["body"])
                if batch or total:
                    self.state["tokens"][key] = {"batch": batch, "total": total, "date": c["created_at"][:10],
                                                 "at": c["created_at"]}
                    break
            else:
                if issue["state"] == "closed" or self.gh.has_pr(REPO, f"muse/{issue['number']}"):
                    self.state["tokens"][key] = {"batch": None, "planned": parse_budget(issue["body"]),
                                                 "total": None, "date": self.today,
                                                 "note": "no count in reply; planned budget, not counted"}

    # -------------------------------------------------- 2. look at Muse's queue
    def muse_status(self, issue):
        n = issue["number"]
        if self.gh.has_pr(REPO, f"muse/{n}"):
            return "done", None
        if TAKEN not in issue["labels"]:
            return "waiting", parse_time(self.gh.label_added_at(REPO, n, FOR_MUSE) or issue["created_at"])
        marks = [parse_time(self.gh.label_added_at(REPO, n, TAKEN)), parse_time(self.gh.branch_date(REPO, f"muse/{n}"))]
        marks += [parse_time(c["created_at"]) for c in self.gh.comments(REPO, n) if not c["user"].endswith("[bot]")]
        return "taken", max([m for m in marks if m] or [parse_time(issue["created_at"])])

    def to_chatgpt(self, issue, why):
        """Muse stalled/refused/idle/cap/overflow: the job moves to ChatGPT (Micah pastes it)."""
        n = issue["number"]
        if why == "stall":
            self.owner_side.add_labels(REPO, n, [STALLED])
        self.owner_side.remove_label(REPO, n, FOR_MUSE)
        self.gh.ensure_label(REPO, FOR_CHATGPT)
        self.owner_side.add_labels(REPO, n, [FOR_CHATGPT])
        self.state["handoffs"][str(n)] = {"why": why, "at": iso(self.now), "lane": "chatgpt"}
        return "it moved to ChatGPT (`for-chatgpt`) for Micah to paste"

    def to_backup(self, issue, why):
        """Muse stalled or went idle: DeepSeek first when it can take the job, else ChatGPT.

        DeepSeek starts on its own (no paste), so it goes first when the live test passed,
        the job is research that may go to DeepSeek (deepseek_ok), it lists no more source
        pages than the lane reads (DEEPSEEK_SOURCES), and fewer than DEEPSEEK_MAX run now.
        Everything else goes to ChatGPT as before. Gemini stays parked.
        """
        n = issue["number"]
        ok, _ = deepseek_ok(issue)
        urls = source_urls(issue)
        if (not self.deepseek_ready or not ok or len(urls) > DEEPSEEK_SOURCES
                or len(self.deepseek_in_flight()) >= DEEPSEEK_MAX):
            return self.to_chatgpt(issue, why)
        if why == "stall":
            self.owner_side.add_labels(REPO, n, [STALLED])
        self.owner_side.remove_label(REPO, n, FOR_MUSE)
        self.gh.ensure_label(REPO, FOR_DEEPSEEK)
        self.owner_side.add_labels(REPO, n, [FOR_DEEPSEEK])
        self.gh.dispatch(REPO, "deepseek-research.yml", {"issue": str(n)})
        self.state["handoffs"][str(n)] = {"why": why, "at": iso(self.now), "lane": "deepseek"}
        return "it moved to DeepSeek via Kado (`for-deepseek`) and the run started by itself"

    def deepseek_started(self, number):
        """When this DeepSeek job last started: the feeder's own record, else the label time."""
        handoff = self.state["handoffs"].get(str(number)) or {}
        if handoff.get("lane") == "deepseek":
            return parse_time(handoff.get("at"))
        return parse_time(self.gh.label_added_at(REPO, number, FOR_DEEPSEEK))

    def deepseek_stuck(self, number):
        started = self.deepseek_started(number)
        return started is not None and self.now - started >= timedelta(minutes=DEEPSEEK_RUN_MINUTES)

    def deepseek_in_flight(self):
        """Jobs still running: `for-deepseek` (the lane removes it when a report lands) and
        started less than DEEPSEEK_RUN_MINUTES ago. An older one waited on Kado or died, so
        it no longer holds a slot; retry_stuck_deepseek starts it again."""
        return [i for i in self.gh.issues(REPO, labels=FOR_DEEPSEEK)
                if not self.deepseek_stuck(i["number"])]

    def retry_stuck_deepseek(self):
        """Micah, 12 Dec: a failure must never stall the program. A DeepSeek job with no
        report after DEEPSEEK_RUN_MINUTES starts again (DEEPSEEK_RETRIES times, as slots
        free); after that it moves to ChatGPT with one notice."""
        if not self.deepseek_ready:
            return
        retries = self.state.setdefault("deepseek_retries", {})
        room = DEEPSEEK_MAX - len(self.deepseek_in_flight())
        for issue in sorted(self.gh.issues(REPO, labels=FOR_DEEPSEEK), key=lambda i: i["number"]):
            n = issue["number"]
            key = str(n)
            if n == self.ledger or not self.deepseek_stuck(n):
                continue
            if retries.get(key, 0) < DEEPSEEK_RETRIES:
                if room <= 0:
                    continue
                retries[key] = retries.get(key, 0) + 1
                self.gh.dispatch(REPO, "deepseek-research.yml", {"issue": key})
                self.state["handoffs"][key] = {"why": "retry", "at": iso(self.now), "lane": "deepseek"}
                room -= 1
                continue
            self.owner_side.remove_label(REPO, n, FOR_DEEPSEEK)
            self.gh.ensure_label(REPO, FOR_CHATGPT)
            self.owner_side.add_labels(REPO, n, [FOR_CHATGPT])
            self.state["handoffs"][key] = {"why": "deepseek-stuck", "at": iso(self.now), "lane": "chatgpt"}
            self.notify(f"#{n}: DeepSeek tried {DEEPSEEK_RETRIES + 1} times with no report, so it "
                        "moved to ChatGPT (`for-chatgpt`).")

    def check_deepseek(self):
        """ChatGPT -> DeepSeek: stalled/refused research, 3 working hours, no result.

        Off until the live test writes `deepseek-ready` on the ledger. Legal,
        child-profile/private and build jobs stay with ChatGPT, with one notice saying
        why. At most DEEPSEEK_MAX jobs at once; one notice per move.
        """
        if not self.deepseek_ready:
            return
        room = DEEPSEEK_MAX - len(self.deepseek_in_flight())
        for issue in sorted(self.gh.issues(REPO, labels=FOR_CHATGPT), key=lambda i: i["number"]):
            n = issue["number"]
            if n == self.ledger or not ({STALLED, REFUSED} & set(issue["labels"])):
                continue
            since = parse_time(self.gh.label_added_at(REPO, n, FOR_CHATGPT) or issue["created_at"])
            if working_minutes(since, self.now) < CHATGPT_MINUTES:
                continue
            if any(parse_time(c["created_at"]) and parse_time(c["created_at"]) > since
                   and not c["user"].endswith("[bot]") for c in self.gh.comments(REPO, n)):
                continue  # a result was posted; ChatGPT is handling it
            ok, reason = deepseek_ok(issue)
            if not ok:
                if str(n) not in self.state["deepseek_notices"]:
                    self.state["deepseek_notices"][str(n)] = iso(self.now)
                    self.notify(f"#{n} stays with ChatGPT and does not go to DeepSeek: {reason}.")
                continue
            if room <= 0:
                continue
            self.owner_side.remove_label(REPO, n, FOR_CHATGPT)
            self.gh.ensure_label(REPO, FOR_DEEPSEEK)
            self.owner_side.add_labels(REPO, n, [FOR_DEEPSEEK])
            self.gh.dispatch(REPO, "deepseek-research.yml", {"issue": str(n)})
            self.state["handoffs"][str(n)] = {"why": "chatgpt-3h", "at": iso(self.now),
                                              "lane": "deepseek"}
            room -= 1
            self.notify(f"#{n} sat in ChatGPT for 3 working hours with no result, so it moved "
                        "to DeepSeek via Kado (`for-deepseek`) and the run started.")

    def start_deepseek_queue(self):
        """Checker jobs labelled `deepseek-queued` start by themselves, oldest first, as slots free.

        Same gates as every DeepSeek job: lane ready, deepseek_ok, at most DEEPSEEK_SOURCES
        links, at most DEEPSEEK_MAX at once. A job that may not go gets one notice and stays.
        """
        if not self.deepseek_ready:
            return
        room = DEEPSEEK_MAX - len(self.deepseek_in_flight())
        for issue in sorted(self.gh.issues(REPO, labels=DEEPSEEK_QUEUED), key=lambda i: i["number"]):
            if room <= 0:
                return
            n = issue["number"]
            ok, reason = deepseek_ok(issue)
            if ok and len(source_urls(issue)) > DEEPSEEK_SOURCES:
                ok, reason = False, f"it lists more than {DEEPSEEK_SOURCES} source pages"
            if not ok:
                if str(n) not in self.state["deepseek_notices"]:
                    self.state["deepseek_notices"][str(n)] = iso(self.now)
                    self.notify(f"#{n} can't start on DeepSeek: {reason}.")
                continue
            self.owner_side.remove_label(REPO, n, DEEPSEEK_QUEUED)
            self.gh.ensure_label(REPO, FOR_DEEPSEEK)
            self.owner_side.add_labels(REPO, n, [FOR_DEEPSEEK])
            self.gh.dispatch(REPO, "deepseek-research.yml", {"issue": str(n)})
            self.state["handoffs"][str(n)] = {"why": "queued", "at": iso(self.now), "lane": "deepseek"}
            room -= 1

    def check_muse(self, open_jobs):
        status = {}
        for issue in open_jobs:
            status[issue["number"]] = self.muse_status(issue)
        # Stalls on jobs Muse took.
        for issue in open_jobs:
            state, since = status[issue["number"]]
            if state != "taken" or working_minutes(since, self.now) < STALL_MINUTES:
                continue
            outcome = self.to_backup(issue, "stall")
            key = str(issue["number"])
            if key not in self.state["stall_notices"]:
                self.state["stall_notices"][key] = iso(self.now)
                self.notify(f"Muse stalled on #{issue['number']} since {local_clock(since)}; {outcome}. "
                            "If Muse is waiting on a permission prompt, open Muse and pick Always allow.")
            status[issue["number"]] = ("moved", since)
        # Muse taking nothing at all while jobs wait.
        waiting = [i for i in open_jobs if status[i["number"]][0] == "waiting"]
        taken_marks = [s for st, s in status.values() if st == "taken"]
        recent = self.gh.issues(REPO, labels=TAKEN, state="closed", since=iso(self.now - timedelta(days=1)))
        taken_marks += [parse_time(i["closed_at"]) for i in recent if i.get("closed_at")]
        if waiting and not any(st == "taken" for st, _ in status.values()):
            last = max(taken_marks or [min(status[i["number"]][1] for i in waiting)])
            if working_minutes(last, self.now) >= IDLE_MINUTES and self.once_today("idle"):
                oldest = min(waiting, key=lambda i: i["number"])
                outcome = self.to_backup(oldest, "idle")
                status[oldest["number"]] = ("moved", None)
                self.notify(f"Muse hasn't taken a job since {local_clock(last)} and {len(waiting)} wait. "
                            f"#{oldest['number']}: {outcome}. Open Muse to check it is running.")
        return status

    # -------------------------------------------------- 3 and 4. cap and overflow
    def overflow(self, open_jobs, status, capped):
        waiting = [i for i in open_jobs if status[i["number"]][0] == "waiting" and not is_build(i)]
        extra = waiting if capped else sorted(waiting, key=lambda i: i["number"])[OVERFLOW_ABOVE:]
        for issue in sorted(extra, key=lambda i: -i["number"]):
            self.to_chatgpt(issue, "cap" if capped else "overflow")
            status[issue["number"]] = ("moved", None)

    # -------------------------------------------------- 5. feed Muse
    def move_waiting_lane(self):
        cutoff = self.now - timedelta(hours=WAITING_HOURS)
        for issue in self.gh.issues(REPO, labels=WAITING):
            key = str(issue["number"])
            if LANE in issue["labels"] or key in self.state["waiting_moved"]:
                continue
            last = max([parse_time(issue["updated_at"] or issue["created_at"])]
                       + [parse_time(c["created_at"]) for c in self.gh.comments(REPO, issue["number"])])
            if last > cutoff:
                continue
            self.owner_side.add_labels(REPO, issue["number"], [LANE, QUEUE])
            self.owner_side.comment(REPO, issue["number"],
                                    "Muse has this now (Muse feeder): it is in Muse's queue, and the phone runner skips it.")
            self.state["waiting_moved"][key] = iso(self.now)

    def link_apccs_handoffs(self):
        if not self.queue:
            return
        try:
            jobs = self.queue.issues(APCCS, labels=LANE)
        except RuntimeError as err:
            self.log(f"apccs not readable with QUEUE_TOKEN: {err}")
            if self.once_today("apccs_read"):
                self.notify("The feeder can't read apccs, so Codex hand-offs there wait. Give QUEUE_TOKEN "
                            "Issues read and write on apccs too: https://github.com/settings/personal-access-tokens")
            return
        for job in jobs:
            key = str(job["number"])
            if key in self.state["apccs_links"] or FOR_MUSE in job["labels"]:
                continue
            body = (f"Job for Muse, handed over from apccs #{job['number']} because Codex is out of usage "
                    f"or signed out.\n\nTarget repo is not Opencode- for most of these, so this is a "
                    f"**plan-and-review** job: write the change as a patch or step list in a reply here; a "
                    f"Claude session or Codex applies it.\n\nOne GitHub write at the end: one reply with the "
                    f"patch, tokens used and your running total.\n\n---\n\n{job['body']}")
            number = self.queue.create_issue(REPO, f"Muse build: apccs #{job['number']}, {job['title']}"[:250],
                                             body, [QUEUE, BUILD])
            self.queue.comment(APCCS, job["number"], f"Muse has this as Opencode- #{number} (Muse feeder).")
            self.state["apccs_links"][key] = number

    def promote_queue(self, open_jobs, status, capped):
        """Research in muse-queue tops Muse up to 5 waiting; build jobs only when no research waits."""
        if capped:
            return
        waiting = [i for i in open_jobs if status[i["number"]][0] == "waiting"]
        research_waiting = sum(not is_build(i) for i in waiting)
        room = KEEP_WAITING - len(waiting)
        queued = sorted(self.gh.issues(REPO, labels=QUEUE), key=lambda i: (is_build(i), i["number"]))
        for issue in queued:
            build = is_build(issue)
            if room <= 0 or (build and research_waiting):
                break
            self.owner_side.add_labels(REPO, issue["number"], [FOR_MUSE])
            self.owner_side.remove_label(REPO, issue["number"], QUEUE)
            research_waiting += not build
            room -= 1

    def keep_map_current(self):
        map_issue = self.gh.issue(REPO, MAP_ISSUE)
        body = map_issue["body"]
        since = iso(self.now - timedelta(hours=WAITING_HOURS))
        found = [(REPO, i) for i in self.gh.issues(REPO, since=since)]
        if self.queue:
            try:
                found += [(APCCS, i) for i in self.queue.issues(APCCS, since=since)]
            except RuntimeError:
                pass
        rows = []
        for repo, issue in found:
            created = parse_time(issue["created_at"])
            if created and created < self.now - timedelta(hours=WAITING_HOURS):
                continue
            title = issue["title"]
            problem = title.startswith("Fix:") or PROBLEM_LABELS & set(issue["labels"])
            requirement = title.startswith("Codex:")
            if not (problem or requirement) or referenced(body, repo, issue["number"]):
                continue
            if MUSE_LABELS & set(issue["labels"]) or re.match(r"(muse|job for muse)\b", title, re.IGNORECASE):
                continue  # the feeder's own jobs are not new problems
            ref = f"apccs #{issue['number']}" if repo == APCCS else f"#{issue['number']}"
            row_id = next_row_id(body + "".join(" ".join(c) for _, c in rows))
            what = re.sub(r"^(Fix|Codex):\s*", "", title).replace("|", "/")[:120]
            rows.append(("B" if problem else "C",
                         [row_id, f"{what} ({ref})", first_paragraph(issue["body"]) or "see the issue", "none", "❗"]))
            if len(rows) >= NEW_ROWS_PER_RUN:
                break
        if rows:
            body = add_map_rows(body, rows)
            self.gh.edit_body(REPO, MAP_ISSUE, body)
        return body

    def bundle_from_gaps(self, map_body, open_jobs, status, capped):
        waiting_research = [i for i in open_jobs if status[i["number"]][0] == "waiting" and not is_build(i)]
        gaps = gap_rows(map_body)[:BUNDLE_ROWS]
        if capped or waiting_research or not gaps:
            return
        if not self.queue:
            if self.once_today("queue_token"):
                self.notify(QUEUE_TOKEN_LINE)
            return
        titles = [i["title"] for i in self.gh.issues(REPO, labels=FOR_MUSE, state="all")]
        used = [int(n) for t in titles for n in re.findall(r"bundle B(\d+)", t, re.IGNORECASE)]
        number = max(used, default=0) + 1
        sites = sorted({u.split("/")[2] for _, c in gaps for u in _URL.findall(" ".join(c))} | {"github.com"})
        items = "\n".join(f"{k}. **{c[0]}**: {c[1]}. Question: {c[2] or 'what do mature projects do here, and what fits a free phone-first setup?'}"
                          for k, (_, c) in enumerate(gaps, 1))
        body = "\n".join([
            "Repository: someonee12345678-hue/Opencode-", "",
            f"**Job for Muse: bundle B{number}, gaps from the research map #{MAP_ISSUE}.** "
            "Owner, 12 Dec 2026: \"It should be checking all the things out system requirements the problems we have and new requirements.\"",
            "", "## Items", items, "",
            "## Sites to approve once, at the start", *[f"- {s}" for s in sites], "",
            "## Write once, at the end",
            f"One branch `muse/<this issue>`, one commit with `research/muse/B{number}_GAPS.md` and your AUDIT_LOG_MUSE line, "
            "one draft pull request, and one reply here with the link, one line per item, "
            "**tokens used and your running total** toward the 200 million cap.", "",
            "## Size", "About **5 million tokens**.", "",
            "Stuck: ask Claude through an apccs issue labelled `needs-claude`.",
        ])
        issue = self.queue.create_issue(REPO, f"Job for Muse: bundle B{number}, research map gaps", body, [FOR_MUSE, LANE])
        self.gh.edit_body(REPO, MAP_ISSUE, mark_rows(map_body, [i for i, _ in gaps], f"🔄 B{number} #{issue}"))
        self.log(f"opened bundle B{number} as #{issue}")

    # -------------------------------------------------- run
    def run(self):
        self.load_ledger()
        if not self.queue and self.once_today("queue_token_note"):
            self.log(QUEUE_TOKEN_LINE)
        self.read_tokens()
        self.read_meter()
        capped = self.running_total() >= TOKEN_CAP
        if capped and "cap" not in self.state["stall_notices"]:
            self.state["stall_notices"]["cap"] = iso(self.now)
            self.notify(f"Muse reached its research cap ({self.running_total():,} of {TOKEN_CAP:,} tokens). "
                        "New research goes to ChatGPT from now on.")
        open_jobs = [i for i in self.gh.issues(REPO, labels=FOR_MUSE) if i["number"] != self.ledger]
        status = self.check_muse(open_jobs)
        self.retry_stuck_deepseek()
        self.check_deepseek()
        self.start_deepseek_queue()
        self.overflow(open_jobs, status, capped)
        self.move_waiting_lane()
        self.link_apccs_handoffs()
        self.promote_queue(open_jobs, status, capped)
        map_body = self.keep_map_current()
        self.bundle_from_gaps(map_body, open_jobs, status, capped)
        self.save_ledger()
        return status


def main():
    gh = GitHub(os.environ["GITHUB_TOKEN"])
    queue_token = os.environ.get("QUEUE_TOKEN")
    feeder = Feeder(gh, GitHub(queue_token) if queue_token else None)
    status = feeder.run()
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = [f"- #{n}: {s}" for n, (s, _) in sorted(status.items())] + [f"- notice: {t}" for t in feeder.notices]
    if not queue_token:
        lines.append(f"- {QUEUE_TOKEN_LINE}")
    text = "## Muse feeder\n" + ("\n".join(lines) or "Nothing to do.") + "\n"
    print(text)
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
