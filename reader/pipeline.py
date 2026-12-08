"""The reader: one sheet image in, one record out.

`extract()` is the only entry point. It takes the path to one image, hands it to an
extractor, and refuses to return anything that does not satisfy the frozen record
contract in `schema/record.schema.json`. A record that fails validation raises
`jsonschema.exceptions.ValidationError`; nothing is coerced, repaired or dropped on
the way out.

The extractor behind it at this commit is `stub_extract()`, which reads no pixels and
returns `fixtures/sample_record.json` unchanged. It exists so the entry point, the
contract check and the tests can be wired together before there is a model to call.

Before the extractor is called, `check_pixel_budget()` reads the image header only and
refuses a file whose declared width and height are outside the budget below. It opens
the file with Pillow and reads `.size`; it never calls `.load()`, so no pixel row is
decoded to make that decision. A file that exceeds the budget raises
`ImagePixelBudgetExceeded`, which names its own error key for the HTTP layer to return.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Mapping

from jsonschema import Draft202012Validator
from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
STUB_RECORD_PATH = ROOT / "fixtures" / "sample_record.json"

# The pixel budget for one upload, checked against the header before any decode. 40M px
# is about 120 MB at three bytes per pixel, which is the largest decode this reader is
# willing to attempt; the side limit stops a 1 x 40,000,000 strip, which is inside the
# area budget but would still be a hostile crop. Both limits are inclusive: exactly
# 40,000,000 px with both sides at or under 20,000 passes.
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_SIDE = 20_000

# The error key the HTTP route returns with its 413. It is distinct from `too_large`,
# which is the upload body limit, so a client can tell a big request from a big image.
IMAGE_TOO_LARGE = "image_too_large"

# Pillow's own decompression-bomb limit (89,478,485 px with a warning, an error at twice
# that) is a heuristic that runs inside `Image.open()` and makes the header of anything
# above ~179M px unreadable. It is turned off here so that one explicit, stricter budget
# decides: every image that reaches this module passes `check_pixel_budget()` first, and
# that budget is less than half Pillow's warning threshold. Leaving the heuristic on would
# add a second, less strict gate that answers with a 500 on exactly the files this guard
# exists to refuse.
Image.MAX_IMAGE_PIXELS = None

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


class ImagePixelBudgetExceeded(Exception):
    """Raised when an image header declares more pixels, or a longer side, than budgeted.

    Carries the header dimensions so a caller can report them without decoding the file.
    `error_key` is the name the HTTP layer puts in its 413 body.
    """

    error_key = IMAGE_TOO_LARGE

    def __init__(self, width: int, height: int) -> None:
        self.width = int(width)
        self.height = int(height)
        self.pixels = self.width * self.height
        reasons = []
        if self.pixels > MAX_IMAGE_PIXELS:
            reasons.append(f"{self.pixels} px is over the {MAX_IMAGE_PIXELS} px budget")
        for name, side in (("width", self.width), ("height", self.height)):
            if side > MAX_IMAGE_SIDE:
                reasons.append(f"{name} {side} is over the {MAX_IMAGE_SIDE} px side limit")
        super().__init__(
            f"image header is {self.width}x{self.height}: "
            + ("; ".join(reasons) or "outside the pixel budget")
        )


def image_header_size(image_path: str | Path) -> tuple[int, int] | None:
    """Return `(width, height)` from the header alone, or None if it is not an image.

    Pillow parses the file header to answer this. `.load()` is never called, so no pixel
    data is decoded. A file Pillow cannot identify returns None: it declares no pixel
    count, so there is nothing for the budget to bound, and the caller decides what to
    do with it.
    """
    path = Path(image_path)
    try:
        with Image.open(path) as image:
            return image.size
    except UnidentifiedImageError:
        return None


def check_pixel_budget(image_path: str | Path) -> tuple[int, int] | None:
    """Refuse an image whose header is outside the budget, before anything decodes it.

    Returns the header `(width, height)`, or None when the file is not an identified
    image. Raises `ImagePixelBudgetExceeded` when the area or either side is over budget.
    """
    size = image_header_size(image_path)
    if size is None:
        return None
    width, height = size
    if width * height > MAX_IMAGE_PIXELS or max(width, height) > MAX_IMAGE_SIDE:
        raise ImagePixelBudgetExceeded(width, height)
    return size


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

    The pixel budget is checked on the header here, before the extractor is called, so a
    file that would decode into an oversized image never reaches a decoder at all.
    """
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"no image file at {path}")
    check_pixel_budget(path)
    record = extractor(path)
    return validate_record(record)
