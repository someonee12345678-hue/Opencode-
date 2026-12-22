"""Fail-closed, static guard for collected pytest tests.

The caller supplies an isolated, trusted runner and persists the returned
manifest on the job. Collection executes project code: neither this module nor
AST inspection is a sandbox. Disable third-party plugins and external pytest
configuration/hooks in the runner. Dynamic collection and unsupported Python
test constructs are intentionally refused rather than treated as protected.
"""

import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


class ManifestError(ValueError):
    """Collection, source analysis, or manifest validation failed."""


_SUMMARY = re.compile(r"(\d+) tests? collected in .+")
_HASH = re.compile(r"[0-9a-f]{64}")
_MARKS = {"skip", "skipif", "xfail"}
_DEFAULT_COMMAND = ("pytest", "--collect-only", "-q")


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _node_hash(node):
    return _digest(ast.dump(node, annotate_fields=True, include_attributes=False))


def _mark_name(node):
    if isinstance(node, ast.Call):
        node = node.func
    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute)
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "pytest" and node.value.attr == "mark"):
        return node.attr
    return None


def _marks(node, *, parametrize=False):
    if isinstance(node, (ast.List, ast.Tuple)):
        return set().union(*(_marks(item, parametrize=parametrize)
                             for item in node.elts))
    name = _mark_name(node)
    if name == "parametrize" and parametrize and isinstance(node, ast.Call):
        try:
            for arg in node.args:
                ast.literal_eval(arg)
            for keyword in node.keywords:
                if keyword.arg is None:
                    raise ValueError()
                ast.literal_eval(keyword.value)
        except (ValueError, TypeError):
            raise ManifestError("dynamic parametrization is unsupported") from None
        return set()
    if name not in _MARKS:
        raise ManifestError("unsupported marker or decorator")
    if isinstance(node, ast.Call):
        try:
            for arg in node.args:
                ast.literal_eval(arg)
            for keyword in node.keywords:
                if keyword.arg is None:
                    raise ValueError()
                ast.literal_eval(keyword.value)
        except (ValueError, TypeError):
            raise ManifestError("dynamic marker condition is unsupported") from None
    return {("skip" if name in {"skip", "skipif"} else "xfail", _node_hash(node))}


def _body_marks(body):
    marks = set()
    seen = False
    for item in body:
        if isinstance(item, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = item.targets if isinstance(item, ast.Assign) else [item.target]
            names = [target.id for target in targets if isinstance(target, ast.Name)]
            if "pytest_plugins" in names:
                raise ManifestError("pytest plugins are unsupported")
            if "pytestmark" in names:
                if seen or not isinstance(item, (ast.Assign, ast.AnnAssign)) or len(targets) != 1:
                    raise ManifestError("dynamic pytestmark is unsupported")
                seen = True
                marks.update(_marks(item.value))
            elif any(name.startswith("test_") or name.startswith("Test") for name in names):
                raise ManifestError("dynamic test binding is unsupported")
            elif not all(isinstance(target, ast.Name) for target in targets):
                raise ManifestError("dynamic assignment is unsupported")
            else:
                try:
                    ast.literal_eval(item.value)
                except (ValueError, TypeError):
                    raise ManifestError("dynamic assignment is unsupported") from None
        elif isinstance(item, (ast.Import, ast.ImportFrom, ast.FunctionDef,
                               ast.AsyncFunctionDef, ast.ClassDef, ast.Pass)):
            if isinstance(item, (ast.Import, ast.ImportFrom)):
                names = [alias.asname or alias.name.split(".")[0] for alias in item.names]
                if any(name.startswith(("test_", "Test")) or name in {"pytestmark", "pytest_plugins"}
                       or name == "*" for name in names):
                    raise ManifestError("dynamic test or marker import is unsupported")
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("pytest_"):
                raise ManifestError("pytest hooks are unsupported")
        elif not (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)
                  and isinstance(item.value.value, str)):
            raise ManifestError("dynamic module or class body is unsupported")
    return marks


def _extract(root, nodeid):
    prefix, bracket, param = nodeid.partition("[")
    if bracket and (not param.endswith("]") or not param[:-1]):
        raise ManifestError("invalid parametrized node id")
    parts = prefix.split("::")
    if len(parts) not in (2, 3) or not all(p.isidentifier() for p in parts[1:]):
        raise ManifestError("unsupported pytest node id")
    relative = Path(parts[0])
    if (relative.is_absolute() or relative.suffix != ".py"
            or any(part in ("", ".", "..") for part in relative.parts)
            or relative.as_posix() != parts[0]):
        raise ManifestError("unsafe test path")
    source = root / relative
    resolved = source.resolve()
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise ManifestError("test source is outside the workdir or missing")
    directory = source.parent
    while directory.is_relative_to(root):
        if (directory / "conftest.py").exists():
            raise ManifestError("conftest.py requires dynamic collection support")
        if directory == root:
            break
        directory = directory.parent
    try:
        tree = ast.parse(resolved.read_bytes(), filename=parts[0])
    except (OSError, SyntaxError, ValueError) as exc:
        raise ManifestError("cannot parse test source") from exc
    marks = _body_marks(tree.body)
    body = tree.body
    if len(parts) == 3:
        classes = [item for item in body if isinstance(item, ast.ClassDef)
                   and item.name == parts[1]]
        if len(classes) != 1 or classes[0].bases or classes[0].keywords or classes[0].decorator_list:
            raise ManifestError("dynamic or inherited test class is unsupported")
        body = classes[0].body
        marks.update(_body_marks(body))
    funcs = [item for item in body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
             and item.name == parts[-1]]
    if len(funcs) != 1:
        raise ManifestError("collected test has no unique static function")
    func = funcs[0]
    for decorator in func.decorator_list:
        marks.update(_marks(decorator, parametrize=True))
    assertions = []
    comparisons = []
    for node in (child for statement in func.body for child in ast.walk(statement)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            raise ManifestError("nested definitions are unsupported")
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else "")
            if name in {"skip", "xfail", "importorskip", "add_marker"} or name.startswith("assert"):
                raise ManifestError("dynamic skip or assertion helper is unsupported")
        if isinstance(node, ast.Assert):
            assertions.append(_node_hash(node))
        if isinstance(node, ast.Compare):
            comparisons.append(_node_hash(node))
    if not assertions:
        raise ManifestError("tests without static assertions are unsupported")
    return {"assertions": len(assertions), "assertion_hashes": assertions,
            "comparison_hashes": comparisons,
            "markers": sorted({name for name, _ in marks}),
            "marker_hashes": sorted({digest for _, digest in marks})}


def collect_manifest(*, runner, workdir, command=_DEFAULT_COMMAND):
    """Collect and analyze one worktree; runner(command, cwd=Path) returns a completed process.

    The command must collect the entire intended suite, using exactly one
    --collect-only and -q. The caller must enforce isolation, plugin policy,
    timeout and equivalent collection scope for both worktrees.
    """
    if not callable(runner):
        raise ManifestError("runner must be callable")
    if not isinstance(workdir, (str, Path)):
        raise ManifestError("workdir must be a path")
    root = Path(workdir).resolve()
    if not root.is_dir():
        raise ManifestError("workdir must exist")
    if (not isinstance(command, (list, tuple)) or not command
            or any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in command)
            or command.count("--collect-only") != 1 or command.count("-q") != 1):
        raise ManifestError("command must contain --collect-only and -q")
    try:
        result = runner(tuple(command), cwd=root)
    except Exception as exc:
        raise ManifestError("collection runner failed") from exc
    if type(getattr(result, "returncode", None)) is not int or result.returncode != 0:
        raise ManifestError("pytest collection failed")
    output = getattr(result, "stdout", None)
    if not isinstance(output, str):
        raise ManifestError("runner must return text stdout")
    ids = []
    count = None
    for line in output.splitlines():
        if not line:
            continue
        match = _SUMMARY.fullmatch(line)
        if match and count is None:
            count = int(match.group(1))
        elif "::" in line and count is None:
            ids.append(line)
        else:
            raise ManifestError("unsupported pytest collection output")
    if not ids or count != len(ids) or len(set(ids)) != len(ids):
        raise ManifestError("incomplete or duplicate pytest collection")
    return {"version": 1, "tests": {nodeid: _extract(root, nodeid) for nodeid in sorted(ids)}}


def serialize_manifest(manifest):
    """Validate and canonically serialize a manifest for external persistence."""
    if not isinstance(manifest, dict) or set(manifest) != {"version", "tests"} or type(manifest["version"]) is not int or manifest["version"] != 1:
        raise ManifestError("invalid manifest")
    tests = manifest["tests"]
    if not isinstance(tests, dict) or not tests:
        raise ManifestError("manifest must contain tests")
    for nodeid, entry in tests.items():
        if not isinstance(nodeid, str) or not nodeid or not isinstance(entry, dict) or set(entry) != {"assertions", "assertion_hashes", "comparison_hashes", "markers", "marker_hashes"}:
            raise ManifestError("invalid test record")
        if type(entry["assertions"]) is not int or entry["assertions"] < 1:
            raise ManifestError("invalid assertion count")
        for key in ("assertion_hashes", "comparison_hashes", "marker_hashes"):
            if not isinstance(entry[key], list) or any(not isinstance(v, str) or not _HASH.fullmatch(v) for v in entry[key]):
                raise ManifestError("invalid hash list")
        if len(entry["assertion_hashes"]) != entry["assertions"]:
            raise ManifestError("assertion count does not match hashes")
        if (not isinstance(entry["markers"], list)
                or any(not isinstance(v, str) or v not in {"skip", "xfail"} for v in entry["markers"])
                or entry["markers"] != sorted(set(entry["markers"]))):
            raise ManifestError("invalid markers")
        if (entry["marker_hashes"] != sorted(set(entry["marker_hashes"]))
                or bool(entry["marker_hashes"]) != bool(entry["markers"])):
            raise ManifestError("invalid marker hashes")
    return json.dumps(manifest, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def compare_manifests(base, head):
    """Return deterministic refusal reasons; an empty list means no regression found."""
    serialize_manifest(base)
    serialize_manifest(head)
    reasons = []
    for nodeid, old in sorted(base["tests"].items()):
        new = head["tests"].get(nodeid)
        if new is None:
            reasons.append(f"{nodeid}: missing test")
            continue
        if (set(new["markers"]) - set(old["markers"])
                or set(new["marker_hashes"]) - set(old["marker_hashes"])):
            reasons.append(f"{nodeid}: newly skipped or xfailed")
        if new["assertions"] < old["assertions"]:
            reasons.append(f"{nodeid}: fewer assertions")
        if Counter(old["assertion_hashes"]) - Counter(new["assertion_hashes"]):
            reasons.append(f"{nodeid}: changed assertion")
        if Counter(old["comparison_hashes"]) - Counter(new["comparison_hashes"]):
            reasons.append(f"{nodeid}: changed comparison")
    return reasons
