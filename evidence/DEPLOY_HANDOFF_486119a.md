# Deploy handoff: the branch at 486119a, the T509 fresh-clone smoke and the two-interpreter matrix (T514)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T514 (engineering). Advances the deploy handoff from b67d9f7, the target of
`evidence/DEPLOY_HANDOFF_T500.md`, to 486119a, the tip that carries the T509 fresh-clone smoke record.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t490-check-smoke`, the only branch that carries the tip
Handoff target: 486119a9944074d38ab4ddffc33fef3c338f0242 (486119a), "reports: record the fresh-clone
smoke of 3ae1940 (T509)"
Base of the chain: b67d9f709f7f7f74cc6c5104283745752cdbf95d (b67d9f7), "deploy: name the T500
python3.12 smoke invocation in runbook section 9 (T506)"
Scope: documents only. No code, test, unit file or dependency changed by this ticket. Nothing was
pushed and nothing was deployed. `git remote -v` prints nothing in this repository.

## 1. Result

At 486119a, `make check-smoke` passes from a fresh clone with only `requirements-prod.txt` installed
on Python 3.12.3: exit 0, status 200, `Server: ec8achecker`, 1122 bytes, sha256
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`. That run was recorded by T509
and is committed as `reports/fresh_clone_smoke.txt`; this ticket re-ran it at 486119a and got the same
four figures.

The transcript names its commit under test as 3ae1940, not 486119a. 3ae1940 is a superseded copy of
the T506 commit d5ccdd5: same parent, same message, and a tree that differs from d5ccdd5 in two
documentation files only. It is on no branch. Section 3 measures that difference and section 7 re-runs
the smoke at 486119a, so nothing in this document depends on treating the two commits as equal.

The two-interpreter matrix is `reports/check_smoke_matrix.txt`, 8688 bytes, sha256
`22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824`. It records a 3.12 pass and a 3.14
pass on the same four figures, and section 6 says exactly what each row used. The 3.14 row ran on a
host interpreter with waitress placed on `PYTHONPATH`; it was not provisioned from
`requirements-prod.txt`, and T509 measured that the file refuses to install on 3.14 because the
`rpds-py` entry pins the cp312 wheel hash only. "Both interpreters green" is therefore a claim about
the application under waitress, not about the pinned production set on both interpreters. This handoff
does not upgrade it to the stronger claim.

## 2. Target and ancestry, proved in a fresh clone

Measured in a clone made with `git clone --no-hardlinks -b t490-check-smoke
/home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t514/clone`, its `origin` removed,
worktree clean. Quoted output:

    $ git log -1 --format='%H%n%s'
    486119a9944074d38ab4ddffc33fef3c338f0242
    reports: record the fresh-clone smoke of 3ae1940 (T509)
    $ git merge-base --is-ancestor b67d9f7 HEAD ; echo $?
    0
    $ git merge-base b67d9f7 HEAD
    b67d9f709f7f7f74cc6c5104283745752cdbf95d
    $ git rev-list --count b67d9f7..HEAD
    2
    $ git rev-list --min-parents=2 --count b67d9f7..HEAD
    0
    $ git branch --show-current
    t490-check-smoke
    $ git branch -a --contains HEAD
    * t490-check-smoke
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

Exit 0 from `merge-base --is-ancestor` is the ancestry claim: the command exits 1 when the first
commit is not an ancestor of the second. The merge base is b67d9f7 itself, two commits lie between the
two, and neither has a second parent, so the chain has no merge and no alternative path. One branch
carries the tip, the clone is clean, and the clone has no remote.

The parent links, from `git log --format='%H %P' b67d9f7..HEAD`:

    486119a9944074d38ab4ddffc33fef3c338f0242 d5ccdd5a3341927a19bbb94457949732dc7127e9
    d5ccdd5a3341927a19bbb94457949732dc7127e9 b67d9f709f7f7f74cc6c5104283745752cdbf95d

The same links read from the object:

    $ git cat-file -p 486119a | head -6
    tree 893c975adac3c87dab11942fbc61003508828adf
    parent d5ccdd5a3341927a19bbb94457949732dc7127e9
    author Liskov Anda <liskov@andalabx.com> 1796798236 +0100
    committer Liskov Anda <liskov@andalabx.com> 1796798236 +0100

    reports: record the fresh-clone smoke of 3ae1940 (T509)

The clone carries a `.venv` built for this ticket. `.gitignore` lists `.venv/`, so it does not dirty
the tree.

## 3. The transcript, and the commit it names

The T509 record is `reports/fresh_clone_smoke.txt`, 237 lines, 14239 bytes, sha256
`80a72835f3094f918f90ce355bb9d118ee2ad1326494572c0abcc170fa21a393`. It states its commit under test
as `3ae194027021f6df247aad935b4ec06fbf99b172` and records two clone roots under
`/home/liskov/.hermes/cache/scratch/t509/`, the six logs, the pinned install, the smoke under 3.12,
the refused install under 3.14 and the unpinned 3.14 diagnostic.

That sha is not the branch tip, and it is not on any branch:

    $ git cat-file -t 3ae1940
    commit
    $ git branch -a --contains 3ae1940
    (no output)
    $ git merge-base --is-ancestor 3ae1940 486119a ; echo $?
    1

It is a copy of the T506 evidence commit made before that commit was amended: same parent b67d9f7 and
same message as d5ccdd5, different committer timestamp. The two trees differ in two files:

    $ git diff --name-status 3ae1940 d5ccdd5
    M	evidence/DEPLOY_HANDOFF_T500.md
    A	reports/t506_verify.txt

The amended commit added the T506 verification record and revised the handoff sentence that described
it. Every file the smoke reads or executes is byte-identical in both trees:

| file | sha256 at 3ae1940 | sha256 at 486119a |
|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | same |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | same |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | same |
| `Makefile` | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | same |
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | same |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | same |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | same |
| `requirements-prod.txt` | b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762 | same |
| `deploy/HOST_RUNBOOK.md` | e02c62a64420738c989292f7304586e8de554a0f81bfc645b0d17110b8414bba | same |

The amended files are a handoff document and a verification record. Neither is read by `make
check-smoke`, and the transcript's figures carry to 486119a for that reason. Section 7 does not rest on
the argument alone: it ran the target at 486119a.

A reader who wants to open the commit the transcript names can, because the object still exists in this
repository. A reader who wants the shipped history cannot check it out from a branch, because no branch
contains it.

## 4. Cumulative diff and the runtime files

    $ git diff --shortstat b67d9f7 486119a
     6 files changed, 808 insertions(+)

    $ git diff --name-status b67d9f7 486119a
    A	evidence/DEPLOY_HANDOFF_T500.md
    A	reports/fresh_clone_smoke.txt
    A	reports/t506_fresh_matrix/312.txt
    A	reports/t506_fresh_matrix/314.txt
    A	reports/t506_fresh_matrix/default.txt
    A	reports/t506_verify.txt

Everything is a document, a report or a transcript. No `web/` file, no test file, no unit file, no
requirements file and no `Makefile` moved. The four runtime files, read from the tip with `git show
486119a:<path> | sha256sum` and compared with the same column in the T500 handoff:

| file | sha256 at 486119a | sha256 quoted at b67d9f7 | bytes |
|---|---|---|---|
| `web/wsgi.py` | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | 2537 |
| `web/service.py` | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | 31152 |
| `scripts/serve_prod.sh` | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | 2045 |
| `Makefile` | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | df56ff05efb203776ea5aa99fb6397ccb291ed31cfe6ea58a209e06c24cff8b9 | 2067 |

All four are byte-identical, so the WSGI entry point, the app, the serve script and the `Makefile` did
not move between the T500 target and this one. The files the smoke target itself needs:

| file | sha256 at 486119a | bytes | same as b67d9f7 |
|---|---|---|---|
| `scripts/smoke.sh` | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | 10304 | yes |
| `fixtures/sample_sheet_stub.png` | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | 6986 | yes |
| `fixtures/sample_record.json` | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | 1235 | yes |
| `deploy/ec8achecker.service` | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | 3522 | yes |
| `requirements-prod.txt` | b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762 | 3023 | yes |
| `deploy/HOST_RUNBOOK.md` | e02c62a64420738c989292f7304586e8de554a0f81bfc645b0d17110b8414bba | 28465 | yes |
| `reports/check_smoke_matrix.txt` | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | 8688 | yes |
| `reports/fresh_clone_smoke.txt` | 80a72835f3094f918f90ce355bb9d118ee2ad1326494572c0abcc170fa21a393 | 14239 | new in d5ccdd5 |

The two commits between the base and the tip added documentation only. The runbook is unchanged since
the T506 target, 469 lines and 28465 bytes, and section 9 is the same text.

## 5. Section 9 at the tip

The interpreter block T506 added, `deploy/HOST_RUNBOOK.md` lines 330 to 338, quoted with
`grep -n "" deploy/HOST_RUNBOOK.md`:

    330:The target also runs under a named interpreter, which is what T500 measured. The python3.12 row of
    331:that matrix, exactly as run from the clone root:
    332:
    333:    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    334:
    335:That path is the interpreter the measurement used, a venv built from `requirements-prod.txt` on
    336:Python 3.12.3. On the host, pass the venv the unit runs instead:
    337:
    338:    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"

Lines 340 to 343 record that the second row used the host's `python3` with waitress on `PYTHONPATH`,
that both rows exited 0 with the four figures, and that the bodies were compared byte for byte. Section
6 keeps that claim and states its limit; this ticket did not change the wording.

That block was written by T506 and this ticket did not change it. Both greps confirm the two commands
are present at the base and at the tip:

    $ grep -n 'SMOKE_ARGS="--python' deploy/HOST_RUNBOOK.md
    333:    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    338:    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"
    $ echo $?
    0
    $ git show b67d9f7:deploy/HOST_RUNBOOK.md | grep -n 'SMOKE_ARGS="--python' ; echo $?
    333:    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    338:    make check-smoke SMOKE_ARGS="--python /srv/ec8achecker/venv/bin/python"
    0

Line 340 to 343 is accurate about the matrix row it describes, and section 6 restates its limit. The
operator path from the release directory is still the plain `make check-smoke` at lines 316 and 317,
which resolves `/srv/ec8achecker/venv` through the script's own search.

## 6. The two-interpreter matrix, and what its 3.14 row used

`reports/check_smoke_matrix.txt` is the T500 record, 158 lines, 8688 bytes, sha256
`22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824`, unchanged since it was committed.
Its matrix table:

    row  python  waitress  exit  status  Server       body bytes  body sha256
    1    3.12.3  3.0.2     0     200     ec8achecker  1122        f23881b5...5363f1
    2    3.14.9  3.0.2     0     200     ec8achecker  1122        f23881b5...5363f1

Its two commands, quoted from the same file:

    make check-smoke SMOKE_ARGS="--python /home/liskov/work/t500/venv312/bin/python"
    PYTHONPATH=/home/liskov/work/t500/wheelsite314 make check-smoke SMOKE_ARGS="--python /opt/hermes-agent/shared-installs/ffad2f5543956651/environments/6aa6522f7484462391de38e08287b2e6/venv/bin/python3.14"

Row 1 used a venv built from `requirements-prod.txt` on Python 3.12.3. Row 2 used an interpreter
outside this repository with waitress taken from the wheel onto `PYTHONPATH`, because that
interpreter has no pip module. Its two response transcripts are committed beside this section as
`reports/t506_fresh_matrix/312.txt` and `reports/t506_fresh_matrix/314.txt`, with
`reports/t506_fresh_matrix/default.txt` holding the bare-clone exit 2.

The matrix is a two-interpreter record of the app under waitress. It is not a record that the pinned
production set installs on two interpreters, and T509 measured why:

    pip install of requirements-prod.txt under python3.14: exit 1
    ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE.
        rpds-py==2026.9.1:
            Expected sha256 addeda51556dac7c1a2f14cda62db8b621cd12afba3091d03a96c72932387eab
                 Got        eac2f5dbafd585dfe31f86a23ebf0d3ba480a9d49ebc87947267b5608d4ea0cd

That is the behaviour `requirements-prod.txt` lines 23 to 26 predicts in its own comment: the pinned
hash is the cp312 manylinux wheel, and pip refuses every other wheel rather than install one that was
not hashed. T509 also built a diagnostic 3.14 environment from the same version pins with the hash
gates removed, and it passed the same four figures. That run proves the app and the version pins work
on 3.14. It proves nothing about the pinned file, and this handoff does not quote it as proof of the
pinned set.

## 7. Fresh measurement at 486119a

Run in the clone from section 2, checked out at 486119a, with a venv built for this ticket.

Install, from the local wheel directory, so the run needs no network:

    $ python3.12 -m venv .venv
    $ .venv/bin/python -m pip install --no-index --no-deps --require-hashes \
        --find-links /home/liskov/.hermes/cache/scratch/t449_wheels -r requirements-prod.txt
    Successfully installed attrs-26.1.0 jsonschema-4.26.0 jsonschema-specifications-2025.9.1
    referencing-0.37.0 rpds-py-2026.9.1 typing-extensions-4.16.0 waitress-3.0.2
    $ echo $?
    0
    $ .venv/bin/python -m pip check
    No broken requirements found.

The venv reports Python 3.12.3, waitress 3.0.2 and jsonschema 4.26.0. The smoke, port 33849, pid
2322359, response dated 2026-12-09T06:53:18Z:

    $ make check-smoke SMOKE_ARGS="--python $PWD/.venv/bin/python"
    scripts/smoke.sh --python /home/liskov/.hermes/cache/scratch/t514/clone/.venv/bin/python
    T485 smoke test: runbook section 9, one POST /extract

    == 0. tree
      git HEAD           486119a99440 reports: record the fresh-clone smoke of 3ae1940 (T509)
      entry point        web.wsgi:application
      interpreter        /home/liskov/.hermes/cache/scratch/t514/clone/.venv/bin/python 3.12.3
      waitress           3.0.2
      fixture            /home/liskov/.hermes/cache/scratch/t514/clone/fixtures/sample_sheet_stub.png
      fixture sha256     9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

    == 2. the request
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 06:53:18 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    $ echo $?
    0

The `RESULT` line and the server block are left out here; every figure above is as printed. The full
log is `/home/liskov/.hermes/cache/scratch/t514/smoke312.log`, sha256
`c2b8392704f50c7128fa3e2ec536795c6f6e3b515d9011b4931958005f9a26ac`, and the install log is
`/home/liskov/.hermes/cache/scratch/t514/pip312.log`, sha256
`fcf75073020fc9b00d7ccf9fa356d3160cf410a25f1f168a644efe779cb84f38`.

The bare-clone default run still exits 2, measured by moving the venv aside:

    $ mv .venv ../venv_moved
    $ make check-smoke
    scripts/smoke.sh
    smoke: no interpreter with waitress; pass --python /srv/ec8achecker/venv/bin/python
    make: *** [Makefile:47: check-smoke] Error 2
    $ echo $?
    2
    $ mv ../venv_moved .venv

That is the script behaving as section 9 line 345 to 348 describes: it looks for `.venv` in the tree,
then `python3.12`, then `python3`, and on this host none of the three has waitress until the ticket venv
exists. On the host, section 2 installs `/srv/ec8achecker/venv`, which the search finds.

`make check` at the tip, under both system interpreters:

    $ make check PYTHON=python3.12
    Ran 42 tests in 6.757s

    OK
    $ echo $?
    0
    $ make check PYTHON=python3
    Ran 42 tests in 6.237s

    OK
    $ echo $?
    0

42 tests, exit 0 under both. The first used Python 3.12.3 with jsonschema 4.10.3 from the distribution
packages. The second used Python 3.14.9 with jsonschema 4.26.0. No test file moved between b67d9f7 and
the tip, so the count is the same 42 the T500 handoff reported. The suite does not include the smoke
target, which needs waitress and a bound port and is a separate target for that reason.

## 8. What a deploy at this tip can rely on

Can: the operator path in section 9 is one command, `make check-smoke`, and the section names both the
measured python3.12 invocation and the host path that replaces it. Can: that command passes from a
fresh clone with only `requirements-prod.txt` installed on Python 3.12.3, at this tip, with the pinned
body. Can: the `Makefile`, `scripts/smoke.sh`, `fixtures/` and `requirements-prod.txt` at this tip are
the hashes in section 4, so a pass at b67d9f7 and a pass here are the same test of the same inputs. Can:
the bare-clone exit 2 in the runbook is true of this tree and was reproduced here.

Cannot: a 200 from the stub does not prove a sheet was read. The route's extractor is `stub_extract`,
which returns `fixtures/sample_record.json` and ignores the uploaded image bytes, so a pass proves the
upload arrived, was bounded, went through the route and satisfied the record contract. It proves
nothing about OCR.

Cannot: the pinned production set is not installable on Python 3.14, so a host that runs 3.14 needs the
pin re-resolved with a cp314 `rpds-py` hash before section 2's install command works there.

## 9. Not claimed

- Nothing was pushed and nothing was deployed. `git remote -v` prints nothing, `t490-check-smoke` has
  no upstream, and no host has this tree.
- The smoke test is one client, one request, loopback, no concurrency, no keep-alive, no TLS, no
  proxy, no supervisor. It proves the app and the flags, not the host.
- The 3.14 leg of the matrix was read from the committed record, not re-run. T509's refusal of the
  pinned install on 3.14 is quoted from `reports/fresh_clone_smoke.txt`, not re-measured here: this
  host has no cp314 `rpds-py` wheel outside the network, so re-running would produce a different
  failure than the hash refusal T509 recorded.
- The T509 transcript was measured at 3ae1940, a commit no branch contains. This handoff aligns it with
  the tip by hash on every file the smoke reads and by a fresh run at the tip, not by claiming the two
  commits are the same commit.
- No interpreter version between 3.12.3 and 3.14.9 was exercised, and no platform other than this Linux
  x86_64 host.
- The clone's `.venv` and the scratch logs are this ticket's measurement environment. They are not part
  of the tree being handed off.

## 10. Commit and state

One doc-only commit on `t490-check-smoke`, whose parent is 486119a, the handoff target above. It adds
this file and touches nothing else. No code, no test, no unit file, no dependency, no runbook line, no
report.

`scripts/verify_change.py` exits 1 on this commit for the same two identity checks T506 recorded: lines
47 and 48 compare the commit author with "Anda Usman" and the email with `anda@andausman.com` or
`anda@andalabx.com`, and this commit is authored as Liskov Anda <liskov@andalabx.com>. The other four
checks pass. The commit stands as authored. Nothing in this change was made with Anda's accounts.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_486119a.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect nothing

Nothing was pushed. There is no remote, no remote-tracking ref and no upstream branch.

Liskov Anda
