"""Tests for the header-only pixel budget in `reader.pipeline`.

Five claims, one test each.

First, an image whose header declares 20000x20000 — 400,000,000 px, ten times the budget
and over the 20,000 px side limit as well — is refused before anything decodes it. The file
is a real PNG but carries only the signature, `IHDR` and `IEND`, so there are no pixel bytes
in it to read; the refusal therefore cannot depend on a decode. Second, the same entry point
still accepts a 1000x1160 image and returns the record, as a PNG and as a progressive JPEG.
Third, the limits are inclusive:
20,000 x 2,000 is exactly 40,000,000 px and passes, while 20,001 x 10 is 200,010 px and is
refused on the side rule alone. Fourth, `PIL.Image.Image.load` is never called during a
refusal, which is the claim `MAX_IMAGE_PIXELS` being unset did not protect (T373). Fifth, the
route answers 413 with the `image_too_large` key over a real socket, so the named error is
what a client actually receives.

The dimensions are parsed from the bytes — PNG `IHDR`, JPEG `SOFn` — and not asked of an
image library. That is a correctness requirement, not a preference: Pillow 10.2, which
`requirements.txt` allowed, cannot identify the header-only JPEG in `fixtures/hostile/`, so a
guard built on `Image.open()` returned None for it and passed the file to the extractor
(T413). The same test that reads the 20000x20000 PNG header also reads that JPEG header as
30000x30000, and a body with no parseable header at all is refused with
`ImageHeaderUnreadable` instead of being passed on.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import json
import os
import struct
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reader import (  # noqa: E402
    IMAGE_HEADER_UNREADABLE,
    IMAGE_TOO_LARGE,
    MAX_IMAGE_PIXELS,
    MAX_IMAGE_SIDE,
    ImageHeaderUnreadable,
    ImagePixelBudgetExceeded,
    check_pixel_budget,
    extract,
    image_header_size,
    stub_extract,
)
from web.service import make_app  # noqa: E402

SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
BOUNDARY = "----T379boundary"

# The route is behind a bearer token. The token itself is not what this file tests, so it
# is set once here and carried on the one request that goes over a socket.
TOKEN = "t588-test-token"
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)


def chunk(tag, payload):
    """One PNG chunk: length, tag, payload, CRC. Same construction the fixture script uses."""
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def header_only_png(width, height):
    """A PNG with a valid header and no pixel data at all.

    `IHDR` states the dimensions and `IEND` closes the file; there is no `IDAT`. A decoder
    cannot read a pixel out of this, so anything that refuses it did not need to.
    """
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


def real_png(path, width, height):
    """Write a real, decodable PNG of the given size. Grayscale keeps the file small."""
    Image.new("L", (width, height), 255).save(path, format="PNG")


def real_jpeg(path, width, height):
    """Write a real progressive JPEG of the given size.

    Progressive carries `SOF2`, not the `SOF0` of the hostile fixture, so this file exercises
    the rest of the start-of-frame marker set against bytes a decoder accepts.
    """
    Image.new("RGB", (width, height), (10, 20, 30)).save(
        path, format="JPEG", quality=88, progressive=True
    )


def multipart_body(field, filename, payload):
    head = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode("latin-1")
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode("latin-1")


class PixelBudgetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = Path(tempfile.mkdtemp(prefix="naijaocr-t379-"))
        cls.hostile = cls.tmpdir / "header-20000x20000.png"
        cls.hostile.write_bytes(header_only_png(20000, 20000))
        cls.boundary = cls.tmpdir / "header-20000x2000.png"
        cls.boundary.write_bytes(header_only_png(20000, 2000))
        cls.long_side = cls.tmpdir / "header-20001x10.png"
        cls.long_side.write_bytes(header_only_png(20001, 10))
        cls.accepted = cls.tmpdir / "real-1000x1160.png"
        real_png(cls.accepted, 1000, 1160)
        cls.accepted_jpeg = cls.tmpdir / "real-1000x1160-progressive.jpg"
        real_jpeg(cls.accepted_jpeg, 1000, 1160)
        cls.garbage = cls.tmpdir / "not-an-image.bin"
        cls.garbage.write_bytes(b"not an image, no header field at all\n")
        cls.sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        for path in cls.tmpdir.iterdir():
            path.unlink()
        cls.tmpdir.rmdir()

    def test_header_only_20000x20000_is_rejected_before_the_extractor(self):
        seen = []

        def sentinel(image_path):
            seen.append(image_path)
            return dict(self.sample)

        with self.assertRaises(ImagePixelBudgetExceeded) as caught:
            extract(self.hostile, extractor=sentinel)

        error = caught.exception
        self.assertEqual((20000, 20000), (error.width, error.height))
        self.assertEqual(400_000_000, error.pixels)
        self.assertEqual(IMAGE_TOO_LARGE, error.error_key)
        self.assertIn("400000000 px is over the 40000000 px budget", str(error))
        self.assertNotIn("side limit", str(error), "20000 px is not over a 20000 px side")
        self.assertEqual([], seen, "the extractor must not be reached")

    def test_a_1000x1160_image_passes_and_returns_the_record(self):
        self.assertEqual((1000, 1160), check_pixel_budget(self.accepted))
        self.assertEqual(self.sample, extract(self.accepted))
        # The same size from a progressive JPEG: SOF2 goes through the marker walk and the
        # file still reaches the extractor, so the parser is not only pinned on PNG.
        self.assertEqual((1000, 1160), image_header_size(self.accepted_jpeg))
        self.assertEqual((1000, 1160), check_pixel_budget(self.accepted_jpeg))
        self.assertEqual(self.sample, extract(self.accepted_jpeg))

    def test_the_limits_are_inclusive(self):
        # Exactly on the area budget, both sides inside the side limit.
        self.assertEqual((20000, 2000), check_pixel_budget(self.boundary))
        self.assertEqual(MAX_IMAGE_PIXELS, 20000 * 2000)

        # Only 200,010 px, well inside the area budget, refused on the side rule alone.
        with self.assertRaises(ImagePixelBudgetExceeded) as caught:
            check_pixel_budget(self.long_side)
        self.assertEqual(200_010, caught.exception.pixels)
        self.assertIn(
            f"width {MAX_IMAGE_SIDE + 1} is over the {MAX_IMAGE_SIDE} px side limit",
            str(caught.exception),
        )

    def test_the_guard_runs_before_any_pixel_read(self):
        reads = []
        real_load = Image.Image.load

        def spy(image_self):
            reads.append(image_self)
            return real_load(image_self)

        def sentinel(image_path):
            raise AssertionError("the extractor must not be reached")

        with mock.patch.object(Image.Image, "load", spy):
            with self.assertRaises(ImagePixelBudgetExceeded):
                extract(self.hostile, extractor=sentinel)
            # The accepted path is checked too, so the claim is not only about refusals.
            extract(self.accepted)

        self.assertEqual([], reads, "no image was decoded")

    def test_a_body_without_a_parseable_header_is_refused_not_passed_on(self):
        # T413: Pillow 10.2 cannot identify the header-only JPEG that Pillow 13 can, so the
        # old guard, which asked Pillow, returned None and let those bytes reach the
        # extractor. Both containers are read from their own bytes now, so the same
        # refusal holds on either version, and a body with no header at all is a refusal
        # rather than a pass.
        jpeg = ROOT / "fixtures" / "hostile" / "jpeg_30000x30000_header.jpg"
        self.assertEqual((30000, 30000), image_header_size(jpeg))
        with self.assertRaises(ImagePixelBudgetExceeded) as jpeg_refusal:
            check_pixel_budget(jpeg)
        self.assertEqual((30000, 30000), (jpeg_refusal.exception.width,
                                          jpeg_refusal.exception.height))
        self.assertEqual(900_000_000, jpeg_refusal.exception.pixels)

        self.assertIsNone(image_header_size(self.garbage))
        with self.assertRaises(ImageHeaderUnreadable) as refused:
            check_pixel_budget(self.garbage)
        self.assertEqual(IMAGE_HEADER_UNREADABLE, refused.exception.error_key)
        self.assertIn("image header cannot be parsed", str(refused.exception))

        seen = []

        def sentinel(image_path):
            seen.append(image_path)
            return dict(self.sample)

        with self.assertRaises(ImageHeaderUnreadable):
            extract(self.garbage, extractor=sentinel)
        self.assertEqual([], seen, "an unparseable body must not reach the extractor")


class RoutePixelBudgetTest(unittest.TestCase):
    """The 413 a client actually receives, over a real socket."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="naijaocr-t379-route-"))
        self.hostile = self.tmpdir / "header-20000x20000.png"
        self.hostile.write_bytes(header_only_png(20000, 20000))
        self.server = None

    def tearDown(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
        self.hostile.unlink()
        self.tmpdir.rmdir()

    def start(self, extractor=stub_extract):
        from wsgiref.simple_server import make_server

        self.server = make_server("127.0.0.1", 0, make_app(extractor=extractor))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.server.server_port}/extract"

    def test_the_route_answers_413_image_too_large_over_a_socket(self):
        def sentinel(image_path):
            raise AssertionError("the extractor must not be reached")

        url = self.start(extractor=sentinel)
        body = multipart_body("image", "header.png", self.hostile.read_bytes())
        request = urllib.request.Request(
            url, data=body, method="POST",
            headers={
                "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
                "Authorization": f"Bearer {TOKEN}",
            },
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=10)

        response = caught.exception
        try:
            payload = json.loads(response.read().decode("utf-8"))
        finally:
            response.close()
        self.assertEqual(413, response.code)
        self.assertEqual(IMAGE_TOO_LARGE, payload["error"])
        self.assertEqual(20000, payload["width"])
        self.assertEqual(20000, payload["height"])
        self.assertEqual(400_000_000, payload["pixels"])
        self.assertEqual(MAX_IMAGE_PIXELS, payload["max_pixels"])
        self.assertEqual(MAX_IMAGE_SIDE, payload["max_side"])
        self.assertNotIn("sheet_id", payload, "a refusal is not a record")


if __name__ == "__main__":
    unittest.main()
