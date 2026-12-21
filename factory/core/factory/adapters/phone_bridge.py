"""Phone bridge lane: the factory's way into the live Folder Agent.

The adapter talks to the bridge through the filesystem only. It does not
modify bridge.py, the Folder Agent app, or any live process.
"""

import json
import os
import random


LEGAL_HINT = "legal"


class PhoneBridgeLane:
    ROUTES = {
        "deepseek": "deepseek",
        "qwen": "qwen4",
        "qwen4": "qwen4",
        "qwen-4": "qwen4",
    }

    def __init__(
        self,
        inbox,
        outbox,
        running,
        min_delay=4.0,
        max_delay=11.0,
        deepseek_max_chars=4000,
        qwen_max_chars=36000,
    ):
        self._inbox = os.path.abspath(inbox)
        self._outbox = os.path.abspath(outbox)
        self._running = os.path.abspath(running)
        self._min = min_delay
        self._max = max_delay
        self._caps = {
            "deepseek": deepseek_max_chars,
            "qwen4": qwen_max_chars,
        }
        for directory in (
            self._inbox,
            self._outbox,
            self._running,
        ):
            os.makedirs(directory, exist_ok=True)

    def resolve(self, target):
        route = self.ROUTES.get(
            (target or "").strip().lower()
        )
        if route is None:
            raise ValueError(
                "unknown target %r - job refused, never guessed"
                % (target,)
            )
        return route

    def _safe_job_id(self, job_id):
        job_id = str(job_id)
        return (
            bool(job_id)
            and job_id not in (".", "..")
            and os.path.basename(job_id) == job_id
        )

    def submit(self, job):
        """Drop one job for one bot and return the lane ticket."""
        job_id = str(job.get("id", ""))
        if not self._safe_job_id(job_id):
            return {
                "id": job_id,
                "queued": False,
                "reason": "unsafe job id",
            }

        try:
            bot = self.resolve(job.get("target"))
        except ValueError as exc:
            return {
                "id": job_id,
                "queued": False,
                "reason": str(exc),
            }

        lock = os.path.join(
            self._running,
            bot + ".lock",
        )
        if os.path.exists(lock):
            return {
                "id": job_id,
                "queued": False,
                "reason": bot + " is busy - one job per bot",
            }

        text = job.get("text", "")
        if len(text) > self._caps[bot]:
            return {
                "id": job_id,
                "queued": False,
                "reason": "over %s char cap (%d)"
                % (bot, self._caps[bot]),
            }
        if bot == "deepseek" and LEGAL_HINT in text.lower():
            return {
                "id": job_id,
                "queued": False,
                "reason": "legal text never goes to DeepSeek",
            }

        payload = {
            "id": job_id,
            "target": bot,
            "text": text,
            "voice": "owner",
        }
        job_path = os.path.join(
            self._inbox,
            job_id + ".json",
        )
        tmp_path = job_path + ".tmp"
        with open(tmp_path, "w") as handle:
            json.dump(payload, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, job_path)

        tmp_lock = lock + ".tmp-" + str(os.getpid())
        with open(tmp_lock, "w") as handle:
            handle.write(str(os.getpid()))
        os.replace(tmp_lock, lock)

        pause = random.triangular(
            self._min,
            self._max,
            (self._min + self._max) / 2,
        )
        return {
            "id": job_id,
            "queued": True,
            "bot": bot,
            "human_pause_seconds": round(pause, 1),
            "note": (
                "message speaks as the owner, "
                "never as a bot"
            ),
        }

    def collect(self, job_id):
        """Read the bridge reply for a job, if it has landed."""
        job_id = str(job_id)
        if not self._safe_job_id(job_id):
            return None

        reply_path = os.path.join(
            self._outbox,
            job_id + ".reply",
        )
        if not os.path.exists(reply_path):
            return None

        with open(reply_path, "r", errors="replace") as handle:
            reply = handle.read()
        os.remove(reply_path)

        bot = None
        meta_path = os.path.join(
            self._outbox,
            job_id + ".meta",
        )
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r") as handle:
                    bot = json.load(handle).get("bot")
            except (OSError, json.JSONDecodeError):
                bot = None
            os.remove(meta_path)

        if bot:
            bot = self.ROUTES.get(
                str(bot).strip().lower(),
                str(bot).strip().lower(),
            )
            lock = os.path.join(
                self._running,
                bot + ".lock",
            )
            if os.path.exists(lock):
                os.remove(lock)

        return reply
