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

The body is bounded by the bytes that arrive, not by the header that declares them. The
route reads in fixed chunks, stops at `MAX_UPLOAD_BYTES` and refuses the first byte past it
with 413 `too_large`; a declared length is used as a boundary when it is there, and a
server that signals `wsgi.input_terminated` is read to the cap with no declared length at
all. A read that ends before the declared length is 400 `short_body`. The body is then
required to be a complete multipart message: the closing `--<boundary>--` delimiter has to
be present, so a prefix of a body — what a `Content-Length` smaller than the bytes sent
leaves behind on every framing path — is 400 `truncated_body` instead of a 200 built from a
fragment of the upload.

An image whose header declares more than the reader's pixel budget is refused by
`reader.extract` with `ImagePixelBudgetExceeded` before any decode; the route turns that
into 413 with the `image_too_large` key and the dimensions the header declared. The upload
body limit's 413 uses a different key, `too_large`, so a client can tell them apart.

Standard library only in this module. The route is a plain WSGI callable, multipart
parsing is `email.parser`, and `wsgiref.simple_server` is the development server. The
runtime dependencies of the tree are `jsonschema`, for the record contract, and `Pillow`,
for the header-only pixel budget the reader applies before decoding.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Mapping
from email import policy
from email.parser import BytesParser

from jsonschema.exceptions import ValidationError

from reader import ImagePixelBudgetExceeded, MAX_IMAGE_PIXELS, MAX_IMAGE_SIDE
from reader import extract as reader_extract
from reader import stub_extract

ROUTE = "/extract"
FIELD = "image"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
READ_CHUNK_BYTES = 64 * 1024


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


def _read_body(stream, length):
    """Read the body in bounded chunks; return (body, over_cap).

    `length` is the declared `Content-Length`, or None for a terminated stream the server
    has de-framed. The read stops one byte past `MAX_UPLOAD_BYTES`, so `over_cap` is a fact
    about bytes counted as they arrived and not about a header. With a declared length the
    read stops at that length and never asks for a byte more, because asking would block on
    a client that has sent everything it promised; with None the cap is the only boundary
    there is and the extra byte is what tells the two cases apart. The chunk size keeps the
    peak at one chunk over the body rather than at a copy of a declared length.

    `body` is whatever arrived, which may be shorter than `length`; the caller decides.
    """
    if length is None:
        wanted, limit = MAX_UPLOAD_BYTES + 1, MAX_UPLOAD_BYTES
    else:
        wanted, limit = min(length, MAX_UPLOAD_BYTES), min(length, MAX_UPLOAD_BYTES)
    chunks = []
    received = 0
    while received < wanted:
        chunk = stream.read(min(READ_CHUNK_BYTES, wanted - received))
        if not chunk:
            break
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks), received > limit


def _parse_multipart(content_type, body):
    """Parse `body` as the multipart message `content_type` declares.

    `email` does the MIME work, so quoted-printable, base64 and binary parts all arrive
    byte-exact.
    """
    header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n"
    return BytesParser(policy=policy.default).parsebytes(header.encode("latin-1") + body)


def _is_complete(body, message):
    """True when `body` carries the closing `--<boundary>--` delimiter of a multipart body.

    A body that was cut short — a `Content-Length` smaller than the bytes the client sent,
    a terminated stream that ended early, a chunked body read under a different framing —
    still parses into parts, because `email` accepts a missing close delimiter and hands
    back whatever prefix it saw. The delimiter is the only thing in the body that says the
    message ended where the sender meant it to, so it is checked here rather than inferred
    from the parse. `message.defects` is not enough: a body missing only its final CRLF
    reports no defect, and a body that never had a close delimiter is a defect only after
    the fact.
    """
    boundary = message.get_boundary()
    if not message.is_multipart() or not boundary:
        return False
    delimiter = b"--" + boundary.encode("latin-1") + b"--"
    # A delimiter only counts at the start of a line: the first byte of the body, or after
    # a CRLF. Otherwise image bytes could contain the sequence by accident.
    return body.startswith(delimiter) or (b"\r\n" + delimiter) in body


def _image_part(message):
    """Return the bytes of the file part named `FIELD`, or None if the body has none.

    A part without a filename is a plain form field and is skipped.
    """
    for part in message.iter_parts():
        if part.get_filename() is None:
            continue
        if part.get_param("name", header="content-disposition") != FIELD:
            continue
        payload = part.get_payload(decode=True)
        return payload if isinstance(payload, bytes) else None
    return None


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

        body, over_cap = _read_body(environ["wsgi.input"], length)
        if over_cap:
            # The bytes that arrived, not the header, are what the cap refused. This is the
            # only branch a terminated stream can be stopped by, and it also holds if a
            # server hands the app more than the length it declared.
            return _error(
                start_response,
                "413 Content Too Large",
                "too_large",
                f"body exceeds {MAX_UPLOAD_BYTES} bytes",
            )
        if length is not None and len(body) < length:
            return _error(
                start_response,
                "400 Bad Request",
                "short_body",
                f"body shorter than the declared {length} bytes: got {len(body)}",
            )

        message = _parse_multipart(content_type, body)
        if not _is_complete(body, message):
            # A prefix of a multipart body parses into a part, so the parse alone cannot
            # tell a whole upload from a truncated one. Every framing path that leaves
            # bytes behind lands here: a Content-Length below the bytes sent, a terminated
            # stream that ended early, a chunked body read on someone else's boundary.
            return _error(
                start_response,
                "400 Bad Request",
                "truncated_body",
                "body ended before the multipart close delimiter",
            )

        payload = _image_part(message)
        if payload is None:
            return _error(
                start_response,
                "400 Bad Request",
                "no_image_part",
                f'body has no file part named "{FIELD}"',
            )
        if not payload:
            return _error(
                start_response, "400 Bad Request", "empty_image", "image part is empty"
            )

        handle, tmp_path = tempfile.mkstemp(prefix="naijaocr-upload-", suffix=".img")
        try:
            with os.fdopen(handle, "wb") as tmp_file:
                tmp_file.write(payload)
            record = reader_extract(tmp_path, extractor=extractor)
        except ImagePixelBudgetExceeded as error:
            # The reader refused the header before decoding it. The dimensions it reports
            # are the ones the file declares, so the client can see which limit it broke.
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
            os.unlink(tmp_path)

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
