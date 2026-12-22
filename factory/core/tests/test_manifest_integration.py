from pathlib import Path
from types import SimpleNamespace

from factory.recipes import RecipeStore
from factory.server import verify_pr_test_manifest
from factory.workspace import ExecutionResult


_NODE = "tests/test_sample.py::test_value"
_COLLECTION = _NODE + "\n\n1 test collected in 0.01s\n"


def _trees(tmp_path, *, head_source=None, requirements=False):
    job_dir = tmp_path / "job"
    base = job_dir / "base"
    head = job_dir / "head"
    for root in (base, head):
        (root / "tests").mkdir(parents=True)
        (root / "tests/test_sample.py").write_text(
            "def test_value():\n    assert 1 == 1\n"
        )
    if head_source is not None:
        (head / "tests/test_sample.py").write_text(head_source)
    if requirements:
        (base / "requirements.txt").write_text("pytest\n")
    return job_dir, base, head


class FakeWorkspaceManager:
    docker_image = "python:test"

    def __init__(self, base, head, *, available=True, output=_COLLECTION):
        self.workspace = SimpleNamespace(
            job_dir=base.parent,
            base=base,
            head=head,
            repository=Path("/cache/repo.git"),
            docker_available=available,
            docker_reason="" if available else "docker daemon unavailable",
        )
        self.output = output
        self.cleaned = False
        self.executions = []

    def prepare(self, owner, repo, base_sha, number, **kwargs):
        assert (owner, repo, base_sha, number) == (
            "owner", "project", "a" * 40, 4,
        )
        assert kwargs["expected_head_sha"] == "b" * 40
        return self.workspace

    def execute(self, workspace, tree, commands, **kwargs):
        self.executions.append((tree, tuple(commands)))
        output = self.output if commands[-1][-2:] == ("--collect-only", "-q") else ""
        return ExecutionResult(0, "", output)

    def cleanup(self, workspace):
        self.cleaned = True


def _verify(manager, recipes, job=None):
    return verify_pr_test_manifest(
        manager,
        recipes,
        "owner/project",
        job if job is not None else {},
        {"number": 4, "baseRefOid": "a" * 40, "headRefOid": "b" * 40},
    )


def test_github_pr_manifest_compares_base_assertions_and_cleans_worktree(tmp_path):
    _, base, head = _trees(
        tmp_path, head_source="def test_value():\n    assert 1 != 1\n",
    )
    manager = FakeWorkspaceManager(base, head)
    job = {}

    result = _verify(manager, RecipeStore(tmp_path / "recipes.sqlite"), job)

    assert result["ok"] is False
    assert result["reasons"] == [
        _NODE + ": changed assertion",
        _NODE + ": changed comparison",
    ]
    assert job["test_manifest"] == result
    assert manager.cleaned
    assert [tree for tree, _ in manager.executions] == ["base", "head"]


def test_github_pr_manifest_proposes_and_saves_setup_after_sandbox_pass(tmp_path):
    _, base, head = _trees(tmp_path, requirements=True)
    manager = FakeWorkspaceManager(base, head)
    recipes = RecipeStore(tmp_path / "recipes.sqlite")
    job = {}

    result = _verify(manager, recipes, job)

    assert result["ok"] is True
    assert job["setup_recipe"]["versions"] == {"install": 1, "test": 1}
    assert recipes.resolve_setup(repo="owner/project")["commands"] == (
        ("python", "-m", "pip", "install", "--user", "-r", "requirements.txt"),
        ("python", "-m", "pytest", "-q"),
    )
    assert manager.executions[0][0] == "base"
    assert manager.cleaned


def test_missing_docker_backend_is_recorded_and_manifest_fails_closed(tmp_path):
    _, base, head = _trees(tmp_path)
    manager = FakeWorkspaceManager(
        base, head, available=False,
    )
    job = {}

    result = _verify(manager, RecipeStore(tmp_path / "recipes.sqlite"), job)

    assert result == {
        "ok": False,
        "reason": "docker daemon unavailable",
    }
    assert job["test_manifest"] == result
    assert manager.cleaned
    assert manager.executions == []
