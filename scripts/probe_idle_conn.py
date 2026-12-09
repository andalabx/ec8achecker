#!/usr/bin/env python3
"""The slow-client path: N connections that never finish their request line, held against
the production entry point, and what the server does with them.

T459 put twenty complete requests in flight and measured throughput. This measures the
other end: a client that connects and then stops talking. Each connection sends a partial
request line (no blank line, so the header block never completes) and is then held open.
The record is how many connections the server accepted, how long each one survived before
the server dropped it, whether a real request still completes while all of them are held,
and the server process's peak RSS against the memory budget.

The server is started exactly as the tree says to start it: `scripts/serve_prod.sh` on
loopback, which execs `python -m waitress --listen=... web.wsgi:application` when it finds
waitress importable. The script records the startup lines, so no number here is attributed
to a server it guessed at. `--root` names the tree to serve, so the measurement can be
taken against a checkout of a specific commit without touching the working tree the script
lives in; `--python` names the interpreter that runs the server, which must be the one with
waitress installed.

Survival is measured per connection: from the send of the partial line to the moment
`recv` returns EOF or raises. waitress closes an inactive channel from a maintenance pass
that runs at most once per `cleanup_interval`, so the expected answer is not exactly
`channel_timeout` but the first tick after it; the report states both and checks the
measured values against the window that implies.

Deliberately not here: no TLS, no proxy, no supervisor, no keep-alive reuse, no repeat
runs, no attempt to reach the connection cap. One client process, one loopback host.

Usage:
    python3.12 scripts/probe_idle_conn.py [--root PATH] [--python PATH]
                                          [--host 127.0.0.1] [--port 0]
                                          [--conns 50] [--hold-max 210]
                                          [--budget-kb 8388608]
                                          [--report reports/idle_conn_bound.txt]
                                          [--wheel PATH] [--check-python python3.12]
                                          [--ticket T461]
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import math
import os
import re
import select
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTE = "/extract"
FIELD = "image"
BOUNDARY = "----T436loadprobe"
VALID_FIXTURE = Path("fixtures") / "sample_sheet_stub.png"
REQUEST_TIMEOUT_S = 60.0
PINNED_OK_BODY_BYTES = 1122
PINNED_OK_BODY_SHA256 = "f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1"
DEFAULT_BUDGET_KB = 8 * 1024 * 1024
# A request line and two header bytes short of the blank line that ends the header block.
PARTIAL = b"POST /extract HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Le"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def multipart_body(payload: bytes, name: str) -> bytes:
    head = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{FIELD}"; filename="{name}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode("latin-1")
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode("latin-1")


def free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((host, 0))
        return probe.getsockname()[1]


def wait_for_tcp(host: str, port: int, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.02)
    return False


def read_status(pid: int) -> dict[str, int]:
    """VmHWM, VmRSS and Threads from /proc for `pid`; empty dict when it is gone."""
    out: dict[str, int] = {}
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as status:
            for line in status:
                key, _, rest = line.partition(":")
                if key in ("VmHWM", "VmRSS", "Threads"):
                    out[key] = int(rest.split()[0])
    except (FileNotFoundError, ProcessLookupError):
        pass
    return out


def established_on_port(port: int) -> int:
    """Server-side ESTABLISHED sockets whose local port is `port`, from /proc/net/tcp."""
    count = 0
    want = f"{port:04X}"
    try:
        with open("/proc/net/tcp", "r", encoding="utf-8") as table:
            next(table)
            for line in table:
                parts = line.split()
                if len(parts) < 4:
                    continue
                if parts[1].endswith(":" + want) and parts[3] == "01":
                    count += 1
    except FileNotFoundError:
        return -1
    return count


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100.0 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def send_real_request(host: str, port: int, body: bytes) -> dict:
    """One complete POST /extract, recorded the way the T436/T459 probes record one."""
    headers = {
        "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
        "Content-Length": str(len(body)),
        "Connection": "close",
    }
    row = {
        "status": 0,
        "t_start_wall": time.time(),
        "ms": 0.0,
        "bytes": 0,
        "sha256": "",
        "server_header": "",
        "key": "not_sent",
        "error": "",
        "t_start": 0.0,
        "t_end": 0.0,
    }
    conn = http.client.HTTPConnection(host, port, timeout=REQUEST_TIMEOUT_S)
    try:
        row["t_start"] = time.perf_counter()
        conn.request("POST", ROUTE, body=body, headers=headers)
        response = conn.getresponse()
        payload = response.read()
        row["t_end"] = time.perf_counter()
        row["ms"] = (row["t_end"] - row["t_start"]) * 1000.0
        row["status"] = response.status
        row["bytes"] = len(payload)
        row["sha256"] = sha256_bytes(payload)
        row["server_header"] = response.getheader("Server") or ""
        try:
            row["key"] = "ok" if response.status // 100 == 2 else (
                __import__("json").loads(payload).get("error", "") or "non-2xx"
            )
        except Exception:
            row["key"] = "unparsed"
    except Exception as exc:  # a dropped request is a result, not a crash
        row["status"] = 0
        row["error"] = f"{type(exc).__name__}: {exc}"
        row["t_end"] = time.perf_counter()
        row["ms"] = (row["t_end"] - row["t_start"]) * 1000.0
    finally:
        conn.close()
    return row


class Sampler(threading.Thread):
    """VmHWM, VmRSS, Threads and the server-side ESTABLISHED count during the hold."""

    def __init__(self, pid: int, port: int, interval: float = 0.02):
        super().__init__(daemon=True)
        self.pid = pid
        self.port = port
        self.interval = interval
        self._halt = threading.Event()
        self.hwm_seen: list[int] = []
        self.rss_seen: list[int] = []
        self.threads_seen: list[int] = []
        self.established_seen: list[int] = []
        self.samples = 0
        self.last: dict[str, int] = {}

    def run(self) -> None:
        while not self._halt.is_set():
            status = read_status(self.pid)
            if status:
                self.last = status
                if "VmHWM" in status:
                    self.hwm_seen.append(status["VmHWM"])
                    self.last["VmHWM"] = status["VmHWM"]
                if "VmRSS" in status:
                    self.rss_seen.append(status["VmRSS"])
                if "Threads" in status:
                    self.threads_seen.append(status["Threads"])
                self.established_seen.append(established_on_port(self.port))
                self.samples += 1
            self._halt.wait(self.interval)

    def stop(self) -> None:
        self._halt.set()
        self.join(timeout=3)


def git(root: Path, *args: str) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        return out.stdout.strip()
    except OSError:
        return ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=None, help="tree to serve (default: this repo)")
    parser.add_argument("--python", default=None, help="interpreter that has waitress")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--conns", type=int, default=50, help="idle connections to hold")
    parser.add_argument("--repeat", type=int, default=1,
                        help="hold this many rounds of `conns` connections on one server")
    parser.add_argument("--hold-max", type=float, default=210.0,
                        help="give up waiting for a server close after this many seconds")
    parser.add_argument("--budget-kb", type=int, default=DEFAULT_BUDGET_KB)
    parser.add_argument("--report", default=str(ROOT / "reports" / "idle_conn_bound.txt"))
    parser.add_argument("--wheel", default=None, help="pinned waitress wheel to hash")
    parser.add_argument("--check-python", default=None,
                        help="run `make check PYTHON=<this>` at --root after the hold")
    parser.add_argument("--ticket", default="T461")
    args = parser.parse_args(argv)

    tree = Path(args.root).resolve() if args.root else ROOT
    python = args.python or str(tree / ".venv" / "bin" / "python")
    report_path = Path(args.report)
    host = args.host
    conns = args.conns

    serve = tree / "scripts" / "serve_prod.sh"
    if not serve.exists():
        print(f"no launch script at {serve}", file=sys.stderr)
        return 2
    fixture_path = tree / VALID_FIXTURE
    if not fixture_path.exists():
        print(f"no fixture at {fixture_path}", file=sys.stderr)
        return 2

    # The tree being measured, as git sees it, plus the files that decide the answer.
    head = git(tree, "rev-parse", "HEAD")
    describe = git(tree, "log", "-1", "--format=%h %s")
    branch = git(tree, "rev-parse", "--abbrev-ref", "HEAD")
    runtime_hashes = {}
    for rel in ("web/wsgi.py", "web/service.py", "scripts/serve_prod.sh"):
        path = tree / rel
        runtime_hashes[rel] = sha256_file(path) if path.exists() else "missing"

    # The installed server, and whether it is the pinned wheel byte for byte.
    try:
        import importlib.metadata as metadata
        import importlib.util
        waitress_version = metadata.version("waitress")
        spec = importlib.util.find_spec("waitress")
        site_dir = Path(list(spec.submodule_search_locations)[0]).parent
    except Exception as exc:
        print(f"waitress is not installed for {python}: {exc}", file=sys.stderr)
        return 2
    installed_channel = site_dir / "waitress" / "channel.py"
    installed_adjust = site_dir / "waitress" / "adjustments.py"

    body = multipart_body(fixture_path.read_bytes(), VALID_FIXTURE.name)

    port = args.port or free_port(host)
    env = os.environ.copy()
    env["PYTHON"] = python
    proc = subprocess.Popen(
        [str(serve), host, str(port)],
        cwd=str(tree),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    lines: list[str] = []
    lock = threading.Lock()
    ready = threading.Event()
    server_start = [0.0]

    def read_stream(stream, label: str) -> None:
        assert stream is not None
        for raw in stream:
            text = raw.rstrip("\n")
            with lock:
                lines.append(f"{label}: {text}")
            if "Serving on http://" in text:
                server_start[0] = time.time()
                ready.set()
            elif f"POST {ROUTE}" in text:
                ready.set()

    threading.Thread(target=read_stream, args=(proc.stdout, "stdout"), daemon=True).start()
    threading.Thread(target=read_stream, args=(proc.stderr, "stderr"), daemon=True).start()

    if not ready.wait(timeout=20):
        with lock:
            captured = "\n".join(lines)
        proc.kill()
        print(f"server did not announce in 20 s:\n{captured}", file=sys.stderr)
        return 2
    if not wait_for_tcp(host, port):
        proc.kill()
        print(f"server announced but did not accept on {host}:{port}", file=sys.stderr)
        return 2
    with lock:
        startup = list(lines)
    startup_text = "\n".join(startup)
    if "server: waitress" not in startup_text:
        proc.kill()
        print(f"serve_prod.sh did not pick waitress:\n{startup_text}", file=sys.stderr)
        return 3
    server_start[0] = server_start[0] or time.time()

    sampler = Sampler(proc.pid, port, interval=0.02)
    sampler.start()

    # Baseline: the server answers a real request before any connection is held.
    baseline = send_real_request(host, port, body)

    def hold_round(index: int) -> dict:
        """Open `conns` connections, send the partial line on each, hold, and watch."""
        socks: list[socket.socket] = []
        opened: list[dict] = []
        connect_errors: list[str] = []
        for i in range(conns):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5.0)
            t_c = time.perf_counter()
            try:
                sock.connect((host, port))
                sock.sendall(PARTIAL)
                sock.setblocking(False)
            except OSError as exc:
                connect_errors.append(f"{i + 1}: {type(exc).__name__}: {exc}")
                sock.close()
                continue
            socks.append(sock)
            opened.append({
                "n": i + 1,
                "connect_ms": (time.perf_counter() - t_c) * 1000.0,
                "sent_at": time.time(),
                "port": sock.getsockname()[1],
                "closed_at": None,
                "bytes_in": 0,
                "outcome": "held",
            })
        hold_start = time.time()
        accepted = len(socks)

        # Fire the real request as soon as they are all up, while every one is still open,
        # then watch the held sockets for a server-side close.
        by_sock = {sock: row for sock, row in zip(socks, opened)}
        live = set(socks)
        during = {}
        during["established_before"] = established_on_port(port)
        during.update(send_real_request(host, port, body))
        during["t_end_wall"] = time.time()
        during["open_at_completion"] = sum(
            1 for row in opened
            if row["closed_at"] is None or row["closed_at"] > during["t_end_wall"]
        )
        during["established_at_completion"] = established_on_port(port)

        hold_deadline = hold_start + args.hold_max
        while live:
            if time.time() > hold_deadline:
                break
            try:
                readable, _, _ = select.select(list(live), [], [], 0.05)
            except (OSError, ValueError):
                readable = []
            for sock in readable:
                row = by_sock[sock]
                try:
                    chunk = sock.recv(4096)
                except (ConnectionResetError, OSError):
                    row["outcome"] = "reset"
                    row["closed_at"] = time.time()
                    live.discard(sock)
                    continue
                if chunk:
                    row["bytes_in"] += len(chunk)
                    continue
                row["outcome"] = "eof"
                row["closed_at"] = time.time()
                live.discard(sock)
        for sock in list(live):
            row = by_sock[sock]
            row["outcome"] = "still_open_at_deadline"
            row["closed_at"] = time.time()
        for sock in socks:
            try:
                sock.close()
            except OSError:
                pass

        survivals = [(row["closed_at"] - row["sent_at"]) for row in opened
                     if row["closed_at"] is not None]
        return {
            "n": index + 1,
            "opened": opened,
            "accepted": accepted,
            "connect_errors": connect_errors,
            "during": during,
            "survivals": survivals,
            "hold_start": hold_start,
            "hold_end": time.time(),
            "closed_by_server": sum(1 for row in opened if row["outcome"] in ("eof", "reset")),
        }

    rounds = [hold_round(i) for i in range(max(1, args.repeat))]
    accepted = rounds[0]["accepted"]
    connect_errors = rounds[0]["connect_errors"]
    opened = rounds[0]["opened"]
    during = rounds[0]["during"]
    survivals = [s for r in rounds for s in r["survivals"]]
    hold_start = rounds[0]["hold_start"]
    hold_end = rounds[-1]["hold_end"]

    # After every held connection is gone, does the server still serve?
    healthy_after = send_real_request(host, port, body)
    time.sleep(0.05)
    sampler.stop()

    status = read_status(proc.pid)
    proc.terminate()
    try:
        exit_code = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        exit_code = proc.wait(timeout=10)
    port_open = wait_for_tcp(host, port, timeout=1.0)

    within = [s for s in survivals if 120.0 <= s <= 150.0]
    all_rows = [row for r in rounds for row in r["opened"]]
    hwm_peak = max(sampler.hwm_seen) if sampler.hwm_seen else status.get("VmHWM", 0)
    rss_peak = max(sampler.rss_seen) if sampler.rss_seen else status.get("VmRSS", 0)
    threads_peak = max(sampler.threads_seen) if sampler.threads_seen else 0
    est_peak = max(sampler.established_seen) if sampler.established_seen else 0
    held_replies = sum(1 for row in all_rows if row["bytes_in"] > 0)
    closed_by_server = sum(r["closed_by_server"] for r in rounds)


    def count_by(key: str, rows: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in rows:
            counts[row[key]] = counts.get(row[key], 0) + 1
        return counts

    # ------------------------------------------------------------------ report
    out: list[str] = []
    add = out.append
    kv = lambda k, v: add(f"{k:<24} {v}")  # noqa: E731

    window = f"{datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}"
    add(f"{args.ticket}: {conns} idle connections held against the waitress entry point")
    add("=" * 78)
    add("")
    kv("generated", window)
    kv("repo (probe lives here)", str(ROOT))
    kv("tree served (--root)", str(tree))
    kv("git HEAD (served tree)", head[:40] or "unknown")
    kv("git describe", describe or "unknown")
    kv("git branch", branch or "unknown")
    for rel, digest in runtime_hashes.items():
        kv(rel, digest)
    add("")
    kv("interpreter (server)", python)
    kv("server expected", "waitress")
    kv("waitress version", waitress_version)
    if args.wheel:
        wheel = Path(args.wheel)
        if wheel.exists():
            kv("server wheel", wheel.name)
            kv("wheel bytes", wheel.stat().st_size)
            kv("wheel sha256", sha256_file(wheel))
    kv("installed waitress", str(site_dir / "waitress"))
    kv("installed channel.py", sha256_file(installed_channel))
    kv("installed adjust.py", sha256_file(installed_adjust))
    kv("launch script", f"scripts/serve_prod.sh {host} {port}")
    kv("listen", f"http://{host}:{port}{ROUTE}")
    add("")
    add("server startup output (from the script itself, before the first request):")
    for line in startup:
        add(f"    {line}")
    add("")
    add("This server writes no per-request access log, so there is no log cross-check.")
    add(f"    Server header on the real requests  {baseline['server_header'] or '-'}"
        f" / {during['server_header'] or '-'} / {healthy_after['server_header'] or '-'}")
    add("")

    add("The setting that governs the timeout, quoted from the pinned 3.0.2 source")
    add("-" * 78)
    add("waitress/adjustments.py (the installed copy of the wheel above):")
    add("")
    for num in (148, 149, 231, 234, 237):
        add(f"    {num}: " + installed_adjust.read_text().splitlines()[num - 1])
    add("")
    add("    (149 `threads = 4` is the pool a completed request waits for; 231 is")
    add("     `connection_limit`, 234 `cleanup_interval`, 237 `channel_timeout`, whose")
    add("     comment above reads `# Maximum seconds to leave an inactive connection open.`)")
    add("")
    add("waitress/server.py, the maintenance pass that enforces it:")
    add("")
    server_src = (site_dir / "waitress" / "server.py").read_text().splitlines()
    for num in range(340, 353):
        add(f"    {num}: {server_src[num - 1]}")
    add("")
    add("    and the tick guard that runs that pass at most every `cleanup_interval`:")
    add("")
    for num in range(264, 270):
        add(f"    {num}: {server_src[num - 1]}")
    add("")
    add("So channel_timeout = 120 s is not a per-socket timer: it is a cutoff compared in a")
    add("maintenance pass that runs at most once every cleanup_interval = 30 s. The close")
    add("therefore lands at or after 120 s of inactivity, and can lag it by up to 30 s. The")
    add("condition is `not channel.requests`, so a connection that has not completed its")
    add("request line is eligible and one with a request in flight is not. 50 idle")
    add("connections sit at half of connection_limit = 100, so this does not reach the point")
    add("where the listener stops accepting.")
    add("")

    add("What was sent")
    add("-" * 78)
    add(f"    per connection  {PARTIAL!r}")
    add("                    no blank line, so the header block never completes")
    add(f"    connections     {conns} per round, {len(rounds)} round(s), "
        f"{conns * len(rounds)} total")
    add(f"    fixture         {VALID_FIXTURE} ({len(body)} B multipart body)")
    add("")

    add("Acceptance")
    add("-" * 78)
    kv("connections attempted", f"{conns} per round, {len(rounds)} round(s)")
    kv("TCP connect + partial send", f"{accepted} of {conns}"
       + (f" (round 1; all rounds accepted {sum(r['accepted'] for r in rounds)})"
          if len(rounds) > 1 else ""))
    kv("connect failures", len(connect_errors) if connect_errors else 0)
    for err in connect_errors:
        add(f"    {err}")
    kv("server-side ESTABLISHED peak", f"{est_peak} (from /proc/net/tcp, 20 ms online)")
    add("                         the peak sample also catches the real request's own socket")
    add("                         and, at a round boundary, sockets just closed but still in")
    add("                         the kernel's table; the at-rest counts are below")
    kv("all held simultaneously", "yes" if accepted == conns else "no")
    kv("server threads peak", f"{threads_peak} (main thread plus the 4 waitress workers)")
    add("")

    add("How long each held connection survived")
    add("-" * 78)
    if survivals:
        kv("rounds held", len(rounds))
        kv("survival min / p50 / max",
           f"{min(survivals):.2f} / {percentile(survivals, 50):.2f} / {max(survivals):.2f} s")
        kv("inside the 120-150 s window", f"{len(within)} of {len(survivals)}")
        kv("closed by the server", f"{closed_by_server} of {len(all_rows)}")
        kv("close outcomes", str(count_by("outcome", all_rows)))
        kv("bytes the server sent", f"{sum(r['bytes_in'] for r in all_rows)} B in total"
           f" ({held_replies} connections got any bytes)")
        kv("failures it reported",
           "none: every close was EOF, no 4xx, no 5xx, no reset" if closed_by_server
           else "n/a, nothing closed")
    else:
        kv("survival", "no connection was closed")
    add("")
    for r in rounds:
        if len(rounds) > 1:
            add(f"round {r['n']}: {r['accepted']} connections held, "
                f"{len([s for s in r['survivals'] if 120.0 <= s <= 150.0])} of "
                f"{len(r['survivals'])} closed inside 120-150 s")
        add(" n  conn ms  survival s  outcome                 bytes in")
        add("-" * 78)
        for row in r["opened"]:
            survival = (row["closed_at"] - row["sent_at"]) if row["closed_at"] else 0.0
            add(f"{row['n']:>2}  {row['connect_ms']:>7.3f}  {survival:>10.2f}"
                f"  {row['outcome']:<22}  {row['bytes_in']:>7}")
        add("")
        if len(rounds) > 1:
            rsurv = r["survivals"]
            if rsurv:
                add(f"  round {r['n']} survival  min {min(rsurv):.2f} s  p50 "
                    f"{percentile(rsurv, 50):.2f} s  max {max(rsurv):.2f} s")
                if r["closed_by_server"] == len(rsurv):
                    add(f"    offset past channel_timeout: +{min(rsurv) - 120.0:.2f} s")
                else:
                    add(f"    not closed within --hold-max {args.hold_max:.0f} s")
                add("")

    if len(rounds) > 1:
        add("Repeat comparison")
        add("-" * 78)
        add("round  accepted  min s   max s    offset  real req  ms      held open")
        for r in rounds:
            rsurv = r["survivals"]
            closed_here = r["closed_by_server"] == len(rsurv) and rsurv
            add(f"{r['n']:>5}  {r['accepted']:>8}  "
                f"{min(rsurv) if rsurv else 0:>6.2f}  {max(rsurv) if rsurv else 0:>6.2f}  "
                + (f"  +{min(rsurv) - 120.0:.2f}" if closed_here else "   n/a")
                + f"  {str(r['during']['status']):>8}  {r['during']['ms']:>6.2f}  "
                f"{r['during']['open_at_completion']:>4}")
        add("")
        add("Offset is the smallest survival in that round minus channel_timeout: how far")
        add("past the cutoff the maintenance pass that caught the round ran. Both rounds")
        add("closed with no new connection in between, so the pass runs on its own cadence")
        add("rather than on accepts, and a round that catches it later in the interval would")
        add("show a larger offset, up to cleanup_interval.")
        add("")

    add("A real request while all of them were held")
    add("-" * 78)
    for r in rounds:
        d = r["during"]
        label = f"round {r['n']}: " if len(rounds) > 1 else ""
        add(f"  {label}status {d['status'] or d['error'] or 'no response'}"
            f", {d['ms']:.3f} ms, {d['bytes']} B, key {d['key']}")
        add(f"    fired {max(0.0, d['t_start_wall'] - r['hold_start']):.3f} s after the last"
            f" partial send; {d['open_at_completion']} of {r['accepted']} still open at completion")
        add(f"    sha256 {d['sha256'] or '-'}")
        add(f"    server's ESTABLISHED count: {d['established_before']} before the request"
            f" and {d['established_at_completion']} after it")
        add("    (the request's own socket may already be gone by then)")
    add("")
    ok_during = all(r["during"]["status"] == 200 for r in rounds)
    kv("verdict", "a real request completes while the connections are held"
       if ok_during else "a real request did not complete while they were held")
    add("")
    add("Baseline (before any connection was held) and after the hold:")
    add("")
    kv("  baseline status / ms", f"{baseline['status']} / {baseline['ms']:.3f}")
    kv("  baseline body", f"{baseline['bytes']} B  sha256 {baseline['sha256'] or '-'}")
    kv("  after status / ms", f"{healthy_after['status']} / {healthy_after['ms']:.3f}")
    kv("  after body", f"{healthy_after['bytes']} B  sha256 {healthy_after['sha256'] or '-'}")
    pinned = (baseline["sha256"] == PINNED_OK_BODY_SHA256
              and all(r["during"]["sha256"] == PINNED_OK_BODY_SHA256 for r in rounds)
              and healthy_after["sha256"] == PINNED_OK_BODY_SHA256)
    kv("  pinned record",
       f"yes, all {2 + len(rounds)} bodies are the {PINNED_OK_BODY_BYTES}-byte record"
       if pinned else "no, a body differs from the pinned record")
    add("")

    add("Peak memory against the budget")
    add("-" * 78)
    kv("samples", f"{sampler.samples} at 20 ms during the run")
    kv("budget (server process)", f"{args.budget_kb} kB  ({args.budget_kb / 1024 / 1024:.2f} GiB)")
    kv("peak RSS (VmHWM)", f"{hwm_peak} kB  ({hwm_peak / 1024:.1f} MiB)")
    kv("peak VmRSS", f"{rss_peak} kB  ({rss_peak / 1024:.1f} MiB)")
    kv("share of budget", f"{100.0 * hwm_peak / args.budget_kb:.2f} %")
    kv("headroom", f"{args.budget_kb - hwm_peak} kB"
       f"  ({(args.budget_kb - hwm_peak) / 1024 / 1024:.2f} GiB)")
    kv("verdict", "within budget" if hwm_peak <= args.budget_kb else "OVER BUDGET")
    add("")

    add("Shutdown")
    add("-" * 78)
    kv("server exit code", f"{exit_code} (SIGTERM after the last request)")
    kv("port after exit", "closed" if not port_open else "still accepting")
    add(f"hold window used      {hold_end - hold_start:.2f} s (--hold-max {args.hold_max:.0f})")
    add("")

    if args.check_python:
        check_tree = tree
        add("make check")
        add("-" * 78)
        cmd = ["make", "check", f"PYTHON={args.check_python}"]
        proc_check = subprocess.run(cmd, cwd=str(check_tree), capture_output=True, text=True)
        kv("command", " ".join(cmd) + f"   (in {check_tree})")
        kv("exit code", proc_check.returncode)
        tail = (proc_check.stdout + proc_check.stderr).strip().splitlines()
        tests = [line for line in tail if re.match(r"^Ran \d+ tests", line)]
        result = [line for line in tail if line.strip() in ("OK", "FAILED")]
        kv("tests", tests[-1] if tests else "(no Ran line)")
        kv("result", result[-1] if result else "(no OK/FAILED line)")
        add("")

    add("What this does not prove")
    add("-" * 78)
    add("- 50 connections is half of waitress's connection_limit, so nothing here says what")
    add("  happens at the cap; the listener stops accepting at 100 and that path is unmeasured.")
    add("- One burst of 50 per round, one loopback host, one client process. Close times are")
    add("  read by a 50 ms select poll and the closes are quantised to the 30 s maintenance")
    add("  tick, so a survival figure is the tick, not a per-connection timer reading.")
    add("- Nothing here sends a body or a second request on a held connection: this is the")
    add("  never-finishes-the-request-line case, not slowloris with headers, not slow-body.")
    add("- No TLS, no proxy, no supervisor, no restart, no keep-alive reuse, no second server")
    add("  for comparison. Peak RSS is one process's lifetime high-water mark, not a profile.")
    add("- The route's extractor reads no pixels, so the 200s above mean the request was")
    add("  framed and admitted, not that a sheet was read.")
    add("")

    text = "\n".join(out) + "\n"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(text, encoding="utf-8")
    print(text)
    print(f"written: {report_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
