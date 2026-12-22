from pathlib import Path
from types import SimpleNamespace

import pytest

from factory.recipes import RecipeStore, RecipeTestFailed, propose_setup
from factory.workspace import Workspace, WorkspaceError, WorkspaceManager


class GitRunner:
    def __init__(self):
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if args[0] == "docker":
            raise FileNotFoundError("docker")
        if "worktree" in args:
            index = args.index("worktree")
            Path(args[index + 3]).mkdir(parents=True)
        if "rev-parse" in args:
            output = "true\n" if "--is-bare-repository" in args else "b" * 40 + "\n"
        else:
            output = ""
        returncode = 1 if "diff" in args and "--quiet" in args else 0
        return SimpleNamespace(returncode=returncode, stdout=output, stderr="")


def test_workspace_caches_clone_fetches_revisions_and_falls_back_to_git(tmp_path):
    runner = GitRunner()
    manager = WorkspaceManager(tmp_path / "cache", runner=runner)
    job = {}

    first = manager.prepare(
        "owner", "repo", "a" * 40, 17, expected_head_sha="b" * 40, job=job
    )
    second = manager.prepare(
        "owner", "repo", "b" * 40, 18, expected_head_sha="b" * 40,
        job_dir=tmp_path / "job-two"
    )

    assert first.repository == second.repository
    assert first.base.is_dir() and first.head.is_dir()
    assert second.base.is_dir() and second.head.is_dir()
    assert sum("clone" in args for args, _ in runner.calls) == 1
    git_calls = [args for args, _ in runner.calls if args[0] == "git"]
    assert sum("fetch" in args for args in git_calls) == 4
    assert any("refs/pull/17/head" in str(args) for args in git_calls)
    assert any("refs/pull/18/head" in str(args) for args in git_calls)
    assert not any("push" in args for args in git_calls)
    assert job["sandbox"] == {
        "docker_available": False,
        "docker_reason": "docker executable unavailable",
        "network_isolation": False,
    }
    for args, kwargs in runner.calls:
        assert kwargs["stdout"] is not None
        assert kwargs["stderr"] is not None
        assert "GH_TOKEN" not in kwargs["env"]
        if args[0] == "git":
            assert "core.hooksPath=/dev/null" in args
            assert "core.filemode=false" in args
            if "clone" in args:
                assert "https://github.com/owner/repo.git" in args
                assert all(
                    "@" not in item
                    for item in args
                    if item.startswith("https://")
                )


@pytest.mark.parametrize(
    ("owner", "repo", "sha", "pull"),
    [
        ("../owner", "repo", "a" * 40, 1),
        ("owner", "../repo", "a" * 40, 1),
        ("owner", "repo", "not-a-sha", 1),
        ("owner", "repo", "a" * 40, 0),
    ],
)
def test_workspace_rejects_untrusted_repository_inputs(
    tmp_path, owner, repo, sha, pull
):
    runner = GitRunner()
    manager = WorkspaceManager(tmp_path / "cache", runner=runner)

    with pytest.raises(ValueError):
        manager.prepare(owner, repo, sha, pull, expected_head_sha="b" * 40)

    assert runner.calls == []


def test_shared_job_branch_checkpoint_uses_compact_public_context(tmp_path):
    runner = GitRunner()
    manager = WorkspaceManager(tmp_path / "cache", runner=runner)
    workspace = manager.prepare_job("owner", "repo", "job-17", "a" * 40)
    published = []
    result = manager.checkpoint_job(
        workspace,
        {"id": "job-17", "privacy": "public"},
        {"brief": "public example", "decisions": ["plan complete"],
         "files_touched": ["src/example.py"], "last_test_result": True,
         "next_step": "review"},
        publish=lambda repository, branch, head: published.append(
            (repository, branch, head)
        ) or True,
    )

    assert workspace.branch == "job/job-17"
    assert result["published"] is True
    assert published[0][1] == "job/job-17"
    assert (workspace.head / ".job" / "job-17.json").is_file()
    assert any("commit" in args for args, _ in runner.calls)
    assert not any("push" in args for args, _ in runner.calls)
    assert all("GH_TOKEN" not in kwargs["env"] for _, kwargs in runner.calls)


def test_shared_job_branch_refuses_private_context(tmp_path):
    manager = WorkspaceManager(tmp_path / "cache", runner=GitRunner())
    workspace = manager.prepare_job("owner", "repo", "private-17", "a" * 40)

    with pytest.raises(PermissionError):
        manager.checkpoint_job(
            workspace, {"id": "private-17", "privacy": "kid"},
            {"brief": "private"},
        )


def test_workspace_does_not_expose_subprocess_output(tmp_path):
    def failing_runner(args, **kwargs):
        return SimpleNamespace(
            returncode=1,
            stdout="private-output-marker",
            stderr="private-output-marker",
        )

    manager = WorkspaceManager(tmp_path / "cache", runner=failing_runner)
    with pytest.raises(WorkspaceError) as error:
        manager.prepare(
            "owner", "repo", "a" * 40, 1, expected_head_sha="b" * 40,
        )

    assert "private-output-marker" not in str(error.value)


def test_docker_executes_all_commands_and_bounds_manifest_output(tmp_path):
    calls = []

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        output = "test_sample.py::test_value\n" if kwargs.get("stdout") is not None else None
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    manager = WorkspaceManager(
        tmp_path / "cache", runner=runner, docker_image="python:test",
    )
    job_dir = tmp_path / "job"
    base = job_dir / "base"
    head = job_dir / "head"
    base.mkdir(parents=True)
    head.mkdir()
    workspace = Workspace(
        job_dir, base, head, tmp_path / "cache/repository.git", True, "",
    )

    result = manager.execute(
        workspace,
        "base",
        [("python", "-m", "pip", "--version"), ("pytest", "--collect-only", "-q")],
        capture_output=True,
    )

    assert result.returncode == 0
    assert result.stdout == "test_sample.py::test_value\n"
    docker_run = next(args for args, _ in calls if args[:2] == ["docker", "run"])
    shell_script = docker_run[docker_run.index("-c") + 1]
    assert "set -e;" in shell_script
    assert "pip --version && pytest --collect-only -q" in shell_script
    assert "exec " not in shell_script


def test_recipe_layers_override_in_order_and_have_stable_cache_key(tmp_path):
    store = RecipeStore(tmp_path / "recipes.sqlite")
    passed = lambda _argv: {"ok": True}

    assert store.save("test", ["python", "-m", "pytest"], sandbox_test=passed) == 1
    assert store.save(
        "test",
        ["pytest", "-q"],
        layer="team",
        team="quality",
        sandbox_test=passed,
    ) == 1
    assert store.save(
        "test",
        ["pytest", "tests/unit"],
        layer="repo",
        repo="owner/project",
        sandbox_test=passed,
    ) == 1

    resolved = store.resolve("test", team="quality", repo="owner/project")
    repeated = store.resolve("test", team="quality", repo="owner/project")
    assert resolved.argv == ("pytest", "tests/unit")
    assert resolved.version == 1
    assert resolved.layers == (("base", 1), ("team", 1), ("repo", 1))
    assert resolved.commands == (
        ("python", "-m", "pytest"),
        ("pytest", "-q"),
        ("pytest", "tests/unit"),
    )
    assert resolved.cache_key == repeated.cache_key
    assert store.resolve("test", team="quality").argv == ("pytest", "-q")
    assert store.resolve("test").argv == ("python", "-m", "pytest")


def test_setup_proposal_is_sandboxed_before_layered_save(tmp_path):
    root = tmp_path / "repository"
    root.mkdir()
    (root / "requirements.txt").write_text("pytest\n")
    (root / "tests").mkdir()
    store = RecipeStore(tmp_path / "recipes.sqlite")
    proposal = propose_setup(root)
    assert proposal == {
        "install": [["python", "-m", "pip", "install", "--user", "-r",
                     "requirements.txt"]],
        "test": [["python", "-m", "pytest", "-q"]],
    }

    calls = []
    saved = store.save_setup(
        proposal,
        layer="repo",
        repo="owner/project",
        sandbox_test=lambda commands: calls.append(commands) or True,
    )
    assert calls == [(
        ("python", "-m", "pip", "install", "--user", "-r", "requirements.txt"),
        ("python", "-m", "pytest", "-q"),
    )]
    assert saved["versions"] == {"install": 1, "test": 1}
    assert store.resolve_setup(repo="owner/project")["commands"] == calls[0]
    with pytest.raises(RecipeTestFailed):
        store.save_setup(
            proposal,
            layer="repo",
            repo="owner/project",
            sandbox_test=lambda _commands: False,
        )
    assert store.resolve("test", repo="owner/project").version == 1


def test_layered_setup_trial_flattens_existing_commands(tmp_path):
    store = RecipeStore(tmp_path / "recipes.sqlite")
    base = {
        "install": [["python", "-m", "pip", "install", "base-package"]],
        "test": [["python", "-m", "pytest", "base-tests"]],
    }
    repo = {
        "install": [["python", "-m", "pip", "install", "repo-package"]],
        "test": [["python", "-m", "pytest", "repo-tests"]],
    }
    store.save_setup(base, layer="base", sandbox_test=lambda _commands: True)
    calls = []

    store.save_setup(
        repo,
        layer="repo",
        team="quality",
        repo="owner/project",
        sandbox_test=lambda commands: calls.append(commands) or True,
    )

    assert calls == [(
        ("python", "-m", "pip", "install", "base-package"),
        ("python", "-m", "pip", "install", "repo-package"),
        ("python", "-m", "pytest", "base-tests"),
        ("python", "-m", "pytest", "repo-tests"),
    )]


def test_recipe_is_tested_before_any_database_write(tmp_path):
    store = RecipeStore(tmp_path / "recipes.sqlite")

    def nested_save(_argv):
        assert store.resolve("outer") is None
        store.save("nested", ["true"], sandbox_test=lambda _cmd: True)
        return True

    store.save("outer", ["make", "check"], sandbox_test=nested_save)
    assert store.resolve("nested") is not None
    assert store.resolve("outer") is not None

    with pytest.raises(RecipeTestFailed):
        store.save(
            "rejected",
            ["false"],
            sandbox_test=lambda _cmd: {"ok": False},
        )
    assert store.resolve("rejected") is None
