"""Contract test for the NaijaOCR sheet record.

One record per sheet, per NAIJAOCR_PLAN.md section 4. This test does three things:
the sample record validates against the frozen schema, a set of deliberately wrong
fields are rejected, and the schema file is itself a valid Draft 2020-12 schema.

Runnable with either `python -m pytest` or `python -m unittest discover -s tests`.
"""

import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"

# Each entry: (label, mutation) where mutation edits a mutable copy of the sample
# in place. Every one of these is a field a careless extractor could emit, and the
# schema must refuse it.
WRONG_FIELDS = {
    "confidence above one": lambda r: r["fields"]["accredited_voters"].update(confidence=1.98),
    "confidence below zero": lambda r: r["fields"]["total_valid"].update(confidence=-0.1),
    "confidence as string": lambda r: r["fields"]["rejected"].update(confidence="0.91"),
    "value as string": lambda r: r["fields"]["total_cast"].update(value="404"),
    "value negative": lambda r: r["rows"][0].update(votes=-1),
    "bbox of three numbers": lambda r: r["fields"]["total_cast"].update(bbox=[10, 20, 30]),
    "bbox as floats": lambda r: r["fields"]["total_cast"].update(bbox=[10.5, 20, 30, 40]),
    "status outside the enum": lambda r: r.update(status="PROBABLY_FINE"),
    "lowercase hash": lambda r: r.update(image_sha256=r["image_sha256"].upper()),
    "truncated hash": lambda r: r.update(image_sha256=r["image_sha256"][:40]),
    "sheet id with wrong shape": lambda r: r.update(sheet_id="024-13-04"),
    "first_seen without Z": lambda r: r.update(first_seen="2026-12-08T12:00:00+01:00"),
    "required key missing": lambda r: r.pop("unread_rows"),
    "unexpected top-level key": lambda r: r.update(winner="APC"),
    "row without bbox": lambda r: r["rows"][1].pop("bbox"),
    "unread position zero": lambda r: r.update(
        unread_rows=[{"position": 0, "confidence": 0.21, "bbox": [1, 2, 3, 4]}]
    ),
    "checks not boolean": lambda r: r["checks"].update(cast_within_accredited="yes"),
}


def load(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


class RecordSchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load(SCHEMA_PATH)
        cls.sample = load(SAMPLE_PATH)
        cls.validator = Draft202012Validator(cls.schema)

    def test_schema_is_valid_draft_2020_12(self):
        Draft202012Validator.check_schema(self.schema)

    def test_sample_record_satisfies_schema(self):
        errors = sorted(self.validator.iter_errors(self.sample), key=lambda e: list(e.path))
        self.assertEqual([], [f"{list(e.path)}: {e.message}" for e in errors])

    def test_every_required_key_is_present(self):
        for key in self.schema["required"]:
            self.assertIn(key, self.sample, f"sample record is missing required key {key}")

    def test_sample_arithmetic_is_self_consistent(self):
        """The fixture must be arithmetically honest, or the checks block would lie."""
        fields = self.sample["fields"]
        rows_total = sum(row["votes"] for row in self.sample["rows"])
        self.assertEqual(fields["total_valid"]["value"], rows_total)
        self.assertEqual(
            fields["total_cast"]["value"],
            fields["total_valid"]["value"] + fields["rejected"]["value"],
        )
        self.assertLessEqual(
            fields["total_cast"]["value"], fields["accredited_voters"]["value"]
        )

    def test_wrong_fields_are_rejected(self):
        for label, mutate in WRONG_FIELDS.items():
            with self.subTest(field=label):
                record = copy.deepcopy(self.sample)
                mutate(record)
                with self.assertRaises(ValidationError, msg=f"{label} was accepted"):
                    self.validator.validate(record)


if __name__ == "__main__":
    unittest.main()
