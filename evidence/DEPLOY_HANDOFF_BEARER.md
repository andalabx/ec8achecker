# Deploy handoff: the seven-ref set at ad36f74 (T599)

Date: 9 December 2026, WAT (UTC+01:00). Measurements were taken between 15:15 and 15:30 WAT (14:15Z to 14:30Z).
Ticket: T599 (engineering). Advances the deploy handoff to the bearer tip and names one push order for it.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t588-extract-bearer-token`
Previous target: d3042775a784aafbae071c00a64860bbaeccd428 (d304277), the T580 handoff.
Handoff target: ad36f741a3d21856d3553f755e50cfd6acf64060 (ad36f74), "runbook: carry the token's
provisioning, rotation and failure lines (T592)", which is 1164f4b's child and the tip of the bearer
branch.
Scope: documents and proof only. This commit adds this file and touches nothing else. No push, no
deploy, no merge, no rebase, no history rewrite.

## 1. Result

ad36f74 descends from d304277. `git merge-base --is-ancestor d304277 ad36f74` exits **0** and
`git merge-base d304277 ad36f74` prints d304277 itself, so the previous handoff target is on the
bearer tip's own first-parent line. The distance is 4 commits: 8aac627, bc9040a, 1164f4b, ad36f74.

ad36f74 descends from five of the six landing-set tips: t534, t538, t541, t549 and t557. It does
**not** descend from the sixth, `eb44827` on `t552-supervisor-runbook`, which is still the sibling
leaf of the fork at b33055a. `git merge-base --is-ancestor eb44827 ad36f74` exits **1** and
`git merge-base eb44827 ad36f74` prints b33055a. So "descends from the landing set" is true per tip
for five refs and false for one, and the push still has to name `t552-supervisor-runbook` or
`eb44827` never reaches the remote.

The set is now seven refs and **thirteen** commits above edda3d3, with one fork point, two leaves
and no merge commits. The one push order that lands it is seven refspecs, trunk first, leaves last:

    t534-public-bind, t538-tunnel-restart, t541-tunnel-runbook, t549-tunnel-supervisor,
    t552-supervisor-runbook, t557-origin-death, t588-extract-bearer-token

Thirteen checks that each row's first parent is an ancestor of its own tip exit 0, six checks that
each row's is an ancestor of the next row's tip exit 0, and the per-row adds are 1, 1, 2, 1, 2, 3, 3,
which sum to 13, the size of the union. Pushing the seven refs in that order transfers every commit
once.

What the bearer tip changes for a deploy: `POST /extract` now requires `Authorization: Bearer` and
the application refuses to import without `EC8A_EXTRACT_TOKEN`. `deploy/HOST_RUNBOOK.md` carries the
provisioning, rotation and failure commands in section 5.1 (line 196). The shipped unit still has no
`EnvironmentFile=`, so an install that copies the unit and starts it lands in `failed` until the
drop-in from 5.1 exists. That is the one item an approver should read before signing a deploy.

One correction to the previous document: T580 printed "Fifteen 0s and fifteen 1s" over the 30
ordered tip pairs. Re-measured here, the six-tip matrix has 14 zeros and 16 ones, because the t552
and t557 rows contain no off-diagonal zeros. The seven-tip matrix has 19 zeros and 23 ones. The
correction changes no ancestry claim and no refspec.

## 2. Method

Everything below was measured in a clone made from the local repository, so the answers do not depend
on this worktree's checkout state, its untracked files or its branch refs:

    $ git clone --no-hardlinks -b t588-extract-bearer-token \
        /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t599/clone
    $ for b in t534-public-bind t538-tunnel-restart t541-tunnel-runbook \
               t549-tunnel-supervisor t552-supervisor-runbook t557-origin-death; do
        git branch $b origin/$b; done
    $ git remote remove origin
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)
    $ git rev-parse HEAD
    ad36f741a3d21856d3553f755e50cfd6acf64060

The clone was given the six other tips as local branches before its `origin` was removed, because a
clone made with `-b` carries one local branch and the rest only as remote-tracking refs. Each of the
six landing tips resolves to the sha T580 recorded:

    t534-public-bind           736e7cbd6abb69d29d0d865b8be9e9daca489fc2
    t538-tunnel-restart        10880cac4eee825aaf12f8ad04c6acc6353767b4
    t541-tunnel-runbook        81f8aeb1bac72369a8445f71a533895fc21b0f53
    t549-tunnel-supervisor     db6102f6679bb2f6385a4398fe577081aaa7cdba
    t552-supervisor-runbook    eb44827143e3ba8fa8fbec8eeef08fc354d94bdd
    t557-origin-death          8aac6275f0e666ba362831c2f3fe12f6ce9f943e
    t588-extract-bearer-token  ad36f741a3d21856d3553f755e50cfd6acf64060

The remote was read from github, not from a tracking ref, at 14:19Z:

    $ git ls-remote --heads github | wc -l
    15
    $ git ls-remote --heads github | grep -cE 'refs/heads/t(534|538|541|549|552|557|588)'
    0

Fifteen heads, and no ref for any of the seven branches. `main` on the remote is still
`edda3d3ee3c845ee00a4414fb71a355417229707`. All seven branches are local, so "unpushed" here means
absent by name, which is the test a refspec push cares about.

## 3. The seven branches, in push order

Each row gives the branch, its tip, the tip's first parent read from the commit object, the number of
commits the row adds above the previous row's tip, and the tip's subject.

| branch | tip | first parent | adds | subject |
|---|---|---|---|---|
| `t534-public-bind` | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | edda3d3ee3c845ee00a4414fb71a355417229707 | 1 | reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534) |
| `t538-tunnel-restart` | 10880cac4eee825aaf12f8ad04c6acc6353767b4 | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | 1 | tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538) |
| `t541-tunnel-runbook` | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e | 2 | evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547) |
| `t549-tunnel-supervisor` | db6102f6679bb2f6385a4398fe577081aaa7cdba | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 1 | tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549) |
| `t552-supervisor-runbook` | eb44827143e3ba8fa8fbec8eeef08fc354d94bdd | b33055a4f716024acdcbbea659b8d09201e92320 | 2 | evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561) |
| `t557-origin-death` | 8aac6275f0e666ba362831c2f3fe12f6ce9f943e | d3042775a784aafbae071c00a64860bbaeccd428 | 3 | evidence: hand the deploy off at d304277 with the six-ref push order and the fork measured (T580) |
| `t588-extract-bearer-token` | ad36f741a3d21856d3553f755e50cfd6acf64060 | 1164f4b7d2866c91d75e913821c48b64392b5450 | 3 | runbook: carry the token's provisioning, rotation and failure lines (T592) |

The `adds` column is `git rev-list --count <previous tip>..<this tip>`, with `edda3d3` standing in as
the previous tip of the first row. The values are 1, 1, 2, 1, 2, 3, 3 and the sum is 13, which is
`git rev-list --count edda3d3..ad36f74 eb44827`. Every commit in the set is counted exactly once by
that column, which is what makes the order in section 5 the order that transfers each object once.

Two rows differ from T580's table for a measured reason, not a bookkeeping one.
`t557-origin-death` now points at 8aac627, which is T580's own handoff commit, so the T580 and T570
commits sit below that tip rather than inside it. `t588-extract-bearer-token` is the new ref, and it
carries the three commits of the bear patch.

## 4. The thirteen commits and the fork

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
    ad36f74  parent 1164f4b  runbook: carry the token's provisioning, rotation ... (T592)      <- t588 tip

b33055a is still the only commit with two children:

    $ git rev-list --children --reverse edda3d3..ad36f74 eb44827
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
    ad36f741...

    $ git rev-list --min-parents=2 --count edda3d3..ad36f74 eb44827
    0

No merge commit anywhere in the set, so the thirteen commits are a tree with one branch point and
two leaves. The bearer line is a straight extension of the t557 leaf above d304277, and the t552 leaf
is untouched by it.

## 5. One push order, proved with `merge-base --is-ancestor`

Push the trunk oldest first, then the two leaves, `t552` before `t557`, then the bearer ref:

    cd /home/liskov/work/repos/naijaocr
    git push github \
      refs/heads/t534-public-bind:refs/heads/t534-public-bind \
      refs/heads/t538-tunnel-restart:refs/heads/t538-tunnel-restart \
      refs/heads/t541-tunnel-runbook:refs/heads/t541-tunnel-runbook \
      refs/heads/t549-tunnel-supervisor:refs/heads/t549-tunnel-supervisor \
      refs/heads/t552-supervisor-runbook:refs/heads/t552-supervisor-runbook \
      refs/heads/t557-origin-death:refs/heads/t557-origin-death \
      refs/heads/t588-extract-bearer-token:refs/heads/t588-extract-bearer-token

The refspecs carry the commits in the order section 3 counts them: `edda3d3..db6102f` on the first
four, `b33055a` and `eb44827` on `t552`, `871799a`, `d304277` and `8aac627` on `t557`, and `bc9040a`,
`1164f4b`, ad36f74 on `t588`. Every commit crosses the wire once and no ref needs an object the
previous ref did not already send. Leaving `t552` out still drops `eb44827`, because no other ref
reaches it.

Each row's first parent as an ancestor of its own tip. Seven commands, seven exit 0:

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
    $ git merge-base --is-ancestor 1164f4b7 ad36f741 ; echo $?     # t588
    0

Each row's first parent as an ancestor of the next row's tip. Six commands, six exit 0:

    row 1  t534-public-bind         parent edda3d3 -> row 2 tip t538-tunnel-restart      exit 0
    row 2  t538-tunnel-restart      parent 736e7cb -> row 3 tip t541-tunnel-runbook      exit 0
    row 3  t541-tunnel-runbook      parent 7072cf0 -> row 4 tip t549-tunnel-supervisor   exit 0
    row 4  t549-tunnel-supervisor   parent 81f8aeb -> row 5 tip t552-supervisor-runbook  exit 0
    row 5  t552-supervisor-runbook  parent b33055a -> row 6 tip t557-origin-death        exit 0
    row 6  t557-origin-death        parent d304277 -> row 7 tip t588-extract-bearer-token exit 0

The one claim in this document that is not "everything contains everything" is the t552 leaf. All 42
ordered pairs of the seven tips, each tested with `git merge-base --is-ancestor <row> <column>`; 0
means the row tip is an ancestor of the column tip:

| ancestor \ descendant | t534 | t538 | t541 | t549 | t552 | t557 | t588 |
|---|---|---|---|---|---|---|---|
| `t534-public-bind` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `t538-tunnel-restart` | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| `t541-tunnel-runbook` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `t549-tunnel-supervisor` | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| `t552-supervisor-runbook` | 1 | 1 | 1 | 1 | 0 | **1** | **1** |
| `t557-origin-death` | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| `t588-extract-bearer-token` | 1 | 1 | 1 | 1 | 1 | 1 | 0 |

Nineteen 0s and twenty-three 1s. The two bold 1s are the fork: `eb44827` is not an ancestor of the
t557 tip or of the bearer tip, and neither of those is an ancestor of `eb44827`. Restricting the
same test to the six landing tips gives 14 zeros and 16 ones over 30 pairs, which is the arithmetic
correction stated in section 1.

Merge bases against the handoff target, which is the direct answer to "does the bearer tip descend
from the landing set":

    $ for a in t534-public-bind t538-tunnel-restart t541-tunnel-runbook \
               t549-tunnel-supervisor t552-supervisor-runbook t557-origin-death; do
        echo "$a $(git merge-base $a t588-extract-bearer-token) $(git merge-base --is-ancestor $a t588-extract-bearer-token; echo exit=$?)"; done
    t534-public-bind          736e7cbd6abb69d29d0d865b8be9e9daca489fc2 exit=0
    t538-tunnel-restart       10880cac4eee825aaf12f8ad04c6acc6353767b4 exit=0
    t541-tunnel-runbook       81f8aeb1bac72369a8445f71a533895fc21b0f53 exit=0
    t549-tunnel-supervisor    db6102f6679bb2f6385a4398fe577081aaa7cdba exit=0
    t552-supervisor-runbook   b33055a4f716024acdcbbea659b8d09201e92320 exit=1
    t557-origin-death         8aac6275f0e666ba362831c2f3fe12f6ce9f943e exit=0

Five of the six merge bases are the tip itself, which states containment. The sixth is b33055a, one
commit short of the `t552` tip, which is the fork measured from the bearer side.

## 6. What the bearer tip carries

`git diff --numstat d304277..ad36f74` is 16 files, 1185 insertions and 13 deletions:

    69   1  web/service.py
   153   3  deploy/HOST_RUNBOOK.md
     4   0  scripts/serve_prod.sh
     8   1  scripts/smoke.sh
    14   3  web/README.md
     3   1  README.md
    93   1  tests/test_web_http.py
    10   1  tests/test_image_budget.py
    10   1  tests/test_hostile_fixtures.py
    10   1  tests/test_web_error_keys.py
     7   0  tests/test_wsgi_entry.py
   194   0  evidence/BEARER_GUARD.md
   325   0  evidence/DEPLOY_HANDOFF_LANDING.md
   135   0  reports/bearer_token_control.md
    60   0  reports/t588_curl_transcript.txt
    90   0  reports/t588_suite.txt

The three commits split as follows. bc9040a changes the gate in `web/service.py`, `scripts/serve_prod.sh`,
`scripts/smoke.sh`, five test files and both READMEs. 1164f4b adds the three report files and
`evidence/BEARER_GUARD.md`. ad36f74 adds 153 lines to `deploy/HOST_RUNBOOK.md` and 3 deletions.

The gate itself, measured here in the clone at ad36f74:

    $ env -u EC8A_EXTRACT_TOKEN python3.12 -c "import web.wsgi" ; echo $?
    RuntimeError: EC8A_EXTRACT_TOKEN is not set; refusing to start with an unauthenticated /extract
    1

The four live answers are read from `evidence/BEARER_GUARD.md` and `reports/t588_curl_transcript.txt`,
not re-run for this ticket. They were taken on one waitress 3.0.2 process in a clone at 1164f4b,
which is ad36f74's parent, and ad36f74 changes only the runbook:

    POST /extract, no Authorization header      401, 66 B, Www-Authenticate: Bearer realm="/extract"
    POST /extract, wrong token                  401, the same 66 B, byte for byte
    POST /extract, right token                  200, 1122 B, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    GET  /health, no token                      200, 132 B, "status": "ok"

The 1122-byte body is the frozen extract body the earlier handoffs pin, and `make check` at ad36f74
still answers with 1122-byte bodies (section 8), so the gate did not change the success path.

The runbook's new material is section 5.1, "The bearer token: provisioning, rotation, failure", which
begins at line 196 of `deploy/HOST_RUNBOOK.md` at ad36f74. It gives a 0600 root:root file, a systemd
drop-in with `EnvironmentFile=`, rotation as write then restart then prove old 401 and new 200, and
five failure lines. Section 4 now says the token file must exist before the first start, and section
9's hand curl sends the header.

The shipped unit is unchanged and still has no environment file line:

    $ git show ad36f74:deploy/ec8achecker.service | grep -nE "Environment|ExecStart"
    16:Environment=PYTHONUNBUFFERED=1
    17:Environment=PYTHONDONTWRITEBYTECODE=1
    40:ExecStart=/srv/ec8achecker/venv/bin/python -m waitress \

`web/wsgi.py` and the extractor body are untouched by the three commits, so the refusal to start is
the only behavioural difference an install will see before the drop-in exists.

## 7. The files a deploy ships

Read from each commit with `git show <commit>:<path> | sha256sum`, at the handoff target, at the
previous target d304277, at the t557 tip 8aac627 and at the fork point b33055a:

| file | bytes at ad36f74 | sha256 at ad36f74 | at d304277 | at 8aac627 | at b33055a |
|---|---|---|---|---|---|
| `web/wsgi.py` | 2537 | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | same | same | same |
| `web/service.py` | 34344 | 0f56db783169dad95e5683ecf3a6aaad59b50f364368bca6aa564139069a586d | 41336f30 | 41336f30 | 41336f30 |
| `scripts/serve_prod.sh` | 2288 | 857e59b1b2d46fc128aa2316c574a8b45dcda1864b46d91de38c36a63db57b23 | 80af9e80 | 80af9e80 | 80af9e80 |
| `scripts/smoke.sh` | 10815 | f3e6cea38e941dd64004dee997508dc731d2697a836f37ebea81e6d346ba187c | eecef9d0 | eecef9d0 | eecef9d0 |
| `deploy/HOST_RUNBOOK.md` | 68369 | fcba297b0f255dd55e2963f1b3ff1a91706dd22f123b41d26a669eae6d597fec | b748298f | b748298f | e1866b3a |
| `scripts/tunnel_supervisor.sh` | 28029 | 9ab778f7e8fab2866bbc5e47974c20755d6a6aba2c2b8c3f1399c2b9108e3832 | same | same | c8a0b943 |
| `Makefile` | 2665 | 806118ce5f637bb06209aa3b2e84efb3a45ddd9eefc978515ba5cd4c90c98c56 | same | same | same |
| `requirements-prod.txt` | 3247 | 7948698887dc319df1ff253b93ef20d38a35ba97e5ced188b1750aba1ef631ca | same | same | same |
| `requirements-server.txt` | 490 | cd40b4dbf725d547d2698f4a065f7cfbefa52eb50be333272745537612b5b5f4 | same | same | same |
| `deploy/ec8achecker.service` | 3522 | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | same | same | same |
| `fixtures/sample_sheet_stub.png` | 6986 | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | same | same | same |
| `fixtures/sample_record.json` | 1235 | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | same | same | same |
| `scripts/check_smoke_matrix.sh` | 7474 | 2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92 | same | same | same |
| `reports/check_smoke_matrix.txt` | 8688 | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | same | same | same |

Four files move between d304277 and ad36f74: `web/service.py`, `scripts/serve_prod.sh`,
`scripts/smoke.sh` and `deploy/HOST_RUNBOOK.md`. The supervisor, the unit, both dependency files, the
fixtures and the smoke matrix are byte-identical, so the tunnel and smoke evidence recorded under
T521 and T549 describes the tree this handoff names.

## 8. `make check` at the handoff target

Run once in the clone whose HEAD is ad36f74, with the interpreter the earlier records quote:

    $ PYTHON=python3.12 make check
    ...
    Ran 44 tests in 8.296s
    OK
    $ echo $?
    0

Python 3.12.3, Pillow 10.2.0, jsonschema 4.10.3 from system site packages. The count is 44 rather
than the 42 that T580 recorded at d304277, which matches the two new bearer tests in
`tests/test_web_http.py`.

The repository venv, `.venv/bin/python`, is red on this host for a reason outside the tree: it runs
3.12.3 and cannot import PIL, and it carries jsonschema 4.26.0 rather than 4.10.3. The same command
fails the same way in the worktree, so the missing package is in that venv and not in the commit. No
second run was made with a doctored environment. No smoke run, tunnel or live server was started for
this ticket.

## 9. What is verified

The seven tips resolve to the shas in section 3 inside a fresh clone with no remote. The remote was
read over the network at 14:19Z and holds 15 heads, none of them one of the seven. ad36f74 contains
d304277 as an ancestor, with d304277 as its merge base and 4 commits of distance. Five of the six
landing tips are ancestors of ad36f74 and the sixth is not, measured with exit codes and with merge
bases on both sides. The thirteen-commit union, the single fork point and the zero merge commits are
counted, not assumed. The per-row adds sum to the union count. The push order is six parent-to-next
checks and seven own-parent checks, all quoted with their exit codes. The four runtime files that
moved are named with both hashes and the ten that did not move are named as identical. The bearer
gate's refusal to start is re-executed here as a one-line import test. The tree at ad36f74 passes 44
tests under 3.12.3.

## 10. What is not claimed

- No push. `git ls-remote --heads github` still lists 15 heads, `main` is still `edda3d3`, and
  `git branch -r --contains ad36f74` prints nothing. Nothing was deployed and no unit was installed.
- No merge, rebase, cherry-pick or amend. The fork at b33055a is recorded as it is.
- The 401 and 200 transcripts were read from `evidence/BEARER_GUARD.md` and
  `reports/t588_curl_transcript.txt`, which were produced at 1164f4b. They were not re-run, and the
  only measurement at ad36f74 itself is the import refusal, the test suite and the file hashes.
- No live `/health` read at ad36f74. No waitress process was started for this ticket.
- The smoke matrix, the tunnel cold start and the origin-death transcript were not re-run. Their
  files hash the same at ad36f74 as at d304277.
- The unit's lack of `EnvironmentFile=` is stated from the file at ad36f74. Whether a host install
  with the section 5.1 drop-in starts has not been tried here, because this host has no
  `ec8achecker` unit.
- Eleven untracked files predate this ticket and are untouched by it:
  `evidence/LANDING_SET_SMOKE.txt`, `evidence/LANDING_SET_liskov.md`, `evidence/LANDING_TIP_SMOKE.txt`,
  `evidence/TUNNEL_BEARER.md`, `evidence/body_limit_audit.md`, `evidence/t598/`,
  `reports/check_matrix_redpath.txt`, `reports/clean_clone_t389.txt`,
  `reports/health_t572_tip.txt`, `reports/hostile_guard_landed.txt`,
  `reports/t557_fresh_clone.txt`.

## 11. Commit and state

One doc-only commit on `t588-extract-bearer-token`, parent ad36f74, adding this file and nothing else.
The branch tip after this ticket is that commit, so the seventh refspec in section 5 pushes this
document along with the thirteen commits below it, which makes fourteen commits above edda3d3 at the
tip of that ref. The other six refs did not move: their tips are still 736e7cb, 10880ca, 81f8aeb,
db6102f, eb44827 and 8aac627.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_BEARER.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect only the untracked files listed in section 10

## 12. Approval sentence

    Approve one push from /home/liskov/work/repos/naijaocr to github
    (https://github.com/andalabx/ec8achecker.git) of seven branch refs: t534-public-bind 736e7cb,
    t538-tunnel-restart 10880ca, t541-tunnel-runbook 81f8aeb, t549-tunnel-supervisor db6102f,
    t552-supervisor-runbook eb44827, t557-origin-death 8aac627, and t588-extract-bearer-token at
    the commit that carries this document, whose parent is ad36f74. The set is thirteen commits
    above edda3d3, fourteen with the commit that carries this document, forked at b33055a into the
    t552 leaf and the t557-to-bearer line, with main left at edda3d3.

## 13. Blockers

None for the push. Three things an approver should know before a deploy. First, the shipped unit has
no `EnvironmentFile=`, so the application refuses to start on a host until the drop-in in runbook
5.1 is installed beside it. Second, the set is thirteen commits with two leaves, so
`t552-supervisor-runbook` must appear in the refspec list or `eb44827` never leaves this host.
Third, when the T600 gate in `web/front.py` is deployed the tunnel must target the gate's listen
port, not the origin's 8140, or a wrong-token body still reaches waitress.

Liskov Anda
