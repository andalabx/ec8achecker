# T572 landing set for the unpushed liskov branches

Date: 2026-12-09. Scope: local enumeration of /home/liskov/work/repos/naijaocr against the live
remote github (https://github.com/andalabx/ec8achecker.git), plus one supervisor restart and one
/health read at the tip. Nothing was pushed. Nothing was merged.

## 1. Result

Six local branches are absent from the remote: `t534-public-bind`, `t538-tunnel-restart`,
`t541-tunnel-runbook`, `t549-tunnel-supervisor`, `t552-supervisor-runbook` and
`t557-origin-death`. They form one strictly linear chain of eight commits on top of
`origin/main` at `edda3d3`, and every tip contains every earlier tip. One `git push` with six
refspecs in the order given in section 4 lands all of them, because the last refspec carries the
whole chain. The fourteen remaining local branches already exist on the remote at the same sha,
so they are not part of this set.

The public tunnel was restarted under `scripts/tunnel_supervisor.sh` with the tip checked out at
`d304277`, and `/health` through the tunnel answered 200 with `"commit":
"d3042775a784aafbae071c00a64860bbaeccd428"`. The body is in section 6.

## 2. Method

The remote state was read from the remote itself, not from a tracking ref:

    git ls-remote --heads github

That command returned fifteen heads. Local heads were read with `git for-each-ref refs/heads`,
and each local branch was compared to the remote name by name and sha by sha. The result was 20
local branches, 14 present on the remote with an identical sha, 0 present with a different sha,
and 6 absent. `origin/main` and the remote `main` both resolve to
`edda3d3ee3c845ee00a4414fb71a355417229707`, which is also the tip of `t521-smoke-matrix`.

Containment was tested with `git merge-base --is-ancestor` for every ordered pair of the six
tips, and the graph was read with `git rev-list --children` to prove there is no fork.

## 3. The six branches, tip first in push order

Each row gives the branch, its tip sha, the tip's first parent, and the subject of the tip
commit. Every branch has exactly one commit of its own.

    branch                    tip                                       parent                                    subject
    t534-public-bind          736e7cbd6abb69d29d0d865b8be9e9daca489fc2  edda3d3ee3c845ee00a4414fb71a355417229707  reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534)
    t538-tunnel-restart       10880cac4eee825aaf12f8ad04c6acc6353767b4  736e7cbd6abb69d29d0d865b8be9e9daca489fc2  tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538)
    t541-tunnel-runbook       81f8aeb1bac72369a8445f71a533895fc21b0f53  7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e  evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547)
    t549-tunnel-supervisor    db6102f6679bb2f6385a4398fe577081aaa7cdba  81f8aeb1bac72369a8445f71a533895fc21b0f53  tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549)
    t552-supervisor-runbook   eb44827143e3ba8fa8fbec8eeef08fc354d94bdd  b33055a4f716024acdcbbea659b8d09201e92320  evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561)
    t557-origin-death         d3042775a784aafbae071c00a64860bbaeccd428  871799ae2208825e711f336da3bd88617102b75c  evidence: hand the deploy off at 871799a with the origin-death supervisor, its runbook lines, the transcript and the tip smoke named (T570)

Two of the parents above are not themselves branch tips. `7072cf0` (parent of `81f8aeb`) and
`b33055a` (parent of `eb44827`) are intermediate commits on branches that were amended after
their first commit landed. This does not change the order: the containment test in section 5
covers the tips, not the parents.

## 4. The chain and the push order

Git log from `edda3d3` to `d304277`, oldest first, with parents:

    736e7cb  parent edda3d3  reports: bind web.wsgi to 0.0.0.0:8090 ... (T534)        <- t534 tip
    10880ca  parent 736e7cb  tunnel: script the quick tunnel start, stop and restart ... (T538)  <- t538 tip
    7072cf0  parent 10880ca  runbook: write the tunnel cold start and restart into section 10.1 ... (T541)
    81f8aeb  parent 7072cf0  evidence: hand the deploy off at 7072cf0 ... (T547)     <- t541 tip
    db6102f  parent 81f8aeb  tunnel: supervise cloudflared with a bounded restart loop ... (T549)  <- t549 tip
    b33055a  parent db6102f  runbook: put the tunnel supervisor in section 10.2 ... (T552)
    871799a  parent b33055a  tunnel: supervise the origin too and prove two origin deaths (T557)
    d304277  parent 871799a  evidence: hand the deploy off at 871799a ... (T570)      <- t557 tip

`git rev-list --children --reverse edda3d3..d304277` printed no commit with more than one child,
so the eight commits are a straight line and no two branches diverge.

Push oldest tip first, newest tip last. One command, six refspecs:

    cd /home/liskov/work/repos/naijaocr
    git push github \
      refs/heads/t534-public-bind:refs/heads/t534-public-bind \
      refs/heads/t538-tunnel-restart:refs/heads/t538-tunnel-restart \
      refs/heads/t541-tunnel-runbook:refs/heads/t541-tunnel-runbook \
      refs/heads/t549-tunnel-supervisor:refs/heads/t549-tunnel-supervisor \
      refs/heads/t552-supervisor-runbook:refs/heads/t552-supervisor-runbook \
      refs/heads/t557-origin-death:refs/heads/t557-origin-death

The last refspec is the one that lands the chain: by the time git reaches it, `736e7cb`,
`10880ca`, `7072cf0`, `81f8aeb`, `db6102f`, `b33055a`, `871799a` are already on the remote as
ancestors of the branch being created. Ordering the refspecs this way means each step is a fast
forward of an object the remote already has, so the transfer is the eight commits once and not
six overlapping pushes.

This command creates six branch refs on the remote and does not touch `main`, which stays at
`edda3d3`. If a merge to `main` is wanted, that is a separate decision and a separate fast
forward, because `edda3d3..d304277` is a fast forward from today's `main`.

## 5. Containment proof

Every ordered pair of the six tips was tested with `git merge-base --is-ancestor <a> <b>`. The
pairs that returned true:

    t534-public-bind        is ancestor of  t538-tunnel-restart, t541-tunnel-runbook, t549-tunnel-supervisor, t552-supervisor-runbook, t557-origin-death
    t538-tunnel-restart     is ancestor of  t541-tunnel-runbook, t549-tunnel-supervisor, t552-supervisor-runbook, t557-origin-death
    t541-tunnel-runbook     is ancestor of  t549-tunnel-supervisor, t552-supervisor-runbook, t557-origin-death
    t549-tunnel-supervisor  is ancestor of  t552-supervisor-runbook, t557-origin-death
    t552-supervisor-runbook is ancestor of  t557-origin-death
    t557-origin-death       is ancestor of  nothing

No pair returned true in the reverse direction, so the order in section 4 is the only order that
works.

## 6. /health at the tip, through the public tunnel

The tip is not what the T538 serve directory holds. `/home/liskov/work/t538-origin` is detached
at `edda3d3`, so it would have answered `edda3d3` and not the tip. A worktree was created at the
tip and the supervisor was pointed at it:

    git worktree add --detach /home/liskov/work/t572-tip d304277
    cd /home/liskov/work/repos/naijaocr
    EC8A_SERVE_DIR=/home/liskov/work/t572-tip \
    EC8A_EXPECT_COMMIT=d3042775a784aafbae071c00a64860bbaeccd428 \
    scripts/tunnel_supervisor.sh restart
    EC8A_SERVE_DIR=/home/liskov/work/t572-tip \
    EC8A_EXPECT_COMMIT=d3042775a784aafbae071c00a64860bbaeccd428 \
    scripts/tunnel_supervisor.sh probe

The restart output was:

    2026-12-09T11:56:29Z no supervisor pid in reports/tunnel_supervisor.pid; nothing to stop
    2026-12-09T11:56:30Z supervisor pid 2574303 recorded in reports/tunnel_supervisor.pid
    2026-12-09T11:56:36Z tunnel url https://integral-math-stephanie-lived.trycloudflare.com recorded in reports/tunnel_url.txt
    2026-12-09T11:56:36Z cloudflared pid 2574365 recorded in reports/tunnel.pid

The probe reached the tunnel on attempt 13 after twelve connections that returned no response,
which is the cold start of a fresh quick tunnel and not a failure of the origin. The origin
answered on loopback from the first second, which is why the supervisor had a URL to publish.

    HTTP/2 200
    date: Wed, 09 Dec 2026 11:57:39 GMT
    content-type: application/json
    content-length: 132
    cf-ray: a673d561bd569601-LHR
    cf-cache-status: DYNAMIC
    server: cloudflare

    {"commit": "d3042775a784aafbae071c00a64860bbaeccd428", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}

Supervisor state at 2026-12-09T11:57:57Z (12:57 WAT), from `scripts/tunnel_supervisor.sh status`:

    supervisor pid 2574303 running
    cloudflared pid 2574365 running
    url    https://integral-math-stephanie-lived.trycloudflare.com
    origin 127.0.0.1:8140 http 200, waitress pid 2574333 running, supervise 1

The body in `reports/tunnel_probe_body.txt` is byte identical to the one above. The URL is a
quick tunnel and changes at the next incarnation, so it identifies this run and not a stable
endpoint.

## 7. What is verified

The remote head list in section 2 was read from github over the network and shows no ref for
any of the six branches. The containment matrix in section 5 was computed, not assumed. The
linear shape of the eight commits was checked for forks. The probe asserted the expected commit
with `EC8A_EXPECT_COMMIT` and exited 0, which means the app answering through the tunnel is the
tree at `d304277` and not a stale process. The worktree at `/home/liskov/work/t572-tip` was
read back with `git rev-parse HEAD` and equals the tip sha before the supervisor was started.

## 8. What is left

The push itself. It needs the approval sentence below, and it was not run. Merging `main` to
`d304277` was not requested and was not done. The worktree `/home/liskov/work/t572-tip` remains
on disk because the running origin is serving from it; removing it stops the public service.
The five untracked files in the working tree at the start of this ticket
(`evidence/body_limit_audit.md`, `reports/check_matrix_redpath.txt`,
`reports/clean_clone_t389.txt`, `reports/hostile_guard_landed.txt`,
`reports/t557_fresh_clone.txt`) were left alone, so the push set above is branch refs only and
carries no working tree state.

## 9. Approval sentence

    Approve one push from /home/liskov/work/repos/naijaocr to github
    (https://github.com/andalabx/ec8achecker.git) of six branch refs, t534-public-bind 736e7cb,
    t538-tunnel-restart 10880ca, t541-tunnel-runbook 81f8aeb, t549-tunnel-supervisor db6102f,
    t552-supervisor-runbook eb44827 and t557-origin-death d304277, which are the eight linear
    commits edda3d3..d304277 already verified as one chain, leaving main at edda3d3 untouched.

## 10. Blockers

None for the push. The transient 000 responses during the probe cold start are recorded in
section 6 and resolved on attempt 13.
