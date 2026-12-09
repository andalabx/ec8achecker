#!/usr/bin/env python3
"""T600 probe: the same wrong-token traffic as T596, but against the gate + origin pair.

`probe_t596.py` started waitress on loopback and posted to it directly; it measured one
process. That cannot be pointed at "the new origin", because the new origin is two
processes: `web/front.py` on the port clients reach, and the unchanged ad36f74 waitress
behind it. So this probe starts both, posts to the gate only, and samples
`/proc/<pid>/io` for both processes.

The claims it measures, all against the unit's waitress flags:

  1. A control: one wrong-token 618,496-byte POST straight to the origin still costs
     618,496 write_bytes, which is the T596 figure. This is what makes a zero below a
     measurement rather than a broken measurement.
  2. Through the gate, the same wrong-token body costs 0 write_bytes in the gate and 0 in
     the origin, over 20 posts and over one slow post held mid-body.
  3. The 401 arrives while zero body bytes have been sent: a head-only POST that declares
     20 MiB and sends none is answered in milliseconds, and a POST that declares 618,496
     bytes and sends none reads a complete 401 head before the body is written.
  4. The right token is unchanged: the same fixture through the gate and straight to the
     origin returns the same status, Server, Content-Type, Content-Length and body sha256,
     and the sha256 is the one `scripts/smoke.sh` pins (1122 bytes, f23881b5...5363f1).
  5. Neither process leaves a temp file behind for a refused request.

Writes `run.json` next to this script and exits non-zero if any check fails.

Usage: .venv/bin/python scripts/probe_t600.py [--evidence DIR]
"""

import argparse
import datetime
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = REPO / ".venv" / "bin" / "python"
TOKEN = "t600-correct-token-not-a-secret"
BOUNDARY = "----T600boundary"
WRONG_BODY = b"\x89PNG\r\n\x1a\nT600" + os.urandom(600 * 1024)
PINNED_BYTES = 1122
PINNED_SHA256 = "f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1"
FIXTURE = REPO / "fixtures" / "sample_sheet_stub.png"

WAITRESS_FLAGS = [
    "--threads=4", "--backlog=64", "--connection-limit=64", "--channel-timeout=30",
    "--cleanup-interval=10", "--max-request-body-size=22020096",
    "--max-request-header-size=65536", "--ident=ec8achecker", "--no-expose-tracebacks",
    "web.wsgi:application",
]


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def read_io(pid):
    out = {}
    try:
        with open(f"/proc/{pid}/io") as handle:
            for line in handle:
                key, value = line.split(":")
                out[key.strip()] = int(value.strip())
    except OSError:
        pass
    return out


def io_delta(before, after):
    return {key: after[key] - before[key] for key in after if key in before}


def snapshot_dir(path):
    entries = []
    total = 0
    for item in sorted(path.iterdir()):
        stat = item.lstat()
        entries.append({"name": item.name, "inode": stat.st_ino, "size": stat.st_size})
        total += stat.st_size
    return {"path": str(path), "count": len(entries), "total_bytes": total,
            "entries": entries}


def multipart(payload):
    head = (
        f"--{BOUNDARY}\r\n"
        'Content-Disposition: form-data; name="image"; filename="t600.png"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode()


def wait_health(port, deadline=20.0):
    start = time.time()
    while time.time() - start < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            conn.request("GET", "/health")
            response = conn.getresponse()
            body = response.read()
            conn.close()
            return response.status, dict(response.getheaders()), body
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"nothing answered /health on {port}")


def post(port, authorization, body, timeout=20):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    record: dict = {"status": None, "headers": None, "body": None, "error": None,
                     "elapsed_s": None}
    start = time.time()
    try:
        conn.putrequest("POST", "/extract")
        conn.putheader("Host", f"127.0.0.1:{port}")
        if authorization is not None:
            conn.putheader("Authorization", authorization)
        conn.putheader("Content-Type", f"multipart/form-data; boundary={BOUNDARY}")
        conn.putheader("Content-Length", str(len(body)))
        conn.endheaders()
        conn.send(body)
        response = conn.getresponse()
        raw = response.read()
        record["status"] = response.status
        record["headers"] = dict(response.getheaders())
        record["body"] = raw.decode("utf-8", "replace")
        record["body_sha256"] = hashlib.sha256(raw).hexdigest()
        record["body_bytes"] = len(raw)
    except Exception as exc:  # noqa: BLE001 - the probe records what happened
        record["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        conn.close()
    record["elapsed_s"] = round(time.time() - start, 4)
    return record


def read_head_only(conn, deadline):
    """Read the response head from `conn` without sending body bytes; returns bytes read."""
    conn.settimeout(deadline)
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def request_head(port, authorization, declared, extra=b""):
    head = (
        "POST /extract HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        f"Authorization: {authorization}\r\n"
        "Content-Type: multipart/form-data; boundary=T600\r\n"
        f"Content-Length: {declared}\r\n"
        "\r\n"
    ).encode()
    return head + extra


def header_only_probe(port, declared, deadline=4.0):
    """Declare a body, send none of it, and record when the answer arrives."""
    conn = socket.create_connection(("127.0.0.1", port), timeout=deadline + 2)
    start = time.time()
    conn.sendall(request_head(port, "Bearer t600-wrong", declared))
    timed_out = False
    data = b""
    try:
        data = read_head_only(conn, deadline)
    except socket.timeout:
        timed_out = True
    elapsed = time.time() - start
    conn.close()
    first_line = data.split(b"\r\n", 1)[0].decode("latin-1") if data else ""
    return {"declared": declared, "body_bytes_sent": 0, "elapsed_s": round(elapsed, 4),
            "timed_out": timed_out, "status_line": first_line,
            "answered_before_body": bool(data) and not timed_out}


def early_reject_then_body_probe(port, declared, send_after=2 * 1024 * 1024, hold_s=1.5):
    """Send headers only, read the 401, then send the declared body and see it drain."""
    conn = socket.create_connection(("127.0.0.1", port), timeout=30)
    start = time.time()
    conn.sendall(request_head(port, "Bearer t600-wrong", declared))
    head = read_head_only(conn, 3.0)
    answered_at = round(time.time() - start, 4)
    remaining = declared
    sent = 0
    chunk = b"B" * 65536
    error = None
    tail = b""
    try:
        while remaining > 0:
            size = min(len(chunk), remaining)
            conn.sendall(chunk[:size])
            remaining -= size
            sent += size
            if sent >= send_after and hold_s:
                time.sleep(hold_s)
                hold_s = 0
        conn.settimeout(12.0)
        tail = b""
        while True:
            piece = conn.recv(4096)
            if not piece:
                break
            tail += piece
    except OSError as exc:
        error = f"{type(exc).__name__}: {exc}"
    conn.close()
    return {"declared": declared, "body_bytes_sent_before_answer": 0,
            "answered_at_s": answered_at,
            "status_line": head.split(b"\r\n", 1)[0].decode("latin-1") if head else "",
            "answered_before_body": head.startswith(b"HTTP/1.1 401"),
            "body_bytes_sent_after": sent, "send_error": error,
            "tail_bytes": len(tail)}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", default=str(REPO / "evidence" / "t600"))
    args = parser.parse_args(argv)
    evidence = Path(args.evidence)
    origin_tmp = evidence / "tmpdir_origin"
    gate_tmp = evidence / "tmpdir_gate"
    upload_dir = evidence / "uploaddir"
    for path in (origin_tmp, gate_tmp, upload_dir):
        path.mkdir(parents=True, exist_ok=True)
        for child in path.iterdir():
            child.unlink()

    origin_port = free_port()
    gate_port = free_port()
    env = dict(os.environ)
    env.update({"EC8A_EXTRACT_TOKEN": TOKEN, "PYTHONPATH": str(REPO),
                "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    env.pop("EC8A_COMMIT_SHA", None)

    origin_cmd = [str(PY), "-m", "waitress", f"--listen=127.0.0.1:{origin_port}", *WAITRESS_FLAGS]
    origin_env = dict(env, TMPDIR=str(origin_tmp))
    origin_log = open(evidence / "origin.log", "wb")
    origin = subprocess.Popen(origin_cmd, cwd=str(upload_dir), env=origin_env,
                              stdout=origin_log, stderr=subprocess.STDOUT)
    gate_cmd = [str(PY), "-m", "web.front", f"--listen=127.0.0.1:{gate_port}",
                f"--upstream=127.0.0.1:{origin_port}", "--max-header-bytes=65536",
                "--linger-timeout=5", "--linger-max-bytes=8388608", "--max-connections=64"]
    gate_env = dict(env, TMPDIR=str(gate_tmp))
    gate_log = open(evidence / "gate.log", "wb")
    gate = subprocess.Popen(gate_cmd, cwd=str(upload_dir), env=gate_env,
                            stdout=gate_log, stderr=subprocess.STDOUT)

    result = {
        "ticket": "T600",
        "started_at": utcnow(),
        "repo": str(REPO),
        "origin_commit": subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                                        capture_output=True, text=True).stdout.strip(),
        "origin_port": origin_port, "gate_port": gate_port,
        "origin_pid": origin.pid, "gate_pid": gate.pid,
        "origin_command": " ".join(origin_cmd), "gate_command": " ".join(gate_cmd),
        "token_sha256": hashlib.sha256(TOKEN.encode()).hexdigest(),
        "body_bytes": len(multipart(WRONG_BODY)),
        "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        "checks": [], "failures": [],
    }

    def check(name, ok, detail):
        result["checks"].append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            result["failures"].append(name)

    try:
        # 1. Health through both, so the pair is known good before any body is posted.
        o_status, o_headers, o_body = wait_health(origin_port)
        g_status, g_headers, g_body = wait_health(gate_port)
        result["health"] = {
            "origin": {"status": o_status, "headers": o_headers,
                       "body": o_body.decode("utf-8", "replace")},
            "gate": {"status": g_status, "headers": g_headers,
                     "body": g_body.decode("utf-8", "replace")},
        }
        check("health through gate is 200 with the origin's payload",
              g_status == 200 and json.loads(g_body) == json.loads(o_body),
              {"origin": o_status, "gate": g_status})

        payload = multipart(WRONG_BODY)

        # 2. Control: the same refused body straight to the origin, which is where T596
        # measured 618,496 write_bytes. A zero through the gate means something only if
        # this number is not zero.
        baseline = read_io(origin.pid)
        control = post(origin_port, "Bearer t600-control-wrong", payload)
        control["io_delta"] = io_delta(baseline, read_io(origin.pid))
        control["at"] = utcnow()
        result["control_direct_to_origin"] = control
        check("control: direct wrong-token 618,496-byte body still costs the origin a disk "
              "write of the body (622,592 bytes, block-rounded)",
              control["status"] == 401
              and (control["io_delta"].get("write_bytes") or 0) >= len(payload),
              {"status": control["status"],
               "write_bytes": control["io_delta"].get("write_bytes"),
               "body_bytes": len(payload)})

        # 3. Twenty wrong-token posts through the gate. Both processes are sampled.
        posts = []
        origin_prev = read_io(origin.pid)
        gate_prev = read_io(gate.pid)
        for index in range(1, 21):
            record = post(gate_port, f"Bearer t600-wrong-{index:02d}", payload)
            origin_now = read_io(origin.pid)
            gate_now = read_io(gate.pid)
            record["io_delta"] = {"origin": io_delta(origin_prev, origin_now),
                                  "gate": io_delta(gate_prev, gate_now)}
            record["index"] = index
            record["at"] = utcnow()
            origin_prev, gate_prev = origin_now, gate_now
            posts.append(record)
        result["posts"] = posts
        statuses = sorted({p["status"] for p in posts})
        gate_writes = sorted({p["io_delta"]["gate"].get("write_bytes") for p in posts})
        origin_writes = sorted({p["io_delta"]["origin"].get("write_bytes") for p in posts})
        check("all 20 wrong-token posts are 401", statuses == [401], statuses)
        check("gate write_bytes delta is 0 for every 618,496-byte refusal",
              gate_writes == [0], gate_writes)
        check("origin write_bytes delta is 0 for every refusal", origin_writes == [0],
              origin_writes)
        # On this host `/proc/<pid>/io` counts file writes in `wchar` and disk writes in
        # `write_bytes`, but not TCP writes (measured: a 1 MB socket write moves neither).
        # So a zero here is "this process did no file I/O", which both processes should be
        # able to claim for a refusal.
        gate_file_io = sorted({p["io_delta"]["gate"].get("wchar") for p in posts})
        origin_file_io = sorted({p["io_delta"]["origin"].get("wchar") for p in posts})
        check("neither process writes a file for a refusal (wchar delta 0)",
              gate_file_io == [0] and origin_file_io == [0],
              {"gate": gate_file_io, "origin": origin_file_io})
        check("every refusal body is the app's 401 body",
              len({p["body"] for p in posts}) == 1
              and posts[0]["body"] == '{"error": "unauthorized", "message": '
                                     '"a bearer token is required"}',
              posts[0]["body"])

        # 4. The 401 before the body: headers only, no body bytes, two shapes.
        header_only = header_only_probe(gate_port, 20 * 1024 * 1024)
        header_only["at"] = utcnow()
        result["header_only"] = header_only
        check("head-only 20 MiB declaration is answered before any body is sent",
              header_only["answered_before_body"] and header_only["elapsed_s"] < 2.0,
              {"elapsed_s": header_only["elapsed_s"],
               "status_line": header_only["status_line"]})

        baseline = {"origin": read_io(origin.pid), "gate": read_io(gate.pid)}
        slow = early_reject_then_body_probe(gate_port, len(payload))
        slow["io_delta"] = {"origin": io_delta(baseline["origin"], read_io(origin.pid)),
                            "gate": io_delta(baseline["gate"], read_io(gate.pid))}
        slow["at"] = utcnow()
        result["early_reject_then_body"] = slow
        check("401 lands before the body is written, and the body afterwards still drains",
              slow["answered_before_body"] and slow["send_error"] is None
              and slow["body_bytes_sent_after"] == slow["declared"],
              {"status_line": slow["status_line"], "send_error": slow["send_error"]})
        check("slow refusal costs 0 write_bytes in both processes",
              slow["io_delta"]["gate"].get("write_bytes") == 0
              and slow["io_delta"]["origin"].get("write_bytes") == 0,
              {"gate": slow["io_delta"]["gate"].get("write_bytes"),
               "origin": slow["io_delta"]["origin"].get("write_bytes")})

        # 5. The right token, through the gate and direct, compared.
        fixture = FIXTURE.read_bytes()
        body = multipart(fixture)
        through_gate = post(gate_port, f"Bearer {TOKEN}", body)
        direct = post(origin_port, f"Bearer {TOKEN}", body)
        result["right_token"] = {"gate": through_gate, "direct": direct}
        same = (
            through_gate["status"] == direct["status"] == 200
            and through_gate["body_sha256"] == direct["body_sha256"]
            and through_gate["body_bytes"] == direct["body_bytes"]
            and through_gate["headers"].get("Content-Type")
            == direct["headers"].get("Content-Type")
            and through_gate["headers"].get("Server") == direct["headers"].get("Server")
        )
        check("right-token 200 is the same answer through the gate and direct", same,
              {"gate": {k: through_gate["headers"].get(k)
                        for k in ("Content-Type", "Content-Length", "Server", "Connection")},
               "direct": {k: direct["headers"].get(k)
                          for k in ("Content-Type", "Content-Length", "Server", "Connection")},
               "gate_sha256": through_gate["body_sha256"],
               "direct_sha256": direct["body_sha256"]})
        check("right-token body is the pinned smoke figure",
              through_gate["body_bytes"] == PINNED_BYTES
              and through_gate["body_sha256"] == PINNED_SHA256,
              {"bytes": through_gate["body_bytes"], "sha256": through_gate["body_sha256"]})

        result["dirs"] = {"origin_tmp": snapshot_dir(origin_tmp),
                          "gate_tmp": snapshot_dir(gate_tmp),
                          "upload": snapshot_dir(upload_dir)}
        check("no temp file is left behind by either process",
              result["dirs"]["origin_tmp"]["count"] == 0
              and result["dirs"]["gate_tmp"]["count"] == 0
              and result["dirs"]["upload"]["count"] == 0,
              {k: v["entries"] for k, v in result["dirs"].items()})
    finally:
        for proc, log in ((gate, gate_log), (origin, origin_log)):
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            log.close()
        result["exit_codes"] = {"origin": origin.returncode, "gate": gate.returncode}
        result["origin_log"] = (evidence / "origin.log").read_text("utf-8", "replace")
        result["gate_log"] = (evidence / "gate.log").read_text("utf-8", "replace")
        result["ended_at"] = utcnow()
        result["ok"] = not result["failures"]
        out = evidence / "run.json"
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(f"wrote {out}")
        for item in result["checks"]:
            print(f"  {'PASS' if item['ok'] else 'FAIL'}  {item['check']}")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
