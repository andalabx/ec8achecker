# Deploy handoff: the six-branch landing set at d304277 (T580)

Date: 9 December 2026, WAT (UTC+01:00). Measurements were taken between 12:37Z and 12:42Z.
Ticket: T580 (engineering). Advances the deploy handoff to the landing-set tip that T572 recorded,
and names one push order for the six branches.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t557-origin-death`
Previous target: 871799ae2208825e711f336da3bd88617102b75c (871799a), the T570 handoff.
Handoff target: d3042775a784aafbae071c00a64860bbaeccd428 (d304277), "evidence: hand the deploy off
at 871799a with the origin-death supervisor, its runbook lines, the transcript and the tip smoke
named (T570)", which is 871799a's child and the tip of the `t557` leaf of the landing set.
Scope: documents and proof only. This commit adds this file and touches nothing else. No push, no
deploy, no merge, no rebase, no history rewrite.

## 1. Result

The landing set is six branches and **nine** commits above `edda3d3`, and it is not a chain. T572
recorded "one strictly linear chain of eight commits" and "every tip contains every earlier tip".
Both statements are wrong, and the measurements are in sections 4 and 5. The set forks at b33055a
into two leaves: `eb44827` on `t552-supervisor-runbook` and `871799a`, then `d304277`, on
`t557-origin-death`. `git merge-base --is-ancestor eb44827 d304277` exits **1**, and
`git merge-base eb44827 d304277` is b33055a, so the two leaves are siblings.

The push order is still six refs and one command, and it is the order that nests the parent links:

    t534-public-bind, t538-tunnel-restart, t541-tunnel-runbook, t549-tunnel-supervisor,
    t552-supervisor-runbook, t557-origin-death

Five checks that each row's first parent is an ancestor of the next row's tip all exit 0. Six
checks that each row's first parent is an ancestor of its own tip all exit 0. The tip-to-tip matrix
is the one place the fork shows: of the 30 ordered pairs of tips, 15 exit 0 and 15 exit 1, and both
pairs across the fork (t552 to t557 and t557 to t552) exit 1. No tip contains the other leaf's
commit. A push of all six refs lands all nine commits anyway, because each ref carries its own
ancestors and the remote is missing every one of them. `t552-supervisor-runbook` has to be named as
its own refspec for that reason: nothing else carries `eb44827`.

The handoff target is d304277. It is the newer of the two leaves, it is the only tip that carries
T557's 654-line supervisor, and it contains all six trunk commits below b33055a. The other leaf,
`eb44827`, differs from b33055a by exactly one added file, `evidence/DEPLOY_HANDOFF_T552.md`, so no
code, script, runbook line, dependency or fixture is unique to it. Section 6 measures that.

## 2. Method

Everything below was measured in a clone made from the local repository, so the answers do not
depend on this worktree's checkout state, its untracked files or its branch refs:

    $ git clone --no-hardlinks -b t557-origin-death \
        /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t580/clone
    $ for b in t534-public-bind t538-tunnel-restart t541-tunnel-runbook \
               t549-tunnel-supervisor t552-supervisor-runbook; do git branch $b origin/$b; done
    $ git remote remove origin
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

The clone was given the five other tips as local branches before its `origin` was removed, because
a clone made with `-b` carries one local branch and the other five only as remote-tracking refs.
Each of the six titles above resolves to the sha T572 recorded (section 3).

The remote was read from github, not from a tracking ref, at 12:41Z:

    $ git ls-remote --heads github | wc -l
    15
    $ git ls-remote --heads github | grep -cE 'refs/heads/t(534|538|541|549|552|557)'
    0

Fifteen heads, and no ref for any of the six branches. `main` on the remote is
`edda3d3ee3c845ee00a4414fb71a355417229707`, the same sha as the local `main` and as
`t521-smoke-matrix`. So all six branches are still local, and "unpushed" here means absent by name,
which is the only test that matters for a refspec push.

## 3. The six branches, in push order

Each row gives the branch, its tip, the tip's first parent read from the commit object, the number
of commits that ref adds over its parent, and the tip's subject.

| branch | tip | first parent | adds | subject |
|---|---|---|---|---|
| `t534-public-bind` | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | edda3d3ee3c845ee00a4414fb71a355417229707 | 1 | reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534) |
| `t538-tunnel-restart` | 10880cac4eee825aaf12f8ad04c6acc6353767b4 | 736e7cbd6abb69d29d0d865b8be9e9daca489fc2 | 1 | tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538) |
| `t541-tunnel-runbook` | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e | 2 | evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547) |
| `t549-tunnel-supervisor` | db6102f6679bb2f6385a4398fe577081aaa7cdba | 81f8aeb1bac72369a8445f71a533895fc21b0f53 | 1 | tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549) |
| `t552-supervisor-runbook` | eb44827143e3ba8fa8fbec8eeef08fc354d94bdd | b33055a4f716024acdcbbea659b8d09201e92320 | 2 | evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561) |
| `t557-origin-death` | d3042775a784aafbae071c00a64860bbaeccd428 | 871799ae2208825e711f336da3bd88617102b75c | 2 | evidence: hand the deploy off at 871799a with the origin-death supervisor, its runbook lines, the transcript and the tip smoke named (T570) |

The `adds` column is `git rev-list --count <parent>..<tip>`: 1, 1, 2, 1, 2, 2. The sum is nine, the
size of the union `git rev-list edda3d3..d304277 eb44827`. T572 said "every branch has exactly one
commit of its own"; three refs add two, because the runbook commit and its handoff commit were
landed as one branch each on `t541`, `t552` and `t557`.

The two parents that are not branch tips are `7072cf0` (parent of the `t541` tip) and `b33055a`
(parent of the `t552` tip). `b33055a` is also the fork point: it carries the T552 runbook commit
that both leaves build on.

## 4. The nine commits and the fork

Oldest first, with the first parent read from each object by `git cat-file -p <commit>`:

    736e7cb  parent edda3d3  reports: bind web.wsgi to 0.0.0.0:8090 ... (T534)               <- t534 tip
    10880ca  parent 736e7cb  tunnel: script the quick tunnel start, stop and restart ... (T538) <- t538 tip
    7072cf0  parent 10880ca  runbook: write the tunnel cold start and restart into section 10.1 ... (T541)
    81f8aeb  parent 7072cf0  evidence: hand the deploy off at 7072cf0 ... (T547)            <- t541 tip
    db6102f  parent 81f8aeb  tunnel: supervise cloudflared with a bounded restart loop ... (T549) <- t549 tip
    b33055a  parent db6102f  runbook: put the tunnel supervisor in section 10.2 ... (T552)  <- fork point
    eb44827  parent b33055a  evidence: hand the deploy off at b33055a ... (T561)            <- t552 tip
    871799a  parent b33055a  tunnel: supervise the origin too and prove two origin deaths (T557)
    d304277  parent 871799a  evidence: hand the deploy off at 871799a ... (T570)            <- t557 tip

b33055a is the only commit with two children:

    $ git rev-list --children --reverse edda3d3..d304277 eb44827
    736e7cb 10880ca
    10880ca 7072cf0
    7072cf0 81f8aeb
    81f8aeb db6102f
    db6102f b33055a
    b33055a eb44827 871799a
    eb44827
    871799a d304277
    d304277

    $ git rev-list --min-parents=2 --count edda3d3..d304277 eb44827
    0

No merge commit anywhere in the set, so the nine commits are a tree with one branch point and two
leaves, and there is no single commit that contains all six tips. That is the correction this
document makes to T572: a push of six refs still lands the set, but no "tip" of the set contains
`eb44827`, and no "tip" of the set contains `d304277`, because they are the two leaves.

## 5. One push order, proved with `merge-base --is-ancestor`

Push the trunk oldest first, then the two leaves, `t552` before `t557`:

    cd /home/liskov/work/repos/naijaocr
    git push github \
      refs/heads/t534-public-bind:refs/heads/t534-public-bind \
      refs/heads/t538-tunnel-restart:refs/heads/t538-tunnel-restart \
      refs/heads/t541-tunnel-runbook:refs/heads/t541-tunnel-runbook \
      refs/heads/t549-tunnel-supervisor:refs/heads/t549-tunnel-supervisor \
      refs/heads/t552-supervisor-runbook:refs/heads/t552-supervisor-runbook \
      refs/heads/t557-origin-death:refs/heads/t557-origin-death

The first four refspecs carry `edda3d3..db6102f`; `t552` carries `b33055a` and `eb44827`; `t557`
carries `871799a` and `d304277`. Every commit is transferred once, and after the fourth push the
remote holds the whole trunk below the fork point, so the last two pushes add only what each leaf
adds. Leaving `t552` out would drop `eb44827` from the remote, because no other ref reaches it.

First parent of each tip, and that parent as an ancestor of its own tip. Six commands, six exit 0:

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
    $ git merge-base --is-ancestor 871799ae d3042775 ; echo $?     # t557
    0

Each parent is also an ancestor of the next tip in the order above. Five commands, five exit 0:

    row 1  t534-public-bind         parent edda3d3 -> row 2 tip t538-tunnel-restart      exit 0
    row 2  t538-tunnel-restart      parent 736e7cb -> row 3 tip t541-tunnel-runbook      exit 0
    row 3  t541-tunnel-runbook      parent 7072cf0 -> row 4 tip t549-tunnel-supervisor   exit 0
    row 4  t549-tunnel-supervisor   parent 81f8aeb -> row 5 tip t552-supervisor-runbook  exit 0
    row 5  t552-supervisor-runbook  parent b33055a -> row 6 tip t557-origin-death        exit 0

What does not hold is tip to tip. All 30 ordered pairs of the six tips, each tested with
`git merge-base --is-ancestor <row> <column>`; 0 means the row tip is an ancestor of the column tip:

| ancestor \ descendant | t534 | t538 | t541 | t549 | t552 | t557 |
|---|---|---|---|---|---|---|
| `t534-public-bind` | 0 | 0 | 0 | 0 | 0 | 0 |
| `t538-tunnel-restart` | 1 | 0 | 0 | 0 | 0 | 0 |
| `t541-tunnel-runbook` | 1 | 1 | 0 | 0 | 0 | 0 |
| `t549-tunnel-supervisor` | 1 | 1 | 1 | 0 | 0 | 0 |
| `t552-supervisor-runbook` | 1 | 1 | 1 | 1 | 0 | **1** |
| `t557-origin-death` | 1 | 1 | 1 | 1 | **1** | 0 |

Fifteen 0s and fifteen 1s. The two 1s inside the triangle are the fork: `eb44827` is not an ancestor
of `d304277`, and `d304277` is not an ancestor of `eb44827`. Merge bases against the handoff target:

    $ for a in t534-public-bind t538-tunnel-restart t541-tunnel-runbook \
               t549-tunnel-supervisor t552-supervisor-runbook; do
        echo "$a $(git merge-base $a t557-origin-death)"; done
    t534-public-bind         736e7cbd6abb69d29d0d865b8be9e9daca489fc2
    t538-tunnel-restart      10880cac4eee825aaf12f8ad04c6acc6353767b4
    t541-tunnel-runbook      81f8aeb1bac72369a8445f71a533895fc21b0f53
    t549-tunnel-supervisor   db6102f6679bb2f6385a4398fe577081aaa7cdba
    t552-supervisor-runbook  b33055a4f716024acdcbbea659b8d09201e92320

Each of the first four merge bases is the tip itself, which is the containment the matrix already
shows. The fifth is b33055a, one commit short of the `t552` tip, which is the fork measured from the
other side.

## 6. What the two leaves differ by

The fifth tip's own commit, `eb44827`, is one file:

    $ git diff --name-status b33055a eb44827
    A       evidence/DEPLOY_HANDOFF_T552.md
    $ git diff --shortstat b33055a eb44827
     1 file changed, 426 insertions(+)

That file is absent from the handoff target, which is why the two leaves are not interchangeable:

    $ git cat-file -e d304277:evidence/DEPLOY_HANDOFF_T552.md ; echo $?
    fatal: path 'evidence/DEPLOY_HANDOFF_T552.md' does not exist in 'd304277'
    128

The reverse direction is the T557 patch. `edda3d3..d304277` is 21 files with 5504 insertions and no
deletions, and the two files a deploy would notice are the supervisor and the runbook. The runtime
files, read from each commit with `git show <commit>:<path> | sha256sum`, at the fork point, at the
`t557` side's parent and at the handoff target:

| file | bytes at d304277 | sha256 at d304277 | at 871799a | at b33055a |
|---|---|---|---|---|
| `web/wsgi.py` | 2537 | 97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d | same | same |
| `web/service.py` | 31152 | 41336f301db919c658128e409d4f444bc71e1ac6691ed29544460c4d6a585f10 | same | same |
| `scripts/serve_prod.sh` | 2045 | 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469 | same | same |
| `Makefile` | 2665 | 806118ce5f637bb06209aa3b2e84efb3a45ddd9eefc978515ba5cd4c90c98c56 | same | same |
| `scripts/smoke.sh` | 10304 | eecef9d02d4d4fde4db67f3f51e2c360052cdad6feff6eca553a85bccb949a64 | same | same |
| `fixtures/sample_sheet_stub.png` | 6986 | 9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9 | same | same |
| `fixtures/sample_record.json` | 1235 | 1bf0324ab1ddea28f4be8c539f328902d106f30d49b3c7ac73e2f72a14291b23 | same | same |
| `requirements-prod.txt` | 3247 | 7948698887dc319df1ff253b93ef20d38a35ba97e5ced188b1750aba1ef631ca | same | same |
| `deploy/ec8achecker.service` | 3522 | c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461 | same | same |
| `reports/check_smoke_matrix.txt` | 8688 | 22861d89b6b037cd65269014ed7680378e4ff357e467823274bb58873fb2b824 | same | same |
| `scripts/check_smoke_matrix.sh` | 7474 | 2701e372df0ce9a7027f242d8044e4f2d55e93829fcb0a68523f7761f59cfc92 | same | same |
| `scripts/tunnel_restart.sh` | 7910 | 97fb6a19d76092c6deabbcdd2cb7b599b6e1311efb3581f5e4030dfc7ddcd52c | same | same |
| `scripts/tunnel_supervisor.sh` | 28029 | 9ab778f7e8fab2866bbc5e47974c20755d6a6aba2c2b8c3f1399c2b9108e3832 | same | c8a0b943490876644b52168e1659fa6cbd8f0047432a9b7f63855335f6389813 |
| `deploy/HOST_RUNBOOK.md` | 58172 | b748298f67fc14b4341caf444975c2210afe18d0635c1cf986d08622561f2ff0 | same | e1866b3ae4fe7c3f96ec99798d41f0d45771c646f7dab4e4e1ee52ff2b77eeb3 |

Twelve of the fourteen files are byte-identical at all three commits. The supervisor and the runbook
moved once, at `871799a`, which is the T557 patch, and the `t557` leaf carries both. The `t552` leaf
carries the pre-T557 supervisor at `b33055a`, so the two leaves differ in code as well as in
evidence, and the leaf that should be deployed is the one whose tip is d304277. The `t552` ref is
still part of the push because it is the only ref that carries `eb44827`.

## 7. `make check` at the handoff target

Run once in the clone at d304277, with the interpreter the earlier records quote:

    $ PYTHON=python3.12 make check
    ...
    Ran 42 tests in 8.822s
    OK
    $ echo $?
    0

Python 3.12.3, Pillow 10.2.0, jsonschema 4.10.3 from system site packages. The repository venv,
`.venv/bin/python`, is red on this host for a reason outside the tree: it cannot import PIL, so
`make check` there runs 37 tests and reports one error, `ModuleNotFoundError: No module named 'PIL'`,
exit 2. The same command fails the same way in the worktree, so the missing package is in that venv
and not in the commit. No second run was made with a doctored environment, and no smoke run or
tunnel was started for this ticket.

## 8. What is verified

The six tips resolve to the shas in section 3 inside a fresh clone with no remote. The remote was
read over the network at 12:41Z and holds 15 heads, none of them one of the six. The fork is
measured from both sides: `--is-ancestor` exits 1 in each direction, the merge base is b33055a, and
`git rev-list --children` shows b33055a with two children. The nine-commit union and the zero merge
commits are counted, not assumed. The parent-to-next-tip order in section 5 is six object reads and
eleven `--is-ancestor` runs, all quoted with their exit codes. The tree at d304277 passes 42 tests
under 3.12.3. The runtime hashes in section 6 were computed from the objects, so they describe what
a checkout at each sha ships.

## 9. What is not claimed

- No push. `git ls-remote --heads github` still lists 15 heads, `main` is still `edda3d3`, and
  `git branch -r --contains d304277` prints nothing. Nothing was deployed and no unit was installed.
- No merge, rebase, cherry-pick or amend. The fork at b33055a is recorded as it is, because making
  the two leaves one line would rewrite shas that T570's handoff and T557's transcript name.
- T572 claimed a linear chain. This document contradicts it on three points and does not edit the
  T572 file, which stays as the record of what was claimed at 11:5xZ. The correction is here.
- The push order is not a correctness requirement for git. Git sends the objects each ref needs
  whatever the order. The order is named because it is the one in which every row's parent is an
  ancestor of the next tip and every commit crosses the wire once.
- The smoke matrix, the tunnel probes and the origin-death transcript were not re-run. They belong
  to T521, T570 and T557 and their files are unchanged in this range
  (`reports/check_smoke_matrix.txt` and `reports/tunnel_supervisor_origin_death.txt` hash the same at
  d304277 as at 871799a).
- No live `/health` read. The supervisor is not started for this ticket, and the tree serving under
  `scripts/tunnel_supervisor.sh` is still whatever `EC8A_SERVE_DIR` points at, not this commit.
- Eight untracked files predate this ticket and are untouched by it:
  `evidence/LANDING_SET_SMOKE.txt`, `evidence/LANDING_SET_liskov.md`,
  `evidence/body_limit_audit.md`, `reports/check_matrix_redpath.txt`,
  `reports/clean_clone_t389.txt`, `reports/health_t572_tip.txt`,
  `reports/hostile_guard_landed.txt`, `reports/t557_fresh_clone.txt`. T572's `LANDING_SET_liskov.md`
  is one of them, which is why it is not corrected in place.

## 10. Commit and state

One doc-only commit on `t557-origin-death`, parent d304277, adding this file and nothing else. The
branch tip after this ticket is that commit, so the sixth refspec in section 5 pushes this document
along with the eight commits it describes. Nothing in the set's other five refs moved: their tips
are still 736e7cb, 10880ca, 81f8aeb, db6102f and eb44827.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_LANDING.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect only the untracked files listed in section 9

## 11. Approval sentence

    Approve one push from /home/liskov/work/repos/naijaocr to github
    (https://github.com/andalabx/ec8achecker.git) of six branch refs: t534-public-bind 736e7cb,
    t538-tunnel-restart 10880ca, t541-tunnel-runbook 81f8aeb, t549-tunnel-supervisor db6102f,
    t552-supervisor-runbook eb44827, and t557-origin-death at the commit that carries this
    document, whose parent is d304277. The set is nine commits above edda3d3, forked at b33055a
    into those last two leaves, with main left at edda3d3.

## 12. Blockers

None for the push. The one thing an approver should know before signing: the set is nine commits
with two leaves, not one chain, so `t552-supervisor-runbook` must appear in the refspec list or
`eb44827` never leaves this host.

Liskov Anda
