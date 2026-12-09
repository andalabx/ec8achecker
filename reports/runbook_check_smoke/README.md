# T496 — `make check-smoke` in runbook section 9, and the proof

Ticket: T496 (engineering), EC8AChecker
Repo: /home/liskov/work/repos/naijaocr, branch `t490-check-smoke`
Runbook commit: d36ae8953354c2906a52669ae472b9f042ac317d — `deploy: name make check-smoke in runbook
section 9 (T496)`, parent c091546, one file changed.

T494 section 9 named one gap a deploy reader hits: `deploy/HOST_RUNBOOK.md` section 9 told the
operator to run `scripts/smoke.sh` and never named the target, and `grep -n check-smoke
deploy/HOST_RUNBOOK.md` exited 1 at c091546. This ticket closes it.

## What section 9 says now

- `make check-smoke` is the first command in the section, from `/srv/ec8achecker/current`.
- Pass condition: exit 0, `200`, `Server: ec8achecker`, 1122 bytes, sha256
  `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`.
- A red run exits 2 (make's status for a failed recipe); the script under it exits 1 for a figure
  that moved and 2 for setup it could not get past.
- `scripts/smoke.sh` stays, as the fallback, with one line on when each is the right call; the hand
  `curl` request stays as the form for a service already up on the unit's port.

## Files here

| file | what it is |
|---|---|
| t496_grep_check_smoke.txt | `grep -n check-smoke deploy/HOST_RUNBOOK.md` at d36ae89, exit 0, three hits; then the same grep against c091546, exit 1 |
| t496_make_check_smoke.txt | `make check-smoke` at d36ae89, one run, full output, exit 0 |
| t496_make_check_smoke_red.txt | the same target with `SMOKE_ARGS="--record-fixture ..."`, exit 2, and `scripts/smoke.sh` direct on the same mutation, exit 1 |
| t496_runbook_check_smoke.diff | `git show d36ae89 -- deploy/HOST_RUNBOOK.md` |

The red run is not the operator path. It is the check that the exit codes and the red figures the
runbook now states are true at the commit that states them. It was measured at the same tip, same
interpreter (`.venv/bin/python` 3.12.3), same waitress 3.0.2, and reproduces T490's red hash
`60f620dffb428e7473992642247cdedc5aa1979d631170328fe6aa7234f96682` at 1122 bytes.

## Not claimed

- Nothing was pushed and nothing was deployed. There is no remote in this repo and `t490-check-smoke`
  has no upstream.
- No code, test, unit file or dependency changed. The Makefile target and `scripts/smoke.sh` are
  byte-identical to ec9291b, so the four figures are the ones T485 and T490 pinned.
- The green run proves the app and the unit's waitress flags answer the section 9 request with the
  pinned body; it proves nothing about a host, a proxy, TLS, or OCR — the extractor is still
  `stub_extract`.
- The exit-2 red path is make's status, not the script's. The script's own 1-versus-2 distinction
  needs the direct call, which is why section 9 keeps it as the fallback rather than a leftover.
- The script's own exit 2 was not exercised: no run here removed the interpreter, the fixture or the
  bound port to force a setup failure. What is measured is make's 2 on a figure, and the script's 1
  on the same figure.

Liskov Anda
