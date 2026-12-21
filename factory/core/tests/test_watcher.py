"""Folder-watcher: debounce, dedup by content hash, quarantine bad files."""

import os
import time

from factory.adapters.watcher import FolderWatcher


def write(path, content):
    with open(path, "w") as handle:
        handle.write(content)


def test_valid_job_is_collected(tmp_path):
    watcher = FolderWatcher(
        str(tmp_path / "inbox"),
        str(tmp_path / "processed"),
        str(tmp_path / "quarantine"),
        debounce_seconds=0.01,
    )
    write(
        tmp_path / "inbox" / "job1.json",
        '{"id": "j1", "text": "hello"}',
    )
    jobs = watcher.scan()
    assert len(jobs) == 1
    assert jobs[0]["id"] == "j1"
    assert not os.path.exists(
        tmp_path / "inbox" / "job1.json"
    )
    assert os.path.exists(
        tmp_path / "processed" / "job1.json"
    )


def test_malformed_file_is_quarantined(tmp_path):
    watcher = FolderWatcher(
        str(tmp_path / "inbox"),
        str(tmp_path / "processed"),
        str(tmp_path / "quarantine"),
        debounce_seconds=0.01,
    )
    write(
        tmp_path / "inbox" / "bad.json",
        "not json at all",
    )
    write(
        tmp_path / "inbox" / "missing.json",
        '{"id": "x"}',
    )
    jobs = watcher.scan()
    assert jobs == []
    quarantined = os.listdir(
        tmp_path / "quarantine"
    )
    assert sorted(quarantined) == [
        "bad.json",
        "missing.json",
    ]


def test_duplicate_content_is_deduplicated(tmp_path):
    watcher = FolderWatcher(
        str(tmp_path / "inbox"),
        str(tmp_path / "processed"),
        str(tmp_path / "quarantine"),
        debounce_seconds=0.01,
    )
    body = '{"id": "j1", "text": "same bytes"}'
    write(tmp_path / "inbox" / "a.json", body)
    assert len(watcher.scan()) == 1
    write(tmp_path / "inbox" / "b.json", body)
    assert watcher.scan() == []


def test_debounce_waits_for_stable_file(tmp_path):
    watcher = FolderWatcher(
        str(tmp_path / "inbox"),
        str(tmp_path / "processed"),
        str(tmp_path / "quarantine"),
        debounce_seconds=0.05,
    )
    path = tmp_path / "inbox" / "growing.json"
    write(path, '{"id": "j')
    assert watcher.scan() == []
    write(path, '{"id": "j9", "text": "done"}')
    time.sleep(0.1)
    assert len(watcher.scan()) == 1
