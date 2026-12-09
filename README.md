# NaijaOCR

Open reader and verification layer for Nigerian election result sheets (Form EC8A), with a
public benchmark. This repository is the monorepo. The frozen JSON record contract and the
reader's single entry point exist, backed by a stub extractor; there is no OCR, no UI and no
model call in the tree. The only HTTP surface is one route, `POST /extract`, in
`web/service.py`, which posts an image and returns the record the reader validated. It sits
behind a bearer token from `EC8A_EXTRACT_TOKEN`, and a process without that variable in its
environment refuses to start; `GET /health` is the one open route.

Source of truth for scope: `docs/NAIJAOCR_PLAN.md` in the AndaLabX agents repo.

## Layout

    reader/     extraction and pipeline code (Liskov)
    web/        web application, mobile-first at 390px (Liskov, P1)
    bench/      NaijaOCR-Bench corpus, loader, scoring (Pierce)
    model/      model cards, bake-off configs, conversion notes (Pierce)
    schema/     record.schema.json, the output contract from plan section 4
    fixtures/   hand-written records and one generated placeholder image, used by tests
    tests/      contract, entry-point and route tests
    scripts/    verification and fixture generation helpers

`bench/` and `model/` hold a README and nothing else, deliberately. `web/` holds one route
over the reader entry point and its tests: no page, no form, no JavaScript and no framework.
`reader/` holds the entry point, its stub extractor and a README stating what the stub does
not do.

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

## Tests

Five files, twenty-four tests. `tests/test_record_schema.py` validates `fixtures/sample_record.json`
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

    make check
    python -m pytest -q
    python -m unittest discover -s tests

All three commands pass at this commit, `make check` naming the six files explicitly so a
deleted file fails the run instead of shrinking it. Development dependencies are in
`requirements-dev.txt` (`pytest`, and `Pillow` for the real PNGs the tests write). The only
runtime dependency is `jsonschema`, for the record contract: the route in `web/service.py` is
standard library only (`wsgiref`, `email.parser`), and the reader parses the image header from
bytes without an image library. The tests do not need network
access; `tests/test_web_http.py` and the route test in `tests/test_image_budget.py` bind a
loopback socket on an ephemeral port and close it.

Note on interpreters: this host's `python3` is 3.14 without pytest, while `python3.12` has
pytest 9.2. Only `python3.12 -m pytest` and `python3.12 -m unittest` run the suite here; the
numbers reported in `REVIEW.md` name the interpreter used.

## Scope rules

The tool reports what a sheet says and whether the figures reconcile. No winner projection,
no accusation output, no silent repair of arithmetic. See plan section 3 for the invariants
and section 10 for the rules that bind every commit.

## Licence

Plan section 8 sets Apache-2.0 for code and CC-BY-4.0 for annotations. Licence files are not
in the tree yet. Nothing here is published, and there is no remote configured.
