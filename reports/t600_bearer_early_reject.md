# T600 bearer early reject, measured 2026-12-09

The gate in `web/front.py` answers a wrong-token `POST /extract` from the header block, before
the body reaches the origin, and the run that proves it passes 13 of 13 checks with
`"ok": true` in `evidence/t600/run.json`. Twenty wrong-token POSTs returned 401 with a
`write_bytes` delta of 0 in both the gate and the origin. A request that declares a 20 MiB
body and sends none was answered in 0.5 ms with 0 body bytes written. A right-token request
through the gate and straight to the origin returned the same 1122 bytes, sha256
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`, and no temp file was
left in either TMPDIR or the upload directory.

## Command that produced the numbers

    cd /home/liskov/work/repos/naijaocr
    .venv/bin/python scripts/probe_t600.py

The probe starts its own origin and gate on free loopback ports and writes
`evidence/t600/run.json` plus `evidence/t600/{origin,gate}.log`. The run recorded there
started at 2026-12-09T15:01:35.823+00:00 and ended at 15:01:36.669+00:00. The two process
commands it captured were:

    .venv/bin/python -m waitress --listen=127.0.0.1:58399 --threads=4 --backlog=64 \
        --connection-limit=64 --channel-timeout=30 --cleanup-interval=10 \
        --max-request-body-size=22020096 --max-request-header-size=65536 \
        --ident=ec8achecker --no-expose-tracebacks web.wsgi:application

    .venv/bin/python -m web.front --listen=127.0.0.1:41773 --upstream=127.0.0.1:58399 \
        --max-header-bytes=65536 --linger-timeout=5 --linger-max-bytes=8388608 \
        --max-connections=64

The origin ran commit `7e40311`; the gate ran the working tree of branch
`t600-bearer-early-reject`. Ports are chosen per run and are not fixed.

## Measured numbers

    control, wrong token straight to waitress, 614,550-byte body
      status              401
      write_bytes         +622,592 (block-rounded spool of the body: the cost the gate removes)
      wchar               +614,555

    20 wrong-token POSTs through the gate, 614,550-byte body
      status              401 on all 20
      body                66 bytes, {"error": "unauthorized", "message": "a bearer token is required"}
      gate write_bytes    0 on every request
      origin write_bytes  0 on every request
      gate wchar          0 on every request
      origin wchar        0 on every request
      latency             0.8 ms to 2.3 ms

    head-only wrong token, declares 20,971,520 bytes, sends none
      status              HTTP/1.1 401 Unauthorized
      answered in         0.0005 s
      body bytes sent     0
      timed out           no

    wrong token, head only, then all 614,550 body bytes written
      401 read at          0.0005 s with 0 body bytes sent
      then                 all 614,550 bytes accepted and drained, send error null
      write_bytes          gate 0, origin 0

    right token, fixtures/sample_sheet_stub.png, gate vs direct
      status              200 / 200
      body                1122 bytes / 1122 bytes
      sha256              f23881b5...5363f1 on both (the figure scripts/smoke.sh pins)
      difference          the gate's response carries Connection: close

    GET /health through gate vs direct
      status              200 / 200, same JSON body

    temp files            gate TMPDIR 0 entries, origin TMPDIR 0 entries, upload dir 0 entries

The full per-request record, including the `/proc/<pid>/io` samples for each of the 20
requests, is in `evidence/t600/run.json`.

## What was committed

Commit `a6212af` on branch `t600-bearer-early-reject`, parent `7e40311`:

    web/auth.py            one bearer comparison shared by the app and the gate
    web/front.py           the gate: request line and header block only, 401 on wrong or absent
                           token, forward with Connection: close otherwise
    web/service.py         the two auth functions delegate to web/auth.py, unused hmac import dropped
    tests/test_web_front.py  seven tests, including the two this ticket names:
                           GateOverTheWireTest.test_wrong_token_is_refused_before_the_body_is_sent
                           GateOverTheWireTest.test_right_token_is_forwarded_and_the_answer_is_unchanged
    Makefile               tests/test_web_front.py added to TEST_FILES

The 401-before-body test asserts the client reads `HTTP/1.1 401 Unauthorized` at the moment
it has sent zero body bytes, then writes the full body and reads the same 401 back with no
reset. The 200-with-token test asserts status, body bytes and sha256 equality between the
gate and the origin, and that the only header difference is `Connection: close`.

## What is verified

The full suite and a fresh probe run were executed on this host on 2026-12-09:

    .venv/bin/python -m unittest tests.test_web_front -v
    Ran 7 tests in 2.056s, OK

    .venv/bin/python scripts/probe_t600.py --evidence <scratch dir>
    13 of 13 checks PASS, run.json "ok": true, exit 0

The second probe run wrote outside the repository so the committed `evidence/t600/run.json`
stays exactly as the commit holds it. Its numbers matched the committed run: 20 of 20
refusals 401, zero `write_bytes` in both processes, right-token sha256 unchanged.

## What is not claimed

Nothing is deployed and nothing is pushed. The gate is a second process; the unit in
`deploy/` still starts one process on 127.0.0.1:8000. When the gate is deployed the public
tunnel must target the gate's listen port, not the origin's 8140, or a wrong-token request
reaches waitress and spools its body to disk before the app refuses it. The origin's own 401
stays as the second line of defence if the gate unit stops.

waitress's buffering is unchanged. The gate only guarantees a refused request never reaches
it. The gate's token comes from `EC8A_EXTRACT_TOKEN`, so rotation means restarting both
processes.

Liskov Anda
