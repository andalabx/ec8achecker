T393 - EC8AChecker: the multipart payload is scanned in one pass, with no copy of the body
==========================================================================================
Date:   8 December 2026
Repo:   /home/liskov/work/repos/naijaocr
Branch: t389-stream-body, change commit on top of 4cbbc15 ("REVIEW_T389: record the
        streamed body, its measurements and what it does not parse")
Scope:  local commit only. Nothing pushed, nothing deployed, no remote configured.

Result
------
The route reads `wsgi.input` once. That single read counts the bytes against
`MAX_UPLOAD_BYTES`, scans the multipart framing and writes the `image` part's bytes straight
into the file `reader.extract` is given. The spool file is gone: there is no longer a
body -> spool -> scan round trip, so an admitted upload costs one temp file instead of two
and one disk pass instead of two. One admitted 20 MiB upload peaks at 0.33 MiB of traced heap
on a warm process and 5.59 MiB on the first call (all of that is `reader`'s imports), and
adds 0.00 MiB to the serving process's high-water mark on a real socket. `make check` is 35
tests, OK, exit 0. A differential run against the spooled implementation is 208 request
shapes with 0 differences in status, JSON body or leftover temp files.

What the ticket names and what was actually left
------------------------------------------------
The ticket's 243.6 MiB figure is real at c237047, where the body was held and parsed in
memory. I did not reproduce that number exactly: my probe of the same 20 MiB request at
c237047 measures 223.56 MiB of traced heap and +226.14 MiB of VmHWM. The gap is about the
size of the client body, which T389's probe appears to have counted inside the traced window
and mine builds before `tracemalloc.start()`. The finding is the same at either figure, and
the 60 MiB line is met with two orders of margin.

The memory line was already met by the parent commit, 4cbbc15 (T389), which put the body in
a spool file: 5.59 MiB cold, 0.46 MiB warm. What remained of the copy the ticket is about
was the round trip itself — the whole body written to a temp file, then read back off disk
to be scanned, with two temp files of up to 20 MiB each per in-flight upload. That is what
this change removes, and it is why the numbers below are a disk and CPU improvement on
4cbbc15 rather than a large memory improvement on it.

Evidence
--------
Memory, one admitted 20 MiB upload through the WSGI callable, a fresh process per run, three
runs per column, body built before `tracemalloc.start()` so the client side is untraced:

    commit              traced peak (cold)   traced peak (warm)   wall (warm)
    c237047 in-memory parse      223.56 MiB         223.56 MiB        0.58-0.65 s
    4cbbc15 spool + scan           5.59 MiB          0.46 MiB        0.09-0.11 s
    this commit, one pass          5.59 MiB          0.33 MiB        0.05-0.06 s

The cold figure is `reader`'s first-use imports and is identical either side of the change;
the warm figure is the route. Three runs each, spread under 0.01 MiB and 0.01 s.

Peak resident set on a real socket, one 20 MiB POST to `wsgiref` in-process, `VmHWM` sampled
from /proc after the response, three runs per column:

    c237047      VmHWM 95.15 -> 321.29 MiB  (+226.14)   RSS 55.27 -> 92.05 MiB
    4cbbc15      VmHWM 95.32 ->  95.32 MiB  (  +0.00)   RSS 55.41 -> 63.71 MiB
    this commit  VmHWM 95.48 ->  95.48 MiB  (  +0.00)   RSS 55.57 -> 63.86 MiB

All nine requests answered 200 with the 1122-byte fixture record. The ~8 MiB RSS rise on the
last two rows is `wsgiref`'s request handling and the allocator, and it is the same on both
sides of this change: the change moves no memory, it removes a disk pass and a second temp
file.

Behaviour parity. The spooled implementation from 4cbbc15 was loaded beside the new one and
both were driven through the same WSGI environ over 208 bodies: the valid fixture, a 256 KiB
payload, terminated streams, the body cut at every 97th byte, cuts 1..65537 bytes from the
end, a declaration longer than the body, preamble, no close delimiter, close delimiter with
no trailing CRLF, two parts in both orders, no image part, no filename, empty part, a payload
full of delimiter-like lines, base64, quoted-printable, a part header block over the cap, an
empty body, no boundary parameter, boundary-only bodies, a header block landing on a read
chunk boundary, 60 random bodies and 30 random cuts. Status, JSON body and leftover temp
files were compared:

    200 record                15
    400 empty_image            1
    400 no_image_part          5
    400 short_body             2
    400 truncated_body       178
    413 too_large              7
    cases                    208
    differences                0

The intersections where the two orderings could have diverged are in that corpus and match
byte for byte, including the message text: a body with no boundary parameter is still read
under the cap before the framing refusal is written, so "no boundary, short of the
declaration" is 400 `short_body` and "no boundary, over the cap" is 413 `too_large`, exactly
as the spooled route answered them. Framing refusals, which is a body cut short of the close
delimiter, remain 400 `truncated_body` at every cut.

`make check`, standard library runner, both before and after: 35 tests, OK, exit 0. The five
files are unchanged in count; `tests/test_web_http.py` is 18 tests either side.

What changed in the code
------------------------
`web/service.py`, sha256 8a3b9efe576f546d4ffb2db732c901459577e74ba876c1ff39d869f5491dda1f
(was e6e5a6931367da39240e0392f7864d03c065d890fcc264f4814f5d51a52fb61b):

  - `_spool_body` is gone; `_BoundedReader` (line 113) replaces it. `fill` reads one
    `READ_CHUNK_BYTES` chunk, counts it, stops at the declared length or at
    `MAX_UPLOAD_BYTES + 1`, and raises the two refusals the spool loop used to return as
    flags: 413 `too_large` at the first byte past the cap, and 400 `short_body` when the
    stream ends before the declared length. `peek`, `take` and `drain` are the scanner's
    view of that buffer.
  - `_stream_until` and `_read_part_headers` (lines 292, 314) scan the reader's buffer
    instead of seeking backwards in a file, holding back only `len(needle) - 1` bytes and
    one part header block. `_copy_image_part` (line 351) takes the reader, not a spool path.
  - the route (line 425) creates the image temp file first, scans and writes in one pass,
    then drains what is left of a declared body so a short declaration still answers
    `short_body` rather than 200.
  - `web/README.md` describes one pass and one temp file instead of a spool.

`tests/test_web_http.py`, sha256 1aa752f69a3b8f9b612cfd485f19176f3f2749716aa85cfef610eaf710bb297c:

  - `test_one_admitted_20_mib_body_peaks_under_60_mib` is the ticket's test. It posts a 20
    MiB body at the cap, asserts the traced peak is under 60 MiB and also under 16 MiB, the
    measured margin; asserts the input stream was consumed exactly once
    (`stream.offset == len(body)`); and asserts `tempfile.mkstemp` was called exactly once,
    which a body spool would break.
  - `test_the_bounded_reader_holds_one_chunk_and_stops_at_the_cap` replaces
    `test_the_spool_never_passes_the_cap`, since the seam it called no longer exists. It
    pins the two facts the spool test pinned: 20 MiB + 5 with no declared length is refused
    after `MAX_UPLOAD_BYTES + 1` bytes with 4 left unread, and the look-back never exceeds
    one read chunk.

What is not verified
--------------------
No production WSGI server was involved; everything ran on `wsgiref` and on the callable
directly, as before. No concurrent uploads were run, so the per-request figure is not a load
test. Disk usage is not measured in bytes: the claim "one temp file" rests on the `mkstemp`
call count and on the removal of the spool path, not on a byte counter around the temp
directory. The extractor is still `stub_extract`, so the reader's own decode cost is outside
this measurement, as it was outside T389's.

Governance
----------
Local commit on the existing branch, nothing pushed. All requests went to loopback instances
of this repository's own `make_app()`. Probes: /home/liskov/.hermes/cache/scratch/t393/
probe_peak.py (traced peak and RSS), wire_probe.py (real socket, VmHWM), differential.py
(208-case comparison against the spooled implementation).
