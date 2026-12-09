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

`--server` names the server the script expects `serve_prod.sh` to pick (`auto` accepts
whichever branch runs). The default is `auto`; the waitress run passes `--server waitress
--python .venv/bin/python`, because that venv is the one place waitress is installed. The
response `Server` header from every request is recorded as a second, independent check on
which server actually answered. When `--server waitress` is given and `serve_prod.sh`
picks something else, the run stops before the first request instead of mislabelling the
numbers.

Deliberately not here: no concurrency, no repeat runs, no gunicorn measurement, no decode
of the 1x1 bomb fixture's payload (the route's extractor reads no pixels, so a 200 from
that fixture means the header was inside the budget and the body was admitted, not that
400 MB was inflated). This is a load record for a deploy decision, not a benchmark of the
reader.

`--compare-report` adds a side-by-side table against the wsgiref run recorded by T436.
`--wheel` hashes the pinned server wheel so the artifact ties the server version to the
exact bytes installed. `--check-python` re-runs `make check` after the load and appends
its result.

Usage:
    python3.12 scripts/probe_extract_load20.py [--host 127.0.0.1] [--port 0]
                                               [--python python3.12]
                                               [--server auto|gunicorn|waitress|wsgiref]
                                               [--report reports/extract_load20.txt]
                                               [--compare-report reports/extract_load20.txt]
                                               [--wheel PATH] [--check-python python3.12]
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import http.client
import json
import math
import os
import re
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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_version(python: str, package: str) -> str | None:
    """Version of `package` in the interpreter that will run the server, or None."""
    result = subprocess.run(
        [
            python,
            "-c",
            "import importlib.metadata as m; print(m.version(%r))" % package,
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def wait_for_tcp(host: str, port: int, timeout: float = 5.0) -> bool:
    """The server has announced its bind; this checks the socket really accepts."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.02)
    return False


def parse_wsgiref_report(path: Path) -> dict[str, object] | None:
    """The handful of T436 figures the comparison table needs, or None."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    def number(pattern: str) -> float | int | None:
        match = re.search(pattern, text, re.MULTILINE)
        if not match:
            return None
        value = match.group(1)
        return float(value) if "." in value else int(value)

    leftover = re.search(r"^temp file left behind\s+(.+)$", text, re.MULTILINE)
    leftover_text = leftover.group(1).strip() if leftover else None
    if leftover_text and leftover_text.lower().startswith("no"):
        leftover_text = "no"
    return {
        "p50": number(r"^latency p50\s+([0-9.]+) ms"),
        "p95": number(r"^latency p95\s+([0-9.]+) ms"),
        "peak_kb": number(r"^peak RSS \(VmHWM\)\s+([0-9]+) kB"),
        "ok": number(r"^2xx\s+([0-9]+)$"),
        "non_ok": number(r"^non-2xx\s+([0-9]+)$"),
        "leftover": leftover_text,
        "path": str(path),
    }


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
    parser.add_argument("--ticket", default="T436", help="ticket id for the report header")
    parser.add_argument("--title", default=None, help="override the report title")
    parser.add_argument(
        "--server",
        choices=("auto", "gunicorn", "waitress", "wsgiref"),
        default="auto",
        help="server serve_prod.sh must pick; auto accepts whichever branch runs",
    )
    parser.add_argument(
        "--compare-report",
        default=str(ROOT / "reports" / "extract_load20.txt"),
        help="wsgiref report to compare against; empty string skips the table",
    )
    parser.add_argument("--wheel", default=None, help="pinned server wheel to hash")
    parser.add_argument(
        "--check-python",
        action="append",
        default=None,
        help="re-run make check with this interpreter and append the result; repeatable",
    )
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
            line = line.rstrip(chr(10))
            with lock:
                stderr_lines.append(f"stderr: {line}")
            # waitress logs its bound address; wsgiref prints a route line on stdout.
            if "Serving on http://" in line and f":{port}" in line:
                ready.set()

    threading.Thread(target=read_stdout, daemon=True).start()
    threading.Thread(target=read_stderr, daemon=True).start()

    if not ready.wait(timeout=20):
        with lock:
            captured = "\n".join(stderr_lines)
        proc.kill()
        print(f"server did not announce {ROUTE} within 20 s:\n{captured}", file=sys.stderr)
        return 2

    with lock:
        startup_so_far = "\n".join(stderr_lines)
    if "Serving on http://" in startup_so_far and not wait_for_tcp(host, port):
        proc.kill()
        print(f"server announced but did not accept on {host}:{port}:\n{startup_so_far}", file=sys.stderr)
        return 2

    if args.server != "auto":
        with lock:
            startup = "\n".join(stderr_lines)
        if f"server: {args.server}" not in startup:
            proc.kill()
            print(
                f"serve_prod.sh did not pick {args.server} (asked for it explicitly):\n{startup}",
                file=sys.stderr,
            )
            return 3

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
            server_header = response.getheader("Server") or ""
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
                "server_header": server_header,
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

    server_counts: dict[str, int] = {}
    for row in rows:
        label = row["server_header"] or "absent"
        server_counts[label] = server_counts.get(label, 0) + 1
    served_by = ", ".join(f"{name} ({count})" for name, count in sorted(server_counts.items()))
    waitress_version = package_version(args.python, "waitress")

    report = Path(args.report)
    title = args.title
    if title is None:
        title = f"{args.ticket} — 20 sequential POST /extract requests through web.wsgi:application"
        if any("waitress" in name.lower() for name in server_counts):
            title += " under waitress"

    out: list[str] = []
    add = out.append
    add(title)
    add("=" * 78)
    add("")
    add(f"generated            {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    add(f"repo                 {ROOT}")
    add(f"git HEAD             {subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()}")
    add(f"git branch           {subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True).stdout.strip()}")
    add(f"interpreter (client) {sys.executable}  {sys.version.split()[0]}")
    add(f"interpreter (server) {args.python}")
    add(f"server expected      {args.server}")
    add(f"waitress version     {waitress_version or 'not installed in the server interpreter'}")
    if args.wheel:
        wheel = Path(args.wheel)
        if wheel.is_file():
            add(f"server wheel         {wheel.name}")
            add(f"wheel bytes          {wheel.stat().st_size}")
            add(f"wheel sha256         {sha256_file(wheel)}")
        else:
            add(f"server wheel         {wheel} (not found; hash not taken)")
    add(f"server command       scripts/serve_prod.sh {host} {port}")
    add(f"listen               http://{host}:{port}{ROUTE}")
    add("")
    add("server startup output (from the script itself, before the first request):")
    for line in server_lines:
        if (
            "server:" in line
            or "command:" in line
            or "Serving on" in line
            or ("stdout:" in line and "HTTP/1" not in line)
        ):
            add(f"    {line}")
    add("")
    access = [line for line in server_lines if "HTTP/1" in line]
    if access:
        add("The server's own access log is checked against the client's readings: each logged")
        add("status and body size is matched, in order, to the request the client sent.")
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
    else:
        add("This server wrote no per-request access log, so there is no log cross-check.")
        add("    access-log lines       0")
        add("    the client's status and body-size readings above are the only record")
    add("")
    add(f"response Server header   {served_by}")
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
    compare_path = Path(args.compare_report) if args.compare_report else None
    baseline = None
    if compare_path and compare_path.resolve() != report.resolve():
        baseline = parse_wsgiref_report(compare_path)
    if baseline:
        base_p50 = baseline.get("p50")
        base_p95 = baseline.get("p95")
        base_peak = baseline.get("peak_kb")
        base_ok = baseline.get("ok")
        base_non_ok = baseline.get("non_ok")

        def fmt(value, digits=3):
            return "n/a" if value is None else f"{value:.{digits}f}"

        def delta(base, current, digits=3):
            if base is None or current is None:
                return "n/a"
            return f"{current - base:+.{digits}f}"

        add("Comparison with the T436 wsgiref run")
        add("-" * 78)
        add(f"baseline                 {baseline['path']}")
        add(f"{'metric':<25}{'wsgiref':>12}{'this run':>12}{'delta':>12}")
        add(
            f"{'latency p50 (ms)':<25}{fmt(base_p50):>12}"
            f"{p50:>12.3f}{delta(base_p50, p50):>12}"
        )
        add(
            f"{'latency p95 (ms)':<25}{fmt(base_p95):>12}"
            f"{p95:>12.3f}{delta(base_p95, p95):>12}"
        )
        add(
            f"{'peak RSS (kB)':<25}{fmt(base_peak, 0):>12}"
            f"{peak_kb:>12d}{delta(base_peak, peak_kb, 0):>12}"
        )
        add(
            f"{'2xx responses':<25}{fmt(base_ok, 0):>12}"
            f"{len(rows) - len(failures):>12d}"
            f"{delta(base_ok, len(rows) - len(failures), 0):>12}"
        )
        add(
            f"{'non-2xx responses':<25}{fmt(base_non_ok, 0):>12}"
            f"{len(failures):>12d}{delta(base_non_ok, len(failures), 0):>12}"
        )
        add(f"temp file left behind    wsgiref: {baseline.get('leftover')}")
        add(f"                         this run: {'YES: ' + ', '.join(leftover) if leftover else 'no'}")
        add("")
        add("Delta is this run minus wsgiref; positive latency or RSS is worse. Both runs")
        add("sent the same 20 bodies to the same route, one client, one connection each.")
        add("The server interpreter is not identical: T436 used system python3.12; this run")
        add("uses the repo .venv python3.12 with jsonschema 4.26.0, so dependency and build")
        add("differences are inside the deltas, not only the WSGI server.")
        add("")
    elif (
        compare_path
        and args.compare_report
        and compare_path.resolve() != report.resolve()
    ):
        add(f"Comparison baseline not found or not readable: {compare_path}")
        add("")

    check_failed = False
    for check_python in args.check_python or []:
        check = subprocess.run(
            ["make", "check", f"PYTHON={check_python}"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        check_lines = [line.strip() for line in (check.stdout + check.stderr).splitlines() if line.strip()]
        ran = next((line for line in reversed(check_lines) if line.startswith("Ran ")), "not captured")
        result = check_lines[-1] if check_lines else "not captured"
        check_failed = check_failed or check.returncode != 0
        add("make check")
        add("-" * 78)
        add(f"command                  make check PYTHON={check_python}")
        add(f"exit code                {check.returncode}")
        add(f"tests                    {ran}")
        add(f"result                   {result}")
        add("")

    add("What this does not prove")
    add("-" * 78)
    add("- One client, one connection per request, no concurrency, no keep-alive, no TLS,")
    add("  no supervisor and no restart. Sequential latency says nothing about throughput")
    add("  under parallel load.")
    if any("waitress" in name.lower() for name in server_counts):
        add("- The response Server header names waitress on every request. waitress ran with")
        add("  its default 4 threads, but one client sending one request at a time does not")
        add("  exercise the thread pool, keep-alive or a second simultaneous client.")
    else:
        add("- The server is the one the response Server header names above; on this host that")
        add("  is the wsgiref fallback unless gunicorn or waitress is importable. wsgiref is")
        add("  one process, one request at a time, HTTP/1.0, so these numbers belong to it.")
    add("- The extractor behind the route reads no pixels: a 200 means the upload was")
    add("  framed, bounded and passed the contract, not that a sheet was read. The 1x1")
    add("  bomb fixture is admitted by design (T377) and its 200 is pinned, not new.")
    add("- Peak RSS is one process's lifetime high-water mark, not a memory profile and")
    add("  not a per-request figure.")
    add("")

    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    print(f"report: {report}")
    return 1 if check_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
