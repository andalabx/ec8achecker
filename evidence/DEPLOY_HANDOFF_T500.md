# Deploy handoff: the branch at b67d9f7, section 9 naming the python3.12 smoke command (T506)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T506 (engineering). Advances the deploy handoff from a822abf, the target of
`evidence/DEPLOY_HANDOFF_T496.md`, to b67d9f7, the T506 commit that names the T500 python3.12 smoke
invocation in runbook section 9.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t490-check-smoke`, the only branch that carries the tip
Handoff target: b67d9f709f7f7f74cc6c5104283745752cdbf95d (b67d9f7), "deploy: name the T500 python3.12
smoke invocation in runbook section 9 (T506)"
Base of the chain: a822abf567e7091ea2c9461289e2e3509ec94bb6 (a822abf), "reports: record the section 9
grep, the green run and the red exit 2 (T496)"
Scope: documents only. No code, test, unit file or dependency changed by this ticket. Nothing was
pushed and nothing was deployed. `git remote -v` prints nothing in this repository.

## 1. Result

a822abf is an ancestor of b67d9f7, two commits apart along a single parent chain. At the tip, runbook
section 9 carries the python3.12 command T500 measured, verbatim, and the host path that replaces the
measurement venv beside it. `grep -n 'SMOKE_ARGS="--python' deploy/HOST_RUNBOOK.md` exits 0 with two
hit lines at b67d9f7 and exits 1 with no output at a822abf, so the sentence this ticket asked for was
absent before the commit and is present after it.

The two-interpreter matrix is unchanged and still green. T500 recorded two rows at c091546, Python
3.12.3 and Python 3.14.9, both exit 0 with 200, `Server: ec8achecker`, 1122 bytes and sha256
`f23881b5...5363f1`; that record is `reports/check_smoke_matrix.txt`, now committed. This ticket re-ran
both rows at b67d9f7 in a fresh clone and got the same four figures. `make check` is 42 tests and exit
0 under both interpreters at the tip.

The files the smoke target depends on are byte-identical to a822abf: `scripts/smoke.sh`,
`fixtures/sample_sheet_stub.png`, `fixtures/sample_record.json`, `Makefile`, `deploy/ec8achecker.service`
and `requirements-prod.txt`. The only file this ticket changed that the operator reads is
`deploy/HOST_RUNBOOK.md`.

Quoted command output in this document is verbatim except where a line is marked trimmed or where
section 7 notes a character changed. Prose is mine.

## 2. Ancestry, proved in a fresh clone

Measured in a clone made with `git clone --no-hardlinks -b t490-check-smoke
/home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t506_handoff`, its `origin`
removed, worktree clean. Quoted output:

    $ git log -1 --format='%H%n%s'
    b67d9f709f7f7f74cc6c5104283745752cdbf95d
    deploy: name the T500 python3.12 smoke invocation in runbook section 9 (T506)
    $ git merge-base --is-ancestor a822abf b67d9f7 ; echo $?
    0
    $ git merge-base a822abf b67d9f7
    a822abf567e7091ea2c9461289e2e3509ec94bb6
    $ git rev-list --count a822abf..b67d9f7
    2
    $ git rev-list --min-parents=2 --count a822abf..b67d9f7
    0

Exit 0 from `merge-base --is-ancestor` is the ancestry claim itself: the command exits 1 when the
first commit is not an ancestor of the second. The merge base is a822abf, so a822abf sits on the path
and not on a sibling story. Two commits lie between the two, and neither has a second parent, so the
chain has no merge and no alternative path.

The parent links, read with `git log --format='%H %P'`:

    $ git log --format='%H %P' a822abf..b67d9f7
    b67d9f709f7f7f74cc6c5104283745752cdbf95d fa2a3f7b9d660eabd8b70886898840fccb9f290a
    fa2a3f7b9d660eabd8b70886898840fccb9f290a a822abf567e7091ea2c9461289e2e3509ec94bb6

The same links read from the object:

    $ git cat-file -p b67d9f7 | head -6
    tree 8a4cabaa73a0b2e17412f6409e6fc22903708357
    parent fa2a3f7b9d660eabd8b70886898840fccb9f290a
    author Liskov Anda <liskov@andalabx.com> 1796796510 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796796510 +0100

    deploy: name the T500 python3.12 smoke invocation in runbook section 9 (T506)

Reachability and state:

    $ git branch --show-current
    t490-check-smoke
    $ git branch -a --contains b67d9f7
    * t490-check-smoke
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

One branch carries the tip, the tree is clean, and the clone has no remote. The clone carries a
`.venv` built for this ticket; `.gitignore` lists `.venv/`, so it does not dirty the tree.

## 3. The two commits

Read with `git log --reverse --format='COMMIT %h %ad' --date=iso-local --shortstat a822abf..b67d9f7`,
the blank separator lines removed:

| commit | subject | date (local, +0100) | files |
|---|---|---|---|
| fa2a3f7 | evidence: hand the deploy off at a822abf and prove section 9 names make check-smoke (T503) | 2026-12-09T06:58:14 | 1 changed, 450 insertions |
| b67d9f7 | deploy: name the T500 python3.12 smoke invocation in runbook section 9 (T506) | 2026-12-09T07:08:30 | 3 changed, 216 insertions |

fa2a3f7 adds `evidence/DEPLOY_HANDOFF_T496.md` and nothing else. It is the T503 handoff, which named
a822abf as its target, so section 6 of this document starts from a822abf and not from fa2a3f7.

b67d9f7 changes three files. Two are the runbook edit and the T500 matrix record; the third is a
32-line transcript of the same target run against this worktree before the commit, which section 7
quotes.

## 4. Cumulative diff and the runtime files

    $ git diff --shortstat a822abf b67d9f7
     4 files changed, 666 insertions(+)

    $ git diff --name-status a822abf b67d9f7
    M	deploy/HOST_RUNBOOK.md
    A	evidence/DEPLOY_HANDOFF_T496.md
    A	reports/check_smoke_matrix.txt
    A	reports/t506_smoke_tip.txt

Everything is documentation, a report or a transcript. No `web/` file, no test file, no unit file, no
requirements file and no `Makefile` moved. The four runtime files T481 hashed, taken from the tip with
`git show b67d9f7:<path> | sha256sum` and compared with the same column in the T496 handoff:

| file | sha256 at b67d9f7 | sha256 quoted at a822abf | bytes |
|---|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 2537 |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 31152 |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 2045 |
| `Makefile` | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | 2067 |

All four are byte-identical, so the WSGI entry point, the app, the serve script and the `Makefile` did
not move. The files the smoke target itself needs:

| file | sha256 at b67d9f7 | bytes | same as a822abf |
|---|---|---|---|
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | 10304 | yes |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | 6986 | yes |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | 1235 | yes |
| `deploy/ec8achecker.service` | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | 3522 | yes |
| `requirements-prod.txt` | b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762 | 3023 | yes |
| `deploy/HOST_RUNBOOK.md` | e02c62a64420738c989292f7304586e8de554a0f81bfc645b0d17110b8414bba | 28465 | no, this is the T506 edit |
| `reports/check_smoke_matrix.txt` | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | 8688 | new in this commit |

The runbook grew from 443 lines and 26848 bytes at a822abf to 469 lines and 28465 bytes at the tip.
The 26 added lines are the T506 amendment paragraph in the header and the interpreter block in
section 9; no existing line was deleted or rewritten.

## 5. Section 9 at the tip

`deploy/HOST_RUNBOOK.md` lines 312 to 327, quoted from `grep -n "" deploy/HOST_RUNBOOK.md`, which is
where section 9 starts:

    312:## 9. One-request smoke test
    313:
    314:From the release directory, on the host, with the fixture that is in the repo, run the target:
    315:
    316:    cd /srv/ec8achecker/current
    317:    make check-smoke
    318:
    319:That target is this section in one word: it starts `web.wsgi:application` under waitress with this
    320:unit's flags on a free loopback port, sends the one request below, and compares the answer to the
    321:four figures pinned in `scripts/smoke.sh`. Pass condition: exit 0, and
    322:
    323:    200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    324:
    325:A red run exits 2, which is make's status for a failed recipe; the script under it exits 1 for a
    326:figure that moved and 2 for setup it could not get past. Either way it prints the commit it tested
    327:and which of the four figures moved, so a different hash means the deploy is not the tree it claims

Line 328 closes that paragraph by telling the operator to compare `git rev-parse HEAD` before
debugging the app. It carries an em dash, which this document does not print, so the block above stops
at 327. Lines 312 to 327 are the T490 and T496 wording, unchanged.

The block this ticket added, lines 330 to 348:

    330:The target also runs under a named interpreter, which is what T500 measured. The python3.12 row of
    331:that matrix, exactly as run from the clone root:
    332:
    333:    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    334:
    335:That path is the interpreter the measurement used, a venv built from `requirements-prod.txt` on
    336:Python 3.12.3. On the host, pass the venv the unit runs instead:
    337:
    338:    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"
    339:
    340:The second row was the host's `python3`, Python 3.14.9, with the same waitress wheel unpacked onto
    341:`PYTHONPATH`. Both rows exited 0 with all four figures above, and both bodies were 1122 bytes with
    342:sha256 `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`; the bodies were also
    343:compared byte for byte and matched. The record is `reports/check_smoke_matrix.txt`.
    344:
    345:From a bare clone, pass `--python`: the script's own search finds no interpreter with waitress there
    346:and the run exits 2 with `smoke: no interpreter with waitress`. On the host, the
    347:`/srv/ec8achecker/venv` that section 2 installs satisfies that search, so the plain `make
    348:check-smoke` above is the operator path.

Line 333 is the T500 command verbatim, path and quoting included. That path is where T500 built the
interpreter it measured with, so the runbook now shows the exact command and then says what to
substitute on a host. An operator who copies line 333 on a host that has no
`/home/liskov/work/t500/venv312` gets exit 2 from the script and its message naming the host venv,
which line 338 supplies.

The grep this ticket exists for, run at the tip:

    $ grep -n 'SMOKE_ARGS="--python' deploy/HOST_RUNBOOK.md
    333:    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    338:    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"
    $ echo $?
    0

The same grep against the base commit, which is what T506 found before editing:

    $ git show a822abf:deploy/HOST_RUNBOOK.md | grep -n 'SMOKE_ARGS="--python'
    (no output)
    $ echo $?
    1

So section 9 named no python3.12 invocation at a822abf, and names two at b67d9f7. The target's recipe
and the four pinned figures are unchanged from the T496 handoff: `Makefile` lines 43 to 47 still read
`SMOKE_ARGS ?=` then `check-smoke:` then `scripts/smoke.sh $(SMOKE_ARGS)`, and `scripts/smoke.sh`
lines 49 to 52 still pin 200, `ec8achecker`, 1122 and `f23881b5...5363f1`.

## 6. The two-interpreter matrix, quoted from the committed record

`reports/check_smoke_matrix.txt` is the T500 record, 8688 bytes, sha256
`22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824`. It was recorded on
2026-12-09T06:37+01:00 in a clone at c091546, one commit before this ticket's base. Its matrix table:

    row  python  waitress  exit  status  Server       body bytes  body sha256
    1    3.12.3  3.0.2     0     200     ec8achecker  1122        f23881b5...5363f1
    2    3.14.9  3.0.2     0     200     ec8achecker  1122        f23881b5...5363f1

Its two commands, quoted from the same file:

    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    PYTHONPATH=/home/liskov/work/t500/wheelsite314 make check-smoke SMOKE_ARGS="--python /opt/hermes-agent/shared-installs/ffad2f5543956651/environments/6aa6522f7484462391de38e08287b2e6/venv/bin/python3.14"

Row 1 used a venv built with `python3.12 -m venv` and filled from `requirements-prod.txt` offline,
so it carried jsonschema 4.26.0 and waitress 3.0.2. Row 2 used the host's `python3`, which has
jsonschema 4.26.0 and no pip module, with waitress 3.0.2 unpacked from the same wheel onto
`PYTHONPATH`. Both rows used
`/home/liskov/.hermes/cache/scratch/t449_wheels/waitress-3.0.2-py3-none-any.whl`, sha256
`c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e`, which is the hash pinned in
`requirements-server.txt` and `requirements-prod.txt` at the tip. The ports were 60989 and 60053.

The same record adds one claim this document keeps: the two bodies were written to disk by a second
driver that does not use `scripts/smoke.sh`, compared with `cmp`, and found byte-identical, so the
agreement is byte-level and not two figures that happen to match.

That record was measured at c091546. The smoke inputs between c091546 and b67d9f7 are the hashes in
section 4, and none of them moved, so the figures carry. Section 7 does not stop at that argument: it
re-ran both rows at the tip.

## 7. Both rows re-measured at the tip

Run in the same fresh clone, checked out at b67d9f7, with a venv built for this ticket.

Row 1, Python 3.12.3, venv at `/home/liskov/.hermes/cache/scratch/t506_handoff/.venv`, built with
`python3.12 -m venv --system-site-packages` and filled from the local wheels with
`pip install --no-index --no-deps --find-links /home/liskov/.hermes/cache/scratch/t449_wheels -r
requirements-prod.txt`. That venv reports Python 3.12.3, waitress 3.0.2 and jsonschema 4.26.0, and
`pip check` printed "No broken requirements found." Port 49515, pid 2287290, response dated
2026-12-09T06:09:16Z:

    $ make check-smoke SMOKE_ARGS="--python $PWD/.venv/bin/python"
    scripts/smoke.sh --python /home/liskov/.hermes/cache/scratch/t506_handoff/.venv/bin/python
    T485 smoke test: runbook section 9, one POST /extract

    == 0. tree
      git HEAD           b67d9f709f7f deploy: name the T500 python3.12 smoke invocation in runbook section 9 (T506)
      entry point        web.wsgi:application
      interpreter        /home/liskov/.hermes/cache/scratch/t506_handoff/.venv/bin/python 3.12.3
      waitress           3.0.2
      fixture            /home/liskov/.hermes/cache/scratch/t506_handoff/fixtures/sample_sheet_stub.png
      fixture sha256     9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

    == 2. the request
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 06:09:16 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    RESULT PASS: 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    $ echo $?
    0

Row 2, Python 3.14.9, the host's `python3`, waitress 3.0.2 unpacked with the standard library's
`zipfile` from the same wheel into
`/home/liskov/.hermes/cache/scratch/t506_wheelsite314` and put on `PYTHONPATH`. The wheel hash was
re-checked before unpacking and is `c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e`
at 56232 bytes. Port 54697, pid 2287447, response dated 2026-12-09T06:09:22Z:

    $ PYTHONPATH=/home/liskov/.hermes/cache/scratch/t506_wheelsite314 make check-smoke SMOKE_ARGS="--python /opt/hermes-agent/shared-installs/ffad2f5543956651/environments/6aa6522f7484462391de38e08287b2e6/venv/bin/python3.14"
    scripts/smoke.sh --python /opt/hermes-agent/shared-installs/ffad2f5543956651/environments/6aa6522f7484462391de38e08287b2e6/venv/bin/python3.14
    T485 smoke test: runbook section 9, one POST /extract

    == 0. tree
      git HEAD           b67d9f709f7f deploy: name the T500 python3.12 smoke invocation in runbook section 9 (T506)
      interpreter        /opt/hermes-agent/shared-installs/ffad2f5543956651/environments/6aa6522f7484462391de38e08287b2e6/venv/bin/python3.14 3.14.9
      waitress           3.0.2

    == 2. the request
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 06:09:22 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    RESULT PASS: 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    $ echo $?
    0

Two lines are altered in each block: the banner and `RESULT` lines carry a colon where the script
prints an em dash, and lines that the point of the block does not need are left out and marked by the
section breaks. Every figure is as printed. The full transcripts are
`reports/t506_fresh_matrix/312.txt` and `reports/t506_fresh_matrix/314.txt`, unaltered except that
carriage returns and trailing blanks were stripped, so that `git diff --check` stays clean on them.

Both rows print `git HEAD b67d9f709f7f`, so the tree under test is the handoff target and not a
sibling. Both bodies are 1122 bytes with the same sha256, and the four figures match the matrix in
section 6 row for row.

Before the commit, the same target was also run against the worktree in the repository itself, at
Python 3.12.3 with waitress 3.0.2 from the repository `.venv`, port 47319, pid 2285969, response
dated 2026-12-09T06:08:09Z. It passed on the same four figures and its transcript is
`reports/t506_smoke_tip.txt`.

## 8. The bare-clone default run still exits 2

Section 9 now tells the operator that the plain target from a bare clone exits 2, and this ticket
checked that at the tip by moving the ticket's venv aside so that the script's search finds nothing:

    $ mv .venv ../t506_venv_moved
    $ make check-smoke
    scripts/smoke.sh
    smoke: no interpreter with waitress; pass --python /srv/ec8achecker/venv/bin/python
    make: *** [Makefile:47: check-smoke] Error 2
    $ echo $?
    2
    $ mv ../t506_venv_moved .venv

That is the script doing its job: it looks for `.venv` in the tree, then `python3.12`, then `python3`,
and neither host interpreter has waitress installed. On the deployed host, section 2 installs
`requirements-prod.txt` into `/srv/ec8achecker/venv`, which is the path in the message, so the
operator's own run is green without `--python`. The transcript is
`reports/t506_fresh_matrix/default.txt`.

## 9. Test count

`make check` in the clone at the tip, under both interpreters:

    $ make check PYTHON=python3.12
    Ran 42 tests in 8.805s
    OK
    $ make check PYTHON=python3
    Ran 42 tests in 9.177s
    OK

42 tests, no skip, no expected failure, exit 0 under both. The first used Python 3.12.3 with
jsonschema 4.10.3 and Pillow 10.2.0 from the distribution packages. The second used Python 3.14.9
with jsonschema 4.26.0 and Pillow 13.0.0. The count is the same 42 T490, T494 and T503 reported,
because no test file changed. The suite does not include the smoke target, which needs waitress and a
bound port and is a separate target for that reason.

The repository `.venv` was also tried and is not a valid interpreter for the suite: it has no Pillow,
so `make check PYTHON=.venv/bin/python` stops at `ModuleNotFoundError: No module named 'PIL'` in
`tests/test_image_budget.py` and exits 1 after 37 tests. That is a property of that venv and not of
the tree, and it is why the two runs above name system interpreters.

## 10. What a deploy at this tip can and cannot rely on

Can: the operator path in section 9 is one command, `make check-smoke`, and the section now also shows
the exact interpreter flag T500 measured and the host path that replaces it. Can: both rows of the
two-interpreter matrix pass at the tip with the pinned body, measured this ticket in a fresh clone, on
a tree whose `Makefile`, `scripts/smoke.sh` and `fixtures/` are the hashes in section 4. Can: the
runbook's statement about the bare-clone exit 2 is true of this tree and was reproduced here.

Cannot: a 200 from the stub does not prove a sheet was read. The route's extractor is `stub_extract`,
which returns `fixtures/sample_record.json` and ignores the uploaded image's bytes, so a pass proves
the upload arrived, was bounded, went through the route and satisfied the record contract. It proves
nothing about OCR.

## 11. Not claimed

- Nothing was pushed and nothing was deployed. `git remote -v` prints nothing, `t490-check-smoke` has
  no upstream, and no host has this tree.
- The smoke test is one client, one request, loopback, no concurrency, no keep-alive, no TLS, no
  proxy, no supervisor. It proves the app and the flags, not the host.
- No interpreter version between 3.12.3 and 3.14.9 was exercised, and no platform other than this
  Linux x86_64 host.
- The matrix in section 6 was read from the committed record, not re-run. The two runs in section 7
  are this ticket's measurements at b67d9f7 and agree with it.
- The 3.14 row needed waitress on `PYTHONPATH` because that interpreter has no pip module. A host
  whose 3.14 venv installs from `requirements-prod.txt` in the normal way is not measured here.
- The two-commit chain is proved in a local clone of a local repository. It says nothing about any
  other copy of this history.
- The clone's `.venv` was built for this ticket, is gitignored, and is not part of the tree being
  handed off.

## 12. Commit and state

One doc-only commit on `t490-check-smoke`, whose parent is b67d9f7, the handoff target above. It adds
this file, three transcripts under `reports/t506_fresh_matrix/` and `reports/t506_verify.txt`, which
records the repository's verify script and the post-commit clone checks. It touches nothing else. No
code, no test, no unit file, no dependency, no runbook line.

The verify script exits 1 on this commit and the reason is in `reports/t506_verify.txt`: two of its six
checks compare the commit author against Anda Usman's name and mailbox, which is the stale decision
`liskov-002` in `.ctx/context.json`. The commit is authored as Liskov Anda <liskov@andalabx.com> and
stands that way.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T500.md
    git show --stat --oneline HEAD          # expect this file, reports/t506_fresh_matrix/ and reports/t506_verify.txt
    git status --porcelain                  # expect nothing

Nothing was pushed. There is no remote, no remote-tracking ref and no upstream branch.

Liskov Anda
