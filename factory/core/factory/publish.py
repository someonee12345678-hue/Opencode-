"""Publish gate: no bot may publish unless the rules pass."""

import os

from .screenshot_proof import capture_screenshot_proof


class PublishRefused(Exception):
    pass


class Publisher:
    RULE = "no bot may publish unless the rules pass"

    def __init__(self, artifact_root, sandbox_root=None):
        self._root = os.path.realpath(artifact_root)
        self._sandbox_root = sandbox_root
        os.makedirs(self._root, exist_ok=True)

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

        os.makedirs(out, exist_ok=True)
        for path, content in validated:
            with open(path, "w") as handle:
                handle.write(str(content))
            written.append(path)

        changed_files = result.get(
            "changed_files",
            job.get("changed_files", []),
        )
        snapshots = result.pop("ui_screenshot_snapshots", None)
        screenshot = capture_screenshot_proof(
            changed_files,
            self._sandbox_root,
            snapshots,
            out,
        )
        if screenshot is not None:
            result["screenshot_proof"] = screenshot
            if screenshot.get("status") == "captured":
                written.extend(
                    os.path.join(out, name)
                    for name in screenshot["files"]
                )

        result["published"] = {
            "files": written,
            "rule": self.RULE,
        }
        return result
