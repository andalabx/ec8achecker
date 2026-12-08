# Deploy handoff: EC8AChecker HTTP extract route

Date: 8 December 2026, WAT (UTC+01:00)
Ticket: T417 (engineering). Supersedes evidence/DEPLOY_HANDOFF_T393.md, whose tip line (75afb36) is two commits behind the branch.
Repo: /home/liskov/work/repos/naijaocr
Scope: handoff document only. Nothing was pushed, nothing was deployed, no code was changed. The commit that carries this file is doc-only, has 6555397 as its parent, and sits on t389-stream-body.

## 1. Ship branch

There is exactly one ship branch, and one code commit on it to deploy:

    branch      t389-stream-body
    code commit 6555397a67a73ae4b8a0c365d9bed141e08cdf06  (6555397)
    command     git -C /home/liskov/work/repos/naijaocr switch -C deploy 6555397a67a73ae4b8a0c365d9bed141e08cdf06
    then        git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    expect      6555397a67a73ae4b8a0c365d9bed141e08cdf06

Read back at 23:57 WAT, before this file's commit:

    $ git rev-parse --abbrev-ref HEAD
    t389-stream-body
    $ git rev-parse t389-stream-body
    6555397a67a73ae4b8a0c365d9bed141e08cdf06
    $ git branch --contains 6555397
    * t389-stream-body

One branch carries the commit.

t389-stream-body's tip after this file is committed is the doc commit, not 6555397. Deploy 6555397; the doc commit changes no code, and `git rev-parse 6555397` is the sha to check the checkout against. Two other local branches exist and are not part of this handoff: t332-http-extract is the ancestor in section 2, and t403-handoff sits at 885b888, which this branch already contains.

## 2. The ancestor this supersedes: t332-http-extract at c237047

t332-http-extract is not a second ship candidate and not a fork to choose between. It is the ancestor that t389-stream-body already contains, six commits behind the tip.

    t332-http-extract    c237047  web: bound the body on bytes read and require the multipart close delimiter (T385)
    t389-stream-body     6555397    six commits on top of c237047, same linear chain, no merges

The merge-base of the two is c237047 itself, and the ancestry test in the direction that matters exits 0. Commands run at HEAD t389-stream-body on 8 December 2026, 23:50 WAT; the numbers are the shell's own `$?`, not an interpretation:

    $ cd /home/liskov/work/repos/naijaocr
    $ git merge-base t332-http-extract t389-stream-body
    c237047ad00470ec5e1a96f86f94743c117606bd
    exit 0

    $ git merge-base --is-ancestor c237047ad00470ec5e1a96f86f94743c117606bd t389-stream-body
    exit 0

    $ git merge-base --is-ancestor 6555397a67a73ae4b8a0c365d9bed141e08cdf06 t332-http-extract
    exit 1

Exit 0 on the first two lines says c237047 is an ancestor of 6555397. Exit 1 on the third says the reverse does not hold, so t332-http-extract does not carry 6555397 and cannot be the branch to deploy. Supporting reads, same session:

    $ git rev-list --count c237047..6555397
    6
    $ git log --oneline c237047..6555397 | wc -l
    6

Why the gap matters rather than being bookkeeping: c237047 holds an admitted 20 MiB body in memory and parses it there, and measured 223.56 MiB of traced heap on the same request. The figures in section 7 belong to the tip alone. Deploying t332-http-extract would ship the implementation the memory work replaced, at the old peak.

## 3. The six commits on top of c237047

Each line is one commit in c237047..6555397, oldest first, with its subject as committed:

    44d57a9  web: stream the admitted body to a temp file under the cap (T389)
             writes the body to a spool file under the 20 MiB cap instead of holding it, so the peak
             drops from hundreds of MiB to the size of the write buffer.
    4cbbc15  REVIEW_T389: record the streamed body, its measurements and what it does not parse
             the review note for that change: measured peaks, temp-file accounting, and the list of
             what the route still does not do.
    75afb36  web: scan the body in one pass and drop the spool copy (T393)
             removes the spool round trip: one read of wsgi.input counts the bytes, scans the framing
             and writes the image part straight into the file the reader is given.
    3f75525  evidence: name t389-stream-body at 75afb36 as the one ship branch (T403)
             the previous handoff document, evidence/DEPLOY_HANDOFF_T393.md, committed. Doc only.
    885b888  tests: pin the three T377 hostile fixtures against the POST /extract route (T404)
             brings fixtures/hostile/, tests/test_hostile_fixtures.py and the Makefile line that
             runs it; the suite goes from five files and 35 tests to six files and 36.
    6555397  reader: parse PNG IHDR and JPEG SOFn for the pixel budget (T413)
             the header-parse fix: the pixel budget is read from the bytes, not through Pillow.
             See section 4.

Six commits, one per line, and `git rev-list --count c237047..6555397` is 6. There are no merges in the range, so this list is also the full history from c237047 to the tip.

## 4. What 6555397 changes, and why it is the commit to ship

At 885b888 the pixel budget asked `Image.open()`. On Pillow 13 that identified the 30000x30000 JPEG fixture and refused it 413; on Pillow 10.2, which `Pillow>=10,<14` allowed, `Image.open()` raised `UnidentifiedImageError` on a JPEG that carries a frame header and no scan data, `image_header_size()` returned `None`, and `extract` called the extractor on 900,000,000 declared pixels — the hostile fixture answered 200 with a full record.

6555397 parses the header directly: `_png_size` reads the `IHDR` chunk, `_jpeg_size` walks marker segments to the first `SOFn`, at most `MAX_HEADER_BYTES` (1 MiB) is read, nothing is decoded and Pillow is not imported anywhere in the reader. `check_pixel_budget()` now raises `ImageHeaderUnreadable` (`error_key = "image_unreadable"`) for bytes with no parseable header, and `web/service.py` maps that to 415, so unparseable bytes are refused before the extractor instead of being handed on as if they were a sheet. `requirements.txt` no longer lists Pillow; `requirements-dev.txt` does, because the tests write real images.

The narrowing is deliberate and is the cost of shipping this commit: only PNG and JPEG headers are parsed. A GIF, WebP or BMP that Pillow used to identify now gets 415 `image_unreadable`, and a JPEG whose `SOFn` sits past the first 1 MiB is refused as unreadable. No camera JPEG puts it there, but 1 MiB is a choice, not a measurement. Supporting another format needs its own header parse and a test.

## 5. Result at 6555397

The route reads the multipart body once, counts the bytes against the 20 MiB cap as they arrive, scans the framing in the same pass, and writes the image part straight into the file the reader is given. The pixel budget is read from the image header, on the file, before the extractor is called. One admitted 20 MiB upload peaks at 1.15 MiB of traced heap cold and 1.14 MiB warm, with no measurable rise in peak resident set (section 7). `make check` is 36 tests, OK, exit 0 on both interpreters (section 6). The route's 422 carries exactly four keys, verified against two live responses at this commit (section 8).

## 6. The check command and its output

Not re-run for this ticket. The numbers below are quoted from reports/hostile_guard_landed.txt, the T413 return, which ran `make check` in a fresh clone of the branch at 6555397 with the six-file Makefile.

    $ make -n check
    python3 -m unittest tests/test_record_schema.py tests/test_reader_extract.py tests/test_image_budget.py tests/test_hostile_fixtures.py tests/test_web_http.py tests/test_web_error_keys.py

Transcript 1, /usr/bin/python3 3.12.3 with Pillow 10.2.0, `make check PYTHON=/usr/bin/python3`, 2026-12-08T23:41:48+01:00 to 23:41:52+01:00:

    Ran 36 tests in 4.504s

    OK
    MAKE_EXIT=0

Transcript 2, python3 CPython 3.14.9 with Pillow 13.0.0, `make check`, 2026-12-08T23:41:53+01:00 to 23:41:57+01:00:

    Ran 36 tests in 4.521s

    OK
    MAKE_EXIT=0

The same clone also ran under pytest 9.2.0 on 3.12.3: 36 passed, 25 subtests passed in 6.81s, exit 0. Per file: test_web_http.py 18, test_image_budget.py 6, test_record_schema.py 5, test_web_error_keys.py 4, test_reader_extract.py 2, test_hostile_fixtures.py 1. The hostile test pins 413 for png_20000x20000_header.png, 413 for jpeg_30000x30000_header.jpg and 200 for png_ihdr_1x1_bomb_idat.png; the T413 return records those three answers in both transcripts, which is the behaviour that failed at 885b888 under 3.12.3.

One `ResourceWarning` about an unclosed `HTTPError 422` appears in the 3.14 transcript and not in the 3.12 one. It comes from the test client, not the service, and each run still ends OK with exit 0.

Both counts are from that file, not from a run today. For reference, the same suite at 75afb36 was 35 tests across five files, and at c237047 it is 29 (section 9).

## 7. Memory at 20 MiB

Measured today at 6555397, python3 3.14.9, one admitted 20 MiB upload through the WSGI callable, fresh process per run, three runs per column, body built before `tracemalloc.start()` so the client side is untraced. The payload begins with the 6986-byte fixture PNG, because at this commit a body of zeros is refused 415 before the extractor and would never measure admission.

    cold process    traced peak 1.15 MiB   1.15 MiB   1.15 MiB
    warm process    traced peak 1.14 MiB   1.14 MiB   1.14 MiB
    warm wall       0.055 s   0.067 s   0.060 s
    rss delta       0.00 MiB   0.00 MiB   0.00 MiB
    temp leftovers  []         []         []

All six requests answered 200 with the 1122-byte fixture record, read exactly 20971520 declared bytes and left 0 unread.

Peak resident set on a real socket, one 20 MiB POST to `wsgiref` in-process, `VmHWM` sampled from /proc after the response, three runs:

    93.15 -> 93.15 MiB   (+0.00)   RSS 53.63 -> 55.15 MiB
    93.00 -> 93.00 MiB   (+0.00)   RSS 53.55 -> 55.07 MiB
    92.92 -> 92.92 MiB   (+0.00)   RSS 53.46 -> 54.98 MiB

All three answered 200 on 1122 bytes. The ~1.5 MiB RSS rise is the allocator and request handling; the T393 socket probe recorded ~8 MiB for the same shape at 75afb36. The peak resident set does not move in either case.

The earlier figures recorded at 75afb36 were 5.59 MiB cold and 0.33 MiB warm on the same probe shape. They still describe that commit; they are not the numbers for this one, and the difference is explained by the change: at 75afb36 `reader/pipeline.py` began `from PIL import Image, UnidentifiedImageError` and `Image.open()` paid Pillow's import in the cold column, and at 6555397 Pillow is gone but `image_header_size()` reads up to `MAX_HEADER_BYTES` (1 MiB) of the file per request, which is consistent with the warm peak of about 1.14 MiB. Both are about two orders of magnitude below c237047's 223.56 MiB on the same request.

Probes: /home/liskov/.hermes/cache/scratch/t417/probe_peak.py (`python3 probe_peak.py <repo-root> [warm]`) and /home/liskov/.hermes/cache/scratch/t417/probe_wire.py. The earlier T393 probes and the 208-case differential are under evidence/F2_parser_copy.md.

## 8. The four error keys the route guarantees

The 422 for a record that breaks the contract is a JSON object with exactly four keys: `error`, `field`, `path`, `message`. `error` is the fixed string `record_failed_contract`, `field` names the property at fault, `path` is the location inside the record as a list of strings, and `message` is the schema's own text.

Both bodies below were captured at 6555397 today at 23:56 WAT from a live `wsgiref` instance of `make_app()`, driven by requests over a real loopback socket. The record comes from the extractor seam, so each case injects an extractor returning the sample record with one property broken, and an independent `Draft202012Validator` was asserted to reject that record before it was posted:

    missing required key
    HTTP 422
    {"error": "record_failed_contract", "field": "sheet_id",
     "message": "'sheet_id' is a required property", "path": []}

    type break at depth 3
    HTTP 422
    {"error": "record_failed_contract", "field": "value",
     "message": "'not-a-number' is not of type 'integer'",
     "path": ["fields", "accredited_voters", "value"]}

`sorted(body.keys())` was `['error', 'field', 'message', 'path']` in both cases, so no fifth key leaks into this branch. The missing-key case has an empty `path` and takes the name from the schema's `required` list, which is the T350 behaviour. `tests/test_web_error_keys.py` pins one test per key, and that file is in the six-file `make check` that passed on both interpreters.

The other refusal keys on the route are separate and documented in `web/README.md`: `too_large` (413, request over 20 MiB), `image_too_large` (413, header over the pixel budget, with `width`, `height`, `pixels`, `max_pixels`, `max_side`), `image_unreadable` (415, header not parseable as PNG or JPEG, added by 6555397), `truncated_body`, `short_body`, `no_image_part`, `empty_image` (all 400). Those are not the four-key contract body.

## 9. Rollback

Nothing has been pushed and nothing has been deployed, so the first rollback action is no action: leave the tree and the deployment unchanged.

If a checkout has already moved to 6555397, rollback is a code-only revert to the previous tip:

    # 1. stop whatever is serving the route
    git -C /home/liskov/work/repos/naijaocr switch -C deploy-rollback c237047ad00470ec5e1a96f86f94743c117606bd
    # 2. restart the server from that tree
    python3.12 -m web.service            # 127.0.0.1:8000
    # 3. confirm the rolled-back tree is the one that runs
    git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    # expect c237047ad00470ec5e1a96f86f94743c117606bd
    # 4. confirm the suite still passes there
    make -C /home/liskov/work/repos/naijaocr check

Rehearsed today rather than described. In a throwaway worktree at c237047, `make check` ran 29 tests, reported OK and exited 0 at 23:56 WAT. The count is 29 there and 36 at 6555397; the seven-test gap is this range's added coverage.

Note what rolling back gives up. c237047 holds the admitted body in memory and measured 223.56 MiB of traced heap on the same request, and it has neither the hostile-fixture guard nor the Pillow-independent header parse. Its header path is `Image.open()`, so on Pillow 10.2 it yields no declared size for the 30000x30000 JPEG and nothing in that tree refuses it. I read that path rather than re-running the fixture at c237047. If memory pressure or image safety is the reason rollback is being considered, rolling back is the wrong direction and the ticket needs a forward fix instead.

Emergency alternative without a checkout, if the tree must stay put: stop the process. There is no fallback listener and no proxy in front of the route.

There is nothing to undo outside the tree. The route keeps no database, no queue and no persisted state; the record schema is unchanged in this range; and temp files are per request and removed when the request ends, confirmed by the empty `temp_leftovers` in every run in section 7.

## 10. Reference

    branch      t389-stream-body
    code tip    6555397a67a73ae4b8a0c365d9bed141e08cdf06 (6555397)
    base        t317-skeleton, the monorepo skeleton commit
    commits     17 since the base
    files       34 changed, 4711 insertions, 40 deletions
    range       20 files changed, 1023 insertions, 80 deletions from 75afb36 to 6555397
    remote      none configured (`git remote -v` prints nothing)
    pushed      no
    deployed    no

Integrity anchors at 6555397, `sha256sum` from the repository root:

    web/service.py            ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748
    reader/pipeline.py        c3176c8910b00fa522b1595bdfbbba6efb5f2e472f9ed4ed18cdae74784e9ce5
    tests/test_web_http.py    2c6f1224094cc24b6bf385dd4d41ec09d71b13aaa56c6b3386efb007e65a69da
    Makefile                  0329c33ba08271b437d565b4a14319c220ce407e570e0d9dc0d3fdfb38e5fd4d

The two commits this handoff adds to the T393 document bring: fixtures/hostile/ (README, SHA256SUMS, fixtures_meta.json and three binaries), tests/test_hostile_fixtures.py, reports/hostile_guard_test.txt, the Makefile's sixth test file, and the reader/service/test changes described in section 4. The rest of the file list is unchanged from evidence/DEPLOY_HANDOFF_T393.md section 7, which remains accurate for the tree up to 75afb36.

## 11. What is verified and what is not

Verified by me at 6555397 on 8 December 2026:

- c237047 is the merge-base of t332-http-extract and t389-stream-body (exit 0), c237047 is an ancestor of 6555397 (exit 0), and 6555397 is not an ancestor of t332-http-extract (exit 1).
- One branch carries 6555397 (`git branch --contains`), and `git rev-list --count c237047..6555397` is 6, matching the six commits listed.
- A 20 MiB upload peaks at 1.15 MiB traced cold and 1.14 MiB warm, three runs per column, adds 0.00 MiB to RSS, and moves VmHWM by +0.00 MiB on a real socket three times.
- The 422 body carries exactly the four keys, captured from two live responses over a socket at this commit.
- The suite at c237047 is 29 tests, OK, exit 0, rehearsed in a worktree for the rollback step.
- No remote is configured and nothing is pushed.

Quoted, not re-run by me for this ticket:

- `make check` at 6555397: 36 tests, OK, exit 0 under 3.12.3 and under 3.14.9, from reports/hostile_guard_landed.txt. That file is untracked in the working tree, which is why its two transcripts are reproduced in section 6.

Not verified, and not claimed:

- No production WSGI server was involved. Every request went to `wsgiref.simple_server` or to the callable directly, on loopback. The tree has one route and no deployment config.
- No concurrent uploads were run, so the per-request peak is not a load figure.
- Disk usage is not measured in bytes. The "one temp file, up to 20 MiB per in-flight upload" claim rests on the `mkstemp` call count and on the removal of the spool path.
- The extractor behind the route is still `stub_extract`, which reads no pixels. A 200 means the upload arrived intact, the image header was inside the budget, and the record satisfies the contract. It does not mean anything was read off the sheet.
- The pixel-budget claim covers PNG and JPEG only, as stated in section 4.

Ship t389-stream-body at 6555397a67a73ae4b8a0c365d9bed141e08cdf06. Deploy nothing else under this handoff.

Liskov Anda
