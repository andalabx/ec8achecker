# T472 - GET /health answers 503 when the serving commit is unknown

Repo: /home/liskov/work/repos/naijaocr
Branch: t461-idle-bound, parent commit b5d11f9 ("reports: record the T464 probe against
5d3845a, health sha and detached checkout")
Ticket: T472. Follows T464, which added the probe but left it answering 200 over the literal
`unknown`.
Date: 2026-12-09 03:32 UTC
Scope: one local repository. No push, no deploy, no server config touched.

## Result

`GET /health` now answers 503 with `status: "unready"` and `commit: "unknown"` when no sha
resolves, and keeps 200 with `status: "ok"` only when one does. Both answers carry the two
request limits. Two new cases in `tests/test_web_http.py` are red on the unmodified source,
one failure at exit 1 for the focused class and exit 2 for `make check` (42 tests, 1 failure),
and green after the change, 4 tests OK and 42 tests OK at exit 0. A live probe of
`web.wsgi:application` answered 200, 200 and 503 in the three cases below.

## What was wrong

`serving_commit()` returns the literal `"unknown"` when neither `EC8A_COMMIT_SHA` nor
`.git/HEAD` is readable, and `_health_payload()` dropped that straight into a `status: "ok"`
body under a 200. A readiness probe against a process that cannot name its release therefore
passed. For a deploy that is the worst answer available: the probe reports the process is up
and simultaneously that it does not know which release it is, and a supervisor acting on the
status code cannot tell that apart from a known release.

## What changed

web/service.py

1. `_health_payload()` derives `status` from the resolved commit: `"ok"` when
   `SERVING_COMMIT` is neither empty nor `UNKNOWN_COMMIT`, `"unready"` otherwise. `commit`
   stays the resolved value, with an empty one normalised to `UNKNOWN_COMMIT` so the body
   always names a string. Both limits are in both bodies, because the process enforces them
   whether or not it can name its release.
2. The `/health` branch of `app` maps that status: `"200 OK"` when `status` is `"ok"`, else
   `"503 Service Unavailable"`. The 405 for a non-GET method, the 404 for every other path and
   the extract route are unchanged.
3. The module docstring paragraph that describes the probe now states the 503 and why the
   unresolved case is not ready.

web/README.md: the probe paragraph states both answers, the two limits in each, and the reason
the unresolved case is the 503.

tests/test_web_http.py gains a sixth group in the module docstring (twenty-second and
twenty-third cases) and two methods in `HealthRouteTest`. Both call `GET /health` over a real
socket through `make_app()`:

- `test_health_is_ready_with_the_declared_commit` sets `EC8A_COMMIT_SHA` in a patched environ
  to `8d4f0c1e2b3a59687c6d5e4f30219a8b7c6d5e4f`, asserts `serving_commit()` returns it, then
  asserts the route answers 200, `Content-Type: application/json`, that sha, `status: "ok"`
  and all three keys.
- `test_health_is_unready_when_no_sha_resolves` removes `EC8A_COMMIT_SHA` from a copied
  environ, patches `web.service._git_dir` with a mock that raises `OSError` (the error an
  unreadable `.git` raises), asserts `serving_commit()` returns `"unknown"`, then asserts the
  route answers 503, `application/json`, `status: "unready"`, `commit: "unknown"`, both limits
  equal to the module constants, and exactly the four documented keys.

reports/t472_health_red.txt, reports/t472_health_green.txt and reports/t472_health_probe.txt
hold the full transcripts below.

## Red, then green

Red is the new tests against the source as it was at b5d11f9. `web/service.py` and
`web/README.md` were stashed for the run (`git stash push web/service.py web/README.md`) and
popped after, so the tree under test carried the tests only. Full output in
reports/t472_health_red.txt.

    run at 2026-12-09T03:31:15Z
    tree: b5d11f9  (web/service.py and web/README.md stashed: the source is unchanged)
    working tree:  M tests/test_web_http.py;
    Python 3.12.3

    $ python3.12 -m unittest tests.test_web_http.HealthRouteTest -v
    test_health_is_ready_with_the_declared_commit ... "GET /health HTTP/1.1" 200 132
    ok
    test_health_is_unready_when_no_sha_resolves ... "GET /health HTTP/1.1" 200 99
    FAIL
    test_health_reports_the_commit_and_both_limits ... "GET /health HTTP/1.1" 200 132
    ok
    test_post_health_is_not_the_extract_route ... ok
    FAIL: test_health_is_unready_when_no_sha_resolves
      File "tests/test_web_http.py", line 800, in test_health_is_unready_when_no_sha_resolves
        self.assertEqual(503, status)
    AssertionError: 503 != 200
    Ran 4 tests in 1.569s
    FAILED (failures=1)
    exit status 1

    $ make check
    Ran 42 tests in 7.389s
    FAILED (failures=1)
    make: *** [Makefile:22: check] Error 1
    exit status 2

The 99-byte body at 200 is the defect in one line: `{"commit": "unknown", ... "status":
"ok"}`. The declared-sha case passes before the change because it was already the working
path, so the red run pins the unresolved case and the green run pins both.

Green, same tree with the change in place. Full output in reports/t472_health_green.txt.

    $ python3.12 -m unittest tests.test_web_http.HealthRouteTest -v
    test_health_is_ready_with_the_declared_commit ... "GET /health HTTP/1.1" 200 132
    ok
    test_health_is_unready_when_no_sha_resolves ... "GET /health HTTP/1.1" 503 104
    ok
    test_health_reports_the_commit_and_both_limits ... "GET /health HTTP/1.1" 200 132
    ok
    test_post_health_is_not_the_extract_route ... "POST /health HTTP/1.1" 405 70
    "GET /healthz HTTP/1.1" 404 50
    ok
    Ran 4 tests in 1.577s
    OK
    exit status 0

    $ make check
    Python 3.14.9
    Ran 42 tests in 7.468s
    OK
    exit status 0

    $ make PYTHON=python3.12 check
    Ran 42 tests in 8.275s
    OK
    exit status 0

42 is the 40 tests T464 recorded plus these two. Both interpreters pass on the same tree, so
the change does not depend on the 3.12 versus 3.14 difference the earlier records noted.

## The probe over the entry point

`python3.12 -m web.wsgi 127.0.0.1 <port>`, which serves the `application` object a waitress
worker imports, in three cases. Full transcript in reports/t472_health_probe.txt. Servers were
stopped after the run and all three ports verified closed.

Case A, a declared sha, which is the install-without-git case:

    $ EC8A_COMMIT_SHA=5f1e2d3c4b5a69788796a5b4c3d2e1f00a1b2c3d python3.12 -m web.wsgi 127.0.0.1 8131
    $ curl -sS -i http://127.0.0.1:8131/health
    HTTP/1.0 200 OK
    Content-Type: application/json
    Content-Length: 132

    {"commit": "5f1e2d3c4b5a69788796a5b4c3d2e1f00a1b2c3d", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

Case B, a copy of `web/` and `reader/` under /home/liskov/.hermes/cache/scratch/t472_nogit
with no `.git` at it or any directory above it, so the import resolves no sha:

    $ python3.12 -m web.wsgi 127.0.0.1 8132
    $ curl -sS -i http://127.0.0.1:8132/health
    HTTP/1.0 503 Service Unavailable
    Content-Type: application/json
    Content-Length: 104

    {"commit": "unknown", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "unready"}

Case B is the one the tests reach through a mock: the real import of a tree with no git
metadata stores `"unknown"` in `SERVING_COMMIT` and the route answers 503. The copy was
removed after the run.

Case C, the deployed case, a checkout with `.git` and nothing declared:

    $ env -u EC8A_COMMIT_SHA python3.12 -m web.wsgi 127.0.0.1 8133
    $ curl -sS -i http://127.0.0.1:8133/health
    HTTP/1.0 200 OK
    Content-Length: 132

    {"commit": "b5d11f9ce3d00520e0430b30cd26c255c9224f1b", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

    $ git rev-parse HEAD
    b5d11f9ce3d00520e0430b30cd26c255c9224f1b

That sha is the parent of this commit, because the probe ran before the commit. The sha this
commit reports is `git log -1 --format=%H -- evidence/health_unready.md`.

## What is verified

Red at exit 1 and 2 before the change, green at exit 0 after it, on the same tests, with the
source stashed for the red run and restored for the green one. `make check` runs 42 tests in
the seven files the Makefile names, under CPython 3.14.9 by default and under 3.12.3 with
`PYTHON=python3.12`. The three probe bodies above are real HTTP responses from
`web.wsgi:application` on loopback ports 8131, 8132 and 8133, captured with `curl -i`. The
unresolved case is proven twice: by the mock in the test and by a real import of a tree with no
git metadata in case B.

Files this commit changes, with the sha256 of each as committed:

    web/service.py          41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10
    tests/test_web_http.py  c8ff88372baadf6589fb60bf0879bef64fd8815a72f1203dffb3933eabea3f29
    web/README.md           b42bbf434612476634bd2ac0377dd9c517c162adaddcdfc395c3f350fdd5e2b8

Those hashes are the worktree files at the time of writing; `git hash-object` on the committed
blobs is the check, since a hash cannot describe the file that contains it.

## What is not verified

The 503 path was not exercised through waitress. Every request here went to `wsgiref`, which is
the fallback entry point, and waitress is not installed in this checkout's `.venv`. The status
line and body are the app's own, so the difference is the server's framing of 503, not the
route's decision. Ticket T469 owns the waitress probe of `/health` on the board and this ticket
does not run it.

No supervisor, container healthcheck or systemd unit was changed to read the new code. Whether
the host's checker treats 503 as unhealthy is a property of that checker, and nothing in this
repository configures one.

## What is left

`deploy/ec8achecker.service` still does not set `EC8A_COMMIT_SHA`. The deployed checkout
carries `.git`, so the probe answers 200 from `HEAD` as case C shows, and the unit is out of
this ticket's scope. Whoever lands the unit change should also decide whether the host's
healthcheck wants the 503 treated as a failed deploy or as a restart trigger.

## Governance

Local commit only, on t461-idle-bound. This clone has no remote, so nothing was pushed and
nothing was deployed. No credential was used. Every request in this work went to a loopback
server built by `make_app()` or `web.wsgi:application` in this checkout or in a scratch copy,
and all of them are stopped.
