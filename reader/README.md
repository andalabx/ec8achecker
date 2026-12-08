# reader/

Extraction and pipeline code for a single sheet: image in, record out.

## What belongs here

The pipeline that turns one photographed Form EC8A into a record conforming to
`schema/record.schema.json`. That covers layout detection, row crops, recognition, the
two-pass agreement step, the arithmetic checks, and the mapping from raw detections to the
frozen record shape.

## What is deliberately not here yet

Nothing. This directory is empty apart from this README. There is no ingestion code, no
upload handler, no OCR call, and no dependency on a model runtime. Those arrive in P0 after
the contract is reviewed and the corpus plan is settled.

## Rules that apply when code lands here

Every number in an output record carries a confidence, a pixel bounding box, and the
`image_sha256` of the bytes it came from. A row that cannot be read becomes an `unread_rows`
entry, never a guess. Arithmetic failures are reported in `checks` and reflected in `status`;
they are never repaired. Two independent extraction passes run per sheet and disagreement
routes to a human queue.

## Owner

Liskov.
