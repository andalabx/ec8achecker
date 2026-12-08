# Deploy handoff: EC8AChecker HTTP extract route

Date: 8 December 2026
Ticket: T403 (engineering), correcting the branch identity in the T397 handoff. The artifact name is the one the ticket asked for, DEPLOY_HANDOFF_T393.md.
Repo: /home/liskov/work/repos/naijaocr
Scope: handoff document only. This ticket pushed nothing, deployed nothing, and changed no code. The handoff commit that carries this file sits on a local branch t403-handoff, cut from 75afb36, so that the tip of t389-stream-body stays at 75afb36 and the commits named below stay the ones that were tested.

## 1. Ship branch

There is exactly one ship branch. Check it out, and check out that commit:

    branch      t389-stream-body
    commit      75afb3613121e3fec353a2f9795d56b6f34a2122  (75afb36)
    command     git -C /home/liskov/work/repos/naijaocr switch -C deploy t389-stream-body
    then        git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    expect      75afb3613121e3fec353a2f9795d56b6f34a2122

No other branch is part of this handoff. The earlier ticket named t332-http-extract; that name is wrong for this commit and the next section settles it.

## 2. The ancestor this supersedes: t332-http-extract at c237047

t332-http-extract is not a second ship candidate and it is not a fork to choose between. It is the ancestor that t389-stream-body already contains, three commits behind the tip.

    t332-http-extract    c237047  web: bound the body on bytes read and require the multipart close delimiter (T385)
    t389-stream-body     75afb36   three commits on top of c237047, same linear chain, no merges

The merge-base of the two is c237047 itself, and the ancestry test in the direction that matters exits 0:

    $ cd /home/liskov/work/repos/naijaocr
    $ git merge-base t332-http-extract t389-stream-body
    c237047ad00470ec5e1a96f86f94743c117606bd
    exit 0

    $ git merge-base --is-ancestor c237047ad00470ec5e1a96f86f94743c117606bd t389-stream-body
    exit 0

    $ git merge-base --is-ancestor 75afb3613121e3fec353a2f9795d56b6f34a2122 t332-http-extract
    exit 1

Exit 0 on the first two lines says c237047 is an ancestor of 75afb36. Exit 1 on the third says the reverse does not hold, so t332-http-extract does not carry 75afb36 and cannot be the branch to deploy. Both commands were run at HEAD 75afb36 on 8 December 2026; the exit codes above are the shell's own `$?`, not an interpretation.

Supporting reads, same session:

    $ git rev-parse --abbrev-ref HEAD
    t389-stream-body
    $ git rev-parse t389-stream-body
    75afb3613121e3fec353a2f9795d56b6f34a2122
    $ git branch --contains 75afb36
    * t389-stream-body
    $ git log --oneline c237047..75afb36 | wc -l
    3

`git branch --contains` prints one branch, so one branch carries the commit. The fourth line fixes the size of the gap at three.

Why the gap matters rather than being bookkeeping: c237047 holds an admitted 20 MiB body in memory and parses it there, and it measured 223.56 MiB of traced heap on the same request. The 0.33 MiB figure in this document belongs to 75afb36 alone. Deploying t332-http-extract would ship the implementation the memory work replaced, at the old peak.

## 3. The three commits on top of c237047

Each line is one commit in c237047..75afb36, oldest first, with its subject as committed:

    44d57a9  web: stream the admitted body to a temp file under the cap (T389)
             writes the body to a spool file under the 20 MiB cap instead of holding it, so the peak
             drops from hundreds of MiB to the size of the write buffer.
    4cbbc15  REVIEW_T389: record the streamed body, its measurements and what it does not parse
             the review note for that change: the measured peaks, the temp-file accounting, and the
             list of what the route still does not do.
    75afb36  web: scan the body in one pass and drop the spool copy (T393)
             removes the spool round trip: one read of wsgi.input counts the bytes, scans the framing
             and writes the image part straight into the file the reader is given.

Three commits, one per line, and `git rev-list --count c237047..75afb36` is 3.

## 4. Result

At 75afb36 the route reads the multipart body once, counts the bytes against the 20 MiB cap as they arrive, scans the framing in the same pass, and writes the image part straight into the file the reader is given. One admitted 20 MiB upload peaks at 5.59 MiB of traced heap on a cold process and 0.33 MiB on a warm one, with no measurable rise in resident set. `make check` runs 35 tests, reports OK and exits 0. The route's 422 carries exactly four keys, verified against two live responses.

## 5. Reference

    branch      t389-stream-body
    HEAD        75afb3613121e3fec353a2f9795d56b6f34a2122 (75afb36)
    base        t317-skeleton, the monorepo skeleton commit
    commits     14 since the base
    files       25 changed, 3768 insertions, 40 deletions
    remote      none configured (`git remote -v` prints nothing)
    pushed      no
    deployed    no

Integrity anchors for the two files that carry the behaviour:

    web/service.py            8a3b9efe576f546d4ffb2db732c901459577e74ba876c1ff39d869f5491dda1f
    tests/test_web_http.py    1aa752f69a3b8f9b612cfd485f19176f3f2749716aa85cfef610eaf710bb297c

## 6. Commit list

Each line is one commit, newest first, with its subject as committed.

    75afb36  web: scan the body in one pass and drop the spool copy (T393)
    4cbbc15  REVIEW_T389: record the streamed body, its measurements and what it does not parse
    44d57a9  web: stream the admitted body to a temp file under the cap (T389)
    c237047  web: bound the body on bytes read and require the multipart close delimiter (T385)
    d859159  reader: refuse an image header over the pixel budget before any decode (T379)
    d81c73f  web: refuse a Content-Length below 1 at the 413 path (T374)
    27d2361  make: one check target over the four contract test files (T366)
    b3450f8  REVIEW_T363: record the four error-key tests and what they pin
    fff60e1  tests: one test per key of the 422 contract error (T363)
    b585981  web: name the missing field in the contract error (T350)
    d4b3580  REVIEW_T341: record what the route does and does not do
    7c923dc  web: one HTTP route over the reader entry point (T341)
    08b1393  REVIEW_T332: record what the entry point does and does not do
    c9e37c7  reader: one extract entry point, stub extractor, contract-checked output (T332)

Commits are on one linear chain. There are no merges, so the list is also the full history from the base to the tip.

## 7. Files changed

Against t317-skeleton, from `git diff --name-status t317-skeleton 75afb36`. The number after each path is the changed-line count from `git diff --stat`.

New files:

    Makefile                          19    one `check` target over five test files
    requirements.txt                   7    jsonschema, Pillow
    reader/__init__.py                31    extract entry point, refusal types, budgets
    reader/pipeline.py               163    stub extractor, contract check, header budget
    web/__init__.py                    5    package marker
    web/service.py                   564    the route, the bounded reader, the scanner
    tests/test_reader_extract.py      70
    tests/test_image_budget.py       234
    tests/test_web_http.py           628
    tests/test_web_error_keys.py     146
    fixtures/sample_sheet_stub.png  6986 bytes, binary
    scripts/make_fixture_image.py     86
    REVIEW_T332.md                   132
    REVIEW_T341.md                   129
    REVIEW_T363.md                   126
    evidence/F2_parser_copy.md       137
    reports/body_bound.md            246
    reports/make_check.txt           221
    reports/negative_length.md       304
    reports/pixel_budget.md          136
    reports/stream_body.md           216

Modified files:

    README.md                         67
    reader/README.md                  56
    web/README.md                     79
    requirements-dev.txt               6

Deleted files: none.

`tests/test_record_schema.py` is absent from the list because it already exists at the base commit and this range does not touch it. The Makefile's five test files therefore span this diff and the base.

## 8. The check command and its output

Command, exactly as run from the repository root:

    make check

It expands to:

    python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py tests/test_image_budget.py tests/test_web_http.py tests/test_web_error_keys.py

Last output, at 22:52 WAT on 8 December 2026, at HEAD 75afb36:

    ----------------------------------------------------------------------
    Ran 35 tests in 7.181s

    OK

Process exit code was 0. The runner's stdout above those lines is interleaved with `wsgiref` access-log lines from the tests that post to a real loopback socket, for example `127.0.0.1 - - [08/Dec/2026 22:52:13] "POST /extract HTTP/1.1" 422 145`. Those lines are the tests' own traffic, not failures. The run also emits one `ResourceWarning` about an unclosed `HTTPError 422` object, raised by the standard library's tempfile module; it is a warning from a test helper, and the run still ends OK with exit 0.

The count is stable at 35 across four runs at this commit: 6.526s, 6.093s, 6.639s (a direct `python3 -m unittest` over the same five files) and 7.181s above.

## 9. The four error keys the route guarantees

The 422 for a record that breaks the contract is a JSON object with exactly four keys: `error`, `field`, `path`, `message`. `error` is the fixed string `record_failed_contract`, `field` names the property at fault, `path` is the location inside the record as a list of strings, and `message` is the schema's own text.

Both bodies below were captured from a live `wsgiref` instance of `make_app()` at HEAD, driven by a request over a real socket, not read out of the test file.

    missing required key
    HTTP 422
    {"error": "record_failed_contract", "field": "sheet_id",
     "message": "'sheet_id' is a required property", "path": []}

    type break at depth 3
    HTTP 422
    {"error": "record_failed_contract", "field": "value",
     "message": "'not-a-number' is not of type 'integer'",
     "path": ["fields", "accredited_voters", "value"]}

`sorted(body.keys())` was `['error', 'field', 'message', 'path']` in both cases, so no fifth key leaks into the branch. The missing-key case has an empty `path` and takes the name from the schema's `required` list, which is the T350 behaviour. `tests/test_web_error_keys.py` pins one test per key and re-validates each posted record with an independent `Draft202012Validator`, so a 422 from another branch of the route cannot satisfy it.

The other refusal keys on the route are separate and documented in `web/README.md`: `too_large` (413, request over 20 MiB), `image_too_large` (413, header over the pixel budget, with `width`, `height`, `pixels`, `max_pixels`, `max_side`), `truncated_body`, `short_body`, `no_image_part`, `empty_image` (all 400). Those are not the four-key contract body.

## 10. Memory at 20 MiB

One admitted 20 MiB upload through the WSGI callable, fresh process per run, three runs per column, body built before `tracemalloc.start()` so the client side is untraced:

    cold process    traced peak 5.59 MiB   5.59 MiB   5.59 MiB
    warm process    traced peak 0.33 MiB   0.33 MiB   0.33 MiB
    warm wall       0.058 s    0.059 s    0.073 s
    rss delta       0.00 MiB   0.00 MiB   0.00 MiB
    temp leftovers  []         []         []

All six requests answered 200 with the 1122-byte fixture record, read exactly 20971520 declared bytes and left 0 unread. The cold figure is the reader's first-use imports; the warm figure is the route alone. For reference, the same request at c237047 peaks at 223.56 MiB traced and takes VmHWM from 95.15 to 321.29 MiB, so the change is roughly three orders of magnitude at the peak.

Evidence path: /home/liskov/work/repos/naijaocr/evidence/F2_parser_copy.md. The measured table is at lines 42 to 45 of that file, and the resident-set table on a real socket is at lines 52 to 55. The probe that produced the numbers is /home/liskov/.hermes/cache/scratch/t393/probe_peak.py, invoked as `python3 probe_peak.py <repo-root>` for the cold column and `... warm` for the warm column. I re-ran it at 75afb36 for this handoff and reproduced both figures on all three runs. The socket-level probe is /home/liskov/.hermes/cache/scratch/t393/wire_probe.py.

The header of that evidence file records the same branch fact as section 1: "Branch: t389-stream-body, change commit on top of 4cbbc15".

## 11. Rollback

Nothing has been pushed and nothing has been deployed, so the first rollback action is no action: leave the tree where it is and the deployment unchanged.

If a checkout has already moved to 75afb36, rollback is a code-only revert to the previous tip:

    # 1. stop whatever is serving the route
    git -C /home/liskov/work/repos/naijaocr switch -C deploy-rollback c237047ad00470ec5e1a96f86f94743c117606bd
    # 2. restart the server, for the tree at 75afb36:
    python3.12 -m web.service            # 127.0.0.1:8000
    # 3. confirm the rolled-back tree is the one that runs
    git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    # expect c237047ad00470ec5e1a96f86f94743c117606bd
    # 4. confirm the suite still passes there
    make -C /home/liskov/work/repos/naijaocr check

I rehearsed that step rather than describing it. In a throwaway worktree at c237047, `make check` ran 29 tests, reported OK and exited 0; the count is 29 there and 35 at 75afb36, which is what the six added tests in this range account for. Starting the service from that tree with `python3.12 -m web.service` and posting `fixtures/sample_sheet_stub.png` to 127.0.0.1:8000 answered 200 with the 1122-byte fixture record. The same start command at HEAD, with the same request, also answered 200 on 1122 bytes.

There is nothing to undo outside the tree. The route keeps no database, no queue and no persisted state; the record schema is unchanged in this range; and temp files are per request and removed when the request ends, confirmed by the empty `temp_leftovers` in every run in section 10 and by the 208-case differential in the evidence file.

The cost of that rollback is honest: c237047 holds the admitted body in memory and measured 223.56 MiB of traced heap on the same request. Rolling back restores that peak. If memory pressure is the reason rollback is being considered, rolling back is the wrong direction and the ticket needs a forward fix instead.

Emergency alternative without a checkout, if the tree must stay put: stop the process. There is no fallback listener and no proxy in front of the route.

## 12. What is verified and what is not

Verified by me at 75afb36 on 8 December 2026:

- `make check` is 35 tests, OK, exit 0, four runs.
- The 422 body carries exactly the four keys, captured from two live responses over a socket.
- A 20 MiB upload peaks at 5.59 MiB cold and 0.33 MiB warm, three runs per column, and adds 0.00 MiB to RSS.
- One branch carries 75afb36 (`git branch --contains`), c237047 is an ancestor of it (`git merge-base --is-ancestor`, exit 0), and the reverse is not (`--is-ancestor 75afb36 t332-http-extract`, exit 1).
- No remote is configured and nothing is pushed.

Not verified, and not claimed:

- No production WSGI server was involved. Every request went to `wsgiref.simple_server` or to the callable directly, on loopback. The server is a development server with one route and no deployment config in the tree.
- No concurrent uploads were run, so the per-request peak is not a load figure.
- Disk usage is not measured in bytes. The "one temp file, up to 20 MiB per in-flight upload" claim rests on the `mkstemp` call count and on the removal of the spool path.
- The extractor behind the route is still `stub_extract`, which reads no pixels. A 200 means the upload arrived intact and the record satisfies the contract. It does not mean anything was read off the sheet.

## 13. Branch identity, resolved

The T397 handoff was blocked because its ticket named t332-http-extract for a commit that lives on t389-stream-body. That is settled here and it was never a code problem: t332-http-extract is c237047, c237047 is an ancestor of 75afb36, and the three commits between them are 44d57a9, 4cbbc15 and 75afb36. The tree at 75afb36 is intact and its suite passes.

Ship t389-stream-body at 75afb3613121e3fec353a2f9795d56b6f34a2122. Deploy nothing else under this handoff.

Liskov Anda
