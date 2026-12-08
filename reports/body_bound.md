T385 - EC8AChecker: the body bound is the bytes read, not the declared length
================================================================================

Repo:   /home/liskov/work/repos/naijaocr
Branch: t332-http-extract, parent d859159 ("reader: refuse an image header over the pixel
        budget before any decode (T379)")
Scope:  local commit only. Nothing pushed, nothing deployed, no remote configured.
Files:  web/service.py, tests/test_web_http.py, web/README.md, reports/body_bound.md

What was wrong
--------------
T378 measured two things at web/service.py:140 (now :211). The 20 MiB cap was a comparison
against the `Content-Length` header and was never reconciled with the bytes that arrived, and
every framing that hands the route a prefix of the body got a 200 built from that prefix.

The route read `environ["wsgi.input"].read(length)` and compared the result only to `length`,
so the one reconciliation it did was "did the server deliver the bytes the header promised".
Nothing checked that the body ended where the *multipart message* ended. `email.parser`
accepts a body with no closing `--<boundary>--`, hands back the part it saw, and the route
wrote that fragment to a temp file and answered 200. The audit's repro was a 7 KiB body sent
with `Content-Length: 100`: 200 OK and a 12-byte "image".

The cap had the same shape. It was a header comparison at :140, and the read that followed
could only be as bounded as whoever set `CONTENT_LENGTH`. A server that de-frames a chunked
request and sets `wsgi.input_terminated` supplies no `CONTENT_LENGTH` at all, and there the
route had no bound to apply: it answered 411 and read nothing, or - under a front end that
did pass a length - read exactly what the header claimed.

Observed on the parent commit d859159, before the change
--------------------------------------------------------
Raw requests to a `wsgiref` instance built by `make_app()`, one socket per request, the
fixture body (7117 bytes, 111 of them part header). `sock.shutdown(SHUT_WR)` after the write
so a short body is an EOF and not a wait.

    honest Content-Length                        -> HTTP/1.0 200 OK            error=record          body=1122B
    CL 100 over the full body                    -> HTTP/1.0 400 Bad Request   error=empty_image     body=58B
    CL 119 over the full body                    -> HTTP/1.0 200 OK            error=record          body=1122B
    CL head+12 over the full body                -> HTTP/1.0 200 OK            error=record          body=1122B
    CL larger than the body                      -> HTTP/1.0 400 Bad Request   error=short_body      body=70B
    Transfer-Encoding: chunked with CL 1781      -> HTTP/1.0 200 OK            error=record          body=1122B
    duplicate CL, 1781 then full                 -> HTTP/1.0 200 OK            error=record          body=1122B
    no Content-Length                            -> HTTP/1.0 411 Length Required error=length_required body=69B

Three framing paths answered 200 on a body they had only read a prefix of: a small
`Content-Length`, `Transfer-Encoding` with a `Content-Length`, and a duplicated
`Content-Length`. The 100-byte row is 400 `empty_image` only because that cut falls inside
the part header and leaves a zero-byte payload; the audit's 12-byte payload is the 119 and
123 rows.

The change, web/service.py
--------------------------
Two properties, and the code that carries each.

1. The cap is a stop condition on bytes counted while reading, `_read_body` at :76.

       def _read_body(stream, length):
           if length is None:
               wanted, limit = MAX_UPLOAD_BYTES + 1, MAX_UPLOAD_BYTES
           else:
               wanted, limit = min(length, MAX_UPLOAD_BYTES), min(length, MAX_UPLOAD_BYTES)
           chunks = []
           received = 0
           while received < wanted:
               chunk = stream.read(min(READ_CHUNK_BYTES, wanted - received))
               if not chunk:
                   break
               chunks.append(chunk)
               received += len(chunk)
           return b"".join(chunks), received > limit

   `limit` is 20 MiB when no length is declared, and the read asks for one byte past it, so
   `received > limit` is a fact about the stream and not about a header. With a declared
   length the read stops at that length and never asks for a byte more: asking would block
   on an honest client that has already sent everything it promised. The chunk size is
   64 KiB, so the route never allocates a body it has not received.

   The gate at :199 now uses the declared length only as a boundary, and accepts a request
   with no `CONTENT_LENGTH` when the server signals `wsgi.input_terminated`:

       declared = environ.get("CONTENT_LENGTH", "")
       if environ.get("wsgi.input_terminated") and not declared:
           length = None
       else:
           ... int(declared) -> 411, range -> 413 as before ...

   Absent `Content-Length` without that signal is still 411 `length_required`, which is what
   `wsgiref` produces and what the README documents.

2. The body has to end where the message ends, `_is_complete` at :114.

       boundary = message.get_boundary()
       if not message.is_multipart() or not boundary:
           return False
       delimiter = b"--" + boundary.encode("latin-1") + b"--"
       return body.startswith(delimiter) or (b"\r\n" + delimiter) in body

   The route answers 400 `truncated_body` when this is false (:247), before any part bytes
   are written to a temp file. This is the check that catches every framing that leaves
   bytes behind, and it is why the truncation case is now 400 on all three paths that used
   to be 200.

   `message.defects` was tried first and is not enough: `CloseBoundaryNotFoundDefect` is
   reported for a body cut inside the part, but a body missing only its final CRLF reports
   no defect at all, and the payload is returned in full. Presence of the delimiter, on a
   line, is the property that matters. It is checked against the raw body before the parse,
   so image bytes containing the sequence cannot satisfy it unless they follow a CRLF and
   spell the boundary the client declared.

`short_body` keeps its key and gains the counts:
`"body shorter than the declared {length} bytes: got {len(body)}"`.

Observed after the change, same probe
-------------------------------------
    honest Content-Length                        -> HTTP/1.0 200 OK            error=record          body=1122B
    CL 100 over the full body                    -> HTTP/1.0 400 Bad Request   error=truncated_body  body=89B
    CL 119 over the full body                    -> HTTP/1.0 400 Bad Request   error=truncated_body  body=89B
    CL head+12 over the full body                -> HTTP/1.0 400 Bad Request   error=truncated_body  body=89B
    CL larger than the body                      -> HTTP/1.0 400 Bad Request   error=short_body      body=89B
    Transfer-Encoding: chunked with CL 1781      -> HTTP/1.0 400 Bad Request   error=truncated_body  body=89B
    duplicate CL, 1781 then full                 -> HTTP/1.0 400 Bad Request   error=truncated_body  body=89B
    no Content-Length                            -> HTTP/1.0 411 Length Required error=length_required body=69B

Untouched branches, checked by hand after the change: a complete body with an empty part is
still 400 `empty_image`, a complete body with no `image` file part is still 400
`no_image_part`, and a complete body of four bytes is still 200 (T378-F6, out of scope). A
body that is not multipart at all, under a multipart content type, is now 400
`truncated_body` instead of 400 `no_image_part`: same status, and the new key is the true
one, because such a body has no boundary and never had one.

Tests, tests/test_web_http.py
-----------------------------
Five tests added, one class, `BodyBoundaryTest`. `make check` already names this file, so no
Makefile change was needed.

  test_body_truncated_by_a_small_content_length_is_400
      the T378 repro, as five cuts of the same body: `Content-Length` 100, head+4, head+12,
      head+200 and 4096 over the full 7117-byte upload. Each must be 400 `truncated_body`
      with a body of exactly {"error", "message"} and no record. Pre-fix the four cuts past
      the part header were 200.
  test_body_shorter_than_the_declared_length_is_400_with_the_counts
      declares 500 bytes more than it sends and half-closes; 400 `short_body`, and the
      message names both the declared length and the bytes received.
  test_terminated_stream_over_the_cap_is_413_on_bytes_read
      the WSGI callable called in-process with `wsgi.input_terminated`, no `CONTENT_LENGTH`,
      and 20 MiB + 5 bytes available. 413 `too_large`, the stream handed out exactly
      20 MiB + 1 bytes, 4 bytes were never read. This is the claim "the cap is on bytes
      read" in one assertion pair: no header was in play, and the read stopped at the cap.
  test_terminated_stream_within_the_cap_is_200
      the same path with a complete body answers 200 and the fixture record, so the new
      framing support does not refuse legal uploads.
  test_terminated_stream_truncated_is_400
      a truncated body on that path is 400 `truncated_body`, so the reconciliation does not
      depend on `Content-Length` being present.

The in-process call is only used for the terminated-stream cases, because `wsgiref` never
sets `wsgi.input_terminated` and never omits `CONTENT_LENGTH` without answering 411. Every
other test still goes over a real socket.

`CountingStream` in the test file is the `wsgi.input` for those calls: `read(n)` hands out at
most n bytes, `offset` is what the app consumed, `left` is what it never asked for.

Red, then green
---------------
New tests against the parent commit's service.py (whole file, so the existing seven are in
the run too):

    $ python3 -m unittest tests.test_web_http -v
    FAIL: ...test_body_shorter_than_the_declared_length_is_400_with_the_counts
    AssertionError: '7625' not found in 'body shorter than Content-Length'
    FAIL: ...test_body_truncated_by_a_small_content_length_is_400 (declared=100)
    AssertionError: 400 != 200
    FAIL: ... (declared=119)   AssertionError: 400 != 200
    FAIL: ... (declared=127)   AssertionError: 400 != 200
    FAIL: ... (declared=315)   AssertionError: 400 != 200
    FAIL: ... (declared=4096)  AssertionError: 400 != 200
    FAIL: ...test_terminated_stream_over_the_cap_is_413_on_bytes_read  413 != 411
    FAIL: ...test_terminated_stream_truncated_is_400                   400 != 411
    FAIL: ...test_terminated_stream_within_the_cap_is_200              200 != 411
    Ran 12 tests in 4.746s
    FAILED (failures=9)

The 200s are the defect itself, not a test artefact: the same five cuts answer 200 in the
wire probe above. With the change in place:

    $ python3 -m unittest tests.test_web_http -v
    Ran 12 tests in 4.252s
    OK

    $ make check
    python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py \
        tests/test_image_budget.py tests/test_web_http.py tests/test_web_error_keys.py
    Ran 29 tests in 3.849s
    OK
    exit code: 0

29 is the parent's 24 plus the 5 added here; test_web_http.py alone now holds 12. The
`ResourceWarning: Implicitly cleaning up <HTTPError 422 …>` that Python 3.14 prints in this
run is the pre-existing `post()` helper not closing an error response; it is on the parent
commit too and is not touched here.

What the cap still does not bound
---------------------------------
The cap now bounds the bytes the route reads and holds. It does not bound the multipart
parser's copies, and the ticket's 243.5 MiB figure is unchanged by this change. Measured the
same way for both sides - one admitted 20 MiB upload through the WSGI callable, tracemalloc
peak and RSS in a fresh process:

    before d859159   status 200  served 20971520  tracemalloc peak 223.6 MiB  rss 70.1 -> 283.0 MiB
    after  T385      status 200  served 20971520  tracemalloc peak 243.6 MiB  rss 70.0 -> 308.2 MiB

The 20 MiB difference is the chunk list, which the single `read(length)` did not have; the
rest is `_parse_multipart` concatenating the MIME header and the body, `parsebytes` copying
again, and `get_payload(decode=True)` copying the part a third time. Bounding that means
writing the body to the temp file as it arrives and parsing the multipart framing
incrementally, which removes two of the copies and changes how the reader receives bytes.
That is T378-F2's second half and is not in this ticket; `web/README.md` states the bound
this route does and does not give.

What did not change
-------------------
`schema/record.schema.json`, `reader/`, `Makefile`, `fixtures/`, `requirements*.txt` are
untouched. No dependency was added. `Transfer-Encoding` is still not examined, so a chunked
request without a `Content-Length` is still 411 under `wsgiref` and T378-F3 is still open; the
difference is that a `Transfer-Encoding` request that also carries a `Content-Length` now
gets 400 `truncated_body` instead of 200 on its prefix. Duplicate `Content-Length` still
takes the first value (T378-F4), and `int()` still accepts `1_000` and `+100` (T378-F5); both
are now 400 on a body that does not end at the close delimiter, and neither is fixed as a
header check here.

Evidence files
--------------
    /home/liskov/work/artifacts/T383/body_bound.md    this report
    /home/liskov/work/artifacts/T383/red_prefix.log   the 9 failures on the parent commit
    /home/liskov/work/artifacts/T383/green_http.log   test_web_http.py, 12 OK
    /home/liskov/work/artifacts/T383/make_check.log   make check, 29 OK, exit 0
    /home/liskov/work/artifacts/T383/wire_before.log  the probe on d859159
    /home/liskov/work/artifacts/T383/wire_after.log   the probe on this commit

Probes: /home/liskov/.hermes/cache/scratch/t385_wire.py (raw sockets, one server per
request) and /home/liskov/.hermes/cache/scratch/t385_mem.py (one in-process call, tracemalloc
plus RSS). Both were run with CPython 3.14.9, the interpreter the tree uses.

Governance
----------
All requests went to loopback instances of this repository's own `make_app()` on ephemeral
ports. No external host was contacted, nothing was installed, and no credential was used.
