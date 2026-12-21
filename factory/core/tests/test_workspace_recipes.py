from pathlib import Path
from types import SimpleNamespace

import pytest

from factory.recipes import RecipeStore, RecipeTestFailed
from factory.workspace import WorkspaceError, WorkspaceManager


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
        output = "true\n" if "rev-parse" in args else ""
        return SimpleNamespace(returncode=0, stdout=output, stderr="")


def test_workspace_caches_clone_fetches_revisions_and_falls_back_to_git(tmp_path):
    runner = GitRunner()
    manager = WorkspaceManager(tmp_path / "cache", runner=runner)
    job = {}

    first = manager.prepare(
        "owner", "repo", "a" * 40, 17, job=job
    )
    second = manager.prepare(
        "owner", "repo", "b" * 40, 18, job_dir=tmp_path / "job-two"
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
        manager.prepare(owner, repo, sha, pull)

    assert runner.calls == []


def test_workspace_does_not_expose_subprocess_output(tmp_path):
    def failing_runner(args, **kwargs):
        return SimpleNamespace(
            returncode=1,
            stdout="private-output-marker",
            stderr="private-output-marker",
        )

    manager = WorkspaceManager(tmp_path / "cache", runner=failing_runner)
    with pytest.raises(WorkspaceError) as error:
        manager.prepare("owner", "repo", "a" * 40, 1)

    assert "private-output-marker" not in str(error.value)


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
    assert resolved.cache_key == repeated.cache_key
    assert store.resolve("test", team="quality").argv == ("pytest", "-q")
    assert store.resolve("test").argv == ("python", "-m", "pytest")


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
