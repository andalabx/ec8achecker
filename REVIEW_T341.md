# T341 review: one HTTP route over the T332 entry point

Branch `t332-http-extract` in `/home/liskov/work/repos/naijaocr`, cut from `08b1393` (the T332
review commit on `t329-extract-endpoint`). The code commit is `7c923dc`. Local only: no remote
is configured, nothing was pushed, no model was called, and nothing here renders a page.

## Result

`POST /extract` accepts a `multipart/form-data` body with one file part named `image`, writes
those bytes to a temporary file, passes the path to `reader.extract`, and returns the validated
record as the response body. A record the contract refuses never reaches the client: the route
answers `422` with `error`, the failing `path` and the schema's `message`. Two tests cover the
two claims the ticket names, both over a real socket.

## What changed

`web/service.py` is the route as a plain WSGI callable built by `make_app(*, extractor=...)`.
`extractor` is the reader's own keyword-only seam, passed straight through to `reader.extract`,
which is how the 422 test injects a record that fails the schema. The response body on `200` is
the record itself, not a `{"record": ...}` wrapper, so the body's shape is the shape
`schema/record.schema.json` describes.

Standard library only. Multipart parsing is `email.parser.BytesParser` over a synthesised
`Content-Type` header, which round-trips the 6986-byte fixture image byte-exact (checked before
writing the module: type `bytes`, length 6986, `payload == image` true). The dev server is
`wsgiref.simple_server`, bound to loopback. No framework was added because the repository's
stated convention is minimal dependencies and the PNG fixture generator already set that
precedent; `jsonschema` stays the only runtime dependency.

Status codes the route can return: `200` record, `422` contract failure, `400` no `image` part
or an empty one, `415` not multipart, `411` no `Content-Length`, `413` over 20 MiB, `405` not
POST, `404` any other path. Only `200` and `422` are in the test suite, as the ticket asked;
`400`, `405` and `200` were also exercised by hand against the running server (below).

`web/__init__.py` exports `make_app`, `serve`, `ROUTE`, `MAX_UPLOAD_BYTES`.

`tests/test_web_http.py` holds the two tests. Both start `wsgiref` on an ephemeral port, POST an
assembled multipart body through `urllib.request`, and shut the server down in a `finally`. The
200 test validates the response with an independent `Draft202012Validator`, so removing the
entry point's own check cannot leave it green, and asserts the body equals the fixture record.
The 422 test injects an extractor returning `status: "PROBABLY_FINE"`, asserts the code, the
path `["status"]`, that the message quotes the bad value, that the response contains no record,
and that the bytes the extractor was handed hash to the bytes posted.

`web/README.md` was rewritten: it said the directory held only a README, no route, no upload
path and no server. `README.md` was corrected in the same three places (scope paragraph,
layout note, test count and dependency note) and the interpreter note now says only
`python3.12` runs the suite here, because `python3` on this host has no pytest.

## What is verified

1. Full suite, both runners, on `python3.12`: `9 passed, 17 subtests passed` under pytest and
   `Ran 9 tests ... OK` under `unittest discover`. Seven are the pre-existing T317/T332 tests,
   two are new.
2. Falsification of the 422 test. With `tmp_file.write(payload)` replaced by
   `tmp_file.write(b"")`, so the route stops handing the upload to the reader, the 422 test
   fails: `'9cba4930...bb17a3f9' != 'e3b0c442...7852b855'` (the empty-string hash). The 200 test
   stays green, which is why the hash assertion sits in the 422 test: the 200 test alone cannot
   tell a read upload from an unread one.
3. Falsification of the validation seam. With `record = reader_extract(tmp_path,
   extractor=extractor)` replaced by `record = extractor(tmp_path)`, the route no longer checks
   the contract and the 422 test fails `AssertionError: 422 != 200` with the server logging
   `"POST /extract HTTP/1.1" 200 1127`. So the 422 comes from the route refusing the record, not
   from something else in the stack. `web/service.py` was restored from a byte copy after each
   falsification; its SHA-256 matches the backup, `0c13d441...ce702eb`.
4. Live server, documented commands actually run: `python3.12 -m web.service` then
   `curl -X POST -F image=@fixtures/sample_sheet_stub.png http://127.0.0.1:8000/extract`
   returned `status=200`, a nine-key body, `sheet_id: 024-13-04-006`, and that body validated
   against the schema. A part named `nota_image` returned `{"error": "no_image_part", ...}` with
   `status=400`. A `GET /extract` returned `{"error": "method_not_allowed", ...}` with
   `status=405`. The server was stopped afterwards, port 8000 is free, and no
   `/tmp/naijaocr-upload-*` file was left behind.

## Test output, as run

    $ python3.12 -m pytest -q
    .........                                               [100%]
    9 passed, 17 subtests passed in 1.25s

    $ python3.12 -m unittest discover -s tests
    .........
    ----------------------------------------------------------------------
    Ran 9 tests in 0.581s

    OK

## verify_change.py output

    {
      "repo": "/home/liskov/work/repos/naijaocr",
      "commit": "7c923dc web: one HTTP route over the reader entry point (T341)",
      "interpreter": "/usr/bin/python3.12",
      "checks": {
        "author_ok": false,
        "email_ok": false,
        "branch_not_main": true,
        "no_remote": true,
        "tests_pass": true,
        "diff_whitespace_ok": true
      },
      "test_output": ".........                                               [100%]\n9 passed, 17 subtests passed in 0.69s\n",
      "diff_check": ""
    }

`author_ok` and `email_ok` are false for the same reason as T332: the script compares against
`Anda Usman` and Anda's addresses, and this commit is mine, `Liskov Anda <liskov@andalabx.com>`.
Every other check is true. The script was not widened to make my own commit pass.

## Diff summary, against 08b1393

    README.md              |  30 ++++++----
    tests/test_web_http.py | 131 +++++++++++++++++++++++++++++++++++
    web/README.md          |  47 +++++++++----
    web/__init__.py        |   5 +
    web/service.py         | 168 +++++++++++++++++++++++++++++++++++++++++++
    5 files changed, 357 insertions(+), 24 deletions(-)

## What is left

The stub is still the extractor, so a `200` means the upload arrived and the record satisfied
the contract, not that a pixel was read: `image_sha256` in the body is the fixture's hash, not
the hash of the uploaded bytes. `web/README.md` says this rather than letting a green suite imply
otherwise.

Not in this commit, and not asked for: any page or form, per-number overlays, the PDF evidence
bundle, job queueing, auth, deployment config, and the `400`/`415`/`413`/`411` paths as tests.
The temp file is written with default permissions and unlinked in a `finally`; a production
handler would want the bytes hashed on receipt so the record's `image_sha256` can be checked
against the upload before the extractor sees it.
