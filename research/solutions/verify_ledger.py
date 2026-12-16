"""Check public repository metadata for the R7 input batches."""

import csv
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).parent
BATCHES = {f"R{i}" for i in range(1, 12) if i != 7}


def fetch(name):
    result = subprocess.run(
        ["gh", "api", f"repos/{name}"], capture_output=True, check=False
    )
    if result.returncode:
        return None
    data = json.loads(result.stdout)
    return (data.get("license") or {}).get("spdx_id"), data.get("pushed_at")


def verify(row, info):
    if not info:
        return "Repository lookup failed"
    license_id, pushed = info
    if not pushed or pushed[:10] < "2026-01-01":
        return "No qualifying 2026 push"
    if not license_id or license_id == "NOASSERTION":
        return "No confirmed SPDX identifier. Study the idea only"
    if license_id != row["license"]:
        return "Check licence against upstream " + license_id
    return ""


def run(lookup=fetch):
    cache = {}
    with (ROOT / "REPO_LEDGER_2026-12.csv").open(newline="") as source:
        reader = csv.DictReader(source)
        results = []
        for row in reader:
            if row["batch"] not in BATCHES:
                continue
            name = row["full_name"]
            if name not in cache:
                cache[name] = lookup(name)
            failure = verify(row, cache[name])
            row.pop("reason")  # Keep original prose only in the source ledger.
            results.append(dict(row, verified=not failure, verification_note=failure))
        if not any(cache.values()):
            raise RuntimeError("No repository metadata available")
        with (ROOT / "REPO_LEDGER_VERIFIED_2026-12.csv").open("w", newline="") as out:
            writer = csv.DictWriter(
                out, [field for field in reader.fieldnames if field != "reason"] + ["verified", "verification_note"], lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(results)


if __name__ == "__main__":
    run()
