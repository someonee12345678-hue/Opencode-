#!/usr/bin/env python3
"""Check the provider-sweep dataset for the rules this repo promises.

Usage:
    python3 research/tools/check_providers.py [research/tools/providers_2026-12.json]

The dataset must obey these rules:

* every price (input, output and cached input) has a source URL, a short
  quote, and a date checked;
* every unknown price is ``null`` *and* carries a written reason;
* every model row records a context window;
* tiers climb in one order (cheap, mid, top, top-plus) and prices do not fall
  as the tier climbs.

The checker is offline and standard-library only. It prints one line per
problem to stderr and exits non-zero when any rule fails, so the same file can
be used as a gate in review.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_JSON = Path(__file__).resolve().parent / "providers_2026-12.json"

TIER_RANK = {"cheap": 0, "mid": 1, "top": 2, "top-plus": 3}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def _is_price(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_model(where, model, errors):
    if not isinstance(model, dict):
        errors.append("%s: model entry is not an object" % where)
        return None

    tier = model.get("tier")
    if tier not in TIER_RANK:
        errors.append("%s: unknown tier %r (want one of %s)"
                      % (where, tier, ", ".join(TIER_RANK)))
    if not isinstance(model.get("model"), str) or not model["model"].strip():
        errors.append("%s: model name is missing" % where)

    has_input = model.get("input") is not None
    has_output = model.get("output") is not None
    has_cached = model.get("cached_input") is not None
    for field in ("input", "output", "cached_input"):
        value = model.get(field)
        if value is not None and not _is_price(value):
            errors.append("%s: %s must be a number or null, got %r"
                          % (where, field, value))

    context = model.get("context")
    if not isinstance(context, str) or not context.strip():
        errors.append("%s: context is missing" % where)

    if "currency" in model and not (
            isinstance(model["currency"], str) and model["currency"].strip()):
        errors.append("%s: currency must be a non-empty string when present"
                      % where)

    if has_input or has_output or has_cached:
        if not URL_RE.match(str(model.get("price_source") or "")):
            errors.append("%s: price_source must be an http(s) URL, got %r"
                          % (where, model.get("price_source")))
        if not DATE_RE.match(str(model.get("date_checked") or "")):
            errors.append("%s: date_checked must be YYYY-MM-DD, got %r"
                          % (where, model.get("date_checked")))
        quote = model.get("price_quote")
        if not isinstance(quote, str) or not quote.strip():
            errors.append("%s: price_quote is missing" % where)

    if not has_input or not has_output or not has_cached:
        reason = model.get("unknown_reason")
        if not isinstance(reason, str) or not reason.strip():
            errors.append("%s: missing price needs a written unknown_reason"
                          % where)

    return tier if tier in TIER_RANK else None


def _check_provider(index, provider, errors):
    where = "provider[%d]" % index
    if not isinstance(provider, dict):
        errors.append("%s: provider entry is not an object" % where)
        return
    name = provider.get("provider")
    if not isinstance(name, str) or not name.strip():
        errors.append("%s: provider name is missing" % where)
    else:
        where = "%s" % name

    models = provider.get("models")
    if not isinstance(models, list) or not models:
        errors.append("%s: needs at least one model" % where)
        return

    last_rank = None
    last_input = None
    last_output = None
    for position, model in enumerate(models):
        model_where = "%s models[%d]" % (where, position)
        tier = _check_model(model_where, model, errors)
        if tier is None:
            continue
        rank = TIER_RANK[tier]

        if last_rank is not None and rank < last_rank:
            errors.append("%s: tier %r comes after a higher tier; list "
                          "cheapest first" % (model_where, tier))
            continue

        current_input = model.get("input")
        current_output = model.get("output")
        if _is_price(current_input) and _is_price(last_input):
            if current_input < last_input:
                errors.append("%s: input price %.4g is lower than the "
                              "previous model's %.4g; prices must increase in order"
                              % (model_where, current_input, last_input))
        if _is_price(current_output) and _is_price(last_output):
            if current_output < last_output:
                errors.append("%s: output price %.4g is lower than the "
                              "previous model's %.4g; prices must increase in order"
                              % (model_where, current_output, last_output))

        last_rank = rank
        if _is_price(current_input):
            last_input = current_input
        if _is_price(current_output):
            last_output = current_output


def validate(data):
    """Return a list of human-readable rule violations (empty when valid)."""
    errors = []
    if not isinstance(data, dict):
        return ["top level is not an object"]

    meta = data.get("meta")
    if not isinstance(meta, dict):
        errors.append("meta is missing")
    else:
        for field in ("title", "date_checked", "currency"):
            value = meta.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append("meta.%s is missing" % field)
        if meta.get("date_checked") and not DATE_RE.match(
                str(meta["date_checked"])):
            errors.append("meta.date_checked must be YYYY-MM-DD")

    providers = data.get("providers")
    if not isinstance(providers, list) or not providers:
        errors.append("providers must be a non-empty list")
    else:
        for index, provider in enumerate(providers):
            _check_provider(index, provider, errors)
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_file", nargs="?", default=str(DEFAULT_JSON),
                        help="provider sweep JSON to check")
    args = parser.parse_args(argv)

    path = Path(args.json_file)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.stderr.write("error: file not found: %s\n" % path)
        return 1
    except json.JSONDecodeError as exc:
        sys.stderr.write("error: %s is not valid JSON: %s\n" % (path, exc))
        return 1

    errors = validate(data)
    for error in errors:
        sys.stderr.write("error: %s\n" % error)
    if errors:
        sys.stderr.write("%d problem(s) found in %s\n" % (len(errors), path))
        return 1

    providers = data.get("providers") or []
    models = sum(len(p.get("models") or []) for p in providers
                 if isinstance(p, dict))
    sys.stdout.write("ok: %d providers, %d model rows in %s\n"
                     % (len(providers), models, path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
