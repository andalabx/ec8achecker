#!/usr/bin/env bash
# The two-interpreter Pillow matrix for `make check`.
#
# Why this exists: the pixel budget in reader/pipeline.py reads a PNG IHDR or JPEG SOFn
# from the file's own bytes. It used to ask Pillow, with Image.open(), and that guard
# passed a 900,000,000 px header-only JPEG straight to the extractor on Pillow 10.2
# while refusing it on Pillow 13.0. A single green run therefore proved nothing: the
# suite has to be green on both interpreters, and this script is the thing that says so.
#
# It runs `make check` twice from the repository root, once with SYSTEM_PYTHON
# (/usr/bin/python3 by default) and once with VENV_PYTHON, prints each interpreter path,
# version and Pillow version, keeps each transcript, and exits non-zero if either run is
# red.
#
# Usage:
#   scripts/check_pillow_matrix.sh
#   SYSTEM_PYTHON=/usr/bin/python3 VENV_PYTHON=/path/to/venv/bin/python3 \
#       scripts/check_pillow_matrix.sh
#
# Exit codes:
#   0  both runs green
#   1  at least one run red
#   2  the environment cannot form a matrix: an interpreter is missing or not runnable,
#      or both names resolve to the same interpreter, in which case "green" would only
#      mean one interpreter was tested twice.

set -uo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
SYSTEM_PYTHON=${SYSTEM_PYTHON:-/usr/bin/python3}
VENV_PYTHON=${VENV_PYTHON:-}

if [ -z "$VENV_PYTHON" ]; then
    if [ -x "$ROOT/.venv/bin/python3" ]; then
        VENV_PYTHON=$ROOT/.venv/bin/python3
    else
        VENV_PYTHON=$(command -v python3 || true)
    fi
fi

if [ -z "$VENV_PYTHON" ]; then
    printf 'no venv interpreter: set VENV_PYTHON or put python3 on PATH\n' >&2
    exit 2
fi

for python in "$SYSTEM_PYTHON" "$VENV_PYTHON"; do
    if [ ! -x "$python" ]; then
        printf 'interpreter is missing or not executable: %s\n' "$python" >&2
        exit 2
    fi
    if ! "$python" -c 'import sys' >/dev/null 2>&1; then
        printf 'interpreter does not run: %s\n' "$python" >&2
        exit 2
    fi
done

system_real=$("$SYSTEM_PYTHON" -c 'import os, sys; print(os.path.realpath(sys.executable))')
venv_real=$("$VENV_PYTHON" -c 'import os, sys; print(os.path.realpath(sys.executable))')
if [ "$system_real" = "$venv_real" ]; then
    printf 'both names resolve to the same interpreter (%s); no matrix to run\n' \
        "$system_real" >&2
    exit 2
fi

workdir=$(mktemp -d "${TMPDIR:-/tmp}/pillow-matrix.XXXXXX") || exit 2
trap 'rm -rf "$workdir"' EXIT

interpreter_line() {  # one-line identity of the interpreter behind a name
    "$1" -c 'import sys; print(sys.executable, sys.version.split()[0])'
}

pillow_line() {  # Pillow version, or an explicit absence
    "$1" -c 'import PIL; print("Pillow " + PIL.__version__)' 2>/dev/null \
        || printf 'Pillow not importable\n'
}

run_suite() {  # name python logfile -> prints the header, leaves transcript in logfile
    local name=$1 python=$2 log=$3
    printf '\n===== %s run =====\n' "$name"
    printf 'interpreter : %s\n' "$(interpreter_line "$python")"
    printf '%s\n' "Pillow      : $(pillow_line "$python")"
    printf 'command     : make check PYTHON=%s\n' "$python"
    printf 'started     : %s\n\n' "$(date -Iseconds)"
    ( cd "$ROOT" && make check PYTHON="$python" ) >"$log" 2>&1
    local status=$?
    cat "$log"
    printf '\n----- %s run finished: exit %d at %s -----\n' \
        "$name" "$status" "$(date -Iseconds)"
    return $status
}

cd "$ROOT" || exit 2
printf 'repository  : %s\n' "$ROOT"
printf 'HEAD        : %s\n' "$(git rev-parse --short HEAD 2>/dev/null || printf 'not a git tree')"
printf 'make target : %s\n' "$(make -n check 2>/dev/null | head -1)"

run_suite system "$SYSTEM_PYTHON" "$workdir/system.log"
system_status=$?
run_suite venv "$VENV_PYTHON" "$workdir/venv.log"
venv_status=$?

printf '\n===== matrix =====\n'
printf '%-7s %-9s %s\n' run "make exit" "interpreter, version, Pillow"
for pair in "system:$system_status:$SYSTEM_PYTHON" "venv:$venv_status:$VENV_PYTHON"; do
    name=${pair%%:*}
    rest=${pair#*:}
    status=${rest%%:*}
    python=${rest#*:}
    verdict=fail
    [ "$status" -eq 0 ] && verdict=ok
    printf '%-7s %-9s %s (%s)\n' "$name" "$status" \
        "$(interpreter_line "$python") $(pillow_line "$python")" "$verdict"
done

if [ "$system_status" -ne 0 ] || [ "$venv_status" -ne 0 ]; then
    printf '\nRESULT: red. at least one interpreter fails make check.\n'
    exit 1
fi

printf '\nRESULT: green on both interpreters.\n'
exit 0
