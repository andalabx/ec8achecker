# Deploy handoff: the branch at c0f360b, the three-row smoke matrix and the T521 tip (T525)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T525 (engineering). Advances the deploy handoff from 486119a, the target of
`evidence/DEPLOY_HANDOFF_486119a.md`, to c0f360b, the tip that carries the T521 matrix work.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t521-smoke-matrix`, the only branch that carries the tip
Handoff target: c0f360b5b24792ef0dc73866a8a3a4f809b1ba3d (c0f360b), "reports: re-run the three-row
smoke matrix at the T521 commit (T521)"
Base proved in section 2: 3fad1d9f163074a281e53a9eefb1399a468dfbd8 (3fad1d9), "reports: record the
cp314 rpds-py hash and the 3.14/3.12 smoke (T517)"
Scope: documents and reports only. No code, test, unit file or fixture changed between 3fad1d9 and
this tip; the `Makefile` gained one target and the runbook gained the text that names it. Nothing was
pushed and nothing was deployed. `git remote -v` prints nothing in this repository.

## 1. Result

At c0f360b the section 9 smoke test is a matrix of three interpreter rows and the matrix is green:
`scripts/check_smoke_matrix.sh` exits 0 with all three rows on the four pinned figures, status 200,
`Server: ec8achecker`, 1122 bytes, sha256
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`. The rows are the repository
`.venv` on 3.12.3, a 3.12.3 venv and a 3.14.9 venv, all under waitress 3.0.2. Section 5 is that run,
made in a fresh clone at this tip.

`make check` passes at the tip under both system interpreters, 42 tests each, exit 0.

The plain `make check-smoke-matrix` exits 2 on this host, by design and not from a red row:
`/usr/bin/python3.12` has no waitress, so the matrix cannot be formed. Section 9 of the runbook says
that and gives the `label=interpreter` form that names the two installed venvs. Section 5 measured
both the named run and the plain exit 2 at the tip.

## 2. Target and ancestry, proved in a fresh clone

Measured in a clone made with `git clone --no-hardlinks -b t521-smoke-matrix
/home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t525/clone`, its `origin`
removed. Quoted output:

    $ git log -1 --format='%H%n%s'
    c0f360b5b24792ef0dc73866a8a3a4f809b1ba3d
    reports: re-run the three-row smoke matrix at the T521 commit (T521)
    $ git merge-base --is-ancestor 3fad1d9 HEAD ; echo $?
    0
    $ git merge-base 3fad1d9 HEAD
    3fad1d9f163074a281e53a9eefb1399a468dfbd8
    $ git rev-list --count 3fad1d9..HEAD
    2
    $ git rev-list --min-parents=2 --count 3fad1d9..HEAD
    0
    $ git branch --show-current
    t521-smoke-matrix
    $ git branch -a --contains HEAD
    * t521-smoke-matrix
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

Exit 0 from `git merge-base --is-ancestor 3fad1d9 HEAD` is the ancestry claim this ticket asked for.
The command exits 1 when the first commit is not an ancestor of the second, so the doc commit this
file rides on descends from 3fad1d9 by the object graph and not by a claim in prose. The merge base is
3fad1d9 itself, two commits lie between the two, and neither has a second parent, so the chain has no
merge and no alternative path.

The same proof for the previous handoff target, so the two documents chain:

    $ git merge-base --is-ancestor 486119a HEAD ; echo $?
    0
    $ git rev-list --count 486119a..HEAD
    5

The five commits, newest first:

    c0f360b reports: re-run the three-row smoke matrix at the T521 commit (T521)
    721a0ea smoke: run the section 9 matrix under three interpreters, 3.14 third (T521)
    3fad1d9 reports: record the cp314 rpds-py hash and the 3.14/3.12 smoke (T517)
    88a1932 deps: pin the cp314 rpds-py wheel hash so 3.14 installs (T517)
    569b95f evidence: hand the deploy off at 486119a with the T509 fresh-clone smoke named (T514)

The parent links, from `git log --format='%H %P' 3fad1d9..HEAD`:

    c0f360b5b24792ef0dc73866a8a3a4f809b1ba3d 721a0eae816706efad8fa73f9df5c0acc6bc3cee
    721a0eae816706efad8fa73f9df5c0acc6bc3cee 3fad1d9f163074a281e53a9eefb1399a468dfbd8

The same links read from the objects:

    $ git cat-file -p c0f360b | head -6
    tree 009457d2e95b0a2d3a652c62a86eb7951dcbad2d
    parent 721a0eae816706efad8fa73f9df5c0acc6bc3cee
    author Liskov Anda <liskov@andalabx.com> 1796802473 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796802473 +0100

    reports: re-run the three-row smoke matrix at the T521 commit (T521)

    $ git cat-file -p 721a0ea | head -6
    tree f753621eee47a449d1f672b008037d0bcb508e22
    parent 3fad1d9f163074a281e53a9eefb1399a468dfbd8
    author Liskov Anda <liskov@andalabx.com> 1796802432 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796802432 +0100

    smoke: run the section 9 matrix under three interpreters, 3.14 third (T521)

No commit in either range is a merge, so `3fad1d9..c0f360b` is a straight line of two.

## 3. Cumulative diff and the runtime files

    $ git diff --shortstat 3fad1d9 HEAD
     8 files changed, 672 insertions(+)

    $ git diff --name-status 3fad1d9 HEAD
    M       Makefile
    A       REVIEW_T521.md
    M       deploy/HOST_RUNBOOK.md
    A       reports/t521_smoke_matrix/check.txt
    A       reports/t521_smoke_matrix/red_paths.txt
    A       reports/t521_smoke_matrix/run.txt
    A       reports/t521_smoke_matrix/run_post_commit.txt
    A       scripts/check_smoke_matrix.sh

No deletion in the range, so the diff is additive apart from lines inside the `Makefile` and the
runbook. From the previous handoff target:

    $ git diff --shortstat 486119a HEAD
     12 files changed, 1298 insertions(+), 5 deletions(-)

The extra five files and the five deleted lines belong to T517, which moved
`requirements-prod.txt` and added `reports/cp314_hash_smoke.txt` and `REVIEW_T517.md`.

The runtime files, read from the tip with `git show HEAD:<path> | sha256sum` and compared with the
same column in `evidence/DEPLOY_HANDOFF_486119a.md`:

| file | sha256 at c0f360b | bytes | sha256 quoted at 486119a | state |
|---|---|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 2537 | same | unchanged |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 31152 | same | unchanged |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 2045 | same | unchanged |
| `Makefile` | 806118ce5f637bb06209aa3b2e84efb3a45ddd9eefc978515ba5cd4c90c98c56 | 2665 | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | moved by T521 |
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | 10304 | same | unchanged |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | 6986 | same | unchanged |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | 1235 | same | unchanged |
| `requirements-prod.txt` | 7948698887dc319df1ff253b93ef20d38a35ba97e5ced188b1750aba1ef631ca | 3247 | b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762 | moved by T517, unchanged since 3fad1d9 |
| `deploy/ec8achecker.service` | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | 3522 | same | unchanged |
| `deploy/HOST_RUNBOOK.md` | 4f6424913a8407c82d6a51cb314ac90fca77d5c85f6524378340f10ffa891313 | 31995 | e02c62a64420738c989292f7304586e8de554a0f81bfc645b0d17110b8414bba | moved by T521 |
| `reports/check_smoke_matrix.txt` | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | 8688 | same | unchanged |
| `scripts/check_smoke_matrix.sh` | 2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92 | 7474 | absent | new in T521 |

Three files moved across the whole chain and only two of them across this ticket's range. The
distinction matters, because the two that moved here are the two a reader will compare.

`requirements-prod.txt` did not move between 3fad1d9 and c0f360b. It moved in T517, from 3023 bytes
to 3247, and the move is the second `rpds-py` hash line for cp314 that T517 added. The pinned body,
the fixture, the smoke script, the WSGI entry point, the app and the serve script are byte-identical
at 486119a, at 3fad1d9 and at this tip.

`Makefile` moved by ten appended lines, 2067 bytes to 2665, and `git show 3fad1d9:Makefile | wc -l`
gives 47 lines against 57 at the tip. The `check` and `check-smoke` recipes are untouched, which the
diff shows as additions only, with no deleted line in the file. The appended block, `Makefile` lines
49 to 57, after the blank separator at line 48:

    # `make check-smoke-matrix` runs the section 9 smoke test under three interpreters: the
    # repository `.venv`, python3.12 and python3.14. One row proves the target by hand; three
    # rows prove the pinned body does not depend on the interpreter, which is what the pixel
    # budget's history and the cp314 rpds-py hash in requirements-prod.txt both make worth
    # checking. The script prints each row and exits non-zero if any is red; see
    # scripts/check_smoke_matrix.sh, which takes `label=interpreter` rows and PY314_PYTHON.
    .PHONY: check-smoke-matrix
    check-smoke-matrix:

Line 57 is that target's recipe: a tab, then `scripts/check_smoke_matrix.sh`. The recipe is one line
and it calls the script with no arguments, so the default rows are the
`.venv`, `python3.12` and `python3.14` that the comment names. Section 5 shows that default exiting 2
on this host and the same script exiting 0 when the rows are named.

## 4. Section 9 at the tip: the target, the script and the three rows

The smoke matrix script is `scripts/check_smoke_matrix.sh`, 173 lines, 7474 bytes, sha256
`2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92`. It runs `make check-smoke
SMOKE_ARGS="--python <row>"` once per row from the repository root, keeps each row's transcript,
prints each row's interpreter path, version and waitress version, and prints one table. A row is
green on the four figures or the matrix is red.

The three rows, in the order the script runs them:

| row | label | interpreter the run used | version | waitress | why that row |
|---|---|---|---|---|---|
| 1 | `venv` | `/home/liskov/.hermes/cache/scratch/t525/clone/.venv/bin/python` | 3.12.3 | 3.0.2 | the repository `.venv`, the first interpreter `scripts/smoke.sh` picks with no `--python` |
| 2 | `py3.12` | `/home/liskov/work/venvs/t517py312/bin/python` | 3.12.3 | 3.0.2 | the interpreter `requirements-prod.txt` was installed for, and the row T500 measured |
| 3 | `py3.14` | `/home/liskov/work/venvs/t517py314/bin/python` | 3.14.9 | 3.0.2 | the interpreter the cp314 `rpds-py` hash exists for; a row that no longer starts the unit is red, not a footnote |

The row 3 venv holds one rpds artefact,
`rpds/rpds.cpython-314-x86_64-linux-gnu.so`, sha256
`6ccfc934fe55ba4e5fe23334a0ee537d2197b60931198746ba83ae07b94d735e`, which is the cp314 build the
second hash line in `requirements-prod.txt` selects. The 3.12 venv holds
`rpds/rpds.cpython-312-x86_64-linux-gnu.so` instead, so rows 2 and 3 exercise different rpds wheels
on the same pinned body.

Each row is preflighted before any server starts: the interpreter must exist and run, and it must
import both waitress and jsonschema, because `web.wsgi` imports jsonschema and a row without it dies
before waitress binds. Rows are compared on `(realpath, sys.prefix)`, so two venvs on one CPython are
two rows and one venv under two labels is an exit 2.

Exit codes: 0 every row green, 1 at least one row red on a figure, 2 the matrix could not be formed.

Section 9 of `deploy/HOST_RUNBOOK.md` names all of this. The amendment line is runbook lines 29 to
32, and the matrix block is lines 350 to 397. Quoted from line 350:

    350:The matrix is a target now, `make check-smoke-matrix`, and its third row is python3.14. T521 added
    351:that row so the 3.14 side of the cp314 rpds-py hash in `requirements-prod.txt` is checked by a
    352:command instead of remembered. From the repository root at `3fad1d9`, exactly as run:

and from lines 370 to 374:

    370:Each row is `make check-smoke SMOKE_ARGS="--python <that interpreter>"`, so all three go through the
    371:same four pinned figures. The row's `make exit` is make's status for the recipe; the `RESULT` line
    372:under it is `scripts/smoke.sh`'s own. The 3.14 row is the venv T517 built from
    373:`requirements-prod.txt` with the cp314 hash, and its `rpds/rpds.cpython-314-x86_64-linux-gnu.so` is
    374:the wheel that hash selects, so a green row 3 is the pin serving the pinned body.

The operator path above it is unchanged: runbook lines 319 to 322 give `cd /srv/ec8achecker/current`
then `make check-smoke`, and lines 326 to 328 give the four figures the target compares. The matrix
target is the check that the single-interpreter target keeps passing on all three installs.

## 5. Fresh measurement at the tip

Run in the clone from section 2, at c0f360b, with a venv built for this ticket from the local wheel
directory, so the run needed no network:

    $ python3.12 -m venv .venv
    $ .venv/bin/python -m pip install --no-index --no-deps --require-hashes \
        --find-links /home/liskov/.hermes/cache/scratch/t449_wheels -r requirements-prod.txt
    Successfully installed attrs-26.1.0 jsonschema-4.26.0 jsonschema-specifications-2025.9.1
    referencing-0.37.0 rpds-py-2026.9.1 typing-extensions-4.16.0 waitress-3.0.2
    $ echo $?
    0
    $ .venv/bin/python -m pip check
    No broken requirements found.
    $ .venv/bin/python -c 'import sys, importlib.metadata as m; print(sys.executable, sys.version.split()[0], "waitress", m.version("waitress"), "jsonschema", m.version("jsonschema"))'
    /home/liskov/.hermes/cache/scratch/t525/clone/.venv/bin/python 3.12.3 waitress 3.0.2 jsonschema 4.26.0

The hash gate accepts the two-hash `requirements-prod.txt` on 3.12 and selects the cp312 wheel, which
is the behaviour T517's comment in that file predicts. `git status --porcelain` prints nothing after
the install, since `.gitignore` carries `.venv/`.

The matrix at the tip, from the clone root:

    $ scripts/check_smoke_matrix.sh venv=.venv/bin/python \
        py3.12=/home/liskov/work/venvs/t517py312/bin/python \
        py3.14=/home/liskov/work/venvs/t517py314/bin/python
    $ echo $?
    0

The script's own table and the four figures under each row:

| row | label | make exit | interpreter | status | Server | body bytes | body sha256 |
|---|---|---|---|---|---|---|---|
| 1 | `venv` | 0 | 3.12.3 | 200 | ec8achecker | 1122 | f23881b5...5363f1 |
| 2 | `py3.12` | 0 | 3.12.3 | 200 | ec8achecker | 1122 | f23881b5...5363f1 |
| 3 | `py3.14` | 0 | 3.14.9 | 200 | ec8achecker | 1122 | f23881b5...5363f1 |

Its closing line, as printed:

    RESULT: green on 3 interpreters.

The full transcript is `/home/liskov/.hermes/cache/scratch/t525/matrix_tip.log`, 7371 bytes, sha256
`e4a7733c81642b72675c44abc24bdea8097db094eaafdee22a819d9c87317b2e`. Its header names the tree it
ran against:

    repository  : /home/liskov/.hermes/cache/scratch/t525/clone
    HEAD        : c0f360b5b247
    rows        : venv py3.12 py3.14

The plain target at the tip, with no rows named and no environment overrides:

    $ make check-smoke-matrix
    scripts/check_smoke_matrix.sh
    matrix: row py312: '/usr/bin/python3.12' cannot import waitress; the unit will not start. Install requirements-prod.txt into it, or pass label=interpreter for an install that has it.
    make: *** [Makefile:57: check-smoke-matrix] Error 2
    $ echo $?
    2

That is runbook lines 383 to 384 in behaviour, and it is setup rather than a red row. The fix is the
named form above, or `VENV_PYTHON`, `PY312_PYTHON` and `PY314_PYTHON` in the environment, or fewer
rows.

`make check` at the tip, from the same clone:

    $ make check PYTHON=python3.12
    Ran 42 tests in 9.317s

    OK
    $ echo $?
    0
    $ make check PYTHON=python3
    Ran 42 tests in 8.311s

    OK
    $ echo $?
    0

The first used Python 3.12.3 with jsonschema 4.10.3 from the distribution packages. The second used
Python 3.14.9 with jsonschema 4.26.0, and printed one `ResourceWarning` from `tempfile.py` during the
422 cases; the suite still finished 42 tests OK. 42 is the count the previous two handoffs report, so
no test file moved in this range. The suite does not include the smoke matrix, which needs waitress
and a bound port, so `make check` green and the matrix green are two different runs.

`git diff --check` exits 0 at the tip.

## 6. The committed record this rests on

T521's own transcripts are committed and this document quotes their figures rather than re-running
them at the commits they name:

| file | bytes | sha256 | measured at |
|---|---|---|---|
| `reports/t521_smoke_matrix/run.txt` | 7612 | c01a5b941b862e129cc448889c20fef6c67b82dae2a6cbb4eb918b27424414f9 | 3fad1d9, three rows, exit 0 |
| `reports/t521_smoke_matrix/run_post_commit.txt` | 7634 | a8e5c81ca3c668510fe9a8ee60edddd6bfa9866ac49ef0464d29fa5a55cf4c8e | 721a0ea, the same three rows, exit 0 |
| `reports/t521_smoke_matrix/red_paths.txt` | 3877 | a07c2f5dd9161b8518d05889740dc2e0553ba095140f6a0c9f48103ac2d8f3a3 | three red paths, exit 2, 2, 1 |
| `reports/t521_smoke_matrix/check.txt` | 322 | 9966fd0fec63aa51192117463c0bd8daa03b513b4fde0a50484dbf6c00d24b0b | `make check`, 42 tests, exit 0 |

The three red paths are a row without waitress (exit 2, message names the row), one install under two
labels (exit 2, message names both labels) and a mutated record fixture on a single row (exit 1,
`RESULT FAIL`, one of four checks moved). They are quoted from that file and were not re-run for this
handoff; the section 5 exit 2 on the plain target is a separate, fresh measurement of the first kind.

Section 5 is the fresh run, and it is at the tip rather than at 3fad1d9, so the four figures are now
measured at the exact commit this document hands off. Between 3fad1d9 and c0f360b no runtime file
moved, which section 3 shows by hash, and the fresh run shows the same by behaviour.

## 7. What a deploy at this tip can rely on

Can: the section 9 check is two commands, `make check-smoke` for one interpreter and `make
check-smoke-matrix` for the three-row matrix, and the runbook names the script, the rows, the exit
codes and the setup failure that a row without waitress produces. Can: at this tip the matrix is green
on 3.12.3, 3.12.3 and 3.14.9 with the same four figures on every row, measured in a fresh clone with
`requirements-prod.txt` installed on 3.12. Can: the pinned body, the fixture, the smoke script, the
WSGI entry point, the app and the serve script at this tip are the hashes in section 3, so a pass at
486119a and a pass here are the same test of the same inputs. Can: `requirements-prod.txt` at this
tip carries a hash for both the cp312 and the cp314 `rpds-py` wheel, and both interpreters install and
serve from it. Can: `make check` at this tip is 42 tests, exit 0, under 3.12.3 and 3.14.9.

## 8. Not claimed

- Nothing was pushed and nothing was deployed. `git remote -v` prints nothing, `t521-smoke-matrix` has
  no upstream, and no host has this tree.
- The matrix is one client, one request per row, loopback, no concurrency, no keep-alive, no TLS, no
  proxy, no supervisor. Three green rows prove the app under waitress on three interpreters, not the
  host.
- A 200 from the stub does not prove a sheet was read. The route's extractor is `stub_extract`, which
  returns `fixtures/sample_record.json` and ignores the uploaded bytes, so a pass proves the upload
  arrived, was bounded, went through the route and satisfied the record contract.
- The plain `make check-smoke-matrix` exits 2 on this host. An operator on a host where
  `/usr/bin/python3.12` and `python3.14` carry `requirements-prod.txt` gets the three default rows;
  anyone else has to name rows or set the three environment variables.
- Row 3 used the venv T517 left at `/home/liskov/work/venvs/t517py314`, not a `/srv` install. Its
  rpds module is the cp314 build, and that is the whole of the claim about the pin.
- The three red paths are quoted from `reports/t521_smoke_matrix/red_paths.txt`, not re-run here.
- No interpreter between 3.12.3 and 3.14.9 was exercised, and no platform other than this Linux
  x86_64 host.
- The clone's `.venv` and the scratch logs are this ticket's measurement environment. They are not
  part of the tree being handed off.

## 9. Commit and state

One doc-only commit on `t521-smoke-matrix`, whose parent is c0f360b, the handoff target above. It
adds this file and touches nothing else. No code, no test, no unit file, no dependency, no runbook
line, no report.

`scripts/verify_change.py` exits 1 on this commit for the same two identity checks T506 and T514
recorded: lines 47 and 48 compare the commit author with "Anda Usman" and the email with
`anda@andausman.com` or `anda@andalabx.com`, and this commit is authored as Liskov Anda
<liskov@andalabx.com>. The other checks pass. The commit stands as authored, and nothing in this
change was made with Anda's accounts.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_TIP.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect nothing

Nothing was pushed. There is no remote, no remote-tracking ref and no upstream branch.

Liskov Anda
