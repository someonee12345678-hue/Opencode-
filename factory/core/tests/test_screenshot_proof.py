import json
import io
from types import SimpleNamespace
from urllib.parse import unquote, urlparse

from factory import screenshot_proof
from factory import publish
from factory.publish import Publisher


def _snapshots(root):
    before = root / "before"
    after = root / "after"
    before.mkdir(parents=True)
    after.mkdir()
    (before / "index.html").write_text(
        '<main><h1>Before</h1><input type="password" value="hidden">'
        '<script>fetch("https://example.invalid/secret")</script>'
        '<img src="file:///etc/passwd" onerror="alert(1)"></main>'
    )
    (before / "theme.css").write_text("body { color: #123; }")
    (after / "index.html").write_text("<main><h1>After</h1></main>")
    (after / "theme.css").write_text("body { color: #456; }")
    return {"before": "before", "after": "after"}


def _fake_browser(monkeypatch):
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        url = args[-1]
        html_path = unquote(urlparse(url).path)
        with open(html_path, encoding="utf-8") as handle:
            content = handle.read()
        assert "<script" not in content
        assert "onerror" not in content
        assert "file:///etc/passwd" not in content
        assert 'value="hidden"' not in content
        assert "https://example.invalid" not in content
        output = next(
            arg.split("=", 1)[1]
            for arg in args
            if arg.startswith("--screenshot=")
        )
        with open(output, "wb") as handle:
            handle.write(b"\x89PNG\r\n\x1a\nproof")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(
        screenshot_proof,
        "_find_browser",
        lambda: "/installed/chromium",
    )
    monkeypatch.setattr(screenshot_proof.subprocess, "run", run)
    return calls


def test_publisher_persists_skip_reason_without_screenshot_files(monkeypatch):
    files = {}

    class Buffer(io.StringIO):
        def close(self):
            pass

    def open_file(path, *args, **kwargs):
        files[path] = Buffer()
        return files[path]

    monkeypatch.setattr(publish.os, "makedirs", lambda *args, **kwargs: None)
    monkeypatch.setattr("builtins.open", open_file)
    result = {
        "status": "packaged",
        "artifact": {"index.html": "<main>app</main>"},
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "changed_files": ["panel/ui/index.html"],
    }

    Publisher("/proof-artifacts").publish({"id": "example"}, result)

    proof_path = "/proof-artifacts/example/screenshot-proof.json"
    assert json.loads(files[proof_path].getvalue()) == {
        "status": "skipped",
        "reason": "sandbox-root-unavailable",
    }
    assert proof_path in result["published"]["files"]


def test_publisher_captures_static_before_and_after_for_panel_ui(tmp_path, monkeypatch):
    calls = _fake_browser(monkeypatch)
    sandbox_root = tmp_path / "sandbox"
    sandbox_root.mkdir()
    result = {
        "status": "packaged",
        "artifact": {"index.html": "<main>app</main>"},
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "changed_files": ["panel/ui/index.html"],
        "ui_screenshot_snapshots": _snapshots(sandbox_root),
    }

    published = Publisher(
        str(tmp_path / "art"),
        sandbox_root=str(sandbox_root),
    ).publish({"id": "ui-1"}, result)

    out = tmp_path / "art" / "ui-1"
    assert len(calls) == 2
    assert (out / "ui-before.png").read_bytes().startswith(b"\x89PNG")
    assert (out / "ui-after.png").read_bytes().startswith(b"\x89PNG")
    assert result["screenshot_proof"] == {
        "status": "captured",
        "files": ["ui-before.png", "ui-after.png"],
        "linked_to_pull_request": False,
        "rendering": "static-html-javascript-disabled",
    }
    assert json.loads((out / "screenshot-proof.json").read_text()) == result["screenshot_proof"]
    assert set(published["published"]["files"]) >= {
        str(out / "ui-before.png"),
        str(out / "ui-after.png"),
    }
    assert "ui_screenshot_snapshots" not in result


def test_publisher_records_browser_unavailable_on_panel_ui_job(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(screenshot_proof, "_find_browser", lambda: None)
    sandbox_root = tmp_path / "sandbox"
    sandbox_root.mkdir()
    result = {
        "status": "packaged",
        "artifact": {"index.html": "<main>app</main>"},
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "changed_files": ["panel/ui/theme.css"],
        "ui_screenshot_snapshots": _snapshots(sandbox_root),
    }

    Publisher(
        str(tmp_path / "art"),
        sandbox_root=str(sandbox_root),
    ).publish({"id": "ui-no-browser"}, result)

    assert result["screenshot_proof"] == {
        "status": "skipped",
        "reason": "headless-browser-unavailable",
    }
    proof_file = tmp_path / "art" / "ui-no-browser" / "screenshot-proof.json"
    assert json.loads(proof_file.read_text()) == result["screenshot_proof"]


def test_publisher_fails_closed_without_configured_sandbox(tmp_path):
    result = {
        "status": "packaged",
        "artifact": {"index.html": "<main>app</main>"},
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "changed_files": ["panel/ui/index.html"],
        "ui_screenshot_snapshots": {"before": "before", "after": "after"},
    }

    Publisher(str(tmp_path / "art")).publish({"id": "ui-no-sandbox"}, result)

    assert result["screenshot_proof"] == {
        "status": "skipped",
        "reason": "sandbox-root-unavailable",
    }


def test_publisher_does_not_capture_non_ui_changes(tmp_path, monkeypatch):
    calls = _fake_browser(monkeypatch)
    sandbox_root = tmp_path / "sandbox"
    sandbox_root.mkdir()
    result = {
        "status": "packaged",
        "artifact": {"code.py": "pass"},
        "proof": {"ok": True},
        "rollback_plan": {"restore": "reinstall"},
        "changed_files": ["factory/core/factory/publish.py"],
        "ui_screenshot_snapshots": _snapshots(sandbox_root),
    }

    Publisher(
        str(tmp_path / "art"),
        sandbox_root=str(sandbox_root),
    ).publish({"id": "not-ui"}, result)

    assert not calls
    assert "screenshot_proof" not in result
    assert "ui_screenshot_snapshots" not in result


def test_capture_rejects_non_panel_and_unsafe_source_content(tmp_path):
    assert screenshot_proof.capture_screenshot_proof(
        ["panel/../secrets.txt"],
        str(tmp_path),
        {},
        str(tmp_path),
    ) is None
    try:
        screenshot_proof._document(
            "<main>safe</main>",
            "body { background: url(https://example.invalid) }",
        )
    except ValueError as error:
        assert str(error) == "unsafe-css"
    else:
        raise AssertionError("external CSS resource was accepted")


def test_capture_rejects_snapshot_path_escape(tmp_path, monkeypatch):
    _fake_browser(monkeypatch)
    result = screenshot_proof.capture_screenshot_proof(
        ["panel/ui/index.html"],
        str(tmp_path),
        {"before": "../outside", "after": "after"},
        str(tmp_path),
    )

    assert result == {
        "status": "skipped",
        "reason": "unsafe-or-unavailable-sandbox-snapshot",
    }
