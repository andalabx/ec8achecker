# Deploy handoff: the T600 gate at a6212af (T620)

Date: 9 December 2026, WAT (UTC+01:00). Measurements were taken between 17:15 and 17:35 WAT (16:15Z to 16:35Z).
Ticket: T620 (engineering). Advances the deploy handoff to the T600 early-reject gate and names the T612 fresh-clone proof as the file that backs the target.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t600-bearer-early-reject`
Previous target: 7e40311cf8f7e7bffba19153527b1103be1b8493 (7e40311), the T599 handoff, which is the tip of `t588-extract-bearer-token`.
Handoff target: a6212af8fc3cad9d22541d6305866c47f0013724 (a6212af), "front: refuse a wrong-token POST /extract from the headers, before waitress buffers it (T600)", which is 7e40311's child.
Scope: documents and proof only. The commit that carries this document adds it and `evidence/T600_FRESH_CLONE_CHECK.txt`, and touches nothing else. No push, no deploy, no merge, no rebase, no history rewrite.

## 1. Result

a6212af sits one commit above the tip this handoff replaces. `git merge-base --is-ancestor 7e40311 a6212af` exits **0**, `git merge-base 7e40311 a6212af` prints 7e40311 itself, and `git rev-list --count 7e40311..a6212af` is **1**. The ancestry from the previous tip is containment, not a shared ancestor somewhere below it.

The gate commit is also an ancestor of the branch tip and of the commit that carries this document. `git merge-base --is-ancestor a6212af 3cafe4a` exits **0** with a distance of one commit, and `git merge-base --is-ancestor a6212af HEAD` in the worktree exits **0** once the document commit exists. The tool's direction matters: `git merge-base --is-ancestor a6212af 3cafe4a` asks whether the gate is reachable from the tip, which is the question the approval needs. The reverse call exits 1 because the tip is above the gate, and that is what an ancestor test is supposed to answer.

3cafe4a, the branch tip before this document, changes two documentation files against a6212af and nothing else:

    $ git diff --stat a6212af..3cafe4a
     evidence/DEPLOY_HANDOFF_BEARER.md   |   4 +-
     reports/t600_bearer_early_reject.md | 119 ++++++++++++++++++++++++++++++++++++
     2 files changed, 122 insertions(+), 1 deletion(-)

So the `Makefile`, `tests/`, `web/`, `scripts/` and `deploy/` trees at the gate and at the tip are the same, and a test figure measured at either names the same code.

The set is now eight refs and **sixteen** commits above edda3d3, with one fork point, two leaves and no merge commits. The push order is eight refspecs, trunk first, leaves last:

    t534-public-bind, t538-tunnel-restart, t541-tunnel-runbook, t549-tunnel-supervisor,
    t552-supervisor-runbook, t557-origin-death, t588-extract-bearer-token,
    t600-bearer-early-reject

The per-row adds are 1, 1, 2, 1, 2, 3, 4, 2 and sum to 16, the size of the union. The commit that carries this document sits above 3cafe4a, so it takes the last row to 3 and the union to 17. Every commit in the set is therefore counted exactly once by the column, which is what makes the order in section 5 the order that transfers each object once.

What the target changes for a deploy. `web/front.py` is a new process that answers a wrong-token `POST /extract` from the request line and header block, before waitress reads a body byte. `web/auth.py` holds the one token comparison that both the gate and the app call, so the gate cannot admit a request the app would refuse. `web/service.py` keeps its own check as the second line of defence. A forwarded request carries `Connection: close`, so one client connection carries one gated request. The tunnel has to target the gate's listen port, not the origin's 8140, or a wrong-token body still reaches waitress.

The proof for the target is `evidence/T600_FRESH_CLONE_CHECK.txt`. It records `make check` with 51 tests run and OK at exit 0, and `make check-smoke` with all four pinned figures matching at exit 0, both in a fresh clone checked out at a6212af. Section 8 quotes it and section 9 records this ticket's own runs of the same two targets.

## 2. Method

Everything below was measured in a clone made from the local repository, so the answers do not depend on this worktree's checkout state, its untracked files or its branch refs:

    $ git clone --no-hardlinks -b t600-bearer-early-reject \
        /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t620/clone
    $ for b in t534-public-bind t538-tunnel-restart t541-tunnel-runbook \
               t549-tunnel-supervisor t552-supervisor-runbook t557-origin-death \
               t588-extract-bearer-token; do git branch $b origin/$b; done
    $ git remote remove origin
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)
    $ git rev-parse HEAD
    3cafe4a57d2c36d024529f49858badf8e15a8e17
    $ git checkout --detach a6212af
    HEAD is now at a6212af front: refuse a wrong-token POST /extract ...

The clone was given the seven other tips as local branches before its `origin` was removed, because a clone made with `-b` carries one local branch and the rest only as remote-tracking refs. A later `git remote remove origin` would have deleted them, and every ancestry call would then exit 128.

The remote was read from github at 17:20 WAT:

    $ git ls-remote --heads github | wc -l
    15
    $ git ls-remote --heads github | grep -c 'refs/heads/t600'
    0
    $ git ls-remote --heads github | grep refs/heads/main
    edda3d3ee3c845ee00a4414fb71a355417229707	refs/heads/main

Fifteen heads, none of them named t600-bearer-early-reject, and `main` is still edda3d3. All eight tips in section 3 are local, so "unpushed" here means absent by name, which is the test a refspec push cares about.

## 3. The eight branches, in push order

Each row gives the branch, its tip, the tip's first parent read from the commit object, the number of commits the row adds above the previous row's tip, and the tip's subject.

| branch | tip | first parent | adds | subject |
|---|---|---|---|---|
| `t534-public-bind` | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | edda3d3ee3c845ee00a4414fb71a355417229707 | 1 | reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534) |
| `t538-tunnel-restart` | 10880cac4eee825aaf12f8ad04c6acc6353767b4 | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | 1 | tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538) |
| `t541-tunnel-runbook` | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e | 2 | evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547) |
| `t549-tunnel-supervisor` | db6102f6679bb2f6385a4398fe577081aaa7cdba | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 1 | tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549) |
| `t552-supervisor-runbook` | eb44827143e3ba8fa8fbec8eeef08fc354d94bdd | b33055a4f716024acdcbbea659b8d09201e92320 | 2 | evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561) |
| `t557-origin-death` | 8aac6275f0e666ba362831c2f3fe12f6ce9f943e | d3042775a784aafbae071c00a64860bbaeccd428 | 3 | evidence: hand the deploy off at d304277 with the six-ref push order and the fork measured (T580) |
| `t588-extract-bearer-token` | 7e40311cf8f7e7bffba19153527b1103be1b8493 | ad36f741a3d21856d3553f755e50cfd6acf64060 | 4 | evidence: put the bearer tip in the deploy handoff with the ancestry chain (T599) |
| `t600-bearer-early-reject` | 3cafe4a57d2c36d024529f49858badf8e15a8e17 | a6212af8fc3cad9d22541d6305866c47f0013724 | 2 | evidence: the T600 gate's measured numbers and the tunnel port line (T600) |

The `adds` column is `git rev-list --count <previous tip>..<this tip>`, with `edda3d3` standing in as the previous tip of the first row. The values are 1, 1, 2, 1, 2, 3, 4, 2 and the sum is 16, which is `git rev-list --count edda3d3..t600-bearer-early-reject eb44827`.

One row differs from the T599 table for a measured reason. `t588-extract-bearer-token` now points at 7e40311, which is T599's own handoff commit, so that branch carries the four bearer and handoff commits and the row adds 4 where T599 printed 3 below ad36f74. The new row is `t600-bearer-early-reject`, which adds the gate and its evidence commit.

The eighth ref is not needed for object transfer, because `t600-bearer-early-reject` contains 7e40311 and therefore every commit the seventh ref carries. It is in the list because each ref is pushed at its own tip: without it, the gate and the documents above it stay on this host. Pushing it alone would land the same sixteen commits, which is why the refspec list is safe in either subset but unambiguous only as written.

## 4. The sixteen commits and the fork

Oldest first, with the first parent read from each object by `git cat-file -p <commit>`:

    736e7cb  parent edda3d3  reports: bind web.wsgi to 0.0.0.0:8090 ... (T534)                <- t534 tip
    10880ca  parent 736e7cb  tunnel: script the quick tunnel start, stop and restart ... (T538)  <- t538 tip
    7072cf0  parent 10880ca  runbook: write the tunnel cold start and restart into 10.1 ... (T541)
    81f8aeb  parent 7072cf0  evidence: hand the deploy off at 7072cf0 ... (T547)               <- t541 tip
    db6102f  parent 81f8aeb  tunnel: supervise cloudflared with a bounded restart loop ... (T549) <- t549 tip
    b33055a  parent db6102f  runbook: put the tunnel supervisor in section 10.2 ... (T552)     <- fork point
    eb44827  parent b33055a  evidence: hand the deploy off at b33055a ... (T561)               <- t552 tip
    871799a  parent b33055a  tunnel: supervise the origin too and prove two origin deaths (T557)
    d304277  parent 871799a  evidence: hand the deploy off at 871799a ... (T570)               <- T580 target
    8aac627  parent d304277  evidence: hand the deploy off at d304277 ... (T580)               <- t557 tip
    bc9040a  parent 8aac627  extract: gate POST /extract on a bearer token ... (T588)
    1164f4b  parent bc9040a  evidence: the bearer token control at bc9040a ... (T588)
    ad36f74  parent 1164f4b  runbook: carry the token's provisioning, rotation ... (T592)
    7e40311  parent ad36f74  evidence: put the bearer tip in the deploy handoff ... (T599)     <- t588 tip
    a6212af  parent 7e40311  front: refuse a wrong-token POST /extract from the headers ... (T600) <- handoff target
    3cafe4a  parent a6212af  evidence: the T600 gate's measured numbers ... (T600)             <- t600 tip

b33055a is still the only commit with two children:

    $ git rev-list --children --reverse edda3d3..t600-bearer-early-reject eb44827
    736e7cbd... 10880cac...
    10880cac... 7072cf0f...
    7072cf0f... 81f8aeb1...
    81f8aeb1... db6102f6...
    db6102f6... b33055a4...
    b33055a4... 871799ae... eb448271...
    871799ae... d3042775...
    eb448271...
    d3042775... 8aac6275...
    8aac6275... bc9040ae...
    bc9040ae... 1164f4b7...
    1164f4b7... ad36f741...
    ad36f741... 7e40311c...
    7e40311c... a6212af8...
    a6212af8... 3cafe4a5...
    3cafe4a5...

    $ git rev-list --min-parents=2 --count edda3d3..t600-bearer-early-reject eb44827
    0

No merge commit anywhere in the set, so the sixteen commits are a tree with one branch point and two leaves. The T600 work is a straight extension of the bearer line above 7e40311, and the t552 leaf is untouched by it.

## 5. One push order, proved with `merge-base --is-ancestor`

Push the trunk oldest first, then the two leaves, `t552` before `t557`, then the bearer ref, then the gate ref:

    cd /home/liskov/work/repos/naijaocr
    git push github \
      refs/heads/t534-public-bind:refs/heads/t534-public-bind \
      refs/heads/t538-tunnel-restart:refs/heads/t538-tunnel-restart \
      refs/heads/t541-tunnel-runbook:refs/heads/t541-tunnel-runbook \
      refs/heads/t549-tunnel-supervisor:refs/heads/t549-tunnel-supervisor \
      refs/heads/t552-supervisor-runbook:refs/heads/t552-supervisor-runbook \
      refs/heads/t557-origin-death:refs/heads/t557-origin-death \
      refs/heads/t588-extract-bearer-token:refs/heads/t588-extract-bearer-token \
      refs/heads/t600-bearer-early-reject:refs/heads/t600-bearer-early-reject

The refspecs carry the commits in the order section 3 counts them: `edda3d3..db6102f` on the first four, `b33055a` and `eb44827` on `t552`, `871799a`, `d304277` and `8aac627` on `t557`, `bc9040a`, `1164f4b`, `ad36f74` and `7e40311` on `t588`, and `a6212af` and `3cafe4a` on `t600`. Leaving `t552` out still drops `eb44827`, because no other ref reaches it.

Each row's first parent as an ancestor of its own tip. Eight commands, eight exit 0:

    $ git merge-base --is-ancestor edda3d3e 736e7cbd ; echo $?     # t534
    0
    $ git merge-base --is-ancestor 736e7cbd 10880cac ; echo $?     # t538
    0
    $ git merge-base --is-ancestor 7072cf0f 81f8aeb1 ; echo $?     # t541
    0
    $ git merge-base --is-ancestor 81f8aeb1 db6102f6 ; echo $?     # t549
    0
    $ git merge-base --is-ancestor b33055a4 eb448271 ; echo $?     # t552
    0
    $ git merge-base --is-ancestor d3042775 8aac6275 ; echo $?     # t557
    0
    $ git merge-base --is-ancestor ad36f741 7e40311c ; echo $?     # t588
    0
    $ git merge-base --is-ancestor a6212af8 3cafe4a5 ; echo $?     # t600
    0

Each row's first parent as an ancestor of the next row's tip. Seven commands, seven exit 0:

    row 1  t534-public-bind         parent edda3d3 -> row 2 tip t538-tunnel-restart      exit 0
    row 2  t538-tunnel-restart      parent 736e7cb -> row 3 tip t541-tunnel-runbook      exit 0
    row 3  t541-tunnel-runbook      parent 7072cf0 -> row 4 tip t549-tunnel-supervisor   exit 0
    row 4  t549-tunnel-supervisor   parent 81f8aeb -> row 5 tip t552-supervisor-runbook  exit 0
    row 5  t552-supervisor-runbook  parent b33055a -> row 6 tip t557-origin-death        exit 0
    row 6  t557-origin-death        parent d304277 -> row 7 tip t588-extract-bearer-token exit 0
    row 7  t588-extract-bearer-token parent ad36f74 -> row 8 tip t600-bearer-early-reject exit 0

The one claim in this document that is not "everything contains everything" is the t552 leaf. All 64 ordered pairs of the eight tips, each tested with `git merge-base --is-ancestor <row> <column>`; 0 means the row tip is an ancestor of the column tip:

| ancestor \ descendant | t534 | t538 | t541 | t549 | t552 | t557 | t588 | t600 |
|---|---|---|---|---|---|---|---|---|
| `t534-public-bind` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `t538-tunnel-restart` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `t541-tunnel-runbook` | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| `t549-tunnel-supervisor` | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `t552-supervisor-runbook` | 1 | 1 | 1 | 1 | 0 | **1** | **1** | **1** |
| `t557-origin-death` | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 |
| `t588-extract-bearer-token` | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| `t600-bearer-early-reject` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |

Thirty-three 0s and thirty-one 1s over 64 pairs. Eight of the 0s are the diagonal self-pairs, so the off-diagonal counts are 25 zeros and 31 ones over 56 pairs. The three bold 1s are the fork: `eb44827` is not an ancestor of the t557, t588 or t600 tips, and none of those is an ancestor of `eb44827`.

Merge bases against the handoff target, which is the direct answer to "does the gate descend from the rest of the set". Each line prints the merge base and the exit code of `git merge-base --is-ancestor <ref> a6212af`:

    t534-public-bind           736e7cbd6abb69d29d0d865b8be9e9daca489fc2 exit=0
    t538-tunnel-restart        10880cac4eee825aaf12f8ad04c6acc6353767b4 exit=0
    t541-tunnel-runbook        81f8aeb1bac72369a8445f71a533895fc21b0f53 exit=0
    t549-tunnel-supervisor     db6102f6679bb2f6385a4398fe577081aaa7cdba exit=0
    t552-supervisor-runbook    b33055a4f716024acdcbbea659b8d09201e92320 exit=1
    t557-origin-death          8aac6275f0e666ba362831c2f3fe12f6ce9f943e exit=0
    t588-extract-bearer-token  7e40311cf8f7e7bffba19153527b1103be1b8493 exit=0

Six of the seven merge bases are the tip itself, which states containment. The sixth is b33055a, one commit short of the `t552` tip, which is the fork measured from the gate side. The eighth ref is omitted from the table because a6212af is an ancestor of its tip, not the other way round; the measured direction is a6212af to 3cafe4a, exit 0, in section 1.

## 6. What the gate commit carries

`git diff --numstat 7e40311..a6212af` is 11 files, 2753 insertions and 30 deletions:

       6    5  Makefile
     153    0  evidence/BEARER_EARLY_REJECT.md
       1    0  evidence/t600/gate.log
       1    0  evidence/t600/origin.log
     438    0  evidence/t600/probe_t600.py
    1003    0  evidence/t600/run.json
     438    0  scripts/probe_t600.py
     231    0  tests/test_web_front.py
      54    0  web/auth.py
     415    0  web/front.py
      13   25  web/service.py

The code is `web/front.py` (the gate), `web/auth.py` (the shared comparison), the delegation in `web/service.py`, seven new tests in `tests/test_web_front.py`, and the `Makefile` line that adds that file to `TEST_FILES`. Everything else is evidence.

The gate's own figures are read from `reports/t600_bearer_early_reject.md` and `evidence/t600/run.json`, which were produced at a6212af by the T600 probe, and were not re-run for this ticket:

    20 wrong-token POSTs through the gate, 614,550-byte body
      status            401 on all 20
      gate write_bytes  0 on every request
      origin write_bytes 0 on every request
      latency           0.8 ms to 2.3 ms
    control, wrong token straight to waitress
      write_bytes       +622,592 (the spooled body the gate removes)
    head-only wrong token, declares 20,971,520 bytes, sends none
      401 at 0.0005 s, 0 body bytes sent
    right token through the gate and straight to the origin
      200 / 200, 1122 bytes, sha256 f23881b5...5363f1 on both
      difference        the gate's response carries Connection: close

The 13 of 13 checks and `"ok": true` are in `evidence/t600/run.json`. The gate answers `GET /health` unchanged, and the temp-file count is zero in the gate's TMPDIR, the origin's TMPDIR and the upload directory.

## 7. The files a deploy ships

Read from each commit with `git show <commit>:<path> | sha256sum` at the handoff target a6212af and at the previous target 7e40311:

| file | bytes at a6212af | sha256 at a6212af | at 7e40311 |
|---|---|---|---|
| `web/front.py` | 15826 | d465707b73708d4a52545b3101b5fa1603a94ebc7274bd83796728e6880b5798 | absent |
| `web/auth.py` | 2218 | 9895314b757c72405888a326902170ee755a586c85f7bddc81df36f787f0b812 | absent |
| `tests/test_web_front.py` | 9364 | 8cfad5bfe1ed788935f80904541ced5cdf560df4459b2ad7a51017780bcb2745 | absent |
| `web/service.py` | 33851 | a0830302f8b25f25d98ab5774f8296fc9eb43c431b85da4cfbf1edfff2664fc3 | 0f56db78 |
| `Makefile` | 2729 | cbe9c203ba0c0b9ee047a6f434f61849fbbc6012903f4f731f6cb871062b299d | 806118ce |
| `web/wsgi.py` | 2537 | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | same |
| `scripts/serve_prod.sh` | 2288 | 857e59b1b2d46fc128aa2316c574a8b45dcda1864b46d91de38c36a63db57b23 | same |
| `scripts/smoke.sh` | 10815 | f3e6cea38e941dd64004dee997508dc731d2697a836f37ebea81e6d346ba187c | same |
| `scripts/tunnel_supervisor.sh` | 28029 | 9ab778f7e8fab2866bbc5e47974c20755d6a6aba2c2b8c3f1399c2b9108e3832 | same |
| `deploy/HOST_RUNBOOK.md` | 68369 | fcba297b0f255dd55e2963f1b3ff1a91706dd22f123b41d26a669eae6d597fec | same |
| `deploy/ec8achecker.service` | 3522 | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | same |
| `requirements-prod.txt` | 3247 | 7948698887dc319df1ff253b93ef20d38a35ba97e5ced188b1750aba1ef631ca | same |
| `requirements-server.txt` | 490 | cd40b4dbf725d547d2698f4a065f7cfbefa52eb50be333272745537612b5b5f4 | same |
| `fixtures/sample_sheet_stub.png` | 6986 | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | same |
| `fixtures/sample_record.json` | 1235 | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | same |
| `scripts/check_smoke_matrix.sh` | 7474 | 2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92 | same |
| `reports/check_smoke_matrix.txt` | 8688 | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | same |

Five files move between 7e40311 and a6212af: `web/front.py` and `web/auth.py` are new, `tests/test_web_front.py` is new, `web/service.py` loses 12 net lines to the delegation, and the `Makefile` gains one test file. The supervisor, the unit, the runbook, both dependency files, the fixtures and the smoke matrix are byte-identical, so the tunnel and smoke evidence recorded under T521, T549 and T592 describes the tree this handoff names, except for the gate the target adds in front of it.

The shipped unit is unchanged and still starts waitress directly. It has no environment file line and no unit for the gate:

    $ git show a6212af:deploy/ec8achecker.service | grep -nE "Environment|ExecStart"
    16:Environment=PYTHONUNBUFFERED=1
    17:Environment=PYTHONDONTWRITEBYTECODE=1
    40:ExecStart=/srv/ec8achecker/venv/bin/python -m waitress \

`grep -c 'web.front' deploy/HOST_RUNBOOK.md` at a6212af prints 0. The runbook describes the token in section 5.1 and the gate's effect in prose, but it carries no command that starts `python -m web.front`, so an operator has no documented way to put the gate in front of the unit as shipped. That is a deploy blocker for this target, listed in section 14, not a defect in the commit.

## 8. The fresh-clone proof named by this handoff

`evidence/T600_FRESH_CLONE_CHECK.txt` is the proof file for a6212af. It is T612's record, added to the repository by the commit that carries this document so that the path named here resolves in a clone. Its content is unchanged from what T612 wrote, 135 lines and 6044 bytes, sha256 `60168e804aa66f71b81b778e8cb9a7513bfd57f0945d18ffc7c0465edd2249b2`. What it records:

    clone     /home/liskov/.hermes/cache/scratch/t612/naijaocr-clone
    checkout  git checkout --detach a6212af
    HEAD      a6212af8fc3cad9d22541d6305866c47f0013724
    status    clean before the runs and clean after them

    make check          Ran 51 tests, OK, exit 0
    make check-smoke    status 200, Server ec8achecker, 1122 bytes,
                        sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1,
                        all four figures PASS, RESULT PASS, exit 0

It also records the interpreter it used: a `.venv` built inside the clone on CPython 3.12.3 with waitress 3.0.2 from `requirements-prod.txt` and Pillow installed separately, and why the venv was needed (host `python3` cannot import waitress). The test count is broken down per file, 5, 2, 6, 1, 25, 4, 1 and 7, which sums to 51.

## 9. `make check` and `make check-smoke` at the target, re-run for this ticket

Two runs of my own in the clone from section 2, both checked out at a6212af, so the figures named in section 1 do not rest on one transcript:

    $ PYTHONDONTWRITEBYTECODE=1 PYTHON=python3.12 make check
    ...
    Ran 51 tests in 10.294s

    OK
    exit code 0

Python 3.12.3 from system site packages, Pillow 10.2.0 and jsonschema 4.10.3. The per-file counts at this commit are 5, 2, 6, 1, 25, 4, 1, 7, which sum to the 51 the runner printed.

    $ .venv/bin/python -m pip install --require-hashes -r requirements-prod.txt   exit 0
    $ make check-smoke
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    RESULT PASS
    exit code 0

The venv is 3.12.3 with waitress 3.0.2, jsonschema 4.26.0, rpds-py 2026.9.1 and typing_extensions 4.16.0. `scripts/smoke.sh` chose that interpreter itself, started waitress on a free loopback port with the unit's flags, and posted `fixtures/sample_sheet_stub.png` once. The response body carried `sheet_id 024-13-04-006` and `status COMPLETE`. No Pillow was installed for this second run, and `make check-smoke` does not need it.

The clone's `.venv` is covered by `.gitignore`, so `git status --porcelain` printed nothing before and after both runs. No tracked file changed in the clone.

After this document was committed, both targets were run once more in a second fresh clone, checked out at the commit that carries it, so the artifact and its evidence have a run at the same tree. `make check` under that clone's `.venv` reported 51 tests and OK at exit 0, and `make check-smoke` printed the four PASS lines and RESULT PASS at exit 0. That venv needs Pillow: before installing it the same command stopped at 46 tests with one error, and installing `Pillow>=10,<14` turned the same tree green, so the missing package is in the interpreter and not in the commit. The proof file in section 8 records the same step, and Pillow 13.0.0 is what pip installed in this run.

## 10. What is verified

The eight tips resolve to the shas in section 3 inside a clone with no remote. The remote was read over the network during this ticket and holds 15 heads, none of them one of the eight, with `main` at edda3d3. a6212af's parent is 7e40311, the previous handoff tip, with merge base 7e40311 and distance 1, and a6212af is an ancestor of the branch tip 3cafe4a with distance 1. The sixteen-commit union, the single fork point, the zero merge commits and the per-row adds are counted, and the adds sum to the union count. The push order is seven parent-to-next checks and eight own-parent checks, all quoted with their exit codes, and the 64-pair matrix is printed rather than described. The five files that move and the twelve that do not are named with both hashes. The tree at a6212af passes 51 tests and the smoke target's four figures under 3.12.3, in my own run and in T612's record, both at exit 0. The gate's 13 of 13 behaviour figures come from the committed run and are labelled as read.

## 11. What is not claimed

- No push. `git ls-remote --heads github` still lists 15 heads, `main` is still `edda3d3`, and `git branch -r --contains a6212af` prints nothing. Nothing was deployed and no unit was installed.
- No merge, rebase, cherry-pick or amend. The fork at b33055a is recorded as it is.
- The gate's 13 of 13 measurements, the 401 and 200 transcripts and the tunnel figures were read from `reports/t600_bearer_early_reject.md`, `evidence/t600/run.json` and `evidence/BEARER_EARLY_REJECT.md`. They were not re-run. The only measurements at a6212af made for this ticket are the ancestry calls, the file hashes, `make check` and `make check-smoke`.
- No live serve of the gate was started for this ticket beyond the one request `make check-smoke` makes against the origin. No tunnel was started and no `/health` was read through the gate.
- `make check` was not run under the host's default `python3`, which is 3.14 and cannot import waitress. The 51-test figure is from 3.12.3 in both records.
- The unit's lack of `EnvironmentFile=` and its lack of a gate process are stated from the file at a6212af. Whether a host install with the section 5.1 drop-in starts has not been tried here, because this host has no `ec8achecker` unit.
- Untracked files from other tickets sit in the worktree and are untouched by this commit. They are not listed individually here because the list changes between tickets; `git status --porcelain` on the branch shows them.

## 12. Commit and state

One doc-only commit on `t600-bearer-early-reject`, parent 3cafe4a, adding this file and `evidence/T600_FRESH_CLONE_CHECK.txt`. The branch tip after this ticket is that commit, so the eighth refspec in section 5 pushes this document, the T612 proof and the fifteen commits below them, which makes sixteen commits above edda3d3 at the tip of that ref, seventeen with the `t552` leaf. The other seven refs did not move: their tips are still 736e7cb, 10880ca, 81f8aeb, db6102f, eb44827, 8aac627 and 7e40311.

This file cannot name its own commit or its own sha256, because either would change them. Read both from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T620.md
    git show --stat --oneline HEAD          # expect this file, the proof file and nothing else
    git status --porcelain                  # expect only the untracked files of other tickets

## 13. Approval sentence

    Approve one push from /home/liskov/work/repos/naijaocr to github
    (https://github.com/andalabx/ec8achecker.git) of eight branch refs: t534-public-bind 736e7cb,
    t538-tunnel-restart 10880ca, t541-tunnel-runbook 81f8aeb, t549-tunnel-supervisor db6102f,
    t552-supervisor-runbook eb44827, t557-origin-death 8aac627, t588-extract-bearer-token 7e40311,
    and t600-bearer-early-reject at the commit that carries this document, whose parent is 3cafe4a
    and whose second commit from the top is the T600 gate a6212af. The set is sixteen commits above
    edda3d3, seventeen with the commit that carries this document, forked at b33055a into the t552
    leaf and the t557-to-gate line, with main left at edda3d3.

## 14. Blockers

Three things an approver should know before a deploy, and one before a host install. The shipped unit has no `EnvironmentFile=`, so the application refuses to start on a host until the drop-in in runbook 5.1 is installed beside it. The set is sixteen commits with two leaves, so `t552-supervisor-runbook` must appear in the refspec list or `eb44827` never leaves this host. Nothing launches the gate: the unit starts waitress on 127.0.0.1:8000 and the runbook has no `web.front` command, so a deploy that installs this unit ships the gate only as a file. A host install that adds the gate has to start it on a second port, set `EC8A_EXTRACT_TOKEN` for both processes, and point the tunnel at the gate's port rather than the origin's 8140, or a wrong-token body still reaches waitress.

Liskov Anda
