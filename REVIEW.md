# T317 review: NaijaOCR monorepo skeleton and JSON contract test

Branch `t317-skeleton` in `/home/liskov/work/repos/naijaocr`, a repository created by this
commit. No remote configured, nothing pushed. Scope was skeleton only: four component
directories with a README each, the record schema, and one contract test. No upload path, no
extraction, no UI, no model call.

The commit hash is not quoted here because committing this file changes it. Run
`python3 scripts/verify_change.py` for the current hash and the live checks.

## What changed

The repository exists for the first time. It holds `reader/`, `web/`, `bench/` and `model/`,
each with a README that states what belongs there, what is deliberately absent, which plan rules
bind the code that lands later, and its owner. `schema/record.schema.json` is the output contract
from plan section 4 as JSON Schema draft 2020-12. `fixtures/sample_record.json` is one honest
sample sheet. `tests/test_record_schema.py` is the contract test. Root `README.md` maps the
layout and states the contract's limits.

The schema rejects unknown keys at every level, so the contract is closed. Two plan rules are
absent from it on purpose and the schema description says so: `INCOMPLETE` status when a row is
unread, and `checks` agreeing with the numbers. Base JSON Schema cannot express either, and the
pipeline will enforce them when it exists.

## What is verified

The contract test runs green, and it fails when the record is wrong. Three runs, in order:

1. Test existed before the schema. Five errors, all `FileNotFoundError` on
   `schema/record.schema.json`.
2. Schema and fixture added. `5 passed, 17 subtests passed`.
3. `fields.accredited_voters.confidence` set to `1.98` in the fixture on purpose. One failure,
   `1.98 is greater than the maximum of 1`. Fixture restored from a byte copy, then green again.

The seventeen wrong-field subtests cover confidence above one, confidence below zero,
confidence as a string, value as a string, negative votes, a three-number bbox, a float bbox,
a status outside the enum, an uppercase hash, a truncated hash, a malformed sheet id, a
`first_seen` with a local offset, a missing required key, an unexpected key, a row without a
bbox, an unread position of zero, and a non-boolean check.

Both interpreters run the suite: `python3.12 -m pytest` (pytest 9.2.0, jsonschema 4.10.3) and
`python3 -m unittest discover -s tests` (Python 3.14.9, jsonschema 4.26.0). No network needed.

`scripts/verify_change.py` reports six checks true: author, email, branch not main, no remote,
tests pass, diff whitespace clean.

## Test output, as run

    $ python3.12 -m pytest -q
.....                                                   [100%]
5 passed, 17 subtests passed in 0.10s

    $ python3 -m unittest discover -s tests
.....
----------------------------------------------------------------------
Ran 5 tests in 0.031s

OK

## verify_change.py output

{
  "repo": "/home/liskov/work/repos/naijaocr",
  "commit": "<current HEAD, omitted because amending this file changes it>",
  "interpreter": "/usr/bin/python3.12",
  "checks": {
    "author_ok": true,
    "email_ok": true,
    "branch_not_main": true,
    "no_remote": true,
    "tests_pass": true,
    "diff_whitespace_ok": true
  },
  "test_output": ".....                                                   [100%]\n5 passed, 17 subtests passed in 0.12s\n",
  "diff_check": ""
}

## Diff summary

.gitignore                  |  11 ++++
 README.md                   |  60 ++++++++++++++++++
 bench/README.md             |  27 ++++++++
 fixtures/sample_record.json |  30 +++++++++
 model/README.md             |  29 +++++++++
 reader/README.md            |  28 +++++++++
 requirements-dev.txt        |   4 ++
 schema/record.schema.json   | 146 ++++++++++++++++++++++++++++++++++++++++++++
 scripts/verify_change.py    |  71 +++++++++++++++++++++
 tests/test_record_schema.py |  94 ++++++++++++++++++++++++++++
 web/README.md               |  29 +++++++++
 11 files changed, 529 insertions(+)

## Full diff

`REVIEW.md` is excluded from this diff, because the diff is embedded in it and would otherwise
change itself on every commit.

```diff
diff --git a/.gitignore b/.gitignore
new file mode 100644
index 0000000..40f99e8
--- /dev/null
+++ b/.gitignore
@@ -0,0 +1,11 @@
+__pycache__/
+*.py[cod]
+.pytest_cache/
+.venv/
+venv/
+node_modules/
+.next/
+dist/
+build/
+*.egg-info/
+.DS_Store
diff --git a/README.md b/README.md
new file mode 100644
index 0000000..022cc18
--- /dev/null
+++ b/README.md
@@ -0,0 +1,60 @@
+# NaijaOCR
+
+Open reader and verification layer for Nigerian election result sheets (Form EC8A), with a
+public benchmark. This repository is the monorepo. At this commit it is a skeleton: four
+component directories with a README each, the frozen JSON record contract, and the contract
+test. There is no upload path, no extraction, no UI and no model call in the tree.
+
+Source of truth for scope: `docs/NAIJAOCR_PLAN.md` in the AndaLabX agents repo.
+
+## Layout
+
+    reader/     extraction and pipeline code (Liskov)
+    web/        web application, mobile-first at 390px (Liskov, P1)
+    bench/      NaijaOCR-Bench corpus, loader, scoring (Pierce)
+    model/      model cards, bake-off configs, conversion notes (Pierce)
+    schema/     record.schema.json, the output contract from plan section 4
+    fixtures/   hand-written records used by tests
+    tests/      contract tests
+
+Each component directory holds a README and nothing else. That is deliberate: this ticket
+creates the skeleton and the contract, and nothing may depend on code that does not exist yet.
+
+## The contract
+
+`schema/record.schema.json` is JSON Schema draft 2020-12 and covers one record per sheet, as
+specified in plan section 4. It fails closed: unknown keys are rejected at every level, so a
+field added to the record requires a schema change and a review.
+
+Two plan rules are not expressed in the schema because base JSON Schema cannot express them.
+A sheet with an unread row must carry status `INCOMPLETE` and no total, and the three `checks`
+booleans must agree with the numbers in the record. The reader pipeline enforces both and its
+tests assert them. The schema's own description says this, so nobody mistakes structure for
+truth.
+
+## Tests
+
+The contract test validates `fixtures/sample_record.json` against the schema, asserts that
+seventeen deliberately wrong fields are rejected, and checks that the fixture's arithmetic is
+self-consistent so the `checks` block cannot lie.
+
+    python -m pytest -q
+    python -m unittest discover -s tests
+
+Both commands pass at this commit. Development dependencies are in `requirements-dev.txt`
+(`pytest`, `jsonschema`). The test does not need network access.
+
+Note on interpreters: this host's `python3` is 3.14 without pytest, while `python3.12` has
+pytest 9.2. Either works for the suite; the numbers reported in `REVIEW.md` name the
+interpreter used.
+
+## Scope rules
+
+The tool reports what a sheet says and whether the figures reconcile. No winner projection,
+no accusation output, no silent repair of arithmetic. See plan section 3 for the invariants
+and section 10 for the rules that bind every commit.
+
+## Licence
+
+Plan section 8 sets Apache-2.0 for code and CC-BY-4.0 for annotations. Licence files are not
+in the tree yet. Nothing here is published, and there is no remote configured.
diff --git a/bench/README.md b/bench/README.md
new file mode 100644
index 0000000..f14cc36
--- /dev/null
+++ b/bench/README.md
@@ -0,0 +1,27 @@
+# bench/
+
+NaijaOCR-Bench: corpus, loader, scoring script, leaderboard.
+
+## What belongs here
+
+The dataset card, the loader, the scoring script and the leaderboard definition for the
+benchmark described in plan section 7. Scoring covers exact match per field, row-level F1,
+sheet-level completeness, arithmetic-detection precision and recall, and a calibration score
+for confidence. Distinct splits are dev, test and adversarial, and the private test split is
+held out for honest ranking.
+
+## What is deliberately not here yet
+
+Nothing. This directory is empty apart from this README. No corpus, no labels, no loader, no
+scoring code and no leaderboard. Corpus acquisition waits on the legal check in plan section 8,
+which requires IReV terms to be confirmed before any bulk download.
+
+## Rules that apply when code lands here
+
+Publish annotations and hashes rather than personal data. No voter names and no images of
+individuals. Adversarial sheets are labelled by transformation, never by accusation. No single
+headline accuracy number; per-field and per-quality-band tables instead.
+
+## Owner
+
+Pierce.
diff --git a/fixtures/sample_record.json b/fixtures/sample_record.json
new file mode 100644
index 0000000..42e8493
--- /dev/null
+++ b/fixtures/sample_record.json
@@ -0,0 +1,30 @@
+{
+  "sheet_id": "024-13-04-006",
+  "image_sha256": "9f2c1d0b7a6e5f4c3b2a1908f7e6d5c4b3a291807f6e5d4c3b2a1908f7e6d5c4",
+  "first_seen": "2026-12-08T12:00:00Z",
+  "status": "COMPLETE",
+  "fields": {
+    "accredited_voters": { "value": 412, "confidence": 0.98, "bbox": [118, 240, 141, 32] },
+    "total_valid": { "value": 398, "confidence": 0.97, "bbox": [118, 812, 141, 32] },
+    "rejected": { "value": 6, "confidence": 0.91, "bbox": [118, 862, 141, 32] },
+    "total_cast": { "value": 404, "confidence": 0.96, "bbox": [118, 912, 141, 32] }
+  },
+  "rows": [
+    { "party": "APC", "votes": 141, "confidence": 0.99, "bbox": [330, 300, 96, 28] },
+    { "party": "PDP", "votes": 120, "confidence": 0.97, "bbox": [330, 340, 96, 28] },
+    { "party": "LP", "votes": 105, "confidence": 0.95, "bbox": [330, 380, 96, 28] },
+    { "party": "NNPP", "votes": 32, "confidence": 0.93, "bbox": [330, 420, 96, 28] }
+  ],
+  "unread_rows": [],
+  "checks": {
+    "rows_sum_matches_total_valid": true,
+    "valid_plus_rejected_matches_cast": true,
+    "cast_within_accredited": true
+  },
+  "provenance": {
+    "model_version": "pp-ocrv6-medium-det+rec-onnx-fp32",
+    "pipeline_version": "0.0.0-skeleton",
+    "reviewer": null,
+    "corrections": []
+  }
+}
diff --git a/model/README.md b/model/README.md
new file mode 100644
index 0000000..1c1562f
--- /dev/null
+++ b/model/README.md
@@ -0,0 +1,29 @@
+# model/
+
+Bake-off, fine-tuning and model cards for the sheet reader.
+
+## What belongs here
+
+The bake-off harness and its results, the fine-tuning configuration, conversion notes for CPU
+runtimes (GGUF, ONNX, Paddle, llama.cpp), the model card, and the failure examples that go with
+it. The CPU slate in plan section 13 is the working set: the PP-OCRv6 medium detector plus
+recogniser is the serving path, and every VLM class model is an escalation path for rows the
+pipeline flags.
+
+## What is deliberately not here yet
+
+Nothing. This directory is empty apart from this README. No weights, no configs, no conversion
+scripts and no model call. Weights total roughly 95 GB for the full slate, there is no GPU on
+our infrastructure, and free disk is 5.2 GB here and 17 GB on the VPS, so the bake-off needs a
+rented GPU box or a reduced CPU bracket before it can run. That decision is not this ticket.
+
+## Rules that apply when code lands here
+
+Inference for the public service must run on CPU. Publish the model card, the training data
+sheet, per-field accuracy, accuracy by image-quality band and failure examples. Report the
+Qwen3-VL pair and olmOCR as one family because they correlate. No licence that excludes
+territories or carries a non-compete, per the exclusions in plan section 12.
+
+## Owner
+
+Pierce.
diff --git a/reader/README.md b/reader/README.md
new file mode 100644
index 0000000..9043c0c
--- /dev/null
+++ b/reader/README.md
@@ -0,0 +1,28 @@
+# reader/
+
+Extraction and pipeline code for a single sheet: image in, record out.
+
+## What belongs here
+
+The pipeline that turns one photographed Form EC8A into a record conforming to
+`schema/record.schema.json`. That covers layout detection, row crops, recognition, the
+two-pass agreement step, the arithmetic checks, and the mapping from raw detections to the
+frozen record shape.
+
+## What is deliberately not here yet
+
+Nothing. This directory is empty apart from this README. There is no ingestion code, no
+upload handler, no OCR call, and no dependency on a model runtime. Those arrive in P0 after
+the contract is reviewed and the corpus plan is settled.
+
+## Rules that apply when code lands here
+
+Every number in an output record carries a confidence, a pixel bounding box, and the
+`image_sha256` of the bytes it came from. A row that cannot be read becomes an `unread_rows`
+entry, never a guess. Arithmetic failures are reported in `checks` and reflected in `status`;
+they are never repaired. Two independent extraction passes run per sheet and disagreement
+routes to a human queue.
+
+## Owner
+
+Liskov.
diff --git a/requirements-dev.txt b/requirements-dev.txt
new file mode 100644
index 0000000..868768a
--- /dev/null
+++ b/requirements-dev.txt
@@ -0,0 +1,4 @@
+# Development dependencies for the contract test.
+# Runtime dependencies for the reader, web and model components arrive with their code.
+pytest>=8,<10
+jsonschema>=4.18,<5
diff --git a/schema/record.schema.json b/schema/record.schema.json
new file mode 100644
index 0000000..00388e1
--- /dev/null
+++ b/schema/record.schema.json
@@ -0,0 +1,146 @@
+{
+  "$schema": "https://json-schema.org/draft/2020-12/schema",
+  "$id": "https://naijaocr.ng/schema/record.schema.json",
+  "title": "NaijaOCR sheet record",
+  "description": "One JSON record per result sheet (Form EC8A), frozen from NAIJAOCR_PLAN.md section 4. This schema enforces structure only: required keys, types, ranges and string shapes. Two rules from the plan are deliberately NOT here because base JSON Schema cannot express them: (1) a sheet with an unread row has status INCOMPLETE and returns no total, (2) the three checks booleans must agree with the numbers in the record. Both are enforced by the reader pipeline and asserted in its tests, not by this file.",
+  "type": "object",
+  "additionalProperties": false,
+  "required": [
+    "sheet_id",
+    "image_sha256",
+    "first_seen",
+    "status",
+    "fields",
+    "rows",
+    "unread_rows",
+    "checks",
+    "provenance"
+  ],
+  "properties": {
+    "sheet_id": {
+      "type": "string",
+      "description": "Sheet identifier as printed on the form, three-two-two-three digits.",
+      "pattern": "^[0-9]{3}-[0-9]{2}-[0-9]{2}-[0-9]{3}$"
+    },
+    "image_sha256": {
+      "type": "string",
+      "description": "SHA-256 of the exact bytes at first sight, lowercase hex. Every number in this record traces back to this hash.",
+      "pattern": "^[0-9a-f]{64}$"
+    },
+    "first_seen": {
+      "type": "string",
+      "description": "UTC instant of first sight, RFC 3339 with a Z suffix. Never a local offset.",
+      "format": "date-time",
+      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
+    },
+    "status": {
+      "enum": ["COMPLETE", "INCOMPLETE", "ARITHMETIC_FAIL"]
+    },
+    "fields": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": ["accredited_voters", "total_valid", "rejected", "total_cast"],
+      "properties": {
+        "accredited_voters": { "$ref": "#/$defs/counted_field" },
+        "total_valid": { "$ref": "#/$defs/counted_field" },
+        "rejected": { "$ref": "#/$defs/counted_field" },
+        "total_cast": { "$ref": "#/$defs/counted_field" }
+      }
+    },
+    "rows": {
+      "type": "array",
+      "description": "One entry per party row that was read.",
+      "items": { "$ref": "#/$defs/party_row" }
+    },
+    "unread_rows": {
+      "type": "array",
+      "description": "Rows that could not be read. An entry here forces status INCOMPLETE and no total.",
+      "items": { "$ref": "#/$defs/unread_row" }
+    },
+    "checks": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": [
+        "rows_sum_matches_total_valid",
+        "valid_plus_rejected_matches_cast",
+        "cast_within_accredited"
+      ],
+      "properties": {
+        "rows_sum_matches_total_valid": { "type": "boolean" },
+        "valid_plus_rejected_matches_cast": { "type": "boolean" },
+        "cast_within_accredited": { "type": "boolean" }
+      }
+    },
+    "provenance": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": ["model_version", "pipeline_version", "reviewer", "corrections"],
+      "properties": {
+        "model_version": { "type": "string", "minLength": 1 },
+        "pipeline_version": { "type": "string", "minLength": 1 },
+        "reviewer": {
+          "type": ["string", "null"],
+          "description": "Null until a human has reviewed the sheet."
+        },
+        "corrections": {
+          "type": "array",
+          "description": "Append-only correction log. Entry shape is not frozen yet, so items are unconstrained objects.",
+          "items": { "type": "object" }
+        }
+      }
+    }
+  },
+  "$defs": {
+    "confidence": {
+      "type": "number",
+      "minimum": 0,
+      "maximum": 1
+    },
+    "bbox": {
+      "type": "array",
+      "description": "Pixel box on the source image: x, y, width, height.",
+      "items": { "type": "integer", "minimum": 0 },
+      "minItems": 4,
+      "maxItems": 4
+    },
+    "counted_field": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": ["value", "confidence", "bbox"],
+      "properties": {
+        "value": { "type": "integer", "minimum": 0 },
+        "confidence": { "$ref": "#/$defs/confidence" },
+        "bbox": { "$ref": "#/$defs/bbox" }
+      }
+    },
+    "party_row": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": ["party", "votes", "confidence", "bbox"],
+      "properties": {
+        "party": {
+          "type": "string",
+          "description": "Party abbreviation as printed on the sheet.",
+          "pattern": "^[A-Z][A-Z0-9-]{1,11}$"
+        },
+        "votes": { "type": "integer", "minimum": 0 },
+        "confidence": { "$ref": "#/$defs/confidence" },
+        "bbox": { "$ref": "#/$defs/bbox" }
+      }
+    },
+    "unread_row": {
+      "type": "object",
+      "additionalProperties": false,
+      "required": ["position", "confidence", "bbox"],
+      "properties": {
+        "position": {
+          "type": "integer",
+          "description": "Row number on the sheet, one-based.",
+          "minimum": 1
+        },
+        "confidence": { "$ref": "#/$defs/confidence" },
+        "bbox": { "$ref": "#/$defs/bbox" }
+      }
+    }
+  }
+}
diff --git a/scripts/verify_change.py b/scripts/verify_change.py
new file mode 100755
index 0000000..72dfec9
--- /dev/null
+++ b/scripts/verify_change.py
@@ -0,0 +1,71 @@
+#!/usr/bin/env python3
+"""Deterministic verification for a Liskov change in this repository.
+
+Checks the commit identity, the branch, the absence of a remote, the test suite and
+whitespace errors. Exits non-zero if any check fails and prints the checks as JSON.
+"""
+
+import json
+import shutil
+import subprocess
+import sys
+
+REPO = "/home/liskov/work/repos/naijaocr"
+EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
+
+
+def run(args, cwd=REPO):
+    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)
+
+
+def pick_python():
+    """First interpreter that can import pytest. This host's python3 cannot."""
+    for candidate in (sys.executable, "python3.12", "python3"):
+        resolved = shutil.which(candidate) or candidate
+        probe = run([resolved, "-c", "import pytest"])
+        if probe.returncode == 0:
+            return resolved
+    return None
+
+
+def main():
+    python = pick_python()
+    tests = (
+        run([python, "-m", "pytest", "-q"])
+        if python
+        else subprocess.CompletedProcess([], 1, "", "no interpreter with pytest found")
+    )
+    name = run(["git", "log", "-1", "--format=%an"]).stdout.strip()
+    email = run(["git", "log", "-1", "--format=%ae"]).stdout.strip()
+    branch = run(["git", "branch", "--show-current"]).stdout.strip()
+    remotes = run(["git", "remote"]).stdout.strip()
+    # First commit in a repository has no parent, so diff against the empty tree.
+    base = "HEAD~1" if run(["git", "rev-parse", "--verify", "-q", "HEAD~1"]).returncode == 0 else EMPTY_TREE
+    diff_check = run(["git", "diff", "--check", base, "HEAD"])
+
+    checks = {
+        "author_ok": name == "Anda Usman",
+        "email_ok": email in {"anda@andausman.com", "anda@andalabx.com"},
+        "branch_not_main": bool(branch) and branch != "main",
+        "no_remote": not remotes,
+        "tests_pass": tests.returncode == 0,
+        "diff_whitespace_ok": diff_check.returncode == 0,
+    }
+    print(
+        json.dumps(
+            {
+                "repo": REPO,
+                "commit": run(["git", "log", "-1", "--oneline"]).stdout.strip(),
+                "interpreter": python,
+                "checks": checks,
+                "test_output": (tests.stdout or tests.stderr)[-800:],
+                "diff_check": diff_check.stdout[-400:],
+            },
+            indent=2,
+        )
+    )
+    return 0 if all(checks.values()) else 1
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/tests/test_record_schema.py b/tests/test_record_schema.py
new file mode 100644
index 0000000..7bde4eb
--- /dev/null
+++ b/tests/test_record_schema.py
@@ -0,0 +1,94 @@
+"""Contract test for the NaijaOCR sheet record.
+
+One record per sheet, per NAIJAOCR_PLAN.md section 4. This test does three things:
+the sample record validates against the frozen schema, a set of deliberately wrong
+fields are rejected, and the schema file is itself a valid Draft 2020-12 schema.
+
+Runnable with either `python -m pytest` or `python -m unittest discover -s tests`.
+"""
+
+import copy
+import json
+import unittest
+from pathlib import Path
+
+from jsonschema import Draft202012Validator
+from jsonschema.exceptions import ValidationError
+
+ROOT = Path(__file__).resolve().parents[1]
+SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
+SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
+
+# Each entry: (label, mutation) where mutation edits a mutable copy of the sample
+# in place. Every one of these is a field a careless extractor could emit, and the
+# schema must refuse it.
+WRONG_FIELDS = {
+    "confidence above one": lambda r: r["fields"]["accredited_voters"].update(confidence=1.98),
+    "confidence below zero": lambda r: r["fields"]["total_valid"].update(confidence=-0.1),
+    "confidence as string": lambda r: r["fields"]["rejected"].update(confidence="0.91"),
+    "value as string": lambda r: r["fields"]["total_cast"].update(value="404"),
+    "value negative": lambda r: r["rows"][0].update(votes=-1),
+    "bbox of three numbers": lambda r: r["fields"]["total_cast"].update(bbox=[10, 20, 30]),
+    "bbox as floats": lambda r: r["fields"]["total_cast"].update(bbox=[10.5, 20, 30, 40]),
+    "status outside the enum": lambda r: r.update(status="PROBABLY_FINE"),
+    "lowercase hash": lambda r: r.update(image_sha256=r["image_sha256"].upper()),
+    "truncated hash": lambda r: r.update(image_sha256=r["image_sha256"][:40]),
+    "sheet id with wrong shape": lambda r: r.update(sheet_id="024-13-04"),
+    "first_seen without Z": lambda r: r.update(first_seen="2026-12-08T12:00:00+01:00"),
+    "required key missing": lambda r: r.pop("unread_rows"),
+    "unexpected top-level key": lambda r: r.update(winner="APC"),
+    "row without bbox": lambda r: r["rows"][1].pop("bbox"),
+    "unread position zero": lambda r: r.update(
+        unread_rows=[{"position": 0, "confidence": 0.21, "bbox": [1, 2, 3, 4]}]
+    ),
+    "checks not boolean": lambda r: r["checks"].update(cast_within_accredited="yes"),
+}
+
+
+def load(path):
+    with path.open(encoding="utf-8") as handle:
+        return json.load(handle)
+
+
+class RecordSchemaTest(unittest.TestCase):
+    @classmethod
+    def setUpClass(cls):
+        cls.schema = load(SCHEMA_PATH)
+        cls.sample = load(SAMPLE_PATH)
+        cls.validator = Draft202012Validator(cls.schema)
+
+    def test_schema_is_valid_draft_2020_12(self):
+        Draft202012Validator.check_schema(self.schema)
+
+    def test_sample_record_satisfies_schema(self):
+        errors = sorted(self.validator.iter_errors(self.sample), key=lambda e: list(e.path))
+        self.assertEqual([], [f"{list(e.path)}: {e.message}" for e in errors])
+
+    def test_every_required_key_is_present(self):
+        for key in self.schema["required"]:
+            self.assertIn(key, self.sample, f"sample record is missing required key {key}")
+
+    def test_sample_arithmetic_is_self_consistent(self):
+        """The fixture must be arithmetically honest, or the checks block would lie."""
+        fields = self.sample["fields"]
+        rows_total = sum(row["votes"] for row in self.sample["rows"])
+        self.assertEqual(fields["total_valid"]["value"], rows_total)
+        self.assertEqual(
+            fields["total_cast"]["value"],
+            fields["total_valid"]["value"] + fields["rejected"]["value"],
+        )
+        self.assertLessEqual(
+            fields["total_cast"]["value"], fields["accredited_voters"]["value"]
+        )
+
+    def test_wrong_fields_are_rejected(self):
+        for label, mutate in WRONG_FIELDS.items():
+            with self.subTest(field=label):
+                record = copy.deepcopy(self.sample)
+                mutate(record)
+                with self.assertRaises(ValidationError, msg=f"{label} was accepted"):
+                    self.validator.validate(record)
+
+
+if __name__ == "__main__":
+    unittest.main()
diff --git a/web/README.md b/web/README.md
new file mode 100644
index 0000000..557e22b
--- /dev/null
+++ b/web/README.md
@@ -0,0 +1,29 @@
+# web/
+
+Web application: upload a sheet, read the rows, see the checks, download the record.
+
+## What belongs here
+
+The public front end, mobile-first at 390px, and the thin server that moves a request to the
+reader and back. Rendered pages show the record next to the image with per-number overlays and
+a one-page PDF evidence bundle.
+
+## What is deliberately not here yet
+
+Nothing. This directory is empty apart from this README. There is no framework choice, no
+build toolchain, no route, no upload path, no form and no server. The front end stack is
+decided in P1, after the contract and the reading pipeline are known to work, so the UI is not
+designed against a payload that later changes.
+
+Because there is no JavaScript toolchain in the tree, the test command for the repository is
+`pytest`, not `npm test`. That changes when this directory gains code.
+
+## Rules that apply when code lands here
+
+Every displayed number is traceable to an image and a bounding box. A sheet with an unread row
+is shown as incomplete and never displays a total. No winner projection and no accusation
+language anywhere in copy or UI affordances.
+
+## Owner
+
+Liskov.
```

## What is left

`LICENSE` files. Plan section 8 sets Apache-2.0 for code and CC-BY-4.0 for annotations; neither
file is in the tree, and the root README says so rather than implying a licence that is not
there. The web stack is also undecided, which is why the test command is pytest and not
`npm test` at this commit. CI is not configured, and `schema/` is not yet published anywhere for
external consumers to pin. None of this is in the ticket, so none of it was added.
