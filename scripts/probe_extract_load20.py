#!/usr/bin/env python3
"""Twenty sequential /extract requests against the production entry point, alternating a
valid fixture with a hostile one, and the load record that comes out of them.

What this measures is the route T432 put behind `web/wsgi.py`, started the way the tree
says to start it: `scripts/serve_prod.sh` on loopback, which serves `web.wsgi:application`
with whichever WSGI server it finds (gunicorn, then waitress, then wsgiref) and prints
which one answered. The script records that line, so no number below is attributed to a
server the script guessed at.

Twenty requests, one at a time, no concurrency, no keep-alive: request 1, 3, ..., 19 post
`fixtures/sample_sheet_stub.png` (the valid fixture); requests 2, 4, ..., 20 post the three
hostile fixtures from `fixtures/hostile/` in turn, so all three appear and each appears
three or four times inside one run. Per request the record is the HTTP status, the wall
time from the first byte of the request to the last byte of the response body, the
response body's byte count, and the error key the body carries (`ok` for a 2xx, since a
success body is the record and has no `error` field).

At the end: p50 and p95 of the twenty wall times (nearest-rank, so both are actual
measurements rather than interpolations), the non-2xx count per error key, the server
process's peak RSS from the kernel's `VmHWM`, and whether a `naijaocr-upload-*` temp file
survived the run in the server's temp directory or `/tmp`.

Deliberately not here: no concurrency, no repeat runs, no gunicorn or waitress measurement
(neither imports on this host, and `serve_prod.sh` records that), no decode of the 1x1
bomb fixture's payload (the route's extractor reads no pixels, so a 200 from that fixture
means the header was inside the budget and the body was admitted, not that 400 MB was
inflated). This is a load record for a deploy decision, not a benchmark of the reader.

Usage:
    python3.12 scripts/probe_extract_load20.py [--host 127.0.0.1] [--port 0]
                                               [--python python3.12]
                                               [--report reports/extract_load20.txt]
"""

from __future__ import annotations

import argparse
import glob
import http.client
import json
import math
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTE = "/extract"
FIELD = "image"
BOUNDARY = "----T436loadprobe"
VALID_FIXTURE = ROOT / "fixtures" / "sample_sheet_stub.png"
HOSTILE_DIR = ROOT / "fixtures" / "hostile"
# Order matters only for reading the table; every hostile fixture is used.
HOSTILE_FIXTURES = [
    "png_20000x20000_header.png",
    "jpeg_30000x30000_header.jpg",
    "png_ihdr_1x1_bomb_idat.png",
]
REQUESTS = 20


def multipart_body(payload: bytes) -> bytes:
    name = VALID_FIXTURE.name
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


def vm_hwm_kb(pid: int) -> tuple[int | None, int | None]:
    """(VmHWM, VmRSS) in kB for `pid`, or (None, None) if /proc is already gone."""
    try:
        with open(f"/proc/{pid}/status", "r", encoding="utf-8") as status:
            hwm = rss = None
            for line in status:
                if line.startswith("VmHWM:"):
                    hwm = int(line.split()[1])
                elif line.startswith("VmRSS:"):
                    rss = int(line.split()[1])
        return hwm, rss
    except (FileNotFoundError, ProcessLookupError):
        return None, None


def temp_uploads() -> list[str]:
    """Every naijaocr-upload-* path in the temp dir the server will use and in /tmp."""
    found = set()
    for directory in {tempfile.gettempdir(), "/tmp"}:
        found.update(glob.glob(os.path.join(directory, "naijaocr-upload-*")))
    return sorted(found)


class RssSampler(threading.Thread):
    """Poll VmHWM while the requests run, so the peak is not a single end-of-run read."""

    def __init__(self, pid: int, interval: float = 0.02):
        super().__init__(daemon=True)
        self.pid = pid
        self.interval = interval
        self._halt = threading.Event()
        self.samples: list[int] = []

    def run(self) -> None:
        while not self._halt.is_set():
            hwm, _ = vm_hwm_kb(self.pid)
            if hwm is not None:
                self.samples.append(hwm)
            self._halt.wait(self.interval)

    def stop(self) -> None:
        self._halt.set()
        self.join(timeout=2)


class TempWatcher(threading.Thread):
    """Poll for the route's upload temp file while requests run.

    The route writes each upload to `tempfile.mkstemp(prefix="naijaocr-upload-")` and
    unlinks it in a `finally`. A run that ends with zero such files can mean "cleaned up"
    or "the check looked in the wrong place", so this also records any file it sees
    mid-request: a sighting proves the prefix, the directory and the cleanup are all real.
    It only lists names; it never opens one.
    """

    def __init__(self, interval: float = 0.002):
        super().__init__(daemon=True)
        self.interval = interval
        self._halt = threading.Event()
        self.seen: list[str] = []

    def run(self) -> None:
        while not self._halt.is_set():
            self.seen.extend(path for path in temp_uploads() if path not in self.seen)
            self._halt.wait(self.interval)

    def stop(self) -> None:
        self._halt.set()
        self.join(timeout=2)


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile: an actual sample, never an interpolation."""
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100.0 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0, help="0 picks a free loopback port")
    parser.add_argument("--python", default=os.environ.get("PYTHON", "python3.12"))
    parser.add_argument("--report", default=str(ROOT / "reports" / "extract_load20.txt"))
    args = parser.parse_args(argv)

    host = args.host
    port = args.port or free_port(host)

    valid = VALID_FIXTURE.read_bytes()
    hostile = {name: (HOSTILE_DIR / name).read_bytes() for name in HOSTILE_FIXTURES}
    bodies = {VALID_FIXTURE.name: multipart_body(valid)}
    bodies.update({name: multipart_body(payload) for name, payload in hostile.items()})

    plan: list[tuple[str, str]] = []
    hostile_cycle = list(HOSTILE_FIXTURES)
    for i in range(REQUESTS):
        if i % 2 == 0:
            plan.append((VALID_FIXTURE.name, "valid"))
        else:
            plan.append((hostile_cycle[((i - 1) // 2) % len(hostile_cycle)], "hostile"))

    temp_before = temp_uploads()

    env = os.environ.copy()
    env["PYTHON"] = args.python
    proc = subprocess.Popen(
        [str(ROOT / "scripts" / "serve_prod.sh"), host, str(port)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    stderr_lines: list[str] = []
    ready = threading.Event()
    lock = threading.Lock()

    def read_stdout() -> None:
        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.rstrip("\n")
            with lock:
                stderr_lines.append(f"stdout: {line}")
            if f"POST {ROUTE}" in line:
                ready.set()

    def read_stderr() -> None:
        for line in proc.stderr:  # type: ignore[union-attr]
            with lock:
                stderr_lines.append(f"stderr: {line.rstrip(chr(10))}")

    threading.Thread(target=read_stdout, daemon=True).start()
    threading.Thread(target=read_stderr, daemon=True).start()

    if not ready.wait(timeout=20):
        with lock:
            captured = "\n".join(stderr_lines)
        proc.kill()
        print(f"server did not announce {ROUTE} within 20 s:\n{captured}", file=sys.stderr)
        return 2

    sampler = RssSampler(proc.pid)
    sampler.start()
    witness = TempWatcher()
    witness.start()

    rows: list[dict] = []
    latency_ms: list[float] = []
    failures: list[str] = []

    for index, (fixture, kind) in enumerate(plan, start=1):
        body = bodies[fixture]
        headers = {
            "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
            "Content-Length": str(len(body)),
            "Connection": "close",
        }
        conn = http.client.HTTPConnection(host, port, timeout=60)
        try:
            began = time.perf_counter()
            conn.request("POST", ROUTE, body=body, headers=headers)
            response = conn.getresponse()
            payload = response.read()
            elapsed_ms = (time.perf_counter() - began) * 1000.0
            status = response.status
        finally:
            conn.close()

        try:
            decoded = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            decoded = None
        if isinstance(decoded, dict) and "error" in decoded:
            key = str(decoded["error"])
        elif 200 <= status < 300:
            key = "ok"
        else:
            key = "unparsed"

        rows.append(
            {
                "n": index,
                "fixture": fixture,
                "kind": kind,
                "upload_bytes": len(body),
                "status": status,
                "ms": elapsed_ms,
                "response_bytes": len(payload),
                "key": key,
            }
        )
        latency_ms.append(elapsed_ms)
        if not 200 <= status < 300:
            failures.append(key)

    sampler.stop()
    witness.stop()
    peak_kb = max(sampler.samples) if sampler.samples else 0
    final_hwm, final_rss = vm_hwm_kb(proc.pid)
    if final_hwm:
        peak_kb = max(peak_kb, final_hwm)

    proc.terminate()
    try:
        exit_code = proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        exit_code = proc.wait(timeout=10)
    time.sleep(0.2)

    temp_after = temp_uploads()
    leftover = [p for p in temp_after if p not in set(temp_before)]

    with lock:
        server_lines = list(stderr_lines)

    p50 = percentile(latency_ms, 50)
    p95 = percentile(latency_ms, 95)
    by_key: dict[str, int] = {}
    for key in failures:
        by_key[key] = by_key.get(key, 0) + 1

    out: list[str] = []
    add = out.append
    add("T436 — 20 sequential POST /extract requests through the production entry point")
    add("=" * 78)
    add("")
    add(f"generated            {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    add(f"repo                 {ROOT}")
    add(f"git HEAD             {subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()}")
    add(f"git branch           {subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True).stdout.strip()}")
    add(f"interpreter (client) {sys.executable}  {sys.version.split()[0]}")
    add(f"interpreter (server) {args.python}")
    add(f"server command       scripts/serve_prod.sh {host} {port}")
    add(f"listen               http://{host}:{port}{ROUTE}")
    add("")
    add("server startup output (from the script itself, before the first request):")
    for line in server_lines:
        if "server:" in line or "command:" in line or ("stdout:" in line and "HTTP/1" not in line):
            add(f"    {line}")
    add("")
    add("The server's own access log is checked against the client's readings: each logged")
    add("status and body size is matched, in order, to the request the client sent.")
    access = [line for line in server_lines if "HTTP/1" in line]
    logged: list[tuple[int, int]] = []
    for line in access:
        fields = line.split('"')[2].split() if line.count('"') >= 2 else []
        if len(fields) >= 2 and fields[0].isdigit() and fields[1].isdigit():
            logged.append((int(fields[0]), int(fields[1])))
    agreed = sum(
        1
        for (status, size), row in zip(logged, rows)
        if status == row["status"] and size == row["response_bytes"]
    )
    add(f"    access-log lines       {len(access)}")
    add(f"    parsed and compared    {len(logged)}")
    add(f"    matching the client    {agreed} of {len(rows)}")
    add("")
    add("Request plan: 20 requests, one connection each, sequential. Odd requests post")
    add(f"`fixtures/sample_sheet_stub.png`; even requests rotate the three")
    add("`fixtures/hostile/` fixtures in the order: " + ", ".join(HOSTILE_FIXTURES) + ".")
    add("")
    add(f"{'n':>2}  {'fixture':<29} {'kind':<8} {'up B':>7} {'status':>6} {'ms':>9} {'resp B':>7}  key")
    add("-" * 92)
    for row in rows:
        add(
            f"{row['n']:>2}  {row['fixture']:<29} {row['kind']:<8} {row['upload_bytes']:>7} "
            f"{row['status']:>6} {row['ms']:>9.3f} {row['response_bytes']:>7}  {row['key']}"
        )
    add("")
    add("Summary")
    add("-" * 78)
    add(f"requests                 {len(rows)}")
    add(f"2xx                      {len(rows) - len(failures)}")
    add(f"non-2xx                  {len(failures)}")
    for key, count in sorted(by_key.items(), key=lambda kv: (-kv[1], kv[0])):
        add(f"    {key:<22} {count}")
    hostile_rows = [row for row in rows if row["kind"] == "hostile"]
    hostile_admitted = [row for row in hostile_rows if 200 <= row["status"] < 300]
    add(f"hostile requests         {len(hostile_rows)}")
    add(f"  refused (4xx)          {len(hostile_rows) - len(hostile_admitted)}")
    add(f"  admitted (2xx)         {len(hostile_admitted)}: "
        + ", ".join(sorted({row["fixture"] for row in hostile_admitted})))
    add(f"sum of the 20 latencies  {sum(latency_ms):.1f} ms; one client, so "
        f"{len(rows) / (sum(latency_ms) / 1000.0):.1f} req/s serial, not a throughput figure")
    add("")
    add(f"latency p50              {p50:.3f} ms  (nearest-rank)")
    add(f"latency p95              {p95:.3f} ms  (nearest-rank)")
    add(f"latency min / mean / max {min(latency_ms):.3f} / {sum(latency_ms)/len(latency_ms):.3f} / {max(latency_ms):.3f} ms")
    add("")
    add(f"peak RSS (VmHWM)         {peak_kb} kB  ({peak_kb/1024:.1f} MiB)")
    add(f"  samples taken          {len(sampler.samples)} at 20 ms during the run")
    add(f"  VmHWM at shutdown      {final_hwm if final_hwm is not None else 'gone'} kB")
    add(f"  VmRSS at shutdown      {final_rss if final_rss is not None else 'gone'} kB")
    add("")
    add(f"server exit code         {exit_code} (SIGTERM after the last response)")
    add(f"temp dir scanned         {tempfile.gettempdir()}, /tmp")
    add(f"naijaocr-upload-* before {len(temp_before)}")
    add(f"naijaocr-upload-* after  {len(temp_after)}")
    add(f"  seen mid-request       {len(witness.seen)} distinct upload file(s)")
    for path in witness.seen[:3]:
        add(f"    {path}")
    if leftover:
        add(f"temp file left behind    YES: {', '.join(leftover)}")
    elif witness.seen:
        add("temp file left behind    no (the route's temp file was observed during the")
        add("                         run and is gone at the end, so the check is live)")
    else:
        add("temp file left behind    no (no upload file was observed mid-request at a 2 ms")
        add("                         poll, so treat this as absence, not as proof of cleanup)")
    add("")
    add("What this does not prove")
    add("-" * 78)
    add("- One client, one connection per request, no concurrency, no keep-alive, no TLS,")
    add("  no supervisor and no restart. Sequential latency says nothing about throughput")
    add("  under parallel load.")
    add(f"- The server is the one the script's own line names above; on this host that is")
    add("  the wsgiref fallback unless gunicorn or waitress is importable. wsgiref is one")
    add("  process, one request at a time, HTTP/1.0, so these numbers belong to it.")
    add("- The extractor behind the route reads no pixels: a 200 means the upload was")
    add("  framed, bounded and passed the contract, not that a sheet was read. The 1x1")
    add("  bomb fixture is admitted by design (T377) and its 200 is pinned, not new.")
    add("- Peak RSS is one process's lifetime high-water mark, not a memory profile and")
    add("  not a per-request figure.")
    add("")

    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    print(f"report: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
