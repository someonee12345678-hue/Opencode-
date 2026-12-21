"""Create local, static before/after UI screenshots with an installed browser."""

from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess


_ALLOWED_TAGS = frozenset(
    (
        "a", "article", "aside", "b", "blockquote", "body", "br", "button",
        "caption", "code", "dd", "div", "dl", "dt", "em", "fieldset",
        "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4",
        "h5", "h6", "head", "header", "hr", "html", "i", "input", "label",
        "legend", "li", "main", "meta", "nav", "ol", "option", "p", "pre",
        "progress", "section", "select", "small", "span", "strong", "table",
        "tbody", "td", "th", "thead", "title", "tr", "ul",
    )
)
_VOID_TAGS = frozenset(("br", "hr", "input", "meta", "progress"))
_ALLOWED_ATTRIBUTES = frozenset(
    (
        "aria-current", "aria-hidden", "aria-label", "aria-live", "class",
        "colspan", "data-tab", "disabled", "hidden", "id", "role", "scope",
        "type",
    )
)
_BLOCKED_CSS = re.compile(
    r"url\s*\(|@import|@font-face|expression\s*\(|behavior\s*:|"
    r"-moz-binding|javascript\s*:|https?\s*:|file\s*:|</?style",
    re.IGNORECASE,
)
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_MAX_SOURCE_BYTES = 1_000_000
_MAX_SCREENSHOT_BYTES = 8_000_000
_BROWSER_NAMES = ("chromium", "chromium-browser", "google-chrome")


class _StaticHTML(HTMLParser):
    """Rebuild a small, inert subset of HTML without active attributes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.suppressed = []

    def handle_starttag(self, tag, attrs):
        if self.suppressed:
            if tag == self.suppressed[-1]:
                self.suppressed.append(tag)
            return
        if tag in ("script", "style", "iframe", "object", "template", "svg", "math"):
            self.suppressed.append(tag)
            return
        if tag not in _ALLOWED_TAGS:
            return
        safe_attrs = []
        for name, value in attrs:
            if name not in _ALLOWED_ATTRIBUTES:
                continue
            if name in ("hidden", "disabled"):
                if value is not None:
                    safe_attrs.append(name)
                continue
            if value is not None:
                safe_attrs.append('%s="%s"' % (name, _escape_attribute(value)))
        suffix = (" " + " ".join(safe_attrs)) if safe_attrs else ""
        self.output.append("<%s%s>" % (tag, suffix))

    def handle_endtag(self, tag):
        if self.suppressed:
            if tag == self.suppressed[-1]:
                self.suppressed.pop()
            return
        if tag in _ALLOWED_TAGS and tag not in _VOID_TAGS:
            self.output.append("</%s>" % tag)

    def handle_data(self, data):
        if not self.suppressed:
            self.output.append(_escape_text(data))


def _escape_text(value):
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _escape_attribute(value):
    return _escape_text(str(value)).replace('"', "&quot;").replace("'", "&#x27;")


def _sanitize_html(source):
    if not isinstance(source, str) or len(source.encode("utf-8")) > _MAX_SOURCE_BYTES:
        raise ValueError("invalid-html")
    parser = _StaticHTML()
    parser.feed(source)
    parser.close()
    return "".join(parser.output)


def _sanitize_css(source):
    if not isinstance(source, str) or len(source.encode("utf-8")) > _MAX_SOURCE_BYTES:
        raise ValueError("invalid-css")
    if _BLOCKED_CSS.search(source) or "<" in source or ">" in source:
        raise ValueError("unsafe-css")
    return source


def _document(html, css):
    safe_html = _sanitize_html(html)
    safe_css = _sanitize_css(css)
    policy = (
        "default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; "
        "font-src 'none'; media-src 'none'; object-src 'none'; "
        "form-action 'none'; base-uri 'none'"
    )
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="%s">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<style>%s</style></head>%s</html>"
    ) % (_escape_attribute(policy), safe_css, safe_html)


def _find_browser():
    for name in _BROWSER_NAMES:
        path = shutil.which(name)
        if path:
            return path
    return None


def _sandbox_file(root, relative, filename):
    if (
        not isinstance(relative, str)
        or not relative
        or "\\" in relative
        or os.path.isabs(relative)
        or any(part in ("", ".", "..") for part in relative.split("/"))
    ):
        raise ValueError("unsafe-sandbox-path")
    directory = root
    for part in relative.split("/"):
        directory = directory / part
        if directory.is_symlink():
            raise ValueError("sandbox-symlink")
    path = directory / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError("sandbox-file-unavailable")
    if path.stat().st_size > _MAX_SOURCE_BYTES:
        raise ValueError("sandbox-file-too-large")
    resolved = path.resolve()
    if os.path.commonpath((str(root), str(resolved))) != str(root):
        raise ValueError("unsafe-sandbox-path")
    return resolved


def _is_panel_ui_change(changed_files):
    if not isinstance(changed_files, (list, tuple)):
        return False
    for name in changed_files:
        if not isinstance(name, str) or "\\" in name or name.startswith("/"):
            continue
        parts = name.split("/")
        if all(part not in ("", ".", "..") for part in parts):
            if len(parts) > 2 and parts[:2] == ["panel", "ui"]:
                return True
    return False


def capture_screenshot_proof(changed_files, sandbox_root, snapshots, output_dir):
    """Capture static snapshots from directories inside the sandbox.

    Snapshot values are relative directory names containing ``index.html``
    and optionally ``theme.css``. The renderer rebuilds the HTML from an
    allowlist, omits scripts and remote resources, and runs JavaScript disabled.
    """
    if not _is_panel_ui_change(changed_files):
        return None
    if not sandbox_root:
        return {"status": "skipped", "reason": "sandbox-root-unavailable"}
    if not isinstance(snapshots, dict):
        return {"status": "skipped", "reason": "sandbox-snapshots-unavailable"}
    if not snapshots.get("before") or not snapshots.get("after"):
        return {"status": "skipped", "reason": "sandbox-snapshots-unavailable"}

    browser = _find_browser()
    if not browser:
        return {"status": "skipped", "reason": "headless-browser-unavailable"}

    supplied_root = Path(sandbox_root)
    if supplied_root.is_symlink():
        return {"status": "skipped", "reason": "sandbox-root-unavailable"}
    root = supplied_root.resolve()
    if not root.is_dir():
        return {"status": "skipped", "reason": "sandbox-root-unavailable"}
    destination = Path(output_dir).resolve()
    if not destination.is_dir():
        return {"status": "skipped", "reason": "screenshot-output-unavailable"}
    before_path = destination / "ui-before.png"
    after_path = destination / "ui-after.png"
    profile = destination / ".screenshot-browser-profile"
    html_paths = (
        destination / ".screenshot-before.html",
        destination / ".screenshot-after.html",
    )
    for path in (before_path, after_path, profile, *html_paths):
        if path.is_symlink() or os.path.commonpath(
            (str(destination), str(path.resolve()))
        ) != str(destination):
            return {"status": "skipped", "reason": "unsafe-screenshot-output"}
    if profile.exists():
        return {"status": "skipped", "reason": "screenshot-profile-exists"}
    snapshots_to_render = (
        ("before", snapshots["before"], before_path),
        ("after", snapshots["after"], after_path),
    )
    try:
        profile.mkdir(mode=0o700)
        for label, relative, png_path in snapshots_to_render:
            try:
                html_path_in_sandbox = _sandbox_file(
                    root,
                    relative,
                    "index.html",
                )
                css_path_in_sandbox = root / relative / "theme.css"
                if css_path_in_sandbox.is_symlink():
                    raise ValueError("sandbox-symlink")
                html_source = html_path_in_sandbox.read_text(
                    encoding="utf-8"
                )
                if css_path_in_sandbox.is_file() and (
                    css_path_in_sandbox.stat().st_size > _MAX_SOURCE_BYTES
                ):
                    raise ValueError("sandbox-file-too-large")
                css_source = (
                    css_path_in_sandbox.read_text(encoding="utf-8")
                    if css_path_in_sandbox.is_file()
                    else ""
                )
                doc = _document(html_source, css_source)
            except (OSError, UnicodeError, ValueError):
                for _, _, partial_path in snapshots_to_render:
                    partial_path.unlink(missing_ok=True)
                return {
                    "status": "skipped",
                    "reason": "unsafe-or-unavailable-sandbox-snapshot",
                }
            html_path = destination / (".screenshot-%s.html" % label)
            html_path.write_text(doc, encoding="utf-8")
            try:
                completed = subprocess.run(
                    [
                        browser,
                        "--headless",
                        "--disable-gpu",
                        "--disable-background-networking",
                        "--disable-extensions",
                        "--disable-sync",
                        "--no-first-run",
                        "--disable-javascript",
                        "--blink-settings=scriptEnabled=false",
                        "--window-size=1280,800",
                        "--hide-scrollbars",
                        "--user-data-dir=%s" % profile,
                        "--screenshot=%s" % png_path,
                        html_path.resolve().as_uri(),
                    ],
                    capture_output=True,
                    timeout=25,
                    check=False,
                )
            finally:
                html_path.unlink(missing_ok=True)
            if (
                completed.returncode != 0
                or not png_path.is_file()
                or png_path.stat().st_size > _MAX_SCREENSHOT_BYTES
                or not png_path.read_bytes().startswith(_PNG_SIGNATURE)
            ):
                for _, _, partial_path in snapshots_to_render:
                    partial_path.unlink(missing_ok=True)
                return {"status": "skipped", "reason": "headless-browser-failed"}
    except (OSError, subprocess.SubprocessError, ValueError, UnicodeError):
        for _, _, partial_path in snapshots_to_render:
            partial_path.unlink(missing_ok=True)
        return {"status": "skipped", "reason": "headless-browser-failed"}
    finally:
        shutil.rmtree(profile, ignore_errors=True)

    return {
        "status": "captured",
        "files": ["ui-before.png", "ui-after.png"],
        "linked_to_pull_request": False,
        "rendering": "static-html-javascript-disabled",
    }
