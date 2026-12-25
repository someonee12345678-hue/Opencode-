"""Upload the built dataset as a PRIVATE Kaggle dataset (issue #717, Part 3).

The dataset itself is never committed to this repository. This stages
train.jsonl, holdout.jsonl and counts.json (from dataset_builder.py) with
a dataset-metadata.json marked private, and runs `kaggle datasets create`
or `kaggle datasets version`. The API token comes from the environment
and is never printed. The adapter dataset (Part 3, step 6) uses the same
helper with a different slug and folder.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import auto
import probe_push

TITLE = "Qwen4 Coder Training"
SLUG_HINT = "qwen4-coder-training"


def metadata(slug, title=TITLE):
    return {"title": title, "id": slug, "licenses": [{"name": "other"}], "isPrivate": True}


def stage(folder, source, slug, title=TITLE):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("train.jsonl", "holdout.jsonl", "counts.json"):
        source_file = Path(source) / name
        if source_file.exists():
            shutil.copyfile(source_file, folder / name)
    (folder / "dataset-metadata.json").write_text(json.dumps(metadata(slug, title), indent=2) + "\n")
    return folder


def upload(source, slug, version=False, message="nightly build", invoke=subprocess.run):
    env = probe_push.cli_env()
    if not probe_push.has_credentials(env):
        return ("Kaggle FAIL — the API token is missing, create one at "
                f"{auto.SETTINGS} and save it as KAGGLE_API_TOKEN.")
    with tempfile.TemporaryDirectory() as directory:
        folder = stage(Path(directory), source, slug)
        if version:
            args = ["kaggle", "datasets", "version", "-p", str(folder), "-m", message, "--dir-mode", "zip"]
        else:
            args = ["kaggle", "datasets", "create", "-p", str(folder), "--dir-mode", "zip"]
        result = invoke(args, env=env, timeout=600, capture_output=True,
                        text=True, errors="replace")
        output = result.stdout + result.stderr
        if result.returncode:
            return auto.refusal(output)
    return f"Kaggle dataset {'versioned' if version else 'created'} as {slug} (private)."


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="dataset_builder.py output folder")
    parser.add_argument("slug", help="<user>/<slug> of the private dataset")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--message", default="nightly build")
    args = parser.parse_args(argv)
    message = upload(args.source, args.slug, args.version, args.message)
    print(message)
    return 0 if message.startswith("Kaggle dataset") else 1


if __name__ == "__main__":
    raise SystemExit(main())
