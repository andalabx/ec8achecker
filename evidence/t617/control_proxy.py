"""T617 control: does the public hop forward a request before its body is complete?

Starts one probe_path.py request that never finishes its body, and samples the kernel's
connection table while it is pending. Zero connections to the gate (and to the origin)
during the wait means the proxy hop is holding the request, so the public path cannot
show the gate's "401 before a body byte" property at all -- neither for the gate nor for
the origin. The loopback run at the end is the same request with no proxy hop.
"""
import subprocess
import sys
import time

PY = ".venv/bin/python"
PROBE = "evidence/t617/probe_path.py"


def count(port):
    out = subprocess.run(["ss", "-tn"], capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if f":{port}" in line)


def run(label, args, sample_at=4.0, wait=9.0):
    print(f"## {label}")
    proc = subprocess.Popen([PY, PROBE] + args,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(sample_at)
    print(f"connections to 127.0.0.1:18000 (gate)   at t+{sample_at:.0f}s: {count(18000)}")
    print(f"connections to 127.0.0.1:8140 (origin)  at t+{sample_at:.0f}s: {count(8140)}")
    time.sleep(wait)
    try:
        out, _ = proc.communicate(timeout=25)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate()
    print(out.rstrip())
    print()


def main():
    host = sys.argv[1]
    print(f"# T617 control — proxy hop vs loopback, {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
    print(f"# host {host}")
    print()
    run("head-only wrong-token POST over the public host (declares 8 MiB, sends none)",
        [host, "head", "8388608", "10"])
    run("chunked wrong-token POST over the public host (1 KiB chunk, no terminal chunk)",
        [host, "full", "4096", "10", "--chunked"])
    print("## the same probe straight at the gate on loopback, no proxy hop")
    print(subprocess.run([PY, PROBE, "127.0.0.1", "head", "8388608", "6",
                          "--port", "18000", "--plain"],
                         capture_output=True, text=True).stdout.rstrip())


if __name__ == "__main__":
    main()
