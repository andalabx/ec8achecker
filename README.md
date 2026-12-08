# NaijaOCR

Open reader and verification layer for Nigerian election result sheets (Form EC8A), with a
public benchmark. This repository is the monorepo. At this commit it is a skeleton: four
component directories with a README each, the frozen JSON record contract, and the contract
test. There is no upload path, no extraction, no UI and no model call in the tree.

Source of truth for scope: `docs/NAIJAOCR_PLAN.md` in the AndaLabX agents repo.

## Layout

    reader/     extraction and pipeline code (Liskov)
    web/        web application, mobile-first at 390px (Liskov, P1)
    bench/      NaijaOCR-Bench corpus, loader, scoring (Pierce)
    model/      model cards, bake-off configs, conversion notes (Pierce)
    schema/     record.schema.json, the output contract from plan section 4
    fixtures/   hand-written records used by tests
    tests/      contract tests

Each component directory holds a README and nothing else. That is deliberate: this ticket
creates the skeleton and the contract, and nothing may depend on code that does not exist yet.

## The contract

`schema/record.schema.json` is JSON Schema draft 2020-12 and covers one record per sheet, as
specified in plan section 4. It fails closed: unknown keys are rejected at every level, so a
field added to the record requires a schema change and a review.

Two plan rules are not expressed in the schema because base JSON Schema cannot express them.
A sheet with an unread row must carry status `INCOMPLETE` and no total, and the three `checks`
booleans must agree with the numbers in the record. The reader pipeline enforces both and its
tests assert them. The schema's own description says this, so nobody mistakes structure for
truth.

## Tests

The contract test validates `fixtures/sample_record.json` against the schema, asserts that
seventeen deliberately wrong fields are rejected, and checks that the fixture's arithmetic is
self-consistent so the `checks` block cannot lie.

    python -m pytest -q
    python -m unittest discover -s tests

Both commands pass at this commit. Development dependencies are in `requirements-dev.txt`
(`pytest`, `jsonschema`). The test does not need network access.

Note on interpreters: this host's `python3` is 3.14 without pytest, while `python3.12` has
pytest 9.2. Either works for the suite; the numbers reported in `REVIEW.md` name the
interpreter used.

## Scope rules

The tool reports what a sheet says and whether the figures reconcile. No winner projection,
no accusation output, no silent repair of arithmetic. See plan section 3 for the invariants
and section 10 for the rules that bind every commit.

## Licence

Plan section 8 sets Apache-2.0 for code and CC-BY-4.0 for annotations. Licence files are not
in the tree yet. Nothing here is published, and there is no remote configured.
