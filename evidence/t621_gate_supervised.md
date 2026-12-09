# T621: the T600 gate is under the tunnel supervisor on 18000, and a plain restart brings it back

Date: 9 December 2026, WAT (UTC+01:00).
Ticket: T621 (engineering).
Repo: `/home/liskov/work/repos/naijaocr`, HEAD `63aa97c371bdcb058135d0eb459d5da713bad26c`.
Host: vmi3125414, Linux 6.8.0-147-generic, cloudflared 2026.12.0, CPython 3.12.3.
Changed: `scripts/tunnel_supervisor.sh` only.
Raw transcripts: `evidence/t621/raw_restart.txt` (the run below, in order),
`evidence/t621/raw_before_defaults.txt` (the old defaults from git),
`evidence/t621/raw_env_and_final_state.txt` (the state left behind),
`evidence/t621/io_*.txt` (the `/proc/<pid>/io` snapshots), plus the probe and driver
(`evidence/t621/probe_gate.py`, `evidence/t621/run_restart.sh`).

## Result

`scripts/tunnel_supervisor.sh` now defaults to the gate: `EC8A_ORIGIN_PORT=18000`,
`EC8A_ORIGIN_SUPERVISE=0`, and a new `EC8A_GATE_SUPERVISE=1` that makes the supervisor start,
watch and stop `web.front` itself in front of `127.0.0.1:8140`. A plain `start`, `restart` and
`status` with no variable set kept the tunnel on `127.0.0.1:18000` in every run below.

The proof the ticket asked for ran as one sequence with `EC8A_ORIGIN_PORT` and
`EC8A_ORIGIN_SUPERVISE` stripped from the environment. The gate was killed. A plain `restart`
started a new gate (pid 2850766) and a tunnel targeting 18000, and `/health` answered 200 with the
commit the origin serves. A wrong-token 618,496-byte `POST /extract` at the gate was answered 401 in
0.003 s with the gate's and the origin's `/proc/<pid>/io` counters all at +0; the same body with the
right token reached the origin and moved the origin's counters by +1,236,856 `rchar` and +1,236,992
`write_bytes`. Plain `status` reports `supervise 0` with the live gate pid.

## 1. What the defaults said before

At HEAD the two values that T617 identified as the trap were the script's defaults:

    $ git show HEAD:scripts/tunnel_supervisor.sh | grep -nE 'EC8A_ORIGIN_PORT:-|EC8A_ORIGIN_SUPERVISE:-'
    61:ORIGIN_PORT=${EC8A_ORIGIN_PORT:-8140}
    66:ORIGIN_SUPERVISE=${EC8A_ORIGIN_SUPERVISE:-1}

So a plain `status` read the waitress port, and the status line named waitress rather than the
gate. Before the edit, with both variables unset, the origin line of `scripts/tunnel_supervisor.sh
status` was:

    2026-12-09T16:42:17Z origin 127.0.0.1:8140 http 200, waitress pid 2674642 not running, supervise 1

The live supervisor at that moment had been hand-started with the two variables
(`EC8A_ORIGIN_SUPERVISE=0 EC8A_ORIGIN_PORT=18000` in `/proc/2809740/environ`), and the gate
(pid 2814440) was still the hand-started process T617 left. Neither fact survived a plain command.

## 2. The change

`scripts/tunnel_supervisor.sh`, one file, +265/-31 lines.

Defaults (the lines that carry the ticket):

    ORIGIN_PORT=${EC8A_ORIGIN_PORT:-18000}
    UPSTREAM_PORT=${EC8A_UPSTREAM_PORT:-8140}
    ORIGIN_SUPERVISE=${EC8A_ORIGIN_SUPERVISE:-0}
    GATE_SUPERVISE=${EC8A_GATE_SUPERVISE:-1}
    TOKEN_FILE=${EC8A_TOKEN_FILE:-/home/liskov/.config/ec8achecker/extract-token}

`EC8A_ORIGIN_SUPERVISE=0` is not a way of saying "check only". With the gate in front, waitress is
not the process the tunnel reaches, and starting waitress on `$EC8A_ORIGIN_PORT` would put it on
the gate's port. The supervisor therefore owns the gate instead:

- `start_gate` starts `$PYTHON -m web.front --listen=127.0.0.1:$ORIGIN_PORT
  --upstream=127.0.0.1:$UPSTREAM_PORT` from the repo root, under a `flock` (`reports/tunnel_gate.lock`)
  so the watchdog and the tunnel-restart path cannot race for the port, records the pid in
  `reports/tunnel_gate.pid`, and waits for `/health` 200 before the tunnel is launched.
- The token comes from `EC8A_EXTRACT_TOKEN`, or from `$EC8A_TOKEN_FILE` (0600) when the variable
  is unset. It is passed in the child's environment, never on a command line, and never printed.
- `gate_pid` returns the pid from the pid file, or finds the live `web.front` for that port in
  `/proc`, so `status` and `stop` still name a gate the supervisor did not launch (the T617
  process) instead of reporting none.
- `gate_watch` polls `/health` every `EC8A_ORIGIN_CHECK` seconds and restarts the gate after
  `EC8A_ORIGIN_FAILS` misses. It never touches cloudflared, so the URL survives a gate restart.
- `stop` now TERMs the gate and waits for the pid to go, before the next `start` tries to bind.
- `ensure_front` is the one place that decides what answers `$ORIGIN_PORT` at startup, after a
  cloudflared restart, and from the watchdog, so those three paths cannot disagree.
- `status` prints the gate pid and its state, the `supervise` flag, and the upstream's `/health`
  code and waitress pid, which it finds in `/proc` when `reports/tunnel_origin.pid` is stale.
- `EC8A_ORIGIN_SUPERVISE=1` still starts and watches waitress on `$EC8A_ORIGIN_PORT`, for a host
  with no gate in front. Both supervisors off keeps the old check-only behaviour and refuses to
  start a tunnel over a dead port.

## 3. Kill the gate

Plain status and the process table immediately before the kill:

    2026-12-09T16:49:08Z origin 127.0.0.1:18000 http 200, gate pid 2847627 running, supervise 0, gate supervise 1
    2026-12-09T16:49:09Z upstream 127.0.0.1:8140 http 200, waitress pid 2809567 running (not supervised)
    gate pid  2847627: .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    gate cwd  /home/liskov/work/repos/naijaocr

    ## 2. kill the gate: kill -TERM 2847627
    pid 2847627 gone
    gate 127.0.0.1:18000/health http 000 (000 = nothing listening)

The supervisor running at that moment (pid 2847595) was from the same patched file but had been
started before the kill, and its watchdog caught the first miss as expected
(`gate watchdog: 127.0.0.1:18000 http 000, miss 1 of 2`). The restart below replaced it before the
second miss; section 9 tests the watchdog on its own.

## 4. Plain restart, with no EC8A_ORIGIN_PORT and no EC8A_ORIGIN_SUPERVISE

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE -u EC8A_EXPECT_COMMIT scripts/tunnel_supervisor.sh restart
    2026-12-09T16:49:15Z TERM to supervisor pid 2847595
    2026-12-09T16:49:16Z supervisor pid 2847595 gone after 1s, exit status 0
    2026-12-09T16:49:16Z no live gate: no pid in reports/tunnel_gate.pid and no web.front on 127.0.0.1:18000
    2026-12-09T16:49:16Z supervisor pid 2850727 recorded in reports/tunnel_supervisor.pid
    2026-12-09T16:49:21Z tunnel url https://learning-powder-transition-requesting.trycloudflare.com recorded in reports/tunnel_url.txt
    2026-12-09T16:49:21Z cloudflared pid 2850790 recorded in reports/tunnel.pid
    plain restart attempts used: 1

What that restart started, from the supervisor log:

    2026-12-09T16:49:16Z gate 127.0.0.1:18000 answered http 000; starting web.front in front of 127.0.0.1:8140 (EC8A_GATE_SUPERVISE=1)
    2026-12-09T16:49:16Z gate: starting: /home/liskov/work/repos/naijaocr/.venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140 (cwd /home/liskov/work/repos/naijaocr)
    2026-12-09T16:49:16Z gate: web.front pid 2850766, log reports/tunnel_gate.log
    2026-12-09T16:49:17Z gate: pid 2850766 answering 200 on 127.0.0.1:18000, forwarding to 127.0.0.1:8140
    2026-12-09T16:49:17Z gate watchdog pid 2850784 started (web.front on 127.0.0.1:18000)
    2026-12-09T16:49:17Z incarnation 1: starting cloudflared: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2

Processes and listeners after it:

    gate pid   2850766 (was 2847627): .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    tunnel pid 2850790: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2 --loglevel info
    url        https://learning-powder-transition-requesting.trycloudflare.com
    LISTEN 127.0.0.1:8140   users:(("python",pid=2809567,fd=6))     waitress, the upstream
    LISTEN 127.0.0.1:18000  users:(("python",pid=2850766,fd=3))     the gate

`/health` on the gate:

    $ curl -s http://127.0.0.1:18000/health
    {"commit": "ad36f741a3d21856d3553f755e50cfd6acf64060", "max_part_header_bytes": 65536, "max_upload_bytes": 20971520, "status": "ok"}
    gate 127.0.0.1:18000/health http 200

## 5. Wrong-token POST /extract, gate and origin counters around it

One request, 618,496-byte multipart body, `Authorization: Bearer t621-wrong-token`, straight at
127.0.0.1:18000. Counters read from `/proc/<pid>/io` immediately before and after.

    origin before  rchar: 5164700  wchar: 1258834  read_bytes: 86016   write_bytes: 1269760
    gate   before  rchar: 3414113  wchar: 61       read_bytes: 0       write_bytes: 8192

    token=wrong port=18000 body_bytes=618496
    elapsed=0.003s response_bytes=209
    HTTP/1.1 401 Unauthorized
    Content-Type: application/json
    Content-Length: 66
    WWW-Authenticate: Bearer realm="/extract"
    Connection: close
    BODY 66 bytes '{"error": "unauthorized", "message": "a bearer token is required"}'

    origin after   rchar: 5164700  wchar: 1258834  read_bytes: 86016   write_bytes: 1269760
    gate   after   rchar: 3414113  wchar: 61       read_bytes: 0       write_bytes: 8192

    origin rchar +0  wchar +0  read_bytes +0  write_bytes +0
    gate   rchar +0  wchar +0  read_bytes +0  write_bytes +0
    PASS origin counters unchanged

Neither process read or wrote a byte: the gate refuses from the headers, and the origin never sees
the request. Compare T617's measurement of the same body reaching waitress directly, where the
origin's `write_bytes` moved by 618,496.

## 6. Right-token control

The same body with `EC8A_EXTRACT_TOKEN` from the origin's own token file, so the 401 above is the
gate's decision and not a broken path:

    token=right port=18000 body_bytes=618496
    elapsed=0.021s response_bytes=305
    HTTP/1.1 415 Unsupported Media Type
    Server: ec8achecker
    BODY 136 bytes '{"error": "image_unreadable", "message": "image header cannot be parsed: not a PNG IHDR or JPEG SOFn header in the first 1048576 bytes"}'

    origin before  rchar: 5164700  wchar: 1258834  read_bytes: 86016  write_bytes: 1269760
    origin after   rchar: 6401556  wchar: 2495690  read_bytes: 86016  write_bytes: 2506752
    origin rchar +1236856  wchar +1236856  read_bytes +0  write_bytes +1236992
    PASS the right token reached the origin

The 415 is the origin's answer to 618,496 NUL bytes with no PNG or JPEG header in them; the point is
that waitress, not the gate, read and buffered the body. That is the origin's behaviour unchanged by
this ticket.

## 7. Plain status

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE scripts/tunnel_supervisor.sh status
    2026-12-09T16:49:22Z supervisor pid 2850727 running
    2026-12-09T16:49:22Z cloudflared pid 2850790 running
    2026-12-09T16:49:22Z url    https://learning-powder-transition-requesting.trycloudflare.com
    2026-12-09T16:49:22Z origin 127.0.0.1:18000 http 200, gate pid 2850766 running, supervise 0, gate supervise 1
    2026-12-09T16:49:23Z upstream 127.0.0.1:8140 http 200, waitress pid 2809567 running (not supervised)
    2026-12-09T16:49:23Z last   1	2847656	https://congratulations-experimental-closure-geo.trycloudflare.com	2026-12-09T16:48:30Z	2026-12-09T16:49:15Z	143	terminated by signal 15; cloudflared log: 2026-12-09T16:49:15Z INF Initiating graceful shutdown due to signal terminated ...

`supervise 0` is the waitress flag the ticket asked for, and the gate pid on that line is the pid
that was answering `/health` when it was printed.

## 8. Plain stop, then plain start

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE scripts/tunnel_supervisor.sh stop
    2026-12-09T16:49:24Z gate: TERM to web.front pid 2850766 (stop)
    2026-12-09T16:49:25Z gate: web.front pid 2850766 gone
    2026-12-09T16:49:25Z gate pid 2850766 gone
    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE scripts/tunnel_supervisor.sh start
    2026-12-09T16:49:30Z tunnel url https://whatever-township-thousands-contains.trycloudflare.com recorded in reports/tunnel_url.txt
    2026-12-09T16:49:30Z cloudflared pid 2851635 recorded in reports/tunnel.pid
    plain start attempts used: 1
    gate pid after plain start: 2851602: .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    tunnel pid after plain start: 2851635: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2 --loglevel info
    gate 127.0.0.1:18000/health http 200

Plain `status` after that start printed the same shape:
`origin 127.0.0.1:18000 http 200, gate pid 2851602 running, supervise 0, gate supervise 1`.

## 9. The watchdog on its own

The gate was killed again with no command run afterwards, to show the supervisor owns it, not just
the `start` path:

    kill -TERM 2851602
    gate 127.0.0.1:18000/health http 000 right after the kill
    seconds waited: 10
    gate pid now 2852437 (was 2851602)
    2026-12-09T16:49:41Z gate watchdog: 127.0.0.1:18000 http 000, miss 2 of 2
    2026-12-09T16:49:41Z gate watchdog: gate pid 2851602 is not answering while cloudflared is up (the URL serves 502); restarting the gate
    2026-12-09T16:49:41Z gate: web.front pid 2852437, log reports/tunnel_gate.log
    2026-12-09T16:49:41Z gate: pid 2852437 answering 200 on 127.0.0.1:18000, forwarding to 127.0.0.1:8140
    gate 127.0.0.1:18000/health http 200
    tunnel pid 2851635 unchanged: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 ...
    url https://whatever-township-thousands-contains.trycloudflare.com

## 10. State left behind

    supervisor pid 2851576: bash /home/liskov/work/repos/naijaocr/scripts/tunnel_supervisor.sh run
    EC8A_ORIGIN_PORT entries in /proc/2851576/environ: 0
    EC8A_ORIGIN_SUPERVISE entries: 0
    its child gate: .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    its child cloudflared: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2 --loglevel info
    LISTEN 127.0.0.1:8140   python pid 2809567   waitress
    LISTEN 127.0.0.1:18000  python pid 2852437   web.front
    gate 127.0.0.1:18000/health http 200
    https://earned-mystery-handbags-string.trycloudflare.com/health http 200 via 104.16.230.132

    $ env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE scripts/tunnel_supervisor.sh status
    2026-12-09T16:54:27Z supervisor pid 2851576 running
    2026-12-09T16:54:27Z cloudflared pid 2855779 running
    2026-12-09T16:54:27Z url    https://earned-mystery-handbags-string.trycloudflare.com
    2026-12-09T16:54:27Z origin 127.0.0.1:18000 http 200, gate pid 2852437 running, supervise 0, gate supervise 1
    2026-12-09T16:54:28Z upstream 127.0.0.1:8140 http 200, waitress pid 2809567 running (not supervised)
    2026-12-09T16:54:28Z last   2	2855665	none	2026-12-09T16:52:09Z	2026-12-09T16:52:12Z	1	exited before publishing a URL, exited with status 1; cloudflared log: quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed

The gate pid is the one the watchdog started in section 9; nothing restarted it afterwards. The
cloudflared pid belongs to the incarnation started at 16:52, after I killed the 16:49 one to
re-check the public leg (see the notes). The supervisor's environment has neither variable, so the
18000 target is coming from the script.

## Notes and limits

- `bash -n scripts/tunnel_supervisor.sh` passes. `shellcheck` is not installed on this host, so the
  script was not linted beyond that. No test in the repository covers this script, so the evidence
  here is the live run, not a suite.
- The quick tunnel publishes a new hostname at every incarnation, as it did before this ticket. No
  DNS record and no Cloudflare account is involved, and no other repository file changed:
  `git status --short` lists `M scripts/tunnel_supervisor.sh` and untracked evidence and state
  files only.
- Cloudflare rate-limits quick-tunnel creation with 429. The first attempt after the edit
  (`evidence/t621/raw_restart_run1_superseded.txt`) lost three incarnations in a row to 429 and the
  supervisor exited 2 with the gate still up; a plain `start` then adopted that gate and published.
  The driver retries a failed `start`/`restart` after 30 s for that reason, and both runs reported
  `attempts used: 1` except that first one.
- The wrong-token refusal is measured on the loopback address, not over the public hostname, because
  T617 showed the Cloudflare hop buffers a request before it forwards a byte: the gate's header-time
  refusal cannot be observed from outside, and the public 401 in T617 arrived only after waitress
  had spooled the body. Section 5 measures the process that answers.
- The public leg was checked after the loopback proof. The hostname published at 16:49 answered 530
  at the edge and did not resolve through DoH for about four minutes, so cloudflared was killed and
  the supervisor replaced it; the 16:52 hostname
  (`https://earned-mystery-handbags-string.trycloudflare.com`) answers 200 on `/health` through
  104.16.230.132. This host's resolver had cached the negative answer for the first hostname, which
  is why the public check uses `--doh-url` and why a plain `curl` from this host reports a name
  error while the URL works.
- Cloudflare's account-less quick tunnels answered 429 on creation repeatedly during this window,
  and a fresh hostname's DNS record lagged. Both are upstream of this script.
- `deploy/HOST_RUNBOOK.md` still documents `EC8A_ORIGIN_PORT` as 8140 and the status line as
  "origin pid". The ticket's no-other-change rule is why it was not edited; that text is now stale.
- `scripts/tunnel_restart.sh` (T538) is a separate start/stop tool and still defaults to 8140, so a
  person using it would repoint the tunnel at waitress. It is outside this ticket and unchanged.
