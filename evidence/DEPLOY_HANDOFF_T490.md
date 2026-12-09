# Deploy handoff: the branch at ec9291b, proved from a fresh clone (T494)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T494 (engineering). Advances the deploy handoff from c656d39, the target of
`evidence/DEPLOY_HANDOFF_c656d39.md`, to ec9291b, the T490 tip that makes the section 9 smoke test a
make target.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t490-check-smoke`, the only branch that carries the tip
Handoff target: ec9291b2f416f6e11553d40ca82c0fe4b654b9cd (ec9291b), "reports: record the check-smoke
green run and the mutated-fixture red run (T490)"
Base of the chain: c656d391e03e61757c8c267aeae1c1b4e3150ae3 (c656d39), "web: answer /health 503
unready when no serving sha resolves (T472)"
Scope: documents only. No code, test, unit file or dependency changed by this ticket. Nothing was
pushed and nothing was deployed. `git remote -v` prints nothing in this repository, so there is no
remote to push to.

## 1. Result

c656d39 is an ancestor of ec9291b, six commits apart along a single parent chain, and every one of
those six is reachable from `t490-check-smoke`. At the tip, `make check-smoke` is a real target: run
from a fresh clone it starts `web.wsgi:application` under the unit's waitress flags, sends the
runbook's one request, compares the four figures and exits 0 on 200, `Server: ec8achecker`, 1122
bytes and sha256 `f23881b5...5363f1`. The same target with a mutated record fixture exits 2 with the
body still 200 and 1122 bytes, so the target is red on the hash alone and not on setup. `make check`
is 42 tests and exit 0 under Python 3.12.3 and Python 3.14.9, the same 42 as at c656d39. Everything
in sections 2 to 8 was measured in a clone of this repository made for this ticket, not inherited
from the T490 transcripts.

Quoted command output in this document is verbatim except where a line is marked trimmed. Prose is
mine.

## 2. Ancestry, proved in a fresh clone

Measured in a clone made with `git clone --no-hardlinks -b t490-check-smoke
/home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t494_handoff`, its `origin`
removed, worktree clean. Quoted output, run 2026-12-09T05:08:16Z:

    $ git merge-base --is-ancestor c656d39 ec9291b ; echo $?
    0
    $ git merge-base c656d39 ec9291b
    c656d391e03e61757c8c267aeae1c1b4e3150ae3
    $ git rev-list --count c656d39..ec9291b
    6

Exit 0 from `merge-base --is-ancestor` is the ancestry claim itself: the command exits 1 when the
first commit is not an ancestor of the second. The merge base is c656d39 and not an earlier commit,
so c656d39 is on the path and not a sibling story. Six commits sit between the two.

The parent links, each commit naming the commit before it, read with `git log --format='%H %P'`:

    $ git log --format='%H %P' c656d39..ec9291b
    ec9291b2f416f6e11553d40ca82c0fe4b654b9cd ac2c8eee43e0287ebda8ef818395a761b9b16f4a
    ac2c8eee43e0287ebda8ef818395a761b9b16f4a dfb116c5743db0923de0054c2c7b9c39b45dfe74
    dfb116c5743db0923de0054c2c7b9c39b45dfe74 c2ffb91fcce95487cabb167cb825f505a348af7e
    c2ffb91fcce95487cabb167cb825f505a348af7e 37e3bf5ddf6a5c2c0aeec41132a44c0a83d6babc
    37e3bf5ddf6a5c2c0aeec41132a44c0a83d6babc b003118088752a592f1a9a12953414b298442ffa
    b003118088752a592f1a9a12953414b298442ffa c656d391e03e61757c8c267aeae1c1b4e3150ae3

Each line has exactly one parent, so the chain has no merge and no second path from c656d39 to
ec9291b. The same link for the tip, read directly from the object:

    $ git cat-file -p ec9291b | head -6
    tree 9e26ff06920b2866b71c1a90add90840d702fba3
    parent ac2c8eee43e0287ebda8ef818395a761b9b16f4a
    author Liskov Anda <liskov@andalabx.com> 1796791477 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796791477 +0100

    reports: record the check-smoke green run and the mutated-fixture red run (T490)

Reachability, with the clone checked out at the tip:

    $ git branch --show-current
    t490-check-smoke
    $ git branch -a --contains ec9291b
    * t490-check-smoke
    $ git branch -a --contains c656d39
    * t490-check-smoke
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

One branch carries both commits, the tree is clean, and the clone has no remote. The clone carries a
`.venv` for this ticket's runs; `.gitignore` lists `.venv/`, so it does not dirty the tree.

## 3. The six commits

Read with `git log --reverse --format='COMMIT %h' --shortstat c656d39..ec9291b`, the blank separator
lines removed:

| commit | subject | files |
|---|---|---|
| b003118 | deploy: put the T469 health probe in the runbook and the deploy handoff (T477) | 4 changed, 446 insertions |
| 37e3bf5 | evidence: advance the deploy handoff to c656d39 and prove the chain from d127ac0 (T481) | 1 changed, 281 insertions |
| c2ffb91 | smoke: script the section 9 request with its four figures pinned (T485) | 2 changed, 286 insertions |
| dfb116c | reports: record the T485 smoke pass and the hash-only failure (T485) | 2 changed, 91 insertions |
| ac2c8ee | make: run the section 9 smoke test as check-smoke (T490) | 1 changed, 18 insertions |
| ec9291b | reports: record the check-smoke green run and the mutated-fixture red run (T490) | 2 changed, 103 insertions |

Two of the six change a file the build reads: ac2c8ee adds the `check-smoke` target to the
`Makefile`, and c2ffb91 adds `scripts/smoke.sh`, which is the target's body. The others add the
runbook line, two handoff documents and four transcripts.

## 4. Cumulative diff and the runtime files

    $ git diff --shortstat c656d39 ec9291b
     11 files changed, 1225 insertions(+)

No deletions, no test file, no `web/` file, no unit file, no requirements file:

    $ git diff --name-status c656d39 ec9291b
    M  Makefile
    M  deploy/HOST_RUNBOOK.md
    A  evidence/DEPLOY_HANDOFF_T469.md
    A  evidence/DEPLOY_HANDOFF_c656d39.md
    A  reports/health_probe.txt
    A  reports/t477_health_probe_recheck.txt
    A  reports/t485_smoke_fail.txt
    A  reports/t485_smoke_pass.txt
    A  reports/t490_check_smoke_green.txt
    A  reports/t490_check_smoke_red.txt
    A  scripts/smoke.sh

The four runtime files T481 hashed, hashed at the tip with `git show ec9291b:<path> | sha256sum` and
compared with the c656d39 column of that handoff's table:

| file | sha256 at ec9291b | sha256 at c656d39 (measured, and T481's table) | bytes |
|---|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 2537 |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 31152 |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 2045 |
| `Makefile` | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e | 2067 |

Three of the four are byte-identical to the T481 handoff, so the WSGI entry point, the serve script
and the app did not move across six commits. The `Makefile` moved once, at ac2c8ee, and its whole
history in this range is one step:

    $ for c in c656d39 b003118 37e3bf5 c2ffb91 dfb116c ac2c8ee ec9291b; do
    >   printf '%s %s\n' "$c" "$(git show $c:Makefile | sha256sum | cut -d' ' -f1)"; done
    c656d39 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    b003118 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    37e3bf5 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    c2ffb91 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    dfb116c 9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e
    ac2c8ee df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9
    ec9291b df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9

The five files the smoke test depends on, hashed at the tip:

| file | sha256 at ec9291b | bytes |
|---|---|---|
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | 10304 |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | 6986 |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | 1235 |
| `deploy/ec8achecker.service` | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | 3522 |
| `requirements-prod.txt` | b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762 | 3023 |

`scripts/smoke.sh` is byte-identical at c2ffb91 and at the tip, so the script T485 landed is the
script the target runs; only the `Makefile` and the transcripts moved above it. The record fixture's
sha256 and 1235 bytes matter for section 7: the mutation rewrites one field and keeps both that byte
count and the served body's 1122 bytes.

## 5. The check-smoke target in the Makefile

At the tip, `Makefile` lines 43 to 47, quoted from `grep -n 'SMOKE_ARGS\|check-smoke' Makefile`:

    43:SMOKE_ARGS ?=
    44:
    45:.PHONY: check-smoke
    46:check-smoke:
    47:	scripts/smoke.sh $(SMOKE_ARGS)

The recipe is one line and the target takes the script's exit status, so the make exit code is the
script's. The comment block above it, lines 37 to 42, says what the target is for and how to reach
the negative run:

    37:# `make check-smoke` runs the section 9 request through scripts/smoke.sh and exits with its
    38:# status, so a figure that no longer matches the pinned body is a red make target. The
    39:# script picks the first interpreter that can import waitress (.venv, python3.12, python3);
    40:# pass --python through SMOKE_ARGS to override that. SMOKE_ARGS is the only way to reach the
    41:# script's negative run, which is how the red path was proved:
    42:#   make check-smoke SMOKE_ARGS="--record-fixture /tmp/mutated_record.json"

Three properties of this target that a deploy needs and that are visible in those lines:

- `SMOKE_ARGS` defaults to empty, so a bare `make check-smoke` is the pinned green path and nothing
  else.
- `PYTHON` from `make check` is not forwarded. `scripts/smoke.sh` does its own search (`.venv`,
  `python3.12`, `python3`) and exits 2 if none of them imports waitress, so an operator who needs a
  specific interpreter passes `--python` through `SMOKE_ARGS`.
- The target is `PHONY`, so it runs every time and no file named `check-smoke` can satisfy it.

The figures the script pins are the runbook's section 9 figures, from `scripts/smoke.sh` lines 49 to
52: `EXPECT_STATUS=200`, `EXPECT_SERVER=ec8achecker`, `EXPECT_BYTES=1122`,
`EXPECT_SHA256=f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`. The same 1122
bytes and the same hash are in `deploy/HOST_RUNBOOK.md` section 9, so the script and the runbook
cannot drift apart without one of them going red.

The `Makefile` header also names the target in its own words, lines 9 to 12: it "runs the section 9
smoke test added in T485", starts waitress on a free loopback port, posts the sample sheet once and
compares the four figures. So the target is documented where a reader of the `Makefile` meets it.

## 6. Green run from the fresh clone

`make check-smoke` in the clone at ec9291b, 2026-12-09T05:08:37Z, the clone's own `.venv` (Python
3.12.3, waitress 3.0.2 installed from the pinned wheel, jsonschema 4.10.3 inherited from the system
site packages), free loopback port 33529, pid 2242373. Full output:

    $ make check-smoke
    scripts/smoke.sh
    T485 smoke test, runbook section 9, one POST /extract

    == 0. tree
      git HEAD           ec9291b2f416 reports: record the check-smoke green run and the mutated-fixture red run (T490)
      entry point        web.wsgi:application
      interpreter        /home/liskov/.hermes/cache/scratch/t494_handoff/.venv/bin/python 3.12.3
      waitress           3.0.2
      fixture            /home/liskov/.hermes/cache/scratch/t494_handoff/fixtures/sample_sheet_stub.png
      fixture sha256     9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

    == 1. server
      command            .../.venv/bin/python -m waitress --listen=127.0.0.1:33529 --threads=4 --backlog=64 --connection-limit=64 --channel-timeout=30 --cleanup-interval=10 --max-request-body-size=22020096 --max-request-header-size=65536 --ident=ec8achecker --no-expose-tracebacks web.wsgi:application
      pid                2242373
      bind               http://127.0.0.1:33529

    == 2. the request
      command            curl -sS -X POST -F image=@.../fixtures/sample_sheet_stub.png http://127.0.0.1:33529/extract
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 05:08:37 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    == 4. body
      keys     checks,fields,first_seen,image_sha256,provenance,rows,sheet_id,status,unread_rows
      sheet_id 024-13-04-006  status COMPLETE

    RESULT PASS: 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    $ echo $?
    0

Four lines are altered and every figure is as printed. The two `command` lines elide the clone's
absolute path prefix, and the banner and `RESULT` lines carry a comma and a colon where the script
prints a dash, because this document contains no dashes of that kind.

The four figures are the four the runbook pins, the body is the record for sheet `024-13-04-006`
with status `COMPLETE` and the nine keys section 9 lists, and the make target's exit status is 0.
The `git HEAD` line is the tip itself, so this is the tree being handed off and not a sibling.

The waitress flags on that command line are the unit's: `deploy/ec8achecker.service` carries
`--threads=4`, `--backlog=64`, `--connection-limit=64`, `--channel-timeout=30`,
`--cleanup-interval=10`, `--max-request-body-size=22020096`, `--max-request-header-size=65536`,
`--ident=ec8achecker`, `--no-expose-tracebacks` and `web.wsgi:application`, so a pass here is a pass
against the flags the service starts with.

The clone's `.venv` was built with `python3.12 -m venv --system-site-packages .venv` and waitress
3.0.2 installed from the local wheel with `--no-index`, so no network was used for the server.
jsonschema in that venv is the system 4.10.3, not the 4.26.0 pin; the route validates the record
against the same schema under either release, and the T490 transcripts ran against the repo's
`.venv` at 4.26.0. This is the one environment difference between this run and theirs.

One discrepancy between the recorded transcripts and this run, stated plainly: both
`reports/t490_check_smoke_green.txt` and `reports/t490_check_smoke_red.txt` name commit `dfb116c`,
one commit below ac2c8ee, and the green one is headed `command: make check-smoke`. `dfb116c`'s
`Makefile` has no `check-smoke` target at all, since `git show dfb116c:Makefile | grep -c
check-smoke` prints 0, because the target was still uncommitted in the working tree when T490
captured those runs. The transcripts are therefore not evidence that the target exists at a commit;
the target exists from ac2c8ee, and section 5 above plus this run at ec9291b are what prove it. The
figures in the transcripts are reproduced exactly at the tip.

## 7. Red run from the fresh clone: the target fails on the hash alone

The point of the negative run is that the target can go red for the right reason. The record is
mutated outside the repo, one field only, so the route still answers 200 with the same 1122 bytes and
the only figure that can move is sha256:

    $ sed 's/"sheet_id": "024-13-04-006"/"sheet_id": "024-13-04-007"/' \
    >   fixtures/sample_record.json > $SCRATCH/t494mut.5DUFUf/sample_record_mutated.json
    $ sha256sum fixtures/sample_record.json .../sample_record_mutated.json
    1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23  fixtures/sample_record.json
    3c3270e19c8b3cb8da17064f2404797330da0a2fcb257f6cbee716f972cd54f3  .../sample_record_mutated.json
    $ wc -c fixtures/sample_record.json .../sample_record_mutated.json
    1235 fixtures/sample_record.json
    1235 .../sample_record_mutated.json
    $ diff fixtures/sample_record.json .../sample_record_mutated.json
    2c2
    <   "sheet_id": "024-13-04-006",
    ---
    >   "sheet_id": "024-13-04-007",

`make check-smoke` with that record, 2026-12-09T05:08:42Z, port 46347, pid 2242565, trimmed to the
tree, the figures and the exit:

    $ make check-smoke SMOKE_ARGS="--record-fixture .../sample_record_mutated.json"
    scripts/smoke.sh --record-fixture .../sample_record_mutated.json
    T485 smoke test, runbook section 9, one POST /extract
    ...
      git HEAD           ec9291b2f416 reports: record the check-smoke green run and the mutated-fixture red run (T490)
      record fixture     .../sample_record_mutated.json (not the pinned fixtures/sample_record.json)
    ...

    == 2. the request
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 05:08:42 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    FAIL     60f620dffb428e7473992642247cdedc5aa1979d631170328fe6aa7234f96682  (expected f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1)

    == 4. body
      sheet_id 024-13-04-007  status COMPLETE

    RESULT FAIL: 1 of 4 checks did not match section 9's figures
      the route answered 200 with a different body: compare ec9291b2f416 before debugging the app
    make: *** [Makefile:47: check-smoke] Error 1

    $ echo $?
    2

Exit 2, not 1. `scripts/smoke.sh` reserves 1 for "a figure did not match" and 2 for "setup failed",
and it exits 1 here: run directly with the same argument, `scripts/smoke.sh --record-fixture ...`
printed the same FAIL block and returned 1. Make turns a failed recipe into its own `Error 1` line
and exits 2, which is the status the shell sees from `make` when a recipe fails. So the 2 in this
transcript is make's, and the script's own status is 1. What a pipeline reading `make check-smoke`
gets is non-zero either way, and an operator who needs the script's 1-versus-2 distinction runs
`scripts/smoke.sh` directly. The `Makefile:47` in the make error is the recipe line quoted in
section 5, so the failing target is identifiable from the error alone.

The mutated record reproduces T490's red figure byte for byte: `reports/t490_check_smoke_red.txt`
records `60f620dffb428e7473992642247cdedc5aa1979d631170328fe6aa7234f96682` at 1122 bytes and exit 2
against the same mutation, and this run at the tip gives the same three numbers. The tree under test
stayed clean: the mutated record lives outside the clone, and `git status --porcelain` after both
runs printed nothing.

## 8. Test count

`make check` in the clone, at the tip:

    $ make check PYTHON=python3.12
    Ran 42 tests in 7.260s
    OK
    exit 0

    $ make check
    Ran 42 tests in 5.706s
    OK
    exit 0

    $ make check PYTHON=.venv/bin/python
    Ran 42 tests in 8.405s
    OK
    exit 0

42 tests, no skip, no expected failure, exit 0 under all three. The first used Python 3.12.3 with
jsonschema 4.10.3 and Pillow 10.2.0 from the distribution packages. The second used the default
`python3`, Python 3.14.9, with jsonschema 4.26.0 and Pillow 13.0.0. The third used the clone's venv,
which sees the same system site packages. A detached worktree at c656d39 ran the same suite and
printed `Ran 42 tests in 8.692s` and `OK`, so the count did not move across the six commits.

The count per file, from `python3.12 -m unittest <file>` on each of the seven files `TEST_FILES`
names in the `Makefile`, at the tip:

| file | tests |
|---|---|
| tests/test_record_schema.py | 5 |
| tests/test_reader_extract.py | 2 |
| tests/test_image_budget.py | 6 |
| tests/test_hostile_fixtures.py | 1 |
| tests/test_web_http.py | 23 |
| tests/test_web_error_keys.py | 4 |
| tests/test_wsgi_entry.py | 1 |
| total | 42 |

The count is unchanged because none of the six commits touches a test file. The suite exercises the
extract route and the health route; it does not run `make check-smoke`, which needs waitress and a
bound port and is a separate target for that reason. The 42 tests and the smoke pass are two
different proofs: the suite proves the route contracts, the smoke target proves the deployed entry
point answers the runbook's request with the pinned body.

## 9. What a deploy at this tip can and cannot rely on

Can: `make check-smoke` exits 0 against `web.wsgi:application` under the unit's waitress flags, with
a body of 1122 bytes and sha256 `f23881b5...5363f1`, on a tree whose `Makefile`, `scripts/smoke.sh`
and `fixtures/` are the hashes in section 4. Can: the target exits non-zero when the body moves, and
prints the commit it tested, so a red run distinguishes a wrong tree from a broken app before anyone
debugs the app.

Cannot: a 200 from the stub does not prove a sheet was read. `scripts/smoke.sh` says so itself: the
route's extractor is `stub_extract`, which returns `fixtures/sample_record.json` and ignores the
uploaded image's bytes, so a pass proves the upload arrived, was bounded, went through the route and
satisfied the record contract. It proves nothing about OCR.

Gap a reader should know about: `deploy/HOST_RUNBOOK.md` section 9 still tells the operator to run
`scripts/smoke.sh` and does not name `make check-smoke`; `grep -n check-smoke
deploy/HOST_RUNBOOK.md` exits 1 with no output at the tip. The target is documented in the
`Makefile` header and in its own comment block, but the line an operator reads at 3am is the script.
Whoever next touches the runbook should add the one word, or the target stays a thing only the
`Makefile` knows about.

## 10. Not claimed

- Nothing was pushed and nothing was deployed. `git remote -v` prints nothing in this repository,
  `t490-check-smoke` has no upstream, and no host has this tree.
- The smoke test is one client, one request, loopback, no concurrency, no keep-alive, no TLS, no
  proxy, no supervisor. It proves the app and the flags, not the host.
- The red run proves the target goes non-zero on a body whose hash moved. It does not prove
  behaviour for a body that changed status or byte count, because the stub cannot produce those
  without changing the record contract, and it does not exercise the script's exit-2 setup paths.
- The clone's `.venv` was built for this ticket, is gitignored and is not part of the tree being
  handed off. Its jsonschema is 4.10.3 against the 4.26.0 pin, which is the one environment
  difference from the T490 transcripts; the server and the interpreter match.
- The six-commit chain is proved in a local clone of a local repository. It says nothing about any
  other copy of this history.

## 11. Commit and state

One doc-only commit on `t490-check-smoke`, whose parent is
ec9291b2f416f6e11553d40ca82c0fe4b654b9cd. It adds this file and touches nothing else. No code, no
test, no unit file, no dependency, no runbook line.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T490.md
    git show --stat --oneline HEAD          # expect one file, this one
    git status --porcelain                  # expect nothing

Nothing was pushed. There is no remote, no remote-tracking ref and no upstream branch.

Liskov Anda
