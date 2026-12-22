"""Layered, sandbox-verified command recipes."""

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Callable, Optional, Sequence


_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


class RecipeTestFailed(ValueError):
    """Raised when a recipe does not pass its sandbox test."""


@dataclass(frozen=True)
class ResolvedRecipe:
    name: str
    argv: tuple[str, ...]
    version: int
    cache_key: str
    layers: tuple[tuple[str, int], ...]
    commands: tuple[tuple[str, ...], ...]


class RecipeStore:
    """SQLite store with base, team, then repository override precedence."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS recipes (
                    layer TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    name TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    argv_json TEXT NOT NULL,
                    PRIMARY KEY (layer, scope, name)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS recipe_versions (
                    layer TEXT NOT NULL, scope TEXT NOT NULL, name TEXT NOT NULL,
                    version INTEGER NOT NULL, argv_json TEXT NOT NULL,
                    PRIMARY KEY (layer, scope, name, version)
                )
                """
            )

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _validate_name(name):
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
            raise ValueError("invalid recipe name")

    @staticmethod
    def _validate_argv(argv):
        if (
            not isinstance(argv, (list, tuple))
            or not argv
            or any(
                not isinstance(part, str)
                or not part
                or "\x00" in part
                for part in argv
            )
        ):
            raise ValueError("recipe command must be a non-empty argv list")
        return tuple(argv)

    @staticmethod
    def _validate_team(team):
        if not isinstance(team, str) or not _NAME_RE.fullmatch(team):
            raise ValueError("invalid team")
        return team

    @staticmethod
    def _validate_repo(repo):
        if not isinstance(repo, str) or repo.count("/") != 1:
            raise ValueError("repo must be a validated owner/repository")
        owner, name = repo.split("/", 1)
        if (
            not _OWNER_RE.fullmatch(owner)
            or not _REPO_RE.fullmatch(name)
            or name in {".", ".."}
        ):
            raise ValueError("repo must be a validated owner/repository")
        return f"{owner}/{name}"

    @classmethod
    def _scope(cls, layer, team, repo):
        if layer == "base":
            return ""
        if layer == "team":
            return cls._validate_team(team)
        if layer == "repo":
            return cls._validate_repo(repo)
        raise ValueError("layer must be base, team, or repo")

    def save(
        self,
        name,
        argv: Sequence[str],
        *,
        layer="base",
        team=None,
        repo=None,
        sandbox_test: Callable[[tuple[str, ...]], object],
    ) -> int:
        """Test the argv before opening a write transaction, then persist it."""
        self._validate_name(name)
        command = self._validate_argv(argv)
        scope = self._scope(layer, team, repo)

        scopes = [("base", "")]
        if team is not None:
            scopes.append(("team", self._validate_team(team)))
        if repo is not None:
            scopes.append(("repo", self._validate_repo(repo)))
        active = {}
        with self._connect() as connection:
            for candidate_layer, candidate_scope in scopes:
                row = connection.execute(
                    "SELECT version, argv_json FROM recipes "
                    "WHERE layer=? AND scope=? AND name=?",
                    (candidate_layer, candidate_scope, name),
                ).fetchone()
                if row is not None:
                    active[(candidate_layer, candidate_scope)] = row
        trial = []
        for candidate_layer, candidate_scope in scopes:
            if candidate_layer == layer and candidate_scope == scope:
                trial.append(command)
            elif (candidate_layer, candidate_scope) in active:
                trial.extend(self._decode_commands(
                    active[(candidate_layer, candidate_scope)]["argv_json"],
                ))
        try:
            outcome = sandbox_test(tuple(trial))
        except Exception:
            raise RecipeTestFailed("recipe sandbox test failed") from None
        passed = outcome if isinstance(outcome, bool) else (
            isinstance(outcome, dict) and outcome.get("ok") is True
        )
        if not passed:
            raise RecipeTestFailed("recipe failed its sandbox test")

        encoded = json.dumps(command, separators=(",", ":"), ensure_ascii=True)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = {}
            for candidate_layer, candidate_scope in scopes:
                row = connection.execute(
                    "SELECT version FROM recipes "
                    "WHERE layer=? AND scope=? AND name=?",
                    (candidate_layer, candidate_scope, name),
                ).fetchone()
                current[(candidate_layer, candidate_scope)] = (
                    row["version"] if row is not None else None
                )
            previous = {
                key: row["version"] for key, row in active.items()
            }
            if any(current.get(key) != previous.get(key) for key in current):
                raise RecipeTestFailed("active recipe changed during sandbox test")
            row = connection.execute(
                "SELECT version FROM recipes "
                "WHERE layer = ? AND scope = ? AND name = ?",
                (layer, scope, name),
            ).fetchone()
            version = 1 if row is None else row["version"] + 1
            connection.execute(
                "INSERT INTO recipe_versions VALUES (?, ?, ?, ?, ?)",
                (layer, scope, name, version, encoded),
            )
            connection.execute(
                """
                INSERT INTO recipes (layer, scope, name, version, argv_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(layer, scope, name) DO UPDATE SET
                    version = excluded.version,
                    argv_json = excluded.argv_json
                """,
                (layer, scope, name, version, encoded),
            )
        return version

    def save_setup(
        self, proposal, *, layer="repo", team=None, repo=None, sandbox_test,
    ):
        """Test the fully merged install/test recipe before versioned activation."""
        if not isinstance(proposal, dict) or set(proposal) != {"install", "test"}:
            raise ValueError("setup proposal requires install and test commands")
        proposed = {
            name: tuple(self._validate_argv(command) for command in commands)
            for name, commands in proposal.items()
            if isinstance(commands, (list, tuple))
        }
        if set(proposed) != {"install", "test"} or not proposed["test"]:
            raise ValueError("setup proposal requires a test command")
        scope = self._scope(layer, team, repo)
        scopes = [("base", "")]
        if team is not None:
            scopes.append(("team", self._validate_team(team)))
        if repo is not None:
            scopes.append(("repo", self._validate_repo(repo)))
        active = {}
        with self._connect() as connection:
            for name in ("install", "test"):
                for candidate_layer, candidate_scope in scopes:
                    row = connection.execute(
                        "SELECT version, argv_json FROM recipes "
                        "WHERE layer=? AND scope=? AND name=?",
                        (candidate_layer, candidate_scope, name),
                    ).fetchone()
                    if row is not None:
                        active[(name, candidate_layer, candidate_scope)] = row

        trial = []
        for name in ("install", "test"):
            for candidate_layer, candidate_scope in scopes:
                key = (name, candidate_layer, candidate_scope)
                if candidate_layer == layer and candidate_scope == scope:
                    trial.extend(proposed[name])
                elif key in active:
                    trial.extend(self._decode_commands(active[key]["argv_json"]))
        try:
            outcome = sandbox_test(tuple(trial))
        except Exception:
            raise RecipeTestFailed("setup sandbox test failed") from None
        passed = outcome if isinstance(outcome, bool) else (
            isinstance(outcome, dict) and outcome.get("ok") is True
        )
        if not passed:
            raise RecipeTestFailed("setup failed its sandbox test")

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for name in ("install", "test"):
                for candidate_layer, candidate_scope in scopes:
                    row = connection.execute(
                        "SELECT version FROM recipes "
                        "WHERE layer=? AND scope=? AND name=?",
                        (candidate_layer, candidate_scope, name),
                    ).fetchone()
                    current = row["version"] if row is not None else None
                    prior = active.get((name, candidate_layer, candidate_scope))
                    if current != (prior["version"] if prior else None):
                        raise RecipeTestFailed("active setup changed during sandbox test")
            versions = {}
            for name in ("install", "test"):
                row = connection.execute(
                    "SELECT version FROM recipes WHERE layer=? AND scope=? AND name=?",
                    (layer, scope, name),
                ).fetchone()
                version = 1 if row is None else row["version"] + 1
                encoded = json.dumps(
                    proposed[name], separators=(",", ":"), ensure_ascii=True,
                )
                connection.execute(
                    "INSERT INTO recipe_versions VALUES (?, ?, ?, ?, ?)",
                    (layer, scope, name, version, encoded),
                )
                connection.execute(
                    """
                    INSERT INTO recipes (layer, scope, name, version, argv_json)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(layer, scope, name) DO UPDATE SET
                        version=excluded.version, argv_json=excluded.argv_json
                    """,
                    (layer, scope, name, version, encoded),
                )
                versions[name] = version
        return {"versions": versions, "cache_key": self.resolve_setup(
            team=team, repo=repo,
        )["cache_key"]}

    def resolve(self, name, *, team=None, repo=None) -> Optional[ResolvedRecipe]:
        """Resolve base, team, and repo layers in that precedence order."""
        self._validate_name(name)
        scopes = [("base", "")]
        if team is not None:
            scopes.append(("team", self._validate_team(team)))
        if repo is not None:
            scopes.append(("repo", self._validate_repo(repo)))

        with self._connect() as connection:
            rows = {}
            for layer, scope in scopes:
                row = connection.execute(
                    "SELECT version, argv_json FROM recipes "
                    "WHERE layer = ? AND scope = ? AND name = ?",
                    (layer, scope, name),
                ).fetchone()
                if row is not None:
                    rows[layer] = row

        if not rows:
            return None
        commands = tuple(
            command
            for layer, _ in scopes if layer in rows
            for command in self._decode_commands(rows[layer]["argv_json"])
        )
        winner = next(layer for layer, _ in reversed(scopes) if layer in rows)
        argv = commands[-1]
        layer_versions = tuple(
            (layer, rows[layer]["version"])
            for layer, _ in scopes
            if layer in rows
        )
        identity = {
            "name": name,
            "argv": argv,
            "commands": commands,
            "layers": layer_versions,
        }
        cache_key = hashlib.sha256(
            json.dumps(
                identity,
                separators=(",", ":"),
                sort_keys=True,
                ensure_ascii=True,
            ).encode("utf-8")
        ).hexdigest()
        return ResolvedRecipe(
            name=name,
            argv=argv,
            version=rows[winner]["version"],
            cache_key=cache_key,
            layers=layer_versions,
            commands=commands,
        )

    @staticmethod
    def _decode_commands(encoded):
        values = json.loads(encoded)
        if not values:
            return ()
        if values and isinstance(values[0], list):
            return tuple(tuple(command) for command in values)
        return (tuple(values),)

    def resolve_setup(self, *, team=None, repo=None):
        install = self.resolve("install", team=team, repo=repo)
        test = self.resolve("test", team=team, repo=repo)
        if test is None:
            return None
        installs = install.commands if install is not None else ()
        tests = test.commands
        commands = tuple(installs) + tuple(tests)
        key = hashlib.sha256(
            json.dumps(
                [install.cache_key if install else None, test.cache_key],
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        return {"install": installs, "test": tests, "commands": commands,
                "cache_key": key}


def propose_setup(root):
    """Propose only recognizable, lockfile-backed setup/test commands."""
    root = Path(root)
    requirements = next(
        (path for path in (
            root / "requirements.txt",
            root / "factory" / "core" / "requirements.txt",
        ) if path.is_file()),
        None,
    )
    has_tests = any(
        (root / name).exists()
        for name in ("tests", "test", "factory/core/tests", "pytest.ini", "pyproject.toml")
    )
    if requirements is not None and has_tests:
        requirement_path = requirements.relative_to(root).as_posix()
        return {
            "install": [["python", "-m", "pip", "install", "--user", "-r",
                         requirement_path]],
            "test": [["python", "-m", "pytest", "-q"]],
        }
    if (root / "package.json").is_file() and (root / "package-lock.json").is_file():
        return {"install": [["npm", "ci"]], "test": [["npm", "test"]]}
    return None
