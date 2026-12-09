#!/usr/bin/env bash
# Runbook section 9 as a script: one POST /extract, then the pinned body.
#
# Why this exists: section 9 of deploy/HOST_RUNBOOK.md tells an operator to make one
# request and compare the answer to 1122 bytes with sha256 f23881b5...5363f1. That is a
# comparison a human does by eye and gets wrong at 3am. This script does the same request
# against the same entry point under the same server and the unit's flags, compares
# status, Server header, byte count and hash, and exits non-zero if any of the four is
# off. A green run says the deploy answers the T432/T440/T447 body; a red one says which
# of the four figures moved, and prints the tree it tested so the operator can tell a
# wrong tree from a broken app before debugging the app.
#
# The body is served by `waitress` and loaded as `web.wsgi:application`, which is what
# deploy/ec8achecker.service runs. The flags below are the unit's, so a pass here is a
# pass against the flags the service starts with, not against a default waitress.
#
# `--record-fixture` exists for the negative run only. The extractor behind the route is
# `stub_extract`, which returns `fixtures/sample_record.json` and ignores the uploaded
# image's bytes, so the only way to move the body while keeping a 200 is to point the stub
# at a different record. That path serves the same `web.wsgi:application` object through
# `waitress.serve()` with the same adjustments, and the transcript prints which path ran.
#
# Usage:
#   scripts/smoke.sh                            # the pinned run; exit 0 means PASS
#   scripts/smoke.sh --python .venv/bin/python --port 18500
#   scripts/smoke.sh --fixture fixtures/sample_sheet_stub.png
#   scripts/smoke.sh --record-fixture /tmp/mutated_record.json   # negative run
#
# Exit codes:
#   0  every check passed
#   1  at least one check failed (status, Server header, byte count, sha256)
#   2  setup: no usable interpreter, no fixture, server never came up
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$HERE"

# `POST /extract` is gated on a bearer token, read from EC8A_EXTRACT_TOKEN when the app is
# built. This script starts the server it talks to, on loopback, so it states the token for
# both halves of one run; a deployment takes its own from the unit's environment. The value
# is a loopback test value and is not a credential for any host.
export EC8A_EXTRACT_TOKEN=${EC8A_EXTRACT_TOKEN:-ec8a-smoke-loopback}

ROUTE=/extract
FIELD=image
FIXTURE=$HERE/fixtures/sample_sheet_stub.png
RECORD_FIXTURE=
PYTHON=
HOST=127.0.0.1
PORT=0
READY_TIMEOUT=20

# Section 9's four figures, pinned once here so the runbook and this script cannot drift
# without one of them going red.
EXPECT_STATUS=200
EXPECT_SERVER=ec8achecker
EXPECT_BYTES=1122
EXPECT_SHA256=f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1

# The unit's waitserver adjustments, verbatim from deploy/ec8achecker.service.
THREADS=4
BACKLOG=64
CONNECTION_LIMIT=64
CHANNEL_TIMEOUT=30
CLEANUP_INTERVAL=10
MAX_REQUEST_BODY_SIZE=22020096
MAX_REQUEST_HEADER_SIZE=65536

usage() {
    sed -n '27,36p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
    case $1 in
        --python) PYTHON=${2:?--python needs a value}; shift 2 ;;
        --host) HOST=${2:?--host needs a value}; shift 2 ;;
        --port) PORT=${2:?--port needs a value}; shift 2 ;;
        --fixture) FIXTURE=${2:?--fixture needs a value}; shift 2 ;;
        --record-fixture) RECORD_FIXTURE=${2:?--record-fixture needs a value}; shift 2 ;;
        --timeout) READY_TIMEOUT=${2:?--timeout needs a value}; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "smoke: unknown argument '$1'" >&2; usage >&2; exit 2 ;;
    esac
done

WORK=$(mktemp -d "${TMPDIR:-/tmp}/t485-smoke.XXXXXX")
SERVER_PID=
cleanup() {
    if [[ -n $SERVER_PID ]] && kill -0 "$SERVER_PID" 2>/dev/null; then
        kill "$SERVER_PID" 2>/dev/null || true
        wait "$SERVER_PID" 2>/dev/null || true
    fi
    rm -rf "$WORK"
}
trap cleanup EXIT

die() { echo "smoke: $*" >&2; exit 2; }

# --- preflight -----------------------------------------------------------------------
[[ -f $FIXTURE ]] || die "no fixture at $FIXTURE"
if [[ -n $RECORD_FIXTURE ]]; then
    [[ -f $RECORD_FIXTURE ]] || die "no record fixture at $RECORD_FIXTURE"
fi

if [[ -z $PYTHON ]]; then
    if [[ -x $HERE/.venv/bin/python ]] && "$HERE/.venv/bin/python" -c 'import waitress' >/dev/null 2>&1; then
        PYTHON=$HERE/.venv/bin/python
    elif command -v python3.12 >/dev/null 2>&1 && python3.12 -c 'import waitress' >/dev/null 2>&1; then
        PYTHON=python3.12
    elif command -v python3 >/dev/null 2>&1 && python3 -c 'import waitress' >/dev/null 2>&1; then
        PYTHON=python3
    else
        die "no interpreter with waitress; pass --python /srv/ec8achecker/venv/bin/python"
    fi
fi
[[ -x $PYTHON ]] || command -v "$PYTHON" >/dev/null 2>&1 || die "no interpreter at $PYTHON"
WAITRESS_VERSION=$("$PYTHON" -c 'import importlib.metadata as m; print(m.version("waitress"))' 2>/dev/null) \
    || die "$PYTHON cannot import waitress"

if [[ $PORT == 0 ]]; then
    PORT=$("$PYTHON" - "$HOST" <<'PY'
import socket, sys
with socket.socket() as probe:
    probe.bind((sys.argv[1], 0))
    print(probe.getsockname()[1])
PY
)
fi
BASE_URL="http://$HOST:$PORT"
FIXTURE_SHA256=$(sha256sum "$FIXTURE" | cut -d' ' -f1)
GIT_HEAD=$(git rev-parse --short=12 HEAD 2>/dev/null || echo 'no git HEAD')
GIT_SUBJECT=$(git log -1 --format=%s 2>/dev/null || echo '')

# --- start the server ----------------------------------------------------------------
LOG=$WORK/waitress.log
if [[ -n $RECORD_FIXTURE ]]; then
    export HOST PORT SMOKE_RECORD_FIXTURE=$RECORD_FIXTURE
    launcher=$(cat <<'PY'
import logging, os
import reader.pipeline as pipeline
from pathlib import Path
pipeline.STUB_RECORD_PATH = Path(os.environ["SMOKE_RECORD_FIXTURE"])
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
from waitress import serve
import web.wsgi as wsgi
serve(
    wsgi.application,
    host=os.environ["HOST"],
    port=int(os.environ["PORT"]),
    threads=4,
    backlog=64,
    connection_limit=64,
    channel_timeout=30,
    cleanup_interval=10,
    max_request_body_size=22020096,
    max_request_header_size=65536,
    ident="ec8achecker",
    expose_tracebacks=False,
)
PY
)
    SERVER_CMD=("$PYTHON" -c "$launcher")
    SERVER_FORM="$PYTHON -c <launcher: waitress.serve(web.wsgi.application) with the unit's adjustments>"
else
    SERVER_CMD=("$PYTHON" -m waitress
        --listen="$HOST:$PORT"
        --threads="$THREADS"
        --backlog="$BACKLOG"
        --connection-limit="$CONNECTION_LIMIT"
        --channel-timeout="$CHANNEL_TIMEOUT"
        --cleanup-interval="$CLEANUP_INTERVAL"
        --max-request-body-size="$MAX_REQUEST_BODY_SIZE"
        --max-request-header-size="$MAX_REQUEST_HEADER_SIZE"
        --ident="$EXPECT_SERVER"
        --no-expose-tracebacks
        web.wsgi:application)
    SERVER_FORM="${SERVER_CMD[*]}"
fi

"${SERVER_CMD[@]}" >"$LOG" 2>&1 &
SERVER_PID=$!

ready=0
for _ in $(seq 1 $((READY_TIMEOUT * 50))); do
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
        echo "smoke: server exited before it bound; log:" >&2
        cat "$LOG" >&2
        exit 2
    fi
    if "$PYTHON" - "$HOST" "$PORT" <<'PY' >/dev/null 2>&1
import socket, sys
with socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=0.5):
    pass
PY
    then
        ready=1
        break
    fi
    sleep 0.02
done
if [[ $ready -ne 1 ]]; then
    echo "smoke: server never accepted a connection in ${READY_TIMEOUT}s; log:" >&2
    cat "$LOG" >&2
    exit 2
fi

# --- the one request -----------------------------------------------------------------
HDR=$WORK/headers.txt
BODY=$WORK/body.bin
STATUS=$(curl -sS --max-time 60 -X POST \
    -H "Authorization: Bearer $EC8A_EXTRACT_TOKEN" \
    -F "$FIELD=@$FIXTURE" \
    -D "$HDR" -o "$BODY" \
    -w '%{http_code}' \
    "$BASE_URL$ROUTE") || die "curl could not complete the request to $BASE_URL$ROUTE"

BODY_BYTES=$(wc -c < "$BODY" | tr -d ' ')
BODY_SHA256=$(sha256sum "$BODY" | cut -d' ' -f1)
HEADER_SERVER=$(awk 'BEGIN{IGNORECASE=1} /^Server:/ {sub(/^[Ss]erver:[ \t]*/, ""); sub(/\r$/, ""); print; exit}' "$HDR")

# --- the report ----------------------------------------------------------------------
failures=0
check() {  # check <label> <expected> <actual>
    if [[ $2 == "$3" ]]; then
        printf '  %-14s %-8s %s\n' "$1" PASS "$3"
    else
        printf '  %-14s %-8s %s  (expected %s)\n' "$1" FAIL "$3" "$2"
        failures=$((failures + 1))
    fi
}

echo "T485 smoke test — runbook section 9, one POST $ROUTE"
echo
echo "== 0. tree"
printf '  %-18s %s\n' 'git HEAD' "$GIT_HEAD $GIT_SUBJECT"
printf '  %-18s %s\n' 'entry point' 'web.wsgi:application'
printf '  %-18s %s\n' 'interpreter' "$("$PYTHON" -c 'import sys; print(sys.executable, sys.version.split()[0])')"
printf '  %-18s %s\n' 'waitress' "$WAITRESS_VERSION"
printf '  %-18s %s\n' 'fixture' "$FIXTURE"
printf '  %-18s %s\n' 'fixture sha256' "$FIXTURE_SHA256"
if [[ -n $RECORD_FIXTURE ]]; then
    printf '  %-18s %s\n' 'record fixture' "$RECORD_FIXTURE (not the pinned fixtures/sample_record.json)"
fi
echo
echo "== 1. server"
printf '  %-18s %s\n' 'command' "$SERVER_FORM"
printf '  %-18s %s\n' 'pid' "$SERVER_PID"
printf '  %-18s %s\n' 'bind' "$BASE_URL"
while IFS= read -r line; do printf '  log: %s\n' "$line"; done < "$LOG"
echo
echo "== 2. the request"
printf '  %-18s %s\n' 'command' "curl -sS -X POST -H 'Authorization: Bearer <EC8A_EXTRACT_TOKEN>' -F $FIELD=@$FIXTURE $BASE_URL$ROUTE"
printf '  %-18s %s\n' 'response headers' "$(tr -d '\r' < "$HDR" | tr '\n' '|' | sed 's/|$//')"
echo
echo "== 3. the four figures"
check 'status' "$EXPECT_STATUS" "$STATUS"
check 'Server header' "$EXPECT_SERVER" "${HEADER_SERVER:-<absent>}"
check 'body bytes' "$EXPECT_BYTES" "$BODY_BYTES"
check 'body sha256' "$EXPECT_SHA256" "$BODY_SHA256"
echo
echo "== 4. body"
if [[ $BODY_BYTES -le 4096 ]]; then
    "$PYTHON" - "$BODY" <<'PY'
import json, sys
raw = open(sys.argv[1], 'rb').read()
try:
    record = json.loads(raw)
except ValueError as exc:
    print(f"  not JSON: {exc}")
else:
    print("  keys     " + ",".join(sorted(record)))
    print(f"  sheet_id {record.get('sheet_id')}  status {record.get('status')}")
PY
else
    echo "  (body past 4096 bytes, not printed)"
fi
echo
if [[ $failures -eq 0 ]]; then
    echo "RESULT PASS — 200, Server: $EXPECT_SERVER, $EXPECT_BYTES bytes, sha256 $EXPECT_SHA256"
    exit 0
fi
echo "RESULT FAIL — $failures of 4 checks did not match section 9's figures"
if [[ $BODY_SHA256 != "$EXPECT_SHA256" && $STATUS == "$EXPECT_STATUS" ]]; then
    echo "  the route answered 200 with a different body: compare $GIT_HEAD before debugging the app"
fi
exit 1
