"""Tests for the single reader entry point, `reader.extract`.

Two claims are tested here. First, that one call on one image path returns a record the
frozen contract accepts. Second, that a record which breaks the contract is refused with
the schema's own error rather than returned. The entry point is tested, not the schema in
isolation; `tests/test_record_schema.py` owns the contract itself.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import copy
import json
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

# The reader is a package at the repository root, which is not on sys.path when a test
# runner puts only tests/ there. Add the root explicitly so both runners can import it.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reader import extract  # noqa: E402

SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
IMAGE_PATH = ROOT / "fixtures" / "sample_sheet_stub.png"


def load(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


class ExtractEntryPointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = load(SAMPLE_PATH)
        cls.validator = Draft202012Validator(load(SCHEMA_PATH))

    def test_extract_on_fixture_image_returns_a_schema_valid_record(self):
        record = extract(IMAGE_PATH)

        # The entry point is supposed to validate. Check independently anyway, so that
        # dropping the validation step cannot leave this test green.
        errors = sorted(self.validator.iter_errors(record), key=lambda e: list(e.path))
        self.assertEqual([], [f"{list(e.path)}: {e.message}" for e in errors])
        self.assertIsInstance(record, dict)
        self.assertEqual(self.sample, record)

    def test_invalid_record_fails_with_the_schema_error(self):
        def broken_extractor(image_path):
            record = copy.deepcopy(self.sample)
            record["status"] = "PROBABLY_FINE"
            return record

        with self.assertRaises(ValidationError) as caught:
            extract(IMAGE_PATH, extractor=broken_extractor)

        error = caught.exception
        self.assertEqual(["status"], list(error.path))
        self.assertIn("PROBABLY_FINE", error.message)
        self.assertIn("PROBABLY_FINE", str(error))


if __name__ == "__main__":
    unittest.main()
