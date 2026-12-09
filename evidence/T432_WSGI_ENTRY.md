# T432: the production WSGI entry point, and one real request through it

Scope: one new module, one new script, one new test, one Makefile line and one README
section. No change to `web/service.py`, `reader/`, the schema or the fixtures. One local
commit on `t432-wsgi-entry`; nothing pushed, nothing deployed.

## 1. What landed

    web/wsgi.py                    the entry point: `application = make_app()`
    scripts/serve_prod.sh          starts it on loopback, states which server ran
    tests/test_wsgi_entry.py       one test: imports cleanly and exposes the route
    Makefile                       TEST_FILES gains the seventh test file
    web/README.md                  the "no deployment config" claim corrected

`web/wsgi.py` imports `make_app` from `web/service.py` and binds the call under the name
gunicorn looks for with no callable given: `application`. It builds no server and reads no
host, port or worker count, so the module a worker imports is only the app. It also carries
a `main()` and `if __name__ == "__main__"`, which serves that same `application` object
with `wsgiref.simple_server`; that is the fallback the script below takes on a host with no
production server, and it is why the script does not hold a second copy of the app.

`make_app` is called with no argument, so the route uses `reader.extract`'s default
extractor. The `extractor` keyword is the tests' seam and nothing in the entry point reads
it from the environment.

## 2. Which server ran, and why it is not gunicorn

Neither production server is installed on this host, under either interpreter:

    $ python3.12 -c "import gunicorn"
    ModuleNotFoundError: No module named 'gunicorn'          exit 1
    $ python3.12 -c "import waitress"
    ModuleNotFoundError: No module named 'waitress'          exit 1
    $ python3 -c "import gunicorn"
    ModuleNotFoundError: No module named 'gunicorn'          exit 1
    $ python3 -c "import waitress"
    ModuleNotFoundError: No module named 'waitress'          exit 1

`scripts/serve_prod.sh` probes exactly those two imports and picks the first that succeeds,
in the order gunicorn, waitress, wsgiref. On this host both probes fail, so third branch ran
and the script said so before it started:

    server: wsgiref (gunicorn and waitress are not importable under python3.12)
    command: HOST=127.0.0.1 PORT=18414 python3.12 -m web.wsgi

The gunicorn and waitress branches are in the script and untested here, because the import
they need is absent; that is stated rather than implied. The app object they would load is
the one `web/wsgi.py:application` binds, which is the app the wsgiref branch served below.

Interpreter: CPython 3.12.3, `jsonschema` 4.10.3. `PYTHON` defaults to `python3.12` and is
overridable.

## 3. The recorded request

Server command (from the script's own line above, run under `/usr/bin/time -v`):

    PYTHON=python3.12 /usr/bin/time -v scripts/serve_prod.sh 127.0.0.1 18414

Request:

    curl -sS -X POST -F image=@fixtures/sample_sheet_stub.png \
         http://127.0.0.1:18414/extract

Response:

    HTTP/1.0 200 OK
    Date: Wed, 09 Dec 2026 00:00:49 GMT
    Server: WSGIServer/0.2 CPython/3.12.3
    Content-Type: application/json
    Content-Length: 1122

    request time        0.008794 s
    response body       1122 bytes
    body sha256         f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    fixture sha256      9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

The same request was made twice, on ports 18413 and 18414, in two separate server
processes, and both bodies hashed to
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1` at 1122 bytes. The body
is the record: `sheet_id` `024-13-04-006`, `status` `COMPLETE`, the three arithmetic checks
all true, four party rows. It is the stub extractor's record, and `stub_extract` reads no
pixels, so a 200 here proves the upload arrived intact, the route ran through the entry
point, and the record that came back satisfies the contract. It does not prove anything was
read off the sheet.

## 4. Peak RSS

    getrusage, `/usr/bin/time -v` "Maximum resident set size":   31,096 kB  (30.4 MiB)
    /proc/<pid>/status VmHWM, read 2 s after the request:        27,312 kB  (26.7 MiB)

The two disagree by 3.7 MiB. `VmHWM` is the kernel's high-water mark sampled through
`/proc` and can lag behind frees during interpreter and dependency import; `ru_maxrss` is
the figure `/usr/bin/time` reports for the process after it exits. The larger of the two is
quoted as the peak, so the number is the lifetime maximum and not a post-request reading:
**31,096 kB (30.4 MiB) peak RSS for one worker process that answered one 1,122-byte
response**, against `VmRSS` of 27,312 kB at the same moment.

That is wsgiref: one process, one request at a time, no preloading, no worker pool. A
gunicorn worker's RSS was not measured because gunicorn is not installed.

## 5. `make check`

    $ make check
    python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py \
        tests/test_image_budget.py tests/test_hostile_fixtures.py \
        tests/test_web_http.py tests/test_web_error_keys.py tests/test_wsgi_entry.py
    Ran 37 tests in 8.232s
    OK
    exit 0

37 tests before this change were 36; the added file contributes one. `make check` still
runs the suite under the standard library runner with no pytest dependency.

The new test, `tests/test_wsgi_entry.py::WsgiEntryPointTest::
test_imports_cleanly_and_exposes_the_route`, has two halves of one claim. It imports
`web.wsgi` in a fresh interpreter (`sys.executable -c "import web.wsgi"`) so the import
cannot pass on a module another test already loaded, then calls the imported `application`
as WSGI against `GET /extract` and requires the route's own 405, its `Allow: POST` header
and the `method_not_allowed` error key. A placeholder that returned 200 or raised fails it.

## 6. What this does not prove

- No production server was exercised. gunicorn and waitress are absent from this host; the
  two branches that would run them are unrun code.
- One request, one client, loopback, no concurrency, no keep-alive, no TLS, no supervisor,
  no restart policy. `serve_prod.sh` is a starting command, not a deployment.
- The extractor behind the route is still the stub. The contract and the framing are
  proven; the reading of a sheet is not.
- wsgiref answers `HTTP/1.0` with no keep-alive, so the recorded headers are the
  development server's and not what a production server would send.

## 7. Commit

Branch `t432-wsgi-entry`, one commit on top of 2508858. Local only: no remote is
configured in this repository and nothing was pushed or deployed.
