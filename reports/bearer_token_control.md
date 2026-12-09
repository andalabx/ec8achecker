# Bearer token in front of `POST /extract`

Date: 2026-12-09. Scope: `web/service.py`, its test files, and the two local scripts that
start the app. Branch `t588-extract-bearer-token`, commit `bc9040ae716f`. Local only: no
push, no deploy, no systemd unit.

## Result

`POST /extract` now requires `Authorization: Bearer <token>`, where the token is read from
`EC8A_EXTRACT_TOKEN` once, when the app is built. There is no default and no fallback: with
the variable unset the process raises `RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing
to start with an unauthenticated /extract` and does not serve. A request without a valid
token answers `401` with `{"error": "unauthorized", ...}` and `WWW-Authenticate: Bearer
realm="/extract"`, and the check runs before `Content-Type` is parsed, before
`Content-Length` is parsed, and before `wsgi.input` is touched. `GET /health` is not gated,
and its `503` unready path is unchanged.

## Evidence

1. `reports/t588_suite.txt` is the full suite at commit `bc9040ae716f`: `Ran 44 tests`,
   `OK`, exit 0. It contains the two named tests:

       test_extract_without_bearer_header_answers_401_and_reads_no_body (...) ... ok
       test_extract_with_bearer_header_answers_200 (...) ...
         "POST /extract HTTP/1.1" 200 1122
         ok

2. `reports/t588_curl_transcript.txt` is one waitress 3.0.2 process on
   `127.0.0.1:52393`, under the unit's flags (`--threads=4 --ident=ec8achecker` and the
   rest), loaded as `web.wsgi:application`, with `EC8A_EXTRACT_TOKEN` set to a loopback
   test value. In the same run:

       env -u EC8A_EXTRACT_TOKEN .venv/bin/python -c "import web.wsgi"
         -> RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing to start...
            exit status 1

       POST /extract, no Authorization header
         -> 401, Content-Length 66, Www-Authenticate: Bearer realm="/extract"
            {"error": "unauthorized", "message": "a bearer token is required"}
            temp files left by the route: 0

       POST /extract, Authorization: Bearer <token>
         -> 200, Content-Length 1122, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

       GET /health, no Authorization header
         -> 200, {"commit": "bc9040ae716fc02fee5d60450e608130433d5c65",
                  "max_part_header_bytes": 65536, "max_upload_bytes": 20971520,
                  "status": "ok"}

       GET /extract, no Authorization header
         -> 405 method_not_allowed

3. `make check-smoke` after the change: `RESULT PASS`, 200, `Server: ec8achecker`, 1122
   bytes, sha256 `f23881b5...5363f1`, the same four figures T432, T440 and T447 pinned.

## What changed

`web/service.py`:

- `TOKEN_ENV = "EC8A_EXTRACT_TOKEN"` and `AUTH_SCHEME = "Bearer"`.
- `_required_token()` reads the variable, strips it, and raises `RuntimeError` when the
  result is empty. It is called from `make_app`, so the token is fixed for the life of the
  app and a worker either has one or does not start.
- `_bearer_ok(environ, token)` accepts the scheme case-insensitively, as RFC 7235 defines
  it, and compares the credentials with `hmac.compare_digest`, so the answer does not depend
  on where a wrong token first differs.
- The check sits after the method check and before the `Content-Type` check, which is the
  first place the route looks at the body's framing and the last place before a temp file is
  created.

Tests: every POST in the existing suite now carries the header, and each test module that
builds an app sets the variable at import. Two tests are new in
`tests/test_web_http.py::ExtractAuthTest`:
`test_extract_without_bearer_header_answers_401_and_reads_no_body` builds an app under a
stated token, calls it with a `wsgi.input` that fails the test if it is read and with
`tempfile.mkstemp` patched, and requires `401`, the `unauthorized` key, the
`WWW-Authenticate` header, zero reads and zero temp files.
`test_extract_with_bearer_header_answers_200` posts the fixture over a real socket with the
header and requires `200` and the same record the route returned before the gate.

`scripts/smoke.sh` states the token for the loopback server it starts and sends it on its
one request, so `make check-smoke` still measures the same four figures.
`scripts/serve_prod.sh` stops with a named message when the variable is missing, instead of
letting the import failure answer with a traceback. `web/README.md` and `README.md` document
the gate and the 401.

## Findings

The order of the checks is what makes the "no body read" claim hold. A request that fails
the gate never reaches `content_type`, `CONTENT_LENGTH` or `environ["wsgi.input"]`, so a
20 MiB upload sent without a token costs one header comparison and no temp file. The 401
test enforces this by construction rather than by timing: the stream it hands the app raises
an assertion error on `read`.

A wrong token and an absent one take the same branch, so the response does not say which.
The body is the two keys `error` and `message`, with no record and no echo of the header.

`GET /extract` is still `405` without a token, because the method check runs first. That
keeps the existing method contract, and the transcript pins it.

## Impact

T579's F1 is closed for this route: replacing `stub_extract` with a real extractor no
longer exposes an unauthenticated model call. The gate is only as strong as the value in
`EC8A_EXTRACT_TOKEN`; the route still runs on loopback for this ticket, and it is the
proxy's job to terminate TLS so the header is not on the wire in clear.

## Verification status

Verified: the full suite is green at the commit (44 tests, two of them named above); the
curl transcript shows 401 then 200 against one waitress process at that commit; the refusal
to start is in the same transcript; `GET /health` answers 200 without a header and the 503
unready path is covered by the existing health test, which still passes; `make check-smoke`
passes with the pinned body.

Not verified: a deployment. No unit was installed, no host was touched, and nothing was
pushed.

## What remains

1. `deploy/ec8achecker.service` has no `Environment=` or `EnvironmentFile=` line for
   `EC8A_EXTRACT_TOKEN`, so as written that draft unit would fail to start. The ticket
   excludes the unit, so it is untouched; it needs the line before any deploy.
2. `deploy/HOST_RUNBOOK.md` section 9 hand-run `curl` has no `Authorization` header and
   would now answer 401. It is left untouched with the unit, because the command cannot be
   right until the unit supplies the token. The scripted path, `make check-smoke`, is
   updated and passes.
3. The token is fixed for the life of a process: rotating it means restarting the workers.
   That is deliberate for now; a key set with overlap would be a later ticket.
4. Failed auth is not logged or rate limited. The route answers 401 and stops, so a brute
   force is bounded only by the proxy's or the server's own limits.

## Blockers

None.
