# Deploy handoff: the branch at 7072cf0, the tunnel cold start and restart, and the T541 runbook tip (T547)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T547 (engineering). Advances the deploy handoff from edda3d3, the commit that carries
`evidence/DEPLOY_HANDOFF_TIP.md`, to 7072cf0, the tip that carries the T541 runbook work.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t541-tunnel-runbook`, the only branch that carries the tip
Handoff target: 7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e (7072cf0), "runbook: write the tunnel cold
start and restart into section 10.1, with the pid and URL file paths, and record one cold start from
no tunnel process (T541)"
Base proved in section 2: edda3d3ee3c845ee00a4414fb71a355417229707 (edda3d3), "evidence: hand the
deploy off at c0f360b with the three-row matrix named (T525)"
Scope: documents and reports only. No Python file, test, fixture or unit file changed in this range.
The only script the range adds is `scripts/tunnel_restart.sh`, which belongs to T538. A `github`
remote exists at https://github.com/andalabx/ec8achecker.git and its `main` is edda3d3;
`t541-tunnel-runbook` has no upstream and no ref on that remote. Nothing was pushed, nothing was
deployed, and no systemd unit was installed or enabled.

## 1. Result

At 7072cf0, section 10.1 of `deploy/HOST_RUNBOOK.md` carries the cold start and the restart as
commands an operator can run: `scripts/tunnel_restart.sh start` on line 488 and
`scripts/tunnel_restart.sh restart` on line 491, with the host form of both on lines 515 to 524. The
section is new in T541; section 4 quotes the lines.

The cold start itself is a record, not a measurement of this ticket: `reports/tunnel_coldstart.txt`
reports one `start` from nothing running on :8140, origin pid 2456665 and tunnel pid 2456683, a
`GET /health` through the public URL that answered 200 with commit
`edda3d3ee3c845ee00a4414fb71a355417229707`, a `stop` that left the killed URL answering 530, and a
`restart` that published pid 2457508 on a different hostname with the same 200 and the same commit.
Section 5 quotes the record and separates it from the one read of that process pair this ticket made
at 09:46:23Z.

At the tip, `make check-smoke` exits 0 on status 200, `Server: ec8achecker`, 1122 bytes, sha256
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`. That figure is section 6.

The serving commit in the tunnel record is edda3d3, three commits behind the handoff target and the
base of this document. The app files are byte-identical at the two commits, which section 3 shows by
hash, so the tunnel was measured against the code the tip ships. What that still does not prove is
listed in section 8.

## 2. Target and ancestry, proved in a fresh clone

Measured in a clone whose command was:

    git clone --no-hardlinks -b t541-tunnel-runbook \
      /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t547/clone

with its `origin` removed. Quoted output:

    $ git log -1 --format='%H%n%s'
    7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e
    runbook: write the tunnel cold start and restart into section 10.1, with the pid and URL file paths, and record one cold start from no tunnel process (T541)
    $ git merge-base --is-ancestor edda3d3 HEAD ; echo $?
    0
    $ git merge-base edda3d3 HEAD
    edda3d3ee3c845ee00a4414fb71a355417229707
    $ git rev-list --count edda3d3..HEAD
    3
    $ git rev-list --min-parents=2 --count edda3d3..HEAD
    0
    $ git branch --show-current
    t541-tunnel-runbook
    $ git branch -a --contains HEAD
    * t541-tunnel-runbook
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

Exit 0 from `git merge-base --is-ancestor edda3d3 HEAD` is the ancestry claim this ticket asked for.
The command exits 1 when the first commit is not an ancestor of the second, so the doc commit this
file rides on descends from edda3d3 by the object graph and not by a claim in prose. The merge base is
edda3d3 itself, three commits lie between the two, and none of them has a second parent, so the chain
has no merge and no alternative path.

The same proof for the previous handoff target, so the two documents chain end to end:

    $ git merge-base --is-ancestor c0f360b HEAD ; echo $?
    0
    $ git rev-list --count c0f360b..HEAD
    4

The three commits, newest first:

    7072cf0 runbook: write the tunnel cold start and restart into section 10.1, with the pid and URL file paths, and record one cold start from no tunnel process (T541)
    10880ca tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538)
    736e7cb reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534)

The parent links, from `git log --format='%H %P' edda3d3..HEAD`:

    7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e 10880cac4eee825aaf12f8ad04c6acc6353767b4
    10880cac4eee825aaf12f8ad04c6acc6353767b4 736e7cbd6abb69d29d0d865b8be9e9daca489fc2
    736e7cbd6abb69d29d0d865b8be9e9daca489fc2 edda3d3ee3c845ee00a4414fb71a355417229707

The same links read from the objects:

    $ git cat-file -p 7072cf0 | head -2
    tree 7df94b7bb5d5b8413ba3b5d57a38769a9bb35a24
    parent 10880cac4eee825aaf12f8ad04c6acc6353767b4
    $ git cat-file -p 10880ca | head -2
    tree 05ef7fbde1f61bd8423a8a165210ef4be3c56834
    parent 736e7cbd6abb69d29d0d865b8be9e9daca489fc2
    $ git cat-file -p 736e7cb | head -2
    tree 75274651fc23b71dadca244373fefa70d22490e2
    parent edda3d3ee3c845ee00a4414fb71a355417229707

## 3. Cumulative diff and the runtime files

    $ git diff --shortstat edda3d3 HEAD
     8 files changed, 1258 insertions(+)

    $ git diff --name-status edda3d3 HEAD
    M       .gitignore
    M       deploy/HOST_RUNBOOK.md
    A       reports/public_bind.txt
    A       reports/tunnel_coldstart.txt
    A       reports/tunnel_coldstart_raw.log
    A       reports/tunnel_session_raw.log
    A       reports/tunnelt537_restart.txt
    A       scripts/tunnel_restart.sh

No deletion in the range. Five of the eight files belong to T534 and T538: `.gitignore` gained the
eight tunnel state paths, and `public_bind.txt`, `tunnel_session_raw.log`, `tunnelt537_restart.txt`
and `scripts/tunnel_restart.sh` came with the public bind and the tunnel script. T541 owns
`deploy/HOST_RUNBOOK.md`, `reports/tunnel_coldstart.txt` and `reports/tunnel_coldstart_raw.log`, and
nothing else, which the narrower range shows:

    $ git diff --name-status 10880ca HEAD
    M       deploy/HOST_RUNBOOK.md
    A       reports/tunnel_coldstart.txt
    A       reports/tunnel_coldstart_raw.log

From the previous handoff target, the whole chain is nine files:

    $ git diff --shortstat c0f360b HEAD
     9 files changed, 1640 insertions(+)

The ninth file is `evidence/DEPLOY_HANDOFF_TIP.md` itself.

The runtime files, read from the tip with `git show HEAD:<path> | sha256sum` and compared with the
same column in `evidence/DEPLOY_HANDOFF_TIP.md`:

| file | sha256 at 7072cf0 | bytes | sha256 quoted at c0f360b | state |
|---|---|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 2537 | same | unchanged |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 31152 | same | unchanged |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 2045 | same | unchanged |
| `Makefile` | 806118ce5f637bb06209aa3b2e84efb3a45ddd9eefc978515ba5cd4c90c98c56 | 2665 | same | unchanged |
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | 10304 | same | unchanged |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | 6986 | same | unchanged |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | 1235 | same | unchanged |
| `requirements-prod.txt` | 7948698887dc319df1ff253b93ef20d38a35ba97e5ced188b1750aba1ef631ca | 3247 | same | unchanged |
| `deploy/ec8achecker.service` | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | 3522 | same | unchanged |
| `reports/check_smoke_matrix.txt` | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | 8688 | same | unchanged |
| `scripts/check_smoke_matrix.sh` | 2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92 | 7474 | same | unchanged |
| `deploy/HOST_RUNBOOK.md` | 4cbe105faf9ec8bbb70c88352b28fa60f0d48f2ca6bea87ba2836c794b894971 | 40817 | 4f6424913a8407c82d6a51cb314ac90fca77d5c85f6524378340f10ffa891313 | moved by T541 |
| `scripts/tunnel_restart.sh` | 97fb6a19d76092c6deabbcdd2cb7b599b6e1311efb3581f5e4030dfc7ddcd52c | 7910 | absent | new in T538 |

Eleven of the thirteen files are byte-identical at c0f360b and at this tip. The runbook moved because
T541 appended section 10.1 and the amendment note. The tunnel script did not move inside this range:
`git diff 10880ca HEAD -- scripts/tunnel_restart.sh` prints nothing, and its sha256 is the one T538
recorded and the one section 10.1 names on runbook line 465.

The consequence for the tunnel record matters and is stated again in section 8: the origin tree the
probe answered from was edda3d3, and `web/wsgi.py`, `web/service.py`, `scripts/serve_prod.sh`, the
`Makefile` and the fixtures at edda3d3 and at 7072cf0 are the hashes above. The same app answered
200 at both commits.

## 4. Section 10.1 at the tip: the exact lines

The amendment note at the top of the file is lines 34 to 38 and names the transcript:

    34:Amended by T541 (engineering) on branch `t541-tunnel-runbook`: section 10.1 is new and carries the
    35:cold start, probe, kill and restart commands for the public quick tunnel that T538 scripted, with
    36:the pid and URL file paths and the one cold start measured from no tunnel process; section 12 gains
    37:one line for what that tunnel does not cover. The transcript is `reports/tunnel_coldstart.txt`.
    38:Nothing else in this file changed in that ticket.

The section heading is line 461, `### 10.1 The public quick tunnel: cold start, kill, restart`. The
eight state file paths are lines 471 to 478. The command block, which carries both commands the
ticket asked for, is lines 487 to 491:

    487:    scripts/tunnel_restart.sh state      # url, pid, and the origin's own /health code
    488:    scripts/tunnel_restart.sh start      # cold start: origin if :8140 is down, then the tunnel
    489:    scripts/tunnel_restart.sh probe      # GET <url>/health, retry, require 200 and the expected commit
    490:    scripts/tunnel_restart.sh stop       # TERM the recorded pid, KILL after 15 s, drop pid and URL
    491:    scripts/tunnel_restart.sh restart    # stop, then start

The cold start is defined as the pair `state` then `start`, and the definition is lines 493 to 498:

    493:A cold start is `state` then `start`, and it is cold in both senses: nothing is listening on
    494:`$EC8A_ORIGIN_PORT`, and no cloudflared is running for it. `start` brings up the origin first
    495:(`python -m waitress --listen=127.0.0.1:$EC8A_ORIGIN_PORT web.wsgi:application`, from
    496:`EC8A_SERVE_DIR`), waits for its `/health` to answer 200, then launches cloudflared and waits up to
    497:`EC8A_URL_WAIT` seconds for a `https://…trycloudflare.com` line in the log. If either step fails it
    498:exits non-zero and says which, so `start` is safe to read as a pass/fail on the pair.

The host form of the same pair is lines 515 to 524, with `start` on line 521 and `probe` on line 524:

    515:    EC8A_ORIGIN_PORT=8000 \
    516:    EC8A_SERVE_DIR=/srv/ec8achecker/current \
    517:    EC8A_STATE_DIR=/var/lib/ec8achecker/tunnel \
    518:    PYTHON=/srv/ec8achecker/venv/bin/python \
    519:    CLOUDFLARED=/usr/local/bin/cloudflared \
    520:    EC8A_EXPECT_COMMIT=$(git -C /srv/ec8achecker/current rev-parse HEAD) \
    521:    scripts/tunnel_restart.sh start
    522:    EC8A_STATE_DIR=/var/lib/ec8achecker/tunnel \
    523:    EC8A_EXPECT_COMMIT=$(git -C /srv/ec8achecker/current rev-parse HEAD) \
    524:    scripts/tunnel_restart.sh probe

One trap is worth naming for the operator, because a deploy at this tip runs into it. Line 509 of the
knob table gives the default `EC8A_EXPECT_COMMIT` and that default is the old sha:

    | `EC8A_EXPECT_COMMIT` | `edda3d3ee3c845ee00a4414fb71a355417229707` | the sha `probe` requires; set it per release, the default is the tree T538 and T541 measured |

The script pins the same value in its own default at `scripts/tunnel_restart.sh:26`,
`EXPECT_COMMIT=${EC8A_EXPECT_COMMIT:-edda3d3ee3c845ee00a4414fb71a355417229707}`. A `probe` against a
7072cf0 release that does not set the variable therefore answers 200 and fails on the sha, which is
the red path the transcript records and not a broken tunnel. The host form on line 520 sets it from
`rev-parse HEAD` and is the form to copy.

The measured block is lines 543 to 584 and is copied from the transcript, not run again here.

## 5. The tunnel transcript and the /health 200 body commit

The transcript is `reports/tunnel_coldstart.txt`, referenced from runbook line 37 and from line 543.
It is 245 lines and 11967 bytes, and the uninterrupted output behind it is
`reports/tunnel_coldstart_raw.log`, 160 lines and 12737 bytes. The record files in this range, with
their hashes at the tip:

| file | bytes | lines | sha256 |
|---|---|---|---|
| `reports/tunnel_coldstart.txt` | 11967 | 245 | 59607e22d4faf3be16b0e658268b207e14cfea94af9314ca3dff95e49cbe17d7 |
| `reports/tunnel_coldstart_raw.log` | 12737 | 160 | 1e5c8d4e7ec3d209284c4ec8dce9582c4a847c5cf3d44c186b1aecf55dcf7282 |
| `reports/tunnelt537_restart.txt` | 11644 | 236 | b0b3bbb70a1c12744b75abf0f5a58ce41ea1863179b19afc37f9899a89eede26 |
| `reports/public_bind.txt` | 9156 | 163 | f671e74bf820ff1d2c5cfb79d55631a333ecf49a972a38d3943c40af6b521161 |

The transcript's own scope block states the tree it measured:

    repo                 /home/liskov/work/repos/naijaocr
    branch, HEAD         t541-tunnel-runbook, 10880cac4eee825aaf12f8ad04c6acc6353767b4
                         (the T538 tip: the tunnel script, its report and its raw log)
    script under test    scripts/tunnel_restart.sh, unchanged from T538, sha256
                         97fb6a19d76092c6deabbcdd2cb7b599b6e1311efb3581f5e4030dfc7ddcd52c
    origin tree served   /home/liskov/work/t538-origin, detached at
                         edda3d3ee3c845ee00a4414fb71a355417229707

So the working tree at measurement time was 10880ca, the handoff target is one commit later, and the
app served was edda3d3. The two incarnations, quoted from the transcript:

    tunnel pid  origin pid  public url                                            /health
    2456683     2456665     https://meetings-chicago-invalid-educated.trycloudflare.com
                                                                                   200, edda3d3 (cold start)
                            -> killed: pid gone, url 530
    2457508     2456665     https://nutrition-patricia-suburban-ted.trycloudflare.com
                                                                                   200, edda3d3 (restart)

The `/health` body that answered 200 through the public URL, both after the cold start and after the
restart, quoted from the transcript:

    body: {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536,
           "max_upload_bytes": 20971520, "status": "ok"}

The 200 body commit is `edda3d3ee3c845ee00a4414fb71a355417229707`, on both URLs, with `probe`
reporting `attempt 13` on each, about 65 s after the URL line, and the killed URL answering 530
before the restart. The raw log carries the same lines with timestamps: `09:40:02Z attempt 13: HTTP
200` for the cold start, `09:40:03Z` for the 530 on the old URL, `09:41:09Z attempt 13: HTTP 200` for
the restart.

The record's own red path is in the same file and was not re-run: `probe` with
`EC8A_EXPECT_COMMIT=deadbeef...` on the live tunnel answered 200 and exited 1 with
`error: health answered 200 but the commit is not deadbeef...`, so a green `probe` asserts the sha
and not only the status.

One read of that process pair was made for this document, and it is not a new cold start. At
2026-12-09T09:46:23Z, with no changes since the transcript:

    $ curl -sS --max-time 5 http://127.0.0.1:8140/health
    {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}
    $ curl -sS --max-time 20 https://nutrition-patricia-suburban-ted.trycloudflare.com/health
    {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}
    HTTP 200
    $ ps -eo pid,cmd | grep -E 'cloudflared|waitress' | grep 8140
    2456665 /home/liskov/work/repos/naijaocr/.venv/bin/python -m waitress --listen=127.0.0.1:8140 --threads=4 --ident=ec8achecker --no-expose-tracebacks web.wsgi:application
    2457508 /tmp/cloudflared tunnel --url http://127.0.0.1:8140 --no-autoupdate --protocol http2 --loglevel info

Both pids named in the transcript are still the ones answering, so the body commit is confirmed
against the live pair and not only against a file. That read proves the tunnel and the origin are up
and serving edda3d3. It does not turn the transcript into a measurement at 7072cf0.

## 6. Fresh measurement at the tip: make check-smoke

Run once at the handoff target, in the clone from section 2, with a venv built for this ticket from
the local wheel directory so the run needed no network:

    $ python3.12 -m venv .venv
    $ .venv/bin/python -m pip install --no-index --no-deps --require-hashes \
        --find-links /home/liskov/.hermes/cache/scratch/t449_wheels -r requirements-prod.txt
    $ echo $?
    0
    $ .venv/bin/python -c 'import sys, importlib.metadata as m; print(sys.executable, sys.version.split()[0], "waitress", m.version("waitress"))'
    /home/liskov/.hermes/cache/scratch/t547/clone/.venv/bin/python 3.12.3 waitress 3.0.2

The run:

    $ make check-smoke
    scripts/smoke.sh
    == 0. tree
      git HEAD           7072cf0f7d9e runbook: write the tunnel cold start and restart into section 10.1, with the pid and URL file paths, and record one cold start from no tunnel process (T541)
      interpreter        /home/liskov/.hermes/cache/scratch/t547/clone/.venv/bin/python 3.12.3
      waitress           3.0.2
    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    $ echo $?
    0

Exit code 0, and the body sha256 is
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1` on 1122 bytes, which is the
frozen extract body every handoff since T447 quotes, from sheet_id 024-13-04-006. The full
transcript is `/home/liskov/.hermes/cache/scratch/t547/check-smoke.log`, 1913 bytes, sha256
`2988654a25b9d96dafcda23e8850f552f0778c16704333dc6490c07562490493`.

`make check` at the same tip, because the tip adds a markdown file and two reports and the suite is
cheap to confirm rather than assume:

    $ make check PYTHON=python3.12
    Ran 42 tests in 5.283s

    OK
    $ echo $?
    0

That interpreter is /usr/bin/python3.12, 3.12.3, with jsonschema 4.10.3 from the distribution
packages. The log is `/home/liskov/.hermes/cache/scratch/t547/check.log`, 2231 bytes, sha256
`ca2974c2be900d127e1a92ef3796e0ddf110e03a867a84ca1c269b2ce647f634`. The previous handoff reports
the same 42 tests, so no test file moved in this range.

`git diff --check` on the staged file for this commit exits 0. On T541's commit it exits 2, with three
trailing-whitespace lines in `reports/tunnel_coldstart_raw.log` (pasted `ps` and `ss` output). That
is a defect in the raw log, not in the runbook text, and it is left as committed.

## 7. What a deploy at this tip can rely on

Can: the cold start and the restart are two named commands in the runbook, from the repository root
(lines 487 to 491) and in host form with `/srv/ec8achecker` paths and an installed cloudflared
(lines 515 to 524), and the section states what `start` does, what `probe` asserts, what `stop`
refuses to signal, and why the first requests after a start fail. Can: the cold start was measured
from a state with no cloudflared and no listener on :8140 and the transcript carries the preconditions
that were checked (`url none`, `pid none`, `origin http 000`). Can: `GET /health` through the public
URL returned 200 with commit edda3d3 twice, on two different pids and two different hostnames, and
the killed hostname answered 530, so the second 200 was a new tunnel. Can: at 7072cf0 the pinned
extract body is 200, `Server: ec8achecker`, 1122 bytes,
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`, from `make check-smoke`, exit
0. Can: `make check` is 42 tests, exit 0, at the same commit. Can: the app files, the fixture, the
smoke script and the pinned dependency file at edda3d3, at 10880ca and at this tip are the hashes in
section 3, so the tunnel measured the same code the tip ships.

## 8. Not claimed

- Nothing was pushed and nothing was deployed. A `github` remote exists at
  https://github.com/andalabx/ec8achecker.git with `main` at edda3d3, `git ls-remote --heads github`
  lists no `t541-tunnel-runbook`, and the branch has no upstream. No systemd unit was installed or
  enabled, and section 10.1's script is not a unit.
- The cold start was not re-run for this document. Section 5 quotes T541's record and adds one read
  of the same live pids at 09:46:23Z. The transcript ran with the worktree at 10880ca and served
  edda3d3, the base of this document and three commits before the tip; the app files are identical
  by hash, but no tunnel was started from a 7072cf0 checkout.
- A green `start` and a 200 from `/health` say the tunnel is up and the origin answers with the
  expected sha. They do not prove `/extract` through the tunnel: the transcript requested `/health`
  only, and this document did the same.
- The host form on lines 515 to 524 is not measured. `/srv/ec8achecker`,
  `/var/lib/ec8achecker/tunnel` and an installed `/usr/local/bin/cloudflared` do not exist on this
  machine. The measured form is the same script on this host's paths, with `/tmp/cloudflared` and
  `reports/` as the state directory.
- The tunnel is a script with no supervision: no restart after a reboot or a crash, no `Restart=`,
  and a new hostname at every `start`. TLS terminates at Cloudflare's edge, not on the host. Nothing
  in this document makes it a unit.
- One client, one request at a time, on loopback for the origin. No concurrency, no keep-alive, no
  load, no access log, no wall-clock request deadline.
- `make check-smoke` at the tip is one interpreter, 3.12.3 in the clone's venv. The three-row matrix
  from T521 was not re-run for this ticket; its last recorded state is green, measured at 721a0ea in
  `reports/t521_smoke_matrix/run_post_commit.txt`, and the four figures the single run compares are
  the same four.
- `git diff --check` on T541's commit exits 2 for trailing whitespace in the raw log, as section 6
  states. Nothing was rewritten to hide it.
- The clone, its venv and the scratch logs are this ticket's measurement environment. They are not
  part of the tree being handed off.

## 9. Commit and state

One doc-only commit on `t541-tunnel-runbook`, whose parent is 7072cf0, the handoff target above. It
adds this file and touches nothing else: no code, no test, no unit file, no dependency, no runbook
line, no report.

`scripts/verify_change.py` on this commit exits 1, with two identity checks red as the earlier
handoffs record: `author_ok` expects "Anda Usman" and `email_ok` expects `anda@andausman.com` or
`anda@andalabx.com`, and this commit is authored as Liskov Anda <liskov@andalabx.com>. A third check,
`no_remote`, is red because a `github` remote is configured, which section 8 states. `branch_not_main`,
`tests_pass` (42 passed, 25 subtests passed) and `diff_whitespace_ok` are green. Nothing in this
change was made with Anda's accounts.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T541.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect nothing

Nothing was pushed. `refs/remotes/github/main` is still at edda3d3, `git branch -r --contains
7072cf0` prints nothing, and `t541-tunnel-runbook` has no upstream branch.

Liskov Anda
