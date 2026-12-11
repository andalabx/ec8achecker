#!/usr/bin/env bash
# Land the seven-ref set of evidence/DEPLOY_HANDOFF_BEARER.md (packet commit 7e40311, T599).
#
# Why this exists: the packet names one push order in section 5 and one rollback in section 12,
# and nothing checks either. Section 5's command is seven refspecs typed by hand; the two facts
# that make it safe -- every tip is still the commit the packet measured, and the remote is
# still the 15-head remote the packet read -- live only in prose. This script turns both into
# exit codes, defaults to `git push --dry-run`, and refuses the real push unless it is asked
# for twice (--push and LANDING_PUSH_CONFIRM=yes).
#
# The ancestry gate the ticket asks for, "every ref is a descendant of d304277", is true of two
# rows and false of five, as the packet measures in section 5: t534, t538, t541, t549 and t552
# are the commits d304277 sits on top of, and t552 is the sibling leaf forked at b33055a. A
# literal check would refuse the real set and pass a set with the fork flattened. So the gate is
# the packet's measured one: for each row, the row's merge base with d304277 and the yes/no of
# `git merge-base --is-ancestor d304277 <tip>` must both equal the packet's value. A rewritten
# tip, a substituted ref, or a t552 that suddenly "descends" from d304277 moves one of those
# two numbers and turns the row red. The two rows that must contain d304277 are named in the
# table's last column, so the check is still "d304277 is where the packet says it is".
#
# Checks, all of them before any push command runs:
#   1  the remote named by --remote exists in this repository
#   2  per row: the local ref exists, its tip, its first parent, its merge base with d304277 and
#      whether d304277 is an ancestor of the tip all equal the packet's values; the tip descends
#      from the set base edda3d3
#   3  the packet commit (git log -1 -- evidence/DEPLOY_HANDOFF_BEARER.md) is an ancestor of the
#      last row's tip, which is the ref the packet says carries it
#   4  per adjacent pair: row i's first parent is an ancestor of row i+1's tip, so the refspecs
#      in this order carry every object once
#   5  `git ls-remote --heads` equals evidence/landing_set_remote_7e40311.txt byte for byte,
#      and none of the seven branch names is on the remote yet
#
# Usage:
#   scripts/land_bearer_set.sh                    # preflight, then one `git push --dry-run`
#   scripts/land_bearer_set.sh --one-by-one       # seven dry-run pushes, one ref each, in order
#   scripts/land_bearer_set.sh --push             # real push; also needs LANDING_PUSH_CONFIRM=yes
#   scripts/land_bearer_set.sh --table FILE       # use another row table (the red-path demo)
#   scripts/land_bearer_set.sh --snapshot FILE    # compare the remote against another snapshot
#   scripts/land_bearer_set.sh --remote NAME      # remote to push to (default: github)
#
# Exit codes:
#   0  preflight green and the dry run (or the confirmed push) exited 0
#   1  preflight red: a row, the packet link, the order or the remote does not match the packet
#   2  the environment cannot run the check: no git repo, no such remote, no rows, bad table,
#      or `git ls-remote` could not read the remote
#   3  --push was given without LANDING_PUSH_CONFIRM=yes; nothing was pushed
#
# This script never writes to the remote on its own. --push is the only path that can, and it
# prints the rollback line before it runs.

set -uo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
REMOTE=${LANDING_REMOTE:-github}
SNAPSHOT=${LANDING_SNAPSHOT:-$ROOT/evidence/landing_set_remote_7e40311.txt}
PACKET=evidence/DEPLOY_HANDOFF_BEARER.md
BASE=edda3d3ee3c845ee00a4414fb71a355417229707
TARGET=d3042775a784aafbae071c00a64860bbaeccd428
TABLE=
MODE=dry-run

usage() {
    sed -n '3,50p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
    case $1 in
        --dry-run)    MODE=dry-run ;;
        --one-by-one) MODE=one-by-one ;;
        --push)       MODE=push ;;
        --table)      TABLE=${2:?--table needs a path}; shift ;;
        --snapshot)   SNAPSHOT=${2:?--snapshot needs a path}; shift ;;
        --remote)     REMOTE=${2:?--remote needs a name}; shift ;;
        -h|--help)    usage; exit 0 ;;
        *)            printf 'unknown argument: %s\n\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

# The packet's own numbers, section 3 and section 5, one row per refspec in push order:
#   name | tip | first parent | merge base with d304277 | is d304277 an ancestor of the tip
rows() {
    cat <<'ROWS'
# name|tip|first parent|merge base with d304277|d304277 is an ancestor
t534-public-bind|736e7cbd6abb69d29d0d865b8be9e9daca489fc2|edda3d3ee3c845ee00a4414fb71a355417229707|736e7cbd6abb69d29d0d865b8be9e9daca489fc2|no
t538-tunnel-restart|10880cac4eee825aaf12f8ad04c6acc6353767b4|736e7cbd6abb69d29d0d865b8be9e9daca489fc2|10880cac4eee825aaf12f8ad04c6acc6353767b4|no
t541-tunnel-runbook|81f8aeb1bac72369a8445f71a533895fc21b0f53|7072cf0f7d9ed2f8f3257cbc33193cc14cf5dc2e|81f8aeb1bac72369a8445f71a533895fc21b0f53|no
t549-tunnel-supervisor|db6102f6679bb2f6385a4398fe577081aaa7cdba|81f8aeb1bac72369a8445f71a533895fc21b0f53|db6102f6679bb2f6385a4398fe577081aaa7cdba|no
t552-supervisor-runbook|eb44827143e3ba8fa8fbec8eeef08fc354d94bdd|b33055a4f716024acdcbbea659b8d09201e92320|b33055a4f716024acdcbbea659b8d09201e92320|no
t557-origin-death|8aac6275f0e666ba362831c2f3fe12f6ce9f943e|d3042775a784aafbae071c00a64860bbaeccd428|d3042775a784aafbae071c00a64860bbaeccd428|yes
t588-extract-bearer-token|7e40311cf8f7e7bffba19153527b1103be1b8493|ad36f741a3d21856d3553f755e50cfd6acf64060|d3042775a784aafbae071c00a64860bbaeccd428|yes
ROWS
}

names=(); tips=(); parents=(); mbs=(); contains=()
source_rows() {
    if [ -n "$TABLE" ]; then cat -- "$TABLE"; else rows; fi
}
while IFS='|' read -r n t p m c; do
    [ -n "${n//[[:space:]]/}" ] || continue
    case ${n//[[:space:]]/} in '#'*) continue ;; esac
    names+=("${n//[[:space:]]/}")
    tips+=("${t//[[:space:]]/}")
    parents+=("${p//[[:space:]]/}")
    mbs+=("${m//[[:space:]]/}")
    contains+=("${c//[[:space:]]/}")
done < <(source_rows)

die() { printf 'ENV  %s\n' "$*" >&2; exit 2; }
fails=0
red() { printf 'RED  %s\n' "$*"; fails=$((fails + 1)); }

[ "${#names[@]}" -gt 0 ] || die "no rows in the table${TABLE:+ $TABLE}"
[ "${#names[@]}" -eq 7 ] || die "the packet's set is seven rows; this table has ${#names[@]}"
for i in "${!names[@]}"; do
    [[ ${tips[i]} =~ ^[0-9a-f]{40}$ ]] || die "row $((i + 1)) (${names[i]}): tip is not a 40-hex sha: '${tips[i]}'"
    [[ ${parents[i]} =~ ^[0-9a-f]{40}$ ]] || die "row $((i + 1)) (${names[i]}): first parent is not a 40-hex sha: '${parents[i]}'"
    [[ ${mbs[i]} =~ ^[0-9a-f]{40}$ ]] || die "row $((i + 1)) (${names[i]}): merge base is not a 40-hex sha: '${mbs[i]}'"
    case ${contains[i]} in yes|no) ;; *) die "row $((i + 1)) (${names[i]}): last column must be yes or no" ;; esac
done

cd -- "$ROOT" || die "cannot enter $ROOT"
git rev-parse --git-dir >/dev/null 2>&1 || die "$ROOT is not a git repository"
REMOTE_URL=$(git remote get-url "$REMOTE" 2>/dev/null) || die "no remote named '$REMOTE' in $ROOT"
[ -f "$SNAPSHOT" ] || die "no remote snapshot at $SNAPSHOT"
command -v timeout >/dev/null 2>&1 || die "timeout(1) is needed to bound the network calls"

printf 'repo    %s\n' "$ROOT"
printf 'remote  %s  %s\n' "$REMOTE" "$REMOTE_URL"
printf 'packet  %s\n' "$PACKET"
printf 'mode    %s\n\n' "$MODE"

printf '== 1. rows, in push order (packet section 3) ==\n'
packet_commit=$(git log -1 --format=%H -- "$PACKET" 2>/dev/null)
real_tips=(); real_parents=()
for i in "${!names[@]}"; do real_tips[i]=""; real_parents[i]=""; done
for i in "${!names[@]}"; do
    name=${names[i]}
    row_note=""
    row_ok=1
    check() { # check <label> <expected> <actual>
        [ "$2" = "$3" ] && return 0
        row_note+="  $1: packet $2, tree $3;"
        row_ok=0
    }
    if ! ref=$(git rev-parse --verify --quiet "refs/heads/$name"); then
        row_note+="  refs/heads/$name is missing;"
        row_ok=0
        ref=""
    fi
    if [ -n "$ref" ]; then
        real_tips[i]=$ref
        real_parents[i]=$(git rev-parse --verify --quiet "${ref}^1" 2>/dev/null) || real_parents[i]=""
        check tip "${tips[i]}" "$ref"
        got_parent=$(git rev-parse --verify --quiet "${ref}^1" 2>/dev/null) || got_parent=""
        check "first parent" "${parents[i]}" "$got_parent"
        got_mb=$(git merge-base "$ref" "$TARGET" 2>/dev/null) || got_mb=""
        check "merge base with d304277" "${mbs[i]}" "$got_mb"
        if git merge-base --is-ancestor "$TARGET" "$ref" 2>/dev/null; then got_contains=yes; else got_contains=no; fi
        check "d304277-ancestor" "${contains[i]}" "$got_contains"
        git merge-base --is-ancestor "$BASE" "$ref" 2>/dev/null || {
            row_note+="  tip does not descend from the set base ${BASE:0:7};"
            row_ok=0
        }
    fi
    if [ "$row_ok" -eq 1 ]; then
        printf '  %d %-26s ok    tip %s  parent %s  merge-base %s  d304277-ancestor %s\n' \
            "$((i + 1))" "$name" "${tips[i]:0:7}" "${parents[i]:0:7}" "${mbs[i]:0:7}" "${contains[i]}"
    else
        printf '  %d %-26s RED  %s\n' "$((i + 1))" "$name" "$row_note"
        fails=$((fails + 1))
    fi
done

printf '\n== 2. the packet is on the last row'"'"'s tip ==\n'
last=$(( ${#names[@]} - 1 ))
if [ -z "$packet_commit" ]; then
    red "no commit touches $PACKET in this repository"
elif git merge-base --is-ancestor "$packet_commit" "${tips[last]}" 2>/dev/null; then
    printf '  ok    %s is an ancestor of %s (%s)\n' "${packet_commit:0:7}" "${names[last]}" "${tips[last]:0:7}"
else
    red "$PACKET is at ${packet_commit:0:7}, which is not on ${names[last]} (${tips[last]:0:7})"
fi

printf '\n== 3. push order (packet section 5) ==\n'
order_fail=0
for ((i = 0; i + 1 < ${#names[@]}; i++)); do
    p=${real_parents[i]}
    t=${real_tips[i + 1]}
    if [ -z "$p" ] || [ -z "$t" ]; then
        red "${names[i]} or ${names[i + 1]} has no resolvable ref, so the order cannot be tested"
        order_fail=$((order_fail + 1))
    elif git merge-base --is-ancestor "$p" "$t" 2>/dev/null; then
        printf '  ok    %s first parent %s is an ancestor of %s tip %s\n' \
            "${names[i]}" "${p:0:7}" "${names[i + 1]}" "${t:0:7}"
    else
        red "${names[i]} first parent ${p:0:7} is not an ancestor of ${names[i + 1]} tip ${t:0:7}"
        order_fail=$((order_fail + 1))
    fi
done
[ "$order_fail" -eq 0 ] || printf '  the refspec order would send objects a later row needs first\n'

printf '\n== 4. the remote is the one the packet read ==\n'
snapshot_data=$(mktemp) || die "cannot create a temp file"
live_data=$(mktemp) || die "cannot create a temp file"
trap 'rm -f -- "$snapshot_data" "$live_data"' EXIT
grep -vE '^[[:space:]]*(#|$)' -- "$SNAPSHOT" | sort -k2 >"$snapshot_data"
if ! live_text=$(timeout 120 git ls-remote --heads "$REMOTE" 2>/dev/null); then
    die "git ls-remote --heads $REMOTE failed; the remote could not be read"
fi
[ -n "$live_text" ] || die "git ls-remote --heads $REMOTE returned nothing"
printf '%s\n' "$live_text" | sort -k2 >"$live_data"

live_count=$(wc -l <"$live_data" | tr -d ' ')
snap_count=$(wc -l <"$snapshot_data" | tr -d ' ')
live_main=$(awk '$2 == "refs/heads/main" {print $1}' "$live_data")
printf '  snapshot  %s  %s heads  sha256 %s\n' "$SNAPSHOT" "$snap_count" "$(sha256sum <"$snapshot_data" | cut -d' ' -f1)"
printf '  live      %s  %s heads  sha256 %s\n' "$REMOTE" "$live_count" "$(sha256sum <"$live_data" | cut -d' ' -f1)"
if cmp -s "$snapshot_data" "$live_data"; then
    printf '  ok    every remote head is at the sha the snapshot recorded\n'
else
    red "the remote moved since the snapshot was written:"
    diff -u "$snapshot_data" "$live_data" | sed -n '3,$p' | sed 's/^/        /'
fi
[ "$live_main" = "$BASE" ] || red "remote main is ${live_main:0:7}, the packet pins ${BASE:0:7}"

absent_ok=1
for i in "${!names[@]}"; do
    if awk -v r="refs/heads/${names[i]}" '$2 == r {found = 1} END {exit !found}' "$live_data"; then
        red "refs/heads/${names[i]} is already on $REMOTE, so the push would not be a create"
        absent_ok=0
    fi
done
[ "$absent_ok" -eq 1 ] && printf '  ok    none of the seven refs is on %s yet\n' "$REMOTE"

refspecs=()
for i in "${!names[@]}"; do
    refspecs+=("refs/heads/${names[i]}:refs/heads/${names[i]}")
done
rollback="git push $REMOTE --delete"
for name in "${names[@]}"; do rollback+=" refs/heads/$name"; done

if [ "$fails" -gt 0 ]; then
    printf '\nPREFLIGHT RED (%d)  nothing was pushed; no rollback line, because no ref was created\n' "$fails"
    exit 1
fi
printf '\nPREFLIGHT GREEN  7 refs, %s on the remote, remote unchanged since the snapshot\n' "$live_count"

printf '\n== rollback, if and only if this push creates those refs ==\n'
printf 'ROLLBACK %s\n' "$rollback"

run_push() {
    printf '\n$ %s\n' "$*"
    timeout 300 "$@" 2>&1
}

case $MODE in
    dry-run)
        printf '\n== dry run: one push, seven refspecs in order, no objects moved ==\n'
        if run_push git push --dry-run "$REMOTE" "${refspecs[@]}"; then
            printf '\nDRY RUN OK  nothing was pushed; the real push is this command without --dry-run\n'
            exit 0
        fi
        printf '\nDRY RUN RED  the push refused the refspecs; nothing was pushed\n'
        exit 1
        ;;
    one-by-one)
        printf '\n== dry run: seven pushes, one ref each, in order ==\n'
        for i in "${!names[@]}"; do
            if ! run_push git push --dry-run "$REMOTE" "${refspecs[i]}"; then
                printf '\nDRY RUN RED at %s; nothing was pushed\n' "${names[i]}"
                exit 1
            fi
        done
        printf '\nDRY RUN OK  7 refs accepted in order; nothing was pushed\n'
        exit 0
        ;;
    push)
        if [ "${LANDING_PUSH_CONFIRM:-}" != yes ]; then
            printf '\nREFUSED  --push needs LANDING_PUSH_CONFIRM=yes; nothing was pushed\n'
            exit 3
        fi
        printf '\n== push ==\n'
        if run_push git push "$REMOTE" "${refspecs[@]}"; then
            printf '\nPUSH OK  if a later step fails, run the ROLLBACK line above\n'
            exit 0
        fi
        printf '\nPUSH RED  run the ROLLBACK line above only if the refs were created\n'
        exit 1
        ;;
esac
