# Deploy handoff supplement: the production WSGI entry point (T440)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T440 (engineering). Supplements evidence/DEPLOY_HANDOFF_T422.md and does not replace it.
Repo: /home/liskov/work/repos/naijaocr
Branch: t432-wsgi-entry at cc0737cb4ac09ac23faf6850e180484dacee0010 (cc0737c)
Scope: handoff document only. Nothing was pushed and nothing was deployed, and no runtime code was changed by this supplement.

## 1. Result

The line in DEPLOY_HANDOFF_T422.md that says the tree has no production server config is retired by cc0737c. That commit adds `web/wsgi.py`, which binds the app as `application`, and `scripts/serve_prod.sh`, which starts that module on loopback and prints which server answered. The app target for a deploy is `web.wsgi:application`. The rest of the T422 handoff still stands, including its tip d6f7193 being the last commit on the shipping line before this one.

## 2. The exact lines this supplement retires

Three passages in evidence/DEPLOY_HANDOFF_T422.md are now wrong on this branch. Each is quoted, then stated as it now reads.

Section 11, under "Not verified, and not claimed", line 317:

    - No production WSGI server was involved. Every request went to wsgiref.simple_server or to the callable directly, on loopback. The tree has one route and no deployment config.

The first sentence is still true of the T422 measurements and stays true of this supplement's measurement. The last clause, "no deployment config", is false at cc0737c. The tree now holds a production entry point and a script that starts it. It still holds no gunicorn or waitress config file, no supervisor unit, no TLS and no proxy.

Section 9, line 251, the rollback start command:

    python3.12 -m web.service            # 127.0.0.1:8000

`web.service` still has a `__main__` block, so that command still runs. The supported way to start the route is now `scripts/serve_prod.sh`, which serves the same app through `web.wsgi:application` and prints which server it used. A rollback that keeps this entry point should use the script.

Section 10, "Reference", lists no app target because the T422 tree had none. The app target is added in section 3 below.

web/README.md carried the same "no deployment config" claim, and cc0737c corrected it in place: the sentence now reads "and any deployment config beyond the loopback script above". That file is code-adjacent and is not repeated here.

## 3. App target

    web.wsgi:application

`web/wsgi.py` imports `make_app` from `web/service.py` and binds the call at module level:

    from web.service import ROUTE, make_app
    application = make_app()

`application` is the attribute name gunicorn loads when it is given no callable. The module builds no server, reads no host, port or worker count, and starts nothing at import, so the object a worker imports is only the app. `make_app` is called with no argument, so the extractor is `reader.extract`'s default, which is `stub_extract`.

That app object is the one the T422 handoff measured. `web/service.py` has the same sha256 at cc0737c as at d6f7193, `ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748`, so the route behind `application` is the route T422 describes, unmodified.

Hashes at cc0737c, `sha256sum` from the repository root:

    web/wsgi.py                97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d
    scripts/serve_prod.sh      80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469
    tests/test_wsgi_entry.py   517a7a1377645ae9004979c09fad4fe3daa6b06a067bfd46b60f69249f731329
    Makefile                   9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    web/service.py             ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748

## 4. The serve_prod.sh invocation

The script takes host and port as arguments, defaults them to 127.0.0.1 and 8000, and reads the interpreter from `PYTHON`, defaulting to python3.12. The invocation used for the measurement below, run from the repository root:

    PYTHON=python3.12 /usr/bin/time -v scripts/serve_prod.sh 127.0.0.1 18511

The script picks the server by probing imports in the order gunicorn, waitress, wsgiref, and prints the choice and the command line on stderr before it starts. These are its three executable lines, quoted from the file at cc0737c:

    exec "$PYTHON" -m gunicorn --bind "$HOST:$PORT" --access-logfile - web.wsgi:application
    exec "$PYTHON" -m waitress --listen="$HOST:$PORT" web.wsgi:application
    exec "$PYTHON" -m web.wsgi

On a host with gunicorn installed, that first line is the whole deploy command, with `web.wsgi:application` naming the app. On this host neither production server is importable under either interpreter, which T432 recorded and which I re-checked:

    $ python3.12 -c "import gunicorn"    ModuleNotFoundError    exit 1
    $ python3.12 -c "import waitress"     ModuleNotFoundError    exit 1

So the third branch ran, and the script said so before serving:

    server: wsgiref (gunicorn and waitress are not importable under python3.12)
    command: HOST=127.0.0.1 PORT=18511 python3.12 -m web.wsgi

The gunicorn and waitress branches have never been executed on this tree. They are read code, not tested code, and this supplement does not change that.

## 5. The recorded request

Run for this ticket in a detached worktree at cc0737c on 9 December 2026 at 01:27 WAT. The worktree was `/home/liskov/.hermes/cache/scratch/t440/wt`, checked out at cc0737cb4ac09ac23faf6850e180484dacee0010.

Request:

    curl -sS -X POST -F image=@fixtures/sample_sheet_stub.png \
         http://127.0.0.1:18511/extract

Response:

    HTTP/1.0 200 OK
    Date: Wed, 09 Dec 2026 00:27:24 GMT
    Server: WSGIServer/0.2 CPython/3.12.3
    Content-Type: application/json
    Content-Length: 1122

    response body       1122 bytes
    body sha256         f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    fixture sha256      9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

That is the T432 figure to the character. T432 recorded `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1` at 1122 bytes from two separate server processes on ports 18413 and 18414, and this run reproduces it from a third process on port 18511. The body's top-level keys are `checks`, `fields`, `first_seen`, `image_sha256`, `provenance`, `rows`, `sheet_id`, `status` and `unread_rows`, with `sheet_id` `024-13-04-006` and `status` `COMPLETE`. The extractor is still `stub_extract`, so a 200 means the upload arrived intact, the route ran through the entry point and the record satisfies the contract. It does not mean anything was read off the sheet.

The full suite on this tree at cc0737c, under python3.12: `make check PYTHON=python3.12` ran 37 tests in 7.565s and reported OK, exit 0. The 37th is `tests/test_wsgi_entry.py`, which imports the entry point in a fresh interpreter and calls it against `GET /extract` to require the route's own 405.

## 6. Peak RSS

Two readings from the run above, on one worker process answering that one 1,122-byte response:

    /usr/bin/time -v "Maximum resident set size"   31,088 kB  (30.4 MiB)
    /proc/<pid>/status VmHWM, read 2 s after request   27,416 kB  (26.8 MiB)

T432 recorded 31,096 kB and 27,312 kB for the same request through the same branch of the same script. The spread is 8 kB on the `time` figure and 104 kB on the `VmHWM` figure, which is allocator and import-order noise, not a change in behaviour: `web/service.py`, `web/wsgi.py` and `scripts/serve_prod.sh` are byte-identical to the files T432 measured, by the hashes in section 3.

The larger figure is the number to use as the ceiling, so the peak RSS carried forward is 31,088 kB (30.4 MiB) per worker for one request. `ru_maxrss` is the process's lifetime maximum and `VmHWM` is the kernel high-water mark read through `/proc`, and the two disagree in both runs. This is wsgiref: one process, one request at a time, no preload, no worker pool. T422's per-request body figures, 1.15 MiB traced peak cold for a 20 MiB upload, are unaffected, because `web/service.py` and `reader/pipeline.py` are the same bytes.

A gunicorn worker's RSS was not measured, because gunicorn is not installed here. Do not carry 31,088 kB across to a gunicorn worker with a different interpreter and dependency set.

## 7. What a real host still needs

One line each, and none of these exists in the tree at cc0737c:

- Bind address: a decision and a firewall rule. The script binds 127.0.0.1 by default and the route has no proxy in front of it, so a real host must choose 0.0.0.0 or a proxy socket and open only that.
- Process manager: a supervisor with a restart policy, a worker count and a graceful reload, such as a systemd unit running `python3.12 -m gunicorn --bind ... --access-logfile - web.wsgi:application`, which is unwritten here.
- TLS termination: a terminator in front of the app with a certificate and a redirect from plain HTTP, since neither wsgiref nor this script speaks TLS and the tree holds no proxy config.

Also absent, and needed before real traffic: gunicorn or waitress installed and pinned in requirements, a request size and timeout limit at the server, and logging that goes somewhere other than stderr.

## 8. Not claimed

- No production server was exercised. gunicorn and waitress are absent from this host under both interpreters, and the two branches of `serve_prod.sh` that would run them are unrun code.
- One request, one client, loopback, no concurrency, no keep-alive, no TLS, no supervisor, no restart policy. `serve_prod.sh` is a starting command, not a deployment.
- The measurement is from a detached worktree at cc0737c, not from a deployed host, and nothing was installed to make it run.
- The reply is HTTP/1.0 with no keep-alive because wsgiref answered. A production server's headers would differ.

## 9. Commit and state

Branch t432-wsgi-entry, one doc-only commit on top of cc0737cb4ac09ac23faf6850e180484dacee0010 that adds this file and nothing else. No remote is configured in this repository, nothing was pushed and nothing was deployed.

Integrity for the checkout: read `git rev-parse HEAD` and expect cc0737cb4ac09ac23faf6850e180484dacee0010, not whatever HEAD reads after this file lands.

Liskov Anda
