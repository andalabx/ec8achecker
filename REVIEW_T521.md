# T521 review: the third interpreter row in the smoke matrix, python3.14, named in section 9

Branch `t521-smoke-matrix`, two commits on top of `3fad1d9`. No remote, nothing pushed, nothing
deployed.

- `721a0ea` smoke: run the section 9 matrix under three interpreters, 3.14 third (T521)
- this commit — reports: the same matrix re-run at `721a0ea`

## Problem

Section 9's four figures had been re-measured under a second interpreter (T500) and a third (T517),
and both measurements were commands typed into a report. Nothing in the tree ran the rows, so a row
that stopped starting the unit stayed green in prose: `make check-smoke` tests exactly one
interpreter, the one `--python` names or the one `scripts/smoke.sh` picks. `make check-matrix` is a
matrix, but of `make check`, which never imports waitress and never serves a request.

## Change

- `scripts/check_smoke_matrix.sh` (new): runs `make check-smoke SMOKE_ARGS="--python <row>"` once per
  row, prints interpreter path, version and waitress version, keeps each transcript, and prints one
  table. Default rows are the repository `.venv`, `python3.12` and `python3.14`; a positional
  `label=interpreter` replaces them, so a ticket can pin the installs it measured.
  Preflight per row: exists, runs, imports waitress and jsonschema (`web.wsgi` imports jsonschema,
  so a row without it dies before waitress binds — the T500 finding). Rows are compared on
  (realpath, sys.prefix), not on the binary alone: two venvs on the same CPython share a realpath and
  are still different installs, while `python3` and `python3.14` pointing at one venv are one row
  twice and exit 2.
  Exit codes: 0 all rows green, 1 a figure moved, 2 no matrix could be formed.
- `Makefile`: `check-smoke-matrix` target runs that script.
- `deploy/HOST_RUNBOOK.md`: an amendment line in the header, and section 9 now carries the third
  row python3.14, the command, the real three-row output, the setup-failure message a row without
  waitress produces, and the three exit codes.

## Verification

- `scripts/check_smoke_matrix.sh venv=.venv/bin/python py3.12=/home/liskov/work/venvs/t517py312/bin/python py3.14=/home/liskov/work/venvs/t517py314/bin/python` at `3fad1d9` — exit 0,
  `RESULT: green on 3 interpreters`, rows 3.12.3 / 3.12.3 / 3.14.9, every row 200, Server:
  ec8achecker, 1122 bytes, sha256 `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`.
  The 3.14 row is the T517 install and its `rpds/rpds.cpython-314-x86_64-linux-gnu.so` is the wheel
  the cp314 hash in `requirements-prod.txt` selects, so the row exercises the pin.
- Red paths, all three in `reports/t521_smoke_matrix/red_paths.txt`:
  row without waitress → exit 2, message names the row; same install under two labels → exit 2;
  `SMOKE_ARGS_EXTRA="--record-fixture <mutated record>"` → one row red, matrix exit 1 with
  `RESULT FAIL — 1 of 4 checks did not match`.
- `make check` — Ran 42 tests, OK.
- `git diff --check` — clean.

Transcripts: `reports/t521_smoke_matrix/run.txt` (the three-row run, full),
`reports/t521_smoke_matrix/run_post_commit.txt` (the same rows at `721a0ea`) and
`reports/t521_smoke_matrix/red_paths.txt`. Ticket artifact: `/home/liskov/work/artifacts/T521/`.

## Not done

No push, no deploy, no service restart, no host install. The rows used the repository `.venv` and the
throwaway venvs T517 left at `/home/liskov/work/venvs/t517py31{2,4}`. The plain `make
check-smoke-matrix` exits 2 on this host because neither `/usr/bin/python3.12` nor `python3.14` on
PATH carries `requirements-prod.txt`; that is recorded in section 9 rather than papered over by
making a row optional.

`scripts/verify_change.py` still hardcodes `author_ok`/`email_ok` for Anda Usman, so it exits 1 on
every correctly authored commit — stale decision `liskov-002`, unchanged by this ticket.
