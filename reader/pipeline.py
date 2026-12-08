"""The reader: one sheet image in, one record out.

`extract()` is the only entry point. It takes the path to one image, hands it to an
extractor, and refuses to return anything that does not satisfy the frozen record
contract in `schema/record.schema.json`. A record that fails validation raises
`jsonschema.exceptions.ValidationError`; nothing is coerced, repaired or dropped on
the way out.

The extractor behind it at this commit is `stub_extract()`, which reads no pixels and
returns `fixtures/sample_record.json` unchanged. It exists so the entry point, the
contract check and the tests can be wired together before there is a model to call.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Mapping

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
STUB_RECORD_PATH = ROOT / "fixtures" / "sample_record.json"

# An extractor takes the path of one image and returns a record-shaped mapping. It is
# not required to validate; extract() does that, so a broken extractor surfaces as a
# schema error at one place instead of each extractor inventing its own check.
Extractor = Callable[[Path], Mapping[str, Any]]


def load_json(path: Path) -> Any:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def record_validator() -> Draft202012Validator:
    """The validator for the frozen contract, built once per process."""
    return Draft202012Validator(load_json(SCHEMA_PATH))


def validate_record(record: Any) -> Any:
    """Return `record` unchanged if it satisfies the contract, else raise.

    Raises `jsonschema.exceptions.ValidationError` naming the failing path inside the
    record. The error is the schema's own, unwrapped, so a caller sees which key broke
    and why.
    """
    record_validator().validate(record)
    return record


def stub_extract(image_path: Path) -> dict:
    """Return `fixtures/sample_record.json` unchanged, ignoring the image.

    This is a stub. It reads no pixels, so the sheet_id, the numbers, the confidences,
    the boxes and the `image_sha256` in the record all come from the fixture and not
    from `image_path`. It is not a reader and must not be described as one.
    """
    return load_json(STUB_RECORD_PATH)


def extract(image_path: str | Path, *, extractor: Extractor = stub_extract) -> dict:
    """Read one sheet image and return a record that satisfies the contract.

    `image_path` must name an existing file. `extractor` defaults to the stub and is
    the seam tests use to observe the path and to inject a deliberately bad record.
    """
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"no image file at {path}")
    record = extractor(path)
    return validate_record(record)
