# T456 - the multipart part-header block is bounded at 64 KiB in bytes counted

Repo: /home/liskov/work/repos/naijaocr
Branch: t447-waitress, HEAD e0e69ef before this commit
Ticket: T456. T449's HOST_RUNBOOK recorded the gap and did not fix it.
Date: 2026-12-09 01:40 UTC
Scope: one local repository. No push, no deploy, no external system contacted. No commit of
anything outside this ticket.

## Result

The part-header cap now holds. `_read_part_headers` counts the bytes of the block as it takes
them and refuses the first byte past `MAX_PART_HEADER_BYTES` (65,536) with 413 `too_large`. A
70,087 B header block, which T449 measured as admitted with a 200 and the fixture record, is
now 413 `too_large`. The new test is red on the unmodified t447-waitress tree (exit 1) and green
after the fix (exit 0). `make check` goes from exit 2 to exit 0 with 38 tests.

## What was wrong

The old check was a comparison against the read buffer, made only when the terminator was not in
it:

    if len(reader.buffer) > MAX_PART_HEADER_BYTES:
        raise _truncated()
    if not reader.fill():
        return None

`_BoundedReader.fill` reads at most `READ_CHUNK_BYTES` (65,536), so the buffer holds at most one
chunk at the moment the comparison runs. 65,536 is not greater than 65,536, so the comparison
passes, the second fill lands, the `\r\n\r\n` at offset 70,087 is found inside the two chunks
that are then in the buffer, and the header is returned without any comparison having been made
against the block. The block that can be admitted this way runs to 131,068 B, one read chunk over
the cap less the four-byte terminator: 70,087 B passes, 131,068 B passes, and 131,069 B is
refused, so only the luck of where the terminator landed kept the cap from being blown by a
factor of two. The cap was a property of the buffer, not of the block, and the block is the
thing it was meant to bound.

The refusal was also the wrong one. `_truncated()` is 400 `truncated_body`, the key for a body
that stops before its close delimiter, so a client could not tell an oversized header from a
truncated body.

## What changed

web/service.py

1. `_read_part_headers` accumulates the block into a local `bytearray` and checks
   `len(header) + len(block) > MAX_PART_HEADER_BYTES` before any byte is kept, on both exits:
   the one where the terminator is already in the buffer, and the one where the buffer is
   drained to its last three bytes (the terminator can straddle a chunk boundary). The bytes this
   function holds therefore never pass the cap, whatever fill the terminator arrives in, and
   the refusal happens at the byte that passes it.
2. `_part_header_too_large()` is the refusal: 413 `Content Too Large` with the key `too_large`
   and the message `multipart part header block exceeds 65536 bytes`. It is the same key and
   status the 20 MiB body cap uses, and the README now documents it for this case.
3. `_truncated()` no longer lists the oversized header block. Its docstring names
   `_part_header_too_large` instead, so the two facts stay apart in the code that answers them.
4. The `MAX_PART_HEADER_BYTES` comment and the module docstring say the ceiling is on the block
   as counted and that the answer is 413 `too_large`.

web/README.md: the 413 `too_large` paragraph names the part header block as one of its cases.

deploy/HOST_RUNBOOK.md: the size table row for the part header block now reads 65,536 B per
block, counted as the block is read, answered 413 `too_large`, verified by this ticket. The
"Two honest defects" note drops the part-header bullet to a closed entry and keeps the
wall-clock deadline bullet, which is still open.

tests/test_web_http.py: one test, `PartHeaderBoundTest.test_a_70087_byte_part_header_block_is_413_too_large`.
It builds a header block of exactly 70,087 bytes (`Content-Disposition`, `Content-Type`, and one
long `X-Pad` line), wraps it with the fixture image in a `multipart/form-data` body, posts it to
a live `wsgiref` instance on an ephemeral port through `http.client`, and asserts 413, the key
`too_large`, the cap in the message, and no record in the body. The module docstring gains the
paragraph that numbers it nineteenth.

## Red, then green

Red is the new test against the tree as it was at e0e69ef. web/service.py was restored from
`git show HEAD:web/service.py` for the run (sha256
ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748), and the file was then
restored to the fixed version (sha256
97d737979ea5643ba3f603f63fea8dad4aba67499f001ec7d6618129945871b8).

    $ python3 -m unittest tests.test_web_http.PartHeaderBoundTest -v
    FAIL
    AssertionError: 413 != 200
    Ran 1 test in 0.029s
    FAILED (failures=1)
    exit status 1

    $ make check
    Ran 38 tests in 5.911s
    FAILED (failures=1)
    make: *** [Makefile:22: check] Error 1
    exit status 2

The 200 is the gap itself: the route answered a 70,087 B header block with the fixture record.
The wsgiref access line from the first red run says the same thing from the server side:

    127.0.0.1 - - [09/Dec/2026 02:38:17] "POST /extract HTTP/1.1" 200 1122

Green, same test and same tree with the fix in web/service.py:

    $ python3 -m unittest tests.test_web_http.PartHeaderBoundTest -v
    ... "POST /extract HTTP/1.1" 413 84
    Ran 1 test in 0.009s
    OK
    exit status 0

    $ make check
    Ran 38 tests in 7.814s
    OK
    exit status 0

The 84-byte 413 body is `{"error": "too_large", "message": "multipart part header block exceeds
65536 bytes"}` and nothing else, which is what the test asserts.

## The ceiling, measured either side of it

A probe at /home/liskov/.hermes/cache/scratch/t456_probe.py calls the WSGI callable in process
with the same body shape per size, then calls `_read_part_headers` directly on a bare block.

    MAX_PART_HEADER_BYTES = 65536
    route, one multipart body per header block size:
      block    1000 B: 200 record
      block   65535 B: 200 record
      block   65536 B: 200 record
      block   65537 B: 413 too_large
      block   70087 B: 413 too_large
      block  131071 B: 413 too_large
      block  200087 B: 413 too_large
    parser, a bare header block on its own:
      block   65536 B: returned 65536 B
      block   65537 B: 413 Content Too Large too_large: multipart part header block exceeds 65536 bytes
      block   70087 B: 413 Content Too Large too_large: multipart part header block exceeds 65536 bytes

The boundary is inclusive at the cap: 65,536 B is a block this route carries and 65,537 B is
not. 131,068 B was the largest block the old check admitted, measured against the HEAD copy of
`_read_part_headers` on this tree: 131,068 B returned the block and 131,069 B was 400
`truncated_body`. Both are refused now, so the answer no longer depends on where the terminator
lands. The 200,087 B case that T449 recorded as 400 `truncated_body` is 413 `too_large` now.

## What is verified

The test fails on the unmodified tree with `413 != 200` and passes after the fix, both run
through `python3` (CPython 3.14.9, jsonschema 4.26.0, Pillow 13.0.0), which is the Makefile's
default interpreter here. `make check` is red at exit 2 and green at exit 0 across 38 tests in
the seven contract files the Makefile names. The sizes in the table above are printed by the
probe, not inferred.

## What is not verified

I did not run the suite under python3.12 or under `make check-matrix`. The change is
version-free (a `bytearray`, a slice, and one comparison), and the 38-test default run is the
ticket's stated check, so I left the matrix out and am not claiming it. I did not run a request
through waitress for this case: the red and green runs are `wsgiref` and the in-process callable.
The T449 transcript §5c measured the same 70,087 B block as admitted through waitress, and the
route code that answers it is the same code on both servers, but the exact status line from
waitress on this tree is not in this file.

reports/stream_body.md still says an over-cap header block is 400 `truncated_body`. That is a
T389 record of what the scanner did when it landed, and I left it as a record rather than
rewriting history. The live documents, web/README.md and deploy/HOST_RUNBOOK.md, carry the
current answer.

## What is left

The wall-clock request deadline in HOST_RUNBOOK section 6 is still open: waitress 3.0.2 and the
route have none. The T378 findings that T389 and T449 did not close are unchanged and are listed
in reports/stream_body.md: Transfer-Encoding is not examined, duplicate `Content-Length` takes
the first value, `int()` accepts `1_000` and `+100`.

## Governance

Local commit only, on t447-waitress. No push, no deploy, no network target, no credential used.
Every request in this work went to a loopback `wsgiref` server built by `make_app()` or to the
callable directly.
