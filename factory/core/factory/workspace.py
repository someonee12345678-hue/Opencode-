"""Credential-free Git workspaces for factory jobs."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
from typing import Callable, MutableMapping, Optional


_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_SHA_RE = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")


class WorkspaceError(RuntimeError):
    """Raised when a safe Git workspace cannot be prepared."""


@dataclass(frozen=True)
class Workspace:
    job_dir: Path
    base: Path
    head: Path
    repository: Path
    docker_available: bool
    docker_reason: str


class WorkspaceManager:
    """Maintain one bare clone per repository and detached worktrees per job."""

    def __init__(
        self,
        cache_dir,
        jobs_dir=None,
        runner: Optional[Callable] = None,
        docker_timeout: float = 3.0,
    ):
        self.cache_dir = Path(cache_dir).resolve()
        self.jobs_dir = Path(jobs_dir or self.cache_dir / "jobs").resolve()
        self.repositories_dir = self.cache_dir / "repositories"
        self._runner = runner or subprocess.run
        self._docker_timeout = docker_timeout
        self._locks = {}
        self._locks_guard = threading.Lock()
        self._home = self.cache_dir / "empty-home"
        self.repositories_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._home.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_repository(owner: str, repo: str) -> tuple[str, str]:
        if (
            not isinstance(owner, str)
            or not _OWNER_RE.fullmatch(owner)
            or not isinstance(repo, str)
            or not _REPO_RE.fullmatch(repo)
            or repo in {".", ".."}
        ):
            raise ValueError("invalid GitHub owner/repository")
        return owner, repo

    @staticmethod
    def _validate_revision(base_sha, pull_number):
        if not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha):
            raise ValueError("base_sha must be a full Git object ID")
        if (
            isinstance(pull_number, bool)
            or not isinstance(pull_number, int)
            or pull_number < 1
        ):
            raise ValueError("pull_number must be a positive integer")

    def _repo_path(self, owner, repo):
        owner, repo = self.validate_repository(owner, repo)
        return self.repositories_dir / f"{owner}--{repo}.git"

    def _lock_for(self, path):
        with self._locks_guard:
            return self._locks.setdefault(str(path), threading.Lock())

    def _environment(self):
        # Deliberately do not inherit credential, proxy, Git, or Docker settings.
        path = os.environ.get("PATH", os.defpath)
        return {
            "PATH": path,
            "HOME": str(self._home),
            "LANG": "C",
            "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": os.devnull,
            "SSH_ASKPASS": os.devnull,
        }

    def _run_git(self, args, *, cwd=None, timeout=60):
        safe_args = [
            "git",
            "-c", "core.hooksPath=" + os.devnull,
            "-c", "core.attributesFile=" + os.devnull,
            "-c", "core.excludesFile=" + os.devnull,
            "-c", "core.filemode=false",
            "-c", "core.symlinks=false",
            "-c", "core.autocrlf=false",
            "-c", "core.fsmonitor=false",
            "-c", "core.untrackedCache=false",
            "-c", "credential.helper=",
            "-c", "protocol.file.allow=never",
            *args,
        ]
        try:
            result = self._runner(
                safe_args,
                cwd=str(cwd) if cwd is not None else None,
                env=self._environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
                text=True,
            )
        except (OSError, subprocess.SubprocessError):
            raise WorkspaceError("Git workspace command failed") from None
        if result.returncode:
            raise WorkspaceError("Git workspace command failed")
        return result

    def _ensure_clone(self, owner, repo):
        path = self._repo_path(owner, repo)
        with self._lock_for(path):
            if path.exists():
                result = self._run_git(
                    ["rev-parse", "--is-bare-repository"], cwd=path
                )
                if result.stdout.strip() != "true":
                    raise WorkspaceError("cached repository is invalid")
                return path

            staging = Path(tempfile.mkdtemp(
                prefix=f"{owner}--{repo}-",
                dir=self.repositories_dir,
            ))
            try:
                # This URL contains only validated public repository identifiers.
                url = f"https://github.com/{owner}/{repo}.git"
                self._run_git(
                    ["clone", "--bare", "--no-tags", "--", url, str(staging)],
                    timeout=180,
                )
                os.replace(staging, path)
            except Exception:
                shutil.rmtree(staging, ignore_errors=True)
                raise
        return path

    def probe_docker(self):
        """Return safe availability metadata without exposing daemon output."""
        try:
            result = self._runner(
                ["docker", "info", "--format", "{{.ServerVersion}}"],
                env=self._environment(),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self._docker_timeout,
                check=False,
                text=True,
            )
        except FileNotFoundError:
            return False, "docker executable unavailable"
        except subprocess.TimeoutExpired:
            return False, "docker daemon probe timed out"
        except (OSError, subprocess.SubprocessError):
            return False, "docker daemon probe failed"
        if result.returncode:
            return False, "docker daemon unavailable"
        return True, ""

    def prepare(
        self,
        owner,
        repo,
        base_sha,
        pull_number,
        *,
        job_dir=None,
        job: Optional[MutableMapping] = None,
    ) -> Workspace:
        owner, repo = self.validate_repository(owner, repo)
        self._validate_revision(base_sha, pull_number)
        cached_repo = self._ensure_clone(owner, repo)
        work_dir = (
            Path(job_dir).resolve()
            if job_dir is not None
            else Path(tempfile.mkdtemp(prefix="job-", dir=self.jobs_dir))
        )
        work_dir.mkdir(parents=True, exist_ok=True)
        base = work_dir / "base"
        head = work_dir / "head"
        pull_ref = f"refs/factory/pulls/{pull_number}/head"
        try:
            with self._lock_for(cached_repo):
                self._run_git(
                    ["fetch", "--no-tags", "--force", "origin", base_sha],
                    cwd=cached_repo,
                )
                self._run_git(
                    [
                        "fetch", "--no-tags", "--force", "origin",
                        f"refs/pull/{pull_number}/head:{pull_ref}",
                    ],
                    cwd=cached_repo,
                )
                self._run_git(
                    ["worktree", "add", "--detach", str(base), base_sha],
                    cwd=cached_repo,
                )
                self._run_git(
                    ["worktree", "add", "--detach", str(head), pull_ref],
                    cwd=cached_repo,
                )
        except Exception:
            for path in (base, head):
                try:
                    self._run_git(
                        ["worktree", "remove", "--force", str(path)],
                        cwd=cached_repo,
                    )
                except WorkspaceError:
                    pass
            shutil.rmtree(work_dir, ignore_errors=True)
            raise

        docker_available, docker_reason = self.probe_docker()
        if job is not None:
            job["sandbox"] = {
                "docker_available": docker_available,
                "docker_reason": docker_reason,
                "network_isolation": False,
            }
        return Workspace(
            job_dir=work_dir,
            base=base,
            head=head,
            repository=cached_repo,
            docker_available=docker_available,
            docker_reason=docker_reason,
        )

    def cleanup(self, workspace: Workspace):
        """Remove job worktrees and files; this class never pushes changes."""
        for path in (workspace.base, workspace.head):
            try:
                self._run_git(
                    ["worktree", "remove", "--force", str(path)],
                    cwd=workspace.repository,
                )
            except WorkspaceError:
                pass
        shutil.rmtree(workspace.job_dir, ignore_errors=True)
