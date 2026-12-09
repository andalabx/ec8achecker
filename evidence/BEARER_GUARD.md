# T592: the bearer guard, proved from a fresh clone, and the token lines in the runbook

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T592 (engineering), on branch `t588-extract-bearer-token`
Commit measured: `1164f4b7d2866c91d75e913821c48b64392b5450` (the T588 evidence commit; the gate
itself landed in its parent `bc9040ae716f`)
Artifacts: this file and the T592 diff to `deploy/HOST_RUNBOOK.md`

## Result

Four requests against one waitress process started from a fresh clone of the branch answered as the
guard is meant to: `POST /extract` returned 401 with no token, 401 with a wrong token, and 200 with
the right one; `GET /health` returned 200 with no token in the same run. The clone was made with
`git clone --branch t588-extract-bearer-token` into a directory that did not exist, so it carried no
working-tree files, no `.venv`, and no state from `/home/liskov/work/repos/naijaocr`. Its own venv
was built from `requirements-server.txt` and `requirements.txt` and served the pinned waitress 3.0.2.

The same clone refused to import without the variable:

    $ env -u EC8A_EXTRACT_TOKEN .venv/bin/python -c "import web.wsgi"
    RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing to start with an unauthenticated /extract
    exit status 1

`deploy/HOST_RUNBOOK.md` now carries the token in a new section 5.1: provisioning (a 0600 root:root
file plus a systemd drop-in with `EnvironmentFile=`), rotation (write, restart, then prove old 401 and
new 200), and five failure lines with the first command for each. Section 4 creates the file before
the first start, section 9's hand `curl` sends the header, and section 12 no longer claims the route
has no authentication.

## Evidence

### 1. Provenance of the clone

    date            2026-12-09T14:40:00+01:00
    host            vmi3125414  Linux 6.8.0-147-generic
    clone           /home/liskov/.hermes/cache/scratch/t592-clone
    remote          /home/liskov/work/repos/naijaocr
    branch          t588-extract-bearer-token
    cloned HEAD     1164f4b7d2866c91d75e913821c48b64392b5450
    subject         evidence: the bearer token control at bc9040a, with the 401/200 transcript (T588)
    worktree dirty  0 entries
    python          .venv/bin/python 3.12.3   (venv created in the clone)
    waitress        3.0.2
    fixture         fixtures/sample_sheet_stub.png  sha256 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

Server, one process, the unit's flags and entry point:

    EC8A_EXTRACT_TOKEN=<throwaway loopback value> TMPDIR=<private dir> .venv/bin/python -m waitress \
        --listen=127.0.0.1:52413 --threads=4 --ident=ec8achecker web.wsgi:application
    INFO:waitress:Serving on http://127.0.0.1:52413

The token value was generated for this run and is not reproduced here; it exists only as a loopback
value for the life of that process. `TMPDIR` pointed at a fresh empty directory so the temp-file
count below is a measurement and not a guess.

### 2. The four requests

All four were sent in the same process lifetime, in this order, with the four-field fixture.

    POST /extract, no Authorization header
      status       401
      headers      Content-Length: 66 | Content-Type: application/json | Server: ec8achecker
                   Www-Authenticate: Bearer realm="/extract"
      body         66 B, sha256 cda143166b7f75e82037829c049a214dde4a96883d49fea5fe65976bf77d0efe
                   {"error": "unauthorized", "message": "a bearer token is required"}
      tmp files    0

    POST /extract, Authorization: Bearer <wrong value of the same shape>
      status       401
      headers      the same, including Www-Authenticate
      body         the same 66 B, byte for byte, same sha256
      tmp files    0

    POST /extract, Authorization: Bearer <the process's value>
      status       200
      headers      Content-Length: 1122 | Content-Type: application/json | Server: ec8achecker
      body         1122 B, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
      tmp files    0

    GET /health, no Authorization header
      status       200
      headers      Content-Length: 132 | Content-Type: application/json | Server: ec8achecker
      body         {"commit": "1164f4b7d2866c91d75e913821c48b64392b5450",
                    "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

The 200 body is the one T432, T440, T447 and T588 pinned, and the `commit` in `/health` is the clone's
own HEAD, so the process that answered was the tree under test and not a leftover server.

### 3. The runbook's commands, executed

Section 5.1's blocks were run as written, with two substitutions that this build host forces:
`/etc/ec8achecker` became a directory under the scratch tree, and `chown root:root` was skipped
because sudo needs a password here. Nothing else changed.

    == provisioning
    file mode 600, 63 bytes, one line, key EC8A_EXTRACT_TOKEN
    leftover temp files in the directory: 0
    token_urlsafe(32): 43 characters, no spaces

    == rotation, process holds OLD, file holds NEW
    GET  /health   200
    POST OLD       200    (the file no longer holds it, the process still does)
    POST NEW       401    (the process has not read it)
    == after the restart the runbook prescribes
    GET  /health   200
    POST OLD       401
    POST NEW       200, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    == the digest comparison, same value on both sides
    process env   4deebc0ea0f3df300b4009ff37efd2ed23750ce1976fda2af7b7084990dee265
    file          4deebc0ea0f3df300b4009ff37efd2ed23750ce1976fda2af7b7084990dee265
    == after a rotation the process never saw
    process env   4deebc0ea0f3df300b4009ff37efd2ed23750ce1976fda2af7b7084990dee265
    file          121d739492cad5acc31b65e0d83fdd0f4b9a23b3fba0137aa18e447d559a9982
    lengths       43 vs 43

The last line is why the runbook compares digests rather than lengths: every `token_urlsafe(32)` is
43 characters, so a rotation that the process has not seen keeps the length.

`systemctl show -p MainPID --value` was exercised against a running unit on this host (`dbus`, pid
793), so the form is valid here; it has not been exercised against `ec8achecker`, because no such
unit exists on this host. `systemd-analyze verify deploy/ec8achecker.service` still reports exactly
one fault, the missing `/srv/ec8achecker/venv/bin/python`, which is the host layout and not a syntax
error. The unit file is unchanged by this ticket.

## What changed

`deploy/HOST_RUNBOOK.md`, 153 lines added and 3 removed (`git diff --numstat`: `153  3`):

- A T592 amendment paragraph at the top, naming section 5.1 and the clone commit.
- Section 4: a note that the token file must exist before `systemctl enable --now`, because the app
  refuses to build without it and the unit would land in `failed`.
- Section 5.1, new: the guard's contract and the four measured answers; provisioning with
  `mktemp` + `chmod 0600` + `mv -T`; the systemd drop-in with `EnvironmentFile=`; why a file rather
  than `Environment=`; the value's shape and the second-assignment trap; rotation as write, restart,
  prove old 401 and new 200; the rollback consequence; five failure lines; and the digest comparison.
- Section 9: the hand `curl` now sends `Authorization: Bearer $EC8A_EXTRACT_TOKEN` (its `-X POST -F`
  line was replaced), with the command that fills the variable from the host's file and a note that
  the route answers 401 without it.
- Section 12: the bullet that said there is no authentication now says what exists (one shared
  token, no identity, no quota, no log, no per-client revocation) and what does not.

## Findings

The guard behaves as the T588 report described, and the fresh clone removes the possibility that the
earlier transcript ran against a working tree with uncommitted changes: the clone had 0 dirty
entries, its own venv, and its `/health` named its own HEAD.

The 401 path writes nothing. A private `TMPDIR` stayed empty across both rejected requests and the
accepted one, which matches the code order: the gate is before `Content-Type`, before
`Content-Length`, and before `wsgi.input` is touched. The rejected requests sent the whole fixture,
so the server had a body available and declined to read it.

A wrong token and an absent token produce the same 66 bytes. That is deliberate and it is also why
the runbook's failure table cannot use the response body to tell them apart: the diagnosis has to
come from the caller's side or from comparing digests.

The unit as committed still has no `Environment=` or `EnvironmentFile=` line, so it would fail to
start on a host as it stands. The ticket scoped this to the runbook, so the unit is untouched and
section 5.1 gives the drop-in that supplies the line without editing the shipped file.

Rotation is a restart and nothing else: a `reload` does not exist for this unit, and the app reads
the variable once in `make_app`. The measurement above shows the two windows plainly. Before the
restart the old value works and the new one does not; after it, the reverse. With one shared secret
there is no ordering that avoids both.

## Verification status

Verified: four live responses from a fresh clone at `1164f4b`, with the clone's provenance and a
pin on the 200 body; the refusal to start without the variable in the same clone; the provisioning
block's file mode, line count and key; the rotation sequence and the digest comparison, executed
with the substitutions named above; the unit still parses with its one known fault.

Not verified: the `chown root:root` line, because this host has no passwordless sudo; the drop-in's
effect on systemd, because no `ec8achecker` unit exists here; the failure table's systemd rows,
which describe what the unit's settings would do and not what this host did; the guard behind the
public tunnel or a proxy, which no ticket has measured.

## What remains

1. `deploy/ec8achecker.service` needs the `EnvironmentFile=` line, or the drop-in in 5.1 installed
   beside it. Until then the draft unit cannot start, and that is the last blocker before a deploy.
2. Failed authentication is still unlogged. A 401 is answered and forgotten, so an operator can
   only infer a wrong token from client reports or a proxy's count.
3. One shared secret means rotation locks out every client at once. A key set with an overlap window
   is the fix; T588 called it a later ticket and this one does not change that.
4. The runbook has not been followed on a host. Every command in 5.1 that needs root, systemd, or
   `/etc` was executed here only in the substituted form recorded above.

## Blockers

None for this ticket. The deploy blocker in item 1 is a property of the draft unit, not of this work.

Liskov Anda
