#!/usr/bin/env bash
# The interpreter matrix for the runbook section 9 smoke test.
#
# Why this exists: section 9's four figures were re-measured under a second interpreter
# by hand (T500) and under a third by hand again (T517). Each of those runs was a command
# typed from memory into a report, so nothing said the next operator would run the same
# rows, or that a row silently missing from a run would be noticed. This script runs the
# same target under every row and prints one table, so "green on three interpreters" is a
# command and an exit code rather than a sentence in a report.
#
# It runs `make check-smoke SMOKE_ARGS="--python <interpreter>"` from the repository root
# once per row, keeps each transcript, prints each row's interpreter path, version and
# waitress version, and exits non-zero if any row is red.
#
# Rows, in order, and why these three:
#   venv   the repository `.venv` (3.12 here) — the interpreter `scripts/smoke.sh` picks
#          first when no --python is given, so it is the developer path.
#   py312  3.12 — the interpreter the deploy's requirements-prod.txt is installed for
#          today, and the row T500 measured.
#   py314  3.14 — the interpreter the cp314 rpds-py hash in requirements-prod.txt exists
#          for (T517). Its presence here is the point: a row named python3.14 that no
#          longer starts the unit is a red matrix, not a footnote.
#
# Usage:
#   scripts/check_smoke_matrix.sh
#   PY314_PYTHON=/path/to/3.14/venv/bin/python scripts/check_smoke_matrix.sh
#   scripts/check_smoke_matrix.sh venv=.venv/bin/python py312=/opt/venv312/bin/python \
#       py314=/opt/venv314/bin/python
#   SMOKE_ARGS_EXTRA="--record-fixture /tmp/mutated_record.json" \
#       scripts/check_smoke_matrix.sh          # the negative run, for the red path
#
# A positional argument is `label=interpreter`, and the labels given replace the default
# rows entirely, so the same script can pin the exact installs a ticket measured. Inside
# a row, waitress and jsonschema must both import: web.wsgi imports jsonschema, and a row
# without it dies at startup with exit 2 instead of a smoke mismatch (the T500 finding).
#
# Exit codes:
#   0  every row green
#   1  at least one row red: a figure in scripts/smoke.sh did not match
#   2  the environment cannot form a matrix: a row is missing or not runnable, cannot
#      import waitress or jsonschema, or two labels resolve to the same interpreter, in
#      which case a "third row" would be a second run of the same binary.

set -uo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
VENV_PYTHON=${VENV_PYTHON:-$ROOT/.venv/bin/python}
PY312_PYTHON=${PY312_PYTHON:-python3.12}
PY314_PYTHON=${PY314_PYTHON:-python3.14}
SMOKE_ARGS_EXTRA=${SMOKE_ARGS_EXTRA:-}

labels=(venv py312 py314)
pythons=("$VENV_PYTHON" "$PY312_PYTHON" "$PY314_PYTHON")

if [ "$#" -gt 0 ]; then
    labels=()
    pythons=()
    for row in "$@"; do
        case $row in
            *=*) labels+=("${row%%=*}"); pythons+=("${row#*=}") ;;
            *)   labels+=("$(basename -- "$row")"); pythons+=("$row") ;;
        esac
    done
fi

resolve() {  # interpreter name -> absolute path, or empty when nothing answers to it
    local found
    case $1 in
        */*) [ -x "$1" ] && found=$1 ;;
        *)   found=$(command -v "$1" 2>/dev/null) ;;
    esac
    [ -n "$found" ] || return 0
    case $found in
        /*) printf '%s' "$found" ;;
        *)  printf '%s/%s' "$PWD" "$found" ;;
    esac
}

die() { printf 'matrix: %s\n' "$*" >&2; exit 2; }

[ -f "$ROOT/scripts/smoke.sh" ] || die "no scripts/smoke.sh under $ROOT"
[ -f "$ROOT/Makefile" ] || die "no Makefile under $ROOT"

# --- preflight: every row must be able to start the unit ------------------------------
# Identity is the environment, not the binary: two venvs on the same CPython share a
# realpath (venv/bin/python is a symlink to /usr/bin/python3.12), and they are still
# different rows because their site-packages differ. So a row is compared on
# (realpath, sys.prefix); a row that repeats an earlier one on both is the same install
# and the matrix has nothing to add.
declare -a real=()
for i in "${!labels[@]}"; do
    label=${labels[$i]}
    python=$(resolve "${pythons[$i]}")
    [ -n "$python" ] || die "row $label: no interpreter at '${pythons[$i]}'"
    "$python" -c 'import sys' >/dev/null 2>&1 || die "row $label: '$python' does not run"
    for module in waitress jsonschema; do
        "$python" -c "import $module" >/dev/null 2>&1 \
            || die "row $label: '$python' cannot import $module; the unit will not start. Install requirements-prod.txt into it, or pass label=interpreter for an install that has it."
    done
    pythons[$i]=$python
    real+=("$("$python" -c 'import os, sys; print(os.path.realpath(sys.executable) + "|" + sys.prefix)')")
done

for i in "${!real[@]}"; do
    for j in "${!real[@]}"; do
        [ "$i" -lt "$j" ] || continue
        [ "${real[$i]}" != "${real[$j]}" ] \
            || die "rows ${labels[$i]} and ${labels[$j]} are the same install (${real[$i]%%|*} in ${real[$i]#*|}); no matrix to run"
    done
done

workdir=$(mktemp -d "${TMPDIR:-/tmp}/smoke-matrix.XXXXXX") || exit 2
trap 'rm -rf "$workdir"' EXIT

interpreter_line() {  # one-line identity of the interpreter behind a row
    "$1" -c 'import sys; print(sys.executable, sys.version.split()[0])'
}

waitress_line() {
    "$1" -c 'import importlib.metadata as m; print("waitress " + m.version("waitress"))' \
        2>/dev/null || printf 'waitress not importable\n'
}

result_line() {  # last RESULT line of a smoke transcript, or an explicit absence
    grep -a '^RESULT ' "$1" 2>/dev/null | tail -1 || printf 'no RESULT line\n'
}

declare -a statuses=() results=()
cd "$ROOT" || exit 2
printf 'repository  : %s\n' "$ROOT"
printf 'HEAD        : %s\n' "$(git rev-parse --short=12 HEAD 2>/dev/null || printf 'not a git tree')"
printf 'smoke args  : %s\n' "${SMOKE_ARGS_EXTRA:-<none>}"
printf 'rows        : %s\n' "${labels[*]}"

for i in "${!labels[@]}"; do
    label=${labels[$i]}
    python=${pythons[$i]}
    log=$workdir/$label.log
    smoke_args="--python $python"
    [ -n "$SMOKE_ARGS_EXTRA" ] && smoke_args="$smoke_args $SMOKE_ARGS_EXTRA"
    printf '\n===== %s run =====\n' "$label"
    printf 'interpreter : %s\n' "$(interpreter_line "$python")"
    printf '%s\n' "waitress    : $(waitress_line "$python")"
    printf 'command     : make check-smoke SMOKE_ARGS="%s"\n' "$smoke_args"
    printf 'started     : %s\n\n' "$(date -Iseconds)"
    ( cd "$ROOT" && make check-smoke SMOKE_ARGS="$smoke_args" ) >"$log" 2>&1
    status=$?
    cat "$log"
    printf '\n----- %s run finished: exit %d at %s -----\n' \
        "$label" "$status" "$(date -Iseconds)"
    statuses+=("$status")
    results+=("$(result_line "$log")")
done

printf '\n===== matrix =====\n'
printf '%-7s %-6s %-10s %-12s %s\n' row label "make exit" interpreter "smoke result"
red=0
for i in "${!labels[@]}"; do
    verdict=ok
    [ "${statuses[$i]}" -eq 0 ] || { verdict=FAIL; red=1; }
    printf '%-7s %-6s %-10s %-12s %s\n' "$((i + 1))" "${labels[$i]}" \
        "${statuses[$i]}" \
        "$("${pythons[$i]}" -c 'import sys; print(sys.version.split()[0])')" "$verdict"
    printf '        %s\n' "${results[$i]}"
done

if [ "$red" -ne 0 ]; then
    printf '\nRESULT: red. at least one interpreter fails the section 9 smoke test.\n'
    exit 1
fi

printf '\nRESULT: green on %d interpreters.\n' "${#labels[@]}"
exit 0
