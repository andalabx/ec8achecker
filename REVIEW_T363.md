# T363 review: one test per key of the 422 contract error

Branch `t332-http-extract` in `/home/liskov/work/repos/naijaocr`, base `b585981`
("web: name the missing field in the contract error (T350)"). Test commit `fff60e1`.
Local only: no remote configured, nothing pushed, no deploy, no schema change, no change
to any route.

## Result

`api_contract.md` (T358) documents the record-contract failure as a body with exactly four
keys: `error`, `field`, `path`, `message`. `tests/test_web_error_keys.py` adds one test per
key. Each test drives a distinct broken record through a real socket to `POST /extract`,
asserts `422`, asserts the body is exactly those four keys, and pins that one key's
literal value.

## What changed

New file only: `tests/test_web_error_keys.py`, class `ContractErrorKeyTest`.

| Test | Key | Trigger | Asserted value |
| --- | --- | --- | --- |
| `test_error_key_is_the_fixed_code` | `error` | `status` = `PROBABLY_FINE` | `record_failed_contract` |
| `test_field_key_names_the_missing_required_property` | `field` | `sheet_id` deleted | `sheet_id`, with `path` `[]` |
| `test_path_key_locates_a_nested_violation` | `path` | `fields.accredited_voters.value` = -1 | `["fields", "accredited_voters", "value"]` |
| `test_message_key_passes_the_schema_message_through` | `message` | `rows[0].party` = `apc` | `'apc' does not match '^[A-Z][A-Z0-9-]{1,11}$'` |

The triggers are chosen so each test fails on a plausible wrong implementation. The `field`
case is the one T350 added the key for: `path` is empty and the name exists only in the
schema's `required` list. The `path` case is depth 3, so a route that returned only the last
segment cannot pass it. The `message` case pins jsonschema's text verbatim, so a route that
invented its own sentence fails.

Each test also runs `Draft202012Validator` over the record it is about to post and requires
at least one error, so a `422` produced by some other branch of the route cannot make it
green. The harness is a local copy of the one in `test_web_http.py` (server on an ephemeral
port, multipart body assembled in the test, `urllib.request` client, server closed in a
`finally`); `test_web_http.py` is untouched.

## Per-key response body, from the real socket

    error   - status = "PROBABLY_FINE"
    {"error": "record_failed_contract", "field": "status", "message": "'PROBABLY_FINE' is not one of ['COMPLETE', 'INCOMPLETE', 'ARITHMETIC_FAIL']", "path": ["status"]}

    field   - sheet_id deleted
    {"error": "record_failed_contract", "field": "sheet_id", "message": "'sheet_id' is a required property", "path": []}

    path    - fields.accredited_voters.value = -1
    {"error": "record_failed_contract", "field": "value", "message": "-1 is less than the minimum of 0", "path": ["fields", "accredited_voters", "value"]}

    message - rows[0].party = "apc"
    {"error": "record_failed_contract", "field": "party", "message": "'apc' does not match '^[A-Z][A-Z0-9-]{1,11}$'", "path": ["rows", "0", "party"]}

Key order in the bytes is `error, field, message, path` because `_json_response` dumps with
`sort_keys=True`; the last body also shows the route stringifying the array index, which is
the route's documented behaviour, not this test's.

## Test output, as run

    $ /home/liskov/work/venvs/t358/bin/python -m pytest -v tests/test_web_error_keys.py
    tests/test_web_error_keys.py::ContractErrorKeyTest::test_error_key_is_the_fixed_code PASSED
    tests/test_web_error_keys.py::ContractErrorKeyTest::test_field_key_names_the_missing_required_property PASSED
    tests/test_web_error_keys.py::ContractErrorKeyTest::test_message_key_passes_the_schema_message_through PASSED
    tests/test_web_error_keys.py::ContractErrorKeyTest::test_path_key_locates_a_nested_violation PASSED
    4 passed in 0.67s

    $ /home/liskov/work/venvs/t358/bin/python -m pytest -q
    ...............                                         [100%]
    15 passed, 17 subtests passed in 1.79s

    $ /home/liskov/work/venvs/t358/bin/python -m unittest discover -s tests
    Ran 15 tests in 2.667s

    OK

11 passed before this change, 15 after; the 17 subtests are unchanged, which is what a
test-only addition should look like.

## Falsification

A copy of the new file with two expectations altered — `"record_failed_contract"` to
`"wrong_code"`, and the depth-3 path to `["fields", "value"]` — run and deleted:

    2 failed, 2 passed in 0.74s
    FAILED ...::test_error_key_is_the_fixed_code
    FAILED ...::test_path_key_locates_a_nested_violation

The assertions are load-bearing. The two `field` and `message` literals were not mutated in
this check; they are pinned to strings the contract prints and jsonschema generates, and both
would have to be wrong in the same way as the route to pass.

## verify_change.py output

    {
      "repo": "/home/liskov/work/repos/naijaocr",
      "commit": "fff60e1 tests: one test per key of the 422 contract error (T363)",
      "interpreter": "/home/liskov/work/venvs/t358/bin/python",
      "checks": {
        "author_ok": false,
        "email_ok": false,
        "branch_not_main": true,
        "no_remote": true,
        "tests_pass": true,
        "diff_whitespace_ok": true
      },
      "test_output": "...............                                         [100%]\n15 passed, 17 subtests passed in 1.79s\n",
      "diff_check": ""
    }

Exit status 1. `author_ok` and `email_ok` are false because the script compares against
`Anda Usman` and Anda's addresses, and this commit is mine, `Liskov Anda
<liskov@andalabx.com>` — the same reason recorded in `REVIEW_T341.md`. I did not widen the
script to make my own commit pass. Every other check is true, and the whole-suite result
above is the one the script ran.

## Diff summary, against b585981

    tests/test_web_error_keys.py | 146 ++++++++++++++++++++++++++++++++++++++++++++
    1 file changed, 146 insertions(+)

## What is left

The eight documented request-shape failures (`not_found`, `method_not_allowed`,
`not_multipart`, `length_required`, `too_large`, `short_body`, `no_image_part`,
`empty_image`) still have no test; this ticket asked for the four keys of the 422 body only. The negative
`Content-Length` defect the contract records at lines 147-150 is still open and still belongs
in its own ticket. Nothing was pushed, so the commit exists only on this local branch.
