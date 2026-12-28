"""Shared error codes, each carrying its automatic first fix.

A known problem is never re-diagnosed by an AI: the first occurrence runs
the set fix locally; only a double failure (same code, same context, twice
in a row) escalates to the owner.
"""

from .codes import CODES as ERROR_CODES, ErrorResolver

__all__ = ["ERROR_CODES", "ErrorResolver"]
