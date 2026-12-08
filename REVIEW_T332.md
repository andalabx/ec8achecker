# T332 review: one extract entry point against the frozen record contract

Branch `t329-extract-endpoint` in `/home/liskov/work/repos/naijaocr`, based on
`c38040f` (T317). The code commit is `c9e37c7`. No remote is configured, nothing was pushed,
no model was called, and nothing added here starts a server or renders a page. `REVIEW.md`
still holds the T317 review; this file is the T332 review.

## Result

`reader.extract(image_path)` is now the single way into the reader. It takes the path of one
image, hands it to an extractor, and returns a record only if that record satisfies
`schema/record.schema.json`. A record that breaks the contract raises the schema's own
`jsonschema.exceptions.ValidationError` naming the failing path, so a caller cannot receive a
record that was never checked. The extractor behind it is a stub that returns
`fixtures/sample_record.json` unchanged. Two tests cover the accept path and the refuse path.
Both runners are green.

## What changed

`reader/pipeline.py` holds the entry point, the schema loader with a process-wide cached
validator, `validate_record`, and `stub_extract`. `reader/__init__.py` exports `extract` and
the supporting names. The module is named `pipeline`, not `extract`, so that `reader.extract`
is the function and not also a submodule of the same name.

`extract` checks that the path is an existing file before calling the extractor, then
validates the result. The extractor is a keyword-only argument, `extractor=stub_extract`,
which is the seam the refuse-path test uses. Extractors do not validate; one place does.

`fixtures/sample_sheet_stub.png` is a generated placeholder, 826x1169, white with rule bars
and no numbers, produced by the new `scripts/make_fixture_image.py` with `zlib` and `struct`
only. Geometry is fixed, so regeneration produces the same bytes.

`tests/test_reader_extract.py` adds the two tests. The first calls `extract` with the default
stub on the fixture image and validates the result with an independent validator, so deleting
the entry point's validation step cannot leave it green. The second injects a record whose
`status` is `PROBABLY_FINE` and asserts the entry point raises `ValidationError`, that the
error path is `['status']`, and that the message quotes the bad value.

`README.md` and `reader/README.md` were corrected. Both previously said the repository held no
extraction code and that every component directory held only a README. That is no longer true
for `reader/`.

## What is verified

Four runs, each quoted below.

1. Full suite, both runners: green, `7 passed, 17 subtests passed` under pytest 9.2.0 and
   `Ran 7 tests` under unittest on Python 3.14.9.
2. Falsification of the refuse path. With `reader.pipeline.validate_record` replaced by an
   identity function, `test_invalid_record_fails_with_the_schema_error` fails with
   `AssertionError: ValidationError not raised`. So the test does depend on the entry point
   validating, and it is not passing because the fixture happens to be valid.
3. Falsification of the accept path. `fields.total_valid.confidence` set to `1.98` in
   `fixtures/sample_record.json` turns the suite red in two places: the entry point refuses to
   return the record, and the T317 contract test reports
   `1.98 is greater than the maximum of 1`. The fixture was restored from a byte copy and its
   SHA-256 matches the backup, `1bf0324a...4291b23`.
4. Missing input. `extract("fixtures/does_not_exist.png")` and `extract("reader")` both raise
   `FileNotFoundError: no image file at ...`. A returned record is a fresh object per call, so
   a caller mutating it cannot corrupt the fixture.

An earlier falsification attempt of mine was vacuous and is worth recording. I patched
`reader.extract.validate_record` through `import reader.extract as ex`, but that name resolved
to the function exported by the package, not the module, so the patch landed on the function
object and the run proved nothing. Renaming the module to `pipeline.py` removed the ambiguity,
and the falsification above was rerun against the module and does fail as it should.

## Test output, as run

    $ python3.12 -m pytest -q
    .......                                                 [100%]
    7 passed, 17 subtests passed in 0.15s

    $ python3 -m unittest discover -s tests
    .......
    ----------------------------------------------------------------------
    Ran 7 tests in 0.046s

    OK

## verify_change.py output

    {
      "repo": "/home/liskov/work/repos/naijaocr",
      "commit": "c9e37c7 reader: one extract entry point, stub extractor, contract-checked output (T332)",
      "interpreter": "/usr/bin/python3.12",
      "checks": {
        "author_ok": false,
        "email_ok": false,
        "branch_not_main": true,
        "no_remote": true,
        "tests_pass": true,
        "diff_whitespace_ok": true
      },
      "test_output": ".......                                                 [100%]\n7 passed, 17 subtests passed in 0.15s\n",
      "diff_check": ""
    }

`author_ok` and `email_ok` are false, and that is correct for this commit. The script
compares the author against `Anda Usman` and the email against Anda's two addresses. This
commit is mine, `Liskov Anda <liskov@andalabx.com>`, because fleet work is committed under
its own author and I do not use Anda's identity. The script's allowlist has one member and
cannot express that. I left the script alone rather than widening a check to make my own
commit pass, and recorded it below as a follow-up. Every other check is true: branch not
main, no remote, tests pass, diff whitespace clean.

## Diff summary, against c38040f

    README.md                      |  35 +++++++++++------
    fixtures/sample_sheet_stub.png | Bin 0 -> 6986 bytes
    reader/README.md               |  37 ++++++++++++++----
    reader/__init__.py             |  19 +++++++++
    reader/pipeline.py             |  75 +++++++++++++++++++++++++++++++++
    scripts/make_fixture_image.py  |  86 +++++++++++++++++++++++++++++++++++++++++
    tests/test_reader_extract.py   |  70 +++++++++++++++++++++++++++++++++
    7 files changed, 303 insertions(+), 19 deletions(-)

## What is left

The stub is not a reader. It returns a record in contract shape without reading a pixel, so
the record's numbers, boxes, confidences and `image_sha256` come from the fixture and the hash
does not match the fixture image (`9f2c1d0b...f7e6d5c4` against `9cba4930...bb17a3f9`). The
plan's traceability rule is therefore unmet by this code, and `reader/README.md` states it
rather than letting the green suite imply otherwise. A real extractor has to derive
`image_sha256` from the bytes it was given and fill `first_seen` at sight.

Layout detection, recognition, the two-pass agreement step, the arithmetic checks and the
`INCOMPLETE`/no-total rule are all absent. So is any model call, any upload path and any UI,
which is what the ticket asked for. `scripts/verify_change.py` still hardcodes one committer
identity, which will report false for any fleet member other than Anda. `REVIEW.md` still
describes T317 and says the reader directory is empty, so it needs a pointer to this file or a
rewrite when the history is tidied.
