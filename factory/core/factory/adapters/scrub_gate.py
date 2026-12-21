"""Scrub gate: nothing personal reaches a public repo. Enforced in code."""
import os
import re


class ScrubRefused(Exception):
    pass


class ScrubGate:
    # Extensible per factory instance; loaded from config so each repo
    # declares what counts as personal.
    DEFAULT_PATTERNS = [
        r"(?i)\bmicah\b", r"(?i)\bkoivumaki\b",
        r"(?i)@gmail\.com", r"\b\d{3}[- ]?\d{3}-\d{4}\b",  # phone numbers
    ]

    def __init__(self, extra_patterns=(), allow_names=()):
        self._patterns = [re.compile(p) for p in
                          list(self.DEFAULT_PATTERNS) + list(extra_patterns)]
        self._allowed = {n.lower() for n in allow_names}

    def check_text(self, text: str) -> list:
        hits = []
        for pattern in self._patterns:
            for match in pattern.finditer(text):
                word = match.group(0).lower()
                if word not in self._allowed:
                    hits.append(match.group(0))
        return hits

    def check_files(self, paths) -> dict:
        """Returns {path: [hits]}. Empty dict = scrub-clean, may publish."""
        report = {}
        for path in paths:
            with open(path, errors="replace") as handle:
                hits = self.check_text(handle.read())
            if hits:
                report[path] = sorted(set(hits))
        return report

    def refuse_or_pass(self, paths) -> dict:
        report = self.check_files(paths)
        if report:
            raise ScrubRefused("personal data found: %s" % report)
        return {"scrub": "clean", "checked": len(paths)}


def scrub_gate_from_config(config):
    """Build the gate a factory instance runs with, from its config.

    The "scrub" section declares extra patterns and allowed names per
    deployment; without one, the default patterns still apply.
    """
    section = (config or {}).get("scrub", {})
    return ScrubGate(
        extra_patterns=section.get("extra_patterns", ()),
        allow_names=section.get("allow_names", ()),
    )
