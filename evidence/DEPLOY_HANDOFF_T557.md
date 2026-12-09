# Deploy handoff: the origin-death supervisor at 871799a (T570)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T570 (engineering). Carries the T557 origin-death patch into the deploy handoff, on the
branch that holds it, after T561's handoff stopped at b33055a.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t557-origin-death`, the only branch that carries the tip (`git branch -a --contains`
prints that one name and nothing else)
Handoff target: 871799ae2208825e711f336da3bd88617102b75c (871799a), "tunnel: supervise the origin
too and prove two origin deaths (T557)"
Scope: documents and proof only. This commit adds this file and touches nothing else. No push, no
deploy, no systemd unit, no history rewrite. A `github` remote exists at
https://github.com/andalabx/ec8achecker.git and its `main` is at edda3d3; `t557-origin-death` has
no upstream and no ref on that remote.

## 1. Result

The branch that carries the origin-death patch is `t557-origin-death`, and 871799a is its tip, so
the one blocking condition the ticket named — "if 871799a is not on any branch tip" — does not
apply. Section 2 records that measurement.

One premise of the ticket does not hold, and it is named here rather than papered over: eb44827 is
not in this branch's history. eb44827 is the T561 handoff commit on `t552-supervisor-runbook`, and
it is a sibling of 871799a: both are children of b33055a. `git merge-base --is-ancestor eb44827
HEAD` exits **1**, and `git merge-base eb44827 HEAD` is b33055a. So there is no parent chain from
871799a back to eb44827 to write down, and the command the ticket asked for is reported with the
exit code it actually produced. The ancestry that does exist — 871799a to b33055a to db6102f to
81f8aeb to 7072cf0 — is proved in the same section with exit 0 for each link. Corroboration: the
file T561 landed, `evidence/DEPLOY_HANDOFF_T552.md`, is present at eb44827 and absent at 871799a
(`git cat-file -e` exits 128 for the tip), and `git log --all -- evidence/DEPLOY_HANDOFF_T552.md`
names eb44827 and nothing else. Carrying the patch onto eb44827 would need a rebase or a merge,
which this ticket rules out, so the handoff is made at 871799a, where the patch already sits on the
runbook chain it was written against.

At 871799a the runbook says in section 10.2 that the supervisor owns the origin by default: `start`
launches waitress when `/health` is not 200, a watchdog polls it while cloudflared runs, and two
misses replace the origin on the same port without touching the tunnel. Lines 635 to 643, 652 to
658 and 730 to 733 say it, and section 4 quotes them with line numbers. Section 12's line about an
unsupervised origin was revised to match, on lines 879 to 883.

The origin death itself is measured in T557's own transcript,
`reports/tunnel_supervisor_origin_death.txt`: with the committed T552 script a `kill -KILL` of
waitress left the URL on 502 for 33 s with no restart line, and with the patched script two
separate `kill -KILL`s of two waitress pids recovered `/health` 200 with commit
`edda3d3ee3c845ee00a4414fb71a355417229707` in 9 s and 8 s, on one cloudflared pid and one
hostname. Section 5 quotes it.

At the tip, `make check-smoke` was run once and exited **0** on status 200, `Server: ec8achecker`,
1122 bytes, body sha256
`f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`. Section 6 quotes the run.

## 2. Branch, tip and ancestry, proved in a clone

Measured in a clone made from the local repository, so the answer does not depend on this
worktree's checkout state:

    $ git clone --no-hardlinks -b t557-origin-death \
        /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t570/clone

with its `origin` removed afterwards. Quoted output:

    $ git log -1 --format='%H%n%s'
    871799ae2208825e711f336da3bd88617102b75c
    tunnel: supervise the origin too and prove two origin deaths (T557)
    $ git branch --show-current
    t557-origin-death
    $ git branch -a --contains HEAD
    * t557-origin-death
    $ git merge-base --is-ancestor eb44827 HEAD ; echo $?
    1
    $ git merge-base eb44827 HEAD
    b33055a4f716024acdcbbea659b8d09201e92320
    $ git merge-base --is-ancestor b33055a HEAD ; echo $?
    0
    $ git merge-base --is-ancestor 81f8aeb HEAD ; echo $?
    0
    $ git rev-list --count b33055a..HEAD
    1
    $ git rev-list --min-parents=2 --count 81f8aeb..HEAD
    0
    $ git status --porcelain
    (no output)
    $ git remote -v
    (no output)

Exit **1** from `git merge-base --is-ancestor eb44827 HEAD` is the answer to the ticket's ancestry
command: the first commit is not an ancestor of the second. It is not a failure of the clone — the
same command exits 1 in the worktree, and the merge base being b33055a is why. The two commits are
siblings:

    $ git log --oneline --graph --decorate -5 --all
    * eb44827 (t552-supervisor-runbook) evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561)
    | * 871799a (HEAD -> t557-origin-death) tunnel: supervise the origin too and prove two origin deaths (T557)
    |/
    * b33055a runbook: put the tunnel supervisor in section 10.2 and prove a cold start from its text (T552)
    * db6102f (t549-tunnel-supervisor) tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549)
    * 81f8aeb (t541-tunnel-runbook) evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547)

    $ git cat-file -e eb44827:evidence/DEPLOY_HANDOFF_T552.md ; echo $?
    0
    $ git cat-file -e 871799a:evidence/DEPLOY_HANDOFF_T552.md ; echo $?
    fatal: path 'evidence/DEPLOY_HANDOFF_T552.md' does not exist in '871799a'
    128
    $ git log --oneline --all -- evidence/DEPLOY_HANDOFF_T552.md
    eb44827 evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561)

The parent chain that does exist, oldest first, read from the objects with
`git cat-file -p <commit> | head -2`:

    871799ae2208825e711f336da3bd88617102b75c  parent b33055a4f716024acdcbbea659b8d09201e92320  tree db50edd34a66aac9e9d6a87c78d1c348001d6be4
    b33055a4f716024acdcbbea659b8d09201e92320  parent db6102f6679bb2f6385a4398fe577081aaa7cdba  tree 6b54a2a4c6288f479adea1f49235f507190ceeb2
    db6102f6679bb2f6385a4398fe577081aaa7cdba  parent 81f8aeb1bac72369a8445f71a533895fc21b0f53  tree 53fb405764db55c8b67ad8d705f7b03c7aedbb10
    81f8aeb1bac72369a8445f71a533895fc21b0f53  parent 7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e  tree f2d3eef6b8be1dd47beb5c18d7d48d08edd2eaf4

Read newest first:

    871799a tunnel: supervise the origin too and prove two origin deaths (T557)
    b33055a runbook: put the tunnel supervisor in section 10.2 and prove a cold start from its text (T552)
    db6102f tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549)
    81f8aeb evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547)
    7072cf0 runbook: write the tunnel cold start and restart into section 10.1, with the pid and URL file paths, and record one cold start from no tunnel process (T541)

`git rev-list --count 81f8aeb..HEAD` is 3, none of the three has a second parent, and the merge
base with 81f8aeb is 81f8aeb itself, so the chain from the T547 handoff tip to this target is
linear with no merge and no alternative path. `git rev-list --min-parents=2 --count 81f8aeb..HEAD`
is 0. Every link from 871799a back to 81f8aeb is covered by an exit 0 above or by a parent line in
the object dump.

## 3. What the range changes, and what it leaves alone

    $ git diff --shortstat b33055a HEAD
     7 files changed, 1473 insertions(+), 59 deletions(-)

    $ git diff --name-status b33055a HEAD
    M       .gitignore
    M       deploy/HOST_RUNBOOK.md
    A       reports/t557_baseline_raw.log
    A       reports/t557_patched_raw.log
    A       reports/t557_redpaths_raw.log
    A       reports/tunnel_supervisor_origin_death.txt
    M       scripts/tunnel_supervisor.sh

No deletion, no Python file, no test, no fixture, no dependency, no unit file. The `.gitignore`
change is two lines: `reports/tunnel_origin.log` and `reports/tunnel_origin.lock` join the ignored
state files. The runtime files, read from the tip with `git show HEAD:<path> | sha256sum` and set
beside the same column of `evidence/DEPLOY_HANDOFF_T552.md`:

| file | sha256 at 871799a | bytes | at b33055a | state |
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
| `scripts/tunnel_restart.sh` | 97fb6a19d76092c6deabbcdd2cb7b599b6e1311efb3581f5e4030dfc7ddcd52c | 7910 | same | unchanged |
| `scripts/tunnel_supervisor.sh` | 9ab778f7e8fab2866bbc5e47974c20755d6a6aba2c2b8c3f1399c2b9108e3832 | 28029 | c8a0b943490876644b52168e1659fa6cbd8f0047432a9b7f63855335f6389813 | changed by T557 |
| `deploy/HOST_RUNBOOK.md` | b748298f67fc14b4341caf444975c2210afe18d0635c1cf986d08622561f2ff0 | 58172 | e1866b3ae4fe7c3f96ec99798d41f0d45771c646f7dab4e4e1ee52ff2b77eeb3 | changed by T557 |

Twelve of the fourteen files a deploy reads are byte-identical at b33055a and at this tip. Two
moved, and both moved for this ticket's reason: the supervisor from 476 lines and 20132 bytes to
654 lines and 28029 bytes, and the runbook from 52459 to 58172 bytes because section 10.2 gained
the origin paragraphs, the `restart` mode and its state files.

## 4. The runbook lines that name the origin and the tunnel restart together

Five places. All quoted with their line numbers from `deploy/HOST_RUNBOOK.md` at the tip.

The header note, lines 54 to 59, which is where T557 states what it changed:

    54:Amended by T557 (engineering) on branch `t557-origin-death`: section 10.2 now says the supervisor
    55:starts the origin itself when it is down and watches its `/health` while cloudflared runs, so one
    56:`start` brings both halves up and a dead waitress is replaced on the same tunnel pid and URL; the
    57:old check-only behaviour is kept behind `EC8A_ORIGIN_SUPERVISE=0` for a host where systemd owns the
    58:origin. Section 12's line about an unsupervised origin is revised to match. The transcript is
    59:`reports/tunnel_supervisor_origin_death.txt`. Nothing else in this file changed in that ticket.

Section 10.2's origin paragraph, lines 635 to 643. Line 642 is the one that names the origin and the
tunnel restart in one sentence, through the lock they share:

    635:The origin is the other half of the pair, and since T557 the supervisor owns it too by default. If
    636:`GET http://127.0.0.1:$EC8A_ORIGIN_PORT/health` is not 200 at startup, `start` launches waitress in
    637:`EC8A_SERVE_DIR` itself instead of refusing, so one command brings both halves up. While cloudflared
    638:runs, a watchdog polls that same `/health` every `EC8A_ORIGIN_CHECK` seconds (default 5); after
    639:`EC8A_ORIGIN_FAILS` consecutive misses (default 2) it starts a new waitress on the same port. The
    640:tunnel is not touched: its pid and URL do not change, so the only visible effect of an origin death
    641:is a few seconds of 502 on that URL. The origin's pid and log are written beside the tunnel's, and a
    642:`flock` on `tunnel_origin.lock` keeps the watchdog and the tunnel-restart path from racing two
    643:waitress starts for the same port.

The command block, lines 652 to 658. Line 657 is the one command that restarts both halves:

    652:    scripts/tunnel_supervisor.sh start        # start the origin if /health is not 200, detach the supervisor, wait for the first URL
    653:    scripts/tunnel_supervisor.sh status       # supervisor pid, cloudflared pid, URL, origin pid + /health code, last finished incarnation
    654:    scripts/tunnel_supervisor.sh probe        # GET <url>/health, 24 tries 5 s apart, require 200 and, if EC8A_EXPECT_COMMIT is set, that sha
    655:    scripts/tunnel_supervisor.sh incarnations # one row per finished incarnation: pid, url, started, exited, exit code, reason
    656:    scripts/tunnel_supervisor.sh stop         # TERM the supervisor (which TERMs its child), then sweep an orphan
    657:    scripts/tunnel_supervisor.sh restart      # stop, then start: one command that brings the pair back
    658:    scripts/tunnel_supervisor.sh run          # the loop in the foreground: what `start` detaches

The exit and restart policy table, lines 730 to 734. Line 733 is the row that pairs an origin that
is not 200 with a tunnel restart:

    730:| origin not 200 at startup, `EC8A_ORIGIN_SUPERVISE=1` | waitress started and waited for 200, then cloudflared starts |
    731:| origin not 200 at startup, `EC8A_ORIGIN_SUPERVISE=0` | exit 1, no URL; the log names the origin and its code |
    732:| origin misses `EC8A_ORIGIN_FAILS` checks while the tunnel is up | waitress replaced on the same port; tunnel pid and URL unchanged, URL 502 until it is back |
    733:| origin not 200 before a tunnel restart | started before the new tunnel, or logged if it cannot be |
    734:| `stop` | TERM to the child, supervisor exit 0; the origin is left running |

Section 12's revised line, 879 to 883, which is the "still absent" side of the same claim:

    879:- A supervised public front. Section 10.1's quick tunnel terminates TLS at Cloudflare's edge and is
    880:  the only public path measured here, but it is a script, not a unit: `scripts/tunnel_supervisor.sh`
    881:  restarts cloudflared when it exits (T549) and, with `EC8A_ORIGIN_SUPERVISE=1`, waitress when its
    882:  `/health` stops answering (T557). Nothing restarts the supervisor itself, there is no start at
    883:  boot, and a new hostname at every `start`, so nothing can hold it in a DNS record or a monitor.

Two further lines name the origin and the restart policy without the word "tunnel": line 47, the
T552 header note, "start (origin first — the supervisor refuses a tunnel over a dead one), its
restart policy as exit", and lines 746 to 749, the knobs `EC8A_ORIGIN_SUPERVISE`, `_CHECK`,
`_FAILS` and `_WAIT` with the defaults the paragraph above describes.

What the text does not say, and section 12 keeps saying: nothing restarts the supervisor itself. It
is a script, not a unit, and this ticket installed nothing.

## 5. The T557 transcript and the `/health` 200 body commit

The transcript path is `reports/tunnel_supervisor_origin_death.txt`, 650 lines, 44142 bytes:

| file | bytes | sha256 |
|---|---|---|
| `reports/tunnel_supervisor_origin_death.txt` | 44142 | 6356e4ac087b9c98e5b04b5050075b3f91c2e2909b6838642b474de58af86890 |
| `reports/t557_baseline_raw.log` | 27003 | ff8cdf0e644d2f48d42b463f74af0223be2fed90fd7440f9b35fa6da02a58d12 |
| `reports/t557_patched_raw.log` | 18258 | 0459c733279376231d0a3812d35a980a705caebca2a7356bb212fa39190de9d5 |
| `reports/t557_redpaths_raw.log` | 1352 | 2b279b0d786661e06066a0474b8ee6d81050b391be3d81b2192648d0156c6d08 |

Its scope block states the tree it measured, and the script hash it names is the hash the tip
ships:

    branch               t557-origin-death, based on b33055a4f716024acdcbbea659b8d09201e92320
                         (the T552 tip; this ticket's commit is not in it)
    script under test    scripts/tunnel_supervisor.sh, 654 lines, sha256 9ab778f7e8fab2866bbc5e47974c20755d6a6aba2c2b8c3f1399c2b9108e3832
    origin tree served   /home/liskov/work/t538-origin, detached at
                         edda3d3ee3c845ee00a4414fb71a355417229707

The four measurements, quoted from the transcript's summary and from the runbook block that
restates them (runbook lines 808 to 835):

    baseline   kill -KILL waitress 2513472; cloudflared 2530716 and the hostname untouched;
               /health 502 at the kill and on all six 5 s polls after it, 33 s of 502;
               status printed origin http 000; no restart line in the supervisor log
    cold start supervisor 2537595, origin 2537618 started by it, cloudflared 2537655,
               https://board-florists-newton-immediately.trycloudflare.com,
               probe attempt 13: 200, commit edda3d3ee3c845ee00a4414fb71a355417229707
    trial 1    kill -KILL origin 2537618 at 11:07:37; URL 502 immediately; watchdog misses at
               11:07:40 and 11:07:45; new waitress 2538701, first 200 at 11:07:46 (9 s);
               tunnel pid 2537655 and URL unchanged; probe 200, same commit
    trial 2    kill -KILL origin 2538701 at 11:07:49; URL 502 immediately; watchdog misses at
               11:07:51 and 11:07:56; new waitress 2538957, first 200 at 11:07:57 (8 s);
               tunnel pid 2537655 and URL unchanged; probe 200, same commit
    stop       supervisor 2537595 exit 0; cloudflared 2537655 exit 143; waitress 2538957 left up

The `/health` 200 body, once for the cold start and once after each recovery, quoted from the
transcript (lines 471, 512 and 567; the `confirmed` lines are 472, 513 and 568):

    body: {"commit": "edda3d3ee3c845ee00a4414fb71a355417229707", "max_part_header_bytes": 65536,
           "max_upload_bytes": 20971520, "status": "ok"}

So the 200 body commit is `edda3d3ee3c845ee00a4414fb71a355417229707`, on
`https://board-florists-newton-immediately.trycloudflare.com`, at 11:07:37Z, 11:07:46Z and
11:07:57Z. The "after" lines underneath each recovery record the distinguishing fact — the
waitress pid changed and the tunnel pid and URL did not:

    after: origin_pid=2538701 (changed=yes) tunnel_pid=2537655 (unchanged=yes) url=... (unchanged=yes)
    after: origin_pid=2538957 (changed=yes) tunnel_pid=2537655 (unchanged=yes) url=... (unchanged=yes)

The two refusal paths are in `reports/t557_redpaths_raw.log` and the transcript: with
`EC8A_ORIGIN_SUPERVISE=0` and nothing on the port, `start` exits 1 and logs `origin 127.0.0.1:8199
answered http 000, not 200; a tunnel over it would serve 502`; with `EC8A_ORIGIN_SUPERVISE=1` and a
serve tree that has no `web/`, it exits 1 before any URL exists. Both exit codes are 1, quoted in
the transcript's tail.

## 6. `make check-smoke`, run once at the tip

Run once, in this worktree with `HEAD` at 871799a and no tracked modification (`git diff --stat`
empty; the only untracked files were five that predate this ticket and are listed in section 8).
Interpreter `/home/liskov/work/repos/naijaocr/.venv/bin/python`, Python 3.12.3, waitress 3.0.2,
jsonschema 4.26.0:

    $ make check-smoke
    scripts/smoke.sh
    T485 smoke test — runbook section 9, one POST /extract

    == 0. tree
      git HEAD           871799ae2208 tunnel: supervise the origin too and prove two origin deaths (T557)
      entry point        web.wsgi:application
      interpreter        /home/liskov/work/repos/naijaocr/.venv/bin/python 3.12.3
      waitress           3.0.2
      fixture            /home/liskov/work/repos/naijaocr/fixtures/sample_sheet_stub.png
      fixture sha256     9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9

    == 1. server
      pid                2563437
      bind               http://127.0.0.1:60963
    == 2. the request
      response headers   HTTP/1.1 200 OK|Content-Length: 1122|Content-Type: application/json|Date: Wed, 09 Dec 2026 11:38:59 GMT|Server: ec8achecker|

    == 3. the four figures
      status         PASS     200
      Server header  PASS     ec8achecker
      body bytes     PASS     1122
      body sha256    PASS     f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

    == 4. body
      keys     checks,fields,first_seen,image_sha256,provenance,rows,sheet_id,status,unread_rows
      sheet_id 024-13-04-006  status COMPLETE

    RESULT PASS — 200, Server: ec8achecker, 1122 bytes, sha256 f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    $ echo $?
    0

Exit code **0**, body sha256 **f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1**
on 1122 bytes — the same frozen body every handoff since T447 quotes. The log is
`/home/liskov/.hermes/cache/scratch/t570/check-smoke.log`, 32 lines, 1772 bytes, sha256
`1c166ddffe8a337938ad9863c3fdf001b1df3b0eafeab818a5570dfdfa0be12f`; the exit code is also in
`.../t570/check-smoke.exit`. It ran once; no second run was made to get a cleaner result, and no
tunnel was started for this ticket.

## 7. What a deploy at this tip can rely on, and what it cannot

Can: the branch carrying the origin-death patch is `t557-origin-death` at 871799a, a direct child
of the b33055a runbook tip, and its chain to 81f8aeb is linear and proved. Can: the script at the
tip is 654 lines with sha256 `9ab778f7...`, the byte-for-byte script T557 measured, so the runbook
text and the shipped script describe the same file. Can: section 10.2 states that the supervisor
owns the origin by default, quotes the lock that keeps the watchdog and the tunnel-restart path
apart, offers `restart` as one command for both halves, and keeps the check-only behaviour behind
`EC8A_ORIGIN_SUPERVISE=0` for a host where systemd owns the origin. Can: T557 measured both the
failure and the fix — 33 s of 502 with no restart under the committed script, then 9 s and 8 s of
502 with two waitress pids replaced on one cloudflared pid and one URL. Can: the `/health` 200 body
named commit edda3d3, and the app files and fixture at edda3d3, at b33055a and at this tip are the
hashes in section 3. Can: `make check-smoke` at the tip is 200, `Server: ec8achecker`, 1122 bytes,
`f23881b5...`, exit 0, run once.

Cannot: the 12 files a deploy reads are unchanged from the T561 handoff, but the handoff document
T561 landed, `evidence/DEPLOY_HANDOFF_T552.md`, is not in this tree — it is on the sibling branch.
An operator reading this branch for a handoff gets this file and the earlier ones, not that one.

## 8. Not claimed

- The ancestry the ticket asked for does not exist. eb44827 is not an ancestor of 871799a; the
  command exits 1 and section 2 reports that rather than a fabricated chain. Nothing was rebased,
  merged or cherry-picked to make the two branches agree, because the ticket is docs and proof only.
- Nothing was pushed and nothing was deployed. `refs/remotes/github/main` is still edda3d3,
  `git branch -r --contains 871799a` prints nothing, and `t557-origin-death` has no upstream. No
  systemd unit was installed or enabled; section 10.2's script is not a unit.
- The origin deaths were not re-run for this ticket. Section 5 quotes T557's record, which ran on
  a worktree based on b33055a with the patched script uncommitted, and served edda3d3. No tunnel
  was started here and no request was made to a live hostname for this ticket.
- The host form on runbook lines 759 to 772 (`/srv/ec8achecker`, `/var/lib/ec8achecker/tunnel`,
  an installed `/usr/local/bin/cloudflared`, `EC8A_ORIGIN_SUPERVISE=0`) is not measured: those
  paths and that binary do not exist on this machine. The measured form is the same script on this
  host's paths, with `/tmp/cloudflared` and `reports/` as the state directory.
- `EC8A_ORIGIN_SUPERVISE=0` was exercised only for its refusal path, not for a full tunnel run.
- The supervisor is still not supervised: nothing starts it at boot and nothing restarts it. A
  release that answers 200 while broken, or a waitress that dies inside every `EC8A_ORIGIN_WAIT`
  window, is not diagnosed.
- `/extract` through the tunnel was not requested by T557; its live probe was `/health`. The extract
  proof in this document is `make check-smoke` on loopback.
- One client, one request at a time, loopback origin, TLS terminated at Cloudflare's edge. No
  concurrency, keep-alive, load, access log or wall-clock request deadline.
- `make check-smoke` here is one interpreter, 3.12.3 in the repository venv. The three-row matrix
  from T521 was not re-run; its file `reports/check_smoke_matrix.txt` is unchanged in this range.
- `scripts/verify_change.py` on the target commit reports `tests_pass` true (42 passed) and
  `branch_not_main` true, with `author_ok`, `email_ok` and `no_remote` false as every handoff since
  T447 records, and `diff_whitespace_ok` false because the T557 transcript carries verbatim `ss`
  output with trailing spaces on its lines 416 and 417. That is inherited from 871799a, not
  introduced by this document.
- The clone, the venv and the scratch logs are this ticket's measurement environment, not part of
  the tree being handed off. Five untracked files predate this ticket and are untouched by it:
  `evidence/body_limit_audit.md`, `reports/check_matrix_redpath.txt`,
  `reports/clean_clone_t389.txt`, `reports/hostile_guard_landed.txt`,
  `reports/t557_fresh_clone.txt`.

## 9. Commit and state

One doc-only commit on `t557-origin-death`, whose parent is 871799a, the handoff target above. It
adds this file and touches nothing else: no code, no script, no test, no fixture, no dependency, no
unit file, no runbook line, no report. Nothing was pushed.

`scripts/verify_change.py` on this commit exits 1 with `author_ok`, `email_ok` and `no_remote`
false, the same three red checks every handoff since T447 records, and `branch_not_main`,
`tests_pass` (42 passed) and `diff_whitespace_ok` true — the last one is green here where it is red
on 871799a, because this file carries no pasted trailing whitespace. Nothing in this change was
made with Anda's accounts.

This file cannot name its own commit or its own sha256, because either would change them. Read both
from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T557.md
    git show --stat --oneline HEAD          # expect this file and nothing else
    git status --porcelain                  # expect nothing that this commit added

Liskov Anda
