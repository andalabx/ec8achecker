# Deploy handoff: the branch at c656d39, proved from d127ac0 (T481)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T481 (engineering). Advances the deploy handoff from d127ac0, the target of
`evidence/DEPLOY_HANDOFF_T447.md`, to c656d39, the commit `evidence/DEPLOY_HANDOFF_T469.md` called
the branch tip when it was written.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t461-idle-bound`, the only branch that carries either commit
Handoff target: c656d391e03e61757c8c267aeae1c1b4e3150ae3 (c656d39), "web: answer /health 503 unready
when no serving sha resolves (T472)"
Branch tip when this document was written: b003118088752a592f1a9a12953414b298442ffa (b003118),
"deploy: put the T469 health probe in the runbook and the deploy handoff (T477)", one commit above
the target, documentation only
Base of the chain: d127ac09474e052f45812e0d3da5a5e31dfd8d2f (d127ac0), "web: serve
web.wsgi:application under waitress and record the T436 probe (T447)"
Scope: documents only. No code, test, unit file or dependency changed by this ticket. Nothing was
pushed and nothing was deployed. `git remote -v` prints nothing in this repository, so there is no
remote to push to.

## 1. Result

d127ac0 is an ancestor of c656d39, eight commits apart along a single parent chain, and every one of
those eight commits is reachable from `t461-idle-bound`. At c656d39 the suite is 42 tests, green
under Python 3.12.3 and Python 3.14.9, against 37 tests at d127ac0. `GET /health` answers 200 with
the serving sha when one resolves, 503 with `status: "unready"` and `commit: "unknown"` when none
does, and both answers carry the two request limits. The 503 is measured here on a fresh checkout of
c656d39, not inherited from the earlier records.

## 2. Ancestry, proved in a fresh clone

Measured in a clone made with `git clone --no-hardlinks /home/liskov/work/repos/naijaocr
/home/liskov/.hermes/cache/scratch/t481_clone`, its `origin` removed, worktree clean. Quoted output,
run 2026-12-09T04:05Z:

    $ git merge-base --is-ancestor d127ac0 c656d39 ; echo $?
    0
    $ git merge-base d127ac0 c656d39
    d127ac09474e052f45812e0d3da5a5e31dfd8d2f
    $ git rev-list --count d127ac0..c656d39
    8

Exit 0 from `merge-base --is-ancestor` is the ancestry claim itself: the command exits 1 when the
first commit is not an ancestor of the second. The merge base is d127ac0 and not some earlier
commit, so d127ac0 is on the path and not a sibling story. Eight commits sit between the two.

The parent links, each commit naming the commit before it, read with `git log --format='%H %P'`:

    $ git log --format='%H %P' d127ac0..c656d39
    c656d391e03e61757c8c267aeae1c1b4e3150ae3 b5d11f9ce3d00520e0430b30cd26c255c9224f1b
    b5d11f9ce3d00520e0430b30cd26c255c9224f1b 5d3845a2cefc4bade6fbcff11bf6ff856174cc3d
    5d3845a2cefc4bade6fbcff11bf6ff856174cc3d ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e
    ed865d7eff6d7c8e1ef0bb837dcac3f181cf820e 8dfa44b77131f1b3fb42eb8e5e199066ef6f17ac
    8dfa44b77131f1b3fb42eb8e5e199066ef6f17ac 401f83d6e523cddd6aaa4b766bd0ef8c74c2c546
    401f83d6e523cddd6aaa4b766bd0ef8c74c2c546 e0e69ef459ba1f3015e239f584b1323566f9d295
    e0e69ef459ba1f3015e239f584b1323566f9d295 c42b0b383b471f28a327aa1766ef675cb4b774b5
    c42b0b383b471f28a327aa1766ef675cb4b774b5 d127ac09474e052f45812e0d3da5a5e31dfd8d2f

Each line has exactly one parent, so the chain has no merge and no second path from d127ac0 to
c656d39. The same link for the target read directly from the object:

    $ git cat-file -p c656d39 | head -6
    tree 99288b65d6b5ec7b80c82cce52248d5c7da72dba
    parent b5d11f9ce3d00520e0430b30cd26c255c9224f1b
    author Liskov Anda <liskov@andalabx.com> 1796787180 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796787180 +0100

    web: answer /health 503 unready when no serving sha resolves (T472)

Reachability, with the clone checked out at the target:

    $ git branch -a --contains c656d39
    * (HEAD detached at c656d39)
      t461-idle-bound
    $ git status --porcelain
    (no output)

One branch, clean tree, no untracked file in the clone.

## 3. The eight commits

Read with `git log --reverse --format='%h %s' --shortstat d127ac0..c656d39`, blank separator lines
removed:

| commit | subject | files |
|---|---|---|
| c42b0b3 | deploy: pin the production dependency set and write the host runbook (T449) | 4 changed, 554 insertions |
| e0e69ef | evidence: advance the deploy handoff from 816bcab to d127ac0 (T453) | 1 changed, 232 insertions |
| 401f83d | web: bound the multipart part-header block at 64 KiB of counted bytes (T456) | 5 changed, 289 insertions, 21 deletions |
| 8dfa44b | scripts: send the T436 probe's twenty requests concurrently and record the T459 burst | 2 changed, 480 insertions, 78 deletions |
| ed865d7 | scripts: hold fifty half-open connections against the waitress entry (T461) | 2 changed, 1028 insertions |
| 5d3845a | web: serve GET /health with the serving commit and the two request limits (T464) | 11 changed, 599 insertions, 10 deletions |
| b5d11f9 | reports: record the T464 probe against 5d3845a, health sha and detached checkout | 1 changed, 18 insertions |
| c656d39 | web: answer /health 503 unready when no serving sha resolves (T472) | 7 changed, 535 insertions, 12 deletions |

Three of the eight commits change runtime code: 401f83d bounds the part-header block, 5d3845a adds
`GET /health`, c656d39 makes an unresolvable sha a 503. The rest add the runbook, the probes, the
records and the handoff documents.

## 4. Cumulative diff and the runtime files

    $ git diff --shortstat d127ac0 c656d39
     26 files changed, 3714 insertions(+), 100 deletions(-)

26 files: `deploy/HOST_RUNBOOK.md`, `deploy/ec8achecker.service`, `requirements-prod.txt`,
`scripts/probe_extract_load20.py` (extended), `scripts/probe_idle_conn.py` (new),
`web/service.py`, `web/__init__.py`, `web/README.md`, `tests/test_web_http.py`, four evidence
documents and thirteen probe transcripts under `reports/`. The full `git diff --stat` list is one
command away and is not repeated here.

The four runtime files that T447 and T449 measured, hashed at the target with
`git show c656d39:<path> | sha256sum`:

| file | sha256 at c656d39 | sha256 at d127ac0 (T447 table) |
|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748 |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 |
| `Makefile` | 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e | 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e |

Three of the four are byte-identical to the T447 handoff, so the WSGI entry point, the serve script
and the build target did not move across eight commits. `web/service.py` did move, twice: 401f83d
bounded the part-header block and 5d3845a plus c656d39 added the health route and its unready
answer. The constants the runbook quotes are unchanged: `MAX_PART_HEADER_BYTES` 65536 and
`MAX_UPLOAD_BYTES` 20971520, both visible in every probe body below. The same four hashes hold at
the branch tip b003118, so nothing in the runtime moved above the target either.

## 5. /health at c656d39: 200 with a sha, 503 without one

Fresh measurement, 2026-12-09T04:07:56Z, waitress 3.0.2 under Python 3.12.3 from the repo `.venv`,
started as `python -m waitress --listen=127.0.0.1:<port> web.wsgi:application` with
`EC8A_COMMIT_SHA` unset. Two trees: the clone at c656d39, which has a `.git` directory, and a
`git archive c656d39` export in `scratch/t481_nogit`, which has no `.git` above it.

The ready case, clone at c656d39:

    $ curl -sS --max-time 10 -D hdr -o body -w '<fmt>' http://127.0.0.1:8171/health
    code=200 bytes=132 time=0.001665

    HTTP/1.1 200 OK
    Content-Length: 132
    Content-Type: application/json
    Date: Wed, 09 Dec 2026 04:07:58 GMT
    Server: waitress

    {"commit": "c656d391e03e61757c8c267aeae1c1b4e3150ae3", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

    body sha256   7a7309ed224a61be0420364dd44ac982784055bab4070e55b49fe5ae8385a4c2
    VmHWM         22888 kB
    VmRSS         22888 kB
    Threads       5
    after SIGTERM listeners on :8171 = 0

The unready case, exported tree, no `.git`, no `EC8A_COMMIT_SHA`:

    $ curl -sS --max-time 10 -D hdr -o body http://127.0.0.1:8172/health
    code=503 bytes=104 time=0.002145

    HTTP/1.1 503 Service Unavailable
    Content-Length: 104
    Content-Type: application/json
    Date: Wed, 09 Dec 2026 04:08:02 GMT
    Server: waitress

    {"commit": "unknown", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "unready"}

    body sha256   656c0938a8f76d704c618bd870c2fed2499e55ff2340d5a3b8ae413c408c800e
    VmHWM         23248 kB
    after SIGTERM listeners on :8172 = 0

The third case, the same exported tree with a declared sha and still no `.git`, answers 200 with
that sha, which separates "cannot read a sha" from "is not new enough to have the route":

    $ env EC8A_COMMIT_SHA=9f8e7d6c5b4a39281706f5e4d3c2b1a09f8e7d6c python -m waitress --listen=127.0.0.1:8173 web.wsgi:application
    $ curl -sS --max-time 10 http://127.0.0.1:8173/health
    code=200 bytes=132
    {"commit": "9f8e7d6c5b4a39281706f5e4d3c2b1a09f8e7d6c", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

All three bodies carry the same four keys, `commit`, `max_part_header_bytes`, `max_upload_bytes`,
`status`, and no others. The 200 body is 132 bytes and the 503 body 104 bytes because the sha string
is 40 characters and `unknown` is 7.

Where the 503 comes from, `web/service.py` at c656d39:

    91:  UNKNOWN_COMMIT = "unknown"
    176:    resolved = SERVING_COMMIT not in ("", UNKNOWN_COMMIT)
    178:        "status": "ok" if resolved else "unready",
    179:        "commit": SERVING_COMMIT or UNKNOWN_COMMIT,
    593:            status = "200 OK" if payload["status"] == "ok" else "503 Service Unavailable"

`serving_commit()` returns `UNKNOWN_COMMIT` when no readable `.git` sits above `web/` and
`EC8A_COMMIT_SHA` is unset, at lines 156, 162 and 163. The route maps `status` to the response line,
so an unready process is a 503 and a ready one a 200. Nothing else changed in that commit: the
extract route, the 405 for a non-GET method and the 404 for every other path are the bytes 401f83d
and 5d3845a left.

Why the 503 matters for a deploy: a process that cannot name its release is not ready, because a
monitor that accepts a 200 from it cannot tell the release it is watching apart from an older or a
newer one. The 503 is the signal a supervisor or an uptime check acts on. 405 (`POST /health`) and
404 (`GET /healthz`) mean the route is not there; a connection refusal means no process; a timeout
means the process accepted the connection and did not answer.

The same 503 paragraph is in `web/README.md` at c656d39, lines 37 to 43. It is in
`deploy/HOST_RUNBOOK.md` only from b003118, the tip, because T477 added the readiness row there
after the target. A host deployed at c656d39 answers 503 as recorded here whether or not its runbook
mentions it.

Prior record, for cross-check rather than as the measurement above: `reports/t477_health_probe_recheck.txt`
recorded the same probe at c656d39 at 03:54Z, 200 with 132 bytes and body sha256 7a7309ed..., and
`reports/t472_health_probe.txt` recorded the 503 with 104 bytes. This ticket's run reproduced the
200 body byte for byte, and the 503 body's `sha256` is stated above so the next run can compare.

## 6. Test count

Full suite at c656d39 in the clone, `make check` with both interpreters. Trimmed to the totals:

    $ make check PYTHON=python3.12        # Python 3.12.3, jsonschema 4.10.3 from /usr/lib/python3/dist-packages
    Ran 42 tests in 9.928s
    OK
    exit status 0

    $ make check                          # Python 3.14.9, jsonschema 4.26.0 from the Hermes environment
    Ran 42 tests in 8.649s
    OK
    exit status 0

42 tests, no skip, no expected failure, exit 0 under both. The count per file, from
`python3.12 -m unittest <file>` on each of the seven files `TEST_FILES` names in the Makefile:

| file | d127ac0 | c656d39 |
|---|---|---|
| tests/test_record_schema.py | 5 | 5 |
| tests/test_reader_extract.py | 2 | 2 |
| tests/test_image_budget.py | 6 | 6 |
| tests/test_hostile_fixtures.py | 1 | 1 |
| tests/test_web_http.py | 18 | 23 |
| tests/test_web_error_keys.py | 4 | 4 |
| tests/test_wsgi_entry.py | 1 | 1 |
| total | 37 | 42 |

`make check PYTHON=python3.12` at d127ac0 in the same clone printed `Ran 37 tests in 5.669s` and
`OK`, which matches the 37 that `evidence/DEPLOY_HANDOFF_T447.md` told a reader to expect. The five
added tests are all in `tests/test_web_http.py`. The file holds 18 at d127ac0, 19 at 401f83d (the
part-header bound case), 21 at 5d3845a (two health-route cases), 23 at c656d39 (the 503 unready case
and the declared-sha case). The suite exercised the 503 on its own, as
the log line `"GET /health HTTP/1.1" 503 104` in the 42-test run shows; that is the unit path, not
the live probe in section 5.

## 7. Not claimed

- Nothing was pushed and nothing was deployed. `git remote -v` prints nothing, `t461-idle-bound` has
  no upstream, and no host has this tree.
- The probe is one client, one request per case, loopback, no concurrency, no keep-alive, no TLS,
  no proxy, no supervisor. `VmHWM` 22888 kB and 23248 kB are whole-process peaks for a process that
  imported the app, bound a port and answered one request, on this host, this interpreter build and
  waitress 3.0.2. They are not per-request figures and do not predict a loaded process.
- A 200 from `/health` proves the process is up, imports this app, resolves a serving sha and
  reports the two caps. It does not prove the extractor works, that an upload is accepted, or that
  the release directory is the one a symlink names. The runbook's `git rev-parse HEAD` cross-check
  and its smoke test cover those, and neither was run here.
- The 503 proves the unready branch on a tree with no `.git` and no declared sha. It does not prove
  behaviour for a corrupt `.git`, an unreadable `.git/HEAD` or a `.git` whose HEAD names a sha the
  host does not have.
- The eight-commit chain is proved in a local clone of a local repository. It says nothing about any
  other copy of this history.

## 8. Commit and state

One doc-only commit on `t461-idle-bound`, whose parent is
b003118088752a592f1a9a12953414b298442ffa. It adds this file and touches nothing else. No code, no
test, no unit file, no dependency, no runbook line.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_c656d39.md
    git show --stat --oneline HEAD          # expect one file, this one
    git status --porcelain                  # expect nothing

Nothing was pushed. There is no remote, no remote-tracking ref and no upstream branch.

Liskov Anda
