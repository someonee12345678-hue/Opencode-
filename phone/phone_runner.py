#!/usr/bin/env python3
import csv
import json
import hashlib
import http.client
import ipaddress
import os
import posixpath
import re
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .legal_matcher import HOLD_LABEL
else:
    from legal_matcher import HOLD_LABEL

OWNER = "someonee12345678-hue"
WORKFLOWS = "workflows"
ALLOWED_REPOS = ("apccs", "uclrcde", "workflows", "Opencode-", "deepseek-phone-bridge")
APPLY_REPOS = ("apccs", "uclrcde", "workflows", "deepseek-phone-bridge")
REPO_LOOKUP = {name.lower(): name for name in ALLOWED_REPOS}
HARVEST_DIR = Path(__file__).resolve().parent / "harvest"
if str(HARVEST_DIR) not in sys.path:
    sys.path.insert(0, str(HARVEST_DIR))
try:
    import harvest as harvest_tool
except Exception:  # pragma: no cover - only when the harvest tool is missing
    harvest_tool = None
OPENCODE_TEST_SCRIPT = (
    "python3 -m unittest discover -s research/library/tests"
    " && python3 phone/crush/test_install_text.py"
    " && python3 -m unittest discover -s phone/harvest/tests"
    " && python3 phone/test_phone_runner.py"
)
TEST_COMMANDS = {
    "apccs": ["python3", "tools/run_all_tests.py"],
    "uclrcde": ["python3", "tools/run_all_tests.py"],
    "Opencode-": ["sh", "-c", OPENCODE_TEST_SCRIPT],
}
STOP_LABELS = {"hold", HOLD_LABEL, "do-not-merge", "do not merge"}
READY_TEXT = "Ready to merge."
CLAUDE_MARKER = "Generated with [Claude Code]"
CODEX_TEXT = "Didn't find any major issues"
MERGE_COMMENT = "Merged by Micah's phone runner. Undo: open this pull request and tap Revert."
UNKNOWN_JOB = "unknown job type"
BRIDGE_REPO = "deepseek-phone-bridge"
BRIDGE_TITLE = "[Build-APK]"
BRIDGE_BODY = "PHONE-BRIDGE-BUILD-APK/1"
MAX_SUMMARY_LINES = 40
BRIDGE_HOME_DIR = "deepseek-github-bridge"
BRIDGE_PROCESS_MARKER = f"{BRIDGE_HOME_DIR}/bridge.py"
BRIDGE_LOG_NAME = "bridge.log"
BRIDGE_LOG_LINES = 20
BRIDGE_BUILD_LOG_LINES = 40
BRIDGE_START_COMMAND = (
    "python",
    f"~/{BRIDGE_PROCESS_MARKER}",
    "--repo",
    f"{OWNER}/{BRIDGE_REPO}",
    "--owner",
    OWNER,
    "--enable-apk-build",
)
BRIDGE_STOP_SECONDS = 10
# Every bridge.py since 27 Nov holds one of these locks; a second copy quits at start.
BRIDGE_LOCK_NAMES = ("bridge.lock", ".deepseek_phone_bridge_state.json.lock")
BRIDGE_START_CONFIRM_SECONDS = 45
BRIDGE_BUILD_BODY_V2 = "PHONE-BRIDGE-BUILD-APK/2 commit="
BRIDGE_BUILD_WAIT_SECONDS = 300
BRIDGE_BUILD_POLL_SECONDS = 10
BRIDGE_AUTOSTART_FILES = (".bashrc", ".profile", ".bash_profile", ".zshrc")
BRIDGE_HEARTBEAT_NAME = "bridge-status.json"
BRIDGE_DEFAULT_INPUT = "~/storage/shared/code_requests"
BRIDGE_HEARTBEAT_MAX_AGE = 600
BRIDGE_FAILURE_STREAK_LIMIT = 3
BRIDGE_RESTART_MIN_GAP = 600
BRIDGE_RESTART_WINDOW = 3600
BRIDGE_RESTART_LIMIT = 3
WATCHDOG_STATE_NAME = "phone-runner-watchdog.json"
PHONE_RUNNER_LOG_NAME = "phone-runner.log"
SELF_UPDATE_CHECK_TIMEOUT = 120
OMNIROUTE_VERSION = "3.8.55"
OMNIROUTE_HOST = str(ipaddress.IPv4Address(0x7F000001))
OMNIROUTE_PORT = 20128
OMNIROUTE_URL = f"http://{OMNIROUTE_HOST}:{OMNIROUTE_PORT}"
OMNIROUTE_HEALTH = "/api/monitoring/health"
OMNIROUTE_STATES = ("exhausted", "approaching_limit", "healthy", "unknown")
OMNIROUTE_PUBLIC_PROVIDERS = {"nvidia", "groq", "sambanova", "opencode", "opencode-zen", "codex", "phone-local"}

SHELL_ACCESS_NAME = "bot-access.json"
SHELL_ACCESS_LOG_NAME = "bot-access-log.jsonl"
SHELL_ACCESS_LOG_MAX = 1000
SHELL_AUDIT_NAME = "phone-shell-audit.log"
SHELL_AUDIT_LINES = 5
SHELL_LOG_DIR = "phone-shell-logs"
SHELL_BACKGROUND_NAME = "phone-shell-background.json"
SHELL_DEFAULT_TIMEOUT = 300
SHELL_MAX_TIMEOUT = 1800
SHELL_OUTPUT_BYTES = 60 * 1024
SHELL_WHY_MAX = 200
SHELL_PREVIEW_CHARS = 120
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)

CARD_REPO = "Opencode-"
CARDS_PREFIX = "research/library/cards/"
STATUS_CSV_PATH = "research/library/status.csv"
CARD_BATCH_TITLE_PREFIX = "Library: paper cards for all unread papers"
CARD_BATCH_TASK = """ChatGPT/Codex, write one abstract card for every paper marked unread in
research/library/status.csv, in file order, as one batch. Follow AGENTS.md and
research/library/CARD_BATCH_TASK.md steps 2 to 4 and 7 to 8. Use only the
corresponding research/arxiv/2026/index.csv row for each paper. Credit the
actual bot, model and date. Update status.csv once for the entire batch.
Assign yourself or comment here when you take the batch.
Run the library tests and open one draft pull request that closes this issue.
If interrupted, push progress and report how many papers remain.
"""
CARD_HANDOFF_MARKER = "PAPER CARD HANDOFF"
CARD_TAKEN = {"muse-taken", "chatgpt-taken", "codex-taken"}
CLOSING_ISSUE = re.compile(r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d{1,12})\b", re.I)
CARD_CHECK_PASS = "Card check passed (check_cards.py)."
LEGACY_MUSE_LABEL = "for-muse"
FOR_CHATGPT = "for-chatgpt"

# The archived runner/opencode_queue.py imports these alongside list_queued_jobs.
MAX_QUEUE_IN_FLIGHT = 0
QUEUE_PROMPT = ""

AUTO_MERGE_BRANCH_PREFIX = "opencode/issue"
AUTO_MERGE_DAILY_LIMIT = 8
AUTO_MERGE_STATE_NAME = "phone-auto-merge.json"
AUTO_MERGE_LOG_NAME = "phone-merge-log.txt"
AUTO_MERGE_REVIEW_MARKER = "AUTO-MERGE REVIEW REQUEST"
AUTO_MERGE_LANE_MARKER = "AUTO-MERGE LANE RECORD"
AUTO_MERGE_FIX_MARKER = "AUTO-MERGE FIX ROUND"
AUTO_MERGE_HANDOFF_MARKER = "AUTO-MERGE HANDOFF"
REVIEW_LANES = ("codex", "chatgpt", "muse")
LANE_NAMES = {"codex": "Codex", "chatgpt": "ChatGPT", "muse": "Muse"}
REVIEW_DIFF_LIMIT = 150_000
REVIEW_TIMEOUT = timedelta(hours=3)
AUTO_MERGE_STATUS_CAP = 5
STATUS_LOG_LINES = 10
STATUS_LOG_LINES_MIN = 5
REVIEW_PASS = "REVIEW VERDICT: PASS"
REVIEW_FAIL = "REVIEW VERDICT: FAIL"
PR_TESTS_NAME = "PR tests"
AUTHOR_LANES = {"nvidia", "groq", "zen", "gemini", "muse", *REVIEW_LANES}
GEMINI_NOTES = {
    "research/tools/inventory/triage_state.jsonl",
    "research/solutions/TRIAGE_inventory_2026-12.csv",
    "research/solutions/TRIAGE_top50_2026-12.md",
}
CODEX_LOGINS = {"chatgpt-codex-connector", "chatgpt-codex-connector[bot]"}
AUTHOR_LANE_LABEL = "Author lane:"
REVIEW_LANE_LABEL = "Review lane:"
PROTECTED_COMMENT = "Needs Micah's merge: it changes a control file."
PROTECTED_EXACT = {
    "AGENTS.md",
    "TASK.md",
    "opencode.json",
    "phone/phone_runner.py",
}
PROTECTED_PREFIXES = (".github/workflows/", "runner/")
PROTECTED_NAME_PARTS = ("secret", "token", "auth")

HARVEST_REPO = "Opencode-"
HARVEST_PREFIX = "harvest/"
HARVEST_SCRIPT = "phone/harvest/harvest.py"
HARVEST_CHECK = "phone/harvest/check_harvest.py"
HARVEST_CHECK_PASS = "Harvest check passed (check_harvest.py)."
HARVEST_STATE_NAME = "harvest-state.json"
HARVEST_JOB_LIMIT = 5
HARVEST_MAX_LIMIT = 300


def _is_protected_path(path):
    text = str(path or "").strip().replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    text = text.lstrip("/")
    if not text:
        return False
    if text in PROTECTED_EXACT:
        return True
    if any(text.startswith(prefix) for prefix in PROTECTED_PREFIXES):
        return True
    name = posixpath.basename(text).lower()
    if name.startswith("bot-access"):
        return True
    return any(part in name for part in PROTECTED_NAME_PARTS)


def _normalize_lane(value):
    text = str(value or "").strip().lower()
    if text in {"codex", "@codex", *CODEX_LOGINS}:
        return "codex"
    if "nvidia" in text:
        return "nvidia"
    if "groq" in text:
        return "groq"
    if "zen" in text or "opencode" in text or "deepseek" in text:
        return "zen"
    return text


class GitHubError(RuntimeError):
    pass


class MissionStartError(GitHubError):
    def __init__(self, log_tail=""):
        super().__init__("Mission Control server did not start")
        self.log_tail = _redact_log(_redact_shell(log_tail))


def run_cmd(args, cwd=None, input_text=None, timeout=None):
    return subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def _redact(text):
    text = re.sub(r"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]+", "[redacted]", text or "")
    text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[redacted]", text)
    return text


_SHELL_TOKEN_PREFIX = r"(?:gh[pousr]_|github_pat_)"
_SHELL_TOKEN_PATTERN = re.compile(_SHELL_TOKEN_PREFIX + r"[A-Za-z0-9_]+")
_SHELL_SPLIT_TOKEN_PATTERN = re.compile(
    _SHELL_TOKEN_PREFIX + r"[ \t\r]*(\n+)([A-Za-z0-9_]+)"
)
_SHELL_BARE_TOKEN_PATTERN = re.compile(_SHELL_TOKEN_PREFIX + r"(?![A-Za-z0-9_])")
_SHELL_LINE_ENDING_TOKEN_PATTERN = re.compile(_SHELL_TOKEN_PREFIX + r"\s*$")
_SHELL_NAMED_SECRET_PATTERN = re.compile(
    r"\b([A-Za-z0-9_]*(?:KEY|TOKEN|SECRET)[A-Za-z0-9_]*)"
    r"(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|\S+)",
    re.IGNORECASE,
)
_SHELL_EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_SHELL_IPV4_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_SHELL_IPV6_PATTERN = re.compile(
    r"(?<![0-9A-Za-z:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![0-9A-Za-z:])"
)


def _redact_ipv6(match):
    candidate = match.group(0)
    try:
        ipaddress.IPv6Address(candidate)
    except ValueError:
        return candidate
    return "[redacted]"


def _redact_split_token(match):
    return f"[redacted]{match.group(1)}[redacted]"


def _redact_shell(text):
    redacted = text or ""
    redacted = _SHELL_TOKEN_PATTERN.sub("[redacted]", redacted)
    redacted = _SHELL_SPLIT_TOKEN_PATTERN.sub(_redact_split_token, redacted)
    redacted = _SHELL_BARE_TOKEN_PATTERN.sub("[redacted]", redacted)
    for name, value in os.environ.items():
        if value and len(value) >= 4 and re.search(r"KEY|TOKEN|SECRET", name, re.I):
            redacted = redacted.replace(value, "[redacted]")
    redacted = _SHELL_NAMED_SECRET_PATTERN.sub(r"\1\2[redacted]", redacted)
    redacted = _SHELL_EMAIL_PATTERN.sub("[redacted]", redacted)
    redacted = _SHELL_IPV4_PATTERN.sub("[redacted]", redacted)
    redacted = _SHELL_IPV6_PATTERN.sub(_redact_ipv6, redacted)
    return redacted


def _redact_stream(source, target):
    pending = ""
    while True:
        line = source.readline()
        if not line:
            break
        pending += line
        if not line.endswith("\n"):
            continue
        if _SHELL_LINE_ENDING_TOKEN_PATTERN.search(pending):
            continue
        target.write(_redact_shell(pending))
        pending = ""
    if pending:
        target.write(_redact_shell(pending))


def _tail_text(text, limit):
    raw = (text or "").encode("utf-8")
    if len(raw) <= limit:
        return text or ""
    return raw[-limit:].decode("utf-8", "replace")


_LOG_SECRET_PATTERNS = (
    (re.compile(r"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]+"), "[redacted]"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_-]+"), "[redacted]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]+"), "[redacted]"),
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer [redacted]"),
    (
        re.compile(r"(?i)(?<![A-Za-z0-9])(token|key)\s*=\s*(\"[^\"]*\"|'[^']*'|\S+)"),
        r"\1=[redacted]",
    ),
    (re.compile(r"[A-Za-z0-9_-]{32,}"), "[redacted]"),
)
_LOG_IP_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _redact_log(text):
    redacted = text or ""
    for pattern, replacement in _LOG_SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return _LOG_IP_PATTERN.sub("[ip]", redacted)


def _short_commit(directory, run=None, ref="HEAD", *, abbreviation="--short"):
    try:
        result = (run or run_cmd)(
            ["git", "-C", str(directory), "rev-parse", *([abbreviation] if abbreviation else []), ref]
        )
    except OSError:
        return "unknown"
    if result.returncode != 0:
        return "unknown"
    return (result.stdout or "").strip() or "unknown"


@dataclass
class BridgeWorker:
    pid: int
    cwd: Path | None
    started: float | None
    argv: list[str]

    def summary(self):
        started = (datetime.fromtimestamp(self.started, timezone.utc).isoformat()
                   if self.started is not None else "unknown")
        return f"pid {self.pid}, cwd {json.dumps(_redact_shell(str(self.cwd or 'unknown')))}, started {started}"

    def display_argv(self):
        # Unknown arguments and option values can contain arbitrary credentials.
        safe = {"bridge.py", "--repo", "--owner", "--enable-apk-build",
                f"{OWNER}/{BRIDGE_REPO}", OWNER}
        args = []
        for index, arg in enumerate(self.argv):
            name = Path(arg).name
            if (arg in safe or name == "bridge.py"
                    or (index == 0 and re.fullmatch(r"python(?:[0-9.]+)?", name))):
                args.append(_redact_shell(name if arg not in safe else arg))
            else:
                args.append("[redacted]")
        return json.dumps(args)


def _bridge_origin_matches(url):
    text = (url or "").strip()
    if text.endswith(".git"):
        text = text[:-4]
    parts = [part for part in re.split(r"[:/]", text) if part]
    if len(parts) < 2:
        return False
    owner, repo = parts[-2], parts[-1]
    return owner.lower() == OWNER.lower() and repo.lower() == BRIDGE_REPO.lower()


def _bridge_tree_is_dirty(status_output):
    for line in (status_output or "").splitlines():
        if not line.strip():
            continue
        if line.startswith("??"):
            continue
        return True
    return False


def _spawn_detached(args, log_path):
    with open(log_path, "ab") as handle:
        return subprocess.Popen(
            list(args),
            stdin=subprocess.DEVNULL,
            stdout=handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            # Unbuffered, so ~/bridge.log is live and the status job shows current lines.
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )


def _launch_mission_with_log(launcher, log_path):
    # The detached supervisor keeps collecting output across runner updates.
    class RecentOutput:
        def __init__(self, handle):
            self.handle = handle
            self.lines = deque(handle.readlines(), maxlen=200)

        def write(self, text):
            self.lines.extend(_redact_log(text).splitlines(keepends=True))
            self.handle.seek(0)
            self.handle.writelines(self.lines)
            self.handle.truncate()
            self.handle.flush()

    fd = os.open(log_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8", errors="replace") as handle:
        os.fchmod(handle.fileno(), 0o600)
        output = RecentOutput(handle)
        try:
            process = subprocess.Popen(
                ["sh", launcher], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
        except OSError as error:
            output.write(_redact_shell(f"{error}\n"))
            return 1
        previous = signal.signal(signal.SIGTERM, lambda *_: process.terminate())
        try:
            with process.stdout:
                _redact_stream(process.stdout, output)
            return process.wait()
        finally:
            signal.signal(signal.SIGTERM, previous)


def _omniroute_public_snapshot(payload, local_provider=None):
    if not isinstance(payload, dict) or not isinstance(payload.get("providers"), list):
        return None
    clean = {}
    for row in payload["providers"]:
        if not isinstance(row, dict):
            continue
        provider = row.get("provider")
        if local_provider and provider == local_provider:
            provider = "phone-local"
        if not isinstance(provider, str) or provider not in OMNIROUTE_PUBLIC_PROVIDERS:
            continue
        remaining = row.get("percentRemaining")
        state = "unknown"
        if type(remaining) in (float, int) and 0 <= remaining <= 100:
            state = "exhausted" if remaining == 0 else "approaching_limit" if remaining <= 20 else "healthy"
        item = {"provider_id": provider, "state": state}
        reset = row.get("resetAt")
        if isinstance(reset, str) and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})",
            reset,
        ):
            try:
                item["reset_at"] = datetime.fromisoformat(
                    reset.replace("Z", "+00:00")
                ).astimezone(timezone.utc).isoformat()
            except ValueError:
                pass
        previous = clean.get(provider)
        if previous is None or OMNIROUTE_STATES.index(state) < OMNIROUTE_STATES.index(previous["state"]):
            clean[provider] = item
    return [clean[provider] for provider in sorted(clean)]


def _omniroute_command(executable):
    if not os.path.dirname(executable):
        executable = shutil.which(executable) or executable
    path = os.path.realpath(executable)
    shebang = []
    try:
        with open(path, "rb") as script:
            line = script.readline(256)
        if line.startswith(b"#!"):
            shebang = os.fsdecode(line[2:]).split()
    except OSError:
        pass
    if path.endswith((".js", ".cjs", ".mjs")) or (
        shebang and (
            os.path.basename(shebang[0]) == "node"
            or (os.path.basename(shebang[0]) == "env" and "node" in shebang[1:])
        )
    ):
        node = shutil.which("node") or "node"
        return [node, path], node
    return [executable], shebang[0] if shebang else "none (direct execution)"


def _launch_omniroute(log_path, executable="omniroute"):
    # Upstream output may contain credentials. Keep only runner-generated lifecycle events.
    fd = os.open(log_path, os.O_CREAT | os.O_RDWR | O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8", errors="replace") as handle:
        os.fchmod(handle.fileno(), 0o600)
        lines = deque(
            (line for line in handle if re.fullmatch(
                r"[0-9T:+.\-]+ OmniRoute (?:started|exited|could not start)\n", line
            )),
            maxlen=300,
        )

        def record(event):
            lines.append(f"{datetime.now(timezone.utc).isoformat()} OmniRoute {event}\n")
            handle.seek(0)
            handle.writelines(lines)
            handle.truncate()
            handle.flush()

        env = {
            **os.environ, "OMNIROUTE_SERVER_HOST": OMNIROUTE_HOST,
            # API_HOST and HOST default to 0.0.0.0 in OmniRoute; keep every listener on
            # this phone only, so the dashboard (which holds provider keys) isn't on the Wi-Fi.
            "API_HOST": OMNIROUTE_HOST, "HOST": OMNIROUTE_HOST,
            "API_PORT": str(OMNIROUTE_PORT), "DASHBOARD_PORT": str(OMNIROUTE_PORT),
        }
        try:
            command, _ = _omniroute_command(executable)
            process = subprocess.Popen(
                [*command, "serve", "--headless", "--port", str(OMNIROUTE_PORT)],
                cwd=Path(log_path).parent, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            record("could not start")
            return 1

        def stop(_signum, _frame):
            process.terminate()

        signal.signal(signal.SIGTERM, stop)
        record("started")
        code = process.wait()
        record("exited")
        return code


def _process_elapsed_seconds(proc_root, pid):
    try:
        stat = (Path(proc_root) / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    fields = stat.rsplit(")", 1)[-1].split()
    if len(fields) < 20:
        return None
    try:
        start_ticks = int(fields[19])
    except ValueError:
        return None
    try:
        uptime = float((Path(proc_root) / "uptime").read_text(encoding="utf-8").split()[0])
    except (OSError, IndexError, ValueError):
        # Android can deny /proc/uptime to apps; the boot clock is the same count.
        if str(proc_root) != "/proc" or not hasattr(time, "CLOCK_BOOTTIME"):
            return None
        try:
            uptime = time.clock_gettime(time.CLOCK_BOOTTIME)
        except OSError:
            return None
    try:
        hertz = os.sysconf("SC_CLK_TCK")
    except (ValueError, OSError):
        hertz = 100
    return max(0, uptime - start_ticks / hertz)


def _process_age_seconds(proc_root, pid):
    elapsed = _process_elapsed_seconds(proc_root, pid)
    return int(elapsed) if elapsed else None


def _format_age(seconds):
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h {minutes % 60}m"
    return f"{hours // 24}d {hours % 24}h"


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _format_local_time(epoch):
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(epoch)))
    except (OverflowError, OSError, ValueError):
        return "unknown"


def _file_hash(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _parse_time(value):
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_job(body):
    lines = (body or "").splitlines()
    if not lines:
        return "", {}
    first = lines[0].strip()
    if not first.upper().startswith("JOB:"):
        return "", {}
    job_type = first.split(":", 1)[1].strip().lower()
    fields = {}
    for line in lines[1:]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().upper()
        if key:
            fields[key] = value.strip()
    return job_type, fields


# The tool Claude opens issues with adds these two lines after any body it writes (9 Dec 2026:
# shell job workflows #53 was refused with "unexpected text after the fenced sh block").
# Exactly these lines are accepted after the block; anything else still is not.
CLAUDE_FOOTER_LINES = ("---", "_Generated by [Claude Code](https://claude.ai/code)_")


def parse_shell_job(body):
    lines = (body or "").splitlines()
    if not lines:
        return {}, "", "the body is empty"
    first = lines[0].strip()
    if not first.upper().startswith("JOB:"):
        return {}, "", "the first line is not JOB: shell"
    if first.split(":", 1)[1].strip().lower() != "shell":
        return {}, "", "the job is not a shell job"

    fields = {}
    script_lines = []
    trailing = []
    state = "header"
    problem = None
    for line in lines[1:]:
        stripped = line.strip()
        if state == "header":
            if stripped.startswith("```"):
                state = "script"
                continue
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip().upper()
                if key:
                    fields[key] = value.strip()
            continue
        if state == "script":
            if stripped == "```":
                state = "closed"
                continue
            script_lines.append(line)
            continue
        if stripped:
            if stripped.startswith("```"):
                problem = problem or "only one fenced sh block is allowed"
            else:
                trailing.append(stripped)
    if trailing and tuple(trailing) != CLAUDE_FOOTER_LINES:
        problem = problem or "unexpected text after the fenced sh block"
    if state == "script":
        problem = problem or "the fenced sh block is not closed"
    if state == "header":
        problem = problem or "missing a fenced sh block"
    script = "\n".join(script_lines).strip("\n")
    if not script.strip():
        problem = problem or "the script is empty"
    return fields, script, problem


def normalize_repo(value):
    if not value:
        return None
    text = str(value).strip()
    if "/" in text:
        parts = text.split("/")
        if len(parts) != 2 or parts[0].lower() != OWNER.lower():
            return None
        text = parts[1]
    return REPO_LOOKUP.get(text.lower())


def normalize_pr(value):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _strip_diff_path(value):
    text = (value or "").strip()
    if "\t" in text:
        text = text.split("\t", 1)[0].strip()
    if text.startswith(("a/", "b/")):
        text = text[2:]
    return text


def _patch_files(patch_text):
    paths = set()
    symlinks = set()
    current = None
    in_header = False
    for line in (patch_text or "").splitlines():
        if line.startswith("diff --git "):
            match = re.match(r"diff --git a/(.+) b/(.+)$", line)
            current = None
            if match:
                old_path, new_path = match.group(1), match.group(2)
                if old_path != "/dev/null":
                    paths.add(old_path)
                if new_path != "/dev/null":
                    paths.add(new_path)
                current = new_path if new_path != "/dev/null" else old_path
            in_header = True
            continue
        if not in_header:
            continue
        if line.startswith(("@@", "Binary files ", "GIT binary patch")):
            in_header = False
            continue
        if line in {
            "new file mode 120000",
            "new mode 120000",
            "old mode 120000",
            "deleted file mode 120000",
        }:
            if current:
                symlinks.add(current)
            continue
        if line.startswith("--- "):
            path = _strip_diff_path(line[4:])
            if path and path != "/dev/null":
                paths.add(path)
            continue
        if line.startswith("+++ "):
            path = _strip_diff_path(line[4:])
            if path and path != "/dev/null":
                paths.add(path)
    return paths, symlinks


def _patch_path_problem(path):
    if not path:
        return "empty path"
    if path.startswith("/") or "\\" in path:
        return "outside the repository"
    normalized = posixpath.normpath(path)
    if normalized in {".", ".."} or normalized.startswith("../") or normalized.startswith("/"):
        return "outside the repository"
    if normalized == ".github" or normalized.startswith(".github/"):
        return "touches .github/"
    return None


def _validate_patch_path(patch):
    if not patch:
        return "missing PATCH"
    if patch.startswith("/") or "\\" in patch:
        return "PATCH must be a relative path"
    parts = patch.split("/")
    if ".." in parts:
        return "PATCH must not contain .."
    if len(parts) < 2 or parts[0] != "patches":
        return "PATCH must be under patches/"
    if not patch.endswith(".patch"):
        return "PATCH must end in .patch"
    return None


class PhoneRunner:
    def __init__(
        self,
        run=None,
        home=None,
        sleep=None,
        clock=None,
        now=None,
        gh_retries=3,
        poll_seconds=120,
        sweep_seconds=1800,
        base_backoff=2,
        max_backoff=120,
        proc_root=None,
        own_commit=None,
        spawn=None,
        kill=None,
        runner_file=None,
        re_exec=None,
        shell_popen=None,
        shell_killpg=None,
    ):
        self.run = run or run_cmd
        self.home = Path(home) if home else Path.home()
        # Only the real runner (default home) keeps phone/watchdog.sh alive; tests and tools never start it.
        self.start_watchdog = home is None and os.environ.get("PHONE_WATCHDOG") != "0"
        self.repos_dir = self.home / "repos"
        self.stop_file = self.home / "STOP-phone-runner"
        self.lock_file = self.home / ".phone-runner.lock"
        self.sleep = sleep or time.sleep
        self.clock = clock or time.monotonic
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.gh_retries = max(1, int(gh_retries))
        self.poll_seconds = poll_seconds
        self.sweep_seconds = sweep_seconds
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff
        self.proc_root = Path(proc_root) if proc_root else Path("/proc")
        self.own_commit = (
            own_commit
            if own_commit is not None
            else _short_commit(Path(__file__).resolve().parent)
        )
        self.spawn = spawn or _spawn_detached
        self.kill = kill or os.kill
        self.runner_file = Path(runner_file) if runner_file else Path(__file__).resolve()
        self.re_exec = re_exec or os.execv
        self.own_source_hash = _file_hash(self.runner_file)
        self.shell_popen = shell_popen
        self.shell_killpg = shell_killpg
        self.background_threads = []
        self._lock_owned = False
        self._github_ok = False
        self._last_sweep = None
        self._omniroute_last_telemetry = None
        self.card_batches_enabled = os.environ.get("PHONE_CARD_BATCHES") != "0"
        self._author_lanes = {}
        self._pending_reviews = {}
        self._review_started_in_sweep = False

    def log(self, message):
        print(f"[phone-runner] {_redact(str(message))}", flush=True)

    def _backoff(self, attempt):
        delay = min(self.base_backoff * (2 ** attempt), self.max_backoff)
        if delay > 0:
            self.sleep(delay)

    def _safe_error(self, error):
        text = str(error).strip().splitlines()
        return _redact(text[0] if text else type(error).__name__)

    def _gh(self, args, retries=None):
        attempts = self.gh_retries if retries is None else max(1, int(retries))
        last = None
        for attempt in range(attempts):
            result = self.run(["gh"] + list(args))
            if result.returncode == 0:
                self._github_ok = True
                return result
            self._github_ok = False
            last = result
            if attempt + 1 < attempts:
                self._backoff(attempt)
        message = (getattr(last, "stderr", "") or getattr(last, "stdout", "") or "").strip()
        raise GitHubError(_redact(message) or "gh command failed")

    def _gh_json(self, args, default=None):
        result = self._gh(args)
        output = (result.stdout or "").strip()
        if not output:
            return [] if default is None else default
        try:
            return json.loads(output)
        except json.JSONDecodeError as error:
            raise GitHubError(f"could not read gh output: {error}") from error

    def _git(self, args, cwd=None):
        result = self.run(["git"] + list(args), cwd=cwd)
        if result.returncode != 0:
            message = (result.stderr or result.stdout or "").strip()
            raise GitHubError(_redact(message) or "git command failed")
        return result

    def acquire_lock(self):
        for _ in range(2):
            try:
                fd = os.open(str(self.lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    pid_text = self.lock_file.read_text(encoding="utf-8").strip()
                    pid = int(pid_text)
                except (OSError, ValueError):
                    pid = None
                if pid and self._pid_alive(pid):
                    return False
                try:
                    self.lock_file.unlink()
                except OSError:
                    return False
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(str(os.getpid()))
            self._lock_owned = True
            return True
        return False

    def _pid_alive(self, pid):
        try:
            self.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True

    def release_lock(self):
        if not self._lock_owned:
            return
        try:
            pid_text = self.lock_file.read_text(encoding="utf-8").strip()
            if pid_text == str(os.getpid()):
                self.lock_file.unlink()
        except OSError:
            pass
        self._lock_owned = False

    def repo_has_stop(self, repo):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{repo}",
                "--state",
                "open",
                "--search",
                "STOP in:title",
                "--limit",
                "100",
                "--json",
                "title",
            ]
        )
        return any(str(item.get("title", "")).strip().upper().startswith("STOP") for item in issues)

    def is_stopped(self):
        if self.stop_file.exists():
            self._kill_background_jobs()
            return True
        if self.repo_has_stop(WORKFLOWS):
            self._kill_background_jobs()
            return True
        return False

    def list_jobs(self):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{WORKFLOWS}",
                "--state",
                "open",
                "--label",
                "phone-job",
                "--limit",
                "100",
                "--json",
                "number,title,body,author,labels",
            ]
        )
        jobs = []
        for issue in issues:
            author = ((issue.get("author") or {}).get("login") or "").lower()
            labels = {
                str((label or {}).get("name", "")).lower()
                for label in (issue.get("labels") or [])
            }
            if "phone-job" not in labels:
                continue
            job_type, _fields = parse_job(issue.get("body"))
            if job_type == "shell" or author == OWNER.lower():
                issue["repo"] = WORKFLOWS
                jobs.append(issue)
        return sorted(jobs, key=lambda item: int(item.get("number", 0)))

    def comment_issue(self, number, body, repo=WORKFLOWS):
        self._gh(
            [
                "issue",
                "comment",
                str(number),
                "--repo",
                f"{OWNER}/{repo}",
                "--body",
                body,
            ]
        )

    def close_issue(self, number, repo=WORKFLOWS):
        self._gh(["issue", "close", str(number), "--repo", f"{OWNER}/{repo}"])

    def sync_repo(self, repo):
        destination = self.repos_dir / repo
        if (destination / ".git").is_dir():
            self._git(["fetch", "origin"], cwd=destination)
            self._git(["checkout", "main"], cwd=destination)
            self._git(["merge", "--ff-only", "origin/main"], cwd=destination)
            return f"Synced {OWNER}/{repo} (pulled)."
        self.repos_dir.mkdir(parents=True, exist_ok=True)
        self._git(["clone", f"https://github.com/{OWNER}/{repo}.git", str(destination)])
        return f"Synced {OWNER}/{repo} (cloned)."

    def job_sync(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        return self.sync_repo(repo)

    def _read_bridge_log(self, limit=BRIDGE_LOG_LINES):
        path = self.home / BRIDGE_LOG_NAME
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ["no ~/bridge.log"]
        entries = text.splitlines()
        if not entries:
            return ["(empty)"]
        return [_redact_log(entry) for entry in entries[-limit:]]

    def _bridge_workers(self):
        workers = []
        lock_holders = self._bridge_lock_holder_pids()
        try:
            entries = sorted(
                (entry for entry in self.proc_root.iterdir() if entry.name.isdigit()),
                key=lambda entry: int(entry.name),
            )
        except OSError:
            return workers
        for entry in entries:
            try:
                raw = (entry / "cmdline").read_bytes()
            except OSError:
                continue
            argv = [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]
            if not argv or not any(Path(arg).name == "bridge.py" for arg in argv):
                continue
            try:
                cwd = (entry / "cwd").resolve(strict=True)
            except OSError:
                cwd = None
            marker = any(arg.endswith(BRIDGE_PROCESS_MARKER) for arg in argv)
            repo_arg = any(
                arg == "--repo" and value.lower().endswith("/" + BRIDGE_REPO)
                for arg, value in zip(argv, argv[1:])
            )
            python = re.fullmatch(r"python(?:[0-9.]+)?", Path(argv[0]).name)
            if not (marker or repo_arg or (python and self._is_bridge_checkout(cwd))
                    or int(entry.name) in lock_holders):
                continue
            pid = int(entry.name)
            elapsed = _process_elapsed_seconds(self.proc_root, pid)
            started = self._epoch() - elapsed if elapsed is not None else None
            if started is None:
                # A worker this runner started itself: use the time it started it.
                started = getattr(self, "_spawned_bridge_starts", {}).get(pid)
            workers.append(BridgeWorker(pid, cwd, started, argv))
        return workers

    def _bridge_lock_holder_pids(self):
        """Process ids that have a bridge lock file open.

        Inputs: none (reads /proc/<pid>/fd links).
        Outputs: a set of pids; empty when /proc can't be read.
        Errors: none; unreadable entries are skipped.
        """
        targets = {str(self.home / name) for name in BRIDGE_LOCK_NAMES}
        try:
            targets |= {str((self.home / name).resolve()) for name in BRIDGE_LOCK_NAMES}
        except OSError:
            pass
        holders = set()
        try:
            entries = [entry for entry in self.proc_root.iterdir() if entry.name.isdigit()]
        except OSError:
            return holders
        for entry in entries:
            try:
                links = list((entry / "fd").iterdir())
            except OSError:
                continue
            for link in links:
                try:
                    target = os.readlink(link)
                except OSError:
                    continue
                if target in targets:
                    holders.add(int(entry.name))
                    break
        return holders

    def _process_parent_line(self, pid):
        """One line naming the process that started pid, so a respawn loop can be found.

        Inputs: pid.
        Outputs: text like 'parent pid 77: ["bash", "loop.sh"]', or 'parent unknown'.
        Errors: none.
        """
        try:
            stat = (self.proc_root / str(pid) / "stat").read_text(encoding="utf-8")
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return "parent unknown"
        try:
            raw = (self.proc_root / str(ppid) / "cmdline").read_bytes()
            argv = [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]
        except OSError:
            argv = []
        shown = [_redact_shell(Path(arg).name if index == 0 else arg)[:80]
                 for index, arg in enumerate(argv[:6])]
        return f"parent pid {ppid}: {json.dumps(shown) if shown else 'command unknown'}"

    def _bridge_autostart_lines(self):
        """Startup lines that run a bridge.py other than the fixed one.

        Inputs: none (reads ~/.termux/boot/* and shell start files).
        Outputs: report lines; empty when none are found.
        Errors: none.
        """
        files = [self.home / name for name in BRIDGE_AUTOSTART_FILES]
        try:
            files += sorted(path for path in (self.home / ".termux" / "boot").iterdir() if path.is_file())
        except OSError:
            pass
        found = []
        for path in files:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if "bridge.py" in line and BRIDGE_PROCESS_MARKER not in line:
                    shown = _redact_shell(line.strip())[:120]
                    found.append(f"Autostart starts another bridge copy: ~/{path.relative_to(self.home)} "
                                 f"line {number}: {shown}")
        return found

    def _bridge_build_log_tail(self, number=None, limit=BRIDGE_BUILD_LOG_LINES):
        """Last lines of a bridge APK build log, redacted.

        Inputs: number, the build issue number (None: the newest apk-build-*.log in ~); limit.
        Outputs: (log name, list of lines), or (None, []) when there is no log.
        Errors: none; an unreadable log gives (name, ["could not read the log"]).
        """
        if number is not None:
            path = self.home / f"apk-build-{number}.log"
            if not path.is_file():
                return None, []
        else:
            try:
                logs = [entry for entry in self.home.glob("apk-build-*.log") if entry.is_file()]
            except OSError:
                return None, []
            if not logs:
                return None, []
            path = max(logs, key=lambda entry: entry.stat().st_mtime)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return path.name, ["could not read the log"]
        entries = [entry for entry in text.splitlines() if entry.strip()]
        return path.name, [_redact_log(entry)[:300] for entry in entries[-limit:]]

    def _bridge_lock_refusal_line(self):
        for entry in reversed(self._read_bridge_log(200)):
            if "another worker is running" in entry:
                return f"~/bridge.log: {entry.strip()}"
        return None

    def _is_bridge_checkout(self, directory):
        if directory is None:
            return False
        if directory.name in (BRIDGE_HOME_DIR, BRIDGE_REPO):
            return True
        if not (directory / ".git").exists():
            return False
        origin = self.run(["git", "-C", str(directory), "config", "--get", "remote.origin.url"])
        return origin.returncode == 0 and _bridge_origin_matches(origin.stdout)

    def _status_lines(self, log_limit=BRIDGE_LOG_LINES, auto_limit=None, workers=None):
        lines = []
        if workers is None:
            workers = self._bridge_workers()
        if workers:
            age = _process_age_seconds(self.proc_root, workers[0].pid)
            age_text = f" ({_format_age(age)})" if age is not None else ""
            lines.append(f"DeepSeek bridge worker: running{age_text}")
        else:
            lines.append("DeepSeek bridge worker: stopped")
        if len(workers) > 1:
            lines.append(f"Warning: {len(workers)} bridge workers are running.")
        lines.extend(f"Bridge worker {worker.summary()}, argv {worker.display_argv()}, "
                     f"{self._process_parent_line(worker.pid)}" for worker in workers)
        lines.extend(self._bridge_autostart_lines())
        worker_args = None
        bridge_dir = (self.home / BRIDGE_HOME_DIR).resolve()
        bridge_head = self._bridge_head(bridge_dir)
        lines.append(f"Bridge checkout {bridge_dir}: HEAD {bridge_head}")
        for folder in self._bridge_worker_folders(workers):
            head = bridge_head if folder == bridge_dir else self._bridge_head(folder)
            lines.append(f"Bridge worker folder {folder}: HEAD {head}")
        if workers:
            worker_pid, worker_args = workers[0].pid, workers[0].argv
            source = self._bridge_worker_commit(worker_pid, worker_args)
            checkout = bridge_head
            script = self._bridge_script(worker_args, worker_pid)
            version = self._bridge_version(script.parent, source) if script and source else None
            lines.append(f"Bridge worker source: {self._bridge_source_line(source, version)}")
            if source and checkout != "unknown" and not checkout.startswith(source):
                lines.append(f"Warning: running bridge commit {source} differs from checkout {checkout}.")
            elif source is None and script and checkout != "unknown":
                worker_head = self._bridge_head(script.resolve().parent)
                if worker_head not in ("unknown", checkout):
                    lines.append(f"Warning: worker folder HEAD {worker_head} differs from checkout {checkout}.")
        lines.append(self._bridge_heartbeat_line(worker_args))
        lines.append(self._watchdog_restart_line())
        lines.append(self._mission_status())
        lines.append(self._omniroute_status())
        checkout = _short_commit(self.repos_dir / "Opencode-", self.run)
        lines.append(f"Opencode- checkout: {checkout}")
        lines.append(f"Running runner code: {self.own_commit}")
        github_main = _short_commit(
            self.repos_dir / CARD_REPO, self.run, "origin/main"
        )
        lines.append(f"Opencode- main on GitHub: {github_main}")
        update = self._last_runner_update_line()
        lines.append(f"Runner updates: {update}" if update else "Runner updates: none yet")
        lines.extend(self._auto_merge_status_lines(auto_limit))
        lines.append(self._review_failure_status_line())
        access = self._read_shell_access()
        lines.append(f"Shell: {'on' if access['enabled'] else 'off'}")
        accounts = ", ".join(sorted(access["allowed"])) or "(none)"
        lines.append(f"Shell allowed accounts: {accounts}")
        lines.append(f"Last {log_limit} lines of ~/bridge.log:")
        lines.extend(self._read_bridge_log(log_limit))
        lines.append(f"Last {SHELL_AUDIT_LINES} lines of ~/{SHELL_AUDIT_NAME}:")
        lines.extend(self._read_shell_audit_tail())
        return lines

    def _build_log_status_lines(self):
        """The newest APK build log's last lines, for the status reply.

        Inputs: none. Outputs: a heading line and the redacted log lines, or [] when there is no log.
        Errors: none. These lines go after the 40-line status cap, so the end of the log (where a
        build failure is) is never the part that gets cut.
        """
        name, tail = self._bridge_build_log_tail()
        if not name:
            return []
        return [f"Last {len(tail)} lines of ~/{name}:", *tail]

    def job_status(self, fields):
        workers = self._bridge_workers()
        lines = self._status_lines(workers=workers)
        if len(lines) > MAX_SUMMARY_LINES:
            lines = self._status_lines(
                log_limit=STATUS_LOG_LINES,
                workers=workers,
            )
        if len(lines) > MAX_SUMMARY_LINES:
            lines = self._status_lines(
                log_limit=STATUS_LOG_LINES_MIN,
                auto_limit=AUTO_MERGE_STATUS_CAP,
                workers=workers,
            )
        lines = lines[:max(MAX_SUMMARY_LINES, len(workers) + 2)]
        return "\n".join(lines + self._build_log_status_lines())

    def _access_folder(self):
        workers = self._bridge_workers()
        return self._bridge_input_folder(workers[0].argv if workers else None)

    def _read_shell_access(self):
        path = self._access_folder() / SHELL_ACCESS_NAME
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {"enabled": True, "allowed": {OWNER.lower()}, "valid": True, "error": None}
        except OSError as error:
            self.log(f"bot-access.json is unreadable: {self._safe_error(error)}; shell is off")
            return {"enabled": False, "allowed": {OWNER.lower()}, "valid": False, "error": "unreadable"}
        try:
            data = json.loads(raw)
        except ValueError as error:
            self.log(f"bot-access.json is invalid: {self._safe_error(error)}; shell is off")
            return {"enabled": False, "allowed": {OWNER.lower()}, "valid": False, "error": "invalid"}
        if not isinstance(data, dict):
            self.log("bot-access.json is invalid: it is not an object; shell is off")
            return {"enabled": False, "allowed": {OWNER.lower()}, "valid": False, "error": "invalid"}
        enabled = data.get("shell_enabled")
        if not isinstance(enabled, bool):
            self.log("bot-access.json is invalid: shell_enabled is not true or false; shell is off")
            return {"enabled": False, "allowed": {OWNER.lower()}, "valid": False, "error": "invalid"}
        allowed_raw = data.get("allowed_authors")
        allowed = {OWNER.lower()}
        if isinstance(allowed_raw, list):
            listed = {
                str(item).strip().lower()
                for item in allowed_raw
                if isinstance(item, str) and str(item).strip()
            }
            allowed = listed or {OWNER.lower()}
        return {"enabled": enabled, "allowed": allowed, "valid": True, "error": None}

    @staticmethod
    def _shell_timeout(value):
        try:
            timeout = int(str(value).strip())
        except (TypeError, ValueError):
            return SHELL_DEFAULT_TIMEOUT
        if timeout <= 0:
            return SHELL_DEFAULT_TIMEOUT
        return min(timeout, SHELL_MAX_TIMEOUT)

    def _expand_shell_cwd(self, value):
        text = str(value or "~").strip() or "~"
        if text == "~":
            return self.home
        if text.startswith("~/"):
            return self.home / text[2:]
        return Path(text)

    def _shell_log_path(self, number):
        name = str(number) if number is not None else "unknown"
        return self.home / SHELL_LOG_DIR / f"{name}.log"

    def _home_relative(self, path):
        try:
            return Path(path).relative_to(self.home).as_posix()
        except ValueError:
            return None

    def _refuse_symlinked_path(self, destination, relative, label):
        if self._path_is_symlink(destination, relative):
            self.log(f"refused to write {label}: {relative} is a symlink")
            return True
        return False

    def _write_text_safely(self, path, text, destination, relative, label):
        if self._refuse_symlinked_path(destination, relative, label):
            return False
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | O_NOFOLLOW
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(str(path), flags, 0o600), "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError as error:
            self.log(f"could not write {label}: {self._safe_error(error)}")
            return False
        return True

    def _open_for_append(self, path, destination, relative, label):
        if self._refuse_symlinked_path(destination, relative, label):
            return None
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | O_NOFOLLOW
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            return os.fdopen(os.open(str(path), flags, 0o600), "a", encoding="utf-8")
        except OSError as error:
            self.log(f"could not write {label}: {self._safe_error(error)}")
            return None

    def _background_path(self):
        return self.home / SHELL_BACKGROUND_NAME

    def _read_background_jobs(self):
        try:
            raw = self._background_path().read_text(encoding="utf-8")
        except OSError:
            return []
        try:
            data = json.loads(raw)
        except ValueError:
            return []
        if not isinstance(data, list):
            return []
        return [entry for entry in data if isinstance(entry, dict)]

    def _write_background_jobs(self, jobs):
        self._write_text_safely(
            self._background_path(),
            json.dumps(jobs, ensure_ascii=False, sort_keys=True) + "\n",
            self.home,
            SHELL_BACKGROUND_NAME,
            SHELL_BACKGROUND_NAME,
        )

    def _process_group(self, pid):
        if pid is None:
            return None
        try:
            return os.getpgid(int(pid))
        except (OSError, TypeError, ValueError):
            return int(pid)

    def _record_background_job(self, pid, number, author):
        jobs = self._read_background_jobs()
        jobs.append(
            {
                "pid": pid,
                "pgid": self._process_group(pid),
                "issue": number,
                "author": author,
                "started": self.now().isoformat(timespec="seconds"),
            }
        )
        self._write_background_jobs(jobs)

    def _background_entry_is_live(self, job):
        try:
            pid = int(job.get("pid"))
            pgid = int(job.get("pgid") or job.get("pid"))
        except (TypeError, ValueError):
            return False
        if not self._pid_alive(pid):
            return False
        try:
            return os.getpgid(pid) == pgid
        except OSError:
            return False

    def _prune_background_job(self, pid, process=None):
        poller = getattr(process, "poll", None) if process is not None else None
        if poller is not None:
            try:
                poller()
            except OSError:
                pass
        try:
            pid = int(pid)
        except (TypeError, ValueError):
            return
        if self._pid_alive(pid):
            return
        jobs = self._read_background_jobs()
        kept = [job for job in jobs if job.get("pid") != pid]
        if len(kept) != len(jobs):
            self._write_background_jobs(kept)

    def _kill_background_jobs(self):
        jobs = self._read_background_jobs()
        if not jobs:
            return
        killpg = self.shell_killpg or os.killpg
        for job in jobs:
            if not self._background_entry_is_live(job):
                continue
            pgid = int(job.get("pgid") or job.get("pid"))
            try:
                killpg(pgid, signal.SIGKILL)
            except OSError:
                pass
            self._access_event("finished", job.get("issue"), job.get("author"), reason="stopped")
        self._write_background_jobs([])

    def _shell_toggle_is_off(self):
        path = self._access_folder() / SHELL_ACCESS_NAME
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return False
        except OSError:
            return True
        try:
            data = json.loads(raw)
        except ValueError:
            return True
        if not isinstance(data, dict):
            return True
        enabled = data.get("shell_enabled")
        if not isinstance(enabled, bool):
            return True
        return enabled is False

    def _append_access_log(self, event):
        folder = self._access_folder()
        path = folder / SHELL_ACCESS_LOG_NAME
        lines = []
        if path.exists():
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                lines = []
        lines.append(json.dumps(event, ensure_ascii=False, sort_keys=True))
        self._write_text_safely(
            path,
            "\n".join(lines[-SHELL_ACCESS_LOG_MAX:]) + "\n",
            folder,
            SHELL_ACCESS_LOG_NAME,
            SHELL_ACCESS_LOG_NAME,
        )

    def _access_event(self, event, number, author, **extra):
        payload = {
            "event": event,
            "time": self.now().isoformat(timespec="seconds"),
            "issue": number,
            "author": author,
        }
        payload.update(extra)
        self._append_access_log(payload)

    def _append_shell_audit(self, number, author, script_hash, cwd, exit_code, duration):
        stamp = _format_local_time(self._epoch())
        line = (
            f"{stamp} local | issue={number} | author={author} | "
            f"sha256={script_hash} | cwd={cwd} | exit={exit_code} | duration={duration:.2f}s"
        )
        handle = self._open_for_append(
            self.home / SHELL_AUDIT_NAME,
            self.home,
            SHELL_AUDIT_NAME,
            SHELL_AUDIT_NAME,
        )
        if handle is None:
            return
        with handle:
            handle.write(_redact_shell(line) + "\n")

    def _read_shell_audit_tail(self):
        try:
            lines = (self.home / SHELL_AUDIT_NAME).read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
        except OSError:
            return ["no ~/phone-shell-audit.log"]
        if not lines:
            return ["(empty)"]
        return [_redact_shell(line) for line in lines[-SHELL_AUDIT_LINES:]]

    def _shell_execute(self, script, cwd, timeout):
        started = self.clock()
        popen = self.shell_popen or subprocess.Popen
        killpg = self.shell_killpg or os.killpg
        process = popen(
            ["bash", "-lc", script],
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        timed_out = False
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            pid = getattr(process, "pid", None)
            if pid is not None:
                try:
                    killpg(pid, signal.SIGKILL)
                except OSError:
                    pass
            try:
                output, _ = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                output = ""
        duration = self.clock() - started
        return getattr(process, "returncode", None), output or "", duration, timed_out

    def _shell_start_background(self, script, cwd, log_path, number=None, author=None):
        popen = self.shell_popen or subprocess.Popen
        process = popen(
            ["nohup", "bash", "-lc", script],
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        pid = getattr(process, "pid", None)
        if number is not None:
            self._record_background_job(pid, number, author)
        thread = threading.Thread(
            target=self._write_background_output,
            args=(process, log_path),
            daemon=True,
        )
        thread.start()
        self.background_threads.append(thread)
        return pid

    def _write_background_output(self, process, log_path):
        pid = getattr(process, "pid", None)
        stream = getattr(process, "stdout", None)
        if stream is None:
            self._prune_background_job(pid, process)
            return
        relative = self._home_relative(log_path)
        if relative is None:
            self.log(f"refused to write {log_path}: it is not in the home folder")
            self._prune_background_job(pid, process)
            return
        handle = self._open_for_append(log_path, self.home, relative, str(log_path))
        if handle is None:
            self._prune_background_job(pid, process)
            return
        try:
            with handle:
                _redact_stream(stream, handle)
        except OSError as error:
            self.log(f"could not write {log_path}: {self._safe_error(error)}")
        finally:
            try:
                stream.close()
            except OSError:
                pass
            self._prune_background_job(pid, process)

    def _shell_result_comment(self, cwd, exit_code, duration, timed_out, timeout, output, log_path):
        exit_text = "unknown" if exit_code is None else str(exit_code)
        if timed_out:
            header = (
                f"Shell job timed out after {timeout}s and was killed "
                f"(exit {exit_text}, {duration:.1f}s)."
            )
        else:
            header = f"Shell job finished: exit {exit_text}, {duration:.1f}s."
        lines = [header, f"CWD: {cwd}", f"Log: {log_path}"]
        tail = _tail_text(output, SHELL_OUTPUT_BYTES)
        if tail.strip():
            lines.append("")
            lines.append(tail)
        return "\n".join(lines)

    def job_shell(self, issue):
        number = issue.get("number")
        author = ((issue.get("author") or {}).get("login") or "").strip()
        author_key = author.lower()
        repo = normalize_repo(issue.get("repo") or WORKFLOWS)

        def refuse(reason, message):
            self._access_event("refused", number, author, reason=reason)
            return f"refused: {message}"

        if repo != WORKFLOWS:
            return refuse("wrong repo", f"shell jobs are only accepted in {OWNER}/{WORKFLOWS}")
        if "labels" in issue:
            labels = {
                str((label or {}).get("name", "")).lower()
                for label in (issue.get("labels") or [])
            }
            if "phone-job" not in labels:
                return refuse("bad format", "shell jobs need the phone-job label")

        access = self._read_shell_access()
        if not access["enabled"]:
            result = refuse("shell off", "shell is switched off in the Folder Agent app")
            self._kill_background_jobs()
            return result
        if author_key not in access["allowed"]:
            return refuse("not allowed", "this account is not allowed to run shell jobs")

        fields, script, problem = parse_shell_job(issue.get("body"))
        why = str(fields.get("WHY") or "").strip()
        if not why:
            return refuse("no WHY", "shell jobs need a one-line WHY")
        if len(why) > SHELL_WHY_MAX:
            return refuse("bad format", f"WHY must be {SHELL_WHY_MAX} characters or fewer")
        if problem:
            return refuse("bad format", f"bad format: {problem}")

        timeout = self._shell_timeout(fields.get("TIMEOUT"))
        cwd = self._expand_shell_cwd(fields.get("CWD"))
        background = str(fields.get("BACKGROUND") or "").strip().lower() == "yes"
        script_hash = hashlib.sha256(script.encode("utf-8")).hexdigest()
        log_path = self._shell_log_path(number)
        log_relative = self._home_relative(log_path)
        if log_relative is None:
            self.log(f"refused to write {log_path}: it is not in the home folder")
            return refuse("unsafe path", f"the shell log path {log_path} is not in the home folder")
        if self._refuse_symlinked_path(self.home, log_relative, str(log_path)):
            return refuse("unsafe path", f"the shell log path {log_path} is a symlink")
        if background and self._refuse_symlinked_path(
            self.home, SHELL_BACKGROUND_NAME, SHELL_BACKGROUND_NAME
        ):
            return refuse("unsafe path", f"~/phone-shell-background.json is a symlink")

        self._access_event(
            "granted",
            number,
            author,
            why=_redact_shell(why),
            cwd=_redact_shell(str(cwd)),
            sha256=script_hash,
            script=_redact_shell(script[:SHELL_PREVIEW_CHARS]),
        )

        if background:
            try:
                pid = self._shell_start_background(script, cwd, log_path, number, author)
            except OSError as error:
                return f"Shell job could not start: {self._safe_error(error)}"
            self._append_shell_audit(number, author, script_hash, cwd, "running", 0.0)
            return (
                f"Shell job started in the background: pid {pid}\n"
                f"CWD: {cwd}\n"
                f"Log: {log_path}"
            )

        try:
            exit_code, output, duration, timed_out = self._shell_execute(script, cwd, timeout)
        except OSError as error:
            return f"Shell job could not start: {self._safe_error(error)}"
        redacted = _redact_shell(output)
        self._write_text_safely(log_path, redacted, self.home, log_relative, str(log_path))
        self._append_shell_audit(number, author, script_hash, cwd, exit_code, duration)
        self._access_event("finished", number, author, exit_code=exit_code, duration=round(duration, 2))
        return self._shell_result_comment(
            cwd, exit_code, duration, timed_out, timeout, redacted, log_path
        )

    def _bridge_heartbeat_line(self, worker_args):
        heartbeat = self._read_bridge_heartbeat(worker_args)
        if heartbeat is None:
            return "Bridge heartbeat: none (the worker has not written one)"
        updated_at = heartbeat.get("updated_at")
        if not _is_number(updated_at):
            return "Bridge heartbeat: unreadable"
        age = max(0, int(self._epoch() - float(updated_at)))
        streak = heartbeat.get("failure_streak")
        streak_text = str(int(streak)) if _is_number(streak) else "unknown"
        last_ok_at = heartbeat.get("last_ok_at")
        last_ok_text = _format_local_time(last_ok_at) if _is_number(last_ok_at) else "unknown"
        return _redact_log(
            f"Bridge heartbeat: {_format_age(age)} old "
            f"(failure streak {streak_text}, last OK {last_ok_text})"
        )

    def _watchdog_restart_line(self):
        state = self._load_watchdog_state()
        last = state.get("last")
        if not last:
            return "Watchdog last restart: none"
        return _redact_log(
            f"Watchdog last restart: {_format_local_time(last.get('at'))} "
            f"({last.get('reason') or 'no reason given'})"
        )

    def job_test(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        command = TEST_COMMANDS.get(repo)
        if not command:
            return f"No test command for {repo}."
        try:
            self.sync_repo(repo)
        except GitHubError as error:
            return f"Sync failed for {repo}: {self._safe_error(error)}"
        destination = self.repos_dir / repo
        result = self.run(command, cwd=destination)
        ok = result.returncode == 0
        header = f"Tests for {repo}: {'PASSED' if ok else 'FAILED'} (exit {result.returncode})"
        output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()
        lines = [header]
        if output:
            room = MAX_SUMMARY_LINES - 2
            lines.append("")
            lines.extend(output[-room:])
        return "\n".join(lines[:MAX_SUMMARY_LINES])

    def _read_origin_patch(self, patch):
        source = self.repos_dir / "Opencode-"
        self.sync_repo("Opencode-")
        sha = (self._git(["rev-parse", "origin/main"], cwd=source).stdout or "").strip()
        patch_text = (self._git(["show", f"origin/main:{patch}"], cwd=source).stdout or "")
        return sha, patch_text

    @staticmethod
    def _path_is_symlink(destination, path):
        current = Path(destination)
        for part in path.split("/"):
            if part in {"", "."}:
                continue
            current = current / part
            if current.is_symlink():
                return True
        return False

    @staticmethod
    def _write_patch(patch_text):
        handle = tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False, encoding="utf-8")
        try:
            handle.write(patch_text)
        finally:
            handle.close()
        return handle.name

    @staticmethod
    def _apply_body(patch, sha, test_ok, test_exit, test_output):
        lines = []
        if test_exit is not None and not test_ok:
            lines.append(f"Tests failed (exit {test_exit}).")
            lines.append("")
        lines.append(
            f"Applied by the phone runner from Opencode-/{patch} at commit {sha}. "
            "The patch was written by OpenCode."
        )
        if test_exit is not None:
            lines.append("")
            lines.append(f"Tests: {'PASSED' if test_ok else 'FAILED'} (exit {test_exit})")
            output_lines = (test_output or "").splitlines()
            if output_lines:
                lines.append("")
                lines.extend(output_lines[-MAX_SUMMARY_LINES:])
        return "\n".join(lines)

    def job_apply(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo or repo not in APPLY_REPOS:
            return f"refused: repository not allowed for apply: {fields.get('REPO', '')}".strip()

        patch = str(fields.get("PATCH") or "").strip()
        patch_problem = _validate_patch_path(patch)
        if patch_problem:
            return f"refused: {patch_problem}: {patch}".strip()

        branch = str(fields.get("BRANCH") or "").strip()
        if not branch or not re.fullmatch(r"[A-Za-z0-9_/-]+", branch):
            return f"refused: invalid branch: {branch}".strip()
        full_branch = f"phone/{branch}"

        title = str(fields.get("TITLE") or "").strip()
        if not title:
            return "refused: missing TITLE"

        try:
            sha, patch_text = self._read_origin_patch(patch)
        except GitHubError as error:
            return f"refused: could not read {patch} from Opencode- origin/main: {self._safe_error(error)}"
        if not patch_text.strip():
            return f"refused: patch is empty on Opencode- origin/main: {patch}"

        paths, symlinks = _patch_files(patch_text)
        if not paths:
            return f"refused: patch does not name any files: {patch}"
        for path in sorted(paths):
            problem = _patch_path_problem(path)
            if problem:
                return f"refused: patch {problem}: {path}"
        if symlinks:
            return f"refused: patch touches a symlink: {sorted(symlinks)[0]}"

        try:
            self.sync_repo(repo)
        except GitHubError as error:
            return f"Sync failed for {repo}: {self._safe_error(error)}"
        destination = self.repos_dir / repo

        for path in sorted(paths):
            if self._path_is_symlink(destination, path):
                return f"refused: patch touches a symlink: {path}"

        try:
            try:
                existing = self._git(["ls-remote", "--heads", "origin", full_branch], cwd=destination)
            except GitHubError as error:
                return f"Could not check branch {full_branch}: {self._safe_error(error)}"
            if (existing.stdout or "").strip():
                return f"refused: branch already exists on the remote: {full_branch}"

            try:
                self._git(["checkout", "-B", full_branch, "origin/main"], cwd=destination)
                temp_patch = self._write_patch(patch_text)
                try:
                    self._git(["apply", "--check", temp_patch], cwd=destination)
                    self._git(["apply", "--index", temp_patch], cwd=destination)
                finally:
                    try:
                        os.unlink(temp_patch)
                    except OSError:
                        pass
                self._git(["commit", "-m", title], cwd=destination)
            except GitHubError as error:
                return f"Patch did not apply to {repo}: {self._safe_error(error)}"

            test_ok = None
            test_exit = None
            test_output = ""
            if repo in TEST_COMMANDS:
                test_result = self.run(TEST_COMMANDS[repo], cwd=destination)
                test_ok = test_result.returncode == 0
                test_exit = test_result.returncode
                test_output = ((test_result.stdout or "") + "\n" + (test_result.stderr or "")).strip()

            body = self._apply_body(patch, sha, test_ok, test_exit, test_output)
            try:
                self._git(["push", "origin", full_branch], cwd=destination)
                created = self._gh(
                    [
                        "pr",
                        "create",
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--base",
                        "main",
                        "--head",
                        full_branch,
                        "--title",
                        title,
                        "--body",
                        body,
                    ]
                )
            except GitHubError as error:
                return f"Apply failed for {repo}: {self._safe_error(error)}"
            url = (created.stdout or "").strip().splitlines()
            link = url[-1] if url else ""
            return f"Applied {repo} on {full_branch}. Pull request: {link or '(no link returned)'}"
        finally:
            self._git(["checkout", "main"], cwd=destination)

    def pr_data(self, repo, number):
        data = self._gh_json(
            [
                "pr",
                "view",
                str(number),
                "--repo",
                f"{OWNER}/{repo}",
                "--json",
                "number,title,body,state,isDraft,isCrossRepository,mergeable,mergeStateStatus,"
                "labels,headRefName,headRepository,headRepositoryOwner,commits,"
                "statusCheckRollup,comments,reviews,files,changedFiles,headRefOid,url",
            ],
            default={},
        )
        if not isinstance(data, dict) or not data:
            raise GitHubError(f"could not read pull request {repo}#{number}")
        return data

    @staticmethod
    def _newest_commit_time(pr):
        commits = pr.get("commits") or []
        times = [_parse_time(commit.get("committedDate") or commit.get("authoredDate")) for commit in commits]
        times = [item for item in times if item is not None]
        return max(times) if times else None

    @staticmethod
    def _all_checks_pass(pr):
        for check in pr.get("statusCheckRollup") or []:
            typename = check.get("__typename")
            state = str(check.get("state") or "").upper()
            status = str(check.get("status") or "").upper()
            conclusion = str(check.get("conclusion") or "").upper()
            if typename == "StatusContext" or (state and not status):
                if state != "SUCCESS":
                    return False, f"status check not successful: {check.get('context', state)}"
                continue
            if status and status != "COMPLETED":
                return False, f"check still running: {check.get('name', status)}"
            if conclusion in {"FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE"}:
                return False, f"check failed or cancelled: {check.get('name', conclusion)}"
        return True, ""

    @staticmethod
    def _pr_tests_pass(pr):
        """The PR tests workflow has to have passed on this commit."""
        for check in pr.get("statusCheckRollup") or []:
            names = {
                str(check.get("name") or "").strip().lower(),
                str(check.get("context") or "").strip().lower(),
                str(check.get("workflowName") or "").strip().lower(),
            }
            if PR_TESTS_NAME.lower() not in names:
                continue
            typename = check.get("__typename")
            state = str(check.get("state") or "").upper()
            status = str(check.get("status") or "").upper()
            conclusion = str(check.get("conclusion") or "").upper()
            if typename == "StatusContext" or (state and not status):
                if state == "SUCCESS":
                    return True, ""
                continue
            if status and status != "COMPLETED":
                continue
            if conclusion == "SUCCESS":
                return True, ""
        return False, f"no successful {PR_TESTS_NAME} check on the newest commit"

    @staticmethod
    def _checks_pass(pr):
        """Every check is green and the PR tests workflow passed."""
        passed, reason = PhoneRunner._all_checks_pass(pr)
        if not passed:
            return False, reason
        return PhoneRunner._pr_tests_pass(pr)

    @staticmethod
    def _has_ready_comment(pr, newest):
        for comment in pr.get("comments") or []:
            author = ((comment.get("author") or {}).get("login") or "").lower()
            created = _parse_time(comment.get("createdAt"))
            if (
                author == OWNER.lower()
                # ChatGPT replies use the owner account. A review quoting the
                # manual approval phrase must never bypass review checks.
                and READY_TEXT in str(comment.get("body") or "")
                and "REVIEW VERDICT:" not in str(comment.get("body") or "")
                and created is not None
                and newest is not None
                and created > newest
            ):
                return True
        return False

    @staticmethod
    def _has_independent_review(pr, newest):
        actions_logins = {"github-actions", "github-actions[bot]"}
        for comment in pr.get("comments") or []:
            author = ((comment.get("author") or {}).get("login") or "").lower()
            created = _parse_time(comment.get("createdAt"))
            if created is None or newest is None or created <= newest:
                continue
            body = str(comment.get("body") or "")
            if author in CODEX_LOGINS and CODEX_TEXT in body:
                return True
            if author in actions_logins and "APPROVED" in body:
                return True
        for review in pr.get("reviews") or []:
            author = ((review.get("author") or {}).get("login") or "").lower()
            submitted = _parse_time(review.get("submittedAt"))
            if submitted is None or newest is None or submitted <= newest:
                continue
            body = str(review.get("body") or "")
            if author in CODEX_LOGINS and CODEX_TEXT in body:
                return True
        return False

    @staticmethod
    def _is_card_only_files(files):
        if not files:
            return False
        has_card = False
        for item in files:
            item = item or {}
            path = str(item.get("path") or item.get("filename") or "")
            if path == STATUS_CSV_PATH:
                continue
            if path.startswith(CARDS_PREFIX):
                has_card = True
                continue
            return False
        return has_card

    @staticmethod
    def _pr_has_comment(pr, marker):
        return any(
            marker in str((comment or {}).get("body") or "")
            for comment in (pr.get("comments") or [])
        )

    @staticmethod
    def _lane_value(body, label):
        name = re.escape(label.rstrip(":"))
        match = re.search(
            rf"(?im)^[ \t*]*{name}[ \t*]*:[ \t]*(.+?)[ \t*]*$",
            str(body or ""),
        )
        return match.group(1).strip() if match else ""

    @staticmethod
    def _comment_author(comment):
        return str(((comment or {}).get("author") or {}).get("login") or "").strip()

    @staticmethod
    def _runner_comments(pr, marker):
        """Match only owner comments headed by the runner's exact marker."""
        return [
            comment for comment in pr.get("comments") or []
            if PhoneRunner._comment_author(comment).lower() == OWNER.lower()
            and str(comment.get("body") or "").splitlines()[:1] == [marker]
        ]

    @staticmethod
    def _lane_record(pr):
        """The author lane the runner pinned in a comment of its own."""
        for comment in PhoneRunner._runner_comments(pr, AUTO_MERGE_LANE_MARKER):
            value = PhoneRunner._lane_value(comment["body"], AUTHOR_LANE_LABEL)
            if value:
                return value
        return ""

    @staticmethod
    def _runner_requests(pr, newest=None):
        """The runner's own review requests, oldest first."""
        found = []
        for comment in PhoneRunner._runner_comments(pr, AUTO_MERGE_REVIEW_MARKER):
            created = _parse_time((comment or {}).get("createdAt"))
            if created is None:
                continue
            if newest is not None and created <= newest:
                continue
            found.append((created, comment))
        found.sort(key=lambda item: item[0])
        return found

    def _author_lane(self, repo, number, pr):
        """The author lane, pinned by the runner the first time it sees the pull request."""
        recorded = _normalize_lane(self._lane_record(pr))
        if recorded:
            return recorded if recorded in AUTHOR_LANES else ""
        lane = self._author_lanes.get((repo, number))
        if lane:
            return lane
        if self._runner_requests(pr):
            return ""
        lane = _normalize_lane(self._lane_value(pr.get("body"), AUTHOR_LANE_LABEL))
        if lane not in AUTHOR_LANES:
            return ""
        self._comment_pull_request(
            repo,
            number,
            f"{AUTO_MERGE_LANE_MARKER}\n{AUTHOR_LANE_LABEL} {lane}",
        )
        self._author_lanes[(repo, number)] = lane
        return lane

    @staticmethod
    def _comment_number(comment):
        text = f"{str((comment or {}).get('url') or '')} {str((comment or {}).get('id') or '')}"
        match = re.search(r"issuecomment-(\d+)", text)
        if match:
            return match.group(1)
        number = str((comment or {}).get("id") or "").strip()
        return number if number.isdigit() else ""

    def _codex_review(self, repo, pr, requested):
        """The connector updates one summary in place, without a request ID."""
        latest = None
        for comment in pr.get("comments") or []:
            if self._comment_author(comment).lower() not in CODEX_LOGINS:
                continue
            body = comment.get("body") or ""
            # A task reply can quote a summary. Only read the leading marker
            # of the connector's own summary, never a quoted example.
            marker = re.match(
                r"\s*(?:<!-- codex-pull-request-review-summary -->\s*)?"
                r"<!-- codex-review-state:v1 (.+?) -->", body,
            )
            if not marker or body.count("<!-- codex-review-state:") != 1:
                continue
            try:
                review = json.loads(marker.group(1))["code_review"]
            except (ValueError, KeyError, TypeError):
                continue
            if (not isinstance(review, dict) or review.get("status") != "completed"
                    or review.get("commit_sha") != pr["headRefOid"]
                    or not isinstance(review.get("has_unresolved_findings"), bool)):
                continue
            updated = comment.get("updatedAt") or comment.get("lastEditedAt")
            comment_id = self._comment_number(comment)
            if not updated and comment_id:
                # gh pr view omits the edit time. Check the same body against
                # GitHub's edit timestamp before accepting a reused summary.
                try:
                    current = self._gh_json([
                        "api", f"repos/{OWNER}/{repo}/issues/comments/{comment_id}"
                    ], default={})
                except GitHubError as error:
                    self.log(f"could not verify Codex summary: {self._safe_error(error)}")
                    continue
                if current.get("body") != body or not current.get("updated_at"):
                    continue
                updated = current.get("updated_at")
            at = _parse_time(updated or comment.get("createdAt"))
            if not at or not requested < at <= requested + REVIEW_TIMEOUT:
                continue
            verdict = REVIEW_FAIL if review["has_unresolved_findings"] else REVIEW_PASS
            if latest is None or at > latest[0]:
                latest = (at, verdict)
        return latest[1] if latest else None

    def _auto_merge_review(self, repo, pr, request, lane):
        """Only accept a verdict addressed to this request on this exact head."""
        request_id = self._comment_number(request)
        if not request_id:
            return None
        requested = _parse_time(request.get("createdAt"))
        if lane == "codex":
            return self._codex_review(repo, pr, requested)
        if lane not in {"chatgpt", "muse"}:
            return None
        # Manual replies are posted through the owner account. Never infer identity from a
        # label, a claimed lane in a reply, or a generic Actions bot comment.
        latest = None
        for reply in (pr.get("comments") or []) + (pr.get("reviews") or []):
            author = self._comment_author(reply).lower()
            body = str(reply.get("body") or "")
            created = _parse_time(reply.get("submittedAt") or reply.get("createdAt"))
            if (not created or not requested < created <= requested + REVIEW_TIMEOUT
                    or reply.get("state") == "DISMISSED"):
                continue
            lines = [line.strip() for line in body.splitlines()]
            verdicts = [line for line in lines if line.startswith("REVIEW VERDICT:")]
            if verdicts not in ([REVIEW_PASS], [REVIEW_FAIL]):
                continue
            if author != OWNER.lower():
                self.log(f"auto-merge: ignoring REVIEW VERDICT from {author or 'unknown'}")
                continue
            expected = {
                "Review request:": request_id,
                "Review head:": pr["headRefOid"],
                REVIEW_LANE_LABEL: lane,
            }
            if any([line for line in lines if line.startswith(key)] != [f"{key} {value}"]
                   for key, value in expected.items()):
                continue
            if reply.get("state") == "CHANGES_REQUESTED" and verdicts == [REVIEW_PASS]:
                continue
            if latest is None or created > latest[0]:
                latest = (created, verdicts[0])
        return latest[1] if latest else None

    @staticmethod
    def _auto_merge_files(pr):
        files = []
        for item in pr.get("files") or []:
            item = item or {}
            files.append(str(item.get("path") or item.get("filename") or ""))
        return files

    def _auto_merge_stopped(self, repo):
        if self.stop_file.exists():
            return True
        if self.repo_has_stop(WORKFLOWS):
            return True
        return repo != WORKFLOWS and self.repo_has_stop(repo)

    def _auto_merge_common_checks(self, repo, pr):
        if pr.get("isDraft"):
            return False, "pull request is a draft"
        labels = {
            str((label or {}).get("name", "")).strip().lower()
            for label in (pr.get("labels") or [])
        }
        blocked = labels & STOP_LABELS
        if blocked:
            return False, f"blocked label: {sorted(blocked)[0]}"
        head_owner = ((pr.get("headRepositoryOwner") or {}).get("login") or "").lower()
        head_repo = ((pr.get("headRepository") or {}).get("name") or "").lower()
        if (
            pr.get("isCrossRepository")
            or head_owner != OWNER.lower()
            or head_repo != repo.lower()
        ):
            return False, "pull request comes from a fork"
        if str(pr.get("mergeable") or "").upper() != "MERGEABLE":
            return False, "pull request does not merge cleanly"
        if str(pr.get("mergeStateStatus") or "").upper() in {"DIRTY", "UNKNOWN"}:
            return False, "pull request merge state is not ready"
        if not (pr.get("statusCheckRollup") or []):
            return False, "no CI checks on the newest commit"
        checks_ok, check_reason = self._checks_pass(pr)
        if not checks_ok:
            return False, check_reason
        newest = self._newest_commit_time(pr)
        if newest is None:
            return False, "pull request has no commits"
        return True, newest

    @staticmethod
    def _review_prompt(author_lane, review_lane, head):
        if review_lane == "codex":
            return (
                f"{AUTO_MERGE_REVIEW_MARKER}\n@codex review\n"
                f"{AUTHOR_LANE_LABEL} {author_lane}\n"
                f"Review head: {head}\n{REVIEW_LANE_LABEL} codex"
            )
        if review_lane not in {"chatgpt", "muse"}:
            raise ValueError("unsupported review lane")
        return (
            f"{AUTO_MERGE_REVIEW_MARKER}\n"
            f"{LANE_NAMES[review_lane]}, please review this pull request independently. Do not push changes. "
            "Follow AGENTS.md. Read the issue and diff, run tests and report "
            "met or not met for each numbered requirement.\n"
            f"{AUTHOR_LANE_LABEL} {author_lane}\n"
            "Reply with these three lines, replacing <id> with this comment's "
            "numeric issuecomment ID, then exactly one verdict line.\n"
            "Review request: <id>\n"
            f"Review head: {head}\n"
            f"{REVIEW_LANE_LABEL} {review_lane}\n"
            f"Use {REVIEW_PASS} or {REVIEW_FAIL}. On failure list the findings."
        )

    @staticmethod
    def _handoff_comment(reason="the review failed twice"):
        return (
            f"{AUTO_MERGE_HANDOFF_MARKER}\n"
            f"Auto-merge stopped: {reason}. Micah (@{OWNER}), this needs your merge."
        )

    def _comment_pull_request(self, repo, number, body):
        self._gh(
            [
                "pr",
                "comment",
                str(number),
                "--repo",
                f"{OWNER}/{repo}",
                "--body",
                body,
            ]
        )

    def _auto_merge_state_path(self):
        return self.home / AUTO_MERGE_STATE_NAME

    def _load_auto_merge_state(self):
        try:
            data = json.loads(
                self._auto_merge_state_path().read_text(encoding="utf-8")
            )
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        state = {}
        for key in ("merges", "review_failures"):
            entries = data.get(key)
            state[key] = [
                item for item in entries
                if isinstance(item, dict) and _is_number(item.get("at"))
            ] if isinstance(entries, list) else []
        return state

    def _record_review_failure(self, repo, request_id, reason, at_limit):
        state = self._load_auto_merge_state()
        cutoff = self._epoch() - 86400
        failures = [
            item for item in state["review_failures"] if float(item["at"]) >= cutoff
        ]
        key = f"{repo}/issuecomment-{request_id}"
        if any(item.get("run") == key for item in failures):
            return
        failures.append({
            "run": key, "at": self._epoch(), "reason": reason, "limit": at_limit,
        })
        state["review_failures"] = failures
        self._save_auto_merge_state(state)

    def _review_failure_status_line(self):
        cutoff = self._epoch() - 86400
        failures = [
            item for item in self._load_auto_merge_state()["review_failures"]
            if float(item["at"]) >= cutoff
        ]
        timeouts = sum(item.get("reason") == "timeout" for item in failures)
        limits = sum(item.get("limit") is True for item in failures)
        return (
            f"Review runs failed (24h): {len(failures)} "
            f"(timeout: {timeouts}, no verdict: {len(failures) - timeouts}; "
            f"retry limit reached: {limits})"
        )

    def _save_auto_merge_state(self, state):
        try:
            self._auto_merge_state_path().write_text(
                json.dumps(state), encoding="utf-8"
            )
        except OSError:
            pass

    def _auto_merges_today(self):
        today = self.now().date().isoformat()
        count = 0
        for item in self._load_auto_merge_state()["merges"]:
            try:
                day = datetime.fromtimestamp(
                    float(item["at"]), timezone.utc
                ).date().isoformat()
            except (KeyError, OverflowError, OSError, ValueError):
                continue
            if day == today:
                count += 1
        return count

    def _auto_merges_last_24h(self):
        cutoff = self._epoch() - 86400
        return [
            item
            for item in self._load_auto_merge_state()["merges"]
            if float(item["at"]) >= cutoff
        ]

    def _record_auto_merge(self, repo, number, title, author_lane, review_lane):
        state = self._load_auto_merge_state()
        at = self._epoch()
        state["merges"].append(
            {
                "at": at,
                "repo": repo,
                "number": number,
                "title": title,
                "author_lane": author_lane,
                "review_lane": review_lane,
            }
        )
        self._save_auto_merge_state(state)
        line = (
            f"{_format_local_time(at)}: auto-merged {repo}#{number} {title} "
            f"(author lane {author_lane}, review lane {review_lane})\n"
        )
        try:
            with (self.home / AUTO_MERGE_LOG_NAME).open(
                "a", encoding="utf-8"
            ) as handle:
                handle.write(line)
        except OSError:
            pass

    def _auto_merge_comment(self, repo, number, pr, author_lane, review_lane):
        link = f"https://github.com/{OWNER}/{repo}/pull/{number}"
        return (
            f"Auto-merged {repo}#{number}: {pr.get('title') or ''}\n"
            f"{AUTHOR_LANE_LABEL} {author_lane}\n"
            f"{REVIEW_LANE_LABEL} {review_lane}\n"
            f"To undo: tap Revert on this PR: {link}"
        )

    def _auto_merge_status_lines(self, max_items=None):
        merges = self._auto_merges_last_24h()
        if not merges:
            return []
        merges = sorted(merges, key=lambda entry: float(entry["at"]))
        lines = ["Auto-merges (24h):"]
        shown = merges if max_items is None else merges[:max_items]
        for item in shown:
            stamp = _format_local_time(item["at"])
            title = str(item.get("title") or "")
            lines.append(f"  #{item.get('number')} {title} ({stamp})".rstrip())
        if max_items is not None and len(merges) > max_items:
            lines.append(f"  and {len(merges) - max_items} more")
        return lines

    def _label_pr(self, repo, number, label):
        self._gh(["pr", "edit", str(number), "--repo", f"{OWNER}/{repo}",
                  "--add-label", label])

    @staticmethod
    def _lane_unavailable(pr, lane):
        labels = {str(label.get("name") or "").lower() for label in pr.get("labels") or []}
        return any(f"{lane}-{state}" in labels for state in ("refused", "stalled", "failed"))

    def _request_review(self, repo, number, pr, author, lanes):
        for lane in lanes:
            if lane not in REVIEW_LANES or lane == author or self._lane_unavailable(pr, lane):
                continue
            try:
                if lane == "chatgpt":
                    self._label_pr(repo, number, FOR_CHATGPT)
                elif lane == "muse":
                    if any(label.get("name") == FOR_CHATGPT for label in pr.get("labels") or []):
                        self._gh(["pr", "edit", str(number), "--repo", f"{OWNER}/{repo}",
                                  "--remove-label", FOR_CHATGPT])
                    self._label_pr(repo, number, LEGACY_MUSE_LABEL)
                self._comment_pull_request(
                    repo, number, self._review_prompt(author, lane, pr["headRefOid"])
                )
            except GitHubError as error:
                self.log(f"auto-merge: could not request {lane}: {self._safe_error(error)}")
                continue
            self._review_started_in_sweep = True
            self._pending_reviews[repo, number] = pr["headRefOid"]
            self.log(f"auto-merge: requested {lane} review for {repo}#{number}")
            return
        self._comment_pull_request(
            repo, number, self._handoff_comment("no independent reviewer available")
        )
        self._pending_reviews.pop((repo, number), None)

    def _handle_auto_merge_fail(self, repo, number, pr, reviewer, request):
        if self._runner_comments(pr, AUTO_MERGE_FIX_MARKER):
            self._comment_pull_request(repo, number, self._handoff_comment())
            return
        # Don't replay untrusted reviewer text as a command. The fixer can
        # read the findings on this PR and cannot review its own update.
        fixer = "chatgpt" if reviewer == "codex" else "codex"
        if self._lane_unavailable(pr, fixer):
            self._comment_pull_request(
                repo, number, self._handoff_comment(f"{LANE_NAMES[fixer]} is unavailable")
            )
            return
        prompt = (
            f"{AUTO_MERGE_FIX_MARKER}\nFix lane: {fixer}\nFix head: {pr['headRefOid']}\n"
            f"{LANE_NAMES[fixer]}, fix the findings for "
            f"review request {self._comment_number(request)} on this branch. "
            "Follow AGENTS.md. One update only."
        )
        try:
            # Both task types use the manual inbox. Only reviews use @codex.
            if reviewer == "muse" and any(
                label.get("name") == LEGACY_MUSE_LABEL for label in pr.get("labels") or []
            ):
                self._gh(["pr", "edit", str(number), "--repo", f"{OWNER}/{repo}",
                          "--remove-label", LEGACY_MUSE_LABEL])
            self._label_pr(repo, number, FOR_CHATGPT)
            self._comment_pull_request(repo, number, prompt)
        except GitHubError:
            self._comment_pull_request(
                repo, number, self._handoff_comment(f"could not request a fix from {LANE_NAMES[fixer]}")
            )
            return
        self._review_started_in_sweep = True
        self._pending_reviews[repo, number] = pr["headRefOid"]

    def process_auto_merge_pull_request(self, repo, number, pr):
        if self._auto_merge_stopped(repo):
            return False, pr
        if CLAUDE_MARKER in str(pr.get("body") or ""):
            return False, pr
        files = self._auto_merge_files(pr)
        if not files:
            self.log(
                f"auto-merge: {repo}#{number} has no file list; needs Micah"
            )
            return False, pr
        protected = [path for path in files if _is_protected_path(path)]
        notes_paths = [] if protected else self._notes_paths(repo, number, pr, files)
        protected.extend(path for path in notes_paths if _is_protected_path(path))
        if protected:
            if not self._pr_has_comment(pr, PROTECTED_COMMENT):
                self._comment_pull_request(repo, number, PROTECTED_COMMENT)
            self.log(
                f"auto-merge: {repo}#{number} changes a control file ({protected[0]})"
            )
            return False, pr
        notes_only = bool(notes_paths) and self._notes_files(pr, notes_paths)
        if not notes_only:
            if self._runner_comments(pr, AUTO_MERGE_HANDOFF_MARKER):
                return False, pr
            diff = self._gh(
                ["pr", "diff", str(number), "--repo", f"{OWNER}/{repo}", "--color", "never"]
            )
            if len((diff.stdout or "").encode("utf-8")) > REVIEW_DIFF_LIMIT:
                self._comment_pull_request(
                    repo, number, self._handoff_comment("too big for the free reviewer")
                )
                return False, pr
        ok, detail = self._auto_merge_common_checks(repo, pr)
        if not ok:
            self.log(f"auto-merge: {repo}#{number} not ready: {detail}")
            return False, pr
        if notes_only:
            return self._merge_auto_candidate(repo, number, pr, "notes-only", "none")
        head = pr.get("headRefOid")
        if not head:
            return False, pr
        author = self._author_lane(repo, number, pr)
        if not author:
            self.log(f"auto-merge: {repo}#{number} has no author lane record; needs Micah")
            return False, pr

        return self._process_review(repo, number, pr, author, detail)

    @staticmethod
    def _codex_setup_reply(comment):
        body = str(comment.get("body") or "").strip().lower()
        return (PhoneRunner._comment_author(comment).lower() in CODEX_LOGINS
                and bool(re.match(r"^to use codex here,\s*\[?create an environment\b", body)))

    def _lane_failure(self, pr, lane, created):
        """Each review or fix request gets its own three-hour deadline."""
        if lane not in REVIEW_LANES:
            return "the previous lane is retired"
        if self._lane_unavailable(pr, lane):
            return f"{LANE_NAMES[lane]} is unavailable"
        if lane == "codex" and any(
            self._codex_setup_reply(c) and (_parse_time(c.get("createdAt")) or created) > created
            for c in pr.get("comments") or []
        ):
            return "Codex needs an environment"
        if self.now() >= created + REVIEW_TIMEOUT:
            return "timeout"
        return None

    def _poll_pending_reviews(self):
        """Check timeouts and connector replies between sweeps. Never merge here."""
        if not self._pending_reviews or self.repo_has_stop(CARD_REPO):
            return
        for (repo, number), head in list(self._pending_reviews.items()):
            try:
                pr = self.pr_data(repo, number)
                labels = {str(label.get("name") or "").lower() for label in pr.get("labels") or []}
                if (pr.get("state") != "OPEN" or pr.get("headRefOid") != head
                        or pr.get("isDraft") or labels & STOP_LABELS
                        or CLAUDE_MARKER in (pr.get("body") or "")
                        or self._runner_comments(pr, AUTO_MERGE_HANDOFF_MARKER)):
                    self._pending_reviews.pop((repo, number), None)
                    continue
                author = _normalize_lane(self._lane_record(pr))
                newest = self._newest_commit_time(pr)
                if author in AUTHOR_LANES and newest:
                    self._process_review(repo, number, pr, author, newest, poll_only=True)
            except GitHubError as error:
                self.log(f"review poll failed for {repo}#{number}: {self._safe_error(error)}")

    def _process_review(self, repo, number, pr, author, newest, poll_only=False):
        head = pr["headRefOid"]
        # A fix request is not a second FAIL. Wait for a new head, then
        # exclude both the pinned author and the lane asked to make the fix.
        excluded = {author}
        for fix in self._runner_comments(pr, AUTO_MERGE_FIX_MARKER):
            body = fix["body"]
            fixer = self._lane_value(body, "Fix lane:")
            if self._lane_value(body, "Fix head:") == head:
                self._pending_reviews[repo, number] = head
                created = _parse_time(fix.get("createdAt"))
                failure = ("the previous fix lane is retired" if fixer not in {"codex", "chatgpt"}
                           else created and self._lane_failure(pr, fixer, created))
                if failure:
                    reason = "the fix did not arrive within 3 hours" if failure == "timeout" else failure
                    self._comment_pull_request(repo, number, self._handoff_comment(reason))
                    self._pending_reviews.pop((repo, number), None)
                return False, pr
            excluded.add(fixer)
        lanes = [lane for lane in REVIEW_LANES if lane not in excluded]
        # Ignore retired reviewers even on head-bound requests from an older runner.
        requests = [
            (created, comment) for created, comment in self._runner_requests(pr, newest)
            if self._lane_value(comment["body"], "Review head:") == head
            and self._lane_value(comment["body"], REVIEW_LANE_LABEL) in REVIEW_LANES
        ]
        if not requests:
            # Limit fresh starts per sweep, never time-sensitive backups.
            if not poll_only and (not lanes or not self._review_started_in_sweep):
                self._request_review(repo, number, pr, author, lanes)
            return False, pr
        created, request = requests[-1]
        lane = self._lane_value(request["body"], REVIEW_LANE_LABEL)
        if lane not in lanes or self._lane_value(request["body"], AUTHOR_LANE_LABEL) != author:
            return False, pr
        verdict = self._auto_merge_review(repo, pr, request, lane)
        if verdict:
            self._pending_reviews.pop((repo, number), None)
            if poll_only:
                return False, pr
            if verdict == REVIEW_PASS:
                return self._merge_auto_candidate(repo, number, pr, author, lane)
            self._handle_auto_merge_fail(repo, number, pr, lane, request)
            return False, pr

        self._pending_reviews[repo, number] = head
        failure = self._lane_failure(pr, lane, created)
        if not failure:
            return False, pr

        tried = {self._lane_value(c["body"], REVIEW_LANE_LABEL) for _, c in requests}
        backups = [candidate for candidate in REVIEW_LANES[REVIEW_LANES.index(lane) + 1:]
                   if candidate in lanes and candidate not in tried]
        self._record_review_failure(
            repo, self._comment_number(request),
            "timeout" if failure == "timeout" else "no verdict", not backups,
        )
        if backups:
            self._request_review(repo, number, pr, author, backups)
        else:
            reason = (f"{LANE_NAMES[lane]} returned no valid verdict within 3 hours"
                      if failure == "timeout" else failure)
            self._comment_pull_request(repo, number, self._handoff_comment(reason))
            self._pending_reviews.pop((repo, number), None)
        return False, pr

    @staticmethod
    def _is_notes_path(path):
        return (
            path.startswith(("research/", "docs/", "plan/"))
            and Path(path).suffix.lower() in {".md", ".markdown", ".txt"}
        )

    def _notes_files(self, pr, files):
        if re.fullmatch(r"opencode/issue-gemini-triage-\d{4}-\d{2}-\d{2}",
                        str(pr.get("headRefName") or "")):
            return set(files) <= GEMINI_NOTES
        return all(map(self._is_notes_path, files))

    def _notes_paths(self, repo, number, pr, files):
        if not self._notes_files(pr, files):
            return []
        # The PR view lists destination paths only. Check both sides of renames
        # and require the complete file list before allowing a review bypass.
        pages = self._gh_json([
            "api", f"repos/{OWNER}/{repo}/pulls/{number}/files?per_page=100",
            "--paginate", "--slurp",
        ])
        entries = self._flatten_event_pages(pages)
        if (
            len(entries) != pr.get("changedFiles") or len(entries) != len(files)
            or {entry.get("filename") for entry in entries} != set(files)
        ):
            return []
        return files + [entry["previous_filename"] for entry in entries
                        if entry.get("previous_filename")]

    def _merge_auto_candidate(self, repo, number, pr, author_lane, review_lane):
        if self._auto_merges_today() >= AUTO_MERGE_DAILY_LIMIT:
            self.log("auto-merge: daily limit reached")
            return False, pr
        head = pr.get("headRefOid")
        if not head:
            return False, pr
        try:
            self._gh(
                [
                    "pr",
                    "merge",
                    str(number),
                    "--repo",
                    f"{OWNER}/{repo}",
                    "--merge",
                    "--match-head-commit",
                    head,
                ],
                retries=1,
            )
        except GitHubError as error:
            self.log(
                f"auto-merge: merge failed for {repo}#{number}: "
                f"{self._safe_error(error)}"
            )
            return False, pr
        title = str(pr.get("title") or "")
        self._record_auto_merge(repo, number, title, author_lane, review_lane)
        self._comment_pull_request(
            repo,
            number,
            f"Auto-merged {repo}#{number} as a notes-only PR without an AI review."
            if review_lane == "none"
            else self._auto_merge_comment(repo, number, pr, author_lane, review_lane),
        )
        self.log(f"auto-merge: merged {repo}#{number}")
        return True, pr

    def _card_issues(self, state):
        # A claim can replace the routing label, as on #536. Old, retired
        # small batches have neither a live label nor the all-unread title.
        args = [
            "issue", "list", "--repo", f"{OWNER}/{CARD_REPO}", "--state", state,
            "--limit", "1000", "--json", "number,title,createdAt,labels,assignees",
        ]
        if state == "closed":
            # Only a batch created today can block today's slot.
            args.extend(["--search", f"created:>={harvest_tool.night_name(self.now())}"])
        issues = self._gh_json(args)
        active_labels = CARD_TAKEN | {LEGACY_MUSE_LABEL, FOR_CHATGPT}
        return [
            issue for issue in issues
            if re.search(r"\b(?:paper|abstract)[ -]+cards?\b", issue.get("title") or "", re.I)
            and (issue["title"].startswith(CARD_BATCH_TITLE_PREFIX)
                 or any(label["name"] in active_labels for label in issue.get("labels") or []))
        ]

    def _check_card_handoff(self, issue, linked):
        number = issue["number"]
        created = _parse_time(issue.get("createdAt"))
        labels = {label["name"] for label in issue.get("labels") or []}
        if (not created or self.now() < created + timedelta(days=1)
                or number in linked or issue.get("assignees") or labels & CARD_TAKEN
                or not labels & {FOR_CHATGPT, LEGACY_MUSE_LABEL}):
            return
        details = self._gh_json([
            "issue", "view", str(number), "--repo", f"{OWNER}/{CARD_REPO}",
            "--json", "comments,state",
        ], default={})
        if details.get("state") != "OPEN":
            return
        # The owner posts the handoff too, so a repeated sweep or restart
        # sees it as a reply and cannot send another notification.
        for comment in details.get("comments") or []:
            login = self._comment_author(comment).lower()
            if (comment.get("body") or "").lstrip().lower().startswith("@codex"):
                continue
            if login == OWNER.lower() or (login in CODEX_LOGINS and not self._codex_setup_reply(comment)):
                return
        self.comment_issue(
            number, f"{CARD_HANDOFF_MARKER}\nMicah (@{OWNER}), nobody has taken this "
            "paper card batch in 24 hours.\n\n## WHAT YOU NEED TO DO NEXT\n\n"
            f"[Assign this batch](https://github.com/{OWNER}/{CARD_REPO}/issues/{number}) "
            "to a writer.", repo=CARD_REPO,
        )

    def run_card_check(self, branch):
        destination = self.repos_dir / CARD_REPO
        try:
            self.sync_repo(CARD_REPO)
            try:
                self._git(
                    ["checkout", "-B", branch, f"origin/{branch}"],
                    cwd=destination,
                )
                result = self.run(
                    [
                        "python3",
                        "research/library/tools/check_cards.py",
                        "--base",
                        "origin/main",
                        "--branch",
                        "HEAD",
                    ],
                    cwd=destination,
                )
            finally:
                self._git(["checkout", "main"], cwd=destination)
        except GitHubError as error:
            return False, [f"card check could not run: {self._safe_error(error)}"]
        if result.returncode == 0:
            return True, []
        lines = [
            line.strip()
            for line in ((result.stdout or "") + "\n" + (result.stderr or "")).splitlines()
            if line.strip()
        ]
        return False, lines or [f"check_cards.py failed (exit {result.returncode})"]

    def process_card_pull_request(self, repo, number, pr=None, branch=None):
        if pr is None:
            pr = self.pr_data(repo, number)
        branch = str(pr.get("headRefName") or branch or "").strip()
        if not branch:
            self.log(f"card lane: pull request {repo}#{number} has no branch")
            return False, pr
        passed, lines = self.run_card_check(branch)
        if not passed:
            body = "\n".join(lines[:MAX_SUMMARY_LINES]).strip()
            existing = {
                str((comment or {}).get("body") or "").strip()
                for comment in (pr.get("comments") or [])
            }
            if body and body not in existing:
                self._gh(
                    [
                        "pr",
                        "comment",
                        str(number),
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--body",
                        body,
                    ]
                )
            return False, pr
        if not self._pr_has_comment(pr, CARD_CHECK_PASS):
            self._gh(
                [
                    "pr",
                    "comment",
                    str(number),
                    "--repo",
                    f"{OWNER}/{repo}",
                    "--body",
                    CARD_CHECK_PASS,
                ]
            )
        self.merge_pr(repo, number)
        return True, pr

    def _close_card_issue(self, pr):
        open_issues = [
            issue for issue in self._card_issues("open")
            if issue["title"].startswith(CARD_BATCH_TITLE_PREFIX)
        ]
        if not open_issues:
            return None
        target = None
        match = CLOSING_ISSUE.search(str(pr.get("body") or ""))
        if match:
            number = int(match.group(1))
            if any(int(issue.get("number", 0)) == number for issue in open_issues):
                target = number
        if target is not None:
            self.close_issue(target, repo=CARD_REPO)
        return target

    def list_queued_jobs(self):
        """Compatibility for the archived queue client. Never poll or dispatch."""
        return []

    @staticmethod
    def _flatten_event_pages(data):
        if not isinstance(data, list) or not data:
            return []
        if all(isinstance(page, list) for page in data):
            return [event for page in data for event in page]
        return [event for event in data if isinstance(event, dict)]

    def _last_runner_update_line(self):
        try:
            lines = (self.home / PHONE_RUNNER_LOG_NAME).read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
        except OSError:
            return None
        for line in reversed(lines):
            if "runner update" in line:
                return _redact_log(line.strip())
        return None

    def start_next_card_batch(self, linked=()):
        """Check unclaimed jobs even if tonight's harvest has not run yet."""
        if not self.card_batches_enabled or self.is_stopped():
            return None
        opened = self._card_issues("open")
        if opened:
            for issue in opened:
                self._check_card_handoff(issue, linked)
            return None
        if harvest_tool is None:
            return None
        today = harvest_tool.night_name(self.now())
        state = self._load_harvest_state()
        if today not in (state.get("last_night"), state.get("last_harvest_merge")):
            return None
        if state.get("last_card_batch") == today:
            return None
        # Also respect batches opened outside this process or before a
        # restart, even when already closed. Use the harvest's date boundary.
        for issue in self._card_issues("closed"):
            created = _parse_time(issue.get("createdAt"))
            if created and harvest_tool.night_name(created) == today:
                return None

        self.sync_repo(CARD_REPO)
        status = self.repos_dir / CARD_REPO / STATUS_CSV_PATH
        try:
            with status.open(encoding="utf-8", newline="") as stream:
                unread = sum(row.get("tier") == "unread" for row in csv.DictReader(stream))
        except (OSError, UnicodeError, csv.Error) as error:
            self.log(f"card lane: could not read status.csv: {self._safe_error(error)}")
            return None
        if not unread:
            return None
        title = f"{CARD_BATCH_TITLE_PREFIX} ({today}, {unread} waiting)"
        self._gh([
            "issue", "create", "--repo", f"{OWNER}/{CARD_REPO}",
            "--title", title, "--body", CARD_BATCH_TASK, "--label", FOR_CHATGPT,
        ], retries=1)
        state["last_card_batch"] = today
        self._save_harvest_state(state)
        self.log(f"card lane: requested ChatGPT/Codex batch ({unread} unread)")
        return title

    def after_card_merge(self, pr):
        if self.card_batches_enabled:
            self._close_card_issue(pr)

    @staticmethod
    def _is_harvest_branch(branch):
        """True when a branch name is one of the harvest branches."""
        return bool(branch) and str(branch).startswith(HARVEST_PREFIX)

    @staticmethod
    def _harvest_limit(value):
        """Read the LIMIT field of a harvest job, with its bounds."""
        try:
            limit = int(str(value).strip())
        except (TypeError, ValueError):
            return HARVEST_JOB_LIMIT
        if limit < 1:
            return HARVEST_JOB_LIMIT
        return min(limit, HARVEST_MAX_LIMIT)

    def _harvest_state_path(self):
        return self.home / HARVEST_STATE_NAME

    def _load_harvest_state(self):
        try:
            data = json.loads(self._harvest_state_path().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save_harvest_state(self, state):
        try:
            self._harvest_state_path().write_text(
                json.dumps(state), encoding="utf-8"
            )
        except OSError:
            pass

    def job_harvest(self, fields):
        """Run the harvest on demand and return the summary."""
        limit = self._harvest_limit(fields.get("LIMIT"))
        if self.is_stopped():
            return "STOP is set; the harvest job did not run."
        try:
            self.sync_repo(HARVEST_REPO)
        except GitHubError as error:
            return f"Sync failed for {HARVEST_REPO}: {self._safe_error(error)}"
        destination = self.repos_dir / HARVEST_REPO
        result = self.run(
            ["python3", HARVEST_SCRIPT, "--limit", str(limit), "--force"],
            cwd=destination,
        )
        output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
        header = "Harvest (limit %d): %s (exit %d)" % (
            limit,
            "done" if result.returncode == 0 else "failed",
            result.returncode,
        )
        lines = [header]
        if output:
            lines.append("")
            lines.extend(output.splitlines())
        return "\n".join(lines[:MAX_SUMMARY_LINES])

    def maybe_night_qwen4_bench(self):
        if harvest_tool is None or self.is_stopped():
            return
        local = harvest_tool.local_now(self.now())
        if not 1 <= local.hour < 6:
            return
        folder = Path(__file__).resolve().parent / "llm" / "qwen4"
        if not folder.is_dir():
            return
        try:
            if str(folder) not in sys.path:
                sys.path.append(str(folder))
            import night_bench
            night_bench.night(local.date().isoformat(), self.log, self._gh,
                              f"{OWNER}/Opencode-", self.is_stopped)
        except Exception:
            self.log("Qwen4 overnight check or results post failed")

    def maybe_night_harvest(self):
        """Start one harvest per night, between 01:00 and 06:00 in Vancouver."""
        if harvest_tool is None:
            return None
        if self.is_stopped():
            return None
        local = harvest_tool.local_now(self.now())
        if not (
            harvest_tool.NIGHT_START_HOUR
            <= local.hour
            < harvest_tool.NIGHT_END_HOUR
        ):
            return None
        night = local.date().isoformat()
        state = self._load_harvest_state()
        if state.get("last_night") == night:
            return None
        try:
            self.sync_repo(HARVEST_REPO)
        except GitHubError as error:
            self.log(f"harvest: sync failed: {self._safe_error(error)}")
            return None
        destination = self.repos_dir / HARVEST_REPO
        result = self.run(["python3", HARVEST_SCRIPT], cwd=destination)
        if result.returncode != 0:
            self.log("harvest: the night run did not finish; it will try again")
            return None
        state["last_night"] = night
        self._save_harvest_state(state)
        self.log(f"harvest: the night of {night} is done")
        return night

    def run_harvest_check(self, branch):
        """Run check_harvest.py on a branch and return (passed, lines)."""
        destination = self.repos_dir / HARVEST_REPO
        try:
            self.sync_repo(HARVEST_REPO)
            try:
                self._git(
                    ["checkout", "-B", branch, f"origin/{branch}"],
                    cwd=destination,
                )
                result = self.run(
                    [
                        "python3",
                        HARVEST_CHECK,
                        "--base",
                        "origin/main",
                        "--branch",
                        "HEAD",
                    ],
                    cwd=destination,
                )
            finally:
                self._git(["checkout", "main"], cwd=destination)
        except GitHubError as error:
            return False, [f"harvest check could not run: {self._safe_error(error)}"]
        if result.returncode == 0:
            return True, []
        lines = [
            line.strip()
            for line in ((result.stdout or "") + "\n" + (result.stderr or "")).splitlines()
            if line.strip()
        ]
        return False, lines or [f"check_harvest.py failed (exit {result.returncode})"]

    def process_harvest_pull_request(self, repo, number, pr=None, branch=None):
        """Check a harvest pull request and merge it when the check passes."""
        if pr is None:
            pr = self.pr_data(repo, number)
        branch = str(pr.get("headRefName") or branch or "").strip()
        if not branch:
            self.log(f"harvest lane: pull request {repo}#{number} has no branch")
            return False, pr
        passed, lines = self.run_harvest_check(branch)
        if not passed:
            body = "\n".join(lines[:MAX_SUMMARY_LINES]).strip()
            existing = {
                str((comment or {}).get("body") or "").strip()
                for comment in (pr.get("comments") or [])
            }
            if body and body not in existing:
                self._gh(
                    [
                        "pr",
                        "comment",
                        str(number),
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--body",
                        body,
                    ]
                )
            return False, pr
        if not self._pr_has_comment(pr, HARVEST_CHECK_PASS):
            self._gh(
                [
                    "pr",
                    "comment",
                    str(number),
                    "--repo",
                    f"{OWNER}/{repo}",
                    "--body",
                    HARVEST_CHECK_PASS,
                ]
            )
        self.merge_pr(repo, number)
        return True, pr

    def check_merge_rules(self, repo, number, card=False, harvest=False):
        repo = normalize_repo(repo)
        if not repo:
            return False, "repository not allowed"
        if self.stop_file.exists():
            return False, "STOP file is present"
        if self.repo_has_stop(WORKFLOWS) or (repo != WORKFLOWS and self.repo_has_stop(repo)):
            return False, "STOP issue is open"

        pr = self.pr_data(repo, number)
        for _ in range(3):
            mergeable = str(pr.get("mergeable") or "").upper()
            merge_state = str(pr.get("mergeStateStatus") or "").upper()
            if mergeable != "UNKNOWN" and merge_state != "UNKNOWN":
                break
            self.sleep(5)
            pr = self.pr_data(repo, number)

        labels = {str((label or {}).get("name", "")).strip().lower() for label in (pr.get("labels") or [])}
        blocked = labels & STOP_LABELS
        if blocked:
            return False, f"blocked label: {sorted(blocked)[0]}"

        head_owner = ((pr.get("headRepositoryOwner") or {}).get("login") or "").lower()
        head_repo = ((pr.get("headRepository") or {}).get("name") or "").lower()
        if pr.get("isCrossRepository") or head_owner != OWNER.lower() or head_repo != repo.lower():
            return False, "pull request comes from a fork"

        if str(pr.get("mergeable") or "").upper() != "MERGEABLE":
            return False, "pull request does not merge cleanly"
        if str(pr.get("mergeStateStatus") or "").upper() in {"DIRTY", "UNKNOWN"}:
            return False, "pull request merge state is not ready"

        checks_ok, check_reason = self._all_checks_pass(pr)
        if not checks_ok:
            return False, check_reason

        newest = self._newest_commit_time(pr)
        if newest is None:
            return False, "pull request has no commits"
        if not card and not harvest:
            if not self._has_ready_comment(pr, newest):
                return False, "missing Ready to merge. comment from the owner"

            if CLAUDE_MARKER in str(pr.get("body") or ""):
                if not self._has_independent_review(pr, newest):
                    return False, "missing independent review"

        return True, "ready"

    def merge_pr(self, repo, number):
        repo = normalize_repo(repo)
        if not repo:
            raise GitHubError("repository not allowed")
        pr = self.pr_data(repo, number)
        if pr.get("isDraft"):
            self._gh(["pr", "ready", str(number), "--repo", f"{OWNER}/{repo}"])
        self._gh(["pr", "merge", str(number), "--repo", f"{OWNER}/{repo}", "--merge"], retries=1)
        self._gh(
            ["pr", "comment", str(number), "--repo", f"{OWNER}/{repo}", "--body", MERGE_COMMENT],
            retries=1,
        )

    def job_merge(self, fields):
        repo = normalize_repo(fields.get("REPO"))
        if not repo:
            return f"refused: repository not allowed: {fields.get('REPO', '')}".strip()
        number = normalize_pr(fields.get("PR"))
        if number is None:
            return f"refused: invalid PR: {fields.get('PR', '')}".strip()
        ok, reason = self.check_merge_rules(repo, number)
        if not ok:
            return f"Not merged {repo}#{number}: {reason}"
        try:
            self.merge_pr(repo, number)
        except GitHubError as error:
            return f"Merge failed for {repo}#{number}: {self._safe_error(error)}"
        return f"Merged {repo}#{number}."

    def _bridge_head(self, directory):
        return _short_commit(directory, self.run, abbreviation="--short=10")

    def _bridge_script(self, argv, pid=None):
        for arg in argv:
            if Path(arg).name != "bridge.py":
                continue
            if arg.startswith("~/"):
                return self.home / arg[2:]
            path = Path(arg)
            if path.is_absolute():
                return path
            if pid is not None:
                try:
                    return (self.proc_root / str(pid) / "cwd").resolve(strict=True) / path
                except OSError:
                    break
        return None

    def _bridge_worker_commit(self, pid, argv):
        heartbeat = self._read_bridge_heartbeat(argv) or {}
        commit = heartbeat.get("commit")
        if (str(heartbeat.get("pid")) == str(pid) and isinstance(commit, str)
                and re.fullmatch(r"[0-9a-f]{7,40}", commit)):
            return commit
        return None

    def _bridge_version(self, directory, commit):
        try:
            result = self.run(["git", "-C", str(directory), "show",
                               f"{commit}:phone-agent/app/build.gradle"])
        except OSError:
            return None
        if result.returncode != 0:
            return None
        code = re.search(r"^\s*versionCode\s+(\d+)\b", result.stdout, re.MULTILINE)
        name = re.search(r"""^\s*versionName\s+['"]([^'"\r\n]+)['"]""",
                         result.stdout, re.MULTILINE)
        if code and name:
            return name[1], int(code[1])
        return None

    def _bridge_source_line(self, commit, version):
        detail = (f"versionName {version[0]}, versionCode {version[1]}"
                  if version else "APK version unknown")
        return f"commit {commit or 'unknown'}, {detail}"

    def _last_bridge_build_code(self, pid, argv, directory):
        state_path = self.home / ".deepseek_phone_bridge_state.json"
        for index, arg in enumerate(argv):
            if arg.startswith("--state=") or (arg == "--state" and index + 1 < len(argv)):
                value = arg.split("=", 1)[1] if "=" in arg else argv[index + 1]
                if value.startswith("~/"):
                    state_path = self.home / value[2:]
                else:
                    state_path = self.proc_root / str(pid) / "cwd" / value
                break

        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {"jobs": {}}
        except (OSError, ValueError):
            raise GitHubError("could not read the bridge build history")
        if not isinstance(state, dict) or not isinstance(state.get("jobs"), dict):
            raise GitHubError("could not read the bridge build history")

        highest = 0
        for job in state["jobs"].values():
            if not isinstance(job, dict) or (job.get("kind"), job.get("status")) != ("apk", "complete"):
                continue
            result = job.get("result")
            if not isinstance(result, str):
                raise GitHubError("a completed bridge build has no result")
            version = re.search(r"^In-app update: version .+ \((\d+)\) is ready", result, re.MULTILINE)
            if version:
                highest = max(highest, int(version[1]))
                continue
            source = re.search(r"^Source: ([0-9a-f]{7,40})\s*$", result, re.MULTILINE)
            if source is None:
                source = re.search(r"ChatbotFolderAgent-([0-9a-f]{7,40})-issue-\d+\.apk", result)
            metadata = self._bridge_version(directory, source[1]) if source else None
            if metadata is None:
                raise GitHubError("could not determine the versionCode of a completed bridge build")
            highest = max(highest, metadata[1])
        return highest

    def job_bridge_build(self, fields):
        issues = self._gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{BRIDGE_REPO}",
                "--state",
                "open",
                "--limit",
                "1000",
                "--json",
                "number,title,url",
            ]
        )
        for item in issues:
            if str(item.get("title") or "").strip() == BRIDGE_TITLE:
                number = item.get("number")
                link = item.get("url") or f"https://github.com/{OWNER}/{BRIDGE_REPO}/issues/{number}"
                return f"refused: an open [Build-APK] issue already exists: {link}"
        workers = self._bridge_workers()
        if len(workers) > 1:
            return f"refused: {len(workers)} bridge workers are running"
        if not workers:
            return "refused: the bridge worker is stopped"
        worker = workers[0]
        pid, argv = worker.pid, worker.argv
        source = self._bridge_worker_commit(pid, argv)
        directory = self.home / BRIDGE_HOME_DIR
        checkout = self._bridge_head(directory)
        script = self._bridge_script(argv, pid)
        if script is None or script.resolve() != (directory / "bridge.py").resolve():
            return "refused: the bridge worker is running from a different checkout"
        if worker.started is None:
            return "refused: could not determine when the bridge worker started"
        try:
            updated = max(
                path.stat().st_mtime
                for path in (script, directory / ".git" / "HEAD", directory / ".git" / "logs" / "HEAD")
                if path.exists()
            )
        except (OSError, ValueError):
            return "refused: could not determine when the bridge checkout was updated"
        if worker.started < updated:
            return "refused: the bridge worker started before the checkout's last update"
        if source is None:
            return "refused: the bridge worker has not reported its approved source commit"
        if not checkout.startswith(source):
            return f"refused: running bridge commit {source} differs from checkout {checkout}"
        version = self._bridge_version(directory, source)
        if version is None:
            return f"refused: could not read the APK version at bridge commit {source}"
        description = self._bridge_source_line(source, version)
        try:
            last_code = self._last_bridge_build_code(pid, argv, directory)
        except GitHubError as error:
            return f"refused: {description}. {error}"
        if version[1] <= last_code:
            return (f"refused: {description}. versionCode must exceed "
                    f"the highest successfully built versionCode ({last_code}).")
        current = self._bridge_workers()
        if len(current) > 1:
            return f"refused: {len(current)} bridge workers are running"
        if not current or (current[0].pid, current[0].argv) != (pid, argv):
            return "refused: the bridge worker changed while checking the build"
        full = self._bridge_full_commit(directory)
        if full and full.startswith(source) and self._bridge_takes_v2(directory):
            body = BRIDGE_BUILD_BODY_V2 + full
        else:
            full = None
            body = BRIDGE_BODY
        created = self._gh(
            [
                "issue",
                "create",
                "--repo",
                f"{OWNER}/{BRIDGE_REPO}",
                "--title",
                BRIDGE_TITLE,
                "--body",
                body,
            ]
        )
        lines = (created.stdout or "").strip().splitlines()
        link = lines[-1] if lines else ""
        report = f"Opened build request: {link or '(no link returned)'}\nBridge build source: {description}"
        if full is None:
            return report + "\nBuild check: skipped (this bridge checkout only takes the old request text)."
        return report + "\n" + self._await_bridge_build(link, full, version)

    def _bridge_full_commit(self, directory):
        try:
            result = self.run(["git", "-C", str(directory), "rev-parse", "HEAD"])
        except OSError:
            return None
        text = (result.stdout or "").strip() if result.returncode == 0 else ""
        return text if re.fullmatch(r"[0-9a-f]{40}", text) else None

    def _bridge_takes_v2(self, directory):
        try:
            return BRIDGE_BUILD_BODY_V2 in (directory / "apk_job.py").read_text(encoding="utf-8")
        except OSError:
            return False

    def _await_bridge_build(self, link, full, version):
        """Wait for the bridge's build result and say plainly whether it is the right app.

        Inputs: link to the build issue, full commit requested, (versionName, versionCode).
        Outputs: one 'Build check: ...' line.
        Errors: none; GitHub errors become a 'could not read' line.
        """
        number = link.rstrip("/").rsplit("/", 1)[-1]
        if not number.isdigit():
            return "Build check: could not read the build issue number."
        waited = 0
        while True:
            try:
                data = self._gh_json(["issue", "view", number, "--repo", f"{OWNER}/{BRIDGE_REPO}",
                                      "--json", "comments"], default={})
            except GitHubError as error:
                return f"Build check: could not read the result ({self._safe_error(error)})."
            bodies = [str(item.get("body") or "") for item in (data or {}).get("comments", [])]
            for text in reversed(bodies):
                if f"phone-bridge:{number}:apk-invalid" in text:
                    return "Build check: WRONG WORKER: an old bridge copy refused the request; nothing was built."
                if f"phone-bridge:{number}:apk-wrong-commit" in text:
                    return ("Build check: WRONG WORKER: the running bridge is on another commit; "
                            "nothing was built.")
                if f"phone-bridge:{number}:apk-result" not in text:
                    continue
                source = re.search(r"^Source: ([0-9a-f]{7,40})\s*$", text, re.MULTILINE)
                staged = re.search(r"^In-app update: version (.+) \((\d+)\) is ready", text, re.MULTILINE)
                if "APK build failed" in text:
                    line = "Build check: FAILED: " + text.strip().splitlines()[0][:200]
                    name, tail = self._bridge_build_log_tail(int(number))
                    if name:
                        line += f"\nLast {len(tail)} lines of ~/{name}:\n" + "\n".join(tail)
                    return line
                if not source or source[1] != full:
                    built = source[1][:10] if source else "unknown"
                    return (f"Build check: WRONG APP: built from {built}, not {full[:10]}. "
                            "Don't install it.")
                if not staged or int(staged[2]) != version[1]:
                    return (f"Build check: built {version[0]} ({version[1]}) from {full[:10]}, "
                            "but the in-app update was not staged.")
                return (f"Build check: OK: Folder Agent {version[0]} ({version[1]}) from {full[:10]}; "
                        "the app shows Install update.")
            if waited >= BRIDGE_BUILD_WAIT_SECONDS:
                return f"Build check: no result after {BRIDGE_BUILD_WAIT_SECONDS // 60} minutes."
            self.sleep(BRIDGE_BUILD_POLL_SECONDS)
            waited += BRIDGE_BUILD_POLL_SECONDS

    def _bridge_worker_start_argv(self):
        return [
            str(self.home) + part[1:] if part.startswith("~/") else part
            for part in BRIDGE_START_COMMAND
        ]

    def _epoch(self):
        moment = self.now()
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.timestamp()

    def _bridge_input_folder(self, worker_args):
        folder = None
        args = list(worker_args or [])
        for index, part in enumerate(args):
            if part == "--input" and index + 1 < len(args):
                folder = args[index + 1]
                break
            if part.startswith("--input="):
                folder = part.split("=", 1)[1]
                break
        if not folder:
            folder = BRIDGE_DEFAULT_INPUT
        if folder.startswith("~/"):
            folder = str(self.home) + folder[1:]
        elif folder == "~":
            folder = str(self.home)
        return Path(folder)

    def _bridge_heartbeat_path(self, worker_args):
        return self._bridge_input_folder(worker_args) / BRIDGE_HEARTBEAT_NAME

    def _read_bridge_heartbeat(self, worker_args):
        try:
            raw = self._bridge_heartbeat_path(worker_args).read_text(encoding="utf-8")
        except OSError:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _bridge_restart_reason(self, worker_pid, heartbeat):
        if worker_pid is None:
            return "worker is not running"
        if heartbeat is None:
            return None
        updated_at = heartbeat.get("updated_at")
        if not _is_number(updated_at):
            return "heartbeat has no updated_at"
        age = self._epoch() - float(updated_at)
        if age > BRIDGE_HEARTBEAT_MAX_AGE:
            return f"heartbeat is stale ({_format_age(int(age))} old)"
        pid = heartbeat.get("pid")
        if not isinstance(pid, int) or isinstance(pid, bool) or not self._pid_alive(pid):
            return f"heartbeat pid {pid} is not running"
        streak = heartbeat.get("failure_streak")
        last_ok_at = heartbeat.get("last_ok_at")
        if (
            _is_number(streak)
            and float(streak) >= BRIDGE_FAILURE_STREAK_LIMIT
            and _is_number(last_ok_at)
        ):
            since_ok = self._epoch() - float(last_ok_at)
            if since_ok > BRIDGE_HEARTBEAT_MAX_AGE and self._github_ok:
                return (
                    f"worker is stuck (failure streak {int(streak)}, "
                    f"last success {_format_age(int(since_ok))} ago)"
                )
        return None

    def _restart_bridge_worker(self, worker_pid, worker_args):
        stopped_pid = None
        argv = list(worker_args) if worker_args else self._bridge_worker_start_argv()
        canonical = Path(self._bridge_worker_start_argv()[1])
        script = self._bridge_script(argv, worker_pid)
        if script is None:
            raise GitHubError("could not locate the bridge worker script")
        if script != canonical:
            checkout = self._bridge_head(canonical.parent)
            worker_head = self._bridge_head(script.resolve().parent)
            if checkout == "unknown" or worker_head != checkout:
                raise GitHubError(
                    f"worker folder HEAD {worker_head} differs from updated checkout HEAD {checkout}"
                )
        script_index = next(index for index, arg in enumerate(argv) if Path(arg).name == "bridge.py")
        argv[script_index] = str(canonical)
        if worker_args:
            self._stop_process(int(worker_pid))
            stopped_pid = int(worker_pid)
        process = self.spawn(argv, self.home / BRIDGE_LOG_NAME)
        return stopped_pid, argv, process

    def _append_home_log(self, name, line):
        try:
            with open(self.home / name, "a", encoding="utf-8") as handle:
                handle.write(_redact_log(line) + "\n")
        except OSError:
            pass

    def _watchdog_log(self, message):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self._epoch()))
        line = f"{stamp} local: {message}"
        self._append_home_log(PHONE_RUNNER_LOG_NAME, line)
        self._append_home_log(BRIDGE_LOG_NAME, line)

    def _load_watchdog_state(self):
        state = {"restarts": [], "last": None, "gave_up_at": None, "skipped_updates": []}
        try:
            raw = (self.home / WATCHDOG_STATE_NAME).read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return state
        if not isinstance(data, dict):
            return state
        restarts = data.get("restarts")
        if isinstance(restarts, list):
            state["restarts"] = [float(item) for item in restarts if _is_number(item)]
        last = data.get("last")
        if isinstance(last, dict) and _is_number(last.get("at")):
            state["last"] = {
                "at": float(last["at"]),
                "reason": str(last.get("reason") or ""),
            }
        if _is_number(data.get("gave_up_at")):
            state["gave_up_at"] = float(data["gave_up_at"])
        skipped = data.get("skipped_updates")
        if isinstance(skipped, list):
            state["skipped_updates"] = [str(item) for item in skipped if item]
        return state

    def _save_watchdog_state(self, state):
        try:
            (self.home / WATCHDOG_STATE_NAME).write_text(
                json.dumps(state),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _watchdog_restart(self, worker_pid, worker_args, reason):
        now = self._epoch()
        state = self._load_watchdog_state()
        restarts = [
            float(item)
            for item in state["restarts"]
            if now - float(item) < BRIDGE_RESTART_WINDOW
        ]
        if len(restarts) >= BRIDGE_RESTART_LIMIT:
            gave_up_at = state.get("gave_up_at")
            if not _is_number(gave_up_at) or now - float(gave_up_at) >= BRIDGE_RESTART_WINDOW:
                self._watchdog_log(
                    f"bridge watchdog gave up after {len(restarts)} restarts in an hour; "
                    "it will not restart the worker again for an hour"
                )
                state["restarts"] = restarts
                state["gave_up_at"] = now
                self._save_watchdog_state(state)
            return None
        if restarts and now - restarts[-1] < BRIDGE_RESTART_MIN_GAP:
            return None
        stopped_pid, _, _ = self._restart_bridge_worker(worker_pid, worker_args)
        restarts.append(now)
        state["restarts"] = restarts
        state["last"] = {"at": now, "reason": reason}
        state["gave_up_at"] = None
        self._save_watchdog_state(state)
        self._watchdog_log(
            f"bridge watchdog restarted the worker (pid {stopped_pid if stopped_pid else 'none'}): "
            f"{reason}"
        )
        return reason

    def watchdog(self, stopped=None):
        if stopped is None:
            stopped = self.is_stopped()
        if stopped:
            return None
        self._mission_keep_alive()
        self._omniroute_keep_alive()
        try:
            workers = self._bridge_workers()
            if len(workers) > 1:
                return None
            worker_pid, worker_args = (workers[0].pid, workers[0].argv) if workers else (None, None)
            heartbeat = self._read_bridge_heartbeat(worker_args)
            reason = self._bridge_restart_reason(worker_pid, heartbeat)
            if reason is None:
                return None
            return self._watchdog_restart(worker_pid, worker_args, reason)
        except Exception as error:
            self.log(f"bridge watchdog failed: {self._safe_error(error)}")
            return None

    def _bridge_worker_folders(self, workers):
        start_script = self._bridge_script(self._bridge_worker_start_argv())
        folders = [start_script.resolve().parent]
        for worker in workers:
            script = self._bridge_script(worker.argv, worker.pid)
            folder = script.resolve().parent if script else worker.cwd
            if folder is not None and (folder / ".git").exists() and folder not in folders:
                folders.append(folder)
        return folders

    def _bridge_pull(self, bridge_dir, lines, source=None, target="origin/main"):
        git = ["git", "-C", str(bridge_dir)]
        origin = self.run(git + ["remote", "get-url", "origin"])
        if origin.returncode != 0 or not _bridge_origin_matches(origin.stdout):
            raise GitHubError(f"the bridge checkout origin is not {OWNER}/{BRIDGE_REPO}")
        old_commit = self._bridge_head(bridge_dir)
        fetch_args = ["fetch"] if source is None else ["fetch", str(source), target]
        if self.run(git + fetch_args).returncode != 0:
            raise GitHubError("git fetch failed in the bridge checkout")
        status = self.run(git + ["status", "--porcelain"])
        if status.returncode != 0:
            raise GitHubError("could not read the bridge checkout status")
        if _bridge_tree_is_dirty(status.stdout):
            # Check ancestry before moving local changes or resetting the checkout.
            if self.run(git + ["merge-base", "--is-ancestor", "HEAD", target]).returncode != 0:
                raise GitHubError(f"{target} is not a fast-forward of the bridge checkout")
            stamp = self.now().strftime("%Y%m%dT%H%M%S%f")
            backup = f"bridge-update backup/{stamp}"
            if self.run(git + ["stash", "push", "--all", "-m", backup]).returncode != 0:
                raise GitHubError(f"could not stash local changes in {bridge_dir}")
            lines.append(f"Backed up local changes in {bridge_dir} to Git stash ({backup}).")
            remaining = self.run(git + ["status", "--porcelain", "--ignored"])
            if remaining.returncode != 0 or (remaining.stdout or "").strip():
                raise GitHubError(f"could not verify a clean working tree in {bridge_dir} after backup")
            if self.run(git + ["reset", "--hard", target]).returncode != 0:
                raise GitHubError(f"git reset failed in {bridge_dir}")
        elif self.run(git + ["merge", "--ff-only", "--no-overwrite-ignore", target]).returncode != 0:
            raise GitHubError(f"{target} is not a fast-forward of the bridge checkout")
        return old_commit, _short_commit(bridge_dir, self.run, abbreviation=None)

    def _stop_process(self, pid):
        try:
            self.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            return "stopped"
        for _ in range(BRIDGE_STOP_SECONDS):
            if not self._pid_alive(pid):
                return "stopped"
            self.sleep(1)
        self.kill(pid, signal.SIGKILL)
        return "killed"

    def _mission_processes(self):
        checkout = self.repos_dir / "apccs"
        launcher = checkout / "scripts" / "termux_start_mission.sh"
        launchers, servers = [], []
        for entry in self.proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                args = (entry / "cmdline").read_bytes().split(b"\0")
                if os.fsencode(launcher) in args or (
                    b"scripts/termux_start_mission.sh" in args
                    and (entry / "cwd").resolve(strict=True) == checkout.resolve()
                ):
                    launchers.append(int(entry.name))
                elif any(
                    marker in arg for arg in args
                    for marker in (b"start_mission_dashboard", b"apccs_mission_server")
                ) and self._mission_process_in_checkout(entry, checkout.resolve()):
                    servers.append(int(entry.name))
            except OSError:
                continue
        return launchers, servers

    def _mission_process_in_checkout(self, entry, checkout):
        try:
            if (entry / "cwd").resolve(strict=True).is_relative_to(checkout):
                return True
        except OSError:
            pass
        for setting in (entry / "environ").read_bytes().split(b"\0"):
            if setting.startswith(b"PYTHONPATH="):
                for path in os.fsdecode(setting.partition(b"=")[2]).split(os.pathsep):
                    if path and Path(path).is_absolute() and Path(path).resolve().is_relative_to(checkout):
                        return True
        return False

    def _mission_port(self):
        settings_path = self.home / ".apccs_mission.json"
        try:
            try:
                settings = json.loads(settings_path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                settings = {}
            if "port" in settings:
                port = int(settings["port"])
            else:
                source = self.repos_dir / "apccs" / "code" / "apccs_mission_server.py"
                match = re.search(r"^DEFAULT_PORT\s*=\s*([0-9]+)[ \t]*(?:#.*)?$",
                                  source.read_text(encoding="utf-8"), re.MULTILINE)
                port = int(match[1]) if match else 0
        except (OSError, TypeError, ValueError):
            return None
        return port if 0 < port <= 65535 else None

    def _mission_port_answers(self, port, timeout=2):
        if port is None:
            return False
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
        try:
            connection.request("GET", "/")
            with connection.getresponse():
                return True
        except (OSError, http.client.HTTPException):
            return False
        finally:
            connection.close()

    def _mission_status(self):
        checkout = self.repos_dir / "apccs"
        if not checkout.is_dir():
            return "Mission Control: stopped, pid none, commit none, address unavailable"
        try:
            _, servers = self._mission_processes()
        except OSError:
            servers = []
        port = self._mission_port()
        running = self._mission_port_answers(port) or bool(servers)
        commit = _short_commit(checkout, self.run)
        if running:
            try:
                pid, running_commit = self._mission_pid_file.read_text(encoding="utf-8").split()
                if (int(pid) in servers or not servers) and re.fullmatch(
                    r"[0-9a-f]{4,64}", running_commit
                ):
                    commit = running_commit
            except (OSError, ValueError):
                pass
        pid = servers[0] if servers else "unknown" if running else "none"
        state = "running" if running else "stopped"
        address = f"http://localhost:{port}" if port else "unavailable"
        return f"Mission Control: {state}, pid {pid}, commit {commit}, address {address}"

    @property
    def _mission_pid_file(self):
        return self.home / ".apccs_mission" / "runner.pid"

    def _start_mission(self, commit):
        state_dir = self._mission_pid_file.parent
        state_dir.mkdir(mode=0o700, exist_ok=True)
        checkout = self.repos_dir / "apccs"
        try:
            with (self.home / ".apccs_mission.json").open("x", encoding="utf-8") as settings:
                json.dump({
                    "repo_root": str(checkout),
                    "status_path": str(state_dir / "status.json"),
                    "chain_path": str(state_dir / "chain.jsonl"),
                    "github_cache_path": str(state_dir / "github_cache.json"),
                }, settings)
        except FileExistsError:
            pass
        port = self._mission_port()
        if self._mission_port_answers(port):
            return
        log_path = state_dir / "start.log"
        try:
            process = self.spawn(
                [sys.executable, str(Path(__file__).resolve()), "--mission-launch",
                 str(checkout / "scripts" / "termux_start_mission.sh"), str(log_path)],
                Path(os.devnull),
            )
        except OSError as exc:
            raise MissionStartError() from exc
        deadline = time.monotonic() + 20
        started = False
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if self._mission_port_answers(port, timeout=min(2, remaining)):
                started = True
                break
            if process.poll() is not None:
                break
            self.sleep(min(0.5, max(0, deadline - time.monotonic())))
        if started:
            _, servers = self._mission_processes()
            temporary = self._mission_pid_file.with_suffix(".new")
            pid = servers[0] if servers else process.pid
            temporary.write_text(f"{pid}\n{commit}\n", encoding="utf-8")
            temporary.replace(self._mission_pid_file)
            return
        self._mission_pid_file.unlink(missing_ok=True)
        try:
            fd = os.open(log_path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, encoding="utf-8", errors="replace") as handle:
                tail = "".join(deque(handle, maxlen=10)).rstrip()
        except OSError:
            tail = ""
        raise MissionStartError(tail)

    def _mission_keep_alive(self):
        checkout = self.repos_dir / "apccs"
        if not (checkout / "scripts" / "termux_start_mission.sh").is_file():
            return
        try:
            if self._mission_port_answers(self._mission_port()):
                return
            launchers, servers = self._mission_processes()
            if not servers:
                for pid in launchers:
                    self._stop_process(pid)
                self._start_mission(_short_commit(checkout, self.run))
                self.log("Mission Control restarted")
        except (OSError, GitHubError):
            self.log("Mission Control keep-alive could not restart the server")

    def job_mission_update(self, fields):
        checkout = self.repos_dir / "apccs"
        if checkout.exists():
            old_commit = _short_commit(checkout, self.run)
            result = self.run(["git", "-C", str(checkout), "pull", "--ff-only"], timeout=120)
        else:
            old_commit = "none"
            self.repos_dir.mkdir(parents=True, exist_ok=True)
            result = self.run(
                ["git", "clone", f"https://github.com/{OWNER}/apccs.git", str(checkout)],
                timeout=120,
            )
        if result.returncode != 0:
            raise GitHubError("could not update the apccs checkout")
        new_commit = _short_commit(checkout, self.run)
        launchers, servers = self._mission_processes()
        try:
            pid, running_commit = self._mission_pid_file.read_text(encoding="utf-8").split()
            if int(pid) not in servers:
                running_commit = old_commit
        except (OSError, ValueError):
            running_commit = old_commit
        running = bool(servers) or self._mission_port_answers(self._mission_port())
        if not running or (servers and (old_commit != new_commit or running_commit != new_commit)):
            for pid in launchers:
                self._stop_process(pid)
            # The launcher normally stops its child. Refresh the list before signalling.
            _, servers = self._mission_processes()
            for pid in servers:
                self._stop_process(pid)
            self._start_mission(new_commit)
        return f"Mission Control checkout: {old_commit} -> {new_commit}\n{self._mission_status()}"

    def _stop_bridge_workers(self, workers):
        for worker in workers:
            try:
                self.kill(worker.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        remaining = self._bridge_workers()
        for _ in range(BRIDGE_STOP_SECONDS):
            if not remaining:
                return
            self.sleep(1)
            remaining = self._bridge_workers()
        old_pids = {worker.pid for worker in workers}
        for worker in remaining:
            if worker.pid in old_pids:
                try:
                    self.kill(worker.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        # SIGKILL delivery can precede the disappearance of the command line.
        for _ in range(BRIDGE_STOP_SECONDS):
            if not self._bridge_workers():
                return
            self.sleep(1)
        raise GitHubError("old bridge workers are still running")

    def job_bridge_update(self, fields):
        bridge_dir = (self.home / BRIDGE_HOME_DIR).resolve()
        workers = self._bridge_workers()
        parents = {worker.pid: self._process_parent_line(worker.pid) for worker in workers}
        worker_args = self._bridge_worker_start_argv()
        folders = self._bridge_worker_folders(workers)
        lines = []
        try:
            old_commit, target = self._bridge_pull(bridge_dir, lines)
            if target == "unknown":
                raise GitHubError(f"could not read updated HEAD in {bridge_dir}")
            new_commit = target[:10]
            lines.append(f"Bridge checkout updated: {old_commit} -> {new_commit}")
            for folder in folders:
                if folder != bridge_dir:
                    lines.append(f"Bridge checkout {bridge_dir} differs from worker folder {folder}.")
                    _, worker_head = self._bridge_pull(folder, lines, source=bridge_dir, target=target)
                    if worker_head != target:
                        raise GitHubError(f"worker folder {folder} did not reach {new_commit}")
                lines.append(f"worker folder {folder} now at {new_commit}")
        except (GitHubError, OSError) as error:
            lines.append(f"refused: {self._safe_error(error)}")
            return "\n".join(lines)

        try:
            self._stop_bridge_workers(workers)
        except (GitHubError, OSError) as error:
            lines.append(f"Bridge worker did not restart: {self._safe_error(error)}")
            return "\n".join(lines)
        lines.append(f"stopped {len(workers)} old worker(s)" + (":" if workers else "."))
        lines.extend(f"{worker.summary()}, argv {worker.display_argv()}, {parents[worker.pid]}"
                     for worker in workers)
        lines.extend(self._bridge_autostart_lines())
        try:
            process = self.spawn(worker_args, self.home / BRIDGE_LOG_NAME)
        except (GitHubError, OSError) as error:
            lines.append(f"Bridge worker did not start: {self._safe_error(error)}")
            return "\n".join(lines)
        if not workers:
            lines.append("No bridge worker was running; started it with the fixed command.")

        pid = getattr(process, "pid", None)
        if pid is not None:
            if not hasattr(self, "_spawned_bridge_starts"):
                self._spawned_bridge_starts = {}
            self._spawned_bridge_starts[int(pid)] = self._epoch()
        if pid is None:
            lines.append(f"Bridge worker is not running (commit {new_commit}).")
            return "\n".join(lines)
        exit_code = self._worker_exit_code(process)
        reported = None
        if exit_code is None and self._pid_alive(int(pid)):
            # A 1-second check is not proof: on 10-11 Dec every new worker quit
            # at start because a hidden old copy held the lock.
            age = _process_age_seconds(self.proc_root, int(pid))
            age_text = _format_age(age if age is not None else 0)
            lines.append(f"Bridge worker started: pid {pid} (age {age_text}), "
                         f"checkout commit {new_commit}.")
            for _ in range(BRIDGE_START_CONFIRM_SECONDS):
                reported = self._bridge_worker_commit(pid, worker_args)
                if reported or not self._pid_alive(int(pid)):
                    break
                self.sleep(1)
        if exit_code is not None or not self._pid_alive(int(pid)):
            lines.append(f"Bridge worker quit right after starting, so it is not running "
                         f"(commit {new_commit}).")
            refusal = self._bridge_lock_refusal_line()
            if refusal:
                lines.append(refusal)
            for other in self._bridge_workers():
                if other.pid == int(pid):
                    continue
                lines.append(f"Still running: {other.summary()}, argv {other.display_argv()}, "
                             f"{self._process_parent_line(other.pid)}")
            return "\n".join(lines)
        if reported:
            lines.append(f"Bridge worker confirmed: pid {pid} reports commit {reported}.")
        else:
            lines.append(f"Bridge worker pid {pid} has not reported in yet "
                         f"({BRIDGE_START_CONFIRM_SECONDS}s).")
        for other in self._bridge_workers():
            if other.pid != int(pid):
                lines.append(f"Another bridge copy came back: {other.summary()}, "
                             f"argv {other.display_argv()}, {self._process_parent_line(other.pid)}")

        if str(fields.get("BUILD") or "").strip().lower() == "yes":
            lines.append(self.job_bridge_build(fields))
        return "\n".join(lines)

    def _worker_exit_code(self, process):
        poll = getattr(process, "poll", None)
        if not callable(poll):
            return None
        self.sleep(1)
        try:
            return poll()
        except OSError:
            return None

    @property
    def _omniroute_dir(self):
        return self.home / ".omniroute-runner"

    def _omniroute_executable(self):
        executable = shutil.which("omniroute")
        if executable:
            return executable
        try:
            result = self.run(["npm", "prefix", "-g"], timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return None
        prefix = Path(result.stdout.strip())
        if result.returncode == 0 and prefix.is_absolute():
            return shutil.which(str(prefix / "bin" / "omniroute"))
        return None

    def _omniroute_command_version(self, executable):
        command, interpreter = [executable], "none (direct execution)"
        if os.path.basename(executable) == "omniroute":
            command, interpreter = _omniroute_command(executable)
        path = command[-1]
        context = f"path {path}, interpreter {interpreter}"
        try:
            result = self.run([*command, "--version"], timeout=10)
        except OSError as exc:
            return f"could not run ({context}): {exc}"
        except subprocess.TimeoutExpired:
            return f"timed out ({context})"
        if result.returncode:
            return f"exit code {result.returncode} ({context})"
        version = result.stdout.strip()
        if re.fullmatch(r"v?\d+\.\d+\.\d+(?:[-+][a-zA-Z0-9.-]+)*", version):
            return version
        return f"unrecognized version output ({context})"

    def _omniroute_node_versions(self):
        node = self._omniroute_command_version("node")
        npm = self._omniroute_command_version("npm")
        release = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:\+[a-zA-Z0-9.-]+)?", node)
        version = tuple(map(int, release.groups())) if release else ()
        supported = (22, 22, 2) <= version < (23,) or (24,) <= version < (27,)
        return node, npm, supported and npm[0].isdigit()

    def _install_omniroute(self):
        options = {"cwd": self._omniroute_dir}
        node, npm, supported = self._omniroute_node_versions()
        if not supported:
            pkg = self.run(
                ["pkg", "install", "-y", "nodejs", "python", "build-essential", "git"],
                timeout=900, **options,
            )
            node, npm, supported = self._omniroute_node_versions()
            if pkg.returncode or not supported:
                return (
                    f"OmniRoute prerequisites failed (pkg exit code {pkg.returncode}). "
                    f"Node {_redact_shell(node)}, npm {_redact_shell(npm)}. "
                    "Required Node >=22.22.2 <23 or >=24.0.0 <27."
                )

        package = f"omniroute@{OMNIROUTE_VERSION}"
        try:
            result = self.run(["npm", "install", "--global", package], timeout=1200, **options)
            if result.returncode == 0:
                return None
            failure = f"exit code {result.returncode}"
        except subprocess.TimeoutExpired as error:
            result = error
            failure = "timed out after 20 minutes"
        output = "\n".join(
            value.decode(errors="replace") if isinstance(value, bytes) else value or ""
            for value in (result.stdout, result.stderr)
        )
        safe_output = re.sub(r"(https?://)[^/\s@]+@", r"\1[redacted]@", output)
        tail = "\n".join(_redact_log(_redact_shell(safe_output)).splitlines()[-25:])
        message = f"OmniRoute npm install failed ({failure})."
        if package in output and re.search(r"\b(?:ETARGET|E404)\b", output):
            latest = "unavailable"
            try:
                view = self.run(["npm", "view", "omniroute@latest", "version"], timeout=30, **options)
                version = view.stdout.strip()
                if view.returncode == 0 and re.fullmatch(r"\d+\.\d+\.\d+", version):
                    latest = version
            except (OSError, subprocess.TimeoutExpired):
                pass
            message += f" Pinned version {OMNIROUTE_VERSION} is unavailable. Suggested latest version: {latest}."
        return f"{message}\n{tail}" if tail.strip() else message

    def _omniroute_pid(self):
        try:
            pid, started = (self._omniroute_dir / "omniroute.pid").read_text().split()
            pid = int(pid)
            if pid > 1 and self._omniroute_process_start(pid) == started and self._pid_alive(pid):
                return pid
        except (OSError, ValueError):
            pass
        return None

    def _omniroute_process_start(self, pid):
        # /proc stat field 22 identifies this particular process even if its PID is reused.
        fields = (self.proc_root / str(pid) / "stat").read_text().rpartition(")")[2].split()
        if len(fields) < 20 or fields[0] == "Z":
            return None
        return fields[19]

    def _omniroute_http(self, path, port=OMNIROUTE_PORT):
        connection = http.client.HTTPConnection(OMNIROUTE_HOST, port, timeout=3)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            if response.status == 200:
                result = json.loads(response.read(1024 * 1024))
                if isinstance(result, dict):
                    return result
        except (OSError, ValueError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        return None

    def _omniroute_api(self, method, path, body=None):
        # Reuse the pinned package's loopback client, including its machine
        # authentication. Project responses before returning them to Python.
        executable = self._omniroute_executable()
        if not executable:
            return None
        client = Path(executable).resolve().parent / "cli" / "api.mjs"
        script = """
            import { pathToFileURL } from 'node:url';
            const [client, baseUrl, method, route, json] = process.argv.slice(1);
            const { apiFetch } = await import(pathToFileURL(client));
            const response = await apiFetch(route, {
                baseUrl, method, body: JSON.parse(json), retry: false,
                timeout: 5000, redirect: 'error',
            });
            if (!response.ok) process.exit(1);
            const data = await response.json();
            const key = { '/api/usage/quota': 'providers',
                '/api/providers': 'connections', '/api/provider-nodes': 'nodes' }[route];
            const project = row => ({ id: row.id, provider: row.provider,
                prefix: row.prefix, baseUrl: row.baseUrl,
                percentRemaining: row.percentRemaining, resetAt: row.resetAt });
            if (method === 'GET' && Array.isArray(data[key])) {
                console.log(JSON.stringify({ [key]: data[key].map(project) }));
            } else if (method === 'POST') {
                console.log(JSON.stringify(data.node ? { node: project(data.node) } : {}));
            }
        """
        command = [
            "env", "-u", "OMNIROUTE_API_KEY", "-u", "OMNIROUTE_CONTEXT",
            "node", "--input-type=module", "-e", script, str(client),
            OMNIROUTE_URL, method, path, json.dumps(body),
        ]
        try:
            result = self.run(command, cwd=self._omniroute_dir, timeout=10)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                if isinstance(data, dict):
                    return data
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        return None

    def _start_omniroute(self, executable):
        if self._omniroute_http(OMNIROUTE_HEALTH) is not None:
            raise GitHubError("OmniRoute port is already in use")
        pid_file = self._omniroute_dir / "omniroute.pid"
        log_path = self._omniroute_dir / "omniroute.log"
        fd = os.open(log_path, os.O_CREAT | os.O_WRONLY | O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as handle:
            os.fchmod(handle.fileno(), 0o600)
        process = self.spawn(
            [sys.executable, str(self.runner_file), "--omniroute-service", str(log_path), executable],
            os.devnull,
        )
        try:
            started = self._omniroute_process_start(process.pid)
            if not started:
                raise OSError
            temporary = pid_file.with_suffix(".tmp")
            temporary.write_text(f"{process.pid} {started}\n")
            temporary.replace(pid_file)
        except OSError:
            self.kill(process.pid, signal.SIGTERM)
            raise GitHubError("could not record OmniRoute process") from None
        return process.pid

    def job_omniroute_update(self):
        self._omniroute_dir.mkdir(mode=0o700, exist_ok=True)
        try:
            pid = self._omniroute_pid()
            executable = self._omniroute_executable()
            if not executable or self._omniroute_command_version(executable) != OMNIROUTE_VERSION:
                failure = self._install_omniroute()
                if failure:
                    return failure
                executable = self._omniroute_executable()
                if not executable:
                    return "OmniRoute binary missing from PATH and npm's global bin directory"
                fix_shebang = shutil.which("termux-fix-shebang")
                if fix_shebang:
                    paths = dict.fromkeys((executable, os.path.realpath(executable)))
                    try:
                        self.run([fix_shebang, *paths], timeout=10)
                    except (OSError, subprocess.TimeoutExpired):
                        pass  # Node invocation also works without rewriting the shebang.
                version = self._omniroute_command_version(executable)
                if version != OMNIROUTE_VERSION:
                    return _redact_shell(
                        f"OmniRoute expected {OMNIROUTE_VERSION}, got {version} from {executable}"
                    )
                if pid:
                    self.kill(pid, signal.SIGTERM)
                    for _ in range(BRIDGE_STOP_SECONDS):
                        if self._omniroute_pid() is None:
                            break
                        self.sleep(1)
                    if self._omniroute_pid() is not None:
                        return "OmniRoute installed, but the previous process is still stopping"
                    pid = None
            (self._omniroute_dir / "enabled").touch()
            pid = pid or self._start_omniroute(executable)
            health = None
            for _ in range(20):
                health = self._omniroute_http(OMNIROUTE_HEALTH)
                if health is not None or not self._pid_alive(pid):
                    break
                self.sleep(1)
            if health is not None:
                self._omniroute_register_local()
        except (OSError, subprocess.TimeoutExpired, GitHubError):
            return "OmniRoute update could not complete"
        snapshot = self._omniroute_snapshot() if health is not None else None
        count = len(snapshot) if snapshot is not None else "unknown"
        return (
            f"OmniRoute {OMNIROUTE_VERSION}, pid {pid}, "
            f"health {'ready' if health is not None else 'unavailable'}\n"
            f"binary: {_redact_shell(executable)}\n"
            f"dashboard: {OMNIROUTE_URL}/dashboard\nconnected providers: {count}"
        )

    def _omniroute_local_port(self):
        roots = [str(self.home / name) + "/" for name in ("llm-qwen4", "llm-models")]
        for entry in self.proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                args = (entry / "cmdline").read_bytes().decode(errors="replace").rstrip("\0").split("\0")
            except OSError:
                continue
            if Path(args[0]).name != "llama-server" or not any(
                argument.split("=", 1)[-1].startswith(tuple(roots)) for argument in args
            ):
                continue
            # Automatic discovery must exclude owner-only Qwen4 processes.
            if any(
                argument.split("=", 1)[0].startswith("--lora")
                or "/llm-qwen4/models/owner/" in argument
                or "/llm-qwen4/.qwen4-runtime/" in argument
                for argument in args
            ):
                continue
            port = 8080
            for index, argument in enumerate(args):
                if argument == "--port" and index + 1 < len(args):
                    port = args[index + 1]
                elif argument.startswith("--port="):
                    port = argument.split("=", 1)[1]
            if str(port).isascii() and str(port).isdigit() and 0 < int(port) <= 65535:
                if self._omniroute_http("/v1/models", port=int(port)):
                    return int(port)
        return None

    def _omniroute_register_local(self):
        port = self._omniroute_local_port()
        if port is None:
            return
        base_url = f"http://{OMNIROUTE_HOST}:{port}/v1"
        response = self._omniroute_api("GET", "/api/provider-nodes")
        if not response or not isinstance(response.get("nodes"), list):
            return
        node = next(
            (row for row in response["nodes"] if isinstance(row, dict)
             and row.get("prefix") == "phone-local"),
            None,
        )
        if node is None:
            created = self._omniroute_api("POST", "/api/provider-nodes", {
                "name": "phone-local", "prefix": "phone-local", "type": "openai-compatible",
                "apiType": "chat", "baseUrl": base_url,
            })
            node = (created or {}).get("node")
        if not isinstance(node, dict) or node.get("baseUrl") != base_url:
            return
        provider = node.get("id")
        if not isinstance(provider, str) or not re.fullmatch(r"openai-compatible-[a-z0-9-]{1,80}", provider):
            return
        (self._omniroute_dir / "local-provider").write_text(provider)
        connections = self._omniroute_api("GET", "/api/providers")
        if connections is None or not isinstance(connections.get("connections"), list):
            return
        if not any(isinstance(row, dict) and row.get("provider") == provider
                   for row in connections["connections"]):
            self._omniroute_api("POST", "/api/providers", {
                "provider": provider, "name": "phone-local", "allowNoCredential": True,
            })

    def _omniroute_snapshot(self):
        response = self._omniroute_api("GET", "/api/usage/quota")
        try:
            local_provider = (self._omniroute_dir / "local-provider").read_text()
        except OSError:
            local_provider = None
        return _omniroute_public_snapshot(response, local_provider)

    def _omniroute_status(self):
        if self._omniroute_pid() is None:
            return "OmniRoute: stopped, connected providers unavailable, quota unavailable"
        health = self._omniroute_http(OMNIROUTE_HEALTH)
        snapshot = self._omniroute_snapshot() if health is not None else None
        count = len(snapshot) if snapshot is not None else "unknown"
        quota = "quota unavailable"
        if snapshot is not None:
            counts = [sum(row["state"] == state for row in snapshot) for state in OMNIROUTE_STATES[:3]]
            quota = f"{counts[0]} exhausted, {counts[1]} approaching, {counts[2]} healthy"
        health_text = "running" if health is not None else "running (health unavailable)"
        return f"OmniRoute: {health_text}, connected providers {count}, {quota}"

    def job_omniroute_telemetry(self):
        if self._omniroute_pid() is None or self._omniroute_http(OMNIROUTE_HEALTH) is None:
            return "OmniRoute is unavailable"
        snapshot = self._omniroute_snapshot()
        if snapshot is None:
            return "OmniRoute quota telemetry is unavailable"
        endpoint = f"repos/{OWNER}/{CARD_REPO}/issues"
        title = "OmniRoute telemetry (auto)"
        marker = "<!-- phone-runner:omniroute-telemetry -->"
        body = f"{marker}\n\n```json\n{json.dumps(snapshot, indent=2)}\n```"
        try:
            issues = self._gh_json(["api", f"{endpoint}?state=open&creator={OWNER}&per_page=100",
                                    "--paginate", "--slurp"])
            issue = next(
                (row["number"] for page in issues for row in page
                 if row.get("title") == title and "pull_request" not in row), None,
            )
            if issue is None:
                issue = json.loads(self._gh([
                    "api", endpoint, "-f", f"title={title}", "-f",
                    "body=Latest provider quota snapshot from the phone runner.",
                ], retries=1).stdout)["number"]
            comments = self._gh_json([
                "api", f"{endpoint}/{int(issue)}/comments?per_page=100", "--paginate", "--slurp",
            ])
            comment = next(
                (row["id"] for page in comments for row in page
                 if (row.get("user") or {}).get("login") == OWNER
                 and str(row.get("body", "")).startswith(marker)), None,
            )
            if comment is None:
                self._gh(["api", f"{endpoint}/{int(issue)}/comments", "-f", f"body={body}"], retries=1)
            else:
                self._gh(["api", f"{endpoint}/comments/{int(comment)}", "-X", "PATCH", "-f", f"body={body}"])
        except (GitHubError, OSError, ValueError, KeyError, TypeError):
            return "OmniRoute telemetry publish failed"
        return "OmniRoute telemetry published"

    def _omniroute_keep_alive(self):
        try:
            if not (self._omniroute_dir / "enabled").is_file():
                return
            if self._omniroute_pid() is None:
                executable = self._omniroute_executable()
                if executable and self._omniroute_command_version(executable) == OMNIROUTE_VERSION:
                    self._start_omniroute(executable)
                return
            now = self._epoch()
            if self._omniroute_last_telemetry is None or now - self._omniroute_last_telemetry >= 900:
                if self._omniroute_http(OMNIROUTE_HEALTH) is not None:
                    self._omniroute_last_telemetry = now
                    self._omniroute_register_local()
                    self.job_omniroute_telemetry()
        except (OSError, GitHubError):
            self.log("OmniRoute keep-alive could not complete")

    def run_job(self, issue):
        job_type, fields = parse_job(issue.get("body"))
        if job_type == "sync":
            return self.job_sync(fields)
        if job_type == "test":
            return self.job_test(fields)
        if job_type == "status":
            return self.job_status(fields)
        if job_type == "merge":
            return self.job_merge(fields)
        if job_type == "apply":
            return self.job_apply(fields)
        if job_type == "bridge-build":
            return self.job_bridge_build(fields)
        if job_type == "bridge-update":
            return self.job_bridge_update(fields)
        if job_type == "omniroute-update":
            return self.job_omniroute_update()
        if job_type == "omniroute-telemetry":
            return self.job_omniroute_telemetry()
        if job_type == "mission-update":
            return self.job_mission_update(fields)
        if job_type == "harvest":
            return self.job_harvest(fields)
        if job_type == "shell":
            return self.job_shell(issue)
        return UNKNOWN_JOB

    def process_job(self, issue):
        number = issue.get("number")
        try:
            result = self.run_job(issue)
        except MissionStartError as error:
            result = f"Job failed: {self._safe_error(error)}"
            if error.log_tail:
                result += "\n" + error.log_tail
        except GitHubError as error:
            result = f"Job failed: {self._safe_error(error)}"
        except Exception as error:
            result = f"Job failed: {self._safe_error(error)}"
        self.comment_issue(number, result)
        self.close_issue(number)
        self.log(f"job {number}: {result.splitlines()[0] if result else ''}")
        return result

    def process_next_job(self):
        if self.is_stopped():
            return None
        jobs = self.list_jobs()
        if not jobs:
            return None
        return self.process_job(jobs[0])

    def sweep(self):
        if self.is_stopped():
            return []
        try:
            self.sync_repo(CARD_REPO)
        except (GitHubError, OSError) as error:
            self.log(f"sweep could not pull {CARD_REPO}: {self._safe_error(error)}")
        self._review_started_in_sweep = False
        merged = []
        linked = set()
        for repo in ALLOWED_REPOS:
            try:
                pull_requests = self._gh_json(
                    [
                        "pr",
                        "list",
                        "--repo",
                        f"{OWNER}/{repo}",
                        "--state",
                        "open",
                        "--limit",
                        "1000",
                        "--json",
                        "number,title,headRefName,files,body",
                    ]
                )
            except GitHubError as error:
                self.log(f"sweep could not list {repo}: {self._safe_error(error)}")
                self._backoff(0)
                continue
            for pull_request in sorted(pull_requests, key=lambda item: int(item.get("number", 0))):
                if repo == CARD_REPO:
                    linked.update(int(n) for n in CLOSING_ISSUE.findall(pull_request.get("body") or ""))
                number = pull_request.get("number")
                branch = str(pull_request.get("headRefName") or "")
                is_harvest = repo == HARVEST_REPO and self._is_harvest_branch(branch)
                is_card = repo == CARD_REPO and self._is_card_only_files(
                    pull_request.get("files")
                )
                is_auto_candidate = (
                    repo == CARD_REPO
                    and branch.startswith(AUTO_MERGE_BRANCH_PREFIX)
                    and not is_card
                    and not is_harvest
                    and CLAUDE_MARKER
                    not in str(pull_request.get("body") or "")
                )
                try:
                    if is_auto_candidate:
                        pr = self.pr_data(repo, number)
                        auto_merged, _pr = self.process_auto_merge_pull_request(
                            repo, number, pr
                        )
                        if auto_merged:
                            merged.append((repo, number))
                            self.log(f"sweep merged {repo}#{number}")
                            continue
                    ok, reason = self.check_merge_rules(
                        repo, number, card=is_card, harvest=is_harvest
                    )
                    if not ok:
                        continue
                    if is_harvest:
                        harvest_merged, _pr = self.process_harvest_pull_request(
                            repo,
                            number,
                            branch=branch,
                        )
                        if harvest_merged:
                            merged.append((repo, number))
                            self.log(f"sweep merged {repo}#{number}")
                            # A merged nightly branch also qualifies if this
                            # runner did not launch the harvest itself.
                            state = self._load_harvest_state()
                            state["last_harvest_merge"] = branch[len(HARVEST_PREFIX):]
                            self._save_harvest_state(state)
                        continue
                    if is_card:
                        card_merged, pr = self.process_card_pull_request(
                            repo,
                            number,
                            branch=pull_request.get("headRefName"),
                        )
                        if card_merged:
                            merged.append((repo, number))
                            self.log(f"sweep merged {repo}#{number}")
                            self.after_card_merge(pr)
                        continue
                    self.merge_pr(repo, number)
                    merged.append((repo, number))
                    self.log(f"sweep merged {repo}#{number}")
                except GitHubError as error:
                    self.log(f"sweep could not check {repo}#{number}: {self._safe_error(error)}")
                    self._backoff(0)
        if self.card_batches_enabled:
            try:
                self.start_next_card_batch(linked)
            except GitHubError as error:
                self.log(f"card lane check failed: {self._safe_error(error)}")
                self._backoff(0)
        return merged

    def _self_update_ready(self):
        checkout_file = self.repos_dir / "Opencode-" / "phone" / "phone_runner.py"
        try:
            if self.runner_file.resolve() != checkout_file.resolve():
                return None
        except OSError:
            return None
        if not self.own_source_hash:
            return None
        current = _file_hash(checkout_file)
        if current is None or current == self.own_source_hash:
            return None
        return checkout_file

    def _new_runner_code_passes(self):
        checkout = self.repos_dir / "Opencode-"
        checks = (
            ["python3", "-m", "py_compile", "phone/phone_runner.py"],
            ["python3", "phone/test_phone_runner.py"],
        )
        for command in checks:
            try:
                result = self.run(
                    command,
                    cwd=checkout,
                    timeout=SELF_UPDATE_CHECK_TIMEOUT,
                )
            except (OSError, subprocess.SubprocessError):
                return False
            if result.returncode != 0:
                return False
        return True

    def _skipped_update_hash(self, source_hash):
        if not source_hash:
            return False
        return source_hash in self._load_watchdog_state()["skipped_updates"]

    def _remember_skipped_update(self, source_hash):
        if not source_hash:
            return
        state = self._load_watchdog_state()
        skipped = state["skipped_updates"]
        if source_hash in skipped:
            return
        skipped.append(source_hash)
        state["skipped_updates"] = skipped
        self._save_watchdog_state(state)

    def maybe_self_update(self):
        checkout_file = self._self_update_ready()
        if checkout_file is None:
            return False
        new_hash = _file_hash(checkout_file)
        if self._skipped_update_hash(new_hash):
            return False
        checkout_commit = _short_commit(self.repos_dir / "Opencode-", self.run)
        stamp = _format_local_time(self._epoch())
        # Check twice before skipping. A flaky test kept #276 from loading on 9 Dec
        # 2026 (the phone then passed all 321 tests), and a skipped hash is never
        # checked again.
        if not self._new_runner_code_passes() and not self._new_runner_code_passes():
            self._remember_skipped_update(new_hash)
            self._append_home_log(
                PHONE_RUNNER_LOG_NAME,
                f"{stamp} local: runner update skipped: new code failed its check "
                f"at {checkout_commit}",
            )
            return False
        self._append_home_log(
            PHONE_RUNNER_LOG_NAME,
            f"{stamp} local: runner update: the checkout's phone_runner.py "
            f"({checkout_commit}) differs from the running code ({self.own_commit}); "
            "re-executing the runner",
        )
        self.release_lock()
        try:
            self.re_exec(sys.executable, [sys.executable] + list(sys.argv))
        except OSError as error:
            self.log(f"runner update failed: {self._safe_error(error)}")
            self.acquire_lock()
            return False
        return True

    def _write_heartbeat(self, state):
        """Tell phone/watchdog.sh the loop is alive (19 Dec 2026).

        Inputs: "busy" while a poll does its work, "idle" just before it sleeps. Outputs: the file
        ~/.phone-runner-heartbeat with the Unix time and the state on two lines. Errors: ignored, so a
        full disk never stops the runner; the watchdog then restarts it.
        """
        try:
            path = self.home / ".phone-runner-heartbeat"
            temp = path.with_name(path.name + ".tmp")
            temp.write_text(f"{int(time.time())}\n{state}\n", encoding="utf-8")
            os.replace(temp, path)
        except OSError:
            pass

    def _ensure_watchdog(self):
        """Start phone/watchdog.sh when it isn't running, so the runner and the watchdog keep each
        other alive. Inputs: none. Outputs: True when a watchdog was started. Errors: logged, never raised.
        """
        script = self.runner_file.parent / "watchdog.sh"
        if not self.start_watchdog or not script.is_file() or self.stop_file.exists():
            return False
        try:
            pid = int((self.home / ".phone-watchdog.pid").read_text(encoding="utf-8").strip())
            cmdline = (self.proc_root / str(pid) / "cmdline").read_bytes()
            if self._pid_alive(pid) and b"watchdog.sh" in cmdline:
                return False
        except (OSError, ValueError):
            pass
        try:
            self.spawn(["bash", str(script)], self.home / "phone-watchdog.log")
        except OSError as error:
            self.log(f"could not start the watchdog: {self._safe_error(error)}")
            return False
        self.log("started the phone runner watchdog")
        return True

    def poll(self):
        self._github_ok = False
        self._write_heartbeat("busy")
        self._ensure_watchdog()
        try:
            if self.is_stopped():
                self.log("STOP is set; waiting")
            else:
                if self._shell_toggle_is_off():
                    self._kill_background_jobs()
                now = self.clock()
                if self._last_sweep is None or now - self._last_sweep >= self.sweep_seconds:
                    self.sweep()
                    self._last_sweep = self.clock()
                else:
                    self._poll_pending_reviews()
                job_result = self.process_next_job()
                self.maybe_night_harvest()
                self.maybe_night_qwen4_bench()
                self.watchdog(stopped=False)
                if job_result is None:
                    self.maybe_self_update()
        except GitHubError as error:
            self.log(f"GitHub error: {self._safe_error(error)}; backing off")
            self._backoff(0)
            self.watchdog(stopped=False)
        except Exception as error:
            self.log(f"error: {self._safe_error(error)}; backing off")
            self._backoff(0)
        self._write_heartbeat("idle")
        self.sleep(self.poll_seconds)

    def _handle_sigterm(self, signum, frame):
        self._kill_background_jobs()
        raise SystemExit(0)

    def run_forever(self):
        if not self.acquire_lock():
            self.log("another phone runner is already running; stopping")
            return 1
        previous = None
        try:
            previous = signal.signal(signal.SIGTERM, self._handle_sigterm)
            while True:
                self.poll()
        finally:
            self._kill_background_jobs()
            self.release_lock()
            if previous is not None:
                signal.signal(signal.SIGTERM, previous)


def main():
    runner = PhoneRunner()
    return runner.run_forever()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--mission-launch":
        sys.exit(_launch_mission_with_log(*sys.argv[2:]))
    if len(sys.argv) in (3, 4) and sys.argv[1] == "--omniroute-service":
        sys.exit(_launch_omniroute(*sys.argv[2:]))
    sys.exit(main())
