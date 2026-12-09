# Deploy handoff: the gate under the supervisor on 18000 at e7cd51b (T625)

Date: 9 December 2026, WAT (UTC+01:00). Measurements were taken between 17:03Z and 17:06Z.
Ticket: T625 (engineering). Carries the T621 supervisor change into the deploy handoff: the script
path, the two env defaults, the plain commands, and the ancestry proof.
Repo: /home/liskov/work/repos/naijaocr
Branch: `t600-bearer-early-reject`, the live branch.
Previous target: a6212af8fc3cad9d22541d6305866c47f0013724 (a6212af), the T620 handoff.
Handoff target: e7cd51b0d1b7a7ec5bd15ce02be9c868bc2b8b8f (e7cd51b), "evidence: the gate under the
supervisor at 7474a69, killed and restarted (T621)", which is one commit above the T621 code commit
7474a695fa53418044421dcae94015032e4af442 (7474a69).
Scope: documents and proof only. The commit that carries this document adds it and touches nothing
else. No push, no deploy, no merge, no rebase, no history rewrite, no runbook edit.

## 1. Result

A deploy that starts the supervisor with `scripts/tunnel_supervisor.sh start` gets the gate, not
waitress, on the port the tunnel targets. Three facts carry it:

- The path is a script, not a unit: `scripts/tunnel_supervisor.sh`, run as
  `scripts/tunnel_supervisor.sh run` by the `start` command, detached with its pid in
  `reports/tunnel_supervisor.pid`. There is no systemd unit for it in this repository and none
  installed on this host. `deploy/ec8achecker.service` is the waitress unit (`web.wsgi:application`,
  loopback 8000) and does not name `web.front` anywhere: `grep -rn web.front deploy/` prints nothing.
- The two env defaults are baked into the committed script at e7cd51b, lines 77 and 85:

      ORIGIN_PORT=${EC8A_ORIGIN_PORT:-18000}
      ORIGIN_SUPERVISE=${EC8A_ORIGIN_SUPERVISE:-0}

  With both variables unset, the tunnel targets 18000 and the supervisor owns the gate through a
  third default, `GATE_SUPERVISE=${EC8A_GATE_SUPERVISE:-1}` (line 83), forwarding to
  `UPSTREAM_PORT=${EC8A_UPSTREAM_PORT:-8140}` (line 78).
- The handoff tip is an ancestor of the live branch. In a clean clone,
  `git merge-base --is-ancestor e7cd51b t600-bearer-early-reject` exits **0**,
  `git merge-base e7cd51b t600-bearer-early-reject` prints e7cd51b itself, and
  `git rev-list --count e7cd51b..t600-bearer-early-reject` is **0** at that moment because the
  branch tip *is* e7cd51b. Every commit this ticket adds above the target raises that count by one and
  leaves the exit code at 0; section 8 records the measurements. e7cd51b's first parent is the code
  commit 7474a69, and the distance between the two is **1**:
  `git rev-list --count 7474a69..e7cd51b`.

The T621 change had been finished and reported but left uncommitted in the worktree. A handoff
cannot name an uncommitted file, so landing it was the first step of this ticket: 7474a69 carries
the script change (+265/-31 on `scripts/tunnel_supervisor.sh` and nothing else) and e7cd51b carries
the evidence, 13 files under `evidence/t621/` plus `evidence/t621_gate_supervised.md`. The blob that
T621 measured is byte-identical to the blob at the handoff target:

    $ sha256sum scripts/tunnel_supervisor.sh
    58d45b909859f81a24bc4a4017c90182e44870b828648592a2fb826486a4ddd9  scripts/tunnel_supervisor.sh
    $ git show 7474a69:scripts/tunnel_supervisor.sh | sha256sum
    58d45b909859f81a24bc4a4017c90182e44870b828648592a2fb826486a4ddd9  -
    $ git show e7cd51b:scripts/tunnel_supervisor.sh | sha256sum
    58d45b909859f81a24bc4a4017c90182e44870b828648592a2fb826486a4ddd9  -

So the kill-and-restart transcript in `evidence/t621/raw_restart.txt` measured the same bytes the
handoff points at. That transcript is the behavioural proof: gate killed, plain `restart`, gate back
on 18000 as pid 2850766, `/health` 200, wrong-token 618,496-byte `POST /extract` refused 401 in
0.003 s with the gate's and the origin's `/proc/<pid>/io` counters at +0.

## 2. What the deploy has to run

Named plainly, in the order an operator uses them, all from the repository root:

    scripts/tunnel_supervisor.sh start     # start the gate if 18000 is not 200, launch the supervisor detached, wait for the URL
    scripts/tunnel_supervisor.sh status    # supervisor pid, tunnel pid, URL, gate pid + /health code, upstream code, supervise flags, last exit
    scripts/tunnel_supervisor.sh restart    # stop, then start: one command that brings the gate and the tunnel back
    scripts/tunnel_supervisor.sh stop      # TERM the supervisor (it TERMs its children), then sweep the gate and the tunnel
    scripts/tunnel_supervisor.sh probe     # GET <url>/health, 24 tries 5 s apart, require 200 and record the commit
    scripts/tunnel_supervisor.sh incarnations   # one row per finished cloudflared incarnation

`run` is what `start` detaches and is not a command a person runs by hand except to watch it.

No `EC8A_*` variable has to be set for any of the six. The two that used to be required, and the one
that replaces them:

| variable | default at e7cd51b | line | what it decides |
|---|---|---|---|
| `EC8A_ORIGIN_PORT` | `18000` | 77 | the port the tunnel targets and the port `/health` is polled on: the gate |
| `EC8A_ORIGIN_SUPERVISE` | `0` | 85 | whether the supervisor starts and watches waitress on that port; 0 because waitress is not the public process and would take the gate's port |
| `EC8A_GATE_SUPERVISE` | `1` | 83 | whether the supervisor starts, watches and stops `web.front` on that port |
| `EC8A_UPSTREAM_PORT` | `8140` | 78 | what the gate forwards an authorised request to: waitress |
| `EC8A_TOKEN_FILE` | `/home/liskov/.config/ec8achecker/extract-token` | 84 | where the gate and the origin read `EC8A_EXTRACT_TOKEN` when the variable is unset |

`EC8A_ORIGIN_SUPERVISE=0` is not "check only" any more in combination with a gate: the supervisor
checks 18000 and, when nothing answers, starts the gate. Setting `EC8A_ORIGIN_SUPERVISE=1` on a host
where the gate is in place would start waitress on the gate's port; the script's header says so at
the top of the file, and that is the one deployment mistake this handoff has to prevent.

## 3. What is running now, measured

Process tree at 17:05Z on this host, from `ps -eo pid,ppid,cmd`:

    pid 2851576  ppid 1      bash /home/liskov/work/repos/naijaocr/scripts/tunnel_supervisor.sh run
    pid 2851629  ppid 2851576 bash /home/liskov/work/repos/naijaocr/scripts/tunnel_supervisor.sh run   (the gate watchdog)
    pid 2855779  ppid 2851576 /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2 --loglevel info
    pid 2852437  ppid 1      .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    pid 2809567  ppid 2234613 .venv/bin/python -m waitress --listen=127.0.0.1:8140 --threads=4 --ident=ec8achecker ... web.wsgi:application

The supervisor's own environment has neither variable set, so the 18000 target and the gate
ownership are the script's defaults, not an operator's variables (`evidence/t621/raw_env_and_final_state.txt`
records `EC8A_ORIGIN_PORT entries in /proc/2851576/environ: 0` and the same for
`EC8A_ORIGIN_SUPERVISE`). `ss -ltnp` shows `127.0.0.1:18000` held by pid 2852437 and
`127.0.0.1:8140` by pid 2809567.

The supervisor log shows the gate watchdog doing its job after the T621 kill:

    2026-12-09T16:49:25Z gate watchdog: checking 127.0.0.1:18000 every 5s, restart after 2 consecutive misses
    2026-12-09T16:49:41Z gate watchdog: 127.0.0.1:18000 http 000, miss 2 of 2
    2026-12-09T16:49:41Z gate watchdog: gate pid 2851602 is not answering while cloudflared is up (the URL serves 502); restarting the gate
    2026-12-09T16:49:41Z gate: web.front pid 2852437, log reports/tunnel_gate.log
    2026-12-09T16:49:41Z gate: pid 2852437 answering 200 on 127.0.0.1:18000, forwarding to 127.0.0.1:8140

State the supervisor writes, all under `reports/` by default: `tunnel_gate.pid`, `tunnel_gate.log`,
`tunnel_gate.lock` (the flock that keeps two gates from racing for the port), plus the pre-existing
`tunnel_supervisor.pid`, `tunnel_supervisor.log`, `tunnel_supervisor_incarnations.txt`,
`tunnel_origin.pid` and `tunnel_url.txt`. The token file this host uses is mode 0600:

    -rw------- 1 liskov andalabx-agents 63 Dec  9 15:07 /home/liskov/.config/ec8achecker/extract-token

Nothing here is a unit. `systemctl list-unit-files` on this host lists `ec8a-annotator.service`
(an unrelated annotator) and no EC8AChecker unit; `/srv/ec8achecker` — the layout
`deploy/HOST_RUNBOOK.md` describes — does not exist. So the deploy unit for the gate is the script,
started however the host starts processes, and the one unit in the repository
(`deploy/ec8achecker.service`) is the waitress origin behind it.

## 4. The plain commands, run from the handoff target

A clean clone at e7cd51b, with both variables stripped from the environment, run against the live
state directory so the pids it reads are real:

    $ git clone --no-hardlinks -b t600-bearer-early-reject \
        /home/liskov/work/repos/naijaocr /home/liskov/.hermes/cache/scratch/t625/clone
    $ cd /home/liskov/.hermes/cache/scratch/t625/clone
    $ git status --porcelain
    (no output)
    $ git rev-parse HEAD
    e7cd51b0d1b7a7ec5bd15ce02be9c868bc2b8b8f
    $ grep -nE 'EC8A_ORIGIN_PORT:-|EC8A_ORIGIN_SUPERVISE:-|EC8A_GATE_SUPERVISE:-|EC8A_UPSTREAM_PORT:-' scripts/tunnel_supervisor.sh
    77:ORIGIN_PORT=${EC8A_ORIGIN_PORT:-18000}
    78:UPSTREAM_PORT=${EC8A_UPSTREAM_PORT:-8140}
    83:GATE_SUPERVISE=${EC8A_GATE_SUPERVISE:-1}
    85:ORIGIN_SUPERVISE=${EC8A_ORIGIN_SUPERVISE:-0}
    $ bash -n scripts/tunnel_supervisor.sh
    (exit 0)

Plain `status`, no variables, live state directory:

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE \
        EC8A_STATE_DIR=/home/liskov/work/repos/naijaocr/reports scripts/tunnel_supervisor.sh status
    2026-12-09T17:04:17Z supervisor pid 2851576 running
    2026-12-09T17:04:17Z cloudflared pid 2855779 running
    2026-12-09T17:04:17Z url    https://earned-mystery-handbags-string.trycloudflare.com
    2026-12-09T17:04:17Z origin 127.0.0.1:18000 http 200, gate pid 2852437 running, supervise 0, gate supervise 1
    2026-12-09T17:04:18Z upstream 127.0.0.1:8140 http 200, waitress pid 2809567 running (not supervised)
    2026-12-09T17:04:18Z last   2  2855665  none  2026-12-09T16:52:09Z  2026-12-09T16:52:12Z  1  exited before publishing a URL, exited with status 1; ... 429 ...
    (exit 0)

The two lines a deploy reads are the `origin` and `upstream` lines: 18000 answers 200 with a live
gate pid and `supervise 0, gate supervise 1`, and 8140 answers 200 with waitress not supervised.

Plain `start` against the same state directory, which is the correct answer when the pair is already
up — it refuses rather than starting a second supervisor:

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE \
        EC8A_STATE_DIR=/home/liskov/work/repos/naijaocr/reports scripts/tunnel_supervisor.sh start
    2026-12-09T17:04:18Z error: supervisor pid 2851576 is already running; run 'status' or 'stop' first
    (exit 1)

`start` and `restart` from cold, with these defaults, are what `evidence/t621/raw_restart.txt`
records: `restart` stopped the gate and the supervisor, `start` launched `web.front` on
`127.0.0.1:18000` and cloudflared with `--url http://127.0.0.1:18000`. `restart` was not run again
for this ticket because every run publishes a new quick-tunnel hostname and Cloudflare answered 429
on creation repeatedly during the T621 window; the file it would have exercised is byte-identical.

The public leg, `probe` with no variables set, from the repository at e7cd51b:

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE scripts/tunnel_supervisor.sh probe
    2026-12-09T17:04:23Z attempt 1: HTTP 200 from https://earned-mystery-handbags-string.trycloudflare.com/health
    2026-12-09T17:04:23Z body: {"commit": "ad36f741a3d21856d3553f755e50cfd6acf64060", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}
    2026-12-09T17:04:23Z serving commit ad36f741a3d21856d3553f755e50cfd6acf64060
    (exit 0)

The tunnel hostname reaches the gate on 18000 and the gate forwards to the waitress that serves
ad36f74, which is the commit the origin was started from. The gate does not change the `/health`
body.

## 5. What T621 changed, in the script

One file, `scripts/tunnel_supervisor.sh`, +265/-31 at 7474a69:

    $ git diff --stat 63aa97c..7474a69
     scripts/tunnel_supervisor.sh | 296 +++++++++++++++++++++++++++++++++++++++-----
     1 file changed, 265 insertions(+), 31 deletions(-)

- Defaults: the five lines in section 2.
- `start_gate` starts `$PYTHON -m web.front --listen=127.0.0.1:$ORIGIN_PORT
  --upstream=127.0.0.1:$UPSTREAM_PORT` from the repo root under `flock` on
  `reports/tunnel_gate.lock`, records the pid, and waits for `/health` 200 before the tunnel is
  launched.
- The token comes from `EC8A_EXTRACT_TOKEN` or from the 0600 file; it is passed in the child's
  environment, never on a command line and never printed.
- `gate_pid` falls back to scanning `/proc` for the live `web.front` on that port, so `status` and
  `stop` name a gate the supervisor did not launch instead of reporting none.
- `gate_watch` polls `/health` every 5 s and restarts after two consecutive misses without touching
  cloudflared, so a gate death is a few seconds of 502 on the same URL.
- `stop` TERMs the gate and waits for the pid before the next start binds; it also adopts a
  hand-started gate that still holds 18000.
- `ensure_front` is the single decision point for what answers the port at startup, after a
  cloudflared restart and from the watchdog.
- `status` prints gate pid and state, both supervise flags, and the upstream's `/health` code and
  waitress pid.

`EC8A_ORIGIN_SUPERVISE=1` still starts and watches waitress on `$EC8A_ORIGIN_PORT` for a host with
no gate, and both supervisors off keeps the old check-only behaviour.

## 6. The branch set, in push order

Same eight refs as T620, with the last one longer. `adds` is `git rev-list --count <previous
row>..<this row>`, with edda3d3 standing in for the first row.

| branch | tip | first parent | adds | subject |
|---|---|---|---|---|
| `t534-public-bind` | 736e7cb | edda3d3 | 1 | reports: bind web.wsgi to 0.0.0.0:8090 and record the public-IP transcripts (T534) |
| `t538-tunnel-restart` | 10880ca | 736e7cb | 1 | tunnel: script the quick tunnel start, stop and restart, and prove /health returns after a restart (T538) |
| `t541-tunnel-runbook` | 81f8aeb | 7072cf0 | 2 | evidence: hand the deploy off at 7072cf0 with the tunnel cold start and restart named (T547) |
| `t549-tunnel-supervisor` | db6102f | 81f8aeb | 1 | tunnel: supervise cloudflared with a bounded restart loop and prove two recoveries (T549) |
| `t552-supervisor-runbook` | eb44827 | b33055a | 2 | evidence: hand the deploy off at b33055a with the supervisor section and the cold start named (T561) |
| `t557-origin-death` | 8aac627 | d304277 | 3 | evidence: hand the deploy off at d304277 with the six-ref push order and the fork measured (T580) |
| `t588-extract-bearer-token` | 7e40311 | ad36f74 | 4 | evidence: put the bearer tip in the deploy handoff with the ancestry chain (T599) |
| `t600-bearer-early-reject` | e7cd51b | 7474a69 | 5 | evidence: the gate under the supervisor at 7474a69, killed and restarted (T621) |

1+1+2+1+2+3+4+5 = **19**, which is `git rev-list --count edda3d3..e7cd51b eb44827` read at the
handoff target, and 18 for the branch alone (`git rev-list --count edda3d3..e7cd51b`), because
eb44827 is a second leaf above the b33055a fork and contributes one commit the chain does not
contain. Every commit after e7cd51b adds one to the last row and one to the union, so the totals
are read at the tip rather than quoted here:

    $ git rev-list --count e7cd51b..t600-bearer-early-reject   # how far the last row has grown
    $ git rev-list --count 7e40311..t600-bearer-early-reject   # the last row as a whole
    $ git rev-list --count edda3d3..t600-bearer-early-reject eb44827   # the union

Each commit in the set is still counted exactly once by the column, which is what makes the order
in the next list the order that transfers each object once.

Push order is the eight refspecs above, trunk first, leaves last:

    t534-public-bind, t538-tunnel-restart, t541-tunnel-runbook, t549-tunnel-supervisor,
    t552-supervisor-runbook, t557-origin-death, t588-extract-bearer-token,
    t600-bearer-early-reject

The remote, read at 17:05Z:

    $ git ls-remote --heads github | wc -l
    15
    $ git ls-remote --heads github | grep -c 'refs/heads/t600'
    0
    $ git ls-remote --heads github | grep refs/heads/main
    edda3d3ee3c845ee00a4414fb71a355417229707  refs/heads/main

Fifteen heads, none named `t600-bearer-early-reject`, `main` still at edda3d3. Nothing has been
pushed.

## 7. The two commits that land the T621 change

    7474a69  parent 63aa97c  tunnel: supervise the T600 gate on 18000 and make the gate the default target (T621)
    e7cd51b  parent 7474a69  evidence: the gate under the supervisor at 7474a69, killed and restarted (T621)

    $ git diff --stat 7474a69..e7cd51b
     evidence/t621/io_gate_after.txt               |   4 +
     evidence/t621/io_gate_before.txt              |   4 +
     evidence/t621/io_origin_after.txt             |   4 +
     evidence/t621/io_origin_after_right.txt       |   4 +
     evidence/t621/io_origin_before.txt            |   4 +
     evidence/t621/io_origin_before_right.txt      |   4 +
     evidence/t621/probe_gate.py                   | 104 ++++++++++
     evidence/t621/raw_before_defaults.txt         |   4 +
     evidence/t621/raw_env_and_final_state.txt     |  29 +++
     evidence/t621/raw_restart.txt                 | 169 +++++++++++++++
     evidence/t621/raw_restart_run1_superseded.txt | 152 ++++++++++++++
     evidence/t621/run_restart.sh                  | 168 ++++++++++++
     evidence/t621_gate_supervised.md              | 285 ++++++++++++++++++++++++++
     13 files changed, 935 insertions(+)

`7474a69` changes the script and nothing else; `e7cd51b` changes evidence and nothing else. The
worktree's other untracked files (`evidence/t617/`, `evidence/t604/`, `evidence/LANDING_*`,
`evidence/body_limit_audit.md`, `reports/*`, `scripts/land_bearer_set.sh`) belong to other tickets
and were deliberately left out of both commits.

## 8. The ancestry proof

Run in the clean clone of section 4, before this document's commit, where the branch tip is e7cd51b:

    $ git merge-base --is-ancestor e7cd51b t600-bearer-early-reject
    (exit 0)
    $ git merge-base e7cd51b t600-bearer-early-reject
    e7cd51b0d1b7a7ec5bd15ce02be9c868bc2b8b8f
    $ git rev-list --count e7cd51b..t600-bearer-early-reject
    0
    $ git merge-base --is-ancestor 7474a69 e7cd51b
    (exit 0)
    $ git rev-list --count 7474a69..e7cd51b
    1

And after this document's commit, in a fresh clone of the branch taken once the commit exists, so the
tip is above e7cd51b by one rather than level with it. The transcript is
`evidence/t625_ancestry_after.txt`, committed as the child of this document's commit; the commands are:

    $ git clone --no-hardlinks -b t600-bearer-early-reject /home/liskov/work/repos/naijaocr clone2
    $ cd clone2 && git rev-parse HEAD
    $ git merge-base --is-ancestor e7cd51b t600-bearer-early-reject ; echo "exit=$?"
    $ git merge-base --is-ancestor HEAD t600-bearer-early-reject ; echo "exit=$?"
    $ git rev-list --count e7cd51b..t600-bearer-early-reject
    $ git merge-base e7cd51b HEAD

The direction matters: `--is-ancestor e7cd51b t600-bearer-early-reject` asks whether the handoff
target is reachable from the branch's tip, which is the question a deploy approval needs. The reverse
call (`--is-ancestor t600-bearer-early-reject e7cd51b`) exits 1 once this document is committed,
because the tip is above the target; that is an ancestor test answering correctly, not a failure.

## 9. Limits and what the next ticket owns

- `deploy/HOST_RUNBOOK.md` is stale where it describes the tunnel. Section 10.1 and its tables still
  say the tunnel sits in front of `127.0.0.1:8140` and that `EC8A_ORIGIN_PORT` defaults to `8140`
  (lines 637, 678, 890, and the 8140 command at 833). `scripts/tunnel_restart.sh` line 22 still
  defaults `EC8A_ORIGIN_PORT` to `8140`, so a person using that tool instead of the supervisor would
  repoint the tunnel at waitress and take the gate out of the public path. Both are outside this
  ticket's no-other-change rule and are named here so the next runbook ticket has the list.
- The gate has no systemd unit. Restarting it after a host reboot is `scripts/tunnel_supervisor.sh
  start`, and nothing in this repository enables anything at boot; the supervisor is a detached
  child of the shell that ran `start`.
- The supervisor is not linted beyond `bash -n`; `shellcheck` is not installed on this host, and no
  test in the repository covers this script. The evidence is the live run.
- The quick tunnel publishes a new hostname at each incarnation. The URL in this document will be
  dead after the next restart; `/health` through `probe` and the gate's `status` line are the durable
  checks.
- One gate and one waitress on loopback is what was measured. Concurrency, TLS and load for the gate
  itself are T600's subject, not this ticket's.
