# NaijaOCR

Open reader and verification layer for Nigerian election result sheets (Form EC8A), with a
public benchmark. This repository is the monorepo. The frozen JSON record contract and the
reader's single entry point exist, backed by a stub extractor; there is no OCR, no UI and no
model call in the tree. The provenance layer in `naijaocr_prov/` records first sight of an
image in an append-only hash chain and renders a one-page evidence bundle; it is a separate
package from the extraction path. The only HTTP surface is one route, `POST /extract`, in
`web/service.py`, which posts an image and returns the record the reader validated.

Source of truth for scope: `docs/NAIJAOCR_PLAN.md` in the AndaLabX agents repo.

## Layout

    reader/     extraction and pipeline code (Liskov)
    web/        web application, mobile-first at 390px (Liskov, P1)
    naijaocr_prov/  provenance log, hash chain and evidence bundle (Rivest)
    bench/      NaijaOCR-Bench corpus, loader, scoring (Pierce)
    model/      model cards, bake-off configs, conversion notes (Pierce)
    schema/     record.schema.json, the output contract from plan section 4
    fixtures/   hand-written records and one generated placeholder image, used by tests
    tests/      contract, entry-point, route and provenance tests
    scripts/    verification and fixture generation helpers

`bench/` and `model/` hold a README and nothing else, deliberately. `web/` holds one route
over the reader entry point and its tests: no page, no form, no JavaScript and no framework.
`reader/` holds the entry point, its stub extractor and a README stating what the stub does
not do. `naijaocr_prov/` holds the provenance package and its command line; see the section
below.

## The reader

`reader.extract(image_path)` is the only way into the reader. It returns a record only if the
record satisfies `schema/record.schema.json`, and raises the schema's own `ValidationError`
otherwise. Before any extractor runs it parses the image header from the bytes themselves — the
`IHDR` chunk of a PNG, the `SOFn` frame header of a JPEG — and refuses a file that declares more
than 40,000,000 px or a side over 20,000 px, raising `ImagePixelBudgetExceeded` with the
dimensions the header stated. Bytes with no such header raise `ImageHeaderUnreadable` and are
never handed to an extractor. No pixel is decoded to make either decision, and no image library
is asked what the file is. The extractor behind it at this commit is
`stub_extract`, which reads no pixels and returns `fixtures/sample_record.json` unchanged, so
the record's numbers and its `image_sha256` do not come from the image passed in.
`reader/README.md` says this plainly.

## The contract

`schema/record.schema.json` is JSON Schema draft 2020-12 and covers one record per sheet, as
specified in plan section 4. It fails closed: unknown keys are rejected at every level, so a
field added to the record requires a schema change and a review.

Two plan rules are not expressed in the schema because base JSON Schema cannot express them.
A sheet with an unread row must carry status `INCOMPLETE` and no total, and the three `checks`
booleans must agree with the numbers in the record. The reader pipeline enforces both and its
tests assert them. The schema's own description says this, so nobody mistakes structure for
truth.

## The provenance layer

`naijaocr_prov/` is the hash chain and the evidence bundle. It is a separate package from
`reader/`, so nothing in the extraction path imports it. It records the SHA-256 of the exact
bytes at first sight in an append-only log, captures EXIF and container metadata verbatim,
computes a 255-bit perceptual hash as a review hint, and renders one A4 evidence bundle for a
recorded image.

Each log line is one JSON object with `index`, `recorded_at`, `sha256`, `phash`, `dhash`,
`sheet_id`, `field_crop_sha256`, `prev_hash` and `entry_hash`. `entry_hash` is SHA-256 over the
canonical JSON of the entry body, and `prev_hash` is the previous entry's `entry_hash`. A
mutated, deleted, reordered or inserted entry therefore breaks verification at a known index.
The writer opens the file with `O_APPEND` under an exclusive `flock` and never rewrites bytes.
A full rewrite by someone with write access is detectable only against a head hash pinned
outside the log host, which is why every bundle prints that head.

The accept rule is a field-crop identity gate. A submitted file is a `resubmission` only when
the extracted sheet id matches the recorded sheet id and the SHA-256 of the greyscale
written-value band matches the recorded `field_crop_sha256`. The perceptual hash never accepts
anything on its own. It puts a candidate inside a review window and a human decides. The short
reason is measured, not assumed: no perceptual-hash distance separated the genuine and impostor
classes on the benchmark corpus, so the distance survives only as a window radius.

The layer needs Python 3.10 or later and `requirements-provenance.txt` (Pillow, reportlab,
pypdf). exiftool is used when present; without it the metadata capture records that the tool
was unavailable and the rest of the layer still works. numpy is optional, and a parity test
pins the pure-Python and numpy perceptual-hash paths to the same value.

    python3.12 -m pip install -r requirements-provenance.txt
    python3.12 -m naijaocr_prov ingest IMAGE --log LOG --sheet-id 024-13-04-006
    python3.12 -m naijaocr_prov match  LOG IMAGE --sheet-id 024-13-04-006
    python3.12 -m naijaocr_prov verify LOG [--expect-head INDEX:HASH]
    python3.12 -m naijaocr_prov bundle LOG IMAGE OUT.pdf

`match` returns one of four decisions. `duplicate` means the exact bytes are already recorded.
`resubmission` means the bytes are new and both identity clauses closed. `review` means the
clauses did not close but the perceptual hash puts a recorded sheet inside the review window,
so a human decides with the candidate in front of them. `new` means nothing recorded is close
enough to review.

## What an evidence bundle contains

The bundle is one A4 page generated from a recorded image and its log entry. It refuses to
render when the file on disk no longer matches the recorded SHA-256. The page carries seven
numbered blocks:

1. What was hashed: sheet id, file name, container, byte size, first-seen UTC time, log index,
   and the full SHA-256 of the exact bytes.
2. Position in the append-only log: entry count and chain status, the entry's `prev_hash` and
   `entry_hash`, the current head hash and index, and the instruction to pin the head outside
   the host.
3. Perceptual hash and nearest recorded sheet: the pHash and dHash, the nearest recorded entry,
   its distance in bits of 255, the review window, and the statement that a distance is a
   review hint only and that a link needs the sheet id plus the field-crop digest.
4. Metadata, preserved verbatim: a short summary of the stored exiftool text, the sidecar file
   name and its SHA-256, and the statement that camera time and device fields are recorded as
   found rather than trusted.
5. Extraction and review: the pipeline version, the model version, the reviewer, and the
   versioned corrections.
6. How to use the page: attach the original file unchanged, do not re-save it, quote the
   SHA-256 and the log index, recompute the SHA-256 from the file, and keep the pinned head
   hash.
7. What the evidence does and does not support: the fixed limit statement. The bundle records
   what the tool saw and in what order, and it detects inconsistency. It does not prove that an
   image was edited, by whom, or when, and it makes no accusation.

## Verifying a bundle

Three checks, in order. All three are exercised by the test suite.

1. Verify the log. `python3.12 -m naijaocr_prov verify LOG --expect-head INDEX:HASH` recomputes
   every entry hash and every metadata sidecar hash, checks the link from each `prev_hash` to
   the previous `entry_hash`, and compares the head with the pinned value. It exits 0 only when
   the report says `ok`.
2. Verify the image against the bundle. Recompute the SHA-256 of the original file and compare
   it with block 1. The bundle generator already refuses a file whose digest differs from the
   log record, and a test asserts that refusal.
3. Verify the PDF. `verify_bundle_pdf` reads the file back with pypdf and returns the page
   count, the byte size, the PDF's own SHA-256, and whether the limit statement and the SHA-256
   label are present. A valid bundle is one page and carries both.

## Tests

Eight files, sixty-four tests. `tests/test_record_schema.py` validates `fixtures/sample_record.json`
against the schema, asserts that seventeen deliberately wrong fields are rejected, and checks
that the fixture's arithmetic is self-consistent so the `checks` block cannot lie.
`tests/test_reader_extract.py` calls `reader.extract` on `fixtures/sample_sheet_stub.png` and
asserts the returned record validates, then injects a record with a bad `status` and asserts the
entry point refuses it with the schema error naming that path. `tests/test_image_budget.py`
drives the header-only pixel budget: a 20000x20000 PNG header with no pixel data is refused
before the extractor is reached, a real 1000x1160 image passes, the limits are inclusive at
exactly 40,000,000 px, a 20,001 px side is refused on the side rule alone, `Image.load` is
never called during either path, and the route answers 413 with the `image_too_large` key over
a socket. `tests/test_web_http.py` posts a multipart body to `POST /extract` over a real socket
and asserts a 200 whose body validates against the schema, a 422 when the extractor below the
route returns a record the contract refuses, a 422 naming the missing `field` when a required
property is absent, and a 200 for the unchanged fixture after that mapping.
`tests/test_web_error_keys.py` pins one key of the 422 body per test.
`tests/test_provenance_tamper.py` covers first sight, duplicate bytes, thirteen altered images,
negative controls across forty different sheets, six log-tamper cases, concurrent appends, the
sheet-id plus field-crop gate, review routing, and the evidence bundle. `tests/fixtures.py`
draws the synthetic EC8A-shaped sheets that suite uses, so no image is downloaded.

    make check
    python -m pytest -q
    python -m unittest discover -s tests

All three commands pass at this commit, `make check` naming the eight files explicitly so a
deleted file fails the run instead of shrinking it. Development dependencies are in
`requirements-dev.txt` (`pytest`, `Pillow` for the real PNGs the tests write, and the
provenance requirement set for the bundle tests). The reader and route runtime dependency is
`jsonschema`, for the record contract: the route in `web/service.py` is standard library only
(`wsgiref`, `email.parser`), and the reader parses the image header from bytes without an image
library. The provenance layer has its own requirement set in `requirements-provenance.txt`.
The tests do not need network access; `tests/test_web_http.py` and the route test in
`tests/test_image_budget.py` bind a loopback socket on an ephemeral port and close it.

Note on interpreters: this host's `python3` (3.14) does not carry the project dependencies,
while `python3.12` does. `make check` uses whichever interpreter `PYTHON` names, and the runs
recorded in `reports/t532_provenance_suite.txt` use `python3.12`. Neither system interpreter
has pytest installed here, so the pytest run in that report used pytest 9.2 from a scratch
`--target` install. The numbers reported in `REVIEW.md` name the interpreter used.

## Scope rules

The tool reports what a sheet says and whether the figures reconcile. No winner projection,
no accusation output, no silent repair of arithmetic. See plan section 3 for the invariants
and section 10 for the rules that bind every commit.

## Licence

Plan section 8 sets Apache-2.0 for code and CC-BY-4.0 for annotations. Licence files are not
in the tree yet. The repository is public at https://github.com/andalabx/ec8achecker.
