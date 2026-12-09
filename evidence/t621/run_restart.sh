#!/usr/bin/env bash
# T621: kill the gate, plain restart, prove the gate is back on 18000 in front of 8140.
# Every command below runs with EC8A_ORIGIN_PORT and EC8A_ORIGIN_SUPERVISE unset, which is the
# whole point: the defaults have to carry the gate, not a person's shell.
set -u
cd /home/liskov/work/repos/naijaocr || exit 1
E=evidence/t621
PLAIN="env -u EC8A_ORIGIN_PORT -u EC8A_ORIGIN_SUPERVISE -u EC8A_EXPECT_COMMIT -u EC8A_SERVE_DIR"

io_snapshot() { # pid -> "field value" lines for the four counters that matter
    grep -E '^(rchar|wchar|read_bytes|write_bytes)' "/proc/$1/io" 2>/dev/null | awk '{print $1, $2}'
}

echo "# T621 raw transcript $(date -u +%Y-%m-%dT%H:%M:%SZ) host $(hostname)"
echo "# HEAD $(git rev-parse HEAD)"

echo
echo "## 1. before: plain status, gate pid, both /health codes"
$PLAIN scripts/tunnel_supervisor.sh status
GPID=$(tr -dc 0-9 <reports/tunnel_gate.pid)
OPID=$(pgrep -f -- '--listen=127.0.0.1:8140' | head -n 1)
SUP=$(tr -dc 0-9 <reports/tunnel_supervisor.pid)
echo "gate pid  $GPID: $(tr '\0' ' ' <"/proc/$GPID/cmdline")"
echo "gate cwd  $(readlink "/proc/$GPID/cwd")"
echo "origin pid $OPID: $(tr '\0' ' ' <"/proc/$OPID/cmdline")"
curl -s -o /dev/null -w 'gate   127.0.0.1:18000/health http %{http_code}\n' http://127.0.0.1:18000/health
curl -s -o /dev/null -w 'origin 127.0.0.1:8140/health http %{http_code}\n' http://127.0.0.1:8140/health
echo "running supervisor pid $SUP has EC8A_ORIGIN_* in its environment: $(tr '\0' '\n' <"/proc/$SUP/environ" | grep -E '^EC8A_ORIGIN' | tr '\n' ' ' | sed 's/ *$//;s/^$/none (the defaults carry it)/')"

echo
echo "## 2. kill the gate: kill -TERM $GPID"
kill -TERM "$GPID"
sleep 2
if kill -0 "$GPID" 2>/dev/null; then echo "pid $GPID still alive"; else echo "pid $GPID gone"; fi
curl -s -o /dev/null -w 'gate 127.0.0.1:18000/health http %{http_code} (000 = nothing listening)\n' \
    --max-time 3 http://127.0.0.1:18000/health
$PLAIN scripts/tunnel_supervisor.sh status | grep -E 'origin|upstream'
echo "the supervisor that is still running does not own the gate (it was started before this change)"

echo
echo "## 3. plain restart, no EC8A_ORIGIN_PORT and no EC8A_ORIGIN_SUPERVISE in the environment"
n=1
until $PLAIN scripts/tunnel_supervisor.sh restart; do
    echo "plain restart attempt $n exited non-zero; the quick-tunnel endpoint rate-limits creation with 429, waiting 30s"
    n=$((n + 1))
    [ "$n" -gt 4 ] && { echo "plain restart did not publish a URL in 4 attempts"; break; }
    sleep 30
done
echo "plain restart attempts used: $n"

echo
echo "## 4. what the restart brought up"
NGPID=$(tr -dc 0-9 <reports/tunnel_gate.pid)
NCPID=$(tr -dc 0-9 <reports/tunnel.pid)
echo "gate pid   $NGPID (was $GPID): $(tr '\0' ' ' <"/proc/$NGPID/cmdline")"
echo "gate cwd   $(readlink "/proc/$NGPID/cwd")"
echo "tunnel pid $NCPID: $(tr '\0' ' ' <"/proc/$NCPID/cmdline")"
echo "url        $(cat reports/tunnel_url.txt)"
echo "--- GET /health on 18000 ---"
curl -s -w '\ngate 127.0.0.1:18000/health http %{http_code}\n' http://127.0.0.1:18000/health
echo "--- listeners ---"
ss -ltnp 2>/dev/null | grep -E ':(18000|8140) ' | sed 's/^/  /'
echo "--- supervisor log, this run ---"
tail -n 20 reports/tunnel_supervisor.log

echo
echo "## 5. wrong-token POST /extract at the gate, origin and gate counters around it"
io_snapshot "$OPID" >"$E/io_origin_before.txt"
io_snapshot "$NGPID" >"$E/io_gate_before.txt"
cat "$E/io_origin_before.txt" | sed 's/^/  origin before  /'
cat "$E/io_gate_before.txt" | sed 's/^/  gate   before  /'
.venv/bin/python "$E/probe_gate.py"
echo "probe exit=$?"
io_snapshot "$OPID" >"$E/io_origin_after.txt"
io_snapshot "$NGPID" >"$E/io_gate_after.txt"
cat "$E/io_origin_after.txt" | sed 's/^/  origin after   /'
cat "$E/io_gate_after.txt" | sed 's/^/  gate   after   /'
echo "--- deltas ---"
.venv/bin/python - "$E" <<'PY'
import sys
e = sys.argv[1]
def load(path):
    return {k.rstrip(":"): v for k, v in (line.split() for line in open(path))}
def delta(before, after, who):
    b, a = load(before), load(after)
    return f"{who:6s} " + "  ".join(f"{k} {int(a[k]) - int(b[k]):+d}" for k in
                                    ("rchar", "wchar", "read_bytes", "write_bytes"))
print(delta(f"{e}/io_origin_before.txt", f"{e}/io_origin_after.txt", "origin"))
print(delta(f"{e}/io_gate_before.txt", f"{e}/io_gate_after.txt", "gate"))
b = {k.rstrip(":"): v for k, v in (line.split() for line in open(f"{e}/io_origin_before.txt"))}
a = {k.rstrip(":"): v for k, v in (line.split() for line in open(f"{e}/io_origin_after.txt"))}
moved = {k: int(a[k]) - int(b[k]) for k in ("rchar", "wchar", "read_bytes", "write_bytes")}
print("PASS origin counters unchanged" if not any(moved.values())
      else f"FAIL origin counters moved: {moved}")
PY

echo
echo "## 6. right-token control: the same body reaches the origin through the gate"
io_snapshot "$OPID" >"$E/io_origin_before_right.txt"
cat "$E/io_origin_before_right.txt" | sed 's/^/  origin before  /'
set +u
# shellcheck disable=SC1091
. /home/liskov/.config/ec8achecker/extract-token
export EC8A_EXTRACT_TOKEN
set -u
.venv/bin/python "$E/probe_gate.py" --right
echo "probe exit=$?"
io_snapshot "$OPID" >"$E/io_origin_after_right.txt"
cat "$E/io_origin_after_right.txt" | sed 's/^/  origin after   /'
.venv/bin/python - "$E" <<'PY'
import sys
e = sys.argv[1]
def load(p):
    return {k.rstrip(":"): v for k, v in (line.split() for line in open(p))}
b = load(f"{e}/io_origin_before_right.txt")
a = load(f"{e}/io_origin_after_right.txt")
d = {k: int(a[k]) - int(b[k]) for k in ("rchar", "wchar", "read_bytes", "write_bytes")}
print("origin " + "  ".join(f"{k} {d[k]:+d}" for k in d))
print("PASS the right token reached the origin" if d["rchar"] > 0 and d["write_bytes"] > 0
      else "FAIL the right-token request did not reach the origin")
PY

echo
echo "## 7. plain status"
$PLAIN scripts/tunnel_supervisor.sh status

echo
echo "## 8. plain stop, then plain start: the same defaults, no variable set"
$PLAIN scripts/tunnel_supervisor.sh stop
n=1
until $PLAIN scripts/tunnel_supervisor.sh start; do
    echo "plain start attempt $n exited non-zero (see the supervisor log); waiting 30s"
    n=$((n + 1))
    [ "$n" -gt 4 ] && { echo "plain start did not publish a URL in 4 attempts"; break; }
    sleep 30
done
echo "plain start attempts used: $n"
SPID=$(tr -dc 0-9 <reports/tunnel_gate.pid)
SCPID=$(tr -dc 0-9 <reports/tunnel.pid)
echo "gate pid after plain start: $SPID: $(tr '\0' ' ' <"/proc/$SPID/cmdline")"
echo "tunnel pid after plain start: $SCPID: $(tr '\0' ' ' <"/proc/$SCPID/cmdline")"
echo "url after plain start: $(cat reports/tunnel_url.txt)"
curl -s -o /dev/null -w 'gate 127.0.0.1:18000/health http %{http_code}\n' http://127.0.0.1:18000/health
echo "--- plain status after plain start ---"
$PLAIN scripts/tunnel_supervisor.sh status

echo
echo "## 9. the watchdog on its own: kill the gate again, run nothing, wait"
W1=$(tr -dc 0-9 <reports/tunnel_gate.pid)
echo "kill -TERM $W1"
kill -TERM "$W1"
sleep 1
curl -s -o /dev/null -w 'gate 127.0.0.1:18000/health http %{http_code} right after the kill\n' \
    --max-time 3 http://127.0.0.1:18000/health
i=0
while [ "$i" -lt 30 ]; do
    sleep 2
    i=$((i + 1))
    [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:18000/health)" = "200" ] && break
done
echo "seconds waited: $((i * 2))"
echo "gate pid now $(tr -dc 0-9 <reports/tunnel_gate.pid) (was $W1)"
echo "gate cmdline: $(tr '\0' ' ' <"/proc/$(tr -dc 0-9 <reports/tunnel_gate.pid)/cmdline")"
curl -s -o /dev/null -w 'gate 127.0.0.1:18000/health http %{http_code}\n' http://127.0.0.1:18000/health
echo "tunnel pid $(tr -dc 0-9 <reports/tunnel.pid) unchanged: $(tr '\0' ' ' <"/proc/$(tr -dc 0-9 <reports/tunnel.pid)/cmdline")"
echo "url $(cat reports/tunnel_url.txt)"
echo "--- supervisor log, last 8 lines ---"
tail -n 8 reports/tunnel_supervisor.log
