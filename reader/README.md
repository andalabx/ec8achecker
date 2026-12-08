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
