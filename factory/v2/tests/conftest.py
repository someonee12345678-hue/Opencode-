"""Make the repo-root `factory.v2` and `factory.core.factory` both importable.

The core tests put `factory/core` on sys.path, where `factory` is a regular
package and shadows the repo-root `factory.v2` package. Extending `factory`'s
search path over both roots lets one pytest run collect both suites.
"""

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXTRA = str(ROOT / "factory")
CORE = str(ROOT / "factory" / "core" / "factory")


def _merge_factory_namespace():
    existing = sys.modules.get("factory")
    if existing is None:
        module = types.ModuleType("factory")
        module.__path__ = [EXTRA, CORE]
        module.__package__ = "factory"
        sys.modules["factory"] = module
        return
    paths = list(getattr(existing, "__path__", []) or [])
    for path in (EXTRA, CORE):
        if path not in paths:
            paths.append(path)
    existing.__path__ = paths


_merge_factory_namespace()

try:  # pipeline.py's helper is named test_*; pytest would collect it as a test.
    import factory.v2.pipeline as _v2_pipeline
    _v2_pipeline.test_before_publish.__test__ = False  # type: ignore[attr-defined]
except Exception:  # pragma: no cover - collection still works without it
    pass
