"""Entry point for ``python -m panel.botlog``."""
from __future__ import annotations

import sys

from panel.botlog.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
