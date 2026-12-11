"""Publish and consume the Qwen4 owner assets in the release models.lock."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.request

REPO = "https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF"
LOCK_URL = ("https://github.com/someonee12345678-hue/Opencode-/releases/"
            "download/phone-llm-b13016/models.lock")
ADAPTER = "Qwen4-35B-A3B-Uncensored-LoRA.gguf"
RECOMPUTE = f"recompute-20261205/{ADAPTER}"
FALLBACK = tuple(f"Qwen4-35B-A3B-Uncensored-AD-IQ2_XXS-{shard:05}-of-00002.gguf"
                 for shard in (1, 2))
PATHS = (ADAPTER, RECOMPUTE, *FALLBACK)


def selection(readme):
    # Require an explicit statement of replacement and an unambiguous scale.
    # A replacement claim without a scale needs review before publication.
    text = readme.casefold()
    if ("not a drop-in replacement" in text or "unchanged" in text
            or not re.search(r"\breplaces? (?:the )?(?:root|published|original)\b", text)):
        return ADAPTER, 1.8
    match = re.search(r"\b(?:recommended|use at|apply at) scale[: ]+([0-9]+\.[0-9]+)", text)
    if not match:
        raise ValueError("The replacement README needs a reviewed scale.")
    return RECOMPUTE, float(match[1])


def parse_lock(data):
    lock = json.loads(data)
    if (lock["version"] != 1 or not re.fullmatch(r"[0-9a-f]{40}", lock["revision"])
            or not isinstance(lock["recompute_readme"], str)
            or set(lock["files"]) != set(PATHS)):
        raise ValueError("Invalid owner models.lock metadata.")
    for pin in lock["files"].values():
        if (type(pin["size"]) is not int or pin["size"] <= 0
                or not re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])):
            raise ValueError("Invalid owner models.lock pin.")
    return lock


def publish(base_lock, output):
    api = REPO.replace("huggingface.co/", "huggingface.co/api/models/")
    with urllib.request.urlopen(f"{api}/revision/main?blobs=true", timeout=60) as response:
        listing = json.load(response)
    revision = listing["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid AtomicChat revision.")
    with urllib.request.urlopen(
        f"{REPO}/resolve/{revision}/recompute-20261205/README.md", timeout=60
    ) as response:
        readme = response.read(65537).decode()
    if len(readme) > 65536:
        raise ValueError("Recompute README exceeds the release metadata limit.")
    files = {entry["rfilename"]: entry for entry in listing["siblings"]}
    pins = {}
    for path in PATHS:
        entry = files[path]
        if entry["size"] != entry["lfs"]["size"]:
            raise ValueError(f"Inconsistent size metadata for {path}.")
        pins[path] = {"size": entry["size"], "sha256": entry["lfs"]["sha256"]}
    selection(readme)
    data = json.dumps({"version": 1, "revision": revision, "files": pins,
                       "recompute_readme": readme, "normal_manifest": base_lock.read_text()},
                      indent=2) + "\n"
    parse_lock(data)
    output.write_text(data, encoding="utf-8")


def verified(path, pin):
    if not path.is_file() or path.stat().st_size != pin["size"]:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest() == pin["sha256"]


def curl(url, output, network, resume=False):
    command = ["curl.exe" if os.name == "nt" else "curl", "-q", "-fL", "-s",
               "--retry", "3", "--connect-timeout", "30", *network,
               "--output", str(output)]
    result = subprocess.run([*command, *(["-C", "-"] if resume else []), url])
    if resume and result.returncode in (33, 36):
        output.unlink(missing_ok=True)
        result = subprocess.run([*command, url])
    if result.returncode:
        raise RuntimeError("Download stopped. Rerun to resume.")


def install(root, full_model, network):
    # A staging directory also makes an interrupted install resumable.
    directory = root / "models" / "owner"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    metadata = directory / "models.lock.part"
    curl(LOCK_URL, metadata, network)
    lock = parse_lock(metadata.read_text(encoding="utf-8"))
    adapter, scale = selection(lock["recompute_readme"])
    paths = FALLBACK if full_model else (adapter,)
    for name in paths:
        path = directory / lock["revision"] / name
        pin = lock["files"][name]
        if verified(path, pin):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".gguf.part")
        if part.exists() and part.stat().st_size >= pin["size"] and not verified(part, pin):
            part.unlink()
        remaining = pin["size"] - (part.stat().st_size if part.exists() else 0)
        if shutil.disk_usage(path.parent).free < remaining:
            raise RuntimeError("Insufficient storage for the owner download.")
        if remaining:
            curl(f"{REPO}/resolve/{lock['revision']}/{name}", part, network, resume=True)
        if not verified(part, pin):
            part.unlink(missing_ok=True)
            raise RuntimeError(f"Invalid size or SHA-256 for {name}.")
        part.replace(path)
    record = directory / ("fallback.lock" if full_model else "adapter.lock")
    metadata.replace(record)
    print(f"Installed {', '.join(paths)}" + ("" if full_model else f" at scale {scale}"))


def installed(root, full_model=False):
    directory = root / "models" / "owner"
    record = directory / ("fallback.lock" if full_model else "adapter.lock")
    lock = parse_lock(record.read_text(encoding="utf-8"))
    adapter, scale = selection(lock["recompute_readme"])
    files = FALLBACK if full_model else (adapter,)
    paths = [directory / lock["revision"] / name for name in files]
    for path, name in zip(paths, files):
        if not verified(path, lock["files"][name]):
            raise ValueError(f"Missing or invalid owner file {name}. Run the installer again.")
    return paths[0], ("merged fallback" if full_model else adapter), scale


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("publish", "install"))
    parser.add_argument("path", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--full-model", action="store_true")
    parser.add_argument("--wifi", action="store_true")
    args = parser.parse_args()
    if args.command == "publish":
        publish(args.path, args.output)
    else:
        install(args.path, args.full_model, ["--interface", "if!wlan0"] if args.wifi else [])


if __name__ == "__main__":
    main()
