"""Neon lane: every open issue labelled `for-neon` that the owner wrote is one critic round.

Called by .github/workflows/neon.yml with a folder that keeps the money book and the answers
(branch neon-book). Issues written by anybody else are ignored, because each round costs money.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "someonee12345678-hue/Opencode-")
HERE = Path(__file__).resolve().parent
LABEL = "for-neon"


def gh(*args):
    run = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(f"gh api {' '.join(args[:3])}: {run.stderr.strip()[:300]}")
    return json.loads(run.stdout) if run.stdout.strip() else None


def waiting(issues: list[dict], owner: str) -> list[dict]:
    return sorted((i for i in issues if "pull_request" not in i and i["user"]["login"] == owner),
                  key=lambda i: i["number"])


def main(book: Path) -> int:
    issues = waiting(gh(f"repos/{REPO}/issues?state=open&labels={LABEL}&per_page=100"), REPO.split("/")[0])
    print(f"{len(issues)} round(s) waiting")
    for i in issues:
        n = i["number"]
        body, out = book / "body.tmp", book / "rounds" / f"{n}_NEON.md"
        body.write_text(i.get("body") or "", encoding="utf-8")
        run = subprocess.run([sys.executable, "critic.py", "--config", "config.neon.toml", "--issue", str(n),
                              "--title", i["title"], "--body-file", str(body), "--out", str(out),
                              "--labels", ",".join(l["name"] for l in i["labels"])],
                             cwd=HERE, capture_output=True, text=True)
        body.unlink()
        print(f"#{n}: exit {run.returncode} {run.stdout[-600:]} {run.stderr[-600:]}")
        if run.returncode in (3, 4):   # a limit or the key: the round stays waiting
            return 0 if "limit reached" in run.stdout + (out.read_text() if out.exists() else "") else 1
        gh("-X", "DELETE", f"repos/{REPO}/issues/{n}/labels/{LABEL}")
        note = f"Neon is done with this round: rounds/{n}_NEON.md on branch neon-book." if out.exists() \
            else f"Neon couldn't take this round (code {run.returncode}). The run log has the reason."
        gh("-X", "POST", f"repos/{REPO}/issues/{n}/comments", "-f", f"body={note}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
