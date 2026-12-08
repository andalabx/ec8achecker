"""Tests for the one HTTP route over `reader.extract`.

Seven claims, one test each. First, a multipart upload of the fixture image comes back 200
with a body that is the record and that an independent validator accepts against
`schema/record.schema.json`. Second, when the extractor below the route produces a record
that breaks the contract, the route answers 422 and returns no record. Third, a record
missing a required property is a 4xx whose body names the missing field, since the
schema's own error for that case carries no path. Fourth, the success path is unchanged by
that mapping: a valid fixture record still answers 200 with the record itself. Fifth and
sixth, a declared `Content-Length` below 1 — `-5` and `0` — is refused with 413 and the
existing `too_large` error key before the body is read. Seventh, an upload whose declared
length is true still answers 200, so the gate admits what it should.

A second group covers the body boundary itself, one test per framing path (T385). Eighth,
a body cut short of the bytes the client sent — the T378 audit's case, a `Content-Length`
smaller than the body — is 400 `truncated_body` at every cut, not 200 on a partial part.
Ninth, a body that ends before the declared length is 400 `short_body` with the counts.
Tenth, a server that signals a terminated stream (`wsgi.input_terminated`) is read to the
cap on the bytes that arrive, so a body of `MAX_UPLOAD_BYTES + 5` is 413 `too_large` after
`MAX_UPLOAD_BYTES + 1` bytes and the rest is left unread. Eleventh, that same terminated
path still answers 200 for a complete body with no `Content-Length` at all, and twelfth it
answers 400 `truncated_body` for a body truncated on that path too, so the reconciliation
does not depend on the header.

The first seven go over a real socket with `urllib.request`, which computes
`Content-Length` from the bytes it sends; the framing tests that need a header the client
cannot derive go through `http.client`. The terminated-stream tests call the WSGI callable
directly, because a terminated stream is an environ the bundled `wsgiref` server never
builds: with no `Content-Length`, wsgiref answers 411, and the cap-on-bytes rule only has
something to bound when a real server hands the app an unframed stream.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import copy
import hashlib
import http.client
import json
import socket
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from jsonschema import Draft202012Validator
from wsgiref.simple_server import make_server

# `reader` and `web` are packages at the repository root, which is not on sys.path when a
# test runner puts only tests/ there. Add the root explicitly so both runners can import.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reader import stub_extract  # noqa: E402
from web.service import MAX_UPLOAD_BYTES, make_app  # noqa: E402

SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
IMAGE_PATH = ROOT / "fixtures" / "sample_sheet_stub.png"
BOUNDARY = "----T341boundary"


def load(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def multipart_body(field, filename, payload):
    head = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode("utf-8")
    return head + payload + f"\r\n--{BOUNDARY}--\r\n".encode("utf-8")


def serve_once(app, send):
    """Run `send(port)` against a live server for one request, then shut it down."""
    server = make_server("127.0.0.1", 0, app)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        return send(server.server_port)
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)


def post_with_declared_length(app, declared, body=b"", path="/extract", half_close=False):
    """POST to a fresh server with a `Content-Length` the client states.

    `urllib.request` always computes the header from the bytes it sends, so the negative,
    zero and lying cases have to go through `http.client` to be expressible. With
    `half_close`, the write side is shut after the body, so a server waiting for more
    bytes than were sent sees EOF instead of blocking.
    """

    def send(port):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.putrequest("POST", path)
            connection.putheader("Content-Type", f"multipart/form-data; boundary={BOUNDARY}")
            connection.putheader("Content-Length", str(declared))
            connection.endheaders()
            if body:
                connection.send(body)
            if half_close:
                connection.sock.shutdown(socket.SHUT_WR)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    return serve_once(app, send)


class ExtractRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = Draft202012Validator(load(SCHEMA_PATH))
        cls.sample = load(SAMPLE_PATH)
        cls.image = IMAGE_PATH.read_bytes()

    def post(self, extractor, body, content_type, path="/extract"):
        """Serve `app` on an ephemeral port for one request and return (status, payload)."""

        def send(port):
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}{path}",
                data=body,
                headers={"Content-Type": content_type},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        return self.serve(extractor, send)

    def serve(self, extractor, send):
        """Run `send(port)` against a live server for one request, then shut it down."""
        return serve_once(make_app(extractor=extractor), send)

    def post_declared_length(self, declared, body=b"", path="/extract", half_close=False):
        """POST with a `Content-Length` the client states, not one derived from `body`."""
        return post_with_declared_length(
            make_app(extractor=stub_extract), declared, body, path, half_close
        )

    def test_uploaded_image_returns_200_and_a_body_that_validates(self):
        status, body = self.post(
            stub_extract,
            multipart_body("image", "sheet.png", self.image),
            f"multipart/form-data; boundary={BOUNDARY}",
        )

        self.assertEqual(200, status)
        # Validate independently, so deleting the entry point's own check cannot leave
        # this test green.
        errors = sorted(self.validator.iter_errors(body), key=lambda e: list(e.path))
        self.assertEqual([], [f"{list(e.path)}: {e.message}" for e in errors])
        self.assertIsInstance(body, dict)
        # The stub extractor behind the route returns the fixture unchanged, so the body
        # is the fixture. Byte equality also shows the response is not a wrapper.
        self.assertEqual(self.sample, body)

    def test_record_that_breaks_the_contract_returns_422(self):
        seen = {}

        def broken_extractor(image_path):
            seen["sha256"] = hashlib.sha256(Path(image_path).read_bytes()).hexdigest()
            record = copy.deepcopy(self.sample)
            record["status"] = "PROBABLY_FINE"
            return record

        status, body = self.post(
            broken_extractor,
            multipart_body("image", "sheet.png", self.image),
            f"multipart/form-data; boundary={BOUNDARY}",
        )

        self.assertEqual(422, status)
        self.assertEqual("record_failed_contract", body["error"])
        self.assertEqual(["status"], body["path"])
        self.assertIn("PROBABLY_FINE", body["message"])
        # The record that failed is not in the response, in any key.
        self.assertNotIn("fields", body)
        self.assertNotEqual([], list(self.validator.iter_errors(body)))
        # And the route did hand the upload to the extractor: the bytes it read hash to
        # the bytes posted, so the 200 test above is not green on an unread upload.
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), seen.get("sha256"))

    def test_record_missing_a_required_field_returns_4xx_naming_the_field(self):
        def missing_field_extractor(image_path):
            record = copy.deepcopy(self.sample)
            del record["sheet_id"]
            return record

        status, body = self.post(
            missing_field_extractor,
            multipart_body("image", "sheet.png", self.image),
            f"multipart/form-data; boundary={BOUNDARY}",
        )

        self.assertGreaterEqual(status, 400)
        self.assertLess(status, 500)
        self.assertEqual("record_failed_contract", body["error"])
        # A missing key has no location inside the record, so the name has to come from
        # the schema's `required` list rather than from `path`.
        self.assertEqual("sheet_id", body["field"])
        self.assertEqual([], body["path"])
        self.assertIn("sheet_id", body["message"])
        # The failing record itself is not in the response: four keys, none a record key.
        self.assertEqual({"error", "field", "path", "message"}, set(body))
        # The record the extractor returned really is refused by the contract, so this
        # 4xx is the schema speaking and not some other branch of the route.
        broken = copy.deepcopy(self.sample)
        del broken["sheet_id"]
        self.assertNotEqual([], list(self.validator.iter_errors(broken)))

    def test_valid_fixture_record_still_returns_200(self):
        status, body = self.post(
            stub_extract,
            multipart_body("image", "sheet.png", self.image),
            f"multipart/form-data; boundary={BOUNDARY}",
        )

        self.assertEqual(200, status)
        self.assertEqual(self.sample, body)
        # The contract-failure mapping must not leak into a successful response.
        self.assertNotIn("field", body)

    def test_negative_content_length_returns_413_with_too_large(self):
        status, body = self.post_declared_length(-5)

        self.assertEqual(413, status)
        # Same key the oversized case uses: a length below 1 is not a separate error.
        self.assertEqual("too_large", body["error"])
        self.assertIn("-5", body["message"])
        # Nothing was read and no reader seam ran, so the body is the error object alone.
        self.assertEqual({"error", "message"}, set(body))

    def test_zero_content_length_returns_413(self):
        status, body = self.post_declared_length(0)

        self.assertEqual(413, status)
        self.assertEqual("too_large", body["error"])
        # Before the fix a zero length was read, reached the MIME parser as an empty
        # body, and came back as this: a body with no `image` part. It must not.
        self.assertNotEqual("no_image_part", body["error"])
        self.assertIn("0", body["message"])

    def test_valid_upload_with_a_true_declared_length_returns_200(self):
        upload = multipart_body("image", "sheet.png", self.image)
        status, body = self.post_declared_length(len(upload), body=upload)

        self.assertEqual(200, status)
        self.assertEqual(self.sample, body)


class CountingStream:
    """A minimal `wsgi.input`: `read(n)` hands out at most n bytes and counts them.

    `offset` is how much of the body the app consumed, which is the number the cap has to
    hold against. `left` is the number of bytes the app never asked for.
    """

    def __init__(self, data):
        self._data = data
        self.offset = 0

    @property
    def left(self):
        return len(self._data) - self.offset

    def read(self, size=-1):
        stop = len(self._data) if size is None or size < 0 else min(len(self._data), self.offset + size)
        chunk = self._data[self.offset:stop]
        self.offset += len(chunk)
        return chunk


class BodyBoundaryTest(unittest.TestCase):
    """The body the route answers for is the body that was framed, on every framing path."""

    @classmethod
    def setUpClass(cls):
        cls.sample = load(SAMPLE_PATH)
        cls.image = IMAGE_PATH.read_bytes()
        cls.upload = multipart_body("image", "sheet.png", cls.image)
        # The number of bytes in front of the image bytes, so a cut can be placed inside
        # the part and not only inside its header.
        cls.head = cls.upload.index(cls.image)

    def post(self, *args, **kwargs):
        return post_with_declared_length(make_app(extractor=stub_extract), *args, **kwargs)

    def call_app(self, environ):
        """Invoke the WSGI callable in-process; return (status, payload, input stream)."""
        captured = {}

        def start_response(status, headers, exc_info=None):
            captured["status"] = status

        raw = b"".join(make_app(extractor=stub_extract)(environ, start_response))
        return int(captured["status"].split()[0]), json.loads(raw), environ["wsgi.input"]

    def environ(self, body, *, content_length=None, terminated=False):
        environ = {
            "PATH_INFO": "/extract",
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": f"multipart/form-data; boundary={BOUNDARY}",
            "wsgi.input": CountingStream(body),
            "wsgi.errors": sys.stderr,
            "wsgi.version": (1, 0),
            "wsgi.multithread": False,
            "wsgi.multiprocess": False,
            "wsgi.run_once": False,
            "wsgi.url_scheme": "http",
            "SERVER_NAME": "127.0.0.1",
            "SERVER_PORT": "0",
            "SERVER_PROTOCOL": "HTTP/1.1",
        }
        if content_length is not None:
            environ["CONTENT_LENGTH"] = str(content_length)
        if terminated:
            environ["wsgi.input_terminated"] = True
        return environ

    def test_body_truncated_by_a_small_content_length_is_400(self):
        # The T378 audit repro: the client sends the whole body and declares less, so the
        # route reads a prefix. Before T385 every cut below that still parsed as a part
        # came back 200 with a fragment of the image as the record's input.
        for declared in (100, self.head + 4, self.head + 12, self.head + 200, 4096):
            with self.subTest(declared=declared):
                self.assertLess(declared, len(self.upload))
                status, body = self.post(declared, body=self.upload)

                self.assertEqual(400, status)
                self.assertEqual("truncated_body", body["error"])
                self.assertEqual({"error", "message"}, set(body))
                # Nothing that looks like a record came back on a truncated body.
                self.assertNotEqual(self.sample, body)

    def test_body_shorter_than_the_declared_length_is_400_with_the_counts(self):
        declared = len(self.upload) + 500
        status, body = self.post(declared, body=self.upload, half_close=True)

        self.assertEqual(400, status)
        self.assertEqual("short_body", body["error"])
        self.assertIn(str(declared), body["message"])
        self.assertIn(str(len(self.upload)), body["message"])

    def test_terminated_stream_over_the_cap_is_413_on_bytes_read(self):
        # 20 MiB + 5 with no Content-Length at all: the only thing that can stop this read
        # is the cap applied to the bytes as they arrive.
        body = b"\x00" * (MAX_UPLOAD_BYTES + 5)
        status, payload, stream = self.call_app(
            self.environ(body, terminated=True, content_length=None)
        )

        self.assertEqual(413, status)
        self.assertEqual("too_large", payload["error"])
        # Exactly one byte past the cap was read, and the rest was left in the stream: the
        # cap is the stop condition, not the declaration.
        self.assertEqual(MAX_UPLOAD_BYTES + 1, stream.offset)
        self.assertEqual(4, stream.left)

    def test_terminated_stream_within_the_cap_is_200(self):
        status, payload, stream = self.call_app(
            self.environ(self.upload, terminated=True, content_length=None)
        )

        self.assertEqual(200, status)
        self.assertEqual(self.sample, payload)
        self.assertEqual(0, stream.left)

    def test_terminated_stream_truncated_is_400(self):
        status, payload, _ = self.call_app(
            self.environ(self.upload[: self.head + 12], terminated=True, content_length=None)
        )

        self.assertEqual(400, status)
        self.assertEqual("truncated_body", payload["error"])


if __name__ == "__main__":
    unittest.main()
