#!/usr/bin/env python3
"""Standard-library tests for check_providers.py.

Run with:
    python3 -m unittest discover -s research/tools/tests -v

These tests never touch the network. They build made-up provider data in a
temporary file and check the rules the real provider-sweep file must obey.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import check_providers  # noqa: E402


def model(tier="cheap", model="Made-up Cheap", input=0.1, output=0.5,
          cached=0.05, context="128K", source="https://example.com/pricing",
          quote="Made-up $0.10 per million", date="2026-12-07",
          unknown_reason=""):
    return {
        "tier": tier,
        "model": model,
        "input": input,
        "output": output,
        "cached_input": cached,
        "context": context,
        "price_source": source,
        "price_quote": quote,
        "date_checked": date,
        "unknown_reason": unknown_reason,
    }


def provider(name="Made-up Provider", models=None, **extra):
    row = {
        "provider": name,
        "group": "frontier",
        "legal_score": None,
        "legal_score_reason": "no published score for the made-up model",
        "data_terms": "made up",
        "canada_residency": "not stated",
        "product_api": "yes",
        "survival_risk": "low",
        "notes": "",
        "models": models if models is not None else [model()],
    }
    row.update(extra)
    return row


def dataset(providers=None):
    return {
        "meta": {
            "title": "Made-up provider sweep",
            "date_checked": "2026-12-07",
            "currency": "USD",
            "notes": "made up",
        },
        "providers": providers if providers is not None else [provider()],
    }


class ValidationTests(unittest.TestCase):
    def test_valid_dataset_has_no_errors(self):
        self.assertEqual(check_providers.validate(dataset()), [])

    def test_null_price_with_reason_is_allowed(self):
        row = model(input=None, output=None, cached=None, source="", quote="",
                    date="", unknown_reason="no public per-token rate card")
        self.assertEqual(check_providers.validate(dataset([provider(models=[row])])), [])

    def test_null_price_without_reason_fails(self):
        row = model(input=None, output=None, cached=None, source="", quote="",
                    date="", unknown_reason="")
        errors = check_providers.validate(dataset([provider(models=[row])]))
        self.assertTrue(any("unknown_reason" in error for error in errors))

    def test_cached_price_without_source_fails(self):
        row = model(input=None, output=None, cached=0.01, source="", quote="",
                    date="", unknown_reason="input/output rates not published")
        errors = check_providers.validate(dataset([provider(models=[row])]))
        self.assertTrue(any("price_source" in error for error in errors))

    def test_null_cached_price_without_reason_fails(self):
        row = model(cached=None, unknown_reason="")
        errors = check_providers.validate(dataset([provider(models=[row])]))
        self.assertTrue(any("unknown_reason" in error for error in errors))

    def test_missing_context_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(context="")])]))
        self.assertTrue(any("context" in error.lower() for error in errors))

    def test_price_without_source_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(source="")])]))
        self.assertTrue(any("price_source" in error for error in errors))

    def test_price_with_non_url_source_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(source="example.com/pricing")])]))
        self.assertTrue(any("price_source" in error for error in errors))

    def test_price_without_date_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(date="")])]))
        self.assertTrue(any("date_checked" in error for error in errors))

    def test_price_with_bad_date_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(date="07/12/2026")])]))
        self.assertTrue(any("date_checked" in error for error in errors))

    def test_price_without_quote_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(quote="")])]))
        self.assertTrue(any("price_quote" in error for error in errors))

    def test_out_of_order_tiers_fail(self):
        models = [
            model(tier="mid", model="Mid", input=2.0, output=10.0),
            model(tier="cheap", model="Cheap", input=0.1, output=0.5),
        ]
        errors = check_providers.validate(dataset([provider(models=models)]))
        self.assertTrue(any("tier" in error.lower() for error in errors))

    def test_price_falling_across_tiers_fails(self):
        models = [
            model(tier="cheap", model="Cheap", input=1.0, output=5.0),
            model(tier="mid", model="Mid", input=0.5, output=2.0),
        ]
        errors = check_providers.validate(dataset([provider(models=models)]))
        self.assertTrue(any("increas" in error.lower()
                            or "order" in error.lower()
                            for error in errors))

    def test_unknown_tier_fails(self):
        errors = check_providers.validate(
            dataset([provider(models=[model(tier="bargain")])]))
        self.assertTrue(any("tier" in error.lower() for error in errors))

    def test_missing_meta_fails(self):
        data = dataset()
        del data["meta"]
        self.assertTrue(check_providers.validate(data))

    def test_missing_provider_name_fails(self):
        errors = check_providers.validate(
            dataset([provider(name="")]))
        self.assertTrue(any("provider" in error.lower() for error in errors))

    def test_empty_models_fails(self):
        errors = check_providers.validate(dataset([provider(models=[])]))
        self.assertTrue(any("model" in error.lower() for error in errors))


class MainTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, data):
        path = self.root / "providers.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_main_exits_zero_on_valid_file(self):
        path = self._write(dataset())
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_providers.main([str(path)])
        self.assertEqual(code, 0)

    def test_main_exits_nonzero_on_invalid_file(self):
        path = self._write(dataset([provider(models=[model(source="")])]))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_providers.main([str(path)])
        self.assertEqual(code, 1)
        self.assertIn("price_source", err.getvalue())

    def test_main_exits_nonzero_on_missing_file(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_providers.main([str(self.root / "absent.json")])
        self.assertEqual(code, 1)


class RealFileTests(unittest.TestCase):
    def test_shipped_sweep_file_is_valid(self):
        path = TOOLS / "providers_2026-12.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(check_providers.validate(data), [])


if __name__ == "__main__":
    unittest.main()
