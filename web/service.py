"""One HTTP route over the reader entry point.

POST /extract takes a `multipart/form-data` body with one file part, writes those exact
bytes to a temporary file, hands the path to `reader.extract`, and returns the record as
JSON. The body is the record itself, not a wrapper, so the shape a client receives is the
shape `schema/record.schema.json` describes.

A record that breaks the contract is refused by `extract` with
`jsonschema.exceptions.ValidationError` before it reaches the route; the route turns that
into 422, names the failing field and the path inside the record. A missing required
property has no path of its own, so the field name is read from the schema's `required`
list and `path` stops at the object that lacks it. Nothing is coerced, repaired or
returned partly checked. The image bytes are never read as pixels here and no model is
called.

The body is bounded by the bytes that arrive, not by the header that declares them, and it
is never held in this process. The route copies `wsgi.input` into a spool file in fixed
chunks while it counts them, stops at `MAX_UPLOAD_BYTES`, and refuses the first byte past
it with 413 `too_large`; the spool file is never larger than the cap. A declared length is
used as a boundary when it is there, and a server that signals `wsgi.input_terminated` is
read to the cap with no declared length at all. A read that ends before the declared length
is 400 `short_body`.

The spool is then walked once, forward, by a delimiter scanner, and the bytes of the
`image` part are written straight into the file `reader.extract` is given. The body is
required to end at the closing `--<boundary>--` delimiter, so a prefix of a body — what a
`Content-Length` smaller than the bytes sent leaves behind on every framing path — is 400
`truncated_body` instead of a 200 built from a fragment of the upload. Peak memory for an
admitted upload is one read chunk plus one delimiter, not a copy of the body: the temp file
holds the bytes, and the process holds the offsets.

An image whose header declares more than the reader's pixel budget is refused by
`reader.extract` with `ImagePixelBudgetExceeded` before any decode; the route turns that
into 413 with the `image_too_large` key and the dimensions the header declared. The upload
body limit's 413 uses a different key, `too_large`, so a client can tell them apart.

Standard library only in this module. The route is a plain WSGI callable, the multipart
framing is scanned here, and `wsgiref.simple_server` is the development server. The
runtime dependencies of the tree are `jsonschema`, for the record contract, and `Pillow`,
for the header-only pixel budget the reader applies before decoding.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import quopri
import tempfile
from collections.abc import Mapping
from email import policy
from email.message import Message
from email.parser import BytesParser

from jsonschema.exceptions import ValidationError

from reader import ImagePixelBudgetExceeded, MAX_IMAGE_PIXELS, MAX_IMAGE_SIDE
from reader import extract as reader_extract
from reader import stub_extract

ROUTE = "/extract"
FIELD = "image"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
READ_CHUNK_BYTES = 64 * 1024
# One part's header block. A real MIME part header is a few hundred bytes; this is the
# point past which the bytes on either side of the blank line are not a part this route
# can frame, so the body is refused rather than buffered indefinitely.
MAX_PART_HEADER_BYTES = 64 * 1024


def _json_response(start_response, status, payload, extra_headers=()):
    body = json.dumps(payload, sort_keys=True).encode("utf-8")
    headers = [
        ("Content-Type", "application/json"),
        ("Content-Length", str(len(body))),
        *extra_headers,
    ]
    start_response(status, headers)
    return [body]


def _error(start_response, status, code, message, extra_headers=(), fields=None):
    payload = {"error": code, "message": message}
    if fields:
        payload.update(fields)
    return _json_response(start_response, status, payload, extra_headers)


class _Refused(Exception):
    """A request refused after the body is on disk, with the answer to write back."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _truncated():
    """The one refusal every unframeable body gets.

    A body that stops before the close delimiter, a body with no boundary at all, a
    delimiter line followed by something that is neither CRLF nor `--`, and a header block
    past `MAX_PART_HEADER_BYTES` are all the same fact about the request: the bytes do not
    end where the multipart message says they do.
    """
    return _Refused(
        "400 Bad Request", "truncated_body", "body ended before the multipart close delimiter"
    )


def _spool_body(stream, length, spool):
    """Copy the request body into `spool` in bounded chunks; return (received, over_cap).

    `length` is the declared `Content-Length`, or None for a terminated stream the server
    has de-framed. The cap is a stop condition on bytes counted as they arrive and not on a
    header: with no declared length the read asks for one byte past `MAX_UPLOAD_BYTES`, and
    that byte is counted but not written, so the spool file never passes the cap. With a
    declared length the read stops at that length and never asks for a byte more, because
    asking would block on a client that has sent everything it promised.

    Nothing read here is retained: at most one `READ_CHUNK_BYTES` chunk exists at a time.
    """
    limit = MAX_UPLOAD_BYTES if length is None else min(length, MAX_UPLOAD_BYTES)
    wanted = limit + 1 if length is None else limit
    received = 0
    over_cap = False
    while received < wanted:
        chunk = stream.read(min(READ_CHUNK_BYTES, wanted - received))
        if not chunk:
            break
        start = received
        received += len(chunk)
        room = max(limit - start, 0)
        keep = min(len(chunk), room)
        if keep:
            spool.write(chunk[:keep])
        if keep < len(chunk):
            over_cap = True
            break
    return received, over_cap


class _FileSink:
    """Writes a part's payload straight to an open file and counts the bytes."""

    def __init__(self, handle):
        self._handle = handle
        self.written = 0

    def write(self, chunk):
        if chunk:
            self._handle.write(chunk)
            self.written += len(chunk)

    def flush(self):
        """Nothing is held back on this path."""


class _DiscardSink:
    """Accepts and drops a part this route does not care about, without copying it."""

    written = 0

    def write(self, chunk):
        """Drop the bytes."""

    def flush(self):
        """Nothing is held back on this path."""


class _Base64Sink:
    """Decodes a `Content-Transfer-Encoding: base64` payload in whole 4-byte groups.

    Whitespace is dropped before the groups are cut, so a payload folded at 76 columns
    decodes exactly as the same bytes on one line do. A group that is not base64 after all
    is written through unchanged, which is what `email`'s own lenient decoder does with the
    characters it cannot use.
    """

    def __init__(self, handle):
        self._handle = handle
        self._pending = b""
        self.written = 0

    def write(self, chunk):
        self._pending = (self._pending + chunk).translate(None, b" \t\r\n")
        groups = len(self._pending) // 4 * 4
        if groups:
            block, self._pending = self._pending[:groups], self._pending[groups:]
            self._emit(block)

    def flush(self):
        if self._pending:
            block, self._pending = self._pending, b""
            self._emit(block)

    def _emit(self, block):
        try:
            data = base64.b64decode(block, validate=False)
        except (binascii.Error, ValueError):
            data = block
        if data:
            self._handle.write(data)
            self.written += len(data)


class _QuotedPrintableSink:
    """Decodes a `quoted-printable` payload one complete line at a time.

    A line is the unit `quopri` decodes, so decoding line by line holds one line, and a
    soft line break (`=` before the CRLF) is inside a line and survives the split.
    """

    def __init__(self, handle):
        self._handle = handle
        self._pending = b""
        self.written = 0

    def write(self, chunk):
        self._pending += chunk
        while True:
            cut = self._pending.rfind(b"\n")
            if cut == -1 and len(self._pending) <= READ_CHUNK_BYTES:
                return
            if cut == -1:
                block, self._pending = self._pending, b""
            else:
                block, self._pending = self._pending[: cut + 1], self._pending[cut + 1 :]
            self._emit(block)

    def flush(self):
        if self._pending:
            block, self._pending = self._pending, b""
            self._emit(block)

    def _emit(self, block):
        data = quopri.decodestring(block)
        if data:
            self._handle.write(data)
            self.written += len(data)


def _stream_until(source, needle, sink):
    """Copy `source` into `sink` until `needle` is read, then leave the cursor after it.

    Memory is one chunk plus `len(needle) - 1` bytes, whatever the file size. Returns False
    when the file ends first, which for this route means the body stopped before the
    delimiter that was being looked for.
    """
    keep = len(needle) - 1
    pending = b""
    while True:
        chunk = source.read(READ_CHUNK_BYTES)
        if not chunk:
            return False
        pending += chunk
        index = pending.find(needle)
        if index != -1:
            sink.write(pending[:index])
            source.seek(index + len(needle) - len(pending), os.SEEK_CUR)
            return True
        if len(pending) > keep:
            sink.write(pending[: len(pending) - keep])
            pending = pending[len(pending) - keep :]


def _read_part_headers(source):
    """Read one part's header block up to the blank line; None when the body ends first."""
    pending = b""
    while True:
        chunk = source.read(READ_CHUNK_BYTES)
        if not chunk:
            return None
        pending += chunk
        index = pending.find(b"\r\n\r\n")
        if index != -1:
            source.seek(index + 4 - len(pending), os.SEEK_CUR)
            return pending[:index]
        if len(pending) > MAX_PART_HEADER_BYTES:
            raise _truncated()


def _part_message(header):
    """Parse one part's header bytes with `email`, so quoted filenames read as they did."""
    return BytesParser(policy=policy.default).parsebytes(header + b"\r\n\r\n")


def _is_image_part(part):
    """True for the file part named `FIELD`; a part without a filename is a form field."""
    return (
        part.get_filename() is not None
        and part.get_param("name", header="content-disposition") == FIELD
    )


def _payload_sink(part, handle):
    """The sink that turns this part's payload into the bytes it declares it encodes."""
    encoding = (part.get("Content-Transfer-Encoding") or "").strip().lower()
    if encoding == "base64":
        return _Base64Sink(handle)
    if encoding == "quoted-printable":
        return _QuotedPrintableSink(handle)
    return _FileSink(handle)


def _copy_image_part(spool_path, boundary, handle):
    """Copy the bytes of the `FIELD` file part from the spool into `handle`.

    Returns the number of bytes written, or None when the body has no such part. Raises
    `_Refused` when the body is not a whole multipart message: the close delimiter has to
    be present, so a prefix of an upload is refused instead of being read as a part.

    The spool is read once, forward, in `READ_CHUNK_BYTES` chunks, and each part's payload
    goes to its sink as it is scanned. Parts after the image are scanned and dropped so the
    close delimiter is still required of the whole body.
    """
    delimiter = b"--" + boundary
    found = False
    written = 0
    with open(spool_path, "rb") as source:
        start = source.read(len(delimiter))
        if start != delimiter:
            source.seek(0)
            # A body may open with a preamble; the first delimiter has to start a line.
            if not _stream_until(source, b"\r\n" + delimiter, _DiscardSink()):
                raise _truncated()
        while True:
            tail = source.read(2)
            if tail == b"--":
                # The close delimiter: the message ended where the sender meant it to.
                break
            if tail != b"\r\n":
                raise _truncated()
            header = _read_part_headers(source)
            if header is None:
                raise _truncated()
            part = _part_message(header)
            if found or not _is_image_part(part):
                if not _stream_until(source, b"\r\n" + delimiter, _DiscardSink()):
                    raise _truncated()
                continue
            sink = _payload_sink(part, handle)
            if not _stream_until(source, b"\r\n" + delimiter, sink):
                raise _truncated()
            sink.flush()
            found = True
            written = sink.written
    return written if found else None


def _boundary_of(content_type):
    """The boundary the `Content-Type` declares, as bytes, or None."""
    header = Message()
    header["Content-Type"] = content_type
    boundary = header.get_boundary()
    if not boundary:
        return None
    return boundary.encode("latin-1", "replace")


def _failing_field(error):
    """Name the property a `ValidationError` is about, or None if it is the record itself.

    A missing required property is absent from the instance, so `absolute_path` stops at
    the object that lacks it and the name is only in the schema's `required` list. For
    every other error the last step of the path is the responsible property.
    """
    if error.validator == "required" and isinstance(error.instance, Mapping):
        for name in error.validator_value:
            if name not in error.instance:
                return name
    if error.absolute_path:
        return str(error.absolute_path[-1])
    return None


def make_app(*, extractor=stub_extract):
    """Build the WSGI app. `extractor` is the reader's own seam, passed straight through."""

    def app(environ, start_response):
        if environ.get("PATH_INFO", "") != ROUTE:
            return _error(start_response, "404 Not Found", "not_found", "no such route")

        method = environ.get("REQUEST_METHOD", "").upper()
        if method != "POST":
            return _error(
                start_response,
                "405 Method Not Allowed",
                "method_not_allowed",
                f"{ROUTE} accepts POST only",
                extra_headers=[("Allow", "POST")],
            )

        content_type = environ.get("CONTENT_TYPE", "")
        if not content_type.lower().startswith("multipart/form-data"):
            return _error(
                start_response,
                "415 Unsupported Media Type",
                "not_multipart",
                "body must be multipart/form-data with one image file part",
            )

        # A declared length below 1 is refused here, not passed to `read`: a negative
        # length raises ValueError out of `read` and became a 500, and a zero length
        # reached the multipart parser as a body with no parts. Neither is a request
        # the route can answer, so both take the same 413 as an oversized one. An absent
        # length is 411 unless the server says the stream is terminated, in which case
        # there is a body to read and the cap below bounds it.
        declared = environ.get("CONTENT_LENGTH", "")
        if environ.get("wsgi.input_terminated") and not declared:
            length = None
        else:
            try:
                length = int(declared)
            except ValueError:
                return _error(
                    start_response,
                    "411 Length Required",
                    "length_required",
                    "Content-Length is required",
                )
            if length < 1 or length > MAX_UPLOAD_BYTES:
                return _error(
                    start_response,
                    "413 Content Too Large",
                    "too_large",
                    f"body must declare 1 to {MAX_UPLOAD_BYTES} bytes, got {length}",
                )

        spool_handle, spool_path = tempfile.mkstemp(
            prefix="naijaocr-body-", suffix=".multipart"
        )
        try:
            with os.fdopen(spool_handle, "wb") as spool:
                received, over_cap = _spool_body(environ["wsgi.input"], length, spool)
            if over_cap:
                # The bytes that arrived, not the header, are what the cap refused. This is
                # the only branch a terminated stream can be stopped by, and it also holds
                # if a server hands the app more than the length it declared.
                return _error(
                    start_response,
                    "413 Content Too Large",
                    "too_large",
                    f"body exceeds {MAX_UPLOAD_BYTES} bytes",
                )
            if length is not None and received < length:
                return _error(
                    start_response,
                    "400 Bad Request",
                    "short_body",
                    f"body shorter than the declared {length} bytes: got {received}",
                )

            boundary = _boundary_of(content_type)
            if boundary is None:
                return _error(
                    start_response,
                    "400 Bad Request",
                    "truncated_body",
                    "body ended before the multipart close delimiter",
                )

            image_handle, image_path = tempfile.mkstemp(
                prefix="naijaocr-upload-", suffix=".img"
            )
            try:
                with os.fdopen(image_handle, "wb") as image_file:
                    written = _copy_image_part(spool_path, boundary, image_file)
                if written is None:
                    return _error(
                        start_response,
                        "400 Bad Request",
                        "no_image_part",
                        f'body has no file part named "{FIELD}"',
                    )
                if written == 0:
                    return _error(
                        start_response, "400 Bad Request", "empty_image", "image part is empty"
                    )
                record = reader_extract(image_path, extractor=extractor)
            except ImagePixelBudgetExceeded as error:
                # The reader refused the header before decoding it. The dimensions it
                # reports are the ones the file declares, so the client can see which limit
                # it broke.
                return _error(
                    start_response,
                    "413 Content Too Large",
                    error.error_key,
                    str(error),
                    fields={
                        "width": error.width,
                        "height": error.height,
                        "pixels": error.pixels,
                        "max_pixels": MAX_IMAGE_PIXELS,
                        "max_side": MAX_IMAGE_SIDE,
                    },
                )
            except ValidationError as error:
                return _json_response(
                    start_response,
                    "422 Unprocessable Content",
                    {
                        "error": "record_failed_contract",
                        "field": _failing_field(error),
                        "path": [str(key) for key in error.absolute_path],
                        "message": error.message,
                    },
                )
            finally:
                os.unlink(image_path)
        except _Refused as refusal:
            return _error(start_response, refusal.status, refusal.code, refusal.message)
        finally:
            os.unlink(spool_path)

        return _json_response(start_response, "200 OK", record)

    return app


def serve(host="127.0.0.1", port=8000, *, extractor=stub_extract):
    """Run the development server. Local only; nothing here is a deployment."""
    from wsgiref.simple_server import make_server

    with make_server(host, port, make_app(extractor=extractor)) as server:
        print(f"serving POST http://{host}:{server.server_port}{ROUTE}")
        server.serve_forever()


if __name__ == "__main__":
    serve()
