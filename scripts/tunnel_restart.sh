#!/usr/bin/env bash
# Start, stop and restart the public quick tunnel in front of the EC8AChecker origin,
# recording the tunnel URL and pid under reports/ so a restart is a script, not a memory.
#
#   scripts/tunnel_restart.sh start     launch cloudflared, record URL + pid
#   scripts/tunnel_restart.sh stop      kill the recorded pid (TERM, then KILL)
#   scripts/tunnel_restart.sh restart   stop, then start
#   scripts/tunnel_restart.sh state     print the recorded url / pid / origin
#   scripts/tunnel_restart.sh probe     GET <url>/health, assert 200 and the expected commit
#
# No Cloudflare account and no org change: `cloudflared tunnel --url` is a quick tunnel,
# which needs no credentials. Nothing here touches Tailscale.
#
# Knobs (env): EC8A_ORIGIN_PORT (default 8140), EC8A_SERVE_DIR (default
# /home/liskov/work/t538-origin), EC8A_STATE_DIR (default <repo>/reports),
# CLOUDFLARED (default: on PATH, else /tmp/cloudflared), EC8A_EXPECT_COMMIT,
# EC8A_PROBE_TRIES (default 24), EC8A_URL_WAIT (default 60).
set -u
set -o pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
ORIGIN_PORT=${EC8A_ORIGIN_PORT:-8140}
SERVE_DIR=${EC8A_SERVE_DIR:-/home/liskov/work/t538-origin}
STATE_DIR=${EC8A_STATE_DIR:-$REPO_DIR/reports}
PYTHON=${PYTHON:-$REPO_DIR/.venv/bin/python}
EXPECT_COMMIT=${EC8A_EXPECT_COMMIT:-edda3d3ee3c845ee00a4414fb71a355417229707}
PROBE_TRIES=${EC8A_PROBE_TRIES:-24}
URL_WAIT=${EC8A_URL_WAIT:-60}

URL_FILE=$STATE_DIR/tunnel_url.txt
PREV_URL_FILE=$STATE_DIR/tunnel_url.prev.txt
PID_FILE=$STATE_DIR/tunnel.pid
ORIGIN_PID_FILE=$STATE_DIR/tunnel_origin.pid
TUNNEL_LOG=$STATE_DIR/tunnel_cloudflared.log
ORIGIN_LOG=$STATE_DIR/tunnel_origin.log
PROBE_BODY=$STATE_DIR/tunnel_probe_body.txt
PROBE_HEAD=$STATE_DIR/tunnel_probe_head.txt

say() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { say "error: $*" >&2; exit 1; }

if [ -z "${CLOUDFLARED:-}" ]; then
    if command -v cloudflared >/dev/null 2>&1; then
        CLOUDFLARED=$(command -v cloudflared)
    elif [ -x /tmp/cloudflared ]; then
        CLOUDFLARED=/tmp/cloudflared
    else
        die "cloudflared not found on PATH and not at /tmp/cloudflared"
    fi
fi
mkdir -p "$STATE_DIR"

# Launch in its own session with its own stdio, so the server outlives this shell and cannot
# hold the caller's pipes open. The child writes its own pid before exec'ing: setsid's pid is
# only the right one when setsid did not fork.
launch_detached() {
    local pidfile=$1 logfile=$2
    shift 2
    rm -f "$pidfile"
    setsid sh -c 'p=$1; l=$2; shift 2; printf "%s\n" "$$" >"$p"; exec "$@" >>"$l" 2>&1' \
        sh "$pidfile" "$logfile" "$@" </dev/null &
    local i=0
    while [ ! -s "$pidfile" ] && [ "$i" -lt 50 ]; do
        sleep 0.1 2>/dev/null || sleep 1
        i=$((i + 1))
    done
    [ -s "$pidfile" ] || die "child never wrote its pid to $pidfile (log $logfile)"
    cat "$pidfile"
}

origin_health_local() {
    curl -sS -o /dev/null -w '%{http_code}' --max-time 5 \
        "http://127.0.0.1:$ORIGIN_PORT/health" 2>/dev/null
}

alive_as() { # pid, needle that must appear in /proc/<pid>/cmdline
    local pid=$1 needle=$2
    [ -n "$pid" ] || return 1
    [ -r "/proc/$pid/cmdline" ] || return 1
    tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null | grep -q -- "$needle"
}

recorded_pid() {
    [ -f "$PID_FILE" ] && tr -dc '0-9' <"$PID_FILE"
}

start_origin() {
    local code pid waited=0 commit
    code=$(origin_health_local)
    if [ "$code" = "200" ]; then
        say "origin already answering on 127.0.0.1:$ORIGIN_PORT"
        return 0
    fi
    [ -d "$SERVE_DIR/web" ] || die "origin tree $SERVE_DIR has no web/ package"
    say "starting origin: $PYTHON -m waitress --listen=127.0.0.1:$ORIGIN_PORT web.wsgi:application (cwd $SERVE_DIR)"
    pid=$( cd "$SERVE_DIR" && launch_detached "$ORIGIN_PID_FILE" "$ORIGIN_LOG" \
        "$PYTHON" -m waitress --listen="127.0.0.1:$ORIGIN_PORT" --threads=4 \
        --ident=ec8achecker --no-expose-tracebacks web.wsgi:application ) \
        || die "origin did not start (see $ORIGIN_LOG)"
    until [ "$(origin_health_local)" = "200" ]; do
        sleep 1
        waited=$((waited + 1))
        [ "$waited" -ge 30 ] && die "origin did not answer /health within 30s (see $ORIGIN_LOG)"
    done
    commit=$(curl -sS --max-time 5 "http://127.0.0.1:$ORIGIN_PORT/health" \
        | sed -n 's/.*"commit": "\([0-9a-f]*\)".*/\1/p')
    say "origin up, pid $pid, serving commit $commit"
}

start_tunnel() {
    local pid url waited=0 existing
    existing=$(recorded_pid)
    if alive_as "$existing" cloudflared; then
        die "cloudflared pid $existing is already running (run 'stop' first)"
    fi
    start_origin
    : >"$TUNNEL_LOG"
    say "starting tunnel: $CLOUDFLARED tunnel --url http://127.0.0.1:$ORIGIN_PORT --no-autoupdate --protocol http2"
    pid=$(launch_detached "$PID_FILE" "$TUNNEL_LOG" "$CLOUDFLARED" tunnel \
        --url "http://127.0.0.1:$ORIGIN_PORT" --no-autoupdate --protocol http2 \
        --loglevel info) || die "cloudflared did not start (see $TUNNEL_LOG)"
    say "cloudflared pid $pid, log $TUNNEL_LOG"

    while [ "$waited" -lt "$URL_WAIT" ]; do
        url=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$TUNNEL_LOG" | head -n 1)
        [ -n "$url" ] && break
        alive_as "$pid" cloudflared || die "cloudflared exited before printing a URL (see $TUNNEL_LOG)"
        sleep 1
        waited=$((waited + 1))
    done
    [ -n "$url" ] || die "no trycloudflare URL in the log after ${URL_WAIT}s (see $TUNNEL_LOG)"
    printf '%s\n' "$url" >"$URL_FILE"
    say "url $url recorded in $URL_FILE"
    say "pid $pid recorded in $PID_FILE"
}

stop_tunnel() {
    local pid waited=0
    pid=$(recorded_pid)
    if [ -z "$pid" ]; then
        say "no pid recorded in $PID_FILE; nothing to stop"
        return 0
    fi
    if ! alive_as "$pid" cloudflared; then
        say "recorded pid $pid is not a running cloudflared; dropping the stale record"
        rm -f "$PID_FILE"
        return 0
    fi
    say "TERM to cloudflared pid $pid"
    kill -TERM "$pid" 2>/dev/null
    while alive_as "$pid" cloudflared; do
        sleep 1
        waited=$((waited + 1))
        if [ "$waited" -ge 15 ]; then
            say "pid $pid still alive after 15s, sending KILL"
            kill -KILL "$pid" 2>/dev/null
            sleep 1
            break
        fi
    done
    alive_as "$pid" cloudflared && die "pid $pid survived KILL"
    say "pid $pid gone after ${waited}s"
    if [ -f "$URL_FILE" ]; then mv -f "$URL_FILE" "$PREV_URL_FILE"; fi
    rm -f "$PID_FILE"
}

probe() {
    local url code tries=0 body
    url=$(cat "$URL_FILE" 2>/dev/null) || die "no url recorded; run 'start' first"
    while [ "$tries" -lt "$PROBE_TRIES" ]; do
        tries=$((tries + 1))
        code=$(curl -sS -D "$PROBE_HEAD" -o "$PROBE_BODY" -w '%{http_code}' \
            --max-time 20 "$url/health" 2>/dev/null)
        body=$(cat "$PROBE_BODY" 2>/dev/null)
        if [ "$code" = "200" ]; then
            say "attempt $tries: HTTP 200 from $url/health"
            say "body: $body"
            case "$body" in
                *"$EXPECT_COMMIT"*) say "commit $EXPECT_COMMIT confirmed" ;;
                *) die "health answered 200 but the commit is not $EXPECT_COMMIT: $body" ;;
            esac
            return 0
        fi
        say "attempt $tries: HTTP ${code:-no-response} from $url/health, retrying in 5s"
        sleep 5
    done
    die "no 200 from $url/health after $PROBE_TRIES attempts"
}

case "${1:-}" in
    start)   start_tunnel ;;
    stop)    stop_tunnel ;;
    restart) stop_tunnel; start_tunnel ;;
    state)
        say "url    $(cat "$URL_FILE" 2>/dev/null || echo none)"
        say "pid    $(recorded_pid || echo none)"
        say "origin 127.0.0.1:$ORIGIN_PORT http $(origin_health_local)" ;;
    probe)   probe ;;
    *) die "usage: ${0##*/} {start|stop|restart|state|probe}" ;;
esac
