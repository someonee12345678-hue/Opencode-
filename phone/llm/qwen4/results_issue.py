"""Find or create the shared public results thread."""
import json
import subprocess
import sys

TITLE = "Qwen4 step 1 results"


def post(gh, repo, body):
    args = ["--repo", repo]
    issues = json.loads(gh(["issue", "list", *args, "--state", "all", "--search",
                            f'"{TITLE}" in:title', "--json", "title,number"]).stdout)
    number = next((item["number"] for item in issues if item["title"] == TITLE), None)
    if number is None:
        url = gh(["issue", "create", *args, "--title", TITLE, "--body",
                  "Automatic Kaggle and phone benchmark results."]).stdout
        number = int(url.strip().split("/")[-1])
    gh(["issue", "comment", str(number), *args, "--body", body])


if __name__ == "__main__":
    import os

    def invoke(args):
        return subprocess.run(["gh", *args], text=True, capture_output=True, check=True)

    post(invoke, os.environ["GITHUB_REPOSITORY"], sys.stdin.read())
