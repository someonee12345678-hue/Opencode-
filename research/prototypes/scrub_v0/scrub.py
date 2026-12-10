"""Local, reversible scrubbing for a single matter."""

import json
import os
import re
import tempfile
from pathlib import Path
from string import ascii_uppercase

import presidio_adapter


_PAIRS = (
    "A.B. C.D. E.F. G.H. J.K. L.M. N.P. Q.R. S.T. U.V. W.X. Y.Z.".split()
    + [f"{letter}.{letter}." for letter in ascii_uppercase]
)
_LABELS = {
    "EMAIL": "EMAIL", "PHONE": "PHONE", "POSTAL_CODE": "POSTAL",
    "SIN": "SIN", "PHN": "PHN", "STREET_ADDRESS": "ADDRESS",
    "COURT_FILE": "FILE", "DATE_OF_BIRTH": "DOB", "LOCATION": "PLACE",
}
_PLACEHOLDER = re.compile(
    r"(?<!\w)(?:[A-Z]\.[A-Z]\.(?!\w)|\[(?:"
    + "|".join(_LABELS.values()) + r")-\d+\])"
)
_FICTIONAL_RULE = re.compile(r"\bRule 9-1 of the (Example) Family Rules\b")


def _word(value):
    return re.compile(r"(?<!\w)" + re.escape(value) + r"(?!\w)", re.IGNORECASE)


def _variants(names):
    surname = names[0].split()[-1]
    extra = [f"{title}. {surname}" for title in ("Mr", "Ms", "Mrs", "Mx", "Dr")]
    short_forms = [] if surname.casefold() in {"may", "will"} else [surname]
    return list(dict.fromkeys([*names, *short_forms, *extra]))


class Matter:
    """Keep the local mapping and allocate placeholders in intake order."""

    def __init__(self):
        self._entries = {}
        self._next_pair = 0

    def __repr__(self):
        return f"Matter({len(self._entries)} entries)"

    @classmethod
    def from_people(cls, people):
        matter = cls()
        for person in people:
            matter._add_person(person["role"], person["names"])
        return matter

    def _add_person(self, role, names, needs_confirm=False):
        words = names[0].split()
        initials = f"{words[0][0]}.{words[-1][0]}.".upper()
        while self._next_pair < len(_PAIRS):
            placeholder = _PAIRS[self._next_pair]
            self._next_pair += 1
            if placeholder != initials:
                self._entries[placeholder] = {
                    "role": role, "value": names[0], "variants": _variants(names),
                    "type": "PERSON", "needs_confirm": needs_confirm,
                }
                return placeholder
        raise ValueError("Matter has exhausted its person placeholders")

    def _add_value(self, kind, value, needs_confirm=False):
        key = _value_key(kind, value)
        count = 0
        for placeholder, entry in self._entries.items():
            if entry["type"] == kind:
                count += 1
                if _value_key(kind, entry["value"]) == key:
                    if value not in entry["variants"]:
                        entry["variants"].append(value)
                    return placeholder
        placeholder = f"[{_LABELS[kind]}-{count + 1}]"
        self._entries[placeholder] = {
            "value": value, "variants": [value], "type": kind,
            "needs_confirm": needs_confirm,
        }
        return placeholder

    def save(self, path):
        path = Path(path)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False,
            ) as output:
                temporary = Path(output.name)
                json.dump({"next_pair": self._next_pair, "entries": self._entries}, output)
            os.replace(temporary, path)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as source:
            data = json.load(source)
        matter = cls()
        matter._next_pair = data["next_pair"]
        matter._entries = data["entries"]
        return matter

    @staticmethod
    def forget(path):
        Path(path).unlink(missing_ok=True)


def _value_key(kind, value):
    if kind in {"PHONE", "SIN", "PHN"}:
        digits = re.sub(r"\D", "", value)
        return digits[-10:] if kind == "PHONE" else digits
    if kind == "POSTAL_CODE":
        return re.sub(r"\s+", "", value).casefold()
    return value.casefold()


def _after(label, distance, value):
    return rf"\b(?:{label})\b[^\r\n]{{0,{distance}}}?(?<!\w)(?P<value>{value})(?!\w)"


_MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_DATE = rf"(?:{_MONTH})\.?[ \t]+\d{{1,2}},?[ \t]+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}"
_STREET_TYPE = (
    r"Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Boulevard|Blvd|Crescent|Cres|"
    r"Way|Lane|Ln|Court|Ct|Place|Pl|Highway|Hwy"
)
_DETECTORS = [
    ("EMAIL", r"(?<![\w.+-])(?P<value>[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,})(?![\w-])"),
    ("PHN", _after(r"PHN|personal health number", 30, r"\d(?:[ \t]*\d){9}(?![ \t]+\d)")),
    ("PHONE", r"(?<![\w+])(?P<value>(?:\+1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4})(?!\w)"),
    ("POSTAL_CODE", r"\b(?P<value>[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][ \t]?\d[ABCEGHJ-NPRSTV-Z]\d)\b"),
    ("SIN", r"\b(?P<value>\d{3}[ -]\d{3}[ -]\d{3})\b"),
    ("SIN", _after(r"SIN|social insurance", 30, r"\d{9}")),
    ("STREET_ADDRESS", rf"(?<!\w)(?P<value>(?:\#\d+[ \t]*-[ \t]*|Unit[ \t]+\d+,[ \t]*)?\d+[ \t]+(?:[\w'’.-]+[ \t]+)+?(?:{_STREET_TYPE}))\b"),
    ("COURT_FILE", _after(r"(?:Court[ \t]+)?File[ \t]+(?:No|Number)|Registry[ \t]+No|Court[ \t]+File", 20, r"[A-Z]{1,3}-?\d{4,7}")),
    ("DATE_OF_BIRTH", _after(r"born|DOB|date of birth", 25, _DATE)),
]
_DETECTORS = [(kind, re.compile(pattern, re.IGNORECASE)) for kind, pattern in _DETECTORS]


def _citation_spans(text):
    return {match.span(1) for match in _FICTIONAL_RULE.finditer(text)}


def _overlaps(start, end, spans):
    return any(start < right and left < end for left, right in spans)


def scrub(text, matter, use_presidio=None):
    protected = [match.span() for match in _PLACEHOLDER.finditer(text)]
    citations = _citation_spans(text)
    candidates = []
    for placeholder, entry in matter._entries.items():
        if entry["type"] not in {"PERSON", "LOCATION"}:
            continue
        for variant in entry["variants"]:
            for match in _word(variant).finditer(text):
                if match.span() not in citations:
                    candidates.append((*match.span(), entry["type"], placeholder))
    for kind, pattern in _DETECTORS:
        candidates.extend((*match.span("value"), kind, None) for match in pattern.finditer(text))

    selected = []
    occupied = protected + list(citations)
    for start, end, kind, placeholder in sorted(candidates, key=lambda item: item[0] - item[1]):
        if not _overlaps(start, end, occupied):
            occupied.append((start, end))
            selected.append((start, end, kind, placeholder))

    if use_presidio is not False and presidio_adapter.available():
        detected = sorted(presidio_adapter.analyze(text), key=lambda item: item[0] - item[1])
        for start, end, kind in detected:
            if kind in {"PERSON", "LOCATION"} and not _overlaps(start, end, occupied):
                occupied.append((start, end))
                selected.append((start, end, kind, None))

    receipt = {}
    spans = []
    new_people = {}
    for start, end, kind, placeholder in sorted(selected):
        value = text[start:end]
        if placeholder is None:
            if kind == "PERSON":
                key = value.casefold()
                if key not in new_people:
                    new_people[key] = matter._add_person(
                        "unlisted person", [value], needs_confirm=True,
                    )
                placeholder = new_people[key]
            else:
                placeholder = matter._add_value(kind, value, needs_confirm=kind == "LOCATION")
        spans.append((start, end, placeholder))
        item = receipt.setdefault(placeholder, {
            "placeholder": placeholder, "type": kind, "count": 0,
            "needs_confirm": matter._entries[placeholder]["needs_confirm"],
        })
        item["count"] += 1

    # Keep confirmation requirements when already-scrubbed text is checked again.
    for match in _PLACEHOLDER.finditer(text):
        placeholder = match.group()
        if placeholder in matter._entries:
            entry = matter._entries[placeholder]
            item = receipt.setdefault(placeholder, {
                "placeholder": placeholder, "type": entry["type"], "count": 0,
                "needs_confirm": entry["needs_confirm"],
            })
            item["count"] += 1
    return {"text": _render(text, spans), "receipt": list(receipt.values()), "spans": spans}


def _render(text, spans, prefix="", suffix=""):
    parts = []
    previous = 0
    for start, end, placeholder in spans:
        parts.extend((text[previous:start], prefix + placeholder + suffix))
        previous = end
    parts.append(text[previous:])
    return "".join(parts)


def restore(text, matter):
    def primary(match):
        entry = matter._entries.get(match.group())
        return entry["value"] if entry else match.group()

    return _PLACEHOLDER.sub(primary, text)


def preview(text, result):
    return _render(text, result["spans"], "⟦", "⟧")


def leak_check(scrubbed_text, matter):
    protected = [match.span() for match in _PLACEHOLDER.finditer(scrubbed_text)]
    citations = _citation_spans(scrubbed_text)
    leaks = {}
    for entry in matter._entries.values():
        for value in entry["variants"]:
            if any(
                match.span() not in citations and not _overlaps(*match.span(), protected)
                for match in _word(value).finditer(scrubbed_text)
            ):
                leaks.setdefault(value.casefold(), value)
    return list(leaks.values())


def gate(text, matter, confirmed=False, confirmed_flags=False):
    result = scrub(text, matter)
    reasons = []
    if leak_check(result["text"], matter):
        reasons.append("Known values remain in the scrubbed text.")
    if not confirmed_flags and any(item["needs_confirm"] for item in result["receipt"]):
        reasons.append("Detected entities need review.")
    if not confirmed:
        reasons.append("Send has not been confirmed.")
    return {
        "ready": not reasons, "text": result["text"],
        "receipt": result["receipt"], "reasons": reasons,
    }
