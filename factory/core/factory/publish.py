"""Publish gate: no bot may publish unless the rules pass."""

import os

from .adapters.scrub_gate import ScrubGate


class PublishRefused(Exception):
    pass


class Publisher:
    RULE = "no bot may publish unless the rules pass"

    def __init__(self, artifact_root, scrub_gate=None):
        self._root = os.path.realpath(artifact_root)
        os.makedirs(self._root, exist_ok=True)
        self._scrub_gate = scrub_gate if scrub_gate is not None else ScrubGate()

    def publish(self, job, result):
        if not isinstance(result, dict):
            raise PublishRefused("invalid result - " + self.RULE)
        if not isinstance(job, dict):
            raise PublishRefused("invalid job - " + self.RULE)

        job_id = str(job.get("id", ""))
        if result.get("status") != "packaged":
            raise PublishRefused(
                job_id + ": not packaged - " + self.RULE
            )
        if not result.get("proof", {}).get("ok"):
            raise PublishRefused(
                job_id + ": proof not green - " + self.RULE
            )
        if not result.get("rollback_plan"):
            raise PublishRefused(
                job_id + ": no rollback plan - " + self.RULE
            )

        if (
            not job_id
            or job_id in (".", "..")
            or os.path.basename(job_id) != job_id
        ):
            raise PublishRefused(
                job_id + ": unsafe job id - " + self.RULE
            )

        out = os.path.realpath(
            os.path.join(self._root, job_id)
        )
        if os.path.commonpath([self._root, out]) != self._root:
            raise PublishRefused(
                job_id + ": unsafe output path - " + self.RULE
            )

        written = []
        artifact = result.get("artifact", {})
        if not isinstance(artifact, dict):
            raise PublishRefused(
                job_id + ": invalid artifact - " + self.RULE
            )
        if not artifact:
            raise PublishRefused(
                job_id + ": empty artifact - " + self.RULE
            )

        validated = []
        for name, content in artifact.items():
            name = str(name)
            if (
                not name
                or name in (".", "..")
                or os.path.basename(name) != name
            ):
                raise PublishRefused(
                    job_id + ": unsafe artifact name - " + self.RULE
                )
            path = os.path.realpath(
                os.path.join(out, name)
            )
            if os.path.commonpath([out, path]) != out:
                raise PublishRefused(
                    job_id + ": unsafe artifact path - " + self.RULE
                )
            validated.append((path, content))

        scrub_hits = {}
        for name, content in artifact.items():
            hits = self._scrub_gate.check_text(str(content))
            if hits:
                scrub_hits[str(name)] = sorted(set(hits))
        if scrub_hits:
            raise PublishRefused(
                job_id + ": scrub refused - personal data found: %s" % scrub_hits
            )

        os.makedirs(out, exist_ok=True)
        for path, content in validated:
            with open(path, "w") as handle:
                handle.write(str(content))
            written.append(path)

        result["published"] = {
            "files": written,
            "rule": self.RULE,
        }
        return result
