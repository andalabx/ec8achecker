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
refuses a file whose declared width and height are outside the budget below. The header
is parsed from the bytes themselves — the `IHDR` chunk of a PNG, the `SOFn` frame header
of a JPEG — so the decision does not depend on an image library agreeing that the file
is identifiable, and no pixel row is decoded. A file over the budget raises
`ImagePixelBudgetExceeded`, which names its own error key for the HTTP layer to return.
A file whose header cannot be parsed raises `ImageHeaderUnreadable`, which is a refusal
too: bytes this module cannot read are never handed to an extractor as if they were a
sheet.
"""

from __future__ import annotations

import json
import struct
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Mapping

from jsonschema import Draft202012Validator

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

# The error key for a body whose header this module cannot parse at all. It is distinct
# from `image_too_large`: that one means a header was read and is over the budget, this
# one means there are no dimensions to compare. The HTTP layer answers 415 with it.
IMAGE_HEADER_UNREADABLE = "image_unreadable"

# How much of the file is read to find the header. A PNG `IHDR` ends 24 bytes in; a JPEG
# `SOFn` sits after its `APPn` and `DQT` segments and before the scan data, so one
# mebibyte of prefix is past every header a real photograph carries and still bounds the
# read. A file whose frame header is not inside this window is refused as unreadable.
MAX_HEADER_BYTES = 1 << 20

# Front of the two containers this reader accepts. PNG first because it is what the
# fixtures and the route tests upload; JPEG because that is what a phone camera produces.
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SOI = b"\xff\xd8"

# Start-of-frame markers, all of which carry the same three fields after their length:
# precision, height, width. `DHT` (0xC4), `JPG` (0xC8) and `DAC` (0xCC) sit inside these
# ranges but are not frame headers and are skipped as ordinary segments.
JPEG_SOF_MARKERS = frozenset(
    (*range(0xC0, 0xC4), *range(0xC5, 0xC8), *range(0xC9, 0xCC), *range(0xCD, 0xD0))
)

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


class ImageHeaderUnreadable(Exception):
    """Raised when the bytes are not an image whose header this module can parse.

    No dimensions are claimed, because none were read. The file is refused instead of
    being passed to an extractor: a body that is not a PNG or JPEG header is not a sheet,
    and handing it on would answer 200 from an extractor that never looked at it.
    `error_key` is the name the HTTP layer puts in its 415.
    """

    error_key = IMAGE_HEADER_UNREADABLE

    def __init__(self, detail: str) -> None:
        super().__init__(f"image header cannot be parsed: {detail}")


def _png_size(data: bytes) -> tuple[int, int] | None:
    """`(width, height)` from the PNG `IHDR`, which must be the first chunk.

    Only the 24 bytes of signature plus `IHDR` are inspected: the chunk length must be 13,
    the type must be `IHDR`, and the two 32-bit big-endian fields after it are the size.
    No later chunk is read, so the cost does not depend on what the file declares.
    """
    if len(data) < 24 or not data.startswith(PNG_SIGNATURE):
        return None
    length, chunk_type = struct.unpack(">I4s", data[8:16])
    if chunk_type != b"IHDR" or length != 13:
        return None
    return struct.unpack(">II", data[16:24])


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    """`(width, height)` from the first `SOFn` frame header of a JPEG.

    The walk starts after `SOI` and skips each segment by its declared length until a
    start-of-frame marker appears. A frame header is `length, precision, height, width` in
    big-endian order, so the two values are read at a fixed offset inside it. `SOS`, `EOI`
    and any byte that is not where a marker belongs end the walk: a file with no frame
    header before its scan data declares no size this module can bound.
    """
    if not data.startswith(JPEG_SOI):
        return None
    index = 2
    end = len(data)
    while index < end:
        if data[index] != 0xFF:
            return None
        while index < end and data[index] == 0xFF:
            index += 1  # fill bytes, legal before a marker
        if index >= end:
            return None
        marker = data[index]
        index += 1
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            continue  # standalone markers carry no length
        if marker in (0xD9, 0xDA):
            return None  # EOI or start of scan before any frame header
        if index + 2 > end:
            return None
        (length,) = struct.unpack(">H", data[index : index + 2])
        if length < 2 or index + length > end:
            return None
        if marker in JPEG_SOF_MARKERS:
            if length < 7:  # length, precision, height, width at minimum
                return None
            height, width = struct.unpack(">HH", data[index + 3 : index + 7])
            return width, height
        index += length
    return None


def image_header_size(image_path: str | Path) -> tuple[int, int] | None:
    """Return `(width, height)` parsed from the file's header, or None if it has none.

    At most `MAX_HEADER_BYTES` of the file are read and nothing is decoded: a PNG is
    answered from its `IHDR`, a JPEG from its `SOFn`. None means the bytes are not one of
    those two containers, or the frame header is not inside the window; it declares no
    pixel count, and `check_pixel_budget()` refuses it rather than letting it through.
    """
    path = Path(image_path)
    with path.open("rb") as handle:
        data = handle.read(MAX_HEADER_BYTES)
    for parse in (_png_size, _jpeg_size):
        size = parse(data)
        if size is not None:
            return size
    return None


def check_pixel_budget(image_path: str | Path) -> tuple[int, int]:
    """Refuse an image whose header is outside the budget, before anything decodes it.

    Returns the header `(width, height)`. Raises `ImagePixelBudgetExceeded` when the area
    or either side is over budget, and `ImageHeaderUnreadable` when the bytes carry no
    header this module can parse — an unparseable body is a refusal, not a pass to the
    extractor.
    """
    size = image_header_size(image_path)
    if size is None:
        raise ImageHeaderUnreadable(
            "not a PNG IHDR or JPEG SOFn header in the first "
            f"{MAX_HEADER_BYTES} bytes"
        )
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
    file that would decode into an oversized image never reaches a decoder at all, and a
    file whose header cannot be parsed is refused rather than read as a sheet.
    """
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"no image file at {path}")
    check_pixel_budget(path)
    record = extractor(path)
    return validate_record(record)
