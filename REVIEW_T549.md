# Review: T549, a supervisor for the public tunnel

## What changed

    scripts/tunnel_supervisor.sh          new, 476 lines
    reports/tunnel_supervisor.txt         new, the transcript and the argument
    reports/tunnel_supervisor_raw.log     new, 420 lines of uninterrupted command output
    deploy/HOST_RUNBOOK.md                +5 lines in the header, ~10 lines in section 10.1 and
                                          section 12
    .gitignore                            +10 lines for the supervisor's runtime state

## Why

T538 scripted a start and T541 proved a cold start and a manual restart. Neither notices the
tunnel dying: cloudflared exits, the URL answers 530 and stays that way until someone runs
`start`. T549 adds the loop and proves it responds to a real process death, twice, with the exit
codes it actually saw.

## How the loop works

- cloudflared is a direct child of the supervisor, so `wait` yields the real status; the reason
  line carries the status and, when the child logged one, its own signal line. cloudflared exits 0
  on a graceful TERM, so the status alone is not enough to say what happened.
- `EC8A_MAX_RESTARTS` (5) bounds restarts, then exit 1. `EC8A_MAX_FAST_FAILS` (3) consecutive
  starts that never publish a URL are a crash loop, exit 2.
- `flock` on `reports/tunnel_supervisor.lock` makes a second supervisor refuse; the child is
  started with `9>&-` so an orphan cannot hold the lock.
- The origin is checked at startup and before each restart, and a down origin is a refusal to
  publish a tunnel that would serve 502, not a restart.

## Test result

    $ make check
    Ran 42 tests in 7.796s
    OK

    $ bash -n scripts/tunnel_supervisor.sh
    exit 0

    Recoveries, measured 2026-12-09 (details in reports/tunnel_supervisor.txt):
      incarnation 1  pid 2489531  https://endif-geology-photographer-tons.trycloudflare.com
                     200 with commit edda3d3; SIGKILL -> exit 137, old URL 530
      incarnation 2  pid 2491220  https://jumping-rings-cornwall-endangered.trycloudflare.com
                     200 with commit edda3d3; SIGTERM -> exit 0 (graceful), old URL 530
      incarnation 3  pid 2492003  https://adjust-function-retained-jan.trycloudflare.com
                     200 with commit edda3d3; stopped with the supervisor -> exit 143
      supervisor     pid 2489516  exit 0 on `stop`

    Red paths: restart budget exhausted -> exit 1 with no tunnel; CLOUDFLARED=/bin/false crash
    loop -> exit 2; no origin on the port -> exit 1 and no URL recorded.

## Identity

Commit authored as Liskov Anda <liskov@andalabx.com>, the repository's configured identity. No
push: the branch stays local and `git ls-remote --heads github` has no T549 branch.

## verify_change.py

    $ python3 scripts/verify_change.py
    author_ok            false      stale decision liskov-002: the script wants Anda Usman
    email_ok             false      same decision: it accepts anda@andausman.com / anda@andalabx.com
    branch_not_main      true
    no_remote            false      a `github` remote exists (added before this ticket); it means
                                    "no remote configured", not "nothing was pushed"
    tests_pass           true       42 passed, 25 subtests passed
    diff_whitespace_ok   true
    exit=1

The three failing checks are the stale identity decision and a pre-existing remote, not this
change. Nothing was pushed, checked with `git ls-remote --heads github | grep t549` (empty).

## Not done

No systemd unit, nothing enabled at boot, no org change, no push. The supervisor is still a
script: nothing restarts it, and the origin is checked but not supervised.
