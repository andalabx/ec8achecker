#!/usr/bin/env bash
# Keep the public quick tunnel in front of the EC8AChecker origin alive when cloudflared
# exits on its own.
#
# T538's scripts/tunnel_restart.sh starts, stops and restarts the tunnel when a person asks.
# Nothing watches cloudflared, so if it exits the public URL answers 530 until someone notices.
# This script is that watcher: it starts cloudflared, records the pid and the URL under
# reports/, and when the child exits it logs the reason, records the exit code and starts a new
# tunnel, up to a bounded number of restarts. It gives up loudly instead of looping forever.
#
#   scripts/tunnel_supervisor.sh start     launch the supervisor itself, detached; wait for the
#                                          first URL and print it
#   scripts/tunnel_supervisor.sh stop      TERM the supervisor (it TERMs its child), then sweep
#   scripts/tunnel_supervisor.sh status    supervisor pid, tunnel pid, URL, origin, last exit
#   scripts/tunnel_supervisor.sh probe     GET <url>/health, assert 200 and record the commit
#   scripts/tunnel_supervisor.sh incarnations   print this run's pid/url/exit-code table
#   scripts/tunnel_supervisor.sh run       the supervision loop in the foreground
#
# Files written under reports/ (the state directory):
#
#   tunnel.pid                        current cloudflared pid (same path T538 uses)
#   tunnel_url.txt                    current public URL (same path T538 uses)
#   tunnel_url.prev.txt               the URL the previous incarnation published
#   tunnel_supervisor.pid             supervisor pid
#   tunnel_supervisor.exit            the supervisor's own exit status, written on exit
#   tunnel_supervisor.log             one line per event, UTC timestamped
#   tunnel_supervisor_incarnations.txt  incarnation, pid, url, started, exited, exit code, reason
#   tunnel_supervisor.d/inc-N.log     cloudflared's own log for incarnation N
#   tunnel_supervisor.stdout.log      anything the supervisor or its child writes to stdio
#
# Restart policy: EC8A_MAX_RESTARTS restarts (default 5), then exit 1 with a logged reason.
# A child that fails before publishing a URL more than EC8A_MAX_FAST_FAILS times in a row
# (default 3) is a crash loop, not a one-off: exit 2 with the reason, no more restarts.
# Restart delay EC8A_RESTART_DELAY seconds (default 3).
#
# The origin is not supervised. It is checked at startup and before every restart; if it is
# down at startup the supervisor refuses to start a tunnel that would only serve 502, and
# names the command that starts it.
#
# No Cloudflare account and no org change: `cloudflared tunnel --url` is a quick tunnel, so the
# hostname changes at every incarnation. No systemd unit, nothing enabled at boot.
#
# Knobs (env): EC8A_ORIGIN_PORT (8140), EC8A_SERVE_DIR (/home/liskov/work/t538-origin),
# EC8A_STATE_DIR (<repo>/reports), EC8A_MAX_RESTARTS (5), EC8A_MAX_FAST_FAILS (3),
# EC8A_FAST_FAIL_SECS (20), EC8A_RESTART_DELAY (3), EC8A_URL_WAIT (60),
# EC8A_PROBE_TRIES (24), EC8A_PROBE_WAIT (5), EC8A_EXPECT_COMMIT (unset: accept and record),
# CLOUDFLARED (PATH, else /tmp/cloudflared), PYTHON (<repo>/.venv/bin/python).
set -u
set -o pipefail

REPO_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
SELF=$REPO_DIR/scripts/tunnel_supervisor.sh
ORIGIN_PORT=${EC8A_ORIGIN_PORT:-8140}
SERVE_DIR=${EC8A_SERVE_DIR:-/home/liskov/work/t538-origin}
STATE_DIR=${EC8A_STATE_DIR:-$REPO_DIR/reports}
PYTHON=${PYTHON:-$REPO_DIR/.venv/bin/python}
EXPECT_COMMIT=${EC8A_EXPECT_COMMIT:-}
MAX_RESTARTS=${EC8A_MAX_RESTARTS:-5}
MAX_FAST_FAILS=${EC8A_MAX_FAST_FAILS:-3}
FAST_FAIL_SECS=${EC8A_FAST_FAIL_SECS:-20}
RESTART_DELAY=${EC8A_RESTART_DELAY:-3}
URL_WAIT=${EC8A_URL_WAIT:-60}
PROBE_TRIES=${EC8A_PROBE_TRIES:-24}
PROBE_WAIT=${EC8A_PROBE_WAIT:-5}

URL_FILE=$STATE_DIR/tunnel_url.txt
PREV_URL_FILE=$STATE_DIR/tunnel_url.prev.txt
PID_FILE=$STATE_DIR/tunnel.pid
ORIGIN_PID_FILE=$STATE_DIR/tunnel_origin.pid
ORIGIN_LOG=$STATE_DIR/tunnel_origin.log
PROBE_BODY=$STATE_DIR/tunnel_probe_body.txt
PROBE_HEAD=$STATE_DIR/tunnel_probe_head.txt

SUP_PID_FILE=$STATE_DIR/tunnel_supervisor.pid
SUP_EXIT_FILE=$STATE_DIR/tunnel_supervisor.exit
SUP_LOG=$STATE_DIR/tunnel_supervisor.log
SUP_STDOUT=$STATE_DIR/tunnel_supervisor.stdout.log
SUP_TSV=$STATE_DIR/tunnel_supervisor_incarnations.txt
SUP_LOCK=$STATE_DIR/tunnel_supervisor.lock
INC_DIR=$STATE_DIR/tunnel_supervisor.d

say() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { say "error: $*" >&2; exit 1; }

sup_log() { # one line to the event log and to the supervisor's own stdio
    local line
    line="$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"
    printf '%s\n' "$line" >>"$SUP_LOG" 2>/dev/null
    printf '%s\n' "$line" >&2
}

if [ -z "${CLOUDFLARED:-}" ]; then
    if command -v cloudflared >/dev/null 2>&1; then
        CLOUDFLARED=$(command -v cloudflared)
    elif [ -x /tmp/cloudflared ]; then
        CLOUDFLARED=/tmp/cloudflared
    else
        die "cloudflared not found on PATH and not at /tmp/cloudflared"
    fi
fi

rel() { case $1 in "$REPO_DIR"/*) printf '%s' "${1#"$REPO_DIR"/}" ;; *) printf '%s' "$1" ;; esac; }

read_pid() { [ -f "$1" ] && tr -dc '0-9' <"$1"; }

alive_as() { # pid, needle that must appear in /proc/<pid>/cmdline
    local pid=$1 needle=$2
    [ -n "$pid" ] || return 1
    [ -r "/proc/$pid/cmdline" ] || return 1
    tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null | grep -q -- "$needle"
}

origin_code() {
    curl -sS -o /dev/null -w '%{http_code}' --max-time 5 \
        "http://127.0.0.1:$ORIGIN_PORT/health" 2>/dev/null
}

# The supervisor is a plain background process; it does not need its own session per child,
# because it is already detached from the caller by `start`. A direct child is what makes
# `wait` able to return the real exit status, which is the whole point of this script.
launch_detached() { # pidfile logfile cmd...
    local pidfile=$1 logfile=$2 i=0
    shift 2
    rm -f "$pidfile"
    setsid sh -c 'p=$1; l=$2; shift 2; printf "%s\n" "$$" >"$p"; exec "$@" >>"$l" 2>&1' \
        sh "$pidfile" "$logfile" "$@" </dev/null &
    while [ ! -s "$pidfile" ] && [ "$i" -lt 50 ]; do
        sleep 0.1 2>/dev/null || sleep 1
        i=$((i + 1))
    done
    [ -s "$pidfile" ] || return 1
    tr -dc '0-9' <"$pidfile"
}

child_detail() { # incarnation log -> the last line that names a signal or an error, or nothing
    local line
    line=$(grep -ai 'signal' "$1" 2>/dev/null | tail -n 1)
    if [ -z "$line" ]; then
        line=$(grep -aiE 'panic|fatal|error|failed' "$1" 2>/dev/null | tail -n 1)
    fi
    [ -n "$line" ] || return 0
    printf '%s' "$line" | tr -s ' \t' ' ' | cut -c1-160
}

exit_reason() { # status -> a phrase a person can act on
    local c=$1
    if [ "$c" -eq 0 ]; then
        printf 'exited with status 0'
    elif [ "$c" -eq 127 ]; then
        printf 'exited with status 127 (the supervisor could not read a status)'
    elif [ "$c" -gt 128 ] && [ "$c" -lt 160 ]; then
        printf 'terminated by signal %d' "$((c - 128))"
    else
        printf 'exited with status %d' "$c"
    fi
}

# ---------------------------------------------------------------------------- supervisor

SHUTDOWN=0
CURRENT_PID=""

on_term() {
    SHUTDOWN=1
    if [ -n "$CURRENT_PID" ] && kill -0 "$CURRENT_PID" 2>/dev/null; then
        sup_log "signal received: TERM to cloudflared pid $CURRENT_PID, no restart"
        kill -TERM "$CURRENT_PID" 2>/dev/null
    else
        sup_log "signal received: no live cloudflared child, no restart"
    fi
}

on_exit() {
    local code=$?
    printf '%s\n' "$code" >"$SUP_EXIT_FILE" 2>/dev/null
    sup_log "supervisor pid $$ exiting with status $code (status also in $(rel "$SUP_EXIT_FILE"))"
}

wait_for_url() { # pid logfile -> sets URL_VALUE, URL_FAIL_REASON
    local pid=$1 logf=$2 ticks i=0
    URL_VALUE=""
    URL_FAIL_REASON=""
    ticks=$((URL_WAIT * 5))
    while [ "$i" -lt "$ticks" ]; do
        URL_VALUE=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$logf" 2>/dev/null | head -n 1)
        [ -n "$URL_VALUE" ] && return 0
        if ! kill -0 "$pid" 2>/dev/null; then
            URL_VALUE=""
            URL_FAIL_REASON="exited before publishing a URL"
            return 1
        fi
        sleep 0.2
        i=$((i + 1))
    done
    URL_VALUE=""
    URL_FAIL_REASON="no URL in its log after ${URL_WAIT}s (pid still alive, killed)"
    return 1
}

run_supervisor() {
    local incarnation=0 restarts=0 fast_fails=0
    local pid code reason started ended inc_log url_ok tick

    mkdir -p "$STATE_DIR" "$INC_DIR"
    exec 9>"$SUP_LOCK"
    if ! flock -n 9; then
        die "another supervisor holds $(rel "$SUP_LOCK"); run 'stop' first"
    fi
    trap on_term TERM INT
    trap on_exit EXIT

    : >"$SUP_STDOUT"
    printf '\n# run %s supervisor %s max_restarts %s origin 127.0.0.1:%s\n' \
        "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$$" "$MAX_RESTARTS" "$ORIGIN_PORT" >>"$SUP_TSV"
    sup_log "supervisor pid $$ started: $MAX_RESTARTS restarts allowed, ${RESTART_DELAY}s delay, child log dir $(rel "$INC_DIR")"

    # A pid file left by an earlier incarnation must not be adopted: refuse to run next to a
    # cloudflared this supervisor did not start.
    local existing
    existing=$(read_pid "$PID_FILE")
    if [ -n "$existing" ] && alive_as "$existing" cloudflared; then
        die "cloudflared pid $existing is already running (pid file $(rel "$PID_FILE")); stop it first"
    fi
    rm -f "$PID_FILE"

    local ocode
    ocode=$(origin_code)
    if [ "$ocode" != "200" ]; then
        die "origin 127.0.0.1:$ORIGIN_PORT answered http ${ocode:-none}, not 200; a tunnel over it would serve 502. Start it with: scripts/tunnel_restart.sh start"
    fi
    sup_log "origin 127.0.0.1:$ORIGIN_PORT answering 200"

    while :; do
        incarnation=$((incarnation + 1))
        inc_log=$INC_DIR/inc-$incarnation.log
        : >"$inc_log"
        URL_VALUE=""
        URL_FAIL_REASON=""
        url_ok=0

        if [ -f "$URL_FILE" ]; then mv -f "$URL_FILE" "$PREV_URL_FILE"; fi

        sup_log "incarnation $incarnation: starting cloudflared: $CLOUDFLARED tunnel --url http://127.0.0.1:$ORIGIN_PORT --no-autoupdate --protocol http2"
        # 9>&- : the child must not hold the supervisor's flock, or an orphan would keep the
        # next supervisor out of its own lock file forever.
        "$CLOUDFLARED" tunnel --url "http://127.0.0.1:$ORIGIN_PORT" --no-autoupdate \
            --protocol http2 --loglevel info >>"$inc_log" 2>&1 </dev/null 9>&- &
        CURRENT_PID=$!
        pid=$CURRENT_PID
        printf '%s\n' "$pid" >"$PID_FILE"
        started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
        sup_log "incarnation $incarnation: cloudflared pid $pid, log $(rel "$inc_log"), pid file $(rel "$PID_FILE")"

        if wait_for_url "$pid" "$inc_log"; then
            url_ok=1
            printf '%s\n' "$URL_VALUE" >"$URL_FILE"
            sup_log "incarnation $incarnation: url $URL_VALUE recorded in $(rel "$URL_FILE")"
        else
            if kill -0 "$pid" 2>/dev/null; then
                kill -TERM "$pid" 2>/dev/null
                tick=0
                while kill -0 "$pid" 2>/dev/null && [ "$tick" -lt 10 ]; do
                    sleep 1
                    tick=$((tick + 1))
                done
                kill -KILL "$pid" 2>/dev/null
            fi
        fi

        wait "$pid" 2>/dev/null
        code=$?
        ended=$(date -u +%Y-%m-%dT%H:%M:%SZ)
        reason=$(exit_reason "$code")
        detail=$(child_detail "$inc_log")
        case $detail in
            *[Ss]ignal*) reason="$reason; cloudflared log: $detail" ;;
            "") : ;;
            *) if [ "$code" -ne 0 ] && [ "$code" -lt 128 ]; then
                   reason="$reason; cloudflared log: $detail"
               fi ;;
        esac

        if [ "$url_ok" -eq 1 ]; then
            sup_log "incarnation $incarnation: pid $pid $reason (exit code $code) after publishing $(cat "$URL_FILE" 2>/dev/null || printf 'no URL')"
        else
            reason="$URL_FAIL_REASON, $reason"
            sup_log "incarnation $incarnation: pid $pid $reason (exit code $code)"
        fi
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
            "$incarnation" "$pid" "${URL_VALUE:-none}" "$started" "$ended" "$code" "$reason" >>"$SUP_TSV"

        if [ "$SHUTDOWN" = 1 ]; then
            sup_log "stop requested: exiting 0 after incarnation $incarnation without a restart"
            exit 0
        fi

        if [ "$url_ok" -ne 1 ]; then
            fast_fails=$((fast_fails + 1))
            if [ "$fast_fails" -ge "$MAX_FAST_FAILS" ]; then
                sup_log "giving up: $fast_fails consecutive incarnations failed before publishing a URL (EC8A_MAX_FAST_FAILS=$MAX_FAST_FAILS); exits 2, no tunnel is up"
                exit 2
            fi
        else
            fast_fails=0
        fi

        if [ "$restarts" -ge "$MAX_RESTARTS" ]; then
            sup_log "giving up: restart budget exhausted (EC8A_MAX_RESTARTS=$MAX_RESTARTS, $restarts restarts used); exits 1, no tunnel is up"
            exit 1
        fi
        restarts=$((restarts + 1))
        ocode=$(origin_code)
        sup_log "restart $restarts of $MAX_RESTARTS in ${RESTART_DELAY}s, because pid $pid $reason; origin 127.0.0.1:$ORIGIN_PORT http ${ocode:-none}"
        sleep "$RESTART_DELAY"
    done
}

# ---------------------------------------------------------------------------- commands

cmd_start() {
    local sup lines_before url i=0
    sup=$(read_pid "$SUP_PID_FILE")
    if [ -n "$sup" ] && alive_as "$sup" tunnel_supervisor.sh; then
        die "supervisor pid $sup is already running; run 'status' or 'stop' first"
    fi
    mkdir -p "$STATE_DIR" "$INC_DIR"
    rm -f "$SUP_EXIT_FILE"
    [ -f "$SUP_LOG" ] || : >"$SUP_LOG"
    lines_before=$(wc -l <"$SUP_LOG")
    sup=$(launch_detached "$SUP_PID_FILE" "$SUP_STDOUT" "$SELF" run) \
        || die "supervisor did not write its pid to $(rel "$SUP_PID_FILE") (see $(rel "$SUP_STDOUT"))"
    say "supervisor pid $sup recorded in $(rel "$SUP_PID_FILE")"
    while [ "$i" -lt $((URL_WAIT + 15)) ]; do
        url=$(tail -n +"$((lines_before + 1))" "$SUP_LOG" 2>/dev/null \
            | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | head -n 1)
        if [ -n "$url" ]; then
            say "tunnel url $url recorded in $(rel "$URL_FILE")"
            say "cloudflared pid $(read_pid "$PID_FILE") recorded in $(rel "$PID_FILE")"
            return 0
        fi
        if ! alive_as "$sup" tunnel_supervisor.sh; then
            say "supervisor exited before publishing a URL (status $(cat "$SUP_EXIT_FILE" 2>/dev/null || printf 'unknown')); last log lines:" >&2
            tail -n 6 "$SUP_LOG" >&2
            return 1
        fi
        sleep 1
        i=$((i + 1))
    done
    say "no URL within $((URL_WAIT + 15))s; the supervisor is still running as pid $sup, see $(rel "$SUP_LOG")" >&2
    return 1
}

cmd_stop() {
    local sup waited=0 cpid
    sup=$(read_pid "$SUP_PID_FILE")
    if [ -z "$sup" ]; then
        say "no supervisor pid in $(rel "$SUP_PID_FILE"); nothing to stop"
    elif ! alive_as "$sup" tunnel_supervisor.sh; then
        say "recorded supervisor pid $sup is not a running tunnel_supervisor.sh; dropping the stale record"
        rm -f "$SUP_PID_FILE"
    else
        say "TERM to supervisor pid $sup"
        kill -TERM "$sup" 2>/dev/null
        while alive_as "$sup" tunnel_supervisor.sh; do
            sleep 1
            waited=$((waited + 1))
            if [ "$waited" -ge 20 ]; then
                say "supervisor pid $sup still alive after 20s, sending KILL"
                kill -KILL "$sup" 2>/dev/null
                sleep 1
                break
            fi
        done
        if alive_as "$sup" tunnel_supervisor.sh; then
            say "error: supervisor pid $sup survived KILL" >&2
            return 1
        fi
        say "supervisor pid $sup gone after ${waited}s, exit status $(cat "$SUP_EXIT_FILE" 2>/dev/null || printf 'not recorded')"
        rm -f "$SUP_PID_FILE"
    fi

    # Sweep the child: the supervisor's own TERM should have taken it, but a KILLed supervisor
    # cannot, and an orphan on :$ORIGIN_PORT would keep publishing a URL nobody watches.
    cpid=$(read_pid "$PID_FILE")
    if [ -n "$cpid" ] && alive_as "$cpid" cloudflared; then
        say "TERM to orphaned cloudflared pid $cpid"
        kill -TERM "$cpid" 2>/dev/null
        waited=0
        while alive_as "$cpid" cloudflared && [ "$waited" -lt 10 ]; do
            sleep 1
            waited=$((waited + 1))
        done
        alive_as "$cpid" cloudflared && { kill -KILL "$cpid" 2>/dev/null; sleep 1; }
        alive_as "$cpid" cloudflared && { say "error: cloudflared pid $cpid survived KILL" >&2; return 1; }
        say "cloudflared pid $cpid gone"
    fi
    rm -f "$PID_FILE"
}

cmd_status() {
    local sup cpid url last
    sup=$(read_pid "$SUP_PID_FILE")
    cpid=$(read_pid "$PID_FILE")
    url=$(cat "$URL_FILE" 2>/dev/null || printf 'none')
    if [ -n "$sup" ] && alive_as "$sup" tunnel_supervisor.sh; then
        say "supervisor pid $sup running"
    else
        say "supervisor pid ${sup:-none} not running (last exit $(cat "$SUP_EXIT_FILE" 2>/dev/null || printf 'not recorded'))"
    fi
    if [ -n "$cpid" ] && alive_as "$cpid" cloudflared; then
        say "cloudflared pid $cpid running"
    else
        say "cloudflared pid ${cpid:-none} not running"
    fi
    say "url    $url"
    say "origin 127.0.0.1:$ORIGIN_PORT http $(origin_code)"
    last=$(awk -F'\t' '!/^#/ && NF>=7 {l=$0} END {print l}' "$SUP_TSV" 2>/dev/null)
    [ -n "$last" ] && say "last   ${last}"
    return 0
}

cmd_incarnations() {
    local live n
    [ -s "$SUP_TSV" ] || die "no $(rel "$SUP_TSV") yet; run 'start' first"
    awk -F'\t' 'BEGIN {printf "%-11s %-8s %-53s %-21s %-21s %-4s %s\n", "incarnation", "pid", "url", "started (UTC)", "exited (UTC)", "code", "reason"}
                /^#/ {next}
                NF >= 7 {printf "%-11s %-8s %-53s %-21s %-21s %-4s %s\n", $1, $2, $3, $4, $5, $6, $7}' "$SUP_TSV"
    # A row is written when an incarnation ends, so the live one has none yet. Show it from the
    # pid file rather than letting the table look one short of what is running.
    live=$(read_pid "$PID_FILE")
    if [ -n "$live" ] && alive_as "$live" cloudflared; then
        n=$(awk -F'\t' '/^#/ {c = 0; next} NF >= 7 {c++} END {print c + 1}' "$SUP_TSV")
        printf '%-11s %-8s %-53s %-21s %-21s %-4s %s\n' \
            "$n (live)" "$live" "$(cat "$URL_FILE" 2>/dev/null)" "running" "-" "-" "running, no exit yet"
    fi
    return 0
}

cmd_probe() {
    local url code tries=0 body commit
    url=$(cat "$URL_FILE" 2>/dev/null) || die "no url recorded in $(rel "$URL_FILE"); run 'start' first"
    while [ "$tries" -lt "$PROBE_TRIES" ]; do
        tries=$((tries + 1))
        code=$(curl -sS -D "$PROBE_HEAD" -o "$PROBE_BODY" -w '%{http_code}' \
            --max-time 20 "$url/health" 2>/dev/null)
        body=$(cat "$PROBE_BODY" 2>/dev/null)
        if [ "$code" = "200" ]; then
            commit=$(printf '%s' "$body" | sed -n 's/.*"commit": *"\([0-9a-f]\{7,40\}\)".*/\1/p')
            say "attempt $tries: HTTP 200 from $url/health"
            say "body: $body"
            [ -n "$commit" ] || die "health answered 200 without a commit field: $body"
            if [ -n "$EXPECT_COMMIT" ]; then
                case $body in
                    *"$EXPECT_COMMIT"*) say "commit $EXPECT_COMMIT confirmed" ;;
                    *) die "health answered 200 but the serving commit is not $EXPECT_COMMIT: $body" ;;
                esac
            else
                say "serving commit $commit"
            fi
            return 0
        fi
        say "attempt $tries: HTTP ${code:-no-response} from $url/health, retrying in ${PROBE_WAIT}s"
        sleep "$PROBE_WAIT"
    done
    die "no 200 from $url/health after $PROBE_TRIES attempts"
}

case "${1:-run}" in
    run) run_supervisor ;;
    start) cmd_start ;;
    stop) cmd_stop ;;
    status) cmd_status ;;
    incarnations) cmd_incarnations ;;
    probe) cmd_probe ;;
    *) die "usage: ${0##*/} {start|stop|status|probe|incarnations|run}" ;;
esac
