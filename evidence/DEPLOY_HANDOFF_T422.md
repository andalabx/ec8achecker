# Deploy handoff: EC8AChecker HTTP extract route

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T429 (engineering). Supersedes evidence/DEPLOY_HANDOFF_T6555397.md, whose tip line (6555397) is two commits behind the branch tip.
Repo: /home/liskov/work/repos/naijaocr
Path: the ticket names evidence/DEPLOY_HANDOFF_T422.md, so the T429 revision lives at that path.
Scope: handoff document only. Nothing was pushed, nothing was deployed, no runtime code was changed. The commit that carries this file is doc only, has d6f7193 as its parent, and sits on t389-stream-body.

## 1. Ship branch and the commit to deploy

There is one ship branch and one tip to deploy:

    branch      t389-stream-body
    tip         d6f7193835ced831b1ed9a15b4465e25cffb7195  (d6f7193)
    command     git -C /home/liskov/work/repos/naijaocr switch -C deploy d6f7193835ced831b1ed9a15b4465e25cffb7195
    then        git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    expect      d6f7193835ced831b1ed9a15b4465e25cffb7195
    then        make -C /home/liskov/work/repos/naijaocr check-matrix

Read back at 00:40 WAT, before this file was written:

    $ git rev-parse --abbrev-ref HEAD
    t389-stream-body
    $ git rev-parse HEAD
    d6f7193835ced831b1ed9a15b4465e25cffb7195
    $ git rev-parse t389-stream-body
    d6f7193835ced831b1ed9a15b4465e25cffb7195
    $ git branch --contains d6f7193
    * t389-stream-body

One branch carries the tip. The doc commit that carries this file moves t389-stream-body one commit past d6f7193 and changes no code, so the sha to check the checkout against is d6f7193, not whatever HEAD reads after this file lands. Two other local branches exist and are not part of this handoff: t332-http-extract is the ancestor in section 2, and t403-handoff sits at 885b888, which this branch already contains.

## 2. The ancestor this chain starts from: t332-http-extract at c237047

t332-http-extract is not a second ship candidate. It is the ancestor that t389-stream-body already contains, nine commits behind the tip.

    t332-http-extract    c237047  web: bound the body on bytes read and require the multipart close delimiter (T385)
    t389-stream-body     d6f7193  nine commits on top of c237047, same linear chain, no merges

Commands run at HEAD t389-stream-body on 9 December 2026, 00:40 WAT. The numbers are the shell's own `$?`:

    $ git merge-base t332-http-extract t389-stream-body
    c237047ad00470ec5e1a96f86f94743c117606bd
    exit 0

    $ git merge-base --is-ancestor c237047ad00470ec5e1a96f86f94743c117606bd t389-stream-body
    exit 0

    $ git merge-base --is-ancestor d6f7193835ced831b1ed9a15b4465e25cffb7195 t332-http-extract
    exit 1

Exit 0 on the first two says c237047 is an ancestor of the tip. Exit 1 on the third says the reverse does not hold, so t332-http-extract does not carry d6f7193 and cannot be the branch to deploy.

Why the gap matters rather than being bookkeeping: c237047 holds an admitted 20 MiB body in memory and parses it there, and measured 223.56 MiB of traced heap on the same request. Deploying t332-http-extract would ship the implementation the streamed-body work replaced, at the old peak, without the hostile-fixture guard and without the Pillow-independent header parse.

## 3. The nine commits from c237047 to d6f7193

Each entry is one commit in c237047..d6f7193, oldest first, with its full id, its subject as committed, and one line on what it changes.

    44d57a9f663a5d62c249c5f0dcf7a6df30e97867  44d57a9
    web: stream the admitted body to a temp file under the cap (T389)
    changes web/service.py, tests/test_web_http.py and web/README.md: the admitted body goes to a spool file under the 20 MiB cap instead of being held in memory, 590 insertions and 150 deletions.

    4cbbc150736df74d1918d7d5f5ed95e1a2278966  4cbbc15
    REVIEW_T389: record the streamed body, its measurements and what it does not parse
    changes one file, reports/stream_body.md (216 lines): the review note with measured peaks, temp-file accounting and the list of what the route still does not do. Doc only.

    75afb3613121e3fec353a2f9795d56b6f34a2122  75afb36
    web: scan the body in one pass and drop the spool copy (T393)
    changes web/service.py, tests/test_web_http.py, web/README.md and adds evidence/F2_parser_copy.md: one read of wsgi.input counts the bytes, scans the framing and writes the image part straight into the file the reader is given, so the spool round trip goes.

    3f755259fea3f4e82b13b9f114c398b23f0976f3  3f75525
    evidence: name t389-stream-body at 75afb36 as the one ship branch (T403)
    adds evidence/DEPLOY_HANDOFF_T393.md (258 lines): the previous handoff document. Doc only, and that document's tip line is now two handoffs stale.

    885b888a67a7f2721f389154df4b98ee31bfdf43  885b888
    tests: pin the three T377 hostile fixtures against the POST /extract route (T404)
    adds fixtures/hostile/ (README, SHA256SUMS.txt, fixtures_meta.json and three binaries), tests/test_hostile_fixtures.py, reports/hostile_guard_test.txt, and the Makefile's sixth test file, so the suite goes from 35 tests across five files to 36 across six.

    6555397a67a73ae4b8a0c365d9bed141e08cdf06  6555397
    reader: parse PNG IHDR and JPEG SOFn for the pixel budget (T413)
    changes reader/pipeline.py, reader/__init__.py, web/service.py, requirements.txt, requirements-dev.txt, two test files and three READMEs: the pixel budget is read from the image header on the file rather than through Image.open(), unparseable bytes become 415 image_unreadable, and Pillow leaves the runtime requirement.

    c3478d8437c91dacb0f41262ee5b3dc8fac998b5  c3478d8
    evidence: hand the deploy off at 6555397 with the six-commit chain (T417)
    adds evidence/DEPLOY_HANDOFF_T6555397.md (238 lines): the handoff this document supersedes. Doc only.

    15c96042a5f200aa04acbfbab5d3c909be194c8c  15c9604
    scripts: run make check on both interpreters and fail if either is red (T420)
    adds scripts/check_pillow_matrix.sh (121 lines) and reports/pillow_matrix_proof.txt: the script runs make check under two interpreters, prints each interpreter and Pillow version, exits 0 only if both pass, 1 if either fails and 2 if no matrix can be formed. No runtime file touched.

    d6f7193835ced831b1ed9a15b4465e25cffb7195  d6f7193
    make: add check-matrix target for the two-interpreter Pillow matrix (T422)
    adds a check-matrix target to the Makefile (7 lines, appended after an unchanged check target) and reports/check_matrix_target.txt (652 lines): the matrix becomes one command instead of a script path. No runtime file touched.

Nine commits, one entry each, and `git rev-list --count c237047..d6f7193` is 9. There are no merges in the range, so this list is also the full history from c237047 to the tip.

## 4. The two new commits change no runtime code

This is the part that differs from the T417 handoff and it needs a hash rather than an assurance. At d6f7193 every file the T417 handoff described as the shipped behaviour is byte-identical to 6555397:

    $ for f in web/service.py reader/pipeline.py tests/test_web_http.py requirements.txt requirements-dev.txt; do
        git show 6555397:$f | sha256sum; sha256sum $f; done
    SAME  web/service.py        ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748
    SAME  reader/pipeline.py    c3176c8910b00fa522b1595bdfbbba6efb5f2e472f9ed4ed18cdae74784e9ce5
    SAME  tests/test_web_http.py 2c6f1224094cc24b6bf385dd4d41ec09d71b13aaa56c6b3386efb007e65a69da
    SAME  requirements.txt      f36b9d4d9580d74a093b3abe15b102f0da8ece1bd75068f050b527f009f7f3b5
    SAME  requirements-dev.txt  bab2d8c55f501d63c018d6f418af0a9e6bd921e2a57035aabdc78dda6021c958
    DIFF  Makefile              at 6555397 0329c33ba08271b437d565b4a14319c220ce407e570e0d9dc0d3fdfb38e5fd4d
                                 at d6f7193 062dd639cf24ac2efaeb3a6b2ecf70de5686b156544cb07c56651987bb538996

The whole of 6555397..d6f7193 is five files and 1449 insertions, with nothing deleted:

    $ git diff --shortstat 6555397..d6f7193
     5 files changed, 1449 insertions(+)

    Makefile                            7 insertions   the check-matrix target, appended
    scripts/check_pillow_matrix.sh    121 insertions   the matrix script
    reports/check_matrix_target.txt   652 insertions   quoted transcripts of the matrix
    reports/pillow_matrix_proof.txt   431 insertions   quoted transcripts of the matrix
    evidence/DEPLOY_HANDOFF_T6555397.md 238 insertions  the T417 handoff document

The check target itself is unchanged inside that Makefile diff. `git diff 15c9604..d6f7193 -- Makefile` removes no line and adds seven: a blank line, three comment lines, the `.PHONY` line, the target and its one-line recipe. The `check` target and its six-file `TEST_FILES` list are untouched, so `make check` still runs the same six test files with the same command. The practical consequence for the operator is one new make target and nothing else in the deployed tree that executes differently.

## 5. Result at d6f7193

The route reads the multipart body once, counts the bytes against the 20 MiB cap as they arrive, scans the framing in the same pass, and writes the image part straight into the file the reader is given. The pixel budget is read from the image header, on the file, before the extractor is called, and bytes whose header cannot be parsed are refused 415 instead of being handed to the extractor. The route's 422 carries exactly four keys. `make check-matrix` is green on both interpreters (section 6). The 20 MiB memory figures recorded at 6555397 are 1.15 MiB traced peak cold and 1.14 MiB warm, against 223.56 MiB at c237047.

Those memory figures were measured at 6555397 and were not re-measured at d6f7193. I carry them forward on the strength of section 4 rather than by assertion: reader/pipeline.py and web/service.py, the two files that hold the body path and the header parse, have the same sha256 at both commits. Re-measuring would have re-run a probe against identical bytes.

## 6. Test counts from real runs at d6f7193

Run for this ticket, in the working tree at d6f7193, through the new target, on 9 December 2026 between 00:39:50 and 00:40:06 WAT. The command was `make check-matrix` from the repository root, and the transcript below is quoted from that run.

    repository  : /home/liskov/work/repos/naijaocr
    HEAD        : d6f7193

    ===== system run =====
    interpreter : /usr/bin/python3 3.12.3
    Pillow      : Pillow 10.2.0
    command     : make check PYTHON=/usr/bin/python3
    started     : 2026-12-09T00:39:50+01:00

    Ran 36 tests in 6.060s

    OK
    ----- system run finished: exit 0 at 2026-12-09T00:39:57+01:00 -----

    ===== venv run =====
    interpreter : .../venv/bin/python3 3.14.9
    Pillow      : Pillow 13.0.0
    command     : make check PYTHON=.../venv/bin/python3
    started     : 2026-12-09T00:39:57+01:00

    Ran 36 tests in 8.277s

    OK
    ----- venv run finished: exit 0 at 2026-12-09T00:40:06+01:00 -----

    ===== matrix =====
    run     make exit interpreter, version, Pillow
    system  0         /usr/bin/python3 3.12.3 Pillow 10.2.0 (ok)
    venv    0         .../venv/bin/python3 3.14.9 Pillow 13.0.0 (ok)

    RESULT: green on both interpreters.

The venv interpreter path is elided above only for width. It is the python3 on PATH in this session and resolves to /opt/hermes-agent/shared-tools/python-3.14.9+20261021-linux-x64/bin/python3.14. The repository has no .venv, so the script's own fallback selected it. Both runs are 36 tests and both exit 0, which is the count and the verdict this handoff claims: 36 tests OK on 3.12.3 with Pillow 10.2.0, and 36 tests OK on 3.14.9 with Pillow 13.0.0.

The 36 splits across the six files as measured one file at a time under 3.12.3 in the same tree:

    tests/test_record_schema.py      5
    tests/test_reader_extract.py     2
    tests/test_image_budget.py       6
    tests/test_hostile_fixtures.py   1
    tests/test_web_http.py          18
    tests/test_web_error_keys.py     4
    total                           36

The 3.14.9 transcript prints one `ResourceWarning: Implicitly cleaning up <HTTPError 422: 'Unprocessable Content'>` from tempfile.py. It comes from the test client, not the service, it does not appear in the 3.12.3 run, and that run still ends OK with exit 0. The hostile test pins 413 for png_20000x20000_header.png, 413 for jpeg_30000x30000_header.jpg and 200 for png_ihdr_1x1_bomb_idat.png, which is the behaviour that failed at 885b888 under 3.12.3.

The counts here are from this session's runs, not quoted. The T417 handoff recorded the same 36 at 6555397; that is consistent, and section 4 explains why it must be: the test files and the Makefile test list changed in neither of the two commits since.

The commit that carries this document was made after those runs, and the same target was run once more at that commit at 00:42 WAT to confirm the shipped tree is green with the document in it: 36 tests in 5.160s on 3.12.3 and 36 tests in 5.506s on 3.14.9, exit 0 twice. This document is the only file that commit adds, and no test or runtime file differs between it and d6f7193.

## 7. Linearity

The chain is a straight line from c237047 to d6f7193. Commands and their output, same session:

    $ git rev-list --count c237047..d6f7193
    9
    $ git rev-list --count --first-parent c237047..d6f7193
    9
    $ git rev-list --merges c237047..d6f7193 | wc -l
    0
    $ git rev-list --parents c237047..d6f7193 | awk 'NF!=2' | wc -l
    0

Nine commits by total count and nine by first-parent count means no merge brought anything in. Zero merges says the same thing directly. The fourth command counts commits in the range whose parent list is not exactly one entry, and it prints 0, so every commit has one parent. The graph draws the line without a fork or a join:

    $ git log --graph --oneline c237047..d6f7193
    * d6f7193 make: add check-matrix target for the two-interpreter Pillow matrix (T422)
    * 15c9604 scripts: run make check on both interpreters and fail if either is red (T420)
    * c3478d8 evidence: hand the deploy off at 6555397 with the six-commit chain (T417)
    * 6555397 reader: parse PNG IHDR and JPEG SOFn for the pixel budget (T413)
    * 885b888 tests: pin the three T377 hostile fixtures against the POST /extract route (T404)
    * 3f75525 evidence: name t389-stream-body at 75afb36 as the one ship branch (T403)
    * 75afb36 web: scan the body in one pass and drop the spool copy (T393)
    * 4cbbc15 REVIEW_T389: record the streamed body, its measurements and what it does not parse
    * 44d57a9 web: stream the admitted body to a temp file under the cap (T389)

Every commit in section 3 appears once, in the same order, and the range is closed at both ends by c237047 and d6f7193. Nine commits is the count in section 3, so the list is complete rather than a sample.

## 8. Unpushed

Nothing in this chain has been pushed, and this tree has nowhere to push it:

    $ git remote -v
    (no output)
    $ git for-each-ref refs/remotes | wc -l
    0
    $ git rev-parse --abbrev-ref --symbolic-full-name @{u}
    fatal: no upstream configured for branch 't389-stream-body'
    $ ls .git/FETCH_HEAD
    ls: cannot access '.git/FETCH_HEAD': No such file or directory

The repository config holds no remote and no branch section at all, only core and user:

    $ cat .git/config
    [core]
        repositoryformatversion = 0
        filemode = true
        bare = false
        logallrefupdates = true
    [user]
        name = Liskov Anda
        email = liskov@andalabx.com

Five reads: no remote declared, no remote-tracking ref, no upstream for the branch, no fetch state file, and a config with no remote stanza. A push needs a remote to name, and this tree does not have one, so the commits in section 3 exist only here.

What that does not prove: it says nothing about copies of this tree elsewhere on disk or about a bundle someone carried out by hand. I checked this repository and no other.

## 9. Rollback

Nothing has been pushed and nothing has been deployed, so the first rollback action is no action: leave the tree and the deployment unchanged.

If a checkout has already moved to d6f7193, rollback is a code and tooling revert to the previous tip:

    # 1. stop whatever is serving the route
    git -C /home/liskov/work/repos/naijaocr switch -C deploy-rollback c237047ad00470ec5e1a96f86f94743c117606bd
    # 2. restart the server from that tree
    python3.12 -m web.service            # 127.0.0.1:8000
    # 3. confirm the rolled-back tree is the one that runs
    git -C /home/liskov/work/repos/naijaocr rev-parse HEAD
    # expect c237047ad00470ec5e1a96f86f94743c117606bd
    # 4. confirm the suite still passes there
    make -C /home/liskov/work/repos/naijaocr check

Rehearsed for this ticket rather than described. In a throwaway worktree at c237047, detached, `make check` ran 29 tests and reported OK and exit 0 under both interpreters at 00:40 WAT:

    /usr/bin/python3 3.12.3   Ran 29 tests in 5.912s   OK
    venv python3 3.14.9       Ran 29 tests in 6.879s   OK

The count is 29 there and 36 at d6f7193. The seven-test gap is this range's added coverage, and the chain at c237047 has neither `check-pillow-matrix` nor `make check-matrix`, so the rollback tree is checked with plain `make check` under each interpreter by hand.

Note what rolling back gives up. c237047 holds the admitted body in memory and measured 223.56 MiB of traced heap on the same request, and it has neither the hostile-fixture guard nor the Pillow-independent header parse. Its header path is Image.open(), so on Pillow 10.2 it yields no declared size for the 30000x30000 JPEG and nothing in that tree refuses it. If memory pressure or image safety is the reason rollback is being considered, rolling back is the wrong direction and the ticket needs a forward fix instead.

Emergency alternative without a checkout, if the tree must stay put: stop the process. There is no fallback listener and no proxy in front of the route.

There is nothing to undo outside the tree. The route keeps no database, no queue and no persisted state; the record schema is unchanged in this range; and temp files are per request and removed when the request ends.

## 10. Reference

    branch      t389-stream-body
    tip         d6f7193835ced831b1ed9a15b4465e25cffb7195 (d6f7193)
    base        t317-skeleton, the monorepo skeleton commit
    commits     20 since the base
    diff        38 files changed, 6160 insertions, 40 deletions from the base
    range       5 files changed, 1449 insertions, 0 deletions from 6555397 to the tip
    remote      none configured, and no remote-tracking ref
    pushed      no
    deployed    no

Integrity anchors at d6f7193, `sha256sum` from the repository root:

    web/service.py             ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748
    reader/pipeline.py         c3176c8910b00fa522b1595bdfbbba6efb5f2e472f9ed4ed18cdae74784e9ce5
    tests/test_web_http.py     2c6f1224094cc24b6bf385dd4d41ec09d71b13aaa56c6b3386efb007e65a69da
    Makefile                   062dd639cf24ac2efaeb3a6b2ecf70de5686b156544cb07c56651987bb538996
    scripts/check_pillow_matrix.sh  fe79ab8690ec2345892a5d864b75e424d40b59c63fb9b5847d46892ee2df4cf7
    requirements.txt           f36b9d4d9580d74a093b3abe15b102f0da8ece1bd75068f050b527f009f7f3b5
    requirements-dev.txt       bab2d8c55f501d63c018d6f418af0a9e6bd921e2a57035aabdc78dda6021c958

The five files whose hashes match the T417 handoff are the evidence for section 4. The Makefile hash differs from the one in that document because of the check-matrix target, and that is the only executable file in the shipping tree that the two new commits touch.

The working tree also holds three untracked files that are not in the chain and are not part of this handoff: evidence/body_limit_audit.md, reports/clean_clone_t389.txt and reports/hostile_guard_landed.txt. A checkout of d6f7193 does not get them, and nothing in the deployed path reads them.

## 11. What is verified, what is quoted, and what is not claimed

Verified by me at d6f7193 on 9 December 2026:

- `make check-matrix` at d6f7193 is green on both interpreters: 36 tests OK under /usr/bin/python3 3.12.3 with Pillow 10.2.0 in 6.060s, and 36 tests OK under python3 3.14.9 with Pillow 13.0.0 in 8.277s, exit 0 twice.
- The 36 tests split 5, 2, 6, 1, 18 and 4 across the six files, measured one file at a time under 3.12.3.
- Nine commits in c237047..d6f7193, nine by first-parent count, zero merges, zero commits without exactly one parent, and the range listed commit by commit.
- c237047 is the merge-base of t332-http-extract and t389-stream-body (exit 0), c237047 is an ancestor of d6f7193 (exit 0), and d6f7193 is not an ancestor of t332-http-extract (exit 1).
- One branch carries d6f7193 (`git branch --contains`).
- web/service.py, reader/pipeline.py, tests/test_web_http.py, requirements.txt and requirements-dev.txt at d6f7193 hash the same as at 6555397, and the Makefile differs only by the check-matrix target.
- No remote is configured, no remote-tracking ref exists, the branch has no upstream, and there is no FETCH_HEAD. Nothing is pushed.
- Rollback rehearsal at c237047: 29 tests OK and exit 0 under both interpreters, in a detached worktree.

Quoted from earlier work, not re-run by me for this ticket:

- The 20 MiB memory figures, 1.15 MiB traced peak cold and 1.14 MiB warm, 0.00 MiB RSS delta, and the 223.56 MiB figure at c237047. These come from the T417 and T393 evidence, and section 4's hashes are the reason they still apply.
- The four-key 422 bodies captured from live responses at 6555397. The code that produces them, web/service.py, is byte-identical at d6f7193, and tests/test_web_error_keys.py pins one test per key in the run above.

Not verified, and not claimed:

- No production WSGI server was involved. Every request went to wsgiref.simple_server or to the callable directly, on loopback. The tree has one route and no deployment config.
- No concurrent uploads were run, so the per-request peak is not a load figure.
- Disk usage is not measured in bytes. The "one temp file, up to 20 MiB per in-flight upload" claim rests on the mkstemp call count and on the removal of the spool path.
- The extractor behind the route is still stub_extract, which reads no pixels. A 200 means the upload arrived intact, the image header was inside the budget, and the record satisfies the contract. It does not mean anything was read off the sheet.
- The pixel budget covers PNG and JPEG only. A GIF, WebP or BMP that Pillow used to identify now gets 415 image_unreadable, and a JPEG whose SOFn sits past the first 1 MiB is refused as unreadable.
- The matrix script proves the two named interpreters. It cannot prove the deployed host has both, and its exit 2 exists so that a missing interpreter is a finding rather than a green run.

Ship t389-stream-body at d6f7193835ced831b1ed9a15b4465e25cffb7195. Deploy nothing else under this handoff.

Liskov Anda
