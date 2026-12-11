# Landing script for the seven-ref set at 7e40311 (T604)

Date: 9 December 2026, WAT (UTC+01:00). Transcripts were taken between 15:57 and 16:02 WAT.
Ticket: T604 (engineering). Turns the push order in `evidence/DEPLOY_HANDOFF_BEARER.md` (packet,
commit 7e40311) into one script with a dry run, a preflight and a rollback line.
Repo: /home/liskov/work/repos/naijaocr, tree at 7e40311.
Scope: one script, one remote snapshot, two test tables and this file. No push, no deploy, no
merge, no rebase, no remote change, no commit.

## 1. Result

`scripts/land_bearer_set.sh` exists and defaults to preflight, then one `git push --dry-run`
carrying the packet's seven refspecs in the packet's order. On this tree it exits 0, the preflight
prints 7 rows green, and the remote accepts all seven refs as new branches in dry-run mode.

The preflight goes red when one row names the wrong ref: exit 1, three checks red, and no push
command is run. A second table that flattens the fork at b33055a is also red, exit 1. The rollback
line is printed only when the preflight is green, so a red run cannot hand an operator a delete
line for the wrong ref. `--push` without `LANDING_PUSH_CONFIRM=yes` exits 3 and pushes nothing.

The remote is unchanged by every run: `git ls-remote --heads github` was 15 heads with sha256
80a9d27a before the first run and 15 heads with the same sha256 after the last, and none of the
seven branch names is on the remote.

One thing in the ticket is wrong and the script does not implement it as written. The ticket asks
the preflight to check that every ref is a descendant of d304277. Five of the seven are not, and
the packet measures this itself in section 5: t534, t538, t541, t549 and t552 are the commits
d304277 sits on top of, and t552 forks at b33055a. A literal version of that check would be red on
the real set and green on a set with the fork moved. Section 2 gives the measurement, section 3
gives the check that is implemented instead, which is the packet's own ancestry claim, row by row.

## 2. What the tree says about d304277

Measured in the worktree at 7e40311 with `git merge-base` and `git merge-base --is-ancestor`:

| row | ref | tip | d304277 is an ancestor? | merge base with d304277 |
|---|---|---|---|---|
| 1 | `t534-public-bind` | 736e7cb | no | 736e7cb (the tip itself) |
| 2 | `t538-tunnel-restart` | 10880ca | no | 10880ca |
| 3 | `t541-tunnel-runbook` | 81f8aeb | no | 81f8aeb |
| 4 | `t549-tunnel-supervisor` | db6102f | no | db6102f |
| 5 | `t552-supervisor-runbook` | eb44827 | no | b33055a (the fork point) |
| 6 | `t557-origin-death` | 8aac627 | yes | d304277 |
| 7 | `t588-extract-bearer-token` | 7e40311 | yes | d304277 |

Two rows descend from d304277 and five do not. The five are the trunk and the sibling leaf that
d304277 was built on. The set is therefore not "descendants of d304277"; it is one tree above
edda3d3 with a fork at b33055a, and d304277 is on the t557 leaf.

## 3. The script

`scripts/land_bearer_set.sh`, 291 lines, sha256
79c0a6f97b10ec4af5a3dd7b2135aaf8ec25a86a79cd1bbdab02d1001d38d6b7.

The packet's numbers are a table at the top of the script: name, tip, first parent, merge base with
d304277, and whether d304277 is an ancestor. `--table FILE` swaps the table for another one, which
is how the red path is driven without editing the script.

The preflight runs five checks and stops at the first red one before any push command:

1. The remote named by `--remote` (default `github`) exists in this repository.
2. For each row: the local ref exists, and its tip, its first parent, its merge base with d304277
   and the yes/no of `git merge-base --is-ancestor d304277 <ref>` all equal the packet's values. The
   tip must also descend from the set base edda3d3. This is where a rewritten tip or a substituted
   ref fails.
3. The packet commit, read with `git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_BEARER.md`, is an
   ancestor of the last row's tip. That is the packet's own claim that the seventh refspec carries
   the document.
4. For each adjacent pair, row i's real first parent is an ancestor of row i+1's real tip. Six
   checks. This is the property that makes the order transfer every object once.
5. `git ls-remote --heads github`, sorted by refname, is byte for byte
   `evidence/landing_set_remote_7e40311.txt`, and none of the seven names is on the remote. The
   snapshot holds the 15 heads the packet read at 14:19Z, including `main` at edda3d3.

Modes:

| mode | what runs |
|---|---|
| `--dry-run` (default) | preflight, then one `git push --dry-run` with all seven refspecs in order |
| `--one-by-one` | preflight, then seven `git push --dry-run` calls, one ref each, in order |
| `--push` | preflight, then the real push, only if `LANDING_PUSH_CONFIRM=yes`; otherwise exit 3 |

Exit codes: 0 green, 1 preflight or push red, 2 the environment cannot run the check (no repo, no
such remote, a table that is not seven rows, `git ls-remote` failed), 3 `--push` refused.

The rollback line is built from the table's names and printed between the preflight and the push
command:

    git push github --delete refs/heads/t534-public-bind refs/heads/t538-tunnel-restart refs/heads/t541-tunnel-runbook refs/heads/t549-tunnel-supervisor refs/heads/t552-supervisor-runbook refs/heads/t557-origin-death refs/heads/t588-extract-bearer-token

It is valid only because check 5 proves all seven refs did not exist on the remote, so the push
creates them and the delete removes exactly what the push added. It does not delete the objects,
which stay unreachable on the remote until github collects them, and it does not touch `main`,
which the push does not move.

## 4. Evidence

Full transcript, every run in one file:
`evidence/LANDING_SCRIPT_DRYRUN.txt`, 277 lines, sha256
ced1c55d90b8aae6f73308e318ded29d2e5d4522b7d790324cbb106f6e6710b2.

Green, default mode, exit 0:

    $ scripts/land_bearer_set.sh
    == 1. rows, in push order (packet section 3) ==
      1 t534-public-bind           ok    tip 736e7cb  parent edda3d3  merge-base 736e7cb  d304277-ancestor no
      ...
      7 t588-extract-bearer-token  ok    tip 7e40311  parent ad36f74  merge-base d304277  d304277-ancestor yes
    == 4. the remote is the one the packet read ==
      snapshot  .../evidence/landing_set_remote_7e40311.txt  15 heads  sha256 80a9d27a...
      live      github  15 heads  sha256 80a9d27a...
      ok    every remote head is at the sha the snapshot recorded
      ok    none of the seven refs is on github yet
    PREFLIGHT GREEN  7 refs, 15 on the remote, remote unchanged since the snapshot
    $ git push --dry-run github refs/heads/t534-public-bind:refs/heads/t534-public-bind ... (seven refspecs)
     * [new branch]      t534-public-bind -> t534-public-bind
     ... (seven new branches)
    DRY RUN OK  nothing was pushed; the real push is this command without --dry-run
    exit=0

Red path 1, one deliberately wrong ref, exit 1. Table `evidence/t604/wrong_ref.table` keeps the
packet's tip and ancestry values on row 6 and only changes the name to `t521-smoke-matrix`, which
exists locally at edda3d3 and is already on the remote:

      6 t521-smoke-matrix          RED    tip: packet 8aac6275..., tree edda3d3ee...;  first parent: packet d3042775a..., tree c0f360b5...;  merge base with d304277: packet d3042775a..., tree edda3d3ee...;  d304277-ancestor: packet yes, tree no;
    RED  t552-supervisor-runbook first parent b33055a is not an ancestor of t521-smoke-matrix tip edda3d3
    RED  refs/heads/t521-smoke-matrix is already on github, so the push would not be a create
    PREFLIGHT RED (3)  nothing was pushed; no rollback line, because no ref was created
    exit=1

Red path 2, fork flattened, exit 1. Table `evidence/t604/flattened_fork.table` keeps every name and
tip real and moves the t552 row's first parent and merge base from b33055a to db6102f, which is the
case a name-only check would pass:

      5 t552-supervisor-runbook    RED    first parent: packet db6102f6..., tree b33055a4...;  merge base with d304277: packet db6102f6..., tree b33055a4...;
    PREFLIGHT RED (1)  nothing was pushed; no rollback line, because no ref was created
    exit=1

Refused, exit 3:

    $ scripts/land_bearer_set.sh --push
    REFUSED  --push needs LANDING_PUSH_CONFIRM=yes; nothing was pushed
    exit=3

Environment failures, exit 2: `--remote nosuch` prints
`ENV  no remote named 'nosuch' in /home/liskov/work/repos/naijaocr`, and a five-line table prints
`ENV  the packet's set is seven rows; this table has 1`.

The remote after every run, read from the remote rather than a tracking ref:

    15 heads, sha256 80a9d27adce702b0e6cfaf160e339660a75774f1f529a2e7e20751fbf02e11e8
    seven refs present on remote: 0
    local refs: t534-public-bind 736e7cb, t538-tunnel-restart 10880ca, t541-tunnel-runbook 81f8aeb,
    t549-tunnel-supervisor db6102f, t552-supervisor-runbook eb44827, t557-origin-death 8aac627,
    t588-extract-bearer-token 7e40311

`--one-by-one` exits 0 and the remote reports seven new branches, one per call, in the packet's
order.

## 5. What is verified

The script parses under `bash -n` and runs end to end from this worktree. The preflight is green on
the real tree with exit 0, and each of its five checks printed ok for all rows and pairs. It is red
with exit 1 on one wrong ref and on a flattened fork, and both red runs stopped before any push
command. `--push` without the confirmation exits 3. The remote snapshot and the live remote agree
byte for byte before and after every run, at 15 heads and the same sha256, with zero of the seven
refs present. The dry run is against the real remote over https and github accepted all seven
refspecs as new branches.

## 6. What is not claimed

- No push. The dry run sends no objects, so the transfer size and the server's post-receive
  behaviour are not measured here. The real command differs only by the absent `--dry-run`.
- The credential used by the dry run is the operator's existing https credential in this
  environment. The script prints none of it, and none appears in the transcript.
- The preflight is a check of this repository and this remote at the moment it runs. It does not
  make the later real push atomic: another operator pushing between the dry run and the push would
  leave the seven refs where check 5 last saw them, and the real push would then fail or fast
  forward. Re-run the script immediately before the real push.
- The 15-head snapshot is a file in this worktree, not a signed record. Its sha256 is quoted here and
  the script prints it every run, so a changed snapshot is visible but not prevented.
- Nothing was committed. The worktree is on `t600-bearer-early-reject` with another ticket's
  uncommitted change to `web/service.py` and its untracked files, so a commit here would have mixed
  T604 into that work. The four new paths are untracked:

      ?? scripts/land_bearer_set.sh
      ?? evidence/LANDING_SCRIPT.md
      ?? evidence/LANDING_SCRIPT_DRYRUN.txt
      ?? evidence/landing_set_remote_7e40311.txt
      ?? evidence/t604/

## 7. What remains

Someone has to decide which branch carries the script and commit the five new paths there. The
snapshot has to be regenerated if the remote is expected to move before the real push, in which case
check 5 goes red by design and the operator confirms the new remote state before updating the file.

## 8. Blockers

None for the script. The real push still needs the approval sentence in packet section 12, and the
shipped unit still has no `EnvironmentFile=`, which is a deploy problem rather than a landing
problem.

Liskov Anda
