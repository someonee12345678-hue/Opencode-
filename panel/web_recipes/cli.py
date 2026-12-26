"""`bot send` / `bot receive` CLI (spec section 3, step 3).

Online: a `bot send` files a GitHub issue labelled `recipe-job` (same
wake pattern as `chatgpt-job`).  Offline: a job file lands in the phone's
jobs folder and is flushed when back online.  `bot receive` returns the
result plus its check status, or `waiting`.

The same three operations are exposed as MCP-style functions:
recipe_send, recipe_receive, recipe_list.
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

from panel.web_recipes.messages import RecordStore, WAITING
from panel.web_recipes.replay import Replay, SavedTransport

JOBS_LABEL = "recipe-job"


class RecipeHTTPAdapter:
    """The recipe_http lane: send a job, replay it, check it, store it."""

    def __init__(self, store, *, recipes_dir=None, online=True, transport=None,
                 issue_poster=None):
        self.store = store
        self.recipes_dir = Path(recipes_dir) if recipes_dir else None
        self.online = online
        self.transport = transport
        self.issue_poster = issue_poster  # callable(title, body) -> issue dict

    def find_recipe_dir(self, recipe):
        if self.recipes_dir is None:
            return None
        candidate = self.recipes_dir / recipe
        if candidate.is_dir():
            return candidate
        for path in sorted(self.recipes_dir.glob("*/%s" % recipe)):
            return path
        return None

    def send(self, recipe, inputs, *, lane="recipe_http"):
        job = self.store.create_job(recipe, inputs, lane=lane)
        if self.online and self.issue_poster is not None:
            issue = self.issue_poster(
                "recipe-job: %s" % recipe,
                json.dumps({"job_id": job["id"], "recipe": recipe,
                            "inputs": inputs}, sort_keys=True))
            job["issue"] = issue.get("number")
            self.store.save_job(job)
        else:
            self._queue_offline(job)
        return job

    def _queue_offline(self, job):
        folder = self.store.root / "outbox"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / ("%s.json" % job["id"])
        with open(path, "w") as handle:
            handle.write(json.dumps({"id": job["id"], "recipe": job["recipe"],
                                     "inputs": job["inputs"]}, sort_keys=True))

    def flush_offline(self, *, issue_poster=None):
        """Push offline job files to GitHub once back online."""
        poster = issue_poster or self.issue_poster
        if poster is None:
            return []
        sent = []
        folder = self.store.root / "outbox"
        for path in sorted(folder.glob("*.json")):
            payload = json.loads(path.read_text())
            issue = poster("recipe-job: %s" % payload["recipe"],
                           json.dumps(payload, sort_keys=True))
            job = self.store.get_job(payload["id"])
            if job is not None:
                job["issue"] = issue.get("number")
                self.store.save_job(job)
            path.unlink()
            sent.append(payload["id"])
        return sent

    def run_job(self, job):
        """Replay the job's recipe now and record result + check status."""
        recipe_dir = self.find_recipe_dir(job["recipe"])
        if recipe_dir is None:
            job["status"] = "failed"
            job["check"] = {"error": "recipe not found"}
            self.store.save_job(job)
            return job
        replay = Replay(recipe_dir, transport=self.transport or _http_transport)
        try:
            result = replay.run(job["inputs"])
        except Exception as exc:
            job["status"] = "failed"
            job["check"] = {"error": "replay_failed"}
            self.store.save_job(job)
            self.store.send_message(job["id"], "problem", "replay failed",
                                    "the recipe could not be replayed")
            return job
        job["result"] = result["outputs"]
        job["check"] = {"gate": result["gate"], "checks": result["checks"]}
        if result["gate"] == "open":
            job["status"] = "passed"
            self.store.send_message(job["id"], "result", "job finished",
                                    "gate open; result saved")
        else:
            job["status"] = "blocked"
            self.store.send_message(job["id"], "problem", "gate closed",
                                    str(result.get("failed_check")))
        self.store.save_job(job)
        return job

    def receive(self, job_id):
        job = self.store.get_job(job_id)
        if job is None:
            raise KeyError("no job %r" % job_id)
        if job["status"] in ("queued", "running"):
            return {"status": WAITING, "job_id": job_id}
        return {"status": job["status"], "job_id": job_id,
                "result": job["result"], "check": job["check"]}


def _http_transport(method, url, *, params, headers, body, operation_id=None,
                    step_id=None):
    from panel.web_recipes.replay import urllib_transport
    return urllib_transport(method, url, params=params, headers=headers,
                            body=body, operation_id=operation_id,
                            step_id=step_id)


# -- MCP-style tool surface (recipe_send / recipe_receive / recipe_list) ----

def recipe_send(store, recipe, inputs, **kwargs):
    return {"job_id": store.create_job(recipe, inputs)["id"]}


def recipe_receive(store, job_id):
    job = store.get_job(job_id)
    if job is None:
        raise KeyError("no job %r" % job_id)
    return {"status": job["status"], "result": job["result"],
            "check": job["check"]}


def recipe_list(store, recipes_dir):
    root = Path(recipes_dir)
    return sorted("%s/%s" % (p.parent.name, p.name)
                  for p in root.glob("*/*") if p.is_dir())


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bot", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    send = sub.add_parser("send", help="send a recipe job")
    send.add_argument("recipe")
    send.add_argument("inputs", nargs="*", help="key=value pairs")
    send.add_argument("--store", default=None)

    receive = sub.add_parser("receive", help="fetch a job result")
    receive.add_argument("job_id")
    receive.add_argument("--store", default=None)

    args = parser.parse_args(argv)
    root = args.store or (Path.home() / "factory" / "data" / "recipe-jobs")
    store = RecordStore(root)
    if args.command == "send":
        inputs = {}
        for pair in args.inputs:
            key, _, value = pair.partition("=")
            inputs[key] = value
        job = store.create_job(args.recipe, inputs)
        print(json.dumps({"job_id": job["id"]}))
        return 0
    print(json.dumps({"job": store.get_job(args.job_id)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
