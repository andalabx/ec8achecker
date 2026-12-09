# Host runbook: EC8AChecker extract route

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T449 (engineering)
Repo: /home/liskov/work/repos/naijaocr, branch `t447-waitress`
Commit: the T449 commit that adds this file, on top of d127ac0. Read it with
`git log -1 --format=%H -- deploy/HOST_RUNBOOK.md`; this file does not name its own sha, because
naming it would change it. The runtime files (`web/`, `reader/`, `schema/`, `Makefile`) are
byte-identical to d127ac0, so the app under the unit is the tree T447 measured.
Artifacts: this file, `deploy/ec8achecker.service`, `requirements-prod.txt`
Verification transcript: `reports/host_runbook_verification.txt` (section numbers below refer to it)

Scope: documents and config only. Nothing was installed beyond the venv T447 built, nothing was
pushed and nothing was deployed. No host in this fleet has the layout below; the unit is a draft
that has been parsed, not enabled.

## 1. What runs, and where the pieces are

One WSGI app, `web.wsgi:application`, served by waitress 3.0.2 on `127.0.0.1:8000`. One route,
`POST /extract`: a multipart body with one `image` part goes in, a record that satisfies
`schema/record.schema.json` comes out. Everything below is about keeping that process alive and
replacing it safely.

T440 section 7 listed what a real host still needs beyond the loopback script: a bind decision, a
process manager with a restart policy, and TLS termination — and named as also absent "gunicorn or
waitress installed and pinned in requirements, a request size and timeout limit at the server, and
logging that goes somewhere other than stderr". This ticket closes the pin (section 2), the request
size limit and the idle timeout (section 6), and sends stderr to the journal (section 7). It does
not close TLS, the access log, or a wall-clock request deadline; see section 12.

## 2. The pinned dependency set

`requirements-prod.txt` pins the runtime closure of the two imports the app needs — `jsonschema`
for the record contract and `waitress` for the server — each to an exact version and to the sha256
of one wheel, under `--require-hashes`.

    attrs==26.1.0                    transitive of jsonschema and referencing
    jsonschema==4.26.0               record validation
    jsonschema-specifications==2025.9.1
    referencing==0.37.0
    rpds-py==2026.9.1                compiled wheel; see the platform note below
    typing-extensions==4.16.0        referenced only on Python < 3.13, and this set is 3.12
    waitress==3.0.2                  the WSGI server

Versions were read from the venv T447 built (`/home/liskov/work/repos/naijaocr/.venv`, python
3.12.3, pip 26.3). Hashes were taken from wheels fetched with
`pip download --no-deps --only-binary=:all:`, not from the installed tree, so each hash names a
file a host can re-fetch and verify. The waitress hash is the same one T447 recorded in
`requirements-server.txt` and in `reports/extract_load20_waitress.txt`:
`c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e`.

Platform: `rpds-py` is compiled, so its hash is the CPython 3.12 manylinux x86_64 wheel
(`cp312-cp312-manylinux_2_17_x86_64`). On another Python minor or CPU, pip refuses this file
instead of installing an unverified wheel — that is the intended behaviour. Re-resolve on that
platform and commit the new hash; do not relax `--require-hashes`.

pip, setuptools and wheel are not pinned: they are the venv bootstrap, not the app.

Proof, transcript section 0 and 8:

- `pip download --no-cache-dir --require-hashes -r requirements-prod.txt` exits 0 and the seven
  downloaded files hash to the pins.
- the same file with one hex digit of the waitress hash flipped exits 1 with
  `ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE`, so the pin is not
  decorative.

## 3. Host layout

    /srv/ec8achecker/
      venv/                     shared venv, built once per dependency set
      releases/
        <sha>/                  git checkout at a known sha, read-only to the service user
        <older sha>/            keep the previous release for rollback
      current -> releases/<sha>      symlink, swapped atomically on deploy
    /etc/systemd/system/ec8achecker.service
    /tmp/naijaocr-upload-*      one per in-flight upload, removed when the request ends

The venv sits outside the release directories on purpose: a rollback swaps code and leaves the
pinned dependency set where it was. The venv is not relocatable (its console scripts carry an
absolute shebang), which is why section 4 runs `python -m waitress` and never
`.venv/bin/waitress-serve`.

## 4. First install (commands for the host, none of them run here)

    useradd --system --home /srv/ec8achecker --shell /usr/sbin/nologin ec8a
    install -d -o ec8a -g ec8a /srv/ec8achecker/releases
    SHA=<sha being deployed>                       # full 40-hex sha, not a branch name
    sudo -u ec8a git clone <repo> /srv/ec8achecker/releases/$SHA
    sudo -u ec8a git -C /srv/ec8achecker/releases/$SHA checkout $SHA

    python3.12 -m venv /srv/ec8achecker/venv
    /srv/ec8achecker/venv/bin/python -m pip install --require-hashes \
        -r /srv/ec8achecker/releases/$SHA/requirements-prod.txt
    /srv/ec8achecker/venv/bin/python -m pip check

    ln -sfn /srv/ec8achecker/releases/$SHA /srv/ec8achecker/current
    install -m 0644 /srv/ec8achecker/current/deploy/ec8achecker.service \
        /etc/systemd/system/ec8achecker.service
    systemctl daemon-reload
    systemctl enable --now ec8achecker

`pip check` matters: it is the one command that notices a dependency the pinning missed.

This venv is the server venv only. `make check` (the test suite, section 13) needs Pillow, which is
a test dependency and not in the production set, so run the suite from a dev venv or the system
interpreter rather than inside `/srv/ec8achecker/venv`.

## 5. The unit

`deploy/ec8achecker.service` is the draft. It names the interpreter by path, the app as
`web.wsgi:application`, and sets the limits in section 6 as flags on the command line so the unit
file is the single place an operator reads them.

    ExecStart=/srv/ec8achecker/venv/bin/python -m waitress \
        --listen=127.0.0.1:8000 --threads=4 --backlog=64 --connection-limit=64 \
        --channel-timeout=30 --cleanup-interval=10 \
        --max-request-body-size=22020096 --max-request-header-size=65536 \
        --ident=ec8achecker --no-expose-tracebacks web.wsgi:application

`Restart=on-failure`, `RestartSec=2`, `StartLimitBurst=5` in 60 s, `TimeoutStopSec=10`,
`KillSignal=SIGTERM`. Hardening: `NoNewPrivileges`, `ProtectSystem=full`, `ProtectHome`,
`PrivateDevices`, `RestrictAddressFamilies`, `LockPersonality`, `UMask=0027`. `PrivateTmp` is
deliberately not set: it would hide a leaked `/tmp/naijaocr-upload-*` file from the host, and that
file is the crash signal operations needs to see. `ProtectSystem=full` leaves `/tmp` writable for
the same reason the route needs it.

`systemd-analyze verify deploy/ec8achecker.service` on this machine reports exactly one fault about
this unit: `Command /srv/ec8achecker/venv/bin/python is not executable: No such file or
directory` — the host layout does not exist here. No syntax, section or directive error is
reported, so the file parses; it has never been started by systemd.

## 6. Request size and timeout limits

Both sides are listed, because a limit the client never meets is not a limit.

| limit | value | enforced by | what the client sees | verified |
|---|---|---|---|---|
| request body | 20,971,520 B (20 MiB) | route, `web/service.py` `MAX_UPLOAD_BYTES`, counted as bytes arrive and checked against `Content-Length` | 413, JSON `{"error": "too_large"}` | transcript §5, 20,971,521 B body → 413 `too_large` |
| request body | 22,020,096 B (21 MiB) | waitress `--max-request-body-size` | 413, plain text `Request Entity Too Large / exceeds max_body of 22020096` | transcript §5, 22,020,098 B body → 413 plain text |
| request headers | 65,536 B total | waitress `--max-request-header-size` | 431, plain text `Request Header Fields Too Large / exceeds max_header of 65536` | transcript §5b, 70 KiB of headers → 431 |
| part header block | 65,536 B (64 KiB) per block, at most | route, `MAX_PART_HEADER_BYTES`, counted as the block is read and checked before each byte is kept | 413, JSON `{"error": "too_large"}` | T456: 65,536 B → 200, 65,537 B → 413 `too_large`, 70,087 B → 413 `too_large` |
| idle connection | 30 s inactive, reaped within 10 s | waitress `--channel-timeout` + `--cleanup-interval` | connection closed, no response | transcript §6, closed after 39.1 s |
| wall-clock request deadline | none anywhere in this stack | — | nothing | see section 12 |
| image pixel budget | 40,000,000 px, 20,000 px per side | route via `reader.MAX_IMAGE_PIXELS` / `MAX_IMAGE_SIDE`, from the header, before decode | 413, JSON `{"error": "image_too_large"}` | T447 probe, reports/extract_load20_waitress.txt |
| concurrency | 4 threads, 64 open channels, backlog 64 | waitress `--threads`, `--connection-limit`, `--backlog` | beyond 64 channels waitress stops accepting | not load-tested |

The server body cap is deliberately 1 MiB above the route's cap. A body of exactly 20 MiB is legal
to the route, and the cap that answers it has to be the route's, so the JSON error key the contract
documents is what a client actually receives. A body over 21 MiB is refused by the server before
the app sees it, with a plain-text 413 that carries no error key; a client that needs the JSON
contract must stay at or under 20 MiB.

One defect in the table, and one entry T456 closed:

- ~~The part header block cap does not hold at 64 KiB.~~ Closed by T456. `_read_part_headers`
  now counts the bytes of the block as it takes them and refuses the byte past
  `MAX_PART_HEADER_BYTES`, so the cap holds whatever fill the terminator arrives in: 65,536 B is
  admitted, 65,537 B is 413 `too_large`. The refusal is the request-level `too_large` and no
  longer `truncated_body`, so a client can tell an oversized header block from a body that ends
  early. Measured in `evidence/part_header_bound.md`; the 70,087 B block that transcript §5c
  recorded as admitted (200) is 413 `too_large` on this tree.
- There is no wall-clock request deadline in waitress 3.0.2 and none in the route. `channel-timeout`
  closes connections that are idle, so a slow but progressing upload is never timed out, and a
  request that stalls in the extractor is not killed. A deadline has to come from a proxy in front
  (`proxy_read_timeout`) or from a change in the app.

Capacity implied by these numbers: at most 4 concurrent uploads (4 threads), each holding one temp
file of up to 20 MiB, so ≤80 MiB of `/tmp`; peak RSS measured at 23.8 MiB for the whole process on
T447's 20-request run. Sizing beyond that is unmeasured.

## 7. Logs

| what | where | how to read it |
|---|---|---|
| process stdout/stderr: startup line, unhandled exceptions, waitress warnings | systemd journal, identifier `ec8achecker` | `journalctl -u ec8achecker -n 100 --no-pager` |
| journal persistence across reboot | `/var/log/journal/` if `Storage=persistent` (or `auto` with a writable `/var/log/journal`); otherwise `/run/log/journal/` and lost on reboot | `journalctl --disk-usage`, `journalctl -u ec8achecker --since -1h` |
| per-request access log | **does not exist** | see below |
| upload temp files | `/tmp/naijaocr-upload-*`, one per in-flight request, unlinked when the request ends | `ls -l /tmp/naijaocr-upload-*` |

waitress 3.0.2 has no access-log option at all: `waitress-serve --help` on the pinned wheel lists
no `--access-log`, and the package contains no request-logging code (the only `access` in it is a
lock comment in `channel.py`). T447 saw the same thing from the outside — "This server wrote no
per-request access log, so there is no log cross-check." So this ticket moves stderr into the
journal, which is what T440 asked for, and does not produce request logs. Options, none taken here:
put nginx in front and log there, or add a WSGI middleware that logs method, path, status and
duration. Until one of them lands, request volume and error rates can only be estimated from the
route's own responses, not read off the host.

Leftover `/tmp/naijaocr-upload-*` files are the signal of a request that died mid-flight (OOM,
SIGKILL, crash). They are never cleaned up by the route on a hard kill; a periodic host sweep is
the operator's job until something owns it.

## 8. Health check

One command, and it must print `405`:

    curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/extract

405 is the route's own answer to a `GET`: it proves the socket is open, the interpreter started,
`web.wsgi` imported, and the app answered. A 404 would mean something answered but not this app; a
connection refusal means the process is down. Exit status is meaningful too:

    test "$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/extract)" = 405

Use that form in any wrapper; `curl -f` cannot be used, because 405 is an error to curl. Transcript
§3 records the passing run. The health check is loopback-only; from another host, point it at
whatever publishes the port and expect the same 405 unless a proxy rewrites it.

## 9. One-request smoke test

From the release directory, on the host, with the fixture that is in the repo:

    cd /srv/ec8achecker/current
    curl -sS -D /tmp/smoke.hdr -o /tmp/smoke.json -w '%{http_code}\n' \
        -X POST -F image=@fixtures/sample_sheet_stub.png http://127.0.0.1:8000/extract
    sha256sum /tmp/smoke.json

Pass condition: `200`, `Server: ec8achecker`, and

    1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

That body is the record for sheet `024-13-04-006`, status `COMPLETE`, with keys `checks`, `fields`,
`first_seen`, `image_sha256`, `provenance`, `rows`, `sheet_id`, `status`, `unread_rows`. The same
bytes and the same hash were recorded by T432, T440 and T447, so a different hash means the deploy
is not the tree it claims to be — compare `git rev-parse HEAD` before debugging the app.

The extractor behind the route is still `stub_extract`: a 200 proves the upload arrived, was
bounded, went through the route and satisfied the contract. It does not prove a sheet was read.

Transcript §4 is this exact request against the unit's flags.

## 10. Restart, stop, and what happens to in-flight work

    systemctl restart ec8achecker         # stop, then start; unit changes need daemon-reload first
    systemctl stop ec8achecker
    systemctl status ec8achecker --no-pager
    journalctl -u ec8achecker -n 50 --no-pager

After any restart, run the health check (section 8) and the smoke test (section 9). A restart is
not graceful: waitress has no reload or drain, SIGTERM stops the listener and the process exits
with the unit's `TimeoutStopSec=10` as the ceiling, so a request in flight at that moment is lost
from the client's point of view. Nothing in this tree retries or queues. Restart between requests,
or accept losing them.

If the unit will not start, in this order: `systemctl status` (exit code and the last stderr
line), `journalctl -u ec8achecker -n 100`, `ss -ltnp | grep ':8000'` (port taken by something
else), then `/srv/ec8achecker/venv/bin/python -m pip check` and
`ls -l /srv/ec8achecker/current` (a symlink pointing at a missing release looks exactly like a
broken app).

## 11. Rollback

Releases are directories under `/srv/ec8achecker/releases`, `current` is a symlink, and the venv
does not move. Rollback is a symlink swap and a restart.

    PREV=<sha of the release that was serving before the deploy>
    readlink -f /srv/ec8achecker/current      # record what is serving now
    systemctl stop ec8achecker
    ln -sfn /srv/ec8achecker/releases/$PREV /srv/ec8achecker/current.new
    mv -T /srv/ec8achecker/current.new /srv/ec8achecker/current
    systemctl start ec8achecker
    curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/extract    # expect 405
    # then section 9's smoke test, and compare the body hash with the one the previous
    # release recorded

`mv -T` makes the swap atomic; `ln -sfn` alone is replace-in-place on some systems and leaves a
window where `current` points at nothing. Order matters: stop before the swap, start after, so no
worker imports a module set that is being replaced under it.

Roll back the venv only if the rollback target needs a different dependency set:

    /srv/ec8achecker/venv/bin/python -m pip install --require-hashes \
        -r /srv/ec8achecker/releases/$PREV/requirements-prod.txt
    /srv/ec8achecker/venv/bin/python -m pip check

`requirements-prod.txt` is identical across T449-era releases, so a normal rollback does not touch
it. If a rollback does change it, record the hash of the file you installed and the output of `pip
check` with the incident — that is the only evidence of what the host was running.

Keep the last two releases and delete older ones by hand; nothing prunes them.

## 12. Still absent

- TLS termination and a proxy in front. The unit binds loopback for exactly this reason; publishing
  `0.0.0.0:8000` without a terminator puts uploaded sheets on the wire in clear text.
- An access log (section 7) and any per-request metric.
- A wall-clock request deadline (section 6); waitress has none, the route has none.
- Authentication, authorisation and rate limiting. One route, no identity, no quota.
- A part-header cap that holds at 64 KiB (section 6, second defect) — a code fix.
- Cleanup of `/tmp/naijaocr-upload-*` after a hard kill.
- Any systemd start, any `systemctl enable`, any restart policy under real load: the unit has been
  parsed and its command line has been run by hand, nothing more.

## 13. Re-running the verification

    bash ~/.hermes/cache/scratch/t449_verify.sh    # source of reports/host_runbook_verification.txt

It starts the repo `.venv` python on 127.0.0.1:8000 with the unit's flags (the interpreter path is
this host's, since `/srv/ec8achecker/venv` does not exist here), checks the pin twice, and stops
the process with SIGTERM. It installs nothing and writes only under
`/home/liskov/.hermes/cache/scratch/t449_verify`.

The test suite is not runnable in the server venv: `make check PYTHON=.venv/bin/python` fails at
import with `ModuleNotFoundError: No module named 'PIL'`, because Pillow is a test-only dependency
in `requirements-dev.txt` and the production set in section 2 deliberately excludes it. Run the
suite on a dev interpreter — `make check PYTHON=python3.12` ran 37 tests, OK, while this file was
written — and keep the server venv to `requirements-prod.txt`.

## 14. Not claimed

- No host was provisioned, no unit was installed or enabled, no TLS, no proxy, no DNS.
- The limits are measured through one client on loopback, sequentially, not under concurrency: 4
  threads and 64 channels are configuration, not a proven capacity.
- The health check and the smoke test were run by hand against a process started by hand; they have
  not been exercised by systemd's `ExecStartPre`, a watchdog, or a monitoring system.
- The 200 on the 70 KiB part-header block and the 431 on oversized headers are this ticket's
  measurements on this tree, not a review of every framing path in the route.

Liskov Anda
