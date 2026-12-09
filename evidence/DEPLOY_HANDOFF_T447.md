# Deploy handoff: advance to d127ac0 (T453)

Date: 9 December 2026, WAT (UTC+01:00)
Ticket: T453 (engineering). Supersedes the tip claim in evidence/DEPLOY_HANDOFF_T432.md and does not replace its content.
Repo: /home/liskov/work/repos/naijaocr
Branch: t447-waitress
Handoff target: d127ac09474e052f45812e0d3da5a5e31dfd8d2f (d127ac0), "web: serve web.wsgi:application under waitress and record the T436 probe (T447)"
Previous handoff: 816bcab5bfb80b68367172ca0a9b9432af674c23 (816bcab), named by DEPLOY_HANDOFF_T432.md
Scope: handoff document only. Nothing was pushed and nothing was deployed. This commit adds one file and changes no runtime code.

## 1. Result

The deploy handoff moves from 816bcab to d127ac0. The two are on one line with no merge: 816bcab is the merge base of 816bcab and d127ac0, and d127ac0 sits two commits further on through 1e6331b (T436). The tree at d127ac0 serves `web.wsgi:application` under waitress 3.0.2, which is the pin T449 wrote into `requirements-prod.txt`. In a fresh clone at d127ac0, `make check` ran 37 tests and reported OK with exit 0 under both python3.12 and python3, and one real POST to the app under the pinned waitress returned the same 1,122-byte record, `f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1`, that T432 and T422 recorded.

Where the previous handoff named a wsgiref host with no server installed, this one names a commit that has the server pinned, installed and observed answering.

## 2. The parent chain from 816bcab to d127ac0

Read from the clone in section 5, not from the working repository:

    $ git merge-base --is-ancestor 816bcab d127ac0 ; echo $?
    0
    $ git merge-base 816bcab d127ac0
    816bcab5bfb80b68367172ca0a9b9432af674c23
    $ git rev-list --count 816bcab..d127ac0
    2
    $ git log --format='%H %s' 816bcab..d127ac0
    d127ac09474e052f45812e0d3da5a5e31dfd8d2f web: serve web.wsgi:application under waitress and record the T436 probe (T447)
    1e6331b925fea69819ca101563ec1762ca2d43f7 scripts: record 20 sequential /extract requests through the production entry (T436)

The merge base of the old handoff and the new one is the old handoff itself, so nothing on the line was rewritten and the advance is a fast-forward. `git cat-file -p` on each commit gives the links directly:

    d127ac0  parent 1e6331b925fea69819ca101563ec1762ca2d43f7
    1e6331b  parent 816bcab5bfb80b68367172ca0a9b9432af674c23
    816bcab  parent cc0737c  (the T432 WSGI entry point, node of the T440 chain)

Both commits carry author and committer date 9 December 2026, 01:28:13 and 01:44:13 +0100.

What the two commits change, cumulatively from 816bcab:

    $ git diff --name-status 816bcab d127ac0
    A    reports/extract_load20.txt
    A    reports/extract_load20_waitress.txt
    A    requirements-server.txt
    A    scripts/probe_extract_load20.py
    M    web/README.md

    $ git diff --stat 816bcab d127ac0
     reports/extract_load20.txt          |  95 +++++++++
     reports/extract_load20_waitress.txt | 132 +++++++++++
     requirements-server.txt             |  11 +
     scripts/probe_extract_load20.py     | 670 ++++++++++++++++++++++++++
     web/README.md                       |  11 +-
     5 files changed, 915 insertions(+), 4 deletions(-)

No file under `web/`, `reader/` or `schema/` other than the README changed, and the Makefile did not change. The route and the reader at d127ac0 are the bytes T432 and T422 measured.

## 3. Branch state

Ten refs in the clone: one local branch, `origin/HEAD`, and eight remote-tracking branches. The tips:

    t317-skeleton         c38040f  NaijaOCR: monorepo skeleton and frozen record contract (T317)
    t329-extract-endpoint 08b1393  REVIEW_T332: record what the entry point does and does not do
    t332-http-extract     c237047  web: bound the body on bytes read and require the multipart close delimiter (T385)
    t389-stream-body      2508858  evidence: hand off the deploy at d6f7193 with the nine-commit chain (T429)
    t403-handoff          885b888  tests: pin the three T377 hostile fixtures against the POST /extract route (T404)
    t432-wsgi-entry       816bcab  evidence: retire the no-deployment-config line and name the WSGI target (T440)
    t436-load20           20021c7  scripts: record 20 sequential /extract requests through the production entry (T436)
    t447-waitress         c42b0b3  deploy: pin the production dependency set and write the host runbook (T449)

t447-waitress is the branch to ship and its tip is c42b0b3, not d127ac0. T449 committed on top of the handoff target:

    $ git merge-base --is-ancestor d127ac0 t447-waitress ; echo $?
    0
    $ git diff --name-status d127ac0 c42b0b3
    A    deploy/HOST_RUNBOOK.md
    A    deploy/ec8achecker.service
    A    reports/host_runbook_verification.txt
    A    requirements-prod.txt

Those four files are documentation and configuration, and all four are additions. So the runtime tree at the branch tip is the runtime tree at d127ac0, and the runbook and the pinned dependency set describe the code this handoff names. Reading the tip as the handoff target costs one line of care: check out d127ac0 for the code, then apply c42b0b3 for the requirements file and the unit draft.

    $ git remote -v
    (no output: this repository has no remote configured)

The working tree at the time of this commit holds four untracked files that no commit owns: `evidence/body_limit_audit.md`, `reports/check_matrix_redpath.txt`, `reports/clean_clone_t389.txt` and `reports/hostile_guard_landed.txt`. They are left untouched and are not in this commit.

## 4. The waitress pin carried from T449

`requirements-prod.txt` exists at the branch tip, so the pin is quoted from it. The file is one commit above the handoff target; its sha256 and git blob sha1 are in section 7.

    waitress==3.0.2 \
        --hash=sha256:c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e

The same version and the same hash appear in three other places, all read for this ticket:

- `requirements-server.txt` at d127ac0, the file T447 added: same version, same hash, and its comment names the same wheel, `waitress-3.0.2-py3-none-any.whl`.
- `reports/extract_load20_waitress.txt`, the T447 probe record: `wheel sha256` and `wheel bytes 56232` on the same wheel.
- The wheel itself. `sha256sum` on the file the T449 verification used, `/home/liskov/.hermes/cache/scratch/t447_wheel/waitress-3.0.2-py3-none-any.whl`, returns `c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e`. A second copy under `scratch/t449_wheels/` hashes the same. So the pin names bytes that exist on this host and have not drifted from the ones T447 installed.

The pin is also enforceable. Installed into a clean venv from the local wheel only, offline:

    $ pip install --no-index --no-deps --require-hashes --find-links <dir> -r waitress_pinned.txt
    Successfully installed waitress-3.0.2        exit 0
    $ pip install --ignore-installed ... -r waitress_one_hex_digit_flipped.txt
    ERROR: THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE.
            Expected sha256 c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2d
                 Got        c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e
                                                 exit 1

That establishes the hash matches these bytes. It does not establish what the index serves today, because the runs above used `--no-index` against a local file.

## 5. Proof from a fresh clone

The clone is local, since the repository has no remote, and it was made the plain way with no hard links:

    $ git clone --no-hardlinks /home/liskov/work/repos/naijaocr clone1
    $ git --version
    git version 2.43.0

Clone path `/home/liskov/.hermes/cache/scratch/t453/clone1`. Every command in sections 2, 3, 5, 6 and 7 was run inside it. The tree it holds at d127ac0 is the same object as the tree the working repository holds at d127ac0:

    clone1     $ git rev-parse d127ac0^{tree}
               a732dd3b36a0d728916136b07a4693ef7ac0c3bf
    working    $ git rev-parse d127ac0^{tree}
               a732dd3b36a0d728916136b07a4693ef7ac0c3bf

Checked out detached at d127ac0, `git status --porcelain` printed nothing.

`make check`, twice, in that clone:

    $ make check PYTHON=python3.12
    Ran 37 tests in 7.242s
    OK                              (exit 0)
    $ make check PYTHON=python3.12   (second run, same tree)
    Ran 37 tests in 5.168s
    OK                              (exit 0)
    $ make check PYTHON=python3
    Ran 37 tests in 4.155s
    OK                              (exit 0)

`python3.12` is 3.12.3 with jsonschema 4.10.3 from the system site packages. `python3` is 3.14.9. The seven files in `TEST_FILES` are the seven files present in `tests/`, including `tests/test_wsgi_entry.py`, so the entry point the handoff names is covered by the suite that passed.

The fresh clone was not asked to install the pinned set to run the suite. That is deliberate: the suite needs no waitress, and `make check` passing in a tree with no venv shows the tests do not depend on the server being present. Section 6 installs the pin separately and exercises it.

## 6. The handoff commit served under the pinned waitress

Same clone, still at d127ac0, no network. A venv with `--system-site-packages` from python3.12, then the pinned wheel installed with `--require-hashes`, then the app started the way `scripts/serve_prod.sh` starts it on a host that has waitress:

    $ .venv-serve/bin/python -m waitress --listen=127.0.0.1:18733 web.wsgi:application
    (listener confirmed with ss: 127.0.0.1:18733, pid 2064827)

    $ curl -sS -D hdr.txt -o body.json -X POST -F image=@fixtures/sample_sheet_stub.png \
           http://127.0.0.1:18733/extract
    HTTP/1.1 200 OK
    Content-Length: 1122
    Content-Type: application/json
    Date: Wed, 09 Dec 2026 01:28:44 GMT
    Server: waitress

    fixture sha256   9cba4930df65e7599da828245908fecd2c2f7799f961705d68bd6e66bb17a3f9  (7154 bytes)
    body bytes       1122
    body sha256      f23881b5436f536f70d7276ed8acbd82d9d668632c2fb9a4c9f2d0a5ad5363f1
    top-level keys   checks, fields, first_seen, image_sha256, provenance, rows, sheet_id, status, unread_rows
    sheet_id 024-13-04-006, status COMPLETE

That body hash is the frozen figure from the T422 handoff and from the T432 supplement, reproduced here from a clone at d127ac0 through waitress instead of wsgiref. The extractor is still `stub_extract`, so a 200 means the upload was framed, bounded and passed the contract. It does not mean a sheet was read.

Two more requests against the same server, to show the route's own refusals still hold through this server:

    $ curl http://127.0.0.1:18733/extract
    status=405 bytes=72
    {"error": "method_not_allowed", "message": "/extract accepts POST only"}

    $ curl -X POST -F image=@fixtures/hostile/png_20000x20000_header.png ...
    status=413 bytes=212
    {"error": "image_too_large", "height": 20000, "max_pixels": 40000000,
     "max_side": 20000, "pixels": 400000000, "width": 20000, ...}

    /proc/2064827/status VmHWM  27,552 kB  (26.9 MiB)

The server was stopped with SIGTERM, port 18733 closed and the process exited. The 27,552 kB is one serving process after three requests, not a per-request figure and not comparable to the 20-request peak in the T447 record.

## 7. Artifact hashes at d127ac0

`sha256sum` and `git ls-tree -r` in clone1 at d127ac0, except the last four rows, which exist only at the branch tip c42b0b3 and are labelled as such.

    file                                  sha256                                                              git blob
    web/wsgi.py                           97f4d82972d0d3842e3514fb2bf646a964e972037fee022e43d886c7ace3fd3d  decb9bf52e8deda633d358f07b1f02764830aebe
    web/service.py                        ed603de9f17d3ec8f901d96847b849d5a3ba88b81364dbbb1b52917f1a654748  955fb1f75768effd12ce08292c94fe425a56e025
    scripts/serve_prod.sh                 80af9e8014ae51feb19e48d5d882291e8c94c5f0c8357e899c527b69fbc06469  7729839a293fafb38f312d0be0eb0832e6382059
    Makefile                              9e1d158c3a7133ac5103ad6ab4e62035c609462d62e37717fed316eeb6f1d06e  69d6baaf85d8c6db3b14fbf3a33f031c80d4e47d
    requirements-server.txt               cd40b4dbf725d547d2698f4a065f7cfbefa52eb50be333272745537612b5b5f4  4d0eacdf3d14433702a71095ca86460d4803d5c9
    scripts/probe_extract_load20.py      202d04f0ddcb0d1efc1c9bbd14a0e5f49cc35a1e98cbcb03b589bb1cb44d0712  5f7bc4dcb22f40bac19a689bc0f18ae619029630
    reports/extract_load20_waitress.txt   e3ae93136769764d66fa098c054d18fb67e845b040db8b1cb853a8e661950dbe  45ed279f91754ee6d95bf69ed653ce05fab9fcf6
    reports/extract_load20.txt            4ea753159d58db37ed0c6e20e4bbed6aa4489b72141ce3eac695a010e4df2858  d80d8478a6575df4eb73577019cddd7ee1a9248c
    web/README.md                         b69a892a3cf0c117604b3b3647ab19a23a818137edbd2a5dcdf81cbae852cd45  bc4910a4c873749e82d5fa40be9f608eceb2715b

    at c42b0b3 (T449, above the handoff target):
    requirements-prod.txt                 b489ba46cdd2580e327bb5eb9a1367fb03e17a44e01feec11ef6e4d337867762  9054fe3c2936a630417ba85b9c68cb1f1aa40cb0
    deploy/HOST_RUNBOOK.md                e2fe2964cc411e95218ef1e7f323f29cc721f50c3789f364cf314624f6825de4  386883b47722abaabdaab158f96f8f62989d2069
    deploy/ec8achecker.service            c74709c1efa6ccd5dbb20d3260ba7746b382d1e9c7b93edacd4e6e9b9ca8a461  095c08c34a74ff8c1dfa0da57eef526678be43d3
    reports/host_runbook_verification.txt afde5d1b14f540f1db0d3e6d653ec31a498c629209f63b83554243361c8f44d1  e7fd24b482380e0d522758866e069174decbeaed

The four runtime hashes match the table in DEPLOY_HANDOFF_T432.md line for line: `web/wsgi.py` 97f4d829, `web/service.py` ed603de9, `scripts/serve_prod.sh` 80af9e80, `Makefile` 9e1d158c. Nothing in the runtime moved between the T432 handoff and this one.

## 8. What this does not prove

- The load figures are quoted, not re-measured. p50 5.383 ms, p95 9.512 ms, 13 x 200 and 7 x 413, peak RSS 24,340 kB, no `naijaocr-upload-*` file left behind, `Server` header waitress on 20 of 20: all of that is read from `reports/extract_load20_waitress.txt` at d127ac0. This ticket sent three requests, not twenty.
- The T447 record says `git HEAD 1e6331b` in its own header, because the probe ran before the report was committed. That is not a mismatch with d127ac0: `web/README.md` and the probe script are the only files d127ac0 changes, and neither is loaded by the app.
- One client, one connection per request, no concurrency, no keep-alive, no TLS, no supervisor, no restart policy. Nothing was installed beyond the two throwaway venvs in the scratch directory, and nothing was deployed.
- gunicorn was not exercised at all. The pinned set names waitress only.
- `make check` passed under system jsonschema 4.10.3 and the T447 record used 4.26.0 from the repo venv, so the two runs are not byte-identical environments. Both exit 0.
- The wheel hash proves the pin matches the bytes on this host. It does not prove what the package index serves today; see the `--no-index` note in section 4.
- No push, and no remote to push to. Nothing in this document was verified against a second host.

## 9. Commit and state

Branch t447-waitress, one doc-only commit on top of c42b0b383b471f28a327aa1766ef675cb4b774b5 that adds this file and nothing else. No remote is configured in this repository, nothing was pushed and nothing was deployed.

This file cannot name its own commit or its own sha256, since either would change them. Read both from the repository:

    git log -1 --format=%H -- evidence/DEPLOY_HANDOFF_T447.md
    git status --porcelain          # expect nothing but this file in the commit

For the code, check out the handoff target itself, not the branch tip:

    git checkout d127ac09474e052f45812e0d3da5a5e31dfd8d2f

Then `make check PYTHON=python3.12` and expect 37 tests, OK, exit 0, and compare `sha256sum` for the nine files above against section 7.

Liskov Anda
