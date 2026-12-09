# Deploy handoff: the `GET /health` readiness probe, proved at b5d11f9 (T469)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T477 (engineering), which puts the T469 probe into `deploy/HOST_RUNBOOK.md` section 8 and
names it here.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t461-idle-bound`
Probe-proved tip: b5d11f9ce3d00520e0430b30cd26c255c9224f1b (b5d11f9), commit subject
"reports: record the T464 probe against 5d3845a, health sha and detached checkout"
Branch tip when this document was written: c656d391e03e61757c8c267aeae1c1b4e3150ae3 (c656d39),
"web: answer /health 503 unready when no serving sha resolves (T472)", one commit above the
probe-proved tip
Probe record: `reports/health_probe.txt` (T469's raw transcript, added to the tree by this commit)
Scope: documents only. No code changed, nothing pushed, nothing deployed. No remote is configured
in this repository, so there is nothing to push to.

## 1. The probe

The probe is one unauthenticated `GET /health` against the serving process, on the port the unit
listens on:

    curl -sS --max-time 20 http://127.0.0.1:8000/health

T469 ran it on 127.0.0.1:8141 through `scripts/serve_prod.sh`, which chose waitress 3.0.2 from the
repo `.venv` (Python 3.12.3) and `exec`ed it as
`python -m waitress --listen=127.0.0.1:8141 web.wsgi:application`. The recorded exchange, quoted
from `reports/health_probe.txt`:

    HTTP/1.1 200 OK
    Content-Length: 132
    Content-Type: application/json
    Date: Wed, 09 Dec 2026 03:07:11 GMT
    Server: waitress

    {"commit": "b5d11f9ce3d00520e0430b30cd26c255c9224f1b", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

Expected body keys, four, all present and no others:

| key | expected value |
|---|---|
| `commit` | the 40-hex sha the process resolved as its serving commit; byte for byte the branch tip at probe time, b5d11f9ce3d00520e0430b30cd26c255c9224f1b |
| `max_part_header_bytes` | `65536` — `MAX_PART_HEADER_BYTES` in `web/service.py` |
| `max_upload_bytes` | `20971520` — `MAX_UPLOAD_BYTES` in `web/service.py`, 20 MiB |
| `status` | `"ok"` |

Body size 132 bytes, equal to the `Content-Length` waitress sent. Peak memory of the process that
answered, read from `/proc/2145477/status` after the request and before the shutdown:

    VmPeak:   391320 kB   (382.1 MiB virtual, the interpreter's reserved mappings)
    VmHWM:     22976 kB   (22.4 MiB resident, the process's peak for its whole life)
    VmRSS:     22976 kB
    Threads:   5

22976 kB is the figure this handoff carries. `VmHWM` is the kernel's high-water mark, so it is the
peak rather than a sample; `VmRSS` equals it because the process never grew past import, bind and
one request. The process was stopped with SIGTERM, exited 143, and `ss -ltn 'sport = :8141'` showed
no listener afterwards.

Why this needs a server probe at all: `GET /health` reports which release is running and the two
caps the route enforces. Before it existed, a deploy could only learn its own sha from the source
on the host, and a probe against `/extract` answered 405 whether the tree was the one that was
released or six releases old. The 405 check is still in the runbook as the liveness probe; the 200
with a sha is the readiness one.

## 2. Where the probe now lives

`deploy/HOST_RUNBOOK.md` section 8 was one probe: the extract route's 405. It is now two
subsections, and the readiness probe is the first:

- 8.1 Readiness: `GET /health` (proved by T469) — the exact `curl` above, the expected headers and
  the 132-byte body, a table of the four keys with their expected values and where each number
  comes from, the `test "$(...)" = 200` assertion form for a monitor, the `readlink -f
  /srv/ec8achecker/current` and `git rev-parse HEAD` cross-check of the sha, a table of what 200,
  503, 404, connection-refused and timeout each mean, and the 22976 kB (22.4 MiB) `VmHWM` figure
  with what it does and does not imply for capacity.
- 8.2 Liveness: the route's own 405 — the existing check, unchanged, with one added sentence on
  why it stays beside 8.1.

The memory figure is stated with its scope in the runbook: one waitress process, Python 3.12.3,
four request threads, one `GET /health` for its whole life. It is not comparable to the 20 MiB
request-time traced peaks in section 6, and it does not sit above the T447 20-request process peak
of 24,340 kB (23.8 MiB) for the same entry point. A readiness probe loop does not move it.

Also stated, because the runbook is read at the branch tip rather than at b5d11f9: when no serving
sha resolves — no readable `.git` above `web/` and no `EC8A_COMMIT_SHA` — b5d11f9 answers 200 with
`commit` `unknown`, and c656d39 answers 503 with `status` `unready`. Both are the same four keys.

## 3. What this ticket re-ran, at c656d39

Not a re-run of T469's claim for its own sake; it is the check that the command and the keys the
runbook now prints are the command and keys this branch answers. Worktree at c656d39, no tracked
file modified, `scripts/serve_prod.sh` launching the repo `.venv` python. Full transcript in
`reports/t477_health_probe_recheck.txt`; the figures below are quoted from it.

    $ bash recheck.sh                       # utc 2026-12-09T03:54:05Z
    head                     c656d391e03e61757c8c267aeae1c1b4e3150ae3
    listener pid             2178796
    stderr: server: waitress
    stderr: command: .venv/bin/python -m waitress --listen=127.0.0.1:8159 web.wsgi:application

    $ curl -sS --max-time 20 -D hdr -o body -w '<fmt>' http://127.0.0.1:8159/health
    code=200 bytes=132 time=0.002258

    HTTP/1.1 200 OK
    Content-Length: 132
    Content-Type: application/json
    Date: Wed, 09 Dec 2026 03:54:09 GMT
    Server: waitress

    {"commit": "c656d391e03e61757c8c267aeae1c1b4e3150ae3", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

    body sha256    7a7309ed224a61be0420364dd44ac982784055bab4070e55b49fe5ae8385a4c2
    top-level keys commit, max_part_header_bytes, max_upload_bytes, status
    VmHWM          22940 kB   (22.4 MiB)
    VmRSS          22940 kB
    Threads        5
    after SIGTERM  listeners on :8159 = 0

Same four keys, same 132 bytes, same 65536 and 20971520, waitress on the wire, and 36 kB below
T469's 22976 kB — allocator and import-order noise between two runs of the same entry point, not a
change in the probe's cost. (An earlier run of the same probe on this tree, at 03:51:09Z, read
22,876 kB; the spread across three runs including T469's is 100 kB.) The sha differs from T469's
because the commit differs; that is the probe's job.

The 503 path was exercised in the same script, because the runbook now states it. The tree at HEAD
was exported with `git archive` into a directory with no `.git` above it and served by the same
waitress, with no `EC8A_COMMIT_SHA`:

    $ curl -sS --max-time 10 -D hdr -o body http://127.0.0.1:8160/health
    HTTP/1.1 503 Service Unavailable
    Content-Length: 104
    Content-Type: application/json
    Server: waitress

    {"commit": "unknown", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "unready"}

Both servers were stopped with SIGTERM and both ports were checked closed afterwards (0 listeners).

## 4. Branch state

    $ git log -1 --format='%H %s' b5d11f9
    b5d11f9ce3d00520e0430b30cd26c255c9224f1b reports: record the T464 probe against 5d3845a, health sha and detached checkout
    $ git log -1 --format='%H %s' c656d39
    c656d391e03e61757c8c267aeae1c1b4e3150ae3 web: answer /health 503 unready when no serving sha resolves (T472)
    $ git merge-base --is-ancestor b5d11f9 c656d39 ; echo $?
    0
    $ git rev-list --count b5d11f9..c656d39
    1
    $ git branch --contains b5d11f9
    * t461-idle-bound
    $ git remote -v
    (no output)

One branch carries both, the tip is one commit above the probe-proved commit, and there is no
remote. What c656d39 changes above b5d11f9, read from `git diff --name-status b5d11f9 c656d39`:

    A    evidence/health_unready.md
    A    reports/t472_health_green.txt
    A    reports/t472_health_probe.txt
    A    reports/t472_health_red.txt
    M    tests/test_web_http.py
    M    web/README.md
    M    web/service.py

`web/service.py` is one of the three runtime files T447 and T449 measured, and it did change:
f2346caf09a3231bcd3e5f5fcadf6b8911063a2496ac1eae905c4d09ddfe970a at b5d11f9,
41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 at c656d39. The change is the
unready branch behind `/health`; the extract route's caps and the record contract are the constants
and code the runbook already documents. `web/wsgi.py` (97f4d829), `scripts/serve_prod.sh`
(80af9e80) and `requirements-prod.txt` (b489ba46) are byte-identical at both commits, and the
runbook's headline `VmHWM` figure is quoted from the b5d11f9 measurement, not from the tip.

If a host is deployed at c656d39 rather than b5d11f9, the runbook's 503 row applies as written. At
b5d11f9 the same unresolvable-sha condition is a 200 with `commit` `unknown`, which is the one line
of the runbook that does not hold for the older commit.

## 5. Not claimed

- One client, one request per probe, loopback, no concurrency, no keep-alive, no TLS, no proxy, no
  supervisor. Neither the T469 figure nor this ticket's re-measurement comes from a provisioned
  host; nothing was installed and nothing was deployed.
- A 200 from `/health` proves the process is up, imports this app, can resolve a serving sha and
  reports the two caps. It does not prove the extractor works, the upload path accepts a body, or
  the release directory is the one the symlink names — section 8.1's `git rev-parse HEAD` check is
  what covers the last one, and section 9's smoke test is what covers extraction.
- The memory figure belongs to this host, this interpreter build and this pinned waitress. It
  includes the `jsonschema` import the record contract pulls in. Another Python minor, another
  waitress, or a warm second request would move it, and it is not a per-request figure.
- The `--max-time 20` in the probe is the client's bound, not a server deadline. Section 6 of the
  runbook records that waitress 3.0.2 and the route have no wall-clock request deadline.

## 6. Commit and state

One doc-only commit on `t461-idle-bound`, whose parent is c656d391e03e61757c8c267aeae1c1b4e3150ae3.
It modifies `deploy/HOST_RUNBOOK.md`, adds this file, and adds the two probe records
`reports/health_probe.txt` (T469's) and `reports/t477_health_probe_recheck.txt` (this ticket's).
It touches no code, no test and no unit file.

This file cannot name its own commit or its own sha256, since either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T469.md
    git status --porcelain          # expect nothing but this file and the two above

Nothing was pushed. `git remote -v` prints nothing, there is no remote-tracking ref, and the branch
has no upstream.

Liskov Anda
