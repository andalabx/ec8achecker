BEARER_EARLY_REJECT — T600
==========================

A wrong-token `POST /extract` costs no disk write, and its 401 is written before the body
is read.

The fact this ticket acts on
----------------------------

At ad36f74 the route checks the bearer token first, and under `wsgiref` that check is the
first thing that happens. Under waitress it is not: waitress reads the request body and,
once it passes `inbuf_overflow` (512 KiB by default), spools it to a temp file before it
calls the WSGI app. T596 measured the consequence (`/home/rivest/work/security/evidence_t596`):

  twenty wrong-token POSTs, 618,496-byte multipart body, straight to waitress
    status          401 every time
    write_bytes     +618,496 per request (temp file)
    read/write      2,105,344 write_bytes during a held 5 MiB body
    temp file       `#5284282 (deleted)` open in the server's fd table

The app's check was right and in the right place, but by the time it ran the bytes had
already reached the disk.

What was added
--------------

  web/auth.py          one bearer check, moved out of `web/service.py` so the app and the
                       gate cannot drift: `AUTH_SCHEME`, `TOKEN_ENV`, `required_token()`,
                       `bearer_ok(header, token)`. Same constant-time comparison.
  web/front.py         the gate. Reads the request line and header block only (capped at
                       64 KiB), answers the app's own 401 when `POST /extract` has no or a
                       wrong token, and forwards everything else to the waitress origin
                       unchanged. `python -m web.front --listen 127.0.0.1:18000
                       --upstream 127.0.0.1:8000`, token from `EC8A_EXTRACT_TOKEN`.
  web/service.py       the two auth functions now delegate to `web/auth.py`. The route is
                       otherwise untouched: it still checks after waitress has buffered,
                       so it is still the second line of defence.
  tests/test_web_front.py   seven tests: header-time refusal with zero body bytes sent,
                       drain-not-reset after the 401, right-token 200 equal to the
                       origin's, ungated routes unchanged, no start without a token, and
                       the head-parsing helpers. `make check` now runs 51 tests, green.
  scripts/probe_t600.py     the T596 probe, re-pointed at the gate and sampling both
                       processes; a copy is in `evidence/t600/probe_t600.py`.

The gate never writes the body anywhere and never hands a keep-alive connection to the
origin: a forwarded request carries `Connection: close`, so one client connection carries
one gated request. That is what stops the second request on a connection from skipping the
gate. The visible cost is one added response header, `Connection: close`.

How it refuses
--------------

  1. read the head, stop at the blank line (64 KiB cap; beyond that, 431);
  2. `method == POST and path == /extract`: exactly one `Authorization` header, scheme
     compared case-insensitively, credential compared with `hmac.compare_digest`;
  3. wrong or absent: write `401 Unauthorized` with the app's own body
     (`{"error": "unauthorized", "message": "a bearer token is required"}`, 66 bytes) and
     `WWW-Authenticate: Bearer realm="/extract"`, shut the write side, then drain and
     discard incoming bytes for at most 5 s / 8 MiB so the client's own body does not
     produce an RST that eats the 401;
  4. right: open the origin, replay the head with hop-by-hop headers dropped and
     `Connection: close` added, then splice both directions with 64 KiB reads.

The measurements
----------------

Run 2026-12-09 15:01 WAT (14:01 UTC), `scripts/probe_t600.py`, origin 7e40311 (which
differs from ad36f74 in one evidence file only — `git diff --stat ad36f74 7e40311` is
`DEPLOY_HANDOFF_BEARER.md | 411 +`), waitress 3.0.2 with the unit's flags, gate default
flags. Full record: `evidence/t600/run.json`, logs `evidence/t600/{origin,gate}.log`.

  control, wrong token straight to the origin, 618,496-byte body
    status 401, write_bytes +622,592 (block-rounded: the T596 cost, reproduced)

  20 wrong-token POSTs, 618,496-byte body, through the gate
    status            401, all 20, body 66 bytes, identical to the app's 401
    gate write_bytes  0 on every request
    origin write_bytes 0 on every request
    file writes (wchar) 0 in both processes
    latency           0.8 ms – 2.3 ms per request

  head-only wrong-token POST, declares 20 MiB, sends none
    401 in 0.5 ms, zero body bytes sent, no timeout

  wrong-token POST, head only, then the whole 614,550-byte body written afterwards
    401 read at 0.5 ms with 0 body bytes sent; all 614,550 bytes then accepted and
    drained with no send error; write_bytes 0 in gate and origin

  right token, `fixtures/sample_sheet_stub.png`, through gate vs direct
    status 200 / 200, 1122 bytes / 1122 bytes,
    sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1 for both
    (the figure `scripts/smoke.sh` pins); Content-Type, Content-Length and Server equal.
    The gate's response adds `Connection: close`; that is the only difference.

  GET /health through gate vs direct
    200, same JSON body in both; the gate's answer adds `Connection: close`

  temp dirs
    origin TMPDIR 0 entries, gate TMPDIR 0 entries, upload dir 0 entries, before and
    after the whole run

  concurrency sanity, not part of run.json
    40 concurrent POSTs through the gate: 20 with the token, 20 without → 20×200, 20×401,
    slowest 0.10 s. The gate is thread-per-connection with a 64-connection cap.

`/proc/<pid>/io` on this host does not count TCP writes in `wchar` — measured directly: a
1 MB `sendall` to a loopback peer moves `wchar` by 0 and a 1 MB file write moves it by
1,000,000. So the zero rows above mean "no file I/O", and `write_bytes` is the figure the
ticket asks for.

What this does not do
---------------------

  - It is not deployed. Nothing is installed on a host; the unit in `deploy/` still starts
    one process on 127.0.0.1:8000, and its comment ("a proxy or a firewall rule publishes
    it") is what this gate is. A deploy adds a second unit, for example:

        ExecStart=/srv/ec8achecker/venv/bin/python -m web.front \
            --listen=127.0.0.1:8080 --upstream=127.0.0.1:8000
        Environment=EC8A_EXTRACT_TOKEN=<the same token the origin gets>

    and publishes 8080 instead of 8000. The origin's own 401 stays as the second line of
    defence if that unit is ever stopped.
  - It does not remove waitress's buffering; it makes a refused request never reach it.
  - Connections are one request each, so a client pays a TCP handshake per request. The
    app's own 20-concurrent behaviour behind the gate is the origin's, not the gate's.
  - The gate's token is the environment variable, not a file. Rotation means restarting
    both processes, as it already did for the app alone.
  - `Authorization` twice is refused. The app sees one joined header through waitress and
    would compare whatever waitress produced; two credentials are treated as a wrong one.

Reproduce
---------

    cd /home/liskov/work/repos/naijaocr
    .venv/bin/python scripts/probe_t600.py        # writes evidence/t600/run.json, exit 0
    make check PYTHON=.venv/bin/python            # 51 tests
    scripts/smoke.sh --python .venv/bin/python    # pinned 1122 bytes / f23881b5...5363f1

  The probe starts its own origin and gate on free loopback ports with the unit's waitress
  flags, so it needs no running server. `.venv` had no Pillow, and `tests/test_image_budget.py`
  imports it (`requirements-dev.txt` lists it); Pillow 13.0.0 was installed into `.venv` to
  run `make check`, which is an environment fix, not part of this change.

Files, no push
--------------

  branch    t600-bearer-early-reject, off 7e40311
  added     web/auth.py, web/front.py, tests/test_web_front.py, scripts/probe_t600.py,
            evidence/t600/{probe_t600.py,run.json,origin.log,gate.log}
  changed   web/service.py (auth delegated to web/auth.py, unused `hmac` import dropped),
            Makefile (the new test file)
  nothing pushed, as the ticket says.
