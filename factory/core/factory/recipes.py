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

        # A caller may run a lengthy sandbox check here; SQLite is not locked.
        try:
            outcome = sandbox_test(command)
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
            row = connection.execute(
                "SELECT version FROM recipes "
                "WHERE layer = ? AND scope = ? AND name = ?",
                (layer, scope, name),
            ).fetchone()
            version = 1 if row is None else row["version"] + 1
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
        winner = next(layer for layer, _ in reversed(scopes) if layer in rows)
        argv = tuple(json.loads(rows[winner]["argv_json"]))
        layer_versions = tuple(
            (layer, rows[layer]["version"])
            for layer, _ in scopes
            if layer in rows
        )
        identity = {
            "name": name,
            "argv": argv,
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
        )
