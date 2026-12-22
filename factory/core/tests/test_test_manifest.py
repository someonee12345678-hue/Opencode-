import copy
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from factory.test_manifest import (
    ManifestError,
    collect_manifest,
    compare_manifests,
    serialize_manifest,
)


def make_tree(root, source, nodeids=None):
    root.mkdir()
    (root / "test_sample.py").write_text(source, encoding="utf-8")
    nodeids = nodeids or ["test_sample.py::test_value"]

    def runner(command, *, cwd):
        assert command == ("pytest", "--collect-only", "-q")
        assert cwd == root.resolve()
        return SimpleNamespace(
            returncode=0,
            stdout="\n".join(nodeids) + f"\n\n{len(nodeids)} tests collected in 0.01s\n",
        )

    return collect_manifest(runner=runner, workdir=root)


def test_real_pytest_collection_and_external_persistence(tmp_path):
    root = tmp_path / "worktree"
    root.mkdir()
    (root / "test_values.py").write_text(
        "import pytest\n"
        "@pytest.mark.parametrize('value', [1, 2])\n"
        "def test_value(value):\n    assert value > 0\n",
        encoding="utf-8",
    )

    def runner(command, *, cwd):
        env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True, check=False)

    manifest = collect_manifest(
        runner=runner, workdir=root,
        command=(sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"),
    )
    assert sorted(manifest["tests"]) == [
        "test_values.py::test_value[1]", "test_values.py::test_value[2]"
    ]
    job = {"manifest": serialize_manifest(manifest)}
    assert job["manifest"] == serialize_manifest(copy.deepcopy(manifest))
    assert compare_manifests(manifest, manifest) == []


def test_comparison_detects_regressions_and_allows_additions(tmp_path):
    base = make_tree(tmp_path / "base", "def test_value():\n    assert 1 == 1\n    assert 2 > 1\n")
    head = make_tree(tmp_path / "head", "def test_value():\n    assert 1 != 1\n")
    reasons = compare_manifests(base, head)
    assert any("fewer assertions" in reason for reason in reasons)
    assert any("changed assertion" in reason for reason in reasons)
    assert any("changed comparison" in reason for reason in reasons)
    added = make_tree(
        tmp_path / "added",
        "def test_value():\n    assert 1 == 1\n    assert 2 > 1\n    assert True\n",
    )
    assert compare_manifests(base, added) == []


def test_missing_and_new_markers(tmp_path):
    base = make_tree(
        tmp_path / "base",
        "import pytest\nclass TestSuite:\n    def test_value(self):\n        assert 1 == 1\n",
        ["test_sample.py::TestSuite::test_value"],
    )
    head = make_tree(
        tmp_path / "head",
        "import pytest\npytestmark = pytest.mark.xfail(reason='later')\n"
        "class TestSuite:\n    @pytest.mark.skip(reason='later')\n"
        "    def test_value(self):\n        assert 1 == 1\n",
        ["test_sample.py::TestSuite::test_value"],
    )
    assert any("newly skipped or xfailed" in reason for reason in compare_manifests(base, head))
    missing = make_tree(tmp_path / "missing", "def test_value():\n    assert True\n")
    assert any("missing test" in reason for reason in compare_manifests(base, missing))
    assert compare_manifests(head, head) == []


def test_changed_conditional_marker_is_refused(tmp_path):
    template = (
        "import pytest\n@pytest.mark.skipif({}, reason='later')\n"
        "def test_value():\n    assert True\n"
    )
    base = make_tree(tmp_path / "base", template.format("False"))
    head = make_tree(tmp_path / "head", template.format("True"))
    assert any("newly skipped or xfailed" in reason for reason in compare_manifests(base, head))


@pytest.mark.parametrize("output,code", [
    ("test_sample.py::test_value\n1 test collected in 0.01s\n", 1),
    ("test_sample.py::test_value\n", 0),
    ("test_sample.py::test_value\n2 tests collected in 0.01s\n", 0),
    ("test_sample.py::test_value\ntest_sample.py::test_value\n2 tests collected in 0.01s\n", 0),
    ("test_sample.py::test_value\nunexpected output\n1 test collected in 0.01s\n", 0),
    ("0 tests collected in 0.01s\n", 0),
])
def test_failed_or_ambiguous_collection_is_refused(tmp_path, output, code):
    (tmp_path / "test_sample.py").write_text("def test_value():\n    assert True\n")
    runner = lambda *args, **kwargs: SimpleNamespace(returncode=code, stdout=output)
    with pytest.raises(ManifestError):
        collect_manifest(runner=runner, workdir=tmp_path)


@pytest.mark.parametrize("source", [
    "def test_value():\n    pass\n",
    "def test_value():\n    pytest.skip('later')\n    assert True\n",
    "def test_value():\n    def helper():\n        assert True\n    assert True\n",
    "@decorate\ndef test_value():\n    assert True\n",
    "import pytest\n@pytest.mark.parametrize('x', make_values())\ndef test_value(x):\n    assert x\n",
    "import pytest\npytestmark = make_marker()\ndef test_value():\n    assert True\n",
    "import pytest\n@pytest.mark.skipif(FLAG)\ndef test_value():\n    assert True\n",
    "def pytest_collection_modifyitems(items):\n    pass\ndef test_value():\n    assert True\n",
    "def test_value():\n    assert True\ntest_value = other\n",
])
def test_dynamic_or_unprotected_sources_are_refused(tmp_path, source):
    with pytest.raises(ManifestError):
        make_tree(tmp_path / "tree", source)


def test_unsafe_node_ids_and_conftest_are_refused(tmp_path):
    root = tmp_path / "tree"
    with pytest.raises(ManifestError):
        make_tree(root, "def test_value():\n    assert True\n", ["../test_sample.py::test_value"])
    (root / "conftest.py").write_text("pass\n")
    runner = lambda *args, **kwargs: SimpleNamespace(
        returncode=0, stdout="test_sample.py::test_value\n1 test collected in 0.01s\n"
    )
    with pytest.raises(ManifestError):
        collect_manifest(runner=runner, workdir=root)


def test_malformed_manifests_and_inputs_refused(tmp_path):
    valid = make_tree(tmp_path / "tree", "def test_value():\n    assert True\n")
    bad = copy.deepcopy(valid)
    bad["tests"]["test_sample.py::test_value"]["markers"] = [{}]
    with pytest.raises(ManifestError):
        compare_manifests(valid, bad)
    with pytest.raises(ManifestError):
        collect_manifest(runner=None, workdir=tmp_path)
    with pytest.raises(ManifestError):
        collect_manifest(runner=lambda *args: None, workdir=tmp_path, command="pytest")
