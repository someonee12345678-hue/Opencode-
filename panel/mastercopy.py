"""Offline-first export and verified restore of the panel's master configuration."""

import argparse
import difflib
import hashlib
import io
import json
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


MASTER_FILES = (
    "AGENTS.md",
    "factory/core/AGENTS.md",
    "opencode.json",
    "factory.json",
    "factory/core/config.json",
    "panel/register.json",
    "panel/api/openapi.yaml",
)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _signature(files, changelog_hash):
    return _digest(_canonical({"files": files, "changelog_sha256": changelog_hash}))


def _previous_snapshot(master_dir):
    try:
        pointer_path = master_dir / "latest.json"
        if pointer_path.is_symlink():
            return None
        pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
        snapshot = master_dir / pointer["snapshot"]
        if snapshot.parent != master_dir or not snapshot.is_dir():
            return None
        verify(snapshot)
        return snapshot
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _differences(previous, current):
    chunks = []
    previous_files = {}
    if previous is not None:
        previous_files = json.loads((previous / "manifest.json").read_text(encoding="utf-8"))["files"]
    for name in sorted(set(previous_files) | set(current)):
        old_path = previous / "files" / name if previous is not None else None
        if name not in previous_files:
            chunks.append(f"Added: {name}\n")
            continue
        if name not in current:
            chunks.append(f"Removed: {name}\n")
            continue
        old = old_path.read_text(encoding="utf-8").splitlines(keepends=True)
        new = (current[name]).decode("utf-8").splitlines(keepends=True)
        if old != new:
            chunks.append(f"Changed: {name}\n")
            chunks.extend(difflib.unified_diff(old, new, fromfile=f"previous/{name}",
                                               tofile=f"current/{name}"))
    return "".join(chunks) or "No changes since previous copy.\n"


def _archive(snapshot):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(snapshot.rglob("*")):
            if path.is_file() and not path.is_symlink():
                archive.write(path, path.relative_to(snapshot).as_posix())
    return output.getvalue()


def _upload_drive(token, folder, archive_bytes):
    if (not isinstance(token, str) or not token
            or any(ord(character) < 33 or ord(character) > 126 for character in token)):
        return "upload_failed"
    boundary = "panel-mastercopy"
    metadata = _canonical({"name": "panel-mastercopy.zip", "parents": [folder]})
    body = (
        b"--" + boundary.encode() + b"\r\n"
        b"Content-Type: application/json; charset=UTF-8\r\n\r\n" + metadata + b"\r\n"
        b"--" + boundary.encode() + b"\r\n"
        b"Content-Type: application/zip\r\n\r\n" + archive_bytes + b"\r\n"
        b"--" + boundary.encode() + b"--"
    )
    request = urllib.request.Request(
        "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
        data=body,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return "uploaded" if 200 <= response.status < 300 else "upload_failed"
    except (OSError, urllib.error.URLError, TimeoutError):
        return "upload_failed"


def export_mastercopy(source_root, phone_dir, *, drive_token=None, drive_folder=None,
                      drive_upload=None):
    source_root = Path(source_root).resolve()
    phone_dir = Path(phone_dir).expanduser().resolve()
    phone_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(phone_dir, 0o700)
    master_dir = phone_dir / "mastercopy"
    master_dir.mkdir(mode=0o700, exist_ok=True)
    os.chmod(master_dir, 0o700)
    previous = _previous_snapshot(master_dir)
    contents = {}
    for name in MASTER_FILES:
        source = source_root / name
        if source.is_symlink() or not source.is_file():
            raise ValueError("master-copy source is missing or unsafe")
        contents[name] = source.read_bytes()

    file_hashes = {name: _digest(contents[name]) for name in sorted(contents)}
    changelog = _differences(previous, contents).encode("utf-8")
    changelog_hash = _digest(changelog)
    manifest = {
        "files": file_hashes,
        "changelog_sha256": changelog_hash,
        "signature": _signature(file_hashes, changelog_hash),
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    snapshot = master_dir / stamp
    snapshot.mkdir(mode=0o700)
    files_dir = snapshot / "files"
    files_dir.mkdir(mode=0o700)
    for name, content in contents.items():
        target = files_dir / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(content)
        os.chmod(target, 0o600)
    (snapshot / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    (snapshot / "CHANGELOG.txt").write_bytes(changelog)
    (snapshot / "manifest.json").chmod(0o600)
    (snapshot / "CHANGELOG.txt").chmod(0o600)

    pointer = master_dir / "latest.json"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=master_dir, prefix=".latest-", delete=False,
    ) as temporary:
        temporary.write(json.dumps({"snapshot": stamp}) + "\n")
        temporary_path = Path(temporary.name)
    os.chmod(temporary_path, 0o600)
    temporary_path.replace(pointer)

    if not drive_token:
        drive_status = "waiting for token"
    elif not drive_folder:
        drive_status = "waiting for folder"
    elif not isinstance(drive_folder, str) or any(
        ord(character) < 32 or ord(character) > 126 for character in drive_folder
    ):
        drive_status = "upload_failed"
    else:
        uploader = drive_upload or _upload_drive
        drive_status = uploader(drive_token, drive_folder, _archive(snapshot))
    return {"phone_copy": str(snapshot), "drive_status": drive_status}


def verify(snapshot):
    snapshot = Path(snapshot).resolve()
    manifest_path = snapshot / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("invalid master-copy manifest")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("invalid master-copy manifest") from exc
    if (not isinstance(manifest, dict)
            or set(manifest) != {"files", "changelog_sha256", "signature"}):
        raise ValueError("invalid master-copy manifest")
    hashes = manifest["files"]
    if (not isinstance(hashes, dict) or set(hashes) - set(MASTER_FILES)
            or manifest["signature"] != _signature(hashes, manifest["changelog_sha256"])):
        raise ValueError("master-copy signature mismatch")
    changelog = snapshot / "CHANGELOG.txt"
    if (changelog.is_symlink() or not changelog.is_file()
            or _digest(changelog.read_bytes()) != manifest["changelog_sha256"]):
        raise ValueError("master-copy changelog integrity check failed")
    files_root = snapshot / "files"
    if files_root.is_symlink() or not files_root.is_dir():
        raise ValueError("invalid master-copy files directory")
    for name, expected in hashes.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or name not in MASTER_FILES:
            raise ValueError("unsafe master-copy path")
        source = files_root
        for part in relative.parts:
            source = source / part
            if source.is_symlink():
                raise ValueError("unsafe master-copy path")
        if not source.is_file() or _digest(source.read_bytes()) != expected:
            raise ValueError("master-copy file integrity check failed")
    return manifest


def restore_mastercopy(snapshot, destination):
    snapshot = Path(snapshot).resolve()
    manifest = verify(snapshot)
    destination = Path(destination).expanduser().resolve()
    destination.mkdir(mode=0o700, parents=True, exist_ok=True)
    restored = []
    for name in sorted(manifest["files"]):
        target = destination / Path(*PurePosixPath(name).parts)
        parent = destination
        for part in PurePosixPath(name).parts[:-1]:
            parent = parent / part
            if parent.is_symlink():
                raise ValueError("unsafe restore destination")
            parent.mkdir(mode=0o700, exist_ok=True)
        if target.is_symlink():
            raise ValueError("unsafe restore destination")
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".restore-", delete=False) as output:
            output.write((snapshot / "files" / Path(*PurePosixPath(name).parts)).read_bytes())
            temporary = Path(output.name)
        os.chmod(temporary, 0o600)
        temporary.replace(target)
        restored.append(name)
    return restored


def main():
    parser = argparse.ArgumentParser(description="Create or restore the panel master copy")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("--source", default=str(Path(__file__).resolve().parents[1]))
    export.add_argument("--phone-dir", default=os.environ.get("PANEL_MASTERCOPY_PHONE_DIR"))
    restore = commands.add_parser("restore")
    restore.add_argument("snapshot")
    restore.add_argument("--destination", required=True)
    args = parser.parse_args()

    if args.command == "export":
        if not args.phone_dir:
            parser.error("set PANEL_MASTERCOPY_PHONE_DIR or pass --phone-dir")
        result = export_mastercopy(
            args.source, args.phone_dir,
            drive_token=os.environ.get("PANEL_MASTERCOPY_DRIVE_TOKEN"),
            drive_folder=os.environ.get("PANEL_MASTERCOPY_DRIVE_FOLDER"),
        )
        print("Phone copy: created")
        print(f"Drive: {result['drive_status']}")
    else:
        restored = restore_mastercopy(args.snapshot, args.destination)
        print(f"Restored {len(restored)} files.")


if __name__ == "__main__":
    main()
