"""How a sitting works (B25 job 7, spec step 4).

The rules, also written for humans in ``suite/SITTING.md``:

* The model gets the paper only. The paper is the seed items with every
  ``expected`` block — the answer key — removed. The key never leaves the
  suite, is never shown to a sitter, and is never written into a run file.
* The model's answers go in one file that carries the model's exact name,
  its version and the date of the sitting, both in the file name and in
  the record inside it::

      answers/<model name>__<model version>__<YYYY-MM-DD>.json

* A new version of the model is a new model: it sits again, in a new file.
  A price change or a re-run of the same version is not a new sitting.

This module makes the paper, names the answer file, and checks a finished
answer file against those rules. It makes no model call.
"""

import copy
import re
from datetime import date

ANSWER_FIELDS = ("model", "model_version", "sat_on")


def make_paper(items):
    """Return the paper for one step: the items with the answer key removed.

    Everything a sitter may see stays (id, made_up flag, the step's input,
    and for step 7 each question's own rule and statement). Every
    ``expected`` block is removed, at any depth.
    """
    def strip(value):
        if isinstance(value, dict):
            return {
                key: strip(item)
                for key, item in value.items()
                if key != "expected"
            }
        if isinstance(value, list):
            return [strip(item) for item in value]
        return value

    return strip(copy.deepcopy(list(items)))


def contains_answer_key(value):
    """Return True when a value carries an ``expected`` block anywhere."""
    if isinstance(value, dict):
        return "expected" in value or any(
            contains_answer_key(item) for item in value.values()
        )
    if isinstance(value, list):
        return any(contains_answer_key(item) for item in value)
    return False


def _file_part(text):
    """Make one file-name part from an exact name, keeping it readable."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text or "").strip())
    return cleaned.strip("-")


def answer_filename(model_name, model_version, sat_on):
    """Return the answer file's name for one sitting.

    The name carries the model's exact name (with characters a file name
    cannot hold replaced by ``-``), its version and the sitting date; the
    record inside the file carries all three exactly, unchecked by this
    cleaning.
    """
    day = sat_on.isoformat() if isinstance(sat_on, date) else str(sat_on)
    return "%s__%s__%s.json" % (
        _file_part(model_name),
        _file_part(model_version),
        day,
    )


def build_answer_record(model_name, model_version, sat_on, steps):
    """Return an answer record for one sitting, ready to write to its file."""
    day = sat_on.isoformat() if isinstance(sat_on, date) else str(sat_on)
    return {
        "model": model_name,
        "model_version": model_version,
        "sat_on": day,
        "steps": steps,
    }


def validate_sitting(record, filename):
    """Check one answer file against the sitting rules.

    Returns a list of problems; an empty list means the file is a valid
    sitting record. A record is refused when it does not name the model,
    its version and the date; when the file name does not carry the same
    three; or when an answer key has leaked into it.
    """
    problems = []
    if not isinstance(record, dict):
        return ["the answer file is not a record"]
    for field in ANSWER_FIELDS:
        if not str(record.get(field) or "").strip():
            problems.append("the record does not carry %s" % field)
    if problems:
        return problems
    expected_name = answer_filename(
        record["model"], record["model_version"], record["sat_on"]
    )
    if str(filename).rsplit("/", 1)[-1] != expected_name:
        problems.append(
            "the file name %s does not carry the model's exact name, "
            "version and date (expected %s)" % (filename, expected_name)
        )
    try:
        date.fromisoformat(str(record["sat_on"]))
    except ValueError:
        problems.append("sat_on is not a YYYY-MM-DD date: %s" % record["sat_on"])
    if contains_answer_key(record):
        problems.append("the answer file carries an answer key (expected block)")
    return problems
