"""Tamper suite for the NaijaOCR provenance layer.

Every altered image is caught. The suite proves each altered file differs at
byte level (SHA-256) and is routed to human review rather than linked. It also
proves the negative case, that different sheets are not linked, and that the log
detects mutation, deletion, reordering, insertion and a full rewrite against a
pinned head. The evidence-bundle tests render a one-page PDF and read it back.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import unittest

from PIL import Image, ImageDraw

from naijaocr_prov import FirstSeenLog, hamming, match, phash, sha256_bytes
from naijaocr_prov.bundle import build_bundle, verify_bundle_pdf
from naijaocr_prov.provenance import PHASH_BITS, PHASH_THRESHOLD, metadata_summary
from tests import fixtures


class TamperSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workdir = tempfile.mkdtemp(prefix="t309-")
        cls.log_path = os.path.join(cls.workdir, "first_seen.jsonl")
        cls.log = FirstSeenLog(cls.log_path, os.path.join(cls.workdir, "metadata"))
        cls.original = fixtures.with_exif(41)
        cls.original_path = os.path.join(cls.workdir, "ec8a_024-13-04-006.jpg")
        with open(cls.original_path, "wb") as fh:
            fh.write(cls.original)
        cls.record, cls.first_seen = cls.log.append(
            cls.original, filename="ec8a_024-13-04-006.jpg", sheet_id="024-13-04-006")
        cls.variant_bytes = fixtures.variants(41)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.workdir, ignore_errors=True)

    # -- first sight -----------------------------------------------------
    def test_01_first_sight_writes_genesis_record(self):
        self.assertTrue(self.first_seen)
        self.assertEqual(self.record.index, 0)
        self.assertEqual(self.record.prev_hash, "0" * 64)
        self.assertEqual(self.record.sha256, sha256_bytes(self.original))
        self.assertEqual(len(self.record.phash), 64)
        report = self.log.verify()
        self.assertTrue(report["ok"], report["errors"])

    def test_02_same_bytes_are_not_recorded_twice(self):
        before = len(self.log.entries())
        record, first_seen = self.log.append(self.original, filename="copy.jpg")
        self.assertFalse(first_seen)
        self.assertEqual(record.index, 0)
        self.assertEqual(len(self.log.entries()), before)

    def test_03_every_altered_image_changes_the_digest(self):
        altered = {name: data for name, data in self.variant_bytes.items()
                   if sha256_bytes(data) != self.record.sha256}
        self.assertEqual(len(altered), len(self.variant_bytes),
                         "an altered variant kept the original SHA-256")
        for name, data in altered.items():
            self.assertNotEqual(sha256_bytes(data), self.record.sha256, name)

    def test_04_altered_image_is_never_linked_and_reaches_review(self):
        """Accept rule: sheet id plus field-crop SHA-256, pHash hint only.

        An altered image must not be linked, because the field crop moved, and it
        must not be dropped either: it has to reach a human with the pHash hint.
        """
        faults = []
        for name, data in self.variant_bytes.items():
            result = match(self.log, data, sheet_id="024-13-04-006")
            if result["decision"] == "resubmission":
                faults.append((name, "linked", result["distance"]))
            if result["decision"] != "review":
                faults.append((name, "dropped", result["decision"]))
            if result["field_crop_check"] != "conflict":
                faults.append((name, "field_crop_check", result["field_crop_check"]))
            if result["distance"] is None or result["distance"] > result["review_radius"]:
                faults.append((name, "hint outside window", result["distance"]))
        self.assertEqual(faults, [], f"altered images misrouted: {faults}")

    def test_05_different_sheets_are_not_linked(self):
        others = fixtures.distinct_sheets(list(range(300, 316)))
        original_hash = self.record.phash
        distances = {seed: hamming(original_hash, phash(data)) for seed, data in others.items()}
        closest = min(distances.items(), key=lambda kv: kv[1])
        self.assertGreater(closest[1], PHASH_THRESHOLD,
                           f"a different sheet matched at {closest[1]} bits (seed {closest[0]})")
        for seed, data in others.items():
            result = match(self.log, data)
            self.assertNotEqual(result["decision"], "resubmission", f"seed {seed} was wrongly linked")

    def test_06_stored_hashes_are_the_same_width(self):
        for name, data in self.variant_bytes.items():
            self.assertEqual(len(phash(data)), 64, name)

    # -- metadata --------------------------------------------------------
    @unittest.skipUnless(shutil.which("exiftool"), "exiftool is not installed")
    def test_07_metadata_is_captured_verbatim(self):
        path = os.path.join(os.path.dirname(self.log.log_path), self.record.metadata_file)
        self.assertTrue(os.path.exists(path))
        with open(path, "rb") as fh:
            raw = fh.read()
        self.assertEqual(sha256_bytes(raw), self.record.metadata_sha256)
        payload = json.loads(raw.decode("utf-8"))
        first = payload[0]
        self.assertEqual(first.get("IFD0:Make") or first.get("EXIF:Make"), "Xiaomi")
        self.assertEqual(first.get("IFD0:DateTimeOriginal") or first.get("EXIF:DateTimeOriginal"),
                         "2026:11:18 14:07:33")
        rows = dict(metadata_summary({"exiftool_raw_text": raw.decode("utf-8")}))
        model_keys = [k for k in rows if k.split(":", 1)[-1] == "Model"]
        self.assertTrue(model_keys, rows)
        self.assertEqual(rows[model_keys[0]], "M2007J20CG")

    # -- log integrity ---------------------------------------------------
    def _copy_log(self) -> tuple[str, FirstSeenLog]:
        path = os.path.join(self.workdir, "tamper.jsonl")
        shutil.copy(self.log_path, path)
        return path, FirstSeenLog(path, os.path.join(self.workdir, "metadata"))

    def _fill(self, log: FirstSeenLog, count: int = 4) -> None:
        base = fixtures.render_sheet(777)
        for i in range(count):
            img = base.copy()
            ImageDraw.Draw(img).text((20 + i * 12, 20), f"copy {i}", fill=(0, 0, 0))
            buf = os.path.join(self.workdir, f"filler_{i}.jpg")
            img.save(buf, format="JPEG", quality=85)
            with open(buf, "rb") as fh:
                log.append(fh.read(), filename=f"filler_{i}.jpg")

    def test_08_chain_detects_mutated_entry(self):
        path, log = self._copy_log()
        self._fill(log)
        lines = open(path, encoding="utf-8").read().splitlines()
        entry = json.loads(lines[1])
        entry["size_bytes"] += 1
        lines[1] = json.dumps(entry, sort_keys=True)
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        report = log.verify()
        self.assertFalse(report["ok"])
        self.assertTrue(any("entry hash mismatch" in e or "broken link" in e for e in report["errors"]), report)

    def test_09_chain_detects_deleted_entry(self):
        path, log = self._copy_log()
        self._fill(log)
        lines = open(path, encoding="utf-8").read().splitlines()
        del lines[1]
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        report = log.verify()
        self.assertFalse(report["ok"])
        self.assertTrue(any("index gap" in e for e in report["errors"]), report)

    def test_10_chain_detects_reordered_entries(self):
        path, log = self._copy_log()
        self._fill(log)
        lines = open(path, encoding="utf-8").read().splitlines()
        lines[1], lines[2] = lines[2], lines[1]
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        report = log.verify()
        self.assertFalse(report["ok"])

    def test_11_chain_detects_inserted_foreign_entry(self):
        path, log = self._copy_log()
        self._fill(log)
        lines = open(path, encoding="utf-8").read().splitlines()
        forged = json.loads(lines[1])
        forged["index"] = 1
        forged["sha256"] = "f" * 64
        lines.insert(1, json.dumps(forged, sort_keys=True))
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        report = log.verify()
        self.assertFalse(report["ok"])

    def test_12_pinned_head_detects_a_full_rewrite(self):
        path, log = self._copy_log()
        self._fill(log)
        old_head = log.head()
        # A privileged attacker rewrites every entry and recomputes every hash.
        entries = log.entries()
        rebuilt, prev = [], "0" * 64
        for rec in entries:
            body = rec.body()
            body["filename"] = "rewritten.jpg"
            body["prev_hash"] = prev
            digest = FirstSeenLog.entry_hash(body)
            rebuilt.append(dict(body, entry_hash=digest))
            prev = digest
        with open(path, "w", encoding="utf-8") as fh:
            for row in rebuilt:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
        self.assertTrue(log.verify()["ok"], "a rebuilt chain cannot detect itself")
        report = log.verify(expected_head=old_head)
        self.assertFalse(report["ok"])
        self.assertTrue(any("head mismatch" in e for e in report["errors"]), report)

    def test_13_metadata_sidecar_tamper_is_detected(self):
        path, log = self._copy_log()
        sidecar = os.path.join(os.path.dirname(self.log.log_path), log.entries()[0].metadata_file)
        with open(sidecar, "ab") as fh:
            fh.write(b"\n")
        report = log.verify()
        self.assertFalse(report["ok"])
        self.assertTrue(any("metadata file hash mismatch" in e for e in report["errors"]), report)

    def test_14_concurrent_appends_keep_the_chain_intact(self):
        path = os.path.join(self.workdir, "concurrent.jsonl")
        log = FirstSeenLog(path, os.path.join(self.workdir, "metadata"))
        base = fixtures.render_sheet(909)
        payloads = []
        for i in range(24):
            img = base.copy()
            ImageDraw.Draw(img).text((30, 200 + i), f"unit {i}", fill=(0, 0, 0))
            buf = os.path.join(self.workdir, f"conc_{i}.jpg")
            img.save(buf, format="JPEG", quality=80)
            payloads.append((open(buf, "rb").read(), f"conc_{i}.jpg"))

        errors = []

        def worker(chunk):
            try:
                for data, name in chunk:
                    log.append(data, filename=name)
            except Exception as exc:  # noqa: BLE001 - surfaced by the assertion
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker, args=(payloads[i::6],)) for i in range(6)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        report = log.verify()
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["entries"], len(payloads))
        indices = [r.index for r in log.entries()]
        self.assertEqual(indices, list(range(len(payloads))))

    # -- matching and review routing -------------------------------------
    def test_15_identity_conflict_routes_to_review(self):
        result = match(self.log, self.variant_bytes["recompress_q60"], sheet_id="024-13-04-007")
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["sheet_id_check"], "conflict")
        # The same recompressed copy under its own id is not linked either. The
        # re-encode moved the field pixels, so the gate stays open and a human
        # sees the candidate. Under the previous rule this was a link.
        agreeing = match(self.log, self.variant_bytes["recompress_q60"], sheet_id="024-13-04-006")
        self.assertEqual(agreeing["decision"], "review")
        self.assertEqual(agreeing["sheet_id_check"], "match")
        self.assertEqual(agreeing["field_crop_check"], "conflict")

    def test_15b_link_needs_both_clauses(self):
        """A real link: same field pixels, same sheet id, different container."""
        import io

        base = fixtures.render_sheet(41)
        coarse, tight = io.BytesIO(), io.BytesIO()
        base.save(coarse, format="PNG", compress_level=1)
        base.save(tight, format="PNG", compress_level=9)
        log = FirstSeenLog(os.path.join(self.workdir, "cropgate.jsonl"),
                           os.path.join(self.workdir, "cropgate_meta"))
        record, _ = log.append(coarse.getvalue(), filename="coarse.png", sheet_id="024-13-04-006")
        query = tight.getvalue()
        self.assertNotEqual(sha256_bytes(query), record.sha256, "the two files must differ")

        linked = match(log, query, sheet_id="024-13-04-006")
        self.assertEqual(linked["decision"], "resubmission")
        self.assertEqual(linked["kind"], "field_crop")
        self.assertEqual(linked["field_crop_check"], "match")
        self.assertEqual(linked["sheet_id_check"], "match")

        # Same field crop, wrong stated id: the crop clause passes, the identity
        # clause does not, so the pair goes to a human instead of being linked.
        wrong = match(log, query, sheet_id="999-99-99-999")
        self.assertEqual(wrong["decision"], "review")
        self.assertEqual(wrong["field_crop_check"], "match")
        self.assertEqual(wrong["sheet_id_check"], "conflict")

        # No id at all can never link, because clause 1 cannot close.
        anonymous = match(log, query)
        self.assertEqual(anonymous["decision"], "review")
        self.assertEqual(anonymous["sheet_id_check"], "unavailable")

        self.assertEqual(match(log, coarse.getvalue())["decision"], "duplicate")

    def test_15c_content_edit_with_matching_id_is_not_linked(self):
        result = match(self.log, self.variant_bytes["spliced_one_row"], sheet_id="024-13-04-006")
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["field_crop_check"], "conflict")

    def test_15d_entries_written_before_the_gate_still_verify(self):
        """A log written by the previous release must verify unchanged.

        The field-crop key is omitted from the canonical body when absent, so the
        entry hash of every historical entry is reproduced exactly. Such an entry
        can be hinted but never linked, because its crop clause is unavailable.
        """
        legacy_body = self.record.body()
        legacy_body.pop("field_crop_sha256", None)
        legacy_body["sha256"] = "a" * 64          # forces the non-exact path
        legacy_body["metadata_file"] = None       # no sidecar in this fixture
        legacy_body["metadata_sha256"] = None
        digest = FirstSeenLog.entry_hash(legacy_body)
        path = os.path.join(self.workdir, "legacy.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(legacy_body, entry_hash=digest), sort_keys=True) + "\n")
        legacy = FirstSeenLog(path, os.path.join(self.workdir, "legacy_meta"))
        report = legacy.verify()
        self.assertTrue(report["ok"], report["errors"])
        self.assertIsNone(legacy.entries()[0].field_crop_sha256)
        result = match(legacy, self.original, sheet_id="024-13-04-006")
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["field_crop_check"], "unavailable")

    def test_16_unrelated_image_is_new(self):
        other = fixtures.with_exif(555)
        result = match(self.log, other)
        self.assertEqual(result["decision"], "new")
        self.assertGreater(result["distance"], PHASH_THRESHOLD)

    # -- evidence bundle -------------------------------------------------
    def test_17_bundle_is_one_page_and_carries_the_record(self):
        out = os.path.join(self.workdir, "bundle.pdf")
        build_bundle(out, self.original_path, self.record, self.log,
                     pipeline_version="naijaocr-pipeline 0.1.0-test",
                     model_version="test-model", reviewer=None,
                     corrections=[{"at": "2026-12-08T15:00:00Z", "field": "total_valid",
                                   "from": "398", "to": "399", "by": "reviewer-1"}])
        report = verify_bundle_pdf(out)
        self.assertEqual(report["pages"], 1)
        self.assertTrue(report["has_limit_statement"])
        self.assertTrue(report["has_sha256"])
        self.assertIn(self.record.sha256[:24], report["text_sample"])

    def test_18_bundle_refuses_the_wrong_image(self):
        out = os.path.join(self.workdir, "wrong.pdf")
        wrong_path = os.path.join(self.workdir, "wrong.jpg")
        alt = fixtures.with_exif(606)
        with open(wrong_path, "wb") as fh:
            fh.write(alt)
        with self.assertRaises(ValueError):
            build_bundle(out, wrong_path, self.record, self.log)


    def test_19_pure_python_and_numpy_paths_agree(self):
        import subprocess
        import sys
        code = ("import sys;sys.modules['numpy']=None;sys.path.insert(0,'.');"
                "from naijaocr_prov import phash;from tests import fixtures;"
                "print(phash(fixtures.with_exif(41)))")
        out = subprocess.run([sys.executable, "-W", "ignore::DeprecationWarning", "-c", code],
                             cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), self.record.phash)


if __name__ == "__main__":
    unittest.main(verbosity=2)
