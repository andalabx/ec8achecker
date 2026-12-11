# T600 live path: the public tunnel served waitress on 8140, and now serves the gate on 18000

Date: 9 December 2026, WAT (UTC+01:00).
Ticket: T617 (engineering).
Repo: /home/liskov/work/repos/naijaocr, HEAD `3cafe4a57d2c36d024529f49858badf8e15a8e17` (the T600 gate).
Host: vmi3125414, Linux 6.8.0-147-generic, cloudflared 2026.12.0, CPython 3.12.3.
Raw transcripts: `evidence/t617/probe1_origin.txt`, `evidence/t617/probe2_gate.txt`,
`evidence/t617/gate_loopback.txt`, `evidence/t617/proxy_buffering.txt`.

## Result

The running public tunnel targeted `127.0.0.1:8140`, which is waitress, so the T600 gate was not in
the public path. A wrong-token POST over the public URL came back 401 only after waitress had
buffered the body: the origin's `write_bytes` moved by exactly 618,496, the T596 temp-file spool,
and a headers-only request produced no answer at all. The tunnel now targets the gate on
`127.0.0.1:18000`. The same wrong-token body is refused in 0.13 to 0.17 seconds with the gate's
`write_bytes` at zero and every origin counter unchanged, while the same request with the right
token does move those counters. The gate is therefore the process that answers, and the origin
never sees the rejected request.

## 1. The tunnel as found

    $ ps -o pid,lstart,cmd -p 2674696
    2674696 Tue Dec  9 15:07:44 2026 /tmp/cloudflared tunnel --url http://127.0.0.1:8140 --no-autoupdate --protocol http2 --loglevel info

    $ cat reports/tunnel_url.txt
    https://winston-newton-baptist-timeline.trycloudflare.com

    $ tr '\0' ' ' < /proc/2674642/cmdline
    /home/liskov/work/repos/naijaocr/.venv/bin/python -m waitress --listen=127.0.0.1:8140
        --threads=4 --ident=ec8achecker --no-expose-tracebacks web.wsgi:application
    $ readlink /proc/2674642/cwd
    /home/liskov/work/t598-bearer

The target port was 8140 and the process behind it was waitress. The served tree,
`/home/liskov/work/t598-bearer` at `ad36f741a3d21856d3553f755e50cfd6acf64060`, does not contain
`web/front.py` at all, so the gate could not have been behind that port.

## 2. Probe 1, wrong token over the public URL to 8140

One wrong-token `POST /extract` with a 618,496-byte multipart body, then one headers-only request
that declared 8 MiB and sent none. Origin pid 2674642, sampled before and after each.

    origin /proc/2674642/io BEFORE
    rchar: 3676121  wchar: 99139   read_bytes: 638976  write_bytes: 126976

    A. wrong token, full 618,496-byte body
    elapsed=0.318s response_bytes=362
    HTTP/1.1 401 Unauthorized
    Content-Type: application/json
    Content-Length: 66
    Connection: close
    CF-Ray: a67544a4af3826a4-LHR
    Server: cloudflare
    WWW-Authenticate: Bearer realm="/extract"
    BODY 66 bytes '{"error": "unauthorized", "message": "a bearer token is required"}'

    origin /proc/2674642/io AFTER A
    rchar: 3676122  wchar: 717636  read_bytes: 1150976  write_bytes: 745472

    B. wrong token, headers only, declares 8 MiB, sends none, 10 s wait
    elapsed=15.105s response_bytes=0
    STATUS none (no response inside the client's wait)

`write_bytes` moved by 618,496 and `read_bytes` by 512,000: waitress spooled the body to a temp file
before it called the app. That is the same figure T596 measured for the origin, and it is the
opposite of the gate's behaviour. In B, the headers alone produced nothing, because waitress waits
for the declared body before the WSGI app runs. The 401 in A came from the origin at 8140, not from
the gate.

## 3. The change

The gate was started from the repo at HEAD, with the token read from the file the origin already
used, and then the tunnel was re-pointed at it.

    $ . /home/liskov/.config/ec8achecker/extract-token   # EC8A_EXTRACT_TOKEN, 0600, sha256 cc4498...
    $ .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    gate argv:   .venv/bin/python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    $ curl -s http://127.0.0.1:18000/health
    {"commit": "ad36f741a3d21856d3553f755e50cfd6acf64060", "max_part_header_bytes": 65536,
     "max_upload_bytes": 20971520, "status": "ok"}

    $ EC8A_ORIGIN_PORT=18000 EC8A_ORIGIN_SUPERVISE=0 \
      EC8A_EXPECT_COMMIT=ad36f741a3d21856d3553f755e50cfd6acf64060 \
      scripts/tunnel_supervisor.sh start
    2026-12-09T16:11:39Z incarnation 2: starting cloudflared:
        /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2
    2026-12-09T16:11:44Z incarnation 2: url https://ours-street-performs-wayne.trycloudflare.com

The tunnel command line now carries 18000:

    /tmp/cloudflared tunnel --url http://127.0.0.1:18000 --no-autoupdate --protocol http2 --loglevel info

Old URL `https://winston-newton-baptist-timeline.trycloudflare.com` answers 530 now, because the
cloudflared process behind it was replaced. New URL
`https://ours-street-performs-wayne.trycloudflare.com`. No DNS record was created, edited or deleted.
`cloudflared tunnel --url` is a quick tunnel, so the hostname changes at every incarnation and
Cloudflare assigns it. Both names are recorded in `reports/tunnel_url.prev.txt` and
`reports/tunnel_url.txt`.

Two things went wrong during the restart and are part of the record.

The first `start` refused: `another supervisor holds reports/tunnel_supervisor.lock`. The holder was
the old waitress, pid 2674642, which had inherited the supervisor's flock descriptor and outlived
`tunnel_supervisor.sh stop`. That is the same orphan described in T598. The origin was restarted
with the argv and environment captured from `/proc/2674642` (token, `EC8A_SERVE_DIR`,
`EC8A_EXPECT_COMMIT`, cwd), which released the lock. New origin pid 2809567, same tree, same commit.

The first cloudflared incarnation then failed with `quick tunnel provisioning failed with status 429:
[10000] Tunnelstore request failed`, and the supervisor restarted it three seconds later. Incarnation
2 is the live one.

## 4. Probe 2, wrong token over the public URL to the gate

Same request, same body size, three runs, plus the right-token control.

    GET /health -> 200 {"commit": "ad36f741...", ...}
    tunnel argv: /tmp/cloudflared tunnel --url http://127.0.0.1:18000 ...
    gate pid 2814440, origin pid 2809567

    gate   io BEFORE: rchar: 3684949  wchar: 625   write_bytes: 0
    origin io BEFORE: rchar: 3911035  wchar: 7639  write_bytes: 16384

    A. wrong token, 618,496-byte body, three runs
    elapsed=0.145s 401  body 66 bytes
    elapsed=0.171s 401  body 66 bytes
    elapsed=0.131s 401  body 66 bytes

    gate   io AFTER A: rchar: 3684949  wchar: 625   write_bytes: 0
    origin io AFTER A: rchar: 3911035  wchar: 7639  write_bytes: 16384

    C. right token, fixtures/sample_sheet_stub.png
    status=200 time=0.108s bytes=1122

    gate   io AFTER C: rchar: 3684949  wchar: 625   write_bytes: 0
    origin io AFTER C: rchar: 3919284  wchar: 14653 write_bytes: 24576

The origin counters are flat across A and they move across C (rchar +8,249, wchar +7,014,
write_bytes +8,192). That control is what makes the flat numbers in A mean something: the request
with the right token reached waitress through the same tunnel and gate, and the request with the
wrong token left no mark on the origin at all. The gate itself wrote nothing to disk in either case,
and it answers in the same 66-byte body and three headers as the app, which is the gate's design
point from T600.

A note on "no waitress entry": waitress 3.0.2 logs only `INFO:waitress:Serving on ...` and has no
per-request access line, so the waitress log cannot show or deny an entry for one request. The
evidence used here is the origin's `/proc/<pid>/io` counters, the same method T596 and T600 used
against the same 618,496-byte body, with the right-token request as the control.

## 5. What the public path cannot show

The literal T600 claim is that the gate writes its 401 before it reads a byte of the body. That
cannot be observed from outside, because the proxy hop holds the request until the body is complete.
Measured in `evidence/t617/proxy_buffering.txt`: a headers-only request declaring 8 MiB and a
chunked request with one 1 KiB chunk and no terminal chunk both produced no response in 15 seconds,
and while they were pending `ss -tn` showed zero connections to 127.0.0.1:18000 and zero to
127.0.0.1:8140. The client's bytes were sitting in the Cloudflare or cloudflared layer, not in the
gate.

The same headers-only request straight at the gate on loopback, no proxy hop, is refused in 0.003 s
with 0 body bytes sent and no origin I/O (`evidence/t617/gate_loopback.txt`, 0.006 s for the full
618,496-byte body with gate and origin `write_bytes` unchanged). So the property is real and it is
provable, but on loopback, not over the public hostname. Over the public URL the observable fact is
the one that matters operationally: the origin is not in the path of a rejected request.

## 6. State after this ticket

    supervisor   2809740   EC8A_ORIGIN_PORT=18000, EC8A_ORIGIN_SUPERVISE=0
    cloudflared  2809885   tunnel --url http://127.0.0.1:18000, incarnation 2
    URL          https://ours-street-performs-wayne.trycloudflare.com
    gate         2814440   python -m web.front --listen=127.0.0.1:18000 --upstream=127.0.0.1:8140
    origin       2809567   waitress --listen=127.0.0.1:8140, tree /home/liskov/work/t598-bearer,
                           commit ad36f741a3d21856d3553f755e50cfd6acf64060

Verified: `/health` is 200 on the gate, on the origin and on the public URL, all reporting
`ad36f741`; a wrong-token `POST /extract` is refused by the gate with no origin I/O; the right token
still returns the 1122-byte fixture result through the public URL.

Left, and worth a ticket: the gate is a hand-started process with no supervisor, so nothing restarts
it, and the supervisor's watchdog only logs when the gate stops answering. Any later
`scripts/tunnel_supervisor.sh start` or `restart` without `EC8A_ORIGIN_PORT=18000` and
`EC8A_ORIGIN_SUPERVISE=0` re-points the tunnel at 8140 and silently removes the gate from the public
path again; `status` without the same two variables also reports `supervise 1` and a stale origin
pid. The two-process deploy in `evidence/BEARER_EARLY_REJECT.md` is still only a comment in the unit
file.
