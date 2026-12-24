"""Credential-free Git workspaces for factory jobs."""

from dataclasses import dataclass
import os
import json
from pathlib import Path
import re
import selectors
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Callable, MutableMapping, Optional
import uuid

_REPOSITORY_ROOT = str(Path(__file__).resolve().parents[3])
if _REPOSITORY_ROOT not in sys.path:
    sys.path.insert(0, _REPOSITORY_ROOT)
from panel.jobs import JobStore, write_workspace_context


_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_SHA_RE = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")
_IMAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,254}$")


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
    branch: Optional[str] = None
    context: Optional[dict] = None


@dataclass(frozen=True)
class ExecutionResult:
    """Command outcome without stdout, stderr, or exception details."""

    returncode: Optional[int]
    reason: str = ""
    stdout: Optional[str] = None


class WorkspaceManager:
    """Maintain one bare clone per repository and detached worktrees per job."""

    def __init__(
        self,
        cache_dir,
        jobs_dir=None,
        runner: Optional[Callable] = None,
        docker_timeout: float = 3.0,
        docker_image: Optional[str] = None,
    ):
        if docker_image is not None and (
            not isinstance(docker_image, str)
            or not _IMAGE_RE.fullmatch(docker_image)
        ):
            raise ValueError("invalid Docker image")
        self.cache_dir = Path(cache_dir).resolve()
        self.jobs_dir = Path(jobs_dir or self.cache_dir / "jobs").resolve()
        self.repositories_dir = self.cache_dir / "repositories"
        self._runner = runner or subprocess.run
        self._docker_timeout = docker_timeout
        self.docker_image = docker_image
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
        path = "/usr/local/bin:/usr/bin:/bin"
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

    def _run_git(self, args, *, cwd=None, timeout=60, check=True):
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
        if check and result.returncode:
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
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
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

    def _docker_command(self, args, timeout, *, capture_output=False):
        argv = ["docker", *args]
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(self._home),
            "LANG": "C",
            "LC_ALL": "C",
        }
        if not capture_output or self._runner is not subprocess.run:
            result = self._runner(
                argv,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if capture_output else subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
                text=capture_output,
            )
            output = getattr(result, "stdout", None) if capture_output else None
            if isinstance(output, str) and len(output.encode("utf-8")) > 2_000_000:
                return subprocess.CompletedProcess(argv, 1, stdout=None)
            result.stdout = output
            return result

        process = subprocess.Popen(
            argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, close_fds=True,
        )
        output = bytearray()
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        oversized = False
        timed_out = False
        eof = False
        while process.poll() is None or not eof:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                break
            for key, _ in selector.select(min(0.05, remaining)):
                chunk = os.read(key.fd, 65_536)
                if not chunk:
                    eof = True
                    selector.unregister(key.fileobj)
                    continue
                if len(output) + len(chunk) > 2_000_000:
                    oversized = True
                    break
                output.extend(chunk)
            if oversized:
                break
        selector.close()
        process.stdout.close()
        if oversized or timed_out:
            if oversized or process.poll() is None:
                name = None
                if "--name" in args:
                    index = args.index("--name")
                    if index + 1 < len(args):
                        name = args[index + 1]
                if name:
                    try:
                        self._runner(
                            ["docker", "rm", "--force", name], env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=5, check=False,
                        )
                    except (OSError, subprocess.SubprocessError):
                        pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            return subprocess.CompletedProcess(argv, 1, stdout=None)
        returncode = process.wait()
        return subprocess.CompletedProcess(
            argv, returncode, stdout=output.decode("utf-8", errors="replace"),
        )

    def execute(
        self,
        workspace: Workspace,
        tree: str,
        argv,
        *,
        job: Optional[MutableMapping] = None,
        timeout: float = 60,
        capture_output=False,
    ) -> ExecutionResult:
        """Run argv in Docker on the selected read-only worktree, never on host.

        The configured image must contain /usr/bin/env. Output is discarded; this
        API reports only the exit status, not collection contents. Network
        isolation is outside this API's scope.
        """
        if tree not in ("base", "head"):
            raise ValueError("tree must be base or head")
        if not isinstance(argv, (list, tuple)) or not argv:
            raise ValueError("commands must be non-empty argv sequences")
        if isinstance(argv[0], str):
            commands = [argv]
        else:
            commands = argv
        if any(
            not isinstance(command, (list, tuple))
            or not command
            or any(not isinstance(arg, str) or "\x00" in arg for arg in command)
            or not command[0]
            for command in commands
        ):
            raise ValueError("commands must be non-empty argv sequences")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not 0 < timeout <= 3600
        ):
            raise ValueError("timeout must be between 0 and 3600 seconds")
        source = getattr(workspace, tree)
        if (
            source.is_symlink()
            or not source.is_dir()
            or source.resolve().parent != workspace.job_dir.resolve()
            or any(char in str(source) for char in (",", "\n", "\r"))
        ):
            raise ValueError("invalid worktree path")

        def finish(returncode, reason, stdout=None):
            if job is not None:
                job.setdefault("sandbox", {})["execution_reason"] = reason
            return ExecutionResult(returncode, reason, stdout)

        if self.docker_image is None:
            return finish(None, "docker image not configured")
        try:
            if self._docker_command(["info"], self._docker_timeout).returncode:
                return finish(None, "docker daemon unavailable")
            if self._docker_command(
                ["image", "inspect", self.docker_image], self._docker_timeout
            ).returncode:
                return finish(None, "docker image unavailable locally")
        except FileNotFoundError:
            return finish(None, "docker executable unavailable")
        except subprocess.TimeoutExpired:
            return finish(None, "docker probe timed out")
        except (OSError, subprocess.SubprocessError):
            return finish(None, "docker probe failed")

        name = "factory-" + uuid.uuid4().hex
        args = [
            "run", "--rm", "--name", name,
            "--pull", "never",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--pids-limit", "128",
            "--memory", "512m",
            "--user", "65534:65534",
            "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=64m",
            "--env", "HOME=/tmp/factory-home",
            "--mount", f"type=bind,src={source.resolve()},dst=/workspace,readonly",
            "--workdir", "/workspace",
            "--entrypoint", "/bin/sh",
            self.docker_image,
            "-c", (
                "set -e; mkdir -p /tmp/factory-home; "
                "export HOME=/tmp/factory-home; "
                + " && ".join(shlex.join(command) for command in commands)
            ),
        ]
        try:
            result = self._docker_command(args, timeout, capture_output=capture_output)
        except subprocess.TimeoutExpired:
            try:
                cleanup = self._docker_command(
                    ["rm", "--force", name], self._docker_timeout
                )
            except (OSError, subprocess.SubprocessError):
                return finish(None, "docker execution timed out; cleanup unconfirmed")
            if cleanup.returncode:
                return finish(None, "docker execution timed out; cleanup unconfirmed")
            return finish(None, "docker execution timed out")
        except (OSError, subprocess.SubprocessError):
            return finish(None, "docker execution failed")
        if result.returncode:
            return finish(result.returncode, "docker command failed")
        output = getattr(result, "stdout", None)
        if capture_output and not isinstance(output, str):
            return finish(None, "docker output unavailable")
        return finish(0, "", output)

    def prepare(
        self,
        owner,
        repo,
        base_sha,
        pull_number,
        *,
        expected_head_sha,
        job_dir=None,
        job: Optional[MutableMapping] = None,
    ) -> Workspace:
        owner, repo = self.validate_repository(owner, repo)
        self._validate_revision(base_sha, pull_number)
        if (
            not isinstance(expected_head_sha, str)
            or not _SHA_RE.fullmatch(expected_head_sha)
        ):
            raise ValueError("expected_head_sha must be a full Git object ID")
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
                actual_head = self._run_git(
                    ["rev-parse", "--verify", "HEAD^{commit}"], cwd=head
                ).stdout.strip()
                if actual_head.lower() != expected_head_sha.lower():
                    raise WorkspaceError("pull request head changed")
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

    def prepare_job(self, owner, repo, job_id, base_sha):
        """Create isolated worktrees on the shared ``job/<id>`` branch."""
        owner, repo = self.validate_repository(owner, repo)
        if not isinstance(job_id, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}", job_id
        ):
            raise ValueError("invalid job id")
        if not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha):
            raise ValueError("base_sha must be a full Git object ID")
        cached_repo = self._ensure_clone(owner, repo)
        work_dir = Path(tempfile.mkdtemp(prefix="job-", dir=self.jobs_dir)).resolve()
        base, head = work_dir / "base", work_dir / "head"
        branch = f"job/{job_id}"
        try:
            with self._lock_for(cached_repo):
                self._run_git(["fetch", "--no-tags", "--force", "origin", base_sha],
                              cwd=cached_repo)
                remote = self._run_git(
                    ["ls-remote", "--heads", "origin", f"refs/heads/{branch}"],
                    cwd=cached_repo,
                ).stdout.strip()
                if remote and not re.fullmatch(r"[0-9a-fA-F]{40,64}\s+refs/heads/job/[A-Za-z0-9_.-]{1,81}", remote):
                    raise WorkspaceError("shared job branch is invalid")
                if remote:
                    self._run_git(
                        ["fetch", "--no-tags", "--force", "origin",
                         f"refs/heads/{branch}:refs/heads/{branch}"],
                        cwd=cached_repo,
                    )
                    head_ref = f"refs/heads/{branch}"
                else:
                    head_ref = base_sha
                self._run_git(["worktree", "add", "--detach", str(base), base_sha],
                              cwd=cached_repo)
                self._run_git(["worktree", "add", "--detach", str(head), head_ref],
                              cwd=cached_repo)
        except Exception:
            for path in (base, head):
                try:
                    self._run_git(["worktree", "remove", "--force", str(path)],
                                  cwd=cached_repo)
                except WorkspaceError:
                    pass
            shutil.rmtree(work_dir, ignore_errors=True)
            raise
        docker_available, docker_reason = self.probe_docker()
        workspace = Workspace(
            job_dir=work_dir, base=base, head=head, repository=cached_repo,
            docker_available=docker_available, docker_reason=docker_reason,
            branch=branch,
        )
        context_path = head / ".job" / f"{job_id}.json"
        if context_path.is_file():
            workspace = Workspace(
                job_dir=workspace.job_dir, base=workspace.base, head=workspace.head,
                repository=workspace.repository, docker_available=workspace.docker_available,
                docker_reason=workspace.docker_reason, branch=workspace.branch,
                context=self.read_job_context(workspace, {"id": job_id, "privacy": "public"}),
            )
        return workspace

    @staticmethod
    def read_job_context(workspace, job):
        if not isinstance(job, dict) or job.get("privacy") != "public":
            raise PermissionError("only public jobs can share workspace context")
        job_id = job.get("id")
        if not isinstance(job_id, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}", job_id
        ):
            raise ValueError("invalid job id")
        directory = workspace.head / ".job"
        path = directory / f"{job_id}.json"
        if directory.is_symlink() or path.is_symlink() or not path.is_file():
            raise WorkspaceError("shared job context is unavailable")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(value, dict) or value.pop("id", None) != job_id:
                raise ValueError
            return JobStore._context(value)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            raise WorkspaceError("shared job context is invalid") from None

    def checkpoint_job(self, workspace, job, context, *, publish=None):
        """Commit and publish the compact public checkpoint before handoff."""
        branch = getattr(workspace, "branch", None)
        if not isinstance(branch, str) or not branch.startswith("job/"):
            raise ValueError("workspace is not a shared job branch")
        if not isinstance(job, dict) or job.get("privacy") != "public":
            raise PermissionError("only public jobs can share workspace context")
        if publish is None:
            raise WorkspaceError("shared job checkpoint publisher is required")
        context_path = write_workspace_context(workspace.head, job, context)
        relative = context_path.relative_to(workspace.head).as_posix()
        self._run_git(["add", "--", relative], cwd=workspace.head)
        staged = self._run_git(
            ["diff", "--cached", "--quiet"], cwd=workspace.head, check=False,
        )
        if staged.returncode:
            self._run_git(
                ["-c", "user.name=OpenCode", "-c",
                 "user.email=opencode@users.noreply.github.com",
                 "commit", "-m", f"Checkpoint job {job['id']}"],
                cwd=workspace.head,
            )
        head_sha = self._run_git(
            ["rev-parse", "--verify", "HEAD^{commit}"], cwd=workspace.head,
        ).stdout.strip()
        try:
            published = publish(workspace.repository, branch, head_sha) is True
        except Exception:
            raise WorkspaceError("shared job checkpoint publish failed") from None
        if not published:
            raise WorkspaceError("shared job checkpoint publish failed")
        return {"branch": branch, "head": head_sha, "published": published}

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
