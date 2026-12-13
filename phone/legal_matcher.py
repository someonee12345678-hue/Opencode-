"""Shared legal routing rules for the phone runner and OpenCode workflow."""

import json
import os
import re
import subprocess
from pathlib import Path


WAITING_LABEL = "waiting-lane"
HOLD_LABEL = "hold-legal"
# Muse has the job (Muse feeder, apccs #430): the phone runner skips it so two lanes never do the same job.
MUSE_LANE_LABEL = "muse-lane"
WAITING_MESSAGE = "Waiting: legal work doesn't go to DeepSeek; will retry on NVIDIA/Groq"
WAITING_SECONDS = 6 * 60 * 60

# Match the bridge's legal vocabulary, plus citator and PIPEDA.
_TERMS = """
legal illegal law laws courtroom courthouse court courts lawsuit lawsuits
attorney attorneys lawyer lawyers paralegal paralegals judge judges judicial
jurisprudence statute statutes statutory plaintiff plaintiffs defendant defendants
subpoena subpoenas affidavit affidavits indictment indictments legislation
ordinance ordinances jurisdiction contract contracts tort torts arbitration
legaltech legalese uclrcde canlii tribunal tribunals citator pipeda
""".split()
_LEGAL_TEXT = re.compile(
    r"\b(?:" + "|".join(_TERMS) + r"|case[\W_]*law|litigat\w*|prosecut\w*"
    r"|civil[\W_]+rights|criminal[\W_]+charges|self[\W_]*represented)\b",
    re.IGNORECASE,
)
_LEGAL_PATH = re.compile(
    r"(?:^|/)(?:uclrcde|legal|caselaw|research/prototypes/certification)(?=$|[/_.-])",
    re.IGNORECASE,
)


def is_legal(title="", body="", paths=(), *, labels=(), comments=()):
    return (
        bool({HOLD_LABEL, WAITING_LABEL}.intersection(
            label["name"].lower() for label in labels
        ))
        or any(_LEGAL_TEXT.search(value or "") for value in (title, body, *comments))
        or any(_LEGAL_PATH.search(path) for path in paths)
    )


def workflow_check():
    """Use GitHub metadata from the base checkout before any model runs."""
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    repo = os.environ["GITHUB_REPOSITORY"]

    def api(endpoint, *, paginate=False):
        command = ["gh", "api", f"repos/{repo}/{endpoint}"]
        if paginate:
            command.extend(["--paginate", "--slurp"])
        result = json.loads(subprocess.check_output(command))
        return [item for page in result for item in page] if paginate else result

    number = event["issue"]["number"]
    item = api(f"issues/{number}")
    paths = []
    if item.get("pull_request"):
        pull = api(f"pulls/{number}")
        files = api(f"pulls/{number}/files?per_page=100", paginate=True)
        # GitHub caps the files endpoint. An incomplete list must block Zen.
        if len(files) != pull["changed_files"]:
            return True
        paths = [
            entry[key] for entry in files
            for key in ("filename", "previous_filename") if entry.get(key)
        ]
        source = re.match(r"opencode/issue(\d+)-", pull["head"]["ref"])
        if source and int(source[1]) != number:
            origin = api(f"issues/{source[1]}")
            if is_legal(origin["title"], origin["body"], labels=origin["labels"]):
                return True

    comments = api(f"issues/{number}/comments?per_page=100", paginate=True)
    original = event["issue"]
    return is_legal(
        item["title"], item["body"], paths, labels=item["labels"],
        comments=[original["title"], original["body"], event["comment"]["body"],
                  *(comment["body"] for comment in comments)],
    )


if __name__ == "__main__":
    legal = workflow_check()
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"legal={str(legal).lower()}\n")
