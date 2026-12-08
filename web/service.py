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


def _uploaded_file(content_type, body):
    """Return the bytes of the file part named `FIELD`, or None if the body has none.

    `email` does the MIME work, so quoted-printable, base64 and binary parts all arrive
    byte-exact. A part without a filename is a plain form field and is skipped.
    """
    header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n"
    message = BytesParser(policy=policy.default).parsebytes(header.encode("latin-1") + body)
    if not message.is_multipart():
        return None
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

        try:
            length = int(environ.get("CONTENT_LENGTH", ""))
        except ValueError:
            return _error(
                start_response,
                "411 Length Required",
                "length_required",
                "Content-Length is required",
            )
        # A declared length below 1 is refused here, not passed to `read`: a negative
        # length raises ValueError out of `read` and became a 500, and a zero length
        # reached the multipart parser as a body with no parts. Neither is a request
        # the route can answer, so both take the same 413 as an oversized one.
        if length < 1 or length > MAX_UPLOAD_BYTES:
            return _error(
                start_response,
                "413 Content Too Large",
                "too_large",
                f"body must declare 1 to {MAX_UPLOAD_BYTES} bytes, got {length}",
            )

        body = environ["wsgi.input"].read(length)
        if len(body) != length:
            return _error(
                start_response, "400 Bad Request", "short_body", "body shorter than Content-Length"
            )

        payload = _uploaded_file(content_type, body)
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
