# reader/

Extraction and pipeline code for a single sheet: image in, record out.

## Entry point

`reader.extract(image_path)` in `reader/pipeline.py` is the one way in. It takes the path of
one image, hands it to an extractor, and returns a record only if that record satisfies
`schema/record.schema.json`. A record that breaks the contract raises
`jsonschema.exceptions.ValidationError` carrying the failing key path; it is never coerced,
repaired, or returned partly checked. A path that is not an existing file raises
`FileNotFoundError`.

    python3.12 -c "from reader import extract; print(extract('fixtures/sample_sheet_stub.png')['sheet_id'])"

The extractor is a keyword-only seam, `extract(image_path, *, extractor=stub_extract)`. An
extractor takes a `Path` and returns a record-shaped mapping. It does not validate, because
`extract` validates in exactly one place.

## The pixel budget

Before the extractor is called, `extract` runs `check_pixel_budget(path)`. It reads at most
1 MiB of the file and parses the header from those bytes — the first `IHDR` chunk of a PNG, the
first `SOFn` frame header of a JPEG — so the decision costs one bounded read and no decode. The
limits are 40,000,000 px of area and 20,000 px per side, both inclusive; a header outside either
raises `ImagePixelBudgetExceeded` carrying `width`, `height`, `pixels` and
`error_key = "image_too_large"`. A 1 x 40,000,000 strip is inside the area budget and is still
refused, which is what the side limit is for.

Nothing here asks Pillow, or any image library, what the file is. That is deliberate: Pillow
10.2 does not identify a JPEG that carries only its frame header — the fixture
`fixtures/hostile/jpeg_30000x30000_header.jpg` — while 13 does, so a guard built on
`Image.open()` silently stopped refusing those bytes on 10.2 and passed them to the extractor
(T413). Parsing `SOFn` and `IHDR` gives the same answer on both versions.

A body with neither header — no PNG or JPEG signature, a truncated header, a `SOFn` past the
1 MiB read window — has no dimensions to compare, so it is refused with
`ImageHeaderUnreadable` (`error_key = "image_unreadable"`, a 415 at the route). It is never
passed to an extractor: an unparseable body is not a sheet. Only PNG and JPEG headers are
parsed; another container is refused at this layer rather than admitted unmeasured.

## The stub, and what it does not do

`stub_extract` reads no pixels and returns `fixtures/sample_record.json` unchanged. Every
number, box, confidence and the `image_sha256` in the returned record therefore come from that
fixture, not from the image passed in. The fixture's `image_sha256` is
`9f2c1d0b...f7e6d5c4`, while `fixtures/sample_sheet_stub.png` hashes to
`9cba4930...bb17a3f9`. So the traceability rule below is not met by this code, and nothing here
should be read as if it were. It is met when a real extractor lands.

`fixtures/sample_sheet_stub.png` is a generated placeholder, 826x1169, white with rule bars and
no numbers, rebuilt deterministically by `scripts/make_fixture_image.py`. It is not a photograph
of a result sheet.

## What is deliberately not here yet

Layout detection, row crops, recognition, the two-pass agreement step, the arithmetic checks,
and any model call. The stub returns a record already in contract shape, so the stages that
produce such a record are absent rather than faked. No upload handler and no server either.

## Rules that apply when code lands here

Every number in an output record carries a confidence, a pixel bounding box, and the
`image_sha256` of the bytes it came from. A row that cannot be read becomes an `unread_rows`
entry, never a guess. Arithmetic failures are reported in `checks` and reflected in `status`;
they are never repaired. Two independent extraction passes run per sheet and disagreement
routes to a human queue.

## Owner

Liskov.
