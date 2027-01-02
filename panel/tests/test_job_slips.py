"""Tests for panel.job_slips."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

import pytest

from panel.api import PanelData, create_server
from panel.botlog import BotLogStore, sanitize_text
from panel.job_slips import JobSlips, VALID_ERROR_CODES
from panel.jobs import JobStore


FIXED_TIME = 1798912800.0  # 2027-01-02T18:00:00Z (2027-01-02 in Vancouver)

COMPLETE_CHANGES = {
    "goal": "A web page that works out the tip and the total",
    "will_do": ["One page that works at phone size"],
    "wont_do": ["Accounts", "Saving old bills"],
    "done_when": [
        "Shows the tip and the total",
        "Says what is wrong when a box is empty",
    ],
    "examples": [
        {
            "given": {"Bill": "50.00", "Tip percent": "15"},
            "press": "Work it out",
            "expect": {"Tip": "7.50", "Total": "57.50"},
        }
    ],
    "limits": {"usd": 0.25, "minutes": 30, "repair_rounds": 2},
}


def _make_clock(start: float = FIXED_TIME):
    state = {"now": start}

    def clock() -> float:
        return state["now"]

    def advance(seconds: float) -> None:
        state["now"] += seconds

    return clock, advance


def _made_up_secret() -> str:
    """Return a clearly fake token that panel.botlog.sanitize_text detects."""
    candidates = [
        "ghp_1234567890abcdef1234567890abcdef1234",
        "sk-1234567890abcdef1234567890abcdef1234567890abcdef",
        "AKIAIOSFODNN7EXAMPLE",
        "AIzaSyDummyKeyForTestingOnly12345678901",
        "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC\n-----END PRIVATE KEY-----",
    ]
    for token in candidates:
        cleaned, marks = sanitize_text(token)
        if marks > 0 or cleaned != token:
            return token
    pytest.fail("No made-up test secret matched sanitize_text")


@pytest.fixture
def stores(tmp_path):
    private = tmp_path / "state"
    private.mkdir(mode=0o700)
    jobs = JobStore(private / "jobs.sqlite3")
    log_dir = tmp_path / "log"
    yield jobs, (lambda: BotLogStore(log_dir)), private / "jobs.sqlite3", log_dir
    jobs.close()


def test_1_exact_words_in_log_and_slip(stores):
    jobs, open_log, _, _ = stores
    clock, _ = _make_clock()
    slips = JobSlips(jobs, open_log, clock=clock)

    raw_words = "  Make a  tip calculator\n\nwith double  spaces  and emoji 🍕🎉  "
    created = slips.create(raw_words, "public")
    slip = created["slip"]

    assert slip["schema"] == "job-slip/1"
    assert slip["job_id"] == "job-20270102-0001"
    assert slip["owner_words"] == raw_words
    assert slip["goal"] == ""
    assert slip["will_do"] == []
    assert slip["wont_do"] == []
    assert slip["done_when"] == []
    assert slip["examples"] == []
    assert slip["missing"] == ["goal", "will_do", "done_when", "examples"]
    assert slip["privacy"] == "public"
    assert slip["limits"] == {"usd": 0.25, "minutes": 30, "repair_rounds": 2}
    assert slip["agreed_at"] is None
    assert slip["replaces"] is None
    assert "fingerprint" not in slip
    assert isinstance(created["fingerprint"], str) and len(created["fingerprint"]) == 64

    with open_log() as log:
        messages = log.list_messages(conversation="job-slips", source="panel")
    assert len(messages) == 1
    assert messages[0]["text"] == raw_words
    assert messages[0]["author"] == "micah"
    assert messages[0]["role"] == "user"
    assert bool(messages[0]["legal"]) is False


def test_2_broken_log_saves_no_slip(stores):
    jobs, _, _, _ = stores

    def broken_log():
        raise OSError("disk full at /secret/internal/path")

    slips = JobSlips(jobs, broken_log, clock=lambda: FIXED_TIME)
    status, body = slips.handle(
        "POST",
        "/v1/slips",
        {"owner_words": "Make a timer page", "privacy": "public"},
    )
    assert status == 503
    assert body["schema"] == "error/1"
    assert body["code"] == "STOPPED"
    assert "/secret/internal/path" not in json.dumps(body)
    assert "disk full" not in json.dumps(body)
    assert slips.newest() == []


@pytest.mark.parametrize("privacy", ["private", "family", "legal"])
def test_3_non_public_refused_and_no_slip_saved(stores, privacy):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    status, body = slips.handle(
        "POST",
        "/v1/slips",
        {"owner_words": f"My {privacy} note", "privacy": privacy},
    )
    assert status == 400
    assert body["schema"] == "error/1"
    assert body["code"] == "STOPPED"
    assert "public" in body["plain"].lower()
    assert slips.newest() == []

    with open_log() as log:
        messages = log.list_messages(conversation="job-slips", source="panel")
    assert len(messages) == 1
    assert messages[0]["text"] == f"My {privacy} note"
    assert bool(messages[0]["legal"]) is True


def test_4_secret_refused_and_absent_from_both_stores(stores):
    jobs, open_log, jobs_path, log_dir = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    secret = _made_up_secret()
    status, body = slips.handle(
        "POST",
        "/v1/slips",
        {"owner_words": f"Use token {secret} here", "privacy": "public"},
    )
    assert status == 400
    assert body["schema"] == "error/1"
    assert body["code"] == "STOPPED"
    assert secret not in json.dumps(body)
    assert slips.newest() == []

    with open_log() as log:
        messages = log.list_messages(conversation="job-slips", source="panel")
    for msg in messages:
        assert secret not in msg["text"]

    assert secret.encode("utf-8") not in Path(jobs_path).read_bytes()
    for file_path in Path(log_dir).rglob("*"):
        if file_path.is_file():
            assert secret.encode("utf-8") not in file_path.read_bytes()


def test_5_can_start_false_cases(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    # Unknown slip
    assert slips.can_start("job-20270102-9999") is False
    assert slips.can_start("") is False

    # New slip
    created = slips.create("Make a tip calculator", "public")
    first_id = created["slip"]["job_id"]
    assert slips.can_start(first_id) is False

    # Something missing (no done_when)
    partial = slips.change(
        first_id,
        {
            "goal": "Tip calculator",
            "will_do": ["Works on phone"],
            "examples": COMPLETE_CHANGES["examples"],
        },
    )
    assert slips.can_start(partial["slip"]["job_id"]) is False

    # No example (everything else filled)
    no_example = slips.change(
        partial["slip"]["job_id"],
        {
            "done_when": ["Shows tip"],
            "examples": [],
        },
    )
    assert slips.can_start(no_example["slip"]["job_id"]) is False

    # Complete but not agreed
    complete = slips.change(no_example["slip"]["job_id"], COMPLETE_CHANGES)
    complete_id = complete["slip"]["job_id"]
    assert slips.can_start(complete_id) is False

    # Agree, then replace -> old agreed slip can no longer start
    slips.agree(complete_id, complete["fingerprint"])
    assert slips.can_start(complete_id) is True

    newer = slips.change(complete_id, {"goal": "Updated tip calculator"})
    assert slips.can_start(complete_id) is False
    assert slips.can_start(newer["slip"]["job_id"]) is False


def test_6_full_slip_agreed_with_right_fingerprint_can_start(stores):
    jobs, open_log, _, _ = stores
    clock, advance = _make_clock()
    slips = JobSlips(jobs, open_log, clock=clock)

    created = slips.create("Make a tip calculator web page", "public")
    filled = slips.change(created["slip"]["job_id"], COMPLETE_CHANGES)
    fp = filled["fingerprint"]
    job_id = filled["slip"]["job_id"]

    advance(60)
    agreed_1 = slips.agree(job_id, fp)
    assert agreed_1["slip"]["agreed_at"] == "2027-01-02T18:01:00Z"
    assert agreed_1["fingerprint"] == fp
    assert slips.can_start(job_id) is True

    # Agreeing twice keeps the first agreed_at and returns the same answer
    advance(120)
    agreed_2 = slips.agree(job_id, fp)
    assert agreed_2 == agreed_1

    with open_log() as log:
        messages = log.list_messages(conversation="job-slips", source="panel")
    assert len(messages) == 2
    assert job_id in messages[1]["text"]
    assert fp in messages[1]["text"]


def test_7_agree_with_old_fingerprint_gives_409_and_changes_nothing(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    created = slips.create("Make a tip calculator", "public")
    filled = slips.change(created["slip"]["job_id"], COMPLETE_CHANGES)
    job_id = filled["slip"]["job_id"]

    status, body = slips.handle(
        "POST",
        f"/v1/slips/{job_id}/agree",
        {"seen": created["fingerprint"]},
    )
    assert status == 409
    assert body["schema"] == "error/1"
    assert body["code"] == "NOT_AGREED"

    after = slips.get(job_id)
    assert after["slip"]["agreed_at"] is None
    assert slips.can_start(job_id) is False


def test_8_change_preserves_old_slip_and_clears_yes(stores):
    jobs, open_log, _, _ = stores
    clock, advance = _make_clock()
    slips = JobSlips(jobs, open_log, clock=clock)

    created = slips.create("Make a tip calculator", "public")
    filled = slips.change(created["slip"]["job_id"], COMPLETE_CHANGES)
    advance(30)
    agreed = slips.agree(filled["slip"]["job_id"], filled["fingerprint"])
    before_json = json.dumps(agreed["slip"], sort_keys=True)

    advance(30)
    changed = slips.change(
        agreed["slip"]["job_id"],
        {"goal": "A simpler tip calculator"},
    )

    old_after = slips.get(agreed["slip"]["job_id"])
    assert json.dumps(old_after["slip"], sort_keys=True) == before_json
    assert changed["slip"]["replaces"] == agreed["slip"]["job_id"]
    assert changed["slip"]["agreed_at"] is None
    assert changed["slip"]["owner_words"] == "Make a tip calculator"
    assert slips.can_start(agreed["slip"]["job_id"]) is False
    assert slips.can_start(changed["slip"]["job_id"]) is False

    newest = slips.newest()
    assert [item["slip"]["job_id"] for item in newest] == [changed["slip"]["job_id"]]

    chain = slips.history(created["slip"]["job_id"])
    assert [item["slip"]["job_id"] for item in chain] == [
        created["slip"]["job_id"],
        agreed["slip"]["job_id"],
        changed["slip"]["job_id"],
    ]


def test_9_changing_owner_words_or_agreed_at_and_bad_limits_refused(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    created = slips.create("Make a tip calculator", "public")
    job_id = created["slip"]["job_id"]

    for bad_change in [
        {"owner_words": "Different words"},
        {"agreed_at": "2027-01-02T18:00:00Z"},
        {"privacy": "private"},
        {"limits": {"usd": True}},
        {"limits": {"usd": False}},
        {"limits": {"usd": float("nan")}},
        {"limits": {"usd": float("inf")}},
        {"limits": {"usd": 0}},
        {"limits": {"usd": 1.01}},
        {"limits": {"minutes": True}},
        {"limits": {"minutes": 0}},
        {"limits": {"minutes": 61}},
        {"limits": {"repair_rounds": False}},
        {"limits": {"repair_rounds": 3}},
        {"will_do": [f"item {i}" for i in range(21)]},
        {"examples": [COMPLETE_CHANGES["examples"][0] for _ in range(11)]},
        {"examples": [{"given": {}, "press": "Go", "expect": {"Out": "1"}}]},
        {"examples": [{"given": {"In": "1"}, "press": "", "expect": {"Out": "1"}}]},
        {"examples": [{"given": {"In": "1"}, "press": "Go", "expect": {}}]},
    ]:
        status, body = slips.handle(
            "POST",
            f"/v1/slips/{job_id}/change",
            {"changes": bad_change},
        )
        assert status == 400, f"Expected 400 for {bad_change}, got {status}: {body}"
        assert body["schema"] == "error/1"
        assert body["code"] in VALID_ERROR_CODES

    assert len(slips.history(job_id)) == 1


def test_10_two_concurrent_changes_exactly_one_wins(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    created = slips.create("Make a tip calculator", "public")
    job_id = created["slip"]["job_id"]

    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def worker(goal_text: str) -> None:
        barrier.wait()
        res = slips.handle(
            "POST",
            f"/v1/slips/{job_id}/change",
            {"changes": {"goal": goal_text}},
        )
        with lock:
            results.append(res)

    threads = [
        threading.Thread(target=worker, args=("Goal A",)),
        threading.Thread(target=worker, args=("Goal B",)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    statuses = sorted(status for status, _ in results)
    assert statuses == [201, 409]
    conflict_body = next(body for status, body in results if status == 409)
    assert conflict_body["plain"] == "This slip was already changed. Open the newest one."
    assert len(slips.history(job_id)) == 2


def test_11_twenty_concurrent_slips_get_twenty_unique_ids(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    count = 20
    barrier = threading.Barrier(count)
    ids: list[str] = []
    errors: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def worker(index: int) -> None:
        barrier.wait()
        status, body = slips.handle(
            "POST",
            "/v1/slips",
            {"owner_words": f"Concurrent job {index}", "privacy": "public"},
        )
        with lock:
            if status == 201:
                ids.append(body["slip"]["job_id"])
            else:
                errors.append((status, body))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(ids) == count
    assert len(set(ids)) == count
    assert sorted(ids) == [f"job-20270102-{i:04d}" for i in range(1, count + 1)]


def test_12_persists_after_closing_and_reopening_stores(tmp_path):
    private = tmp_path / "state"
    private.mkdir(mode=0o700)
    db_path = private / "jobs.sqlite3"
    log_dir = tmp_path / "log"
    open_log = lambda: BotLogStore(log_dir)

    jobs1 = JobStore(db_path)
    slips1 = JobSlips(jobs1, open_log, clock=lambda: FIXED_TIME)
    created = slips1.create("Make a budget page", "public")
    filled = slips1.change(created["slip"]["job_id"], COMPLETE_CHANGES)
    agreed = slips1.agree(filled["slip"]["job_id"], filled["fingerprint"])
    jobs1.close()

    jobs2 = JobStore(db_path)
    try:
        slips2 = JobSlips(jobs2, open_log, clock=lambda: FIXED_TIME)
        fetched = slips2.get(agreed["slip"]["job_id"])
        assert fetched == agreed
        assert slips2.can_start(agreed["slip"]["job_id"]) is True
        assert len(slips2.history(agreed["slip"]["job_id"])) == 2
        assert [item["slip"]["job_id"] for item in slips2.newest()] == [
            agreed["slip"]["job_id"]
        ]
        # Next slip continues numbering cleanly after reopen
        next_slip = slips2.create("Another page", "public")
        assert next_slip["slip"]["job_id"] == "job-20270102-0003"
    finally:
        jobs2.close()

    with open_log() as log:
        messages = log.list_messages(conversation="job-slips", source="panel")
    assert len(messages) == 3


def test_13_all_routes_wrong_shapes_and_no_inner_error_text(stores):
    jobs, open_log, jobs_path, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)

    created = slips.create("Make a tip calculator", "public")
    job_id = created["slip"]["job_id"]

    cases = [
        ("GET", "/v1/slips?limit=abc", None, 400),
        ("GET", "/v1/slips?extra=1", None, 400),
        ("POST", "/v1/slips", "not-a-dict", 400),
        ("POST", "/v1/slips", {"owner_words": "hi"}, 400),
        ("POST", "/v1/slips", {"owner_words": "hi", "privacy": "public", "extra": 1}, 400),
        ("POST", "/v1/slips", {"owner_words": "   ", "privacy": "public"}, 400),
        ("POST", "/v1/slips", {"owner_words": "x" * 6001, "privacy": "public"}, 400),
        ("GET", "/v1/slips/job-20270102-9999", None, 404),
        ("POST", f"/v1/slips/{job_id}/change", [], 400),
        ("POST", f"/v1/slips/{job_id}/change", {"changes": {}, "extra": 1}, 400),
        ("POST", f"/v1/slips/{job_id}/change", {"changes": {}}, 400),
        ("POST", "/v1/slips/job-20270102-9999/change", {"changes": {"goal": "Hi"}}, 404),
        ("POST", f"/v1/slips/{job_id}/agree", None, 400),
        ("POST", f"/v1/slips/{job_id}/agree", {"seen": "abc", "extra": 1}, 400),
        ("POST", f"/v1/slips/{job_id}/agree", {"seen": created["fingerprint"]}, 400),
        ("POST", "/v1/slips/job-20270102-9999/agree", {"seen": "abc"}, 404),
        ("DELETE", "/v1/slips", None, 405),
        ("GET", f"/v1/slips/{job_id}/agree", None, 405),
        ("GET", "/v1/unknown", None, 404),
    ]

    forbidden_snippets = ["Traceback", "sqlite", "File ", str(jobs_path), "KeyError", "TypeError"]

    for method, path, body, expected_status in cases:
        status, resp = slips.handle(method, path, body)
        assert status == expected_status, f"{method} {path} -> {status} {resp}"
        assert resp["schema"] == "error/1"
        assert resp["code"] in VALID_ERROR_CODES
        assert isinstance(resp["plain"], str) and len(resp["plain"]) > 0
        serialized = json.dumps(resp)
        for snippet in forbidden_snippets:
            assert snippet.lower() not in serialized.lower()

    # Happy paths on every route
    s_list, b_list = slips.handle("GET", "/v1/slips", None)
    assert s_list == 200 and len(b_list["slips"]) == 1

    s_get, b_get = slips.handle("GET", f"/v1/slips/{job_id}", None)
    assert s_get == 200
    assert b_get["slip"]["job_id"] == job_id
    assert b_get["fingerprint"] == created["fingerprint"]
    assert len(b_get["history"]) == 1

    s_chg, b_chg = slips.handle(
        "POST",
        f"/v1/slips/{job_id}/change",
        {"changes": COMPLETE_CHANGES},
    )
    assert s_chg == 201
    new_id = b_chg["slip"]["job_id"]

    s_agr, b_agr = slips.handle(
        "POST",
        f"/v1/slips/{new_id}/agree",
        {"seen": b_chg["fingerprint"]},
    )
    assert s_agr == 200
    assert b_agr["slip"]["agreed_at"] is not None

    # Closed DB triggers clean 503 with no internal error leak
    jobs.close()
    s_err, b_err = slips.handle("GET", "/v1/slips", None)
    assert s_err == 503
    assert b_err["schema"] == "error/1"
    assert b_err["code"] == "STOPPED"
    serialized = json.dumps(b_err)
    for snippet in forbidden_snippets:
        assert snippet.lower() not in serialized.lower()


def test_14_two_rows_with_the_same_name_are_refused_not_lost(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)
    job_id = slips.create("Make a tip calculator", "public")["slip"]["job_id"]
    example = {"given": {"Bill": "50", "Bill ": "60"}, "press": "Go", "expect": {"Tip": "5"}}
    status, body = slips.handle("POST", f"/v1/slips/{job_id}/change", {"changes": {"examples": [example]}})
    assert status == 400 and "same name" in body["plain"]


def test_15_two_programs_on_one_database_never_share_a_number(tmp_path):
    private = tmp_path / "state"
    private.mkdir(mode=0o700)
    stores = [JobStore(private / "jobs.sqlite3") for _ in range(2)]
    both = [JobSlips(store, lambda: BotLogStore(tmp_path / "log"), clock=lambda: FIXED_TIME) for store in stores]
    barrier, results = threading.Barrier(16), []

    def worker(index):
        barrier.wait()
        results.append(both[index % 2].handle(
            "POST", "/v1/slips", {"owner_words": f"Job {index}", "privacy": "public"}))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(16)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert [status for status, _ in results] == [201] * 16
    assert len({body["slip"]["job_id"] for _, body in results}) == 16
    [store.close() for store in stores]


def test_16_a_broken_character_is_explained(stores):
    jobs, open_log, _, _ = stores
    slips = JobSlips(jobs, open_log, clock=lambda: FIXED_TIME)
    status, body = slips.handle("POST", "/v1/slips", {"owner_words": "bad \ud800", "privacy": "public"})
    assert status == 400 and "broken character" in body["plain"]


@pytest.fixture
def panel(tmp_path, monkeypatch):
    private = tmp_path / "state"
    private.mkdir(mode=0o700)
    monkeypatch.setenv("OPENCODE_JOBS_DB", str(private / "jobs.sqlite3"))
    monkeypatch.setenv("BOTLOG_DIR", str(tmp_path / "log"))
    data = PanelData()
    server = create_server(port=0, data=data, write_token="made-up-token")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def call(method, path, body=None, token="made-up-token"):
        client = http.client.HTTPConnection("localhost", server.server_address[1], timeout=10)
        raw = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        client.request(method, path, raw, {"X-Panel-Token": token} if token else {})
        response = client.getresponse()
        answer = json.loads(response.read())
        client.close()
        return response.status, answer

    yield call
    server.shutdown()
    server.server_close()
    thread.join()
    data.close()


def test_17_the_panel_serves_slips_only_with_the_token(panel):
    words = {"owner_words": "Make a tip calculator", "privacy": "public"}
    for token in (None, "wrong"):
        assert panel("POST", "/v1/slips", words, token)[0] == 401
        assert panel("GET", "/v1/slips", None, token)[0] == 401
    status, made = panel("POST", "/v1/slips", words)
    assert status == 201
    job_id = made["slip"]["job_id"]
    status, full = panel("POST", f"/v1/slips/{job_id}/change", {"changes": COMPLETE_CHANGES})
    assert status == 201
    status, agreed = panel("POST", f"/v1/slips/{full['slip']['job_id']}/agree", {"seen": full["fingerprint"]})
    assert status == 200 and agreed["slip"]["agreed_at"]
    # Agreeing starts nothing: no job was made.
    queue = panel("GET", "/v1/queue", None)[1]
    assert queue["lanes"] == [] or all(lane["jobs"] == [] for lane in queue["lanes"])


def test_18_the_panel_takes_the_longest_words_and_refuses_bad_bodies(panel):
    assert panel("POST", "/v1/slips", {"owner_words": "\U0001f355" * 6000, "privacy": "public"})[0] == 201
    for raw in (b"", b"not json", b"[" * 100000, b"x" * 200000):
        status, body = panel("POST", "/v1/slips", raw)
        assert status == 400 and body["schema"] == "error/1"
