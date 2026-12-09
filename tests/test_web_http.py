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

A third group covers the body once it is admitted, one test each (T389, T393). Thirteenth,
one admitted 20 MiB upload peaks under 60 MiB of traced heap — the ticket's line, with the
measured margin under it — while the bytes the reader is given still hash to the bytes
posted and the whole body is read from the input exactly once. Fourteenth, the bounded
reader holds one read chunk of look-back and stops at the first byte past
`MAX_UPLOAD_BYTES`. Fifteenth, a payload containing a line that starts like the delimiter
reaches the reader byte for byte. Sixteenth, a part before the image is skipped and the
image part after it is the one the reader gets. Seventeenth, a base64-encoded part still
decodes to the same bytes, as it did through `get_payload(decode=True)`. Eighteenth, the
temp file is removed when the body is refused.

A fourth group is the part header block's own ceiling (T456). Nineteenth, a 70,087 B header
block — the size T449's runbook measured as admitted, because the old check compared the read
buffer to the cap before each 64 KiB fill and a block that arrives with its terminator inside
the second fill never met the comparison — is refused with the 413 `too_large` the route
documents for a request that is too large, not carried into a 200.

A fifth group is the readiness probe (T464). Twentieth, `GET /health` answers 200 with the
commit this tree serves and both request limits as `web/service.py` defines them, so a deploy
can tell one release from the next without reading a log. Twenty-first, `POST /health` is the
health route's own 405 with `Allow: GET` and never reaches the extractor, and a path that is
neither route is still the 404 it was before the probe existed.

A sixth group is what the probe answers when it cannot name a sha (T472). Twenty-second, a
declared `EC8A_COMMIT_SHA` makes it answer 200 with that sha, which is how an install without
git metadata says which release it is. Twenty-third, a resolver that raises makes it answer
503 with `status: "unready"` and `commit: "unknown"`, because a 200 from a process that cannot
say what it is running passes a readiness check for no release at all.

A seventh group is the gate in front of `/extract` (T588). Twenty-fourth, `POST /extract`
with no `Authorization` header answers 401 `unauthorized` with `WWW-Authenticate`, the
request stream is never read and no temp file is created. Twenty-fifth, the same upload
with `Authorization: Bearer <token>` answers 200 with the fixture record, so the gate
admits what it should. `GET /health` stays open: the probe tests below send no header.

Runnable with `python -m pytest` or `python -m unittest discover -s tests`.
"""

import base64
import copy
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import tracemalloc
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from jsonschema import Draft202012Validator
from wsgiref.simple_server import make_server

# `reader` and `web` are packages at the repository root, which is not on sys.path when a
# test runner puts only tests/ there. Add the root explicitly so both runners can import.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reader import stub_extract  # noqa: E402
from web import service as web_service  # noqa: E402
from web.service import MAX_UPLOAD_BYTES, make_app  # noqa: E402

SCHEMA_PATH = ROOT / "schema" / "record.schema.json"
SAMPLE_PATH = ROOT / "fixtures" / "sample_record.json"
IMAGE_PATH = ROOT / "fixtures" / "sample_sheet_stub.png"
BOUNDARY = "----T341boundary"

# The token the route is built with. A test value, not a secret: it is set in the
# environment `make_app` reads so every app these tests build has the same gate in front of
# it, and the two auth tests below build their own app to pin that the gate is real.
TOKEN = "t588-test-token"
os.environ.setdefault("EC8A_EXTRACT_TOKEN", TOKEN)


def load(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


# The record `stub_extract` returns unchanged, so a test can compare the response to it.
FIXTURE_RECORD = load(SAMPLE_PATH)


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
            connection.putheader("Authorization", f"Bearer {TOKEN}")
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
                headers={
                    "Content-Type": content_type,
                    "Authorization": f"Bearer {TOKEN}",
                },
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
            "HTTP_AUTHORIZATION": f"Bearer {TOKEN}",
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


def multipart_with_parts(parts, boundary=BOUNDARY):
    """One multipart body from `(header_bytes, payload_bytes)` pairs, in order."""
    body = b""
    for headers, payload in parts:
        body += f"--{boundary}\r\n".encode("utf-8") + headers + b"\r\n\r\n" + payload + b"\r\n"
    return body + f"--{boundary}--\r\n".encode("utf-8")


def recording_extractor(seen):
    """An extractor that hashes the file it is given in chunks and returns the fixture."""

    def extractor(image_path):
        digest = hashlib.sha256()
        size = 0
        with open(image_path, "rb") as handle:
            while True:
                chunk = handle.read(64 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
        seen["sha256"] = digest.hexdigest()
        seen["size"] = size
        return copy.deepcopy(FIXTURE_RECORD)

    return extractor


class StreamedBodyTest(unittest.TestCase):
    """One pass over the request stream: the body is never copied and never spooled."""

    @classmethod
    def setUpClass(cls):
        cls.image = IMAGE_PATH.read_bytes()

    def environ(self, body, *, content_length, terminated=False):
        environ = {
            "PATH_INFO": "/extract",
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": f"multipart/form-data; boundary={BOUNDARY}",
            "HTTP_AUTHORIZATION": f"Bearer {TOKEN}",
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

    def call_app(self, environ, extractor=stub_extract):
        """Invoke the WSGI callable in-process; return (status, parsed body, stream)."""
        captured = {}

        def start_response(status, headers, exc_info=None):
            captured["status"] = status

        raw = b"".join(make_app(extractor=extractor)(environ, start_response))
        return int(captured["status"].split()[0]), json.loads(raw), environ["wsgi.input"]

    def temp_leftovers(self):
        """The temp file names this route creates and has not removed."""
        return {path.name for path in Path(tempfile.gettempdir()).glob("naijaocr-*")}

    def test_one_admitted_20_mib_body_peaks_under_60_mib(self):
        # The ticket's acceptance criterion, and the measured margin under it. The case is
        # one 20 MiB upload at the cap, framed and cut out in a single pass over the
        # request stream: no body copy, no spool file, one temp file for the image bytes.
        # T378/T385 saw the same request peak at 243.5 MiB of traced heap, because the
        # body, the MIME concatenation and the decoded part payload all existed at once.
        overhead = len(multipart_body("image", "sheet.png", b""))
        # The fixture image's own header comes first: the reader parses a PNG IHDR or JPEG
        # SOFn from the bytes before an extractor runs, so a body of zeros would now be
        # refused 415 and this test would stop measuring an admitted upload (T413).
        image_bytes = self.image + b"\x00" * (MAX_UPLOAD_BYTES - overhead - len(self.image))
        body = multipart_body("image", "sheet.png", image_bytes)
        self.assertEqual(MAX_UPLOAD_BYTES, len(body))

        seen = {}
        before = self.temp_leftovers()
        tracemalloc.start()
        try:
            with mock.patch.object(tempfile, "mkstemp", wraps=tempfile.mkstemp) as created:
                status, record, stream = self.call_app(
                    self.environ(body, content_length=len(body)),
                    extractor=recording_extractor(seen),
                )
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

        self.assertEqual(200, status)
        self.assertEqual(FIXTURE_RECORD, record)
        self.assertEqual(len(image_bytes), seen["size"])
        self.assertEqual(hashlib.sha256(image_bytes).hexdigest(), seen["sha256"])
        # The whole body was read once, from the input, and not one byte of it twice.
        self.assertEqual(len(body), stream.offset)
        self.assertEqual(0, stream.left)
        # One temp file for the image bytes and no spool of the body: a second `mkstemp`
        # here means the body was copied to disk again, which is the cost this removes.
        self.assertEqual(1, created.call_count)
        self.assertLess(peak, 60 * 2**20)
        # The measured peak is a fraction of that bound; keep a regression from sliding up
        # to the ticket's line without anyone noticing.
        self.assertLess(peak, 16 * 2**20)
        # Nothing is left behind.
        self.assertEqual(before, self.temp_leftovers())

    def test_the_bounded_reader_holds_one_chunk_and_stops_at_the_cap(self):
        # The cap is a ceiling on what the route keeps, not only on what it accepts: the
        # reader is handed 20 MiB + 5 with no declared length and consumed the way the scan
        # consumes it, so the look-back never exceeds one read chunk.
        data = b"\x00" * (MAX_UPLOAD_BYTES + 5)
        stream = CountingStream(data)
        reader = web_service._BoundedReader(stream, None)
        widest = 0
        with self.assertRaises(web_service._Refused) as caught:
            while True:
                widest = max(widest, len(reader.buffer))
                if not reader.fill():
                    break
                del reader.buffer[:]

        self.assertEqual("too_large", caught.exception.code)
        # The byte past the cap was counted, refused, and never asked for the rest.
        self.assertEqual(MAX_UPLOAD_BYTES + 1, reader.received)
        self.assertLessEqual(widest, web_service.READ_CHUNK_BYTES)
        self.assertEqual(4, stream.left)

    def test_the_image_part_reaches_the_reader_byte_exact(self):
        # A payload with a line that opens like the delimiter but is not it, plus every
        # byte value: the scan must cut at the delimiter and nowhere else.
        tricky = (
            # A header the reader can parse, so the payload is admitted and the scan is
            # what is being measured; everything after it is the delimiter lookalike.
            self.image
            + b"\r\n--" + BOUNDARY[:-1].encode("utf-8") + b"\r\n"
            + bytes(range(256)) * 8
            + b"\r\n--\r\n\r\n--\r\n"
            + b"\x00" * 5000
        )
        body = multipart_body("image", "sheet.png", tricky)
        seen = {}
        status, record, _ = self.call_app(
            self.environ(body, content_length=len(body)),
            extractor=recording_extractor(seen),
        )

        self.assertEqual(200, status)
        self.assertEqual(len(tricky), seen["size"])
        self.assertEqual(hashlib.sha256(tricky).hexdigest(), seen["sha256"])
        self.assertEqual(FIXTURE_RECORD, record)

    def test_a_part_before_the_image_is_skipped(self):
        body = multipart_with_parts(
            [
                (
                    b'Content-Disposition: form-data; name="note"\r\n'
                    b"Content-Type: text/plain",
                    b"two words",
                ),
                (
                    b'Content-Disposition: form-data; name="image"; filename="sheet.png"\r\n'
                    b"Content-Type: image/png",
                    self.image,
                ),
            ]
        )
        seen = {}
        status, _, _ = self.call_app(
            self.environ(body, content_length=len(body)),
            extractor=recording_extractor(seen),
        )

        self.assertEqual(200, status)
        self.assertEqual(len(self.image), seen["size"])
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), seen["sha256"])

    def test_a_base64_part_decodes_to_the_same_bytes(self):
        encoded = base64.encodebytes(self.image)
        body = multipart_with_parts(
            [
                (
                    b'Content-Disposition: form-data; name="image"; filename="sheet.png"\r\n'
                    b"Content-Type: image/png\r\n"
                    b"Content-Transfer-Encoding: base64",
                    encoded,
                )
            ]
        )
        seen = {}
        status, _, _ = self.call_app(
            self.environ(body, content_length=len(body)),
            extractor=recording_extractor(seen),
        )

        self.assertEqual(200, status)
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), seen["sha256"])

    def test_the_temp_files_are_removed_on_the_refused_path(self):
        before = self.temp_leftovers()
        status, payload, stream = self.call_app(
            self.environ(
                b"\x00" * (MAX_UPLOAD_BYTES + 5), content_length=None, terminated=True
            )
        )

        self.assertEqual(413, status)
        self.assertEqual("too_large", payload["error"])
        self.assertEqual(MAX_UPLOAD_BYTES + 1, stream.offset)
        # The temp file written before the refusal is gone with the request.
        self.assertEqual(before, self.temp_leftovers())


class PartHeaderBoundTest(unittest.TestCase):
    """The part header block is bounded by the bytes of the block, not by the read buffer.

    The ceiling is a property of the message: a part header is a few hundred bytes, and a
    block past `MAX_PART_HEADER_BYTES` is a request that is too large, so it takes the
    request-level 413 `too_large` the README documents.
    """

    # T449's HOST_RUNBOOK measured this block as admitted (200) against the old check. The
    # old check was `len(reader.buffer) > MAX_PART_HEADER_BYTES` on a buffer holding at
    # most one 64 KiB chunk: 65,536 is not greater than 65,536, so the second fill lands,
    # the terminator is found inside it, and the header is returned without any comparison.
    ADMITTED_HEADER_BYTES = 70_087

    def header_block(self, size):
        """A header block of exactly `size` bytes for the `image` part, one long line."""
        first = (
            b'Content-Disposition: form-data; name="image"; filename="sheet.png"\r\n'
            b"Content-Type: image/png\r\n"
            b"X-Pad: "
        )
        self.assertLess(len(first), size)
        return first + b"a" * (size - len(first))

    def test_a_70087_byte_part_header_block_is_413_too_large(self):
        header = self.header_block(self.ADMITTED_HEADER_BYTES)
        self.assertEqual(70_087, len(header))
        boundary = BOUNDARY.encode("utf-8")
        body = (
            b"--" + boundary + b"\r\n" + header + b"\r\n\r\n"
            + IMAGE_PATH.read_bytes() + b"\r\n--" + boundary + b"--\r\n"
        )

        status, payload = post_with_declared_length(
            make_app(extractor=stub_extract), len(body), body
        )

        # 413 `too_large` is the documented answer for a request too large to frame, and
        # the same key the 20 MiB body cap uses. Before the fix this came back 200 with the
        # fixture record, which says the upload was read off a header block no client of
        # this route has any reason to send.
        self.assertEqual(413, status)
        self.assertEqual("too_large", payload["error"])
        self.assertEqual({"error", "message"}, set(payload))
        self.assertIn(str(web_service.MAX_PART_HEADER_BYTES), payload["message"])
        self.assertNotIn("fields", payload)


class ExtractAuthTest(unittest.TestCase):
    """The gate in front of the route: one bearer token, checked before the body is read.

    T579's F1 finding is that `/extract` was unauthenticated, which is harmless only while
    the extractor is a stub. These two tests pin the two answers that matter: no header is
    401 with nothing read and no temp file, the right header is exactly the 200 the route
    gave before the gate existed.
    """

    def app(self):
        """An app built under a token this test states, not the one the process has."""
        with mock.patch.dict(os.environ, {"EC8A_EXTRACT_TOKEN": TOKEN}):
            return make_app(extractor=stub_extract)

    def test_extract_without_bearer_header_answers_401_and_reads_no_body(self):
        # The stream fails the test if it is read at all: "no body byte is read" is the
        # claim, so a read is an assertion failure and not a value the route can use.
        class GuardedStream:
            def read(self, size=-1):
                raise AssertionError("the route read the body before it checked the token")

        environ = {
            "PATH_INFO": "/extract",
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": f"multipart/form-data; boundary={BOUNDARY}",
            "CONTENT_LENGTH": "1024",
            "wsgi.input": GuardedStream(),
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
        seen = {}

        def start_response(status, headers, exc_info=None):
            seen["status"] = status
            seen["headers"] = headers

        with mock.patch.object(tempfile, "mkstemp", wraps=tempfile.mkstemp) as created:
            raw = b"".join(self.app()(environ, start_response))

        self.assertEqual("401 Unauthorized", seen["status"])
        self.assertEqual({"error", "message"}, set(json.loads(raw)))
        self.assertEqual("unauthorized", json.loads(raw)["error"])
        self.assertIn(("WWW-Authenticate", 'Bearer realm="/extract"'), seen["headers"])
        # No temp file was created for a request that never passed the gate.
        self.assertEqual(0, created.call_count)

    def test_extract_with_bearer_header_answers_200(self):
        def send(port):
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/extract",
                data=multipart_body("image", "sheet.png", IMAGE_PATH.read_bytes()),
                headers={
                    "Content-Type": f"multipart/form-data; boundary={BOUNDARY}",
                    "Authorization": f"Bearer {TOKEN}",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())

        status, body = serve_once(self.app(), send)

        self.assertEqual(200, status)
        # The record itself, unchanged by the gate: same fixture the route returned before.
        self.assertEqual(load(SAMPLE_PATH), body)


class HealthRouteTest(unittest.TestCase):
    """The readiness probe: one GET, three keys, a 503 when the commit is unknown.

    A deploy had no way to ask a running worker which release it is: the app served one path
    and named no commit. `GET /health` answers that question and reports the two request
    limits `web/service.py` enforces, so a probe reads what the process believes its limits
    are rather than what the host's flags say they should be. The answer is read over a real
    socket, because the claim is about what an HTTP client sees.
    """

    KEYS = ("commit", "max_upload_bytes", "max_part_header_bytes")

    def call(self, path, *, method="GET", body=None, content_type=None,
             extractor=stub_extract):
        """One request over a real socket; returns (status, JSON body, headers)."""

        def send(port):
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}{path}", data=body, method=method
            )
            if content_type:
                request.add_header("Content-Type", content_type)
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read()), dict(response.headers)
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read()), dict(error.headers)

        return serve_once(make_app(extractor=extractor), send)

    def git_head(self):
        """The sha `git rev-parse HEAD` reports for this checkout, or None without git."""
        try:
            run = subprocess.run(
                ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        sha = run.stdout.strip()
        return sha if run.returncode == 0 and sha else None

    def test_health_reports_the_commit_and_both_limits(self):
        status, body, headers = self.call("/health")

        self.assertEqual(200, status)
        self.assertEqual("application/json", headers.get("Content-Type"))
        for key in self.KEYS:
            self.assertIn(key, body)
        # The limits are the module's own constants, which are the numbers its refusals
        # quote, so a probe cannot report a cap the route does not enforce.
        self.assertEqual(MAX_UPLOAD_BYTES, body["max_upload_bytes"])
        self.assertEqual(web_service.MAX_PART_HEADER_BYTES, body["max_part_header_bytes"])
        # The sha is this checkout's HEAD, not a placeholder the probe always prints.
        head = self.git_head()
        if head is None:
            self.assertTrue(body["commit"], "commit is empty")
        else:
            self.assertEqual(head, body["commit"])

    def test_health_is_ready_with_the_declared_commit(self):
        """A process told its sha answers 200 with that sha, not with a local guess."""
        sha = "8d4f0c1e2b3a59687c6d5e4f30219a8b7c6d5e4f"

        # An install without git metadata has no other source for the commit, so this is
        # how a probe on that host names its release. The resolver runs under the same
        # environment the import reads.
        with mock.patch.dict(os.environ, {"EC8A_COMMIT_SHA": sha}):
            self.assertEqual(sha, web_service.serving_commit())

            with mock.patch.object(web_service, "SERVING_COMMIT", sha):
                status, body, headers = self.call("/health")

        self.assertEqual(200, status)
        self.assertEqual("application/json", headers.get("Content-Type"))
        self.assertEqual(sha, body["commit"])
        self.assertEqual("ok", body["status"])
        for key in self.KEYS:
            self.assertIn(key, body)

    def test_health_is_unready_when_no_sha_resolves(self):
        """A resolver that cannot read a sha is 503 unready, not 200 over a placeholder."""
        # Nothing is declared, so the resolver has to read the checkout, and it is made to
        # raise the error an unreadable `.git` raises.
        environ = {
            key: value for key, value in os.environ.items() if key != "EC8A_COMMIT_SHA"
        }
        resolver = mock.Mock(side_effect=OSError("no .git above this module"))

        with mock.patch.dict(os.environ, environ, clear=True):
            with mock.patch.object(web_service, "_git_dir", resolver):
                unresolved = web_service.serving_commit()
                self.assertEqual("unknown", unresolved)
                # The route answers from the value the import would have stored.
                with mock.patch.object(web_service, "SERVING_COMMIT", unresolved):
                    status, body, headers = self.call("/health")

        self.assertEqual(503, status)
        self.assertEqual("application/json", headers.get("Content-Type"))
        self.assertEqual("unready", body["status"])
        self.assertEqual("unknown", body["commit"])
        # The limits are reported either way: the process enforces them whether or not it
        # can name its release, and a probe reads both from the same body.
        self.assertEqual(MAX_UPLOAD_BYTES, body["max_upload_bytes"])
        self.assertEqual(web_service.MAX_PART_HEADER_BYTES, body["max_part_header_bytes"])
        self.assertEqual(set(self.KEYS) | {"status"}, set(body))

    def test_post_health_is_not_the_extract_route(self):
        seen = []

        def noting_extractor(image_path):
            seen.append(image_path)
            return FIXTURE_RECORD

        status, body, headers = self.call(
            "/health",
            method="POST",
            body=multipart_body("image", "sheet.png", IMAGE_PATH.read_bytes()),
            content_type=f"multipart/form-data; boundary={BOUNDARY}",
            extractor=noting_extractor,
        )

        # A valid multipart body to /extract answers 200 with the record. Here it is the
        # health route's own 405, and the extractor was never reached.
        self.assertEqual(405, status)
        self.assertEqual("method_not_allowed", body["error"])
        self.assertEqual("GET", headers.get("Allow"))
        self.assertIn("/health", body["message"])
        self.assertNotIn("sheet_id", body)
        self.assertEqual([], seen)

        # Every other path keeps the 404 it had: adding the probe moved no other route.
        status, body, _ = self.call("/healthz")
        self.assertEqual(404, status)
        self.assertEqual("not_found", body["error"])


if __name__ == "__main__":
    unittest.main()
