T389 - EC8AChecker: the admitted body is streamed to a temp file under the cap
================================================================================
Date:   8 December 2026
Repo:   /home/liskov/work/repos/naijaocr
Branch: t389-stream-body, change commit 44d57a9 (parent c237047, "web: bound the body on
        bytes read and require the multipart close delimiter (T385)")
Scope:  local commit only. Nothing pushed, nothing deployed, no remote configured.

Result
------
The route no longer holds the request body. `wsgi.input` is copied into a temp file in
64 KiB chunks while a running total is kept, the spool is never written past
`MAX_UPLOAD_BYTES`, and the bytes of the `image` part are scanned out of that file straight
into the file `reader.extract` is given. One admitted 20 MiB upload now peaks at 5.7 MiB of
traced heap on the first call and 0.5 MiB on the second, against 243.6 MiB before, and
leaves the process RSS at its starting value. `make check` is 35 tests, OK, exit 0.

Evidence
--------
Memory, one admitted 20 MiB upload through the WSGI callable, fresh process per run, three
runs each side, body built before tracemalloc starts so the client side is untraced:

    before c237047   tracemalloc peak  243.6 MiB  243.6 MiB  243.6 MiB
                     rss hwm  69.6 -> 318.0 MiB, 69.9 -> 318.5, 70.1 -> 318.6
    after  t389      tracemalloc peak first call   5.7 MiB  5.7 MiB  5.7 MiB
                     tracemalloc peak second call  0.5 MiB  0.5 MiB  0.5 MiB
                     rss hwm  69.9 -> 69.9 MiB, 70.1 -> 70.1, 70.1 -> 70.1

The 5.7 MiB first-call figure is not the body: it is `reader`'s first-use imports
(`importlib` frames account for 2.1 MiB of it in a `snapshot().statistics("lineno")` run).
The second call is the route alone. T378 measured 243.5 MiB for the same shape of request
and this run of the parent measures 243.6 MiB, so the two agree.

Wire framing, the T385 probe re-run on both sides, byte-identical output (diff empty):

    honest Content-Length                        -> 200 OK            error=record
    CL 100 over the full body                    -> 400 Bad Request   error=truncated_body
    CL 119 over the full body                    -> 400 Bad Request   error=truncated_body
    CL head+12 over the full body                -> 400 Bad Request   error=truncated_body
    CL larger than the body                      -> 400 Bad Request   error=short_body
    Transfer-Encoding: chunked with CL 1781      -> 400 Bad Request   error=truncated_body
    duplicate CL, 1781 then full                 -> 400 Bad Request   error=truncated_body
    no Content-Length                            -> 411 Length Required error=length_required

Refusals that are not about the cap, in-process on both sides, identical:

    no image part, one text field        -> 400 no_image_part
    image field, no filename             -> 400 no_image_part
    image file part, empty payload       -> 400 empty_image
    payload that is 4 bytes              -> 200 record
    not multipart at all                 -> 400 truncated_body
    no boundary parameter                -> 400 truncated_body

Tests:

    $ python3 -m unittest tests.test_web_http -v
    Ran 18 tests in 2.629s
    OK

    $ make check
    Ran 35 tests in 5.601s
    OK
    exit 0

What was wrong
--------------
T385 made the cap a fact about bytes counted as they arrived. It did not change where the
body lived. `_read_body` joined its chunks into one `bytes`, `_parse_multipart` built
`header + body` as a second, `BytesParser.parsebytes` copied that into the message, and
`get_payload(decode=True)` copied the part a third time. Every admitted upload therefore
existed in this process at least three times over, and the largest legal one put 243.6 MiB
on a heap that started at 70 MiB.

The change, web/service.py
--------------------------
    _spool_body(stream, length, spool)          read the body, count it, write it out
    _stream_until(source, needle, sink)         forward scan with one chunk of look-behind
    _read_part_headers(source)                  one part header block, cap 64 KiB
    _copy_image_part(spool, boundary, handle)   walk the message, cut out the image part
    _boundary_of(content_type)                  the boundary, from the header alone

1. The cap is a stop condition on what is written, not on what is buffered. `_spool_body`
   keeps `limit` and `wanted` apart: with no declared length the read asks for one byte past
   `MAX_UPLOAD_BYTES` so that "the body continues" is observed, but `keep = min(len(chunk),
   limit - start)` means that byte is counted and never stored. The spool file's size is
   therefore `<= MAX_UPLOAD_BYTES` for every request that gets as far as the write, which is
   what the ticket asks for and what `test_the_spool_never_passes_the_cap` pins. With a
   declared length the read stops at that length, as before, because asking for more would
   block a client that has sent everything it promised.

2. The body is parsed where it lies. `_copy_image_part` opens the spool, finds the first
   delimiter at the start of a line, reads each part's header block, and for the part named
   `image` with a filename streams the payload into the reader's file until the next
   `\r\n--<boundary>`. `_stream_until` holds one 64 KiB chunk plus `len(needle) - 1` bytes
   and writes everything else through, so the peak is a chunk and not a body. Parts before
   the image and parts after it are scanned with a sink that drops them, so the close
   delimiter is still required of the whole message and T385's `truncated_body` rule is
   unchanged; that rule is now enforced by the scan rather than by searching the body for
   the delimiter after the parse.

3. Header parsing stays in `email`. Each part's header block, and only that block, goes
   through `BytesParser`, so `get_filename()` and the `name` parameter read quoted filenames
   exactly as before. `Content-Transfer-Encoding: base64` and `quoted-printable` are decoded
   as the payload streams: base64 in whole four-byte groups after whitespace is dropped,
   quoted-printable one complete line at a time, which is the unit `quopri` decodes. A
   payload that is not valid base64 is written through as it arrived, which is what the
   lenient `email` decoder did with the characters it could not use.

4. Two temp files, both removed on every path, including the 413 and 400 ones:
   `naijaocr-body-*.multipart` for the spool and `naijaocr-upload-*.img` for the part. The
   refusal path returns through the same `finally` blocks as the accepted one, and
   `test_the_temp_files_are_removed_on_the_refused_path` compares the `naijaocr-*` names in
   the temp directory before and after an over-cap request.

Tests, tests/test_web_http.py
-----------------------------
Six tests added, one class, `StreamedBodyTest`, numbered thirteenth to eighteenth in the
module docstring.

  test_one_admitted_20_mib_body_is_not_held_in_memory
      one 20 MiB upload, exactly at the cap, through the WSGI callable with `tracemalloc`
      running: 200, the fixture record, the file the extractor was handed hashes to the
      payload posted, and the traced peak is under 16 MiB. On the parent this assertion is
      `234417081 not less than 16777216`, which is the defect in one line.
  test_the_spool_never_passes_the_cap
      `_spool_body` called directly with 20 MiB + 5 and no declared length: the file is
      exactly 20 MiB, `received` is 20 MiB + 1, `over_cap` is true, 4 bytes are left unread.
  test_the_image_part_reaches_the_reader_byte_exact
      a payload that contains `\r\n------T341boundar\r\n` (one byte short of the delimiter),
      every byte value, and two bare `--` lines: the reader receives all of it and nothing
      else.
  test_a_part_before_the_image_is_skipped
      a text field part before the image part; the image is the bytes the reader gets.
  test_a_base64_part_decodes_to_the_same_bytes
      the fixture image encoded with `base64.encodebytes` decodes back to the same sha256,
      so the streaming path keeps the `get_payload(decode=True)` behaviour.
  test_the_temp_files_are_removed_on_the_refused_path
      a terminated stream of 20 MiB + 5 is 413 `too_large` after 20 MiB + 1 bytes and leaves
      no `naijaocr-*` file behind.

Red, then green. The new file run against the parent commit's service.py:

    $ python3 -m unittest tests.test_web_http.StreamedBodyTest -v
    FAIL: ...test_one_admitted_20_mib_body_is_not_held_in_memory
    AssertionError: 234417081 not less than 16777216
    ERROR: ...test_the_spool_never_passes_the_cap
    AttributeError: module 'web.service' has no attribute '_spool_body'
    Ran 6 tests in 1.061s
    FAILED (failures=1, errors=1)

The other four pass on both sides by design: they are the parity guards for the bytes the
reader receives, the skipped part, base64 and temp-file cleanup, and they are meant to be
green before and after. The two claims this ticket makes, memory and the hard ceiling, are
the two that are red on the parent.

What did not change
-------------------
`schema/record.schema.json`, `reader/`, `Makefile`, `fixtures/`, `requirements*.txt`,
`bench/` are untouched. No dependency was added. `Transfer-Encoding` is still not examined,
so a chunked request without a `Content-Length` is still 411 under `wsgiref` (T378-F3);
duplicate `Content-Length` still takes the first value (F4); `int()` still accepts `1_000`
and `+100` (F5); a complete body with a four-byte payload is still 200 (F6). The 422 body,
the pixel budget 413 and the `too_large` gate on a declared length are the same code.

What the streaming parse does not do
------------------------------------
It is a scanner for this route's shape of multipart, not a general MIME parser. It handles
one level of parts, binary, base64 and quoted-printable payloads, a preamble before the
first delimiter, an epilogue after the close delimiter (skipped, not validated), and a part
header block up to 64 KiB. Past that block it refuses with 400 `truncated_body`, because
bytes that do not frame as a part are not a message this route can read; the key is the
existing one and no new error key was added. Nested multipart parts, `x-uuencode` and the
other `email` transfer encodings are not decoded: such a part would be written through as
it arrived. None of these shapes appears in the route's documented use, and a payload that
is not an image is refused or ignored downstream exactly as before.

The cost of the change is disk. Two files of up to 20 MiB each are written and removed per
in-flight upload, and the body is read off disk once after it is written. They go where
`tempfile.gettempdir()` points, which in this environment is a directory on ext4 and not a
tmpfs, so the bytes leave this process: the kernel page cache may hold copies, but they are
not charged to the route's RSS and are reclaimable. The heap cost is now the chunk. A route
that wanted to avoid the second file would have to parse the multipart framing straight off
`wsgi.input`; that is a different change and is not in this ticket.

What remains
------------
Nothing in this ticket. The open items T378 recorded outside the cap are unchanged and
listed above. Nothing was pushed; the branch is local, on a repository with no remote.

Blockers
--------
None.

Evidence files
--------------
    /home/liskov/work/artifacts/T388/stream_body.md        this report
    /home/liskov/work/artifacts/T388/mem_before.log        parent, 3 runs, tracemalloc and VmHWM
    /home/liskov/work/artifacts/T388/mem_after.log         this branch, 3 runs
    /home/liskov/work/artifacts/T388/red_streamed_tests.log  the 6 new tests on the parent
    /home/liskov/work/artifacts/T388/green_http.log        tests.test_web_http, 18 OK
    /home/liskov/work/artifacts/T388/make_check.log        make check, 35 OK, exit 0
    /home/liskov/work/artifacts/T388/wire_before.log       T385 framing probe on the parent
    /home/liskov/work/artifacts/T388/wire_after.log        the same probe on this branch
    /home/liskov/work/artifacts/T388/edge_before.log       the non-cap refusals on the parent
    /home/liskov/work/artifacts/T388/edge_after.log        the same on this branch

Probes: /home/liskov/.hermes/cache/scratch/t389_mem.py (tracemalloc plus `/proc/self/status`
VmHWM, two calls per process), t389_edges.py (the non-cap refusals) and t385_wire.py (raw
sockets, one server per request). All ran under CPython 3.14.9, the interpreter the tree
uses.

Governance
----------
Every request went to an in-process WSGI callable or a loopback `wsgiref` instance of this
repository's own `make_app()` on an ephemeral port. No external host was contacted, nothing
was installed, and no credential was used.
