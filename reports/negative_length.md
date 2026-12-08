T374 - EC8AChecker: a declared Content-Length below 1 is refused before the read
================================================================================

Repo:   /home/liskov/work/repos/naijaocr
Branch: t332-http-extract, parent 27d2361 ("make: one check target over the four contract
        test files (T366)")
Scope:  local commit only. Nothing pushed, nothing deployed, no remote configured.

What was wrong
--------------
`web/service.py` checked only `length > MAX_UPLOAD_BYTES` at :128 and then called
`environ["wsgi.input"].read(length)` at :136. `int()` accepts a negative
`Content-Length`, so a negative value reached `read()`, which raises
`ValueError: read length must be non-negative or -1`. That escaped the WSGI app and
`wsgiref` answered 500 with a traceback in the server log. A zero length did not crash:
`read(0)` returned `b""`, the empty body reached the MIME parser, and the client was told
`400 no_image_part` — a wrong answer dressed as a right one.

Observed on the parent commit 27d2361, before the change, by POSTing raw requests to a
`wsgiref` instance built by `make_app()` and reading the status line

    Content-Length: -5   -> 500  (server log: ValueError: read length must be non-negative or -1,
                                  web/service.py:136)
    Content-Length: 0    -> 400  {"error": "no_image_part", "message": "body has no file part ..."}
    Content-Length: abc  -> 411  length_required   (unchanged by this ticket)

The same two cases are now tests, which is what makes the new tests fail on the parent
commit. `abc` stays a 411 and is not part of this change.

The change, web/service.py:128
------------------------------
One check, one error path, one call site — the existing `too_large` 413:

-        if length > MAX_UPLOAD_BYTES:
+        # A declared length below 1 is refused here, not passed to `read`: a negative
+        # length raises ValueError out of `read` and became a 500, and a zero length
+        # reached the multipart parser as a body with no parts. Neither is a request
+        # the route can answer, so both take the same 413 as an oversized one.
+        if length < 1 or length > MAX_UPLOAD_BYTES:
             return _error(
                 start_response,
                 "413 Content Too Large",
                 "too_large",
-                f"body over {MAX_UPLOAD_BYTES} bytes",
+                f"body must declare 1 to {MAX_UPLOAD_BYTES} bytes, got {length}",
             )

The status line and the `error` key are unchanged, so no client that already handles 413
has to learn anything new. The message had to change: "body over 20971520 bytes" is false
for `-5`. Nothing else in the function moved, `read(length)` at :136 is untouched, and
`length_required` (411) still answers a missing or non-numeric header, since `int("")` and
`int("abc")` raise before the new range check is reached.

Tests, tests/test_web_http.py
-----------------------------
Three tests added. `urllib.request` derives `Content-Length` from the bytes it sends, so it
cannot express "-5" or "0"; the new helper `post_declared_length()` writes the header itself
through `http.client` over the same real socket, and still reads the status line and body
from the wire. `post()` was refactored to share the one-request server wrapper
(`serve()`); its behaviour is unchanged, which the four tests already there confirm.

  test_negative_content_length_returns_413_with_too_large
      413, error == "too_large", message contains "-5", body is exactly
      {"error", "message"} — no record, no field.
  test_zero_content_length_returns_413
      413, error == "too_large", error is not "no_image_part" (the pre-fix answer),
      message contains "0".
  test_valid_upload_with_a_true_declared_length_returns_200
      a valid multipart upload with its true declared length still answers 200 and the
      fixture record, so the gate did not over-reach into the success path.

Red, then green
---------------
New tests against the parent commit's service.py — the two 413 tests fail, and the
failure is the defect, not a test artefact:

    $ python3 -m unittest tests/test_web_http.py        # new tests, old service.py
    ValueError: read length must be non-negative or -1
    ERROR: test_negative_content_length_returns_413_with_too_large
    FAIL: test_zero_content_length_returns_413
    AssertionError: 413 != 400
    Ran 7 tests in 2.594s
    FAILED (failures=1, errors=1)

With the change in place:

    $ make check
    python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py tests/test_web_http.py tests/test_web_error_keys.py
    Ran 18 tests in 3.649s
    OK
    exit code: 0

Exact passing count: 18 tests, 0 failures, 0 errors, exit 0. That is the parent commit's
15 plus the 3 added here; test_web_http.py alone now holds 7. (wsgiref's per-request log
lines are interleaved with the dots above; they were not removed, only left out of this
copy.)

One pre-existing warning, not introduced here: running the suite under Python 3.14 emits
`ResourceWarning: Implicitly cleaning up <HTTPError 422: 'Unprocessable Content'>` from the
existing `post()` helper, which reads an error response without closing it. It is present
on the parent commit too (same warning, same place) and is out of scope for this ticket.

Files, and what did not change
------------------------------
    tests/test_web_http.py | 83 ++++++++++++++++++++++++++++++++++++++++++++------
    web/README.md          |  4 ++-
    web/service.py         |  8 +++--
    3 files changed, 82 insertions(+), 13 deletions(-)

`schema/record.schema.json`, `reader/`, `Makefile` and the fixture images are untouched. No
dependency was added: `http.client` is standard library.

`web/README.md` now lists the status codes the route can actually return: `411` for a
missing or non-numeric `Content-Length` (it was missing from the list) and `413` for a
declared length below 1 or over 20 MiB, refused before the body is read.

The full diff
-------------

    diff --git a/tests/test_web_http.py b/tests/test_web_http.py
    index cc4be62..0f7a353 100644
    --- a/tests/test_web_http.py
    +++ b/tests/test_web_http.py
    @@ -1,15 +1,19 @@
     """Tests for the one HTTP route over `reader.extract`.

    -Four claims, one test each. First, a multipart upload of the fixture image comes back 200
    +Seven claims, one test each. First, a multipart upload of the fixture image comes back 200
     with a body that is the record and that an independent validator accepts against
     `schema/record.schema.json`. Second, when the extractor below the route produces a record
     that breaks the contract, the route answers 422 and returns no record. Third, a record
     missing a required property is a 4xx whose body names the missing field, since the
     schema's own error for that case carries no path. Fourth, the success path is unchanged by
    -that mapping: a valid fixture record still answers 200 with the record itself.
    -
    -All four tests go over a real socket: `wsgiref.simple_server` on an ephemeral port, a
    -multipart body assembled in the test, and `urllib.request` on the client side. Calling the
    +that mapping: a valid fixture record still answers 200 with the record itself. Fifth and
    +sixth, a declared `Content-Length` below 1 — `-5` and `0` — is refused with 413 and the
    +existing `too_large` error key before the body is read. Seventh, an upload whose declared
    +length is true still answers 200, so the gate admits what it should.
    +
    +The first four go over a real socket with `urllib.request`, which computes `Content-Length`
    +from the bytes it sends. The last three state the header themselves through `http.client`,
    +because a negative or zero length is not expressible through `urllib.request`. Calling the
     WSGI callable directly would not exercise multipart framing or the HTTP status line.

     Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
    @@ -17,6 +21,7 @@ Runnable with `python -m pytest` or `python -m unittest discover -s tests`.

     import copy
     import hashlib
    +import http.client
     import json
     import sys
     import threading
    @@ -66,12 +71,10 @@ class ExtractRouteTest(unittest.TestCase):

         def post(self, extractor, body, content_type, path="/extract"):
             """Serve `app` on an ephemeral port for one request and return (status, payload)."""
    -        server = make_server("127.0.0.1", 0, make_app(extractor=extractor))
    -        worker = threading.Thread(target=server.serve_forever, daemon=True)
    -        worker.start()
    -        try:
    +
    +        def send(port):
                 request = urllib.request.Request(
    -                f"http://127.0.0.1:{server.server_port}{path}",
    +                f"http://127.0.0.1:{port}{path}",
                     data=body,
                     headers={"Content-Type": content_type},
                     method="POST",
    @@ -81,11 +84,44 @@ class ExtractRouteTest(unittest.TestCase):
                         return response.status, json.loads(response.read())
                 except urllib.error.HTTPError as error:
                     return error.code, json.loads(error.read())
    +
    +        return self.serve(extractor, send)
    +
    +    def serve(self, extractor, send):
    +        """Run `send(port)` against a live server for one request, then shut it down."""
    +        server = make_server("127.0.0.1", 0, make_app(extractor=extractor))
    +        worker = threading.Thread(target=server.serve_forever, daemon=True)
    +        worker.start()
    +        try:
    +            return send(server.server_port)
             finally:
                 server.shutdown()
                 server.server_close()
                 worker.join(timeout=5)

    +    def post_declared_length(self, declared, body=b"", path="/extract"):
    +        """POST with a `Content-Length` the client states, not one derived from `body`.
    +
    +        `urllib.request` always computes the header from the bytes it sends, so the
    +        negative and zero cases have to go through `http.client` to be expressible.
    +        """
    +
    +        def send(port):
    +            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    +            try:
    +                connection.putrequest("POST", path)
    +                connection.putheader("Content-Type", f"multipart/form-data; boundary={BOUNDARY}")
    +                connection.putheader("Content-Length", str(declared))
    +                connection.endheaders()
    +                if body:
    +                    connection.send(body)
    +                response = connection.getresponse()
    +                return response.status, json.loads(response.read())
    +            finally:
    +                connection.close()
    +
    +        return self.serve(stub_extract, send)
    +
         def test_uploaded_image_returns_200_and_a_body_that_validates(self):
             status, body = self.post(
                 stub_extract,
    @@ -169,6 +205,33 @@ class ExtractRouteTest(unittest.TestCase):
             # The contract-failure mapping must not leak into a successful response.
             self.assertNotIn("field", body)

    +    def test_negative_content_length_returns_413_with_too_large(self):
    +        status, body = self.post_declared_length(-5)
    +
    +        self.assertEqual(413, status)
    +        # Same key the oversized case uses: a length below 1 is not a separate error.
    +        self.assertEqual("too_large", body["error"])
    +        self.assertIn("-5", body["message"])
    +        # Nothing was read and no reader seam ran, so the body is the error object alone.
    +        self.assertEqual({"error", "message"}, set(body))
    +
    +    def test_zero_content_length_returns_413(self):
    +        status, body = self.post_declared_length(0)
    +
    +        self.assertEqual(413, status)
    +        self.assertEqual("too_large", body["error"])
    +        # Before the fix a zero length was read, reached the MIME parser as an empty
    +        # body, and came back as this: a body with no `image` part. It must not.
    +        self.assertNotEqual("no_image_part", body["error"])
    +        self.assertIn("0", body["message"])
    +
    +    def test_valid_upload_with_a_true_declared_length_returns_200(self):
    +        upload = multipart_body("image", "sheet.png", self.image)
    +        status, body = self.post_declared_length(len(upload), body=upload)
    +
    +        self.assertEqual(200, status)
    +        self.assertEqual(self.sample, body)
    +

     if __name__ == "__main__":
         unittest.main()
    diff --git a/web/README.md b/web/README.md
    index f974f10..8e5602f 100644
    --- a/web/README.md
    +++ b/web/README.md
    @@ -18,7 +18,9 @@ Responses: `200` with the record; `422` when the record the extractor produced b
     contract, carrying `error`, `field` naming the offending property (for a missing required
     property, the name of the absent key), the failing `path` and the schema's `message`; `400`
     when the body has no `image` file part or the part is empty; `415` when the body is not
    -multipart; `413` over 20 MiB; `405` for a method other than POST; `404` for any other path.
    +multipart; `411` when `Content-Length` is absent or not a number; `413` when the declared
    +length is below 1 or over 20 MiB, refused before the body is read; `405` for a method other
    +than POST; `404` for any other path.

     The route is a plain WSGI callable built by `make_app(extractor=...)`. `extractor` is the
     reader's own seam and is passed straight to `reader.extract`, which is how the 422 test injects
    diff --git a/web/service.py b/web/service.py
    index c9f033b..4d69651 100644
    --- a/web/service.py
    +++ b/web/service.py
    @@ -125,12 +125,16 @@ def make_app(*, extractor=stub_extract):
                     "length_required",
                     "Content-Length is required",
                 )
    -        if length > MAX_UPLOAD_BYTES:
    +        # A declared length below 1 is refused here, not passed to `read`: a negative
    +        # length raises ValueError out of `read` and became a 500, and a zero length
    +        # reached the multipart parser as a body with no parts. Neither is a request
    +        # the route can answer, so both take the same 413 as an oversized one.
    +        if length < 1 or length > MAX_UPLOAD_BYTES:
                 return _error(
                     start_response,
                     "413 Content Too Large",
                     "too_large",
    -                f"body over {MAX_UPLOAD_BYTES} bytes",
    +                f"body must declare 1 to {MAX_UPLOAD_BYTES} bytes, got {length}",
                 )

             body = environ["wsgi.input"].read(length)


What is left
------------
- Nothing pushed. The commit exists only on this local branch, and the repository has no
  remote configured.
- Of the eight documented request-shape failures, `too_large` now has tests for the below-1
  side only; the over-20-MiB side has no test, because a 20 MiB body in a unit test costs
  more than it proves. `not_found`, `method_not_allowed`, `not_multipart`,
  `length_required`, `short_body`, `no_image_part` and `empty_image` still have no test in
  `tests/test_web_http.py`, as `REVIEW_T363.md` already records.
- `scripts/verify_change.py` was not run for this change: it needs an interpreter with
  `pytest`, and none is installed here (the same gap `reports/make_check.txt` records). Its
  author and email checks also compare against Anda's identity, which this commit is not,
  so it would exit non-zero for that reason regardless of the code.
