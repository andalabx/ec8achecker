# T464 - GET /health reports the serving commit and the two request limits

Repo: /home/liskov/work/repos/naijaocr
Branch: t461-idle-bound, HEAD ed865d7 before this commit
Ticket: T464. Follows T447 (waitress entry point) and T449 (host runbook), which left the
deploy with no readiness probe.
Date: 2026-12-09 02:57 UTC
Scope: one local repository. No push, no deploy, no external system contacted.

## Result

`web/service.py` now serves `GET /health` beside `POST /extract`. It answers 200 with
`{"commit": "<sha>", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520,
"status": "ok"}` and reads no body. `POST /health` is the health route's own 405 with
`Allow: GET` and never reaches the reader. Every other path is still 404, and `GET /extract`
is still its 405 with `Allow: POST`. Two new tests in `tests/test_web_http.py` are red at
exit 1 on the unmodified tree and green at exit 0 after the change; `make check` goes from
exit 2 (40 tests, 2 failures) to exit 0 (40 tests, OK).

## What was missing

`make_app` served one path. A deploy had no way to ask a worker which release it was running
and no way to read back the two caps the route enforces, except by reading the source on the
host or the flags in the unit. `deploy/HOST_RUNBOOK.md` names the caps in a table
(20,971,520 B at the route, 65,536 B per part header block) but nothing in the process
reported them.

## What changed

web/service.py

1. `HEALTH_ROUTE = "/health"` beside `ROUTE`.
2. `serving_commit()` resolves the sha once, at import, into `SERVING_COMMIT`. The order is
   `EC8A_COMMIT_SHA` from the environment, then `.git/HEAD` of the checkout the module was
   imported from. `_git_dir()` walks up to four levels from `web/` and accepts both a `.git`
   directory and a `.git` file that names one (worktree or submodule). `_ref_sha()` resolves
   a branch ref from its own file or from `packed-refs`. A detached `git checkout <sha>`,
   which is what section 4 of the runbook deploys, puts the sha in `HEAD` directly and needs
   no ref lookup. Nothing readable is `"unknown"`.
3. `_health_payload()` returns the commit and `MAX_UPLOAD_BYTES` and
   `MAX_PART_HEADER_BYTES` read from the module constants, so the numbers a probe reports are
   the numbers the refusals quote.
4. `app` reads `PATH_INFO` and `REQUEST_METHOD` once, answers `/health` first (so a probe
   never touches the upload path), keeps the 404 for any other path, and keeps the extract
   route's own 405.
5. The module docstring gains the paragraph that names the probe, the source of the sha and
   the fact that every other path and method answer as they did.

web/__init__.py exports `HEALTH_ROUTE`. web/README.md documents the probe, the three keys,
the sha's two sources and the 405 for `POST /health`, and its 405/404 sentence no longer
says "a method other than POST".

tests/test_web_http.py gains `HealthRouteTest` and the docstring paragraph that numbers it
twentieth and twenty-first:

- `test_health_reports_the_commit_and_both_limits` calls `GET /health` over a real socket,
  asserts 200, `Content-Type: application/json`, all three keys, both limits equal to the
  module constants, and `commit` equal to `git rev-parse HEAD` for this checkout. With no git
  available it asserts only that the value is non-empty rather than skipping the test.
- `test_post_health_is_not_the_extract_route` posts a valid `multipart/form-data` body with
  the fixture image to `/health`, through an extractor that records every call, and asserts
  405, `method_not_allowed`, `Allow: GET`, `/health` named in the message, no record key in
  the body and an empty call list. It then asserts `/healthz` is still 404 `not_found`.

## Red, then green

Red is the new class against the tree as it was at ed865d7. web/service.py and web/__init__.py
were stashed for the run (`git stash push web/service.py web/__init__.py`) and popped after.

    $ python3.12 -m unittest tests.test_web_http.HealthRouteTest -v
    test_health_reports_the_commit_and_both_limits ... 404 50
    FAIL
    test_post_health_is_not_the_extract_route ... 404 50
    FAIL
    AssertionError: 200 != 404
    AssertionError: 405 != 404
    Ran 2 tests in 0.553s
    FAILED (failures=2)
    exit status 1

    $ make check
    Ran 40 tests in 8.344s
    FAILED (failures=2)
    make: *** [Makefile:22: check] Error 1
    exit status 2

The 404 in the access line is the gap: the probe path did not exist, so a readiness probe
against this tree answered "no such route".

Green, same tree with the change in place:

    $ python3.12 -m unittest tests.test_web_http.HealthRouteTest -v
    127.0.0.1 - - [09/Dec/2026 03:53:07] "GET /health HTTP/1.1" 200 132
    ok
    127.0.0.1 - - [09/Dec/2026 03:53:07] "POST /health HTTP/1.1" 405 70
    127.0.0.1 - - [09/Dec/2026 03:53:08] "GET /healthz HTTP/1.1" 404 50
    ok
    Ran 2 tests in 1.576s
    OK
    exit status 0

    $ make check
    Ran 40 tests in 8.823s
    OK
    exit status 0

The 132-byte body is the three keys plus `status`, sorted by `_json_response`.

## The probe over the entry point

`python3.12 -m web.wsgi 127.0.0.1 8123` (the wsgiref fallback, on the same `application`
object a waitress worker imports), then four requests. Full transcript in
reports/t464_health_probe.txt.

    GET /health
    HTTP/1.0 200 OK
    Content-Type: application/json
    Content-Length: 132

    {"commit": "ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

    POST /health  (valid multipart body, fixture image)
    HTTP/1.0 405 Method Not Allowed
    Allow: GET

    {"error": "method_not_allowed", "message": "/health accepts GET only"}

    GET /nope        404  {"error": "not_found", "message": "no such route"}
    GET /extract     405  Allow: POST  {"error": "method_not_allowed", "message": "/extract accepts POST only"}

The sha in that body is the commit checked out at the time, which is the parent of this
commit. Read the sha this ticket's commit reports with
`git log -1 --format=%H -- evidence/health_route.md`.

## Where the sha comes from, each source exercised

Full transcript in reports/t464_commit_sources.txt.

    branch tip, HEAD is "ref: refs/heads/t461-idle-bound"
      module: ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e
      git   : ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e
    EC8A_COMMIT_SHA=deadbeef... exported
      module: deadbeefdeadbeefdeadbeefdeadbeefdeadbeef
    copy of web/ and reader/ with no .git above it
      module: unknown
    detached worktree, .git is a file
      .git:   gitdir: /home/liskov/work/repos/naijaocr/.git/worktrees/t464-wt
      HEAD:   ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e
      module: ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e

The detached case is the one the runbook deploys (`git checkout $SHA`), and it reads the sha
out of `HEAD` with no ref lookup. The copies were made under
/home/liskov/.hermes/cache/scratch/ and removed after the run; the worktree was removed with
`git worktree remove`.

## What is verified

Both tests fail on the unmodified tree and pass after the change. `make check` runs 40 tests
in the seven files the Makefile names: exit 2 with the stashed route, exit 0 with it. The
`make check` runs used the Makefile default `python3` (CPython 3.14.9); the focused runs used
python3.12 (3.12.3). The live probe above is real HTTP against the wsgiref server on
127.0.0.1:8123, now stopped. The four sha sources are printed by the module, not inferred.

## What is not verified

No request went through waitress for `/health`. Ticket T469 owns that probe and is ready on
the board; this ticket is local and adds no server config. I did not run `make check-matrix`.
`git diff --check` and the suite are the only gates run here.

## What is left

T469 probes `GET /health` through the waitress entry point and records status, sha, both
limits and peak RSS. `EC8A_COMMIT_SHA` is implemented and documented but `deploy/ec8achecker.service`
does not set it: the deployed checkout carries `.git`, so the probe reads the sha without it,
and the unit is out of this ticket's scope. HOST_RUNBOOK section 6 still lists no route-level
health check row; adding one belongs to whoever lands the unit change.

## Governance

Local commit only, on t461-idle-bound. No push (this clone has no remote), no deploy, no
credential used, no systemd unit touched. Every request in this work went to a loopback
server built by `make_app()` or to the callable in process.
