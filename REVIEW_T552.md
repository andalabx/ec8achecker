# Review: T552, the tunnel supervisor in the runbook, and a cold start from its text

## What changed

    deploy/HOST_RUNBOOK.md                   +171/-7: section 10.2 new, one pointer in section 9,
                                             one amendment line in the header
    reports/runbook_coldstart_from_text.txt  new, the cold start followed from the text
    reports/runbook_coldstart_raw.log        new, every command and its output, in order

No script, test, fixture, unit file or dependency changed. `scripts/tunnel_supervisor.sh` is
untouched at sha256 `c8a0b943490876644b52168e1659fa6cbd8f0047432a9b7f63855335f6389813`.

## Why

T549 wrote the supervisor and proved two recoveries, but the runbook only mentioned it in one
paragraph at the end of 10.1: modes named, no commands, no order, no state files, no exit codes. An
operator with a dead tunnel could read section 10.1 and still not know that the supervisor refuses to
start without a live origin, or that `probe` needs the sha passed to it.

## Where the section went

The ticket says "section 9 next to the cold-start and restart commands". In this tree section 9 is
the one-request smoke test; the tunnel cold start and restart are section 10.1 (since T541). The
anchor is what the ticket names, so the text went next to those commands as section 10.2, section 9
gained four lines pointing at it, and the runbook's header records why the numbering differs. Nothing
was renumbered: 10.1 keeps its content and its line references.

## What section 10.2 carries

- the six modes with what each prints, including that `start` exits 0 only once a URL is in the log;
- the eight state files and that they are the same `tunnel.pid` / `tunnel_url.txt` 10.1 names;
- the cold-start order: origin first, because the supervisor checks `GET /health` and exits 1 before a
  URL exists; the waitress line for this host, `systemctl start` for a host with the unit;
- the probe with `EC8A_EXPECT_COMMIT`, the DNS warm-up window, and that a 200 with the wrong sha is a
  failure;
- the exit/restart policy as a table (1 for budget exhausted, 2 for a crash loop, 0 on `stop`);
- the eleven knobs, the host form, and that each invocation reads its environment afresh;
- what it still does not do: no unit, no boot start, nothing restarts the supervisor, origin checked
  but not supervised.

## Test result

    $ make check PYTHON=python3.12
    Ran 42 tests in 6.315s
    OK
    exit 0

Doc-only, so that is the cheap proof the tree is still green. `git diff --check` exits 0.

## The cold start, and what it proves

Nothing on :8140, no cloudflared for it, no supervisor, no pid or URL file; then section 10.2's four
steps, each in its own `env -i` shell so no exported knob could carry one into the next:

    step 1  origin up                    GET 127.0.0.1:8140/health 200, commit edda3d3
    step 2  supervisor 2513611, cloudflared 2513626
            https://contain-encourage-savannah-sofa.trycloudflare.com, 5 s after start
    step 3  probe, EC8A_EXPECT_COMMIT=edda3d3: attempt 1, 200, commit confirmed
    step 4  incarnations: one live row, no exit yet
    public  GET <url>/health 200, commit edda3d3, bare curl
    stop    supervisor exit 0 after 1 s, cloudflared 143, URL 530 afterwards

The probe answered on attempt 1 where T541 and T549 needed 13 (~65 s). The runbook says both, because
a first-attempt pass is not the behaviour an operator should count on.

One rough edge found while writing the text, and documented rather than fixed: the supervisor's own
"origin is down" message tells the operator to run `scripts/tunnel_restart.sh start`, which starts a
tunnel as well; a supervisor then refuses to run beside it. Section 10.2 gives the origin line, and
10.1's closing paragraph says to run one script or the other.

## Identity

Commit authored as Liskov Anda <liskov@andalabx.com>, the repository's configured identity, on branch
`t552-supervisor-runbook` from the T549 tip. No push: the branch stays local and
`git ls-remote --heads github | grep t552` is empty.

## verify_change.py

    author_ok            false      stale decision liskov-002: the script wants Anda Usman
    email_ok             false      same decision: it accepts anda@andausman.com / anda@andalabx.com
    branch_not_main      true
    no_remote            false      a `github` remote exists (added before this ticket)
    tests_pass           true       42 passed, 25 subtests passed
    diff_whitespace_ok   true
    exit=1

The two identity failures are the stale decision, not this change; the script was not edited.

## Not done

No push, no deploy, no systemd unit, nothing enabled at boot, no change to the supervisor or to
`tunnel_restart.sh`. The host form in 10.2 was not run: `/srv/ec8achecker` does not exist here.
