T379 - EC8AChecker: refuse an image over the pixel budget before any decode
==========================================================================

Repo: /home/liskov/work/repos/naijaocr
Branch: t332-http-extract, parent commit d81c73f ("web: refuse a Content-Length below 1
at the 413 path (T374)")
Runner: make check -> python3 (3.14.9) -m unittest over five files. Pillow 13.0.0,
jsonschema 4.10.3.
Scope: local commit only. No remote is configured, nothing pushed, nothing deployed.

Result
------

`reader.extract` now reads the image header with Pillow before it calls the extractor and
refuses a file that declares more than 40,000,000 px of area or a side over 20,000 px. The
decision costs one header parse; `.load()` is never called on either path, so no pixel is
decoded to make it. The HTTP route turns the refusal into 413 with the named error key
`image_too_large` and the dimensions the header declared, which is distinct from the
upload body limit's `too_large`.

What changed
------------

reader/pipeline.py
  MAX_IMAGE_PIXELS = 40_000_000, MAX_IMAGE_SIDE = 20_000, IMAGE_TOO_LARGE =
  "image_too_large". `ImagePixelBudgetExceeded` carries width, height, pixels and
  `error_key`. `image_header_size()` opens the file with `Image.open` and reads `.size`;
  `check_pixel_budget()` applies the two limits and raises. `extract()` calls
  `check_pixel_budget(path)` after the `is_file` check and before `record = extractor(path)`
  — the line the ticket names, now the line after the guard.

reader/__init__.py
  Exports the constants, the exception and the two functions.

web/service.py
  Catches `ImagePixelBudgetExceeded` around the `reader.extract` call and answers
  "413 Content Too Large" with `error`, `message`, `width`, `height`, `pixels`,
  `max_pixels` and `max_side`. `_error` gained an optional `fields` mapping for that.
  Status codes and the temp-file cleanup are otherwise unchanged.

tests/test_image_budget.py (new, six tests)
  Header-only 20000x20000 PNG refused before the extractor; real 1000x1160 accepted;
  limits inclusive at exactly 40,000,000 px and 20,000 px; 20,001 x 10 refused on the side
  rule alone; `Image.load` never called on either path; 413 `image_too_large` over a real
  socket with the declared dimensions in the body. The 20000x20000 fixture is a real PNG
  carrying only signature, IHDR and IEND — 45 bytes, no IDAT — so a refusal cannot be an
  effect of decoding.

Makefile
  `make check` now names five files instead of four.

README.md, reader/README.md, web/README.md, requirements.txt, requirements-dev.txt
  The docs said `jsonschema` was the only runtime dependency. Pillow is now the second, so
  `requirements.txt` is new and `requirements-dev.txt` includes it. `web/service.py` itself
  is still standard library only.

One design decision worth a reviewer's attention
------------------------------------------------

`Image.MAX_IMAGE_PIXELS` is set to `None` in reader/pipeline.py. Pillow's own limit is a
heuristic inside `Image.open()`: 89,478,485 px warns, twice that raises
`DecompressionBombError`, and the raise happens before `.size` is readable. Measured on this
host before the guard existed:

    >>> Image.open(BytesIO(header_only_png(20000, 20000)))
    PIL.Image.DecompressionBombError: Image size (400000000 pixels) exceeds limit of
    178956970 pixels, could be decompression bomb DOS attack.

So leaving the heuristic on would have made the ticket's own hostile file a 500 rather than
a 413. The budget here is stricter (40M against 89.5M) and applies to every image on the way
in, so one explicit gate decides instead of two inconsistent ones. The cost is that
Pillow's heuristic is off for the whole process; nothing else in the tree decodes an image,
and `extract` is the only entry point. If a reviewer would rather keep Pillow's limit and
lose the exact dimensions in the 413, that is a small change: catch
`DecompressionBombError` and answer without width and height.

What is verified
----------------

1. `make check`, exit 0, five files, twenty-four tests:

       python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py \
           tests/test_image_budget.py tests/test_web_http.py tests/test_web_error_keys.py
       Ran 24 tests in 4.255s
       OK

   Twenty-four is six new plus eighteen that were already there (5 + 2 + 7 + 4).
   `python3.12 -m pytest -q` gives `24 passed, 17 subtests passed`.

2. The guard is load-bearing. With `check_pixel_budget(path)` deleted from `extract`, three
   of the six new tests fail:

       ERROR: test_the_route_answers_413_image_too_large_over_a_socket
       FAIL: test_header_only_20000x20000_is_rejected_before_the_extractor
             AssertionError: ImagePixelBudgetExceeded not raised
       FAIL: test_the_guard_runs_before_any_pixel_read
             AssertionError: the extractor must not be reached
       Ran 6 tests, FAILED (failures=2, errors=1)

3. The no-decode claim is testable, not asserted. With `image_header_size` changed to call
   `image.load()`, four of the six tests error with `OSError: cannot load this image` on the
   header-only fixtures (they have no IDAT to load), and a throwaway probe that runs the same
   spy against a real 1000x1160 image recorded two loads, so the committed
   `self.assertEqual([], reads)` does fail when a decode is introduced.

4. Both limits are load-bearing and inclusive.
   `>` changed to `>=` on both: `ERROR: test_the_limits_are_inclusive`,
   `ImagePixelBudgetExceeded: image header is 20000x2000: ` — exactly 40,000,000 px is
   accepted by the shipped code and refused by that edit. The side rule deleted, so only
   the area is checked: `FAIL: test_the_limits_are_inclusive`,
   `AssertionError: ImagePixelBudgetExceeded not raised` — 20,001 x 10 is 200,010 px and is
   refused on the side alone.

5. The 413 body, captured through a real socket against the development server with the
   hostile 45-byte header:

       HTTP 413 Content Too Large
       {"error": "image_too_large", "height": 20000, "max_pixels": 40000000,
        "max_side": 20000, "message": "image header is 20000x20000: 400000000 px is over
        the 40000000 px budget", "pixels": 400000000, "width": 20000}

6. No regression in the existing behaviour: a real 1000x1160 image still returns the
   fixture record, and the eighteen pre-existing tests still pass unchanged.

What is left
------------

A file Pillow cannot identify declares no pixel count, so the guard returns `None` and does
not refuse it: a text file still reaches the extractor and, with the stub, still gets a 200.
Magic-byte and content-type checks are absent, as REVIEW_T341.md records. The guard bounds a
declared size, not the bytes.

The stub still reads no pixels, so nothing in the returned record comes from the image. The
budget is a decode limit, not evidence of reading.

Not done here, by instruction: no push, no remote, no model, no deploy.
