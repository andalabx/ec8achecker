"""One test: every hostile fixture in `fixtures/hostile/` against `POST /extract`.

T377 built three header-only hostile images and T379 added the pixel-budget guard, but
until now nothing in `make check` failed if that guard stopped running. This test posts
each fixture through the real route, over a real socket, and pins the pair of behaviours
the tree promises today:

- `png_20000x20000_header.png` declares 400,000,000 px against a 40,000,000 px budget,
  and `jpeg_30000x30000_header.jpg` declares 900,000,000 px with 30,000 px sides against a
  20,000 px side limit. Both are refused by `reader.check_pixel_budget()` before the
  extractor is called, so the route answers 413 with the documented key `image_too_large`
  and the dimensions the header declared.
- `png_ihdr_1x1_bomb_idat.png` declares `1x1` while its IDAT inflates to 400,020,000
  bytes. It is inside the budget, so it is admitted with 200 and the record. That is
  T377's finding — a budget read from the header cannot bound a payload the header
  understates — and it is pinned here rather than left implicit: if someone adds an
  inflate-time bound, this subtest fails and the pin moves with the behaviour.

The bytes are checked against the SHA-256 T377 recorded, so a fixture cannot be swapped
for a friendlier one without the test saying so. Comment the `check_pixel_budget(path)`
call in `reader.extract` and the first two subtests fail, which is the regression this
test exists to catch.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import hashlib
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from wsgiref.simple_server import make_server

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reader import IMAGE_TOO_LARGE, MAX_IMAGE_PIXELS, MAX_IMAGE_SIDE  # noqa: E402
from web.service import make_app  # noqa: E402

HOSTILE_DIR = ROOT / "fixtures" / "hostile"
BOUNDARY = "----T404boundary"

# The route requires a bearer token. What this file tests is the pixel budget, so the token
# is set once here and carried on every request; the gate is tested in test_web_http.
TOKEN = "t588-test-token"
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)

# fixture -> (sha256, expected status, width the header declares, height it declares)
FIXTURES = {
    "png_20000x20000_header.png": (
        "0bf7a11df88d5bf8d03524d320e29d8755d237c1183a93c019b9642145953caf",
        413,
        20000,
        20000,
    ),
    "jpeg_30000x30000_header.jpg": (
        "e74172ea55a82507ef6d7f0be505a49df8c48307a0ce63b8e7b9b3f1eb013e20",
        413,
        30000,
        30000,
    ),
    "png_ihdr_1x1_bomb_idat.png": (
        "928a8677bd44be0a52424a01eb9a274e0486b7960f8bb8ec283c483fd078411d",
        200,
        1,
        1,
    ),
}


def multipart_body(field, filename, payload):
    head = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode("latin-1")
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode("latin-1")


class HostileFixtureRouteTest(unittest.TestCase):
    """The three T377 fixtures, one subtest each, over a socket."""

    @classmethod
    def setUpClass(cls):
        cls.server = make_server("127.0.0.1", 0, make_app())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/extract"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=10)

    def post(self, path):
        body = multipart_body("image", path.name, path.read_bytes())
        request = urllib.request.Request(
            self.url,
            data=body,
            method="POST",
            headers={
                "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
                "Authorization": f"Bearer {TOKEN}",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as refused:
            try:
                return refused.code, json.loads(refused.read().decode("utf-8"))
            finally:
                refused.close()

    def test_every_hostile_fixture_is_answered_from_fixtures_hostile(self):
        self.assertEqual(
            sorted(FIXTURES), sorted(p.name for p in HOSTILE_DIR.glob("*") if p.suffix != ".md"
                                     and p.name not in ("SHA256SUMS.txt", "fixtures_meta.json")),
            "the fixtures listed here are the fixtures on disk",
        )

        for name, (sha256, status, width, height) in FIXTURES.items():
            with self.subTest(fixture=name):
                path = HOSTILE_DIR / name
                self.assertEqual(
                    sha256,
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    "fixture bytes are the ones T377 recorded",
                )

                code, payload = self.post(path)

                if status == 413:
                    # The guard refused the declared header before any decode.
                    self.assertTrue(
                        400 <= code < 500,
                        f"{name} must be refused with a 4xx, got {code}: {payload}",
                    )
                    self.assertEqual(status, code, f"{name}: unexpected status")
                    self.assertEqual(
                        IMAGE_TOO_LARGE,
                        payload.get("error"),
                        f"{name}: the documented key for an over-budget header is "
                        f"{IMAGE_TOO_LARGE}",
                    )
                    self.assertEqual(width, payload.get("width"), f"{name}: declared width")
                    self.assertEqual(height, payload.get("height"), f"{name}: declared height")
                    self.assertEqual(MAX_IMAGE_PIXELS, payload.get("max_pixels"))
                    self.assertEqual(MAX_IMAGE_SIDE, payload.get("max_side"))
                else:
                    # T377 finding, pinned: the header says 1x1, so the budget admits it.
                    self.assertEqual(
                        status,
                        code,
                        f"{name}: a header the budget under-reads is admitted today; if this "
                        f"now refuses, move this pin with the guard that refuses it",
                    )
                    self.assertNotIn("error", payload, f"{name}: an admission is a record")


if __name__ == "__main__":
    unittest.main()
