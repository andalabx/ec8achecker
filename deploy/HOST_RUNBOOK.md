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

Amended by T477 (engineering) on branch `t461-idle-bound`: section 8 now carries the `GET /health`
readiness probe T469 proved at b5d11f9, its four body keys, and the measured peak RSS. The probe's
raw record is `reports/health_probe.txt`. Nothing else in this file changed in that ticket.

Amended by T496 (engineering) on branch `t490-check-smoke`: section 9 now names `make check-smoke` as
the first command, keeps `scripts/smoke.sh` as the direct fallback with one line on when each is the
right call, and states the red run's exit 2 beside the pinned 1122-byte `f23881b5` body. The
transcripts behind that wording are in `reports/runbook_check_smoke/`. Nothing else in this file
changed in that ticket.

Amended by T506 (engineering) on branch `t490-check-smoke`: section 9 now names the exact python3.12
invocation T500 measured for the target, gives the host path that replaces the measurement venv, and
states that both rows of the two-interpreter matrix were green on the pinned body. The matrix is
`reports/check_smoke_matrix.txt`; the handoff that carries it is `evidence/DEPLOY_HANDOFF_T500.md`.
Nothing else in this file changed in that ticket.

Amended by T521 (engineering) on branch `t521-smoke-matrix`: section 9 now names
`make check-smoke-matrix` and its third row, python3.14, with the command and the real three-row
output measured at 3fad1d9. The row script is `scripts/check_smoke_matrix.sh` and the transcripts
are in `reports/t521_smoke_matrix/`. Nothing else in this file changed in that ticket.

Amended by T541 (engineering) on branch `t541-tunnel-runbook`: section 10.1 is new and carries the
cold start, probe, kill and restart commands for the public quick tunnel that T538 scripted, with
the pid and URL file paths and the one cold start measured from no tunnel process; section 12 gains
one line for what that tunnel does not cover. The transcript is `reports/tunnel_coldstart.txt`.
Nothing else in this file changed in that ticket.

Amended by T549 (engineering) on branch `t549-tunnel-supervisor`: section 10.1 now names
`scripts/tunnel_supervisor.sh`, which restarts cloudflared when it exits instead of leaving the URL
dead until someone runs `start` again, and section 12 stops saying nothing restarts the tunnel. The
transcript is `reports/tunnel_supervisor.txt`. Nothing else in this file changed in that ticket.

Amended by T552 (engineering) on branch `t552-supervisor-runbook`: section 10.1's closing paragraph
became section 10.2, which carries the supervisor's commands, its state files, the order of a cold
start (origin first — the supervisor refuses a tunnel over a dead one), its restart policy as exit
codes, and its knobs; section 9 gains one pointer to it. The ticket named section 9 because that is
where the cold-start and restart commands were when it was written; in this tree they are 10.1, and
that is where the pointer's target sits. The commands were then followed from a cold shell with
nothing on :8140 and no tunnel, and the run is `reports/runbook_coldstart_from_text.txt`. Nothing
else in this file changed in that ticket.

Amended by T557 (engineering) on branch `t557-origin-death`: section 10.2 now says the supervisor
starts the origin itself when it is down and watches its `/health` while cloudflared runs, so one
`start` brings both halves up and a dead waitress is replaced on the same tunnel pid and URL; the
old check-only behaviour is kept behind `EC8A_ORIGIN_SUPERVISE=0` for a host where systemd owns the
origin. Section 12's line about an unsupervised origin is revised to match. The transcript is
`reports/tunnel_supervisor_origin_death.txt`. Nothing else in this file changed in that ticket.

Amended by T592 (engineering) on branch `t588-extract-bearer-token`: section 5.1 is new and carries
the token `POST /extract` now requires: how the unit gets it (an `EnvironmentFile=`, not an
`Environment=` line), how to rotate it (a restart, because the app reads it once at import), and
what each failure looks like (a unit that refuses to start without it, and a 401 beside a 200
`/health`). Section 4 sends the operator to that block before the first start, section 9's hand
`curl` sends the header, and section 12 stops claiming there is no authentication. The four live
results behind that wording were taken from a fresh clone of this branch at `1164f4b`, not from the
working tree, and are in `evidence/BEARER_GUARD.md`. Nothing else in this file changed in that
ticket.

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

Before the first start, create the token file: the app refuses to build without it, so
`systemctl enable --now` below would leave a `failed` unit and a restart loop. The block that writes
`/etc/ec8achecker/extract-token`, and the drop-in that hands it to the unit, are in section 5.1; run
them before this `install`.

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

### 5.1 The bearer token: provisioning, rotation, failure

`POST /extract` now requires an `Authorization` header with the `Bearer` scheme and the value of
`EC8A_EXTRACT_TOKEN` as its credential. That token is read once when the app is built (`make_app` in
`web/service.py`). There is no default and no fallback:
a process without the variable raises `RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing to start
with an unauthenticated /extract` and serves nothing, and a blank value is the same fact as an unset
one. `GET /health` is not gated, so the readiness probe in section 8.1 keeps answering while the
extract route is locked.

The four answers, measured from a fresh clone of this branch at `1164f4b` with one waitress 3.0.2
process under this unit's flags, and the fixture section 9 uses:

| request | status | body |
|---|---|---|
| `POST /extract`, no `Authorization` | 401, `Www-Authenticate: Bearer realm="/extract"` | 66 B, `{"error": "unauthorized", "message": "a bearer token is required"}` |
| `POST /extract`, `Bearer <wrong>` | 401, same header and body | the same 66 B, byte for byte |
| `POST /extract`, `Bearer <right>` | 200 | 1122 B, sha256 `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1` |
| `GET /health`, no `Authorization` | 200 | 132 B, `status` `ok` |

The 401 leaves no temp file: the gate runs before `Content-Type`, before `Content-Length` and before
`wsgi.input` is read, so a 20 MiB body sent without the token costs one header comparison and writes
nothing. The transcript, with the clone's provenance and the temp-file count, is
`evidence/BEARER_GUARD.md`.

Provisioning, as root, once per host and before the first start:

    install -d -m 0700 -o root -g root /etc/ec8achecker
    umask 077
    TMP=$(mktemp /etc/ec8achecker/.extract-token.XXXXXX)
    printf 'EC8A_EXTRACT_TOKEN=%s\n' \
        "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > "$TMP"
    chown root:root "$TMP" && chmod 0600 "$TMP"
    mv -T "$TMP" /etc/ec8achecker/extract-token

The file is one `KEY=value` line, 0600 root:root, in a directory only root can enter. systemd reads
it as PID 1 before it drops to `User=ec8a`, so the service user needs no read access to it and has
none. The app's environment still holds the value, because that is how the route gets it, and root
can read `/proc/<pid>/environ`; the mode protects the token from unprivileged users other than root
and the service account, which is the only thing a file mode can protect it from. The draft unit has
no `Environment=` or `EnvironmentFile=` line for this variable, so it needs one before it can ever
start. A drop-in, rather than an edit, leaves the shipped unit alone and survives the
`install -m 0644` in section 4:

    install -d -m 0755 /etc/systemd/system/ec8achecker.service.d
    printf '[Service]\nEnvironmentFile=/etc/ec8achecker/extract-token\n' \
        > /etc/systemd/system/ec8achecker.service.d/10-extract-token.conf
    systemctl daemon-reload

Use the file, not `Environment=`. An `Environment=` value is printed by
`systemctl show ec8achecker -p Environment` to any user and sits in a world-readable unit file under
`/etc/systemd/system`, where this file is root-only. Root can still read the value out of
`/proc/<pid>/environ`; nothing here defends against root.

The value must be one token with no spaces and no quotes. `token_urlsafe` is safe for this. The app
strips leading and trailing whitespace, so the newline `printf` writes is harmless; a space inside
the value is not, because the route splits the header on the first space and compares whatever came
before it. Do not put a second `EC8A_EXTRACT_TOKEN=` line in the file: systemd takes the last
assignment and the earlier one is silently dead.

Rotation is a restart, because the token is read once at build and `systemctl reload` is not defined
for this unit. There is one shared secret and no overlap set, so no order is free of failed requests:
a client moved to the new value gets 401 until the restart, and a client left on the old one gets 401
from that moment. Choose the moment rather than the order, then:

    TMP=$(mktemp /etc/ec8achecker/.extract-token.XXXXXX)
    printf 'EC8A_EXTRACT_TOKEN=%s\n' \
        "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > "$TMP"
    chown root:root "$TMP" && chmod 0600 "$TMP"
    mv -T "$TMP" /etc/ec8achecker/extract-token     # atomic: no window with half a file

    systemctl restart ec8achecker                   # the step that changes what the route accepts

    NEW=$(sed -n 's/^EC8A_EXTRACT_TOKEN=//p' /etc/ec8achecker/extract-token)
    OLD='<the value clients send today>'
    AUTH='Authorization: Bearer'

    curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/health          # 200
    curl -sS -o /dev/null -w '%{http_code}\n' -X POST \
        -H "$AUTH $OLD" \
        -F image=@fixtures/sample_sheet_stub.png http://127.0.0.1:8000/extract        # 401
    curl -sS -X POST -H "$AUTH $NEW" \
        -F image=@fixtures/sample_sheet_stub.png http://127.0.0.1:8000/extract \
        | tee /tmp/rotated.json | sha256sum          # f23881b5436f...5363f1
    wc -c < /tmp/rotated.json                       # 1122

The restart drops in-flight uploads (section 10), so rotate between requests. Keep the previous value
in a sealed record until every client has answered 200 with the new one: without it, a stale client
and a leaked credential look the same, and the credential that should be revoked cannot be told from
the one that must be restored.

A rollback does not touch the token: it lives in `/etc`, not in a release, and section 11's symlink
swap leaves it where it is. A release from before this gate ignores the variable entirely, so
rolling back to one makes `POST /extract` unauthenticated again. Write that down before the swap,
because the 200 that follows will not tell you.

Failure lines:

| symptom | what it is | first command |
|---|---|---|
| unit `failed`, journal ends `RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing to start with an unauthenticated /extract` | the file is missing or empty, or the drop-in is not loaded; the app refused to build and exited 1 | `ls -l /etc/ec8achecker/extract-token; systemctl cat ec8achecker` |
| the unit restarts every 2 s and then stays `failed` | the same cause; `StartLimitBurst=5` in 60 s is spent | fix the file, `systemctl reset-failed ec8achecker`, start |
| `/health` 200 and `/extract` 401 | not an outage: the process is up and the gate is working; the caller's credential is absent or wrong | repeat the client's request on loopback with the header spelled out, and compare |
| every request 401 immediately after a deploy | the client was never given the token, sends `Basic`, or a proxy dropped the header | the loopback call above; 200 there puts the loss between client and app, not in the route |
| 401 while the file holds the value the client sends | the process still has the pre-`mv` value: the restart did not happen or did not finish | `systemctl restart ec8achecker` |

The route does not log failed authentication. A 401 is written nowhere, not to the journal and not
to a file, so count them at the proxy, or add the access log section 12 still lists as absent. There
is no lockout and no rate limit on guesses; the only bound is the server's own connection and timeout
limits in section 6. Failed attempts cost one `hmac.compare_digest` and no disk.

To check which value the running process holds without printing it, compare digests of the value and
of the file's value, in that order:

    PID=$(systemctl show -p MainPID --value ec8achecker)
    tr '\0' '\n' < /proc/$PID/environ | sed -n 's/^EC8A_EXTRACT_TOKEN=//p' | tr -d '\n' | sha256sum
    sed -n 's/^EC8A_EXTRACT_TOKEN=//p' /etc/ec8achecker/extract-token | tr -d '\n' | sha256sum

Equal digests are the ordinary case. Unequal ones mean the file was rotated and the process was not
restarted. Comparing lengths instead would not catch that: every `token_urlsafe(32)` is 43
characters, so a rotation keeps the length and changes only the value. These lines need root, and the
first prints the digest of an empty string when the variable is absent from the process, which is the
case that also stops the unit from starting.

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

Two probes, and they answer different questions. The readiness probe (8.1) reports which release is
running and the two caps the route enforces; the liveness one-liner (8.2) proves the socket is open
and this app is the thing answering it. Wire 8.1 into a monitor and keep 8.2 for a quick check by
hand and for proxies that rewrite paths.

### 8.1 Readiness: `GET /health` (proved by T469)

One command, and it must print `200` and a JSON body:

    curl -sS --max-time 20 http://127.0.0.1:8000/health

Expected response, with `Content-Type: application/json`, 132 bytes when `status` is `ok`, keys
sorted, and `commit` the only value that changes between releases. The `Server` header is whatever
the process was told to identify as: the unit passes `--ident=ec8achecker`, while the probe records
quoted further down were taken from servers started without that flag and show `Server: waitress`.
The body is identical either way.

    HTTP/1.1 200 OK
    Content-Length: 132
    Content-Type: application/json
    Server: ec8achecker

    {"commit": "<40-hex sha of the release under current>", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

The four body keys, all of which must be present:

| key | expected value | where the number comes from |
|---|---|---|
| `commit` | the 40-hex sha checked out at `current` | `EC8A_COMMIT_SHA` if set, else `.git/HEAD` of the release directory, resolved once at import |
| `max_part_header_bytes` | `65536` | `MAX_PART_HEADER_BYTES` in `web/service.py`, the part header block cap in section 6 |
| `max_upload_bytes` | `20971520` | `MAX_UPLOAD_BYTES` in `web/service.py`, the route's 20 MiB body cap in section 6 |
| `status` | `"ok"` | literal, emitted only when a serving sha resolves |

Assertion form, for a wrapper or a monitor:

    test "$(curl -sS --max-time 20 -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/health)" = 200

Then check the sha against the release, because a 200 alone says nothing about which tree answered:

    readlink -f /srv/ec8achecker/current      # expect /srv/ec8achecker/releases/<sha>
    git -C /srv/ec8achecker/current rev-parse HEAD
    curl -sS --max-time 20 http://127.0.0.1:8000/health | \
        python3 -c 'import json,sys; print(json.load(sys.stdin)["commit"])'

The three must agree. If they do not, the process is serving a different release than the symlink
names and section 10's start-up order was not followed.

What each answer means:

| result | reading |
|---|---|
| 200, `status` `ok`, sha agrees | serving, and this is the release it is serving |
| 200, `status` `ok`, sha disagrees with `readlink -f current` | the worker imported a release the symlink no longer names; restart and re-check |
| 503, `status` `unready`, `commit` `unknown` | the app is up but cannot resolve a serving sha — no readable `.git` above `web/` and no `EC8A_COMMIT_SHA`. On b5d11f9 the same condition answers 200 with `commit` `unknown`; the 503 is the behaviour the branch tip carries |
| 404 | something answered, but not this app — wrong path, wrong port, or a proxy in front |
| connection refused | the process is down |
| timeout | the process is up but wedged; `--max-time` is what makes this a distinct answer from a hang |

Peak memory of the process that answered, read from `/proc/<pid>/status` after one request and
before shutdown:

    VmHWM:    22976 kB   (22.4 MiB resident, the process's peak)
    VmRSS:    22976 kB
    Threads:  5

That is one waitress process, Python 3.12.3, the pinned waitress 3.0.2, four request threads, one
`GET /health` for its whole life — recorded by T469 at b5d11f9 in `reports/health_probe.txt`, and
re-measured at 22,940 kB on branch-tip c656d39 in `reports/t477_health_probe_recheck.txt`. Two
things follow for capacity:

- A process that answers only `/health` costs about 22 MiB resident, which is the floor for this
  app: interpreter, `jsonschema` and the record contract, waitress. That is not headroom to
  subtract from the 20 MiB upload figures in section 6 — those are request-time traced peaks, not
  process peaks, and the two are not comparable.
- The T447 20-request run on the same entry point peaked at 24,340 kB (23.8 MiB) for the whole
  process, so health traffic does not sit above the cost of doing the work. A readiness probe every
  few seconds does not move this figure; the process peak is set at import.

T469's record does not claim more than this: one client, one request, loopback, no concurrency, no
keep-alive, no TLS, no proxy, no supervisor under which the figure was taken.

### 8.2 Liveness: the route's own 405

One command, and it must print `405`:

    curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/extract

405 is the route's own answer to a `GET`: it proves the socket is open, the interpreter started,
`web.wsgi` imported, and the app answered. A 404 would mean something answered but not this app; a
connection refusal means the process is down. Exit status is meaningful too:

    test "$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/extract)" = 405

Use that form in any wrapper; `curl -f` cannot be used, because 405 is an error to curl. Transcript
§3 records the passing run. The health check is loopback-only; from another host, point it at
whatever publishes the port and expect the same 405 unless a proxy rewrites it.

This one still earns its place beside 8.1: it goes through the extract route's dispatch rather than
the health branch, so it is the cheaper proof that the deployed app is the extract app. Neither probe
proves extraction works — section 9's smoke test is the only check that does.

## 9. One-request smoke test

From the release directory, on the host, with the fixture that is in the repo, run the target:

    cd /srv/ec8achecker/current
    make check-smoke

That target is this section in one word: it starts `web.wsgi:application` under waitress with this
unit's flags on a free loopback port, sends the one request below, and compares the answer to the
four figures pinned in `scripts/smoke.sh`. Pass condition: exit 0, and

    200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

A red run exits 2, which is make's status for a failed recipe; the script under it exits 1 for a
figure that moved and 2 for setup it could not get past. Either way it prints the commit it tested
and which of the four figures moved, so a different hash means the deploy is not the tree it claims
to be — compare `git rev-parse HEAD` before debugging the app.

The target also runs under a named interpreter, which is what T500 measured. The python3.12 row of
that matrix, exactly as run from the clone root:

    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"

That path is the interpreter the measurement used, a venv built from `requirements-prod.txt` on
Python 3.12.3. On the host, pass the venv the unit runs instead:

    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"

The second row was the host's `python3`, Python 3.14.9, with the same waitress wheel unpacked onto
`PYTHONPATH`. Both rows exited 0 with all four figures above, and both bodies were 1122 bytes with
sha256 `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`; the bodies were also
compared byte for byte and matched. The record is `reports/check_smoke_matrix.txt`.

The matrix is a target now, `make check-smoke-matrix`, and its third row is python3.14. T521 added
that row so the 3.14 side of the cp314 rpds-py hash in `requirements-prod.txt` is checked by a
command instead of remembered. From the repository root at `3fad1d9`, exactly as run:

    scripts/check_smoke_matrix.sh venv=.venv/bin/python \
        py3.12=/home/liskov/work/venvs/t517py312/bin/python \
        py3.14=/home/liskov/work/venvs/t517py314/bin/python

Real output, exit 0:

    row     label  make exit  interpreter  smoke result
    1       venv   0          3.12.3       ok
            RESULT PASS — 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    2       py3.12 0          3.12.3       ok
            RESULT PASS — 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    3       py3.14 0          3.14.9       ok
            RESULT PASS — 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    RESULT: green on 3 interpreters.

Each row is `make check-smoke SMOKE_ARGS="--python <that interpreter>"`, so all three go through the
same four pinned figures. The row's `make exit` is make's status for the recipe; the `RESULT` line
under it is `scripts/smoke.sh`'s own. The 3.14 row is the venv T517 built from
`requirements-prod.txt` with the cp314 hash, and its `rpds/rpds.cpython-314-x86_64-linux-gnu.so` is
the wheel that hash selects, so a green row 3 is the pin serving the pinned body.

Every row needs both waitress and jsonschema: `web.wsgi` imports jsonschema, so a row without it
stops before the server binds and the matrix exits 2 naming that row. That is setup, not a smoke
mismatch:

    matrix: row py3.12: '/usr/bin/python3.12' cannot import waitress; the unit will not start.
    Install requirements-prod.txt into it, or pass label=interpreter for an install that has it.

Only the repository `.venv` and the two T517 venvs carry `requirements-prod.txt` on this host, so
the plain `make check-smoke-matrix` exits 2 at `python3.12` and the rows have to be named as above.
On the host, name `/srv/ec8achecker/venv` for the row section 2 builds, and either a 3.12 and a 3.14
install or fewer rows: `make check-smoke-matrix` with no rows uses `.venv`, `python3.12` and
`python3.14`, and `VENV_PYTHON`, `PY312_PYTHON` and `PY314_PYTHON` replace them without arguments.

Exit codes: 0 every row green, 1 a figure moved on at least one row, 2 the matrix could not be
formed — a row missing or not runnable, a row without waitress or jsonschema, or the same install
under two labels. The run above is `reports/t521_smoke_matrix/run.txt`; the three red paths (a row
without waitress, the same install twice, a moved figure on a mutated record) are
`reports/t521_smoke_matrix/red_paths.txt`.

Re-run at the ticket commit `721a0ea`, the same three rows were green with the same four figures on
each; that transcript is `reports/t521_smoke_matrix/run_post_commit.txt`. The commit adds no runtime
file, so `3fad1d9` and `721a0ea` serve the same application.

From a bare clone, pass `--python`: the script's own search finds no interpreter with waitress there
and the run exits 2 with `smoke: no interpreter with waitress`. On the host, the
`/srv/ec8achecker/venv` that section 2 installs satisfies that search, so the plain `make
check-smoke` above is the operator path.

The request the target sends, written out for a hand run against the service already up on the
unit's port:

    curl -sS -D /tmp/smoke.hdr -o /tmp/smoke.json -w '%{http_code}\n' \
        -X POST -H "Authorization: Bearer $EC8A_EXTRACT_TOKEN" \
        -F image=@fixtures/sample_sheet_stub.png http://127.0.0.1:8000/extract
    sha256sum /tmp/smoke.json

Its pass condition is the same: `200`, `Server: ec8achecker`, 1122 bytes, that sha256. The header is
not optional on this unit any more: without it the route answers `401` `unauthorized` and 66 bytes,
which is neither a 415 nor a 200. `make check-smoke` above needs nothing from section 5.1, because it
exports a throwaway value for the server it starts. This hand run sends whatever
`EC8A_EXTRACT_TOKEN` the operator's shell holds, so set it from the host's file first:

    export EC8A_EXTRACT_TOKEN=$(sed -n 's/^EC8A_EXTRACT_TOKEN=//p' /etc/ec8achecker/extract-token)

That body is the record for sheet `024-13-04-006`, status `COMPLETE`, with keys `checks`, `fields`,
`first_seen`, `image_sha256`, `provenance`, `rows`, `sheet_id`, `status`, `unread_rows`. The same
bytes and the same hash were recorded by T432, T440 and T447, so a different hash means the deploy
is not the tree it claims to be — compare `git rev-parse HEAD` before debugging the app.

`scripts/smoke.sh` is the two commands above with the four figures pinned, and is what the target
runs: it starts `web.wsgi:application` under waitress with this unit's flags on a free loopback
port, sends the one request, and exits 0 only when the answer is `200`, `Server: ec8achecker`, 1122
bytes and that sha256. `reports/t485_smoke_pass.txt` and `reports/t485_smoke_fail.txt` are a passing
run and a run against a mutated fixture, the second exiting 1 on the hash alone.

Use the target whenever the tree has its `Makefile` and an interpreter that can import waitress;
call `scripts/smoke.sh` directly when you need the script's own exit code, which separates a figure
mismatch (1) from a setup failure (2), or a flag the target cannot reach — `--python`, `--port`,
`--fixture`, or `--record-fixture`, the last reachable through the target only as
`make check-smoke SMOKE_ARGS="--record-fixture <path>"`. The target is the operator path; the hand
`curl` above needs a service already up on the unit's port, and the target does not.

The extractor behind the route is still `stub_extract`: a 200 proves the upload arrived, was
bounded, went through the route and satisfied the contract. It does not prove a sheet was read.

This section starts its own server on a free loopback port and stops it again, so it neither needs
nor touches the public tunnel. If the app under test is the one behind the quick tunnel, section
10.2 is the supervisor, and `scripts/tunnel_supervisor.sh probe` is section 8.1's assertion — 200
plus the serving sha — made through the tunnel instead of on loopback.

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

### 10.1 The public quick tunnel: cold start, kill, restart

The unit above is loopback only (section 12). What publishes the app beyond the host today is a
cloudflared quick tunnel in front of `127.0.0.1:8140`, started by `scripts/tunnel_restart.sh` (T538,
sha256 `97fb6a19d76092c6deabbcdd2cb7b599b6e1311efb3581f5e4030dfc7ddcd52c`). It needs no Cloudflare
account, no named tunnel and no DNS record, so it changes nothing about the org; what it gives up
for that is a hostname that is different at every start and dies with the process.

The script records what an operator needs to find the tunnel again, under the state directory:

    $STATE_DIR/tunnel.pid              cloudflared pid of the running tunnel
    $STATE_DIR/tunnel_url.txt          public base URL, https://<name>.trycloudflare.com
    $STATE_DIR/tunnel_url.prev.txt     URL of the tunnel the last stop killed
    $STATE_DIR/tunnel_origin.pid       waitress pid, written only when the script started the origin
    $STATE_DIR/tunnel_cloudflared.log  cloudflared log of the current tunnel
    $STATE_DIR/tunnel_origin.log       waitress stdout and stderr
    $STATE_DIR/tunnel_probe_body.txt   body of the last `probe`
    $STATE_DIR/tunnel_probe_head.txt   headers of the last `probe`

`$STATE_DIR` is `<repo>/reports` by default. Set `EC8A_STATE_DIR` on a host: the release tree is
read-only to the service user (section 3), so pid and URL files written into it would fail, and
runtime state does not belong in a release directory in any case. All eight paths are in
`.gitignore` for the same reason — they are state, not evidence.

The commands, from the repository root:

    scripts/tunnel_restart.sh state      # url, pid, and the origin's own /health code
    scripts/tunnel_restart.sh start      # cold start: origin if :8140 is down, then the tunnel
    scripts/tunnel_restart.sh probe      # GET <url>/health, retry, require 200 and the expected commit
    scripts/tunnel_restart.sh stop       # TERM the recorded pid, KILL after 15 s, drop pid and URL
    scripts/tunnel_restart.sh restart    # stop, then start

A cold start is `state` then `start`, and it is cold in both senses: nothing is listening on
`$EC8A_ORIGIN_PORT`, and no cloudflared is running for it. `start` brings up the origin first
(`python -m waitress --listen=127.0.0.1:$EC8A_ORIGIN_PORT web.wsgi:application`, from
`EC8A_SERVE_DIR`), waits for its `/health` to answer 200, then launches cloudflared and waits up to
`EC8A_URL_WAIT` seconds for a `https://…trycloudflare.com` line in the log. If either step fails it
exits non-zero and says which, so `start` is safe to read as a pass/fail on the pair.

Knobs, all environment, none of them needed for the default run:

| variable | default | why an operator changes it |
|---|---|---|
| `EC8A_SERVE_DIR` | `/home/liskov/work/t538-origin` | the release the origin serves; on a host `/srv/ec8achecker/current` |
| `EC8A_ORIGIN_PORT` | `8140` | any free loopback port; the unit's port is 8000 |
| `EC8A_STATE_DIR` | `<repo>/reports` | a writable state directory on a host |
| `PYTHON` | `<repo>/.venv/bin/python` | the interpreter with waitress, on a host `/srv/ec8achecker/venv/bin/python` |
| `CLOUDFLARED` | `cloudflared` on `PATH`, else `/tmp/cloudflared` | an installed binary |
| `EC8A_EXPECT_COMMIT` | `edda3d3ee3c845ee00a4414fb71a355417229707` | the sha `probe` requires; set it per release, the default is the tree T538 and T541 measured |
| `EC8A_URL_WAIT` | `60` | seconds `start` waits for the URL line |
| `EC8A_PROBE_TRIES` | `24` | 5 s apart, so 2 minutes of retries in `probe` |

The host form of a cold start, with the paths section 3 and section 4 build:

    EC8A_ORIGIN_PORT=8000 \
    EC8A_SERVE_DIR=/srv/ec8achecker/current \
    EC8A_STATE_DIR=/var/lib/ec8achecker/tunnel \
    PYTHON=/srv/ec8achecker/venv/bin/python \
    CLOUDFLARED=/usr/local/bin/cloudflared \
    EC8A_EXPECT_COMMIT=$(git -C /srv/ec8achecker/current rev-parse HEAD) \
    scripts/tunnel_restart.sh start
    EC8A_STATE_DIR=/var/lib/ec8achecker/tunnel \
    EC8A_EXPECT_COMMIT=$(git -C /srv/ec8achecker/current rev-parse HEAD) \
    scripts/tunnel_restart.sh probe

`EC8A_EXPECT_COMMIT` is the 40-hex sha `probe` requires in the body, so it is
`git rev-parse HEAD` of the release `current` points at, not the path `readlink -f current` prints —
the probe matches a sha, and a path would fail every time. The state directory has to be named on
every call, because each invocation reads the knobs afresh; a wrapper script is the way to avoid
repeating it.

Expect the first requests after `start` to fail. cloudflared prints the URL once Cloudflare has
issued the hostname, and the name does not resolve for a while after that: on the measured cold
start the first `curl` was `exit 6, Could not resolve host`, and `probe` needed 13 attempts (about
65 s) before the same URL answered. `probe` exists for that window; a bare `curl` immediately after
`start` is expected to fail and is not a failed start.

`probe` does what section 8.1 says a health check must do: it asserts 200 **and** that the body's
`commit` is `EC8A_EXPECT_COMMIT`, then leaves the headers and body in the two
`tunnel_probe_*` files. A 200 with the wrong sha fails the probe, which is the case worth catching
— the tunnel up, the origin answering, and a release serving that is not the one you started.

Measured cold start and restart, 2026-12-09, transcript `reports/tunnel_coldstart.txt`.
Preconditions: no cloudflared for :8140, nothing listening on :8140 (`state` printed `url none`,
`pid none`, `origin http 000`), origin tree `/home/liskov/work/t538-origin` at
`edda3d3ee3c845ee00a4414fb71a355417229707`, cloudflared 2026.12.0, waitress 3.0.2 on Python
3.12.3.

    $ scripts/tunnel_restart.sh start
    starting origin: .venv/bin/python -m waitress --listen=127.0.0.1:8140 web.wsgi:application
    origin up, pid 2456665, serving commit edda3d3ee3c845ee00a4414fb71a355417229707
    cloudflared pid 2456683
    url https://meetings-chicago-invalid-educated.trycloudflare.com recorded in reports/tunnel_url.txt
    pid 2456683 recorded in reports/tunnel.pid
    exit 0

    $ scripts/tunnel_restart.sh probe
    attempt 13: HTTP 200 from https://meetings-chicago-invalid-educated.trycloudflare.com/health
    body: {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536,
           "max_upload_bytes": 20971520, "status": "ok"}
    commit edda3d3ee3c845ee00a4414fb71a355417229707 confirmed
    exit 0

    $ scripts/tunnel_restart.sh stop
    TERM to cloudflared pid 2456683
    pid 2456683 gone after 1s
    exit 0
    $ curl -sS -o /dev/null -w '%{http_code}\n' https://meetings-chicago-invalid-educated.trycloudflare.com/health
    530

    $ scripts/tunnel_restart.sh restart
    no pid recorded in reports/tunnel.pid; nothing to stop
    origin already answering on 127.0.0.1:8140
    cloudflared pid 2457508
    url https://nutrition-patricia-suburban-ted.trycloudflare.com recorded in reports/tunnel_url.txt
    pid 2457508 recorded in reports/tunnel.pid
    exit 0

    $ scripts/tunnel_restart.sh probe
    attempt 13: HTTP 200 from https://nutrition-patricia-suburban-ted.trycloudflare.com/health
    body: {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536,
           "max_upload_bytes": 20971520, "status": "ok"}
    commit edda3d3ee3c845ee00a4414fb71a355417229707 confirmed
    exit 0

Both incarnations answered on their own URL with the same serving commit, the two pids and URLs
differ, and the killed URL answered 530, so the second `200` is a new tunnel and not the first one
still up. `stop` refuses to signal a pid unless `/proc/<pid>/cmdline` still contains `cloudflared`,
so a pid file surviving a reboot cannot take an unrelated process down.

What this does not do: it is not a unit, nothing starts it at boot, it has no `Restart=`, and the
hostname changes at every `start`. A hostname that survives needs a named tunnel and a Cloudflare
account, which is an org change and is not in this runbook.

A tunnel that dies on its own is what section 10.2 answers, with `scripts/tunnel_supervisor.sh`: it
starts cloudflared, writes the same two files, and replaces a child that exits. Read 10.1 for the
tunnel itself and 10.2 for the supervisor; they write the same `$STATE_DIR/tunnel.pid` and
`$STATE_DIR/tunnel_url.txt`, so run one of them, not both.

### 10.2 Supervising the tunnel: what happens when cloudflared dies

`tunnel_restart.sh start` launches cloudflared and returns. Nothing watches it: cloudflared exits,
the URL answers 530, and it stays 530 until someone runs `start` again. `scripts/tunnel_supervisor.sh`
is the loop that closes that gap. It starts cloudflared as a direct child — so `wait` gives it the
real exit status and not a guess — records the pid and the URL in the two files 10.1 names, and when
the child exits it logs the reason with that status, waits `EC8A_RESTART_DELAY`, and starts a new
tunnel. The hostname changes, because it is still a quick tunnel.

The origin is the other half of the pair, and since T557 the supervisor owns it too by default. If
`GET http://127.0.0.1:$EC8A_ORIGIN_PORT/health` is not 200 at startup, `start` launches waitress in
`EC8A_SERVE_DIR` itself instead of refusing, so one command brings both halves up. While cloudflared
runs, a watchdog polls that same `/health` every `EC8A_ORIGIN_CHECK` seconds (default 5); after
`EC8A_ORIGIN_FAILS` consecutive misses (default 2) it starts a new waitress on the same port. The
tunnel is not touched: its pid and URL do not change, so the only visible effect of an origin death
is a few seconds of 502 on that URL. The origin's pid and log are written beside the tunnel's, and a
`flock` on `tunnel_origin.lock` keeps the watchdog and the tunnel-restart path from racing two
waitress starts for the same port.

That ownership is wrong on a host where systemd runs the origin (section 5): a supervisor that finds
the unit down would start a second copy outside systemd. There, set `EC8A_ORIGIN_SUPERVISE=0`. The
supervisor then only checks the origin, refuses to start a tunnel over a dead one, and leaves
restarts to `systemctl` — the T552 behaviour, kept as the escape hatch.

Commands, from the repository root:

    scripts/tunnel_supervisor.sh start        # start the origin if /health is not 200, detach the supervisor, wait for the first URL
    scripts/tunnel_supervisor.sh status       # supervisor pid, cloudflared pid, URL, origin pid + /health code, last finished incarnation
    scripts/tunnel_supervisor.sh probe        # GET <url>/health, 24 tries 5 s apart, require 200 and, if EC8A_EXPECT_COMMIT is set, that sha
    scripts/tunnel_supervisor.sh incarnations # one row per finished incarnation: pid, url, started, exited, exit code, reason
    scripts/tunnel_supervisor.sh stop         # TERM the supervisor (which TERMs its child), then sweep an orphan
    scripts/tunnel_supervisor.sh restart      # stop, then start: one command that brings the pair back
    scripts/tunnel_supervisor.sh run          # the loop in the foreground: what `start` detaches

Files it writes, all under `$STATE_DIR` — the default `<repo>/reports`, `EC8A_STATE_DIR` on a host,
all in `.gitignore`:

| file | what it holds |
|---|---|
| `tunnel_supervisor.pid` | supervisor pid |
| `tunnel_supervisor.exit` | the supervisor's own exit status, written when it exits |
| `tunnel_supervisor.log` | one UTC-stamped line per event, including every origin watchdog check that misses |
| `tunnel_supervisor.stdout.log` | the same lines, as the detached process's stdio |
| `tunnel_supervisor_incarnations.txt` | tab-separated rows: incarnation, pid, url, started, exited, exit code, reason |
| `tunnel_supervisor.d/inc-N.log` | cloudflared's own log for incarnation N |
| `tunnel_supervisor.lock` | the `flock` that keeps a second supervisor out |
| `tunnel_origin.pid` | current waitress pid, when the supervisor started or replaced it |
| `tunnel_origin.log` | waitress stdout and stderr, appended across origin restarts |
| `tunnel_origin.lock` | the `flock` that serialises origin starts |
| `tunnel.pid`, `tunnel_url.txt`, `tunnel_url.prev.txt` | the same three files 10.1 describes; a tunnel restart rotates the URL into `.prev` |

With the default `EC8A_ORIGIN_SUPERVISE=1`, a cold start is one command, and its order is the
supervisor's: origin first (started if down, waited for 200), then the watchdog, then cloudflared.
On a host that keeps `EC8A_ORIGIN_SUPERVISE=0`, start the unit first (`systemctl start ec8achecker`)
and expect the supervisor to refuse with exit 1 if the origin is not 200. On this host, the manual
origin command is still useful when you want the origin to belong to something else, but `start`
no longer needs it:

    cd /home/liskov/work/t538-origin
    nohup /home/liskov/work/repos/naijaocr/.venv/bin/python -m waitress \
        --listen=127.0.0.1:8140 --threads=4 --ident=ec8achecker \
        --no-expose-tracebacks web.wsgi:application \
        </dev/null >>/home/liskov/work/repos/naijaocr/reports/tunnel_origin.log 2>&1 &
    echo $! > /home/liskov/work/repos/naijaocr/reports/tunnel_origin.pid

The `/health` body names the serving commit; keep that sha for the probe.

1. The supervisor, then its own report of what it started:

       scripts/tunnel_supervisor.sh start
       scripts/tunnel_supervisor.sh status

   `start` exits 0 once a URL is in the log and prints the supervisor pid, the URL and the
   cloudflared pid; exit 1 means it never got that far, and the supervisor's last lines are on
   stderr. With `EC8A_ORIGIN_SUPERVISE=1` it also starts waitress if `/health` was not 200, and the
   log lines above the first incarnation name the waitress pid and the commit it serves. A second
   `start` while one is running exits 1 — "supervisor pid N is already running" — and a `flock` on
   `tunnel_supervisor.lock` enforces that even if the pid file was lost.

2. The probe, with the sha the origin's `/health` reported, so the check asserts rather than only
   records:

       EC8A_EXPECT_COMMIT=<sha from the origin's /health> scripts/tunnel_supervisor.sh probe

   Do not read the first `000`s as a failed start: cloudflared prints the hostname before Cloudflare
   resolves it, and T541's and T549's runs needed 13 attempts (~65 s) on fresh hostnames. The run
   recorded in `reports/runbook_coldstart_from_text.txt` answered on attempt 1, 22 s after the URL
   was printed, so the retry window is a ceiling, not a wait every run pays. `probe` leaves the
   headers and body in `$STATE_DIR/tunnel_probe_head.txt` and `tunnel_probe_body.txt`, and exits 1 on
   a 200 with the wrong sha — the tunnel up, the origin answering, and a release serving that is not
   the one you started.

3. `scripts/tunnel_supervisor.sh incarnations` prints the pid/URL/exit-code table for this run; the
   live incarnation has no row yet and comes from the pid file, so the table never looks one short.

What it does with an exit, in its own terms:

| event | result |
|---|---|
| child exits after publishing a URL | restart, with the real status and, when the child logged one, its last signal line |
| child exits before any URL | restart, reason "exited before publishing a URL", counted as a failed start |
| child alive but no URL within `EC8A_URL_WAIT` | killed and counted as a failed start |
| `EC8A_MAX_RESTARTS` (5) restarts used | supervisor exits 1, "restart budget exhausted", no tunnel up |
| `EC8A_MAX_FAST_FAILS` (3) failed starts in a row | supervisor exits 2, crash loop, no tunnel up |
| origin not 200 at startup, `EC8A_ORIGIN_SUPERVISE=1` | waitress started and waited for 200, then cloudflared starts |
| origin not 200 at startup, `EC8A_ORIGIN_SUPERVISE=0` | exit 1, no URL; the log names the origin and its code |
| origin misses `EC8A_ORIGIN_FAILS` checks while the tunnel is up | waitress replaced on the same port; tunnel pid and URL unchanged, URL 502 until it is back |
| origin not 200 before a tunnel restart | started before the new tunnel, or logged if it cannot be |
| `stop` | TERM to the child, supervisor exit 0; the origin is left running |

A graceful TERM exits cloudflared with status 0, which alone would read as "nothing happened"; that
is why the reason string carries the child's own signal line beside the code.

Knobs, all environment, none needed for the default run:

| variable | default | why an operator changes it |
|---|---|---|
| `EC8A_ORIGIN_PORT` | `8140` | the origin's port; on a host, the unit's `8000` |
| `EC8A_STATE_DIR` | `<repo>/reports` | a writable state directory on a host |
| `PYTHON` | `<repo>/.venv/bin/python` | the interpreter with waitress; used when the supervisor starts the origin, and when it is started by hand |
| `EC8A_ORIGIN_SUPERVISE` | `1` | `0` on a host where systemd owns the origin: check it, do not start or restart it |
| `EC8A_ORIGIN_CHECK` | `5` | seconds between origin `/health` checks while the tunnel is up |
| `EC8A_ORIGIN_FAILS` | `2` | consecutive misses before the origin is restarted |
| `EC8A_ORIGIN_WAIT` | `30` | seconds a started waitress gets to answer 200 |
| `CLOUDFLARED` | `cloudflared` on `PATH`, else `/tmp/cloudflared` | an installed binary |
| `EC8A_EXPECT_COMMIT` | unset | the sha `probe` requires; unset records the serving sha instead of asserting it, unlike 10.1's script, which has a default |
| `EC8A_MAX_RESTARTS` | `5` | how many restarts before it gives up |
| `EC8A_MAX_FAST_FAILS` | `3` | how many URL-less starts in a row are a crash loop |
| `EC8A_RESTART_DELAY` | `3` | seconds between incarnations |
| `EC8A_URL_WAIT` | `60` | seconds an incarnation gets to publish a URL |
| `EC8A_PROBE_TRIES` | `24` | 5 s apart, so 2 minutes of retries in `probe` |
| `EC8A_PROBE_WAIT` | `5` | seconds between probe attempts |

The host form, with the paths sections 3 and 4 build and the unit's own port:

    export EC8A_ORIGIN_PORT=8000
    export EC8A_ORIGIN_SUPERVISE=0     # systemd owns the origin on a host
    export EC8A_STATE_DIR=/var/lib/ec8achecker/tunnel
    export PYTHON=/srv/ec8achecker/venv/bin/python
    export CLOUDFLARED=/usr/local/bin/cloudflared
    scripts/tunnel_supervisor.sh start
    EC8A_EXPECT_COMMIT=$(git -C /srv/ec8achecker/current rev-parse HEAD) \
        scripts/tunnel_supervisor.sh probe

On a host, `EC8A_ORIGIN_SUPERVISE=0` is not optional: with the default `1` the supervisor would
start a waitress on the unit's port whenever the unit was down, and two things would then own
`:8000`. With `0`, start the unit first and let the supervisor refuse if it is not healthy.

Exports and per-call variables are separate: each invocation reads the knobs afresh, so a `start`
with exports in place and a `probe` in another shell needs them again, or a wrapper.

What this still does not do: it is not a unit, nothing starts it at boot, and nothing restarts the
supervisor itself, so its own death is as quiet as the tunnel's used to be. The origin is supervised
only when `EC8A_ORIGIN_SUPERVISE=1`, and even then only `waitress` on that one port: a bad release
that answers 200 is healthy to the watchdog, and a crash loop that dies during every
`EC8A_ORIGIN_WAIT` window is retried on every check rather than bounded like the tunnel's restart
budget. On a host, systemd still owns the origin and `EC8A_ORIGIN_SUPERVISE=0` keeps it that way.
That is the same limit section 12 states, and it is why both this and 10.1 are run by hand.

Measured, 2026-12-09: this text followed from a cold shell, one command at a time, no command added
and no knob beyond the table above. Transcript `reports/runbook_coldstart_from_text.txt`, raw log
`reports/runbook_coldstart_raw.log`. Preconditions: nothing listening on 127.0.0.1:8140 (the port
refused connections), no cloudflared for it, no supervisor, no pid or URL file; origin tree
`/home/liskov/work/t538-origin` at
`edda3d3ee3c845ee00a4414fb71a355417229707`; cloudflared 2026.12.0 (not on `PATH`, taken from
`/tmp/cloudflared`); waitress 3.0.2 on Python 3.12.3; every step in its own `env -i` shell, so no
exported knob could carry one step into the next.

    step 1  origin starts                GET 127.0.0.1:8140/health 200, commit edda3d3, no supervisor, no URL
    step 2  scripts/tunnel_supervisor.sh start
            supervisor 2513611, cloudflared 2513626
            https://contain-encourage-savannah-sofa.trycloudflare.com   5 s after start
    step 3  probe with EC8A_EXPECT_COMMIT=edda3d3
            attempt 1: 200, commit confirmed
    step 4  incarnations                 1 row, live, "running, no exit yet"
    public  GET <url>/health             200, commit edda3d3 (a bare curl, no retry loop)
    stop    supervisor 2513611 exit 0 after 1 s; cloudflared 2513626 exit 143; URL 530 afterwards

Those pids and that hostname are one run's and will not recur; the shape — origin 200, supervisor pid
file, URL file, probe 200 with the release's sha, one live incarnation, `stop` at 0 — is what a repeat
should look like. The tunnel-restart path is T549's, in `reports/tunnel_supervisor.txt`.

Origin death, measured 2026-12-09 in one transcript,
`reports/tunnel_supervisor_origin_death.txt` (raw logs `reports/t557_baseline_raw.log`,
`reports/t557_patched_raw.log`). The baseline is the committed T552 script with a live origin and
tunnel: `kill -KILL` of waitress pid 2513472 left cloudflared pid 2530716 and
`https://shipped-operations-literacy-deposit.trycloudflare.com` untouched, `/health` answered **502**
at the kill and on all six 5 s polls after it, `status` printed origin `http 000`, and the supervisor
log gained no restart line for 33 s. It was never going to: that script checked the origin only at
startup and before a tunnel restart.

The patched run is the same host, `start` from nothing on :8140, one command:

    cold start   supervisor 2537595, origin 2537618 started by it, cloudflared 2537655
                 https://board-florists-newton-immediately.trycloudflare.com
                 probe attempt 13: 200, commit edda3d3ee3c845ee00a4414fb71a355417229707
    trial 1      kill -KILL origin 2537618 at 11:07:37
                 URL /health 502 immediately; watchdog misses at 11:07:40 and 11:07:45
                 new waitress 2538701, first 200 at 11:07:46 (9 s after the kill)
                 tunnel pid 2537655 and URL unchanged; probe 200, same commit
    trial 2      kill -KILL origin 2538701 at 11:07:49
                 URL /health 502 immediately; watchdog misses at 11:07:51 and 11:07:56
                 new waitress 2538957, first 200 at 11:07:57 (8 s after the kill)
                 tunnel pid 2537655 and URL unchanged; probe 200, same commit
    stop         supervisor 2537595 exit 0; cloudflared 2537655 exit 143; waitress 2538957 left up

The two recoveries are the same tunnel incarnation — one cloudflared pid, one hostname — with a
different waitress pid each time, which is what distinguishes an origin restart from a tunnel
restart. The 502 window is `EC8A_ORIGIN_CHECK * EC8A_ORIGIN_FAILS` plus the waitress start (about
8–9 s at the defaults), not a timeout in cloudflared.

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
- Authentication beyond one shared bearer token, any authorisation, and rate limiting. `POST /extract`
  is gated on `EC8A_EXTRACT_TOKEN` (section 5.1) and `GET /health` is not, but the token names no
  client, is the same value for every caller, is written to no log, and has no quota, lockout or
  per-client revocation: rotating it locks out everyone at once.
- A part-header cap that holds at 64 KiB (section 6, second defect) — a code fix.
- Cleanup of `/tmp/naijaocr-upload-*` after a hard kill.
- Any systemd start, any `systemctl enable`, any restart policy under real load: the unit has been
  parsed and its command line has been run by hand, nothing more.
- A supervised public front. Section 10.1's quick tunnel terminates TLS at Cloudflare's edge and is
  the only public path measured here, but it is a script, not a unit: `scripts/tunnel_supervisor.sh`
  restarts cloudflared when it exits (T549) and, with `EC8A_ORIGIN_SUPERVISE=1`, waitress when its
  `/health` stops answering (T557). Nothing restarts the supervisor itself, there is no start at
  boot, and a new hostname at every `start`, so nothing can hold it in a DNS record or a monitor.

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
