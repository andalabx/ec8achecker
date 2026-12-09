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

`POST /extract` is gated on one bearer token, read from `EC8A_EXTRACT_TOKEN` when the app is
built and compared in constant time with the `Authorization` header's credentials. There is
no default: a process that has no token refuses to build the app, because a default would
be a token every client knows. The check runs after the method and before the
`Content-Type` or `Content-Length` checks, so it is made before a byte of the body is read
and before a temp file exists. A request without the header, with another scheme, or with
the wrong token answers 401 `unauthorized` with `WWW-Authenticate: Bearer` and no record.
`GET /health` is not gated: the probe has to answer the supervisor that is deciding whether
to start the process at all, and it carries no data.

The body is bounded by the bytes that arrive, not by the header that declares them, and one
pass over those bytes both counts them and frames the message. The route reads `wsgi.input`
in fixed chunks, stops at `MAX_UPLOAD_BYTES`, and refuses the first byte past it with 413
`too_large`; that byte is counted and not kept. A declared length is used as a boundary when
it is there, and a server that signals `wsgi.input_terminated` is read to the cap with no
declared length at all. A read that ends before the declared length is 400 `short_body`.

The same pass scans the multipart framing: the part headers are parsed from at most
`MAX_PART_HEADER_BYTES`, counted as the block is read, and a block past that is refused with
413 `too_large` before it is kept; the bytes of the `image` part go straight into the file
`reader.extract` is given, as they arrive. Nothing is spooled — the body is never written to
disk and read again — so an admitted upload is one pass and one temp file, and the process
holds one read chunk plus one delimiter, not a copy of the body. The body is required to end
at the closing `--<boundary>--` delimiter, so a prefix of a body — what a `Content-Length`
smaller than the bytes sent leaves behind on every framing path — is 400 `truncated_body`
instead of a 200 built from a fragment of the upload.

An image whose header declares more than the reader's pixel budget is refused by
`reader.extract` with `ImagePixelBudgetExceeded` before any decode; the route turns that
into 413 with the `image_too_large` key and the dimensions the header declared. A part
whose bytes carry no parseable PNG `IHDR` or JPEG `SOFn` is refused with 415 and the
`image_unreadable` key, so a body that is not an image is never handed to an extractor.
The upload body limit's 413 uses a different key, `too_large`, so a client can tell them
apart.

`GET /health` is the readiness probe and the only other route: 200 with the commit this
process serves and the two request limits this module enforces, as JSON. The commit is read
once at import from the environment or the checkout, so the probe answers what a deploy needs
to tell one release from the next. A process that resolved no sha is not ready: it answers
503 with `status: "unready"` and `commit: "unknown"`, because a 200 from a process that cannot
say what it is running passes a readiness check for no release at all. Both answers carry the
two limits, take no body and touch no file per request. Every other path is still 404, and a
method a route does not take is still its own 405.

Standard library only in this module. The route is a plain WSGI callable, the multipart
framing is scanned here, and `wsgiref.simple_server` is the development server. The only
runtime dependency of the tree is `jsonschema`, for the record contract; the reader parses the
image header from bytes, so it needs no image library.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import os
import quopri
import tempfile
from collections.abc import Mapping
from email import policy
from email.message import Message
from email.parser import BytesParser

from jsonschema.exceptions import ValidationError

from reader import ImageHeaderUnreadable, ImagePixelBudgetExceeded, MAX_IMAGE_PIXELS
from reader import MAX_IMAGE_SIDE
from reader import extract as reader_extract
from reader import stub_extract

ROUTE = "/extract"
HEALTH_ROUTE = "/health"
FIELD = "image"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
READ_CHUNK_BYTES = 64 * 1024
# One part's header block. A real MIME part header is a few hundred bytes; this is the
# point past which the bytes on either side of the blank line are not a part this route
# can frame, so the body is refused with 413 `too_large` rather than buffered further. It
# is a ceiling on the bytes of the block as they are counted, not on a read buffer.
MAX_PART_HEADER_BYTES = 64 * 1024

# The commit `/health` reports. A release installed without its `.git` directory has no other
# source, so the unit can state the sha it deployed; unset, the sha is read once at import
# from the checkout this module was imported out of.
COMMIT_ENV = "EC8A_COMMIT_SHA"
UNKNOWN_COMMIT = "unknown"

# The bearer token `POST /extract` requires. Read once when the app is built. There is no
# default and no fallback: an unset variable is a refusal to start, not an open route.
TOKEN_ENV = "EC8A_EXTRACT_TOKEN"
AUTH_SCHEME = "Bearer"


def _git_dir(start):
    """The `.git` directory of the checkout `start` sits in, or None.

    `start` is this module's own directory and the checkout's `.git` is at the repository
    root, so this walks up a few levels and stops at the filesystem root. A `.git` that is a
    file belongs to a worktree or a submodule and names the real directory on its first line.
    """
    current = os.path.abspath(start)
    for _ in range(4):
        entry = os.path.join(current, ".git")
        if os.path.isdir(entry):
            return entry
        if os.path.isfile(entry):
            with open(entry, encoding="utf-8", errors="replace") as handle:
                first = handle.readline().strip()
            if not first.startswith("gitdir:"):
                return None
            target = first[len("gitdir:") :].strip()
            if not os.path.isabs(target):
                target = os.path.join(current, target)
            return target if os.path.isdir(target) else None
        parent = os.path.dirname(current)
        if parent == current:
            return None
        current = parent
    return None


def _ref_sha(git_dir, ref):
    """The sha a ref names: its own file first, then the `packed-refs` file."""
    path = os.path.join(git_dir, *ref.split("/"))
    if os.path.isfile(path):
        with open(path, encoding="ascii", errors="replace") as handle:
            return handle.readline().strip() or None
    packed = os.path.join(git_dir, "packed-refs")
    if os.path.isfile(packed):
        with open(packed, encoding="ascii", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith(("#", "^")):
                    continue
                sha, _, name = line.partition(" ")
                if name.strip() == ref:
                    return sha
    return None


def serving_commit():
    """The commit this process is serving, resolved once when the module is imported.

    `EC8A_COMMIT_SHA` wins when it is set, because an install without git metadata has no
    other source. Otherwise `.git/HEAD` of this checkout is read, with the ref resolved by
    its own file or by `packed-refs`, which covers a detached `git checkout <sha>` and a
    branch tip alike. Anything unreadable is `"unknown"`: a probe that answers with a guess
    is worse than one that says it does not know.
    """
    declared = os.environ.get(COMMIT_ENV, "").strip()
    if declared:
        return declared
    try:
        git_dir = _git_dir(os.path.dirname(os.path.abspath(__file__)))
        if git_dir is None:
            return UNKNOWN_COMMIT
        with open(os.path.join(git_dir, "HEAD"), encoding="ascii", errors="replace") as handle:
            head = handle.readline().strip()
        if head.startswith("ref:"):
            head = _ref_sha(git_dir, head[len("ref:") :].strip()) or ""
    except OSError:
        return UNKNOWN_COMMIT
    return head or UNKNOWN_COMMIT


SERVING_COMMIT = serving_commit()


def _health_payload():
    """What the probe reports: the serving commit and both limits this module enforces.

    `status` follows the commit: `ok` when the process can name the sha it serves, `unready`
    when it cannot, which is the 503 the route answers. The limits are in both answers,
    because the process enforces them whether or not it knows its own release.
    """
    resolved = SERVING_COMMIT not in ("", UNKNOWN_COMMIT)
    return {
        "status": "ok" if resolved else "unready",
        "commit": SERVING_COMMIT or UNKNOWN_COMMIT,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "max_part_header_bytes": MAX_PART_HEADER_BYTES,
    }


def _required_token():
    """The token `/extract` requires, read from `EC8A_EXTRACT_TOKEN` when the app is built.

    No default, because a default is a token every client already has. A blank value is the
    same fact as an unset one: there is nothing to compare against, so the app is not built
    and the process that called `make_app` does not start.
    """
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        raise RuntimeError(
            f"{TOKEN_ENV} is not set; refusing to start with an unauthenticated {ROUTE}"
        )
    return token


def _bearer_ok(environ, token):
    """True when the request carries `Authorization: Bearer <token>`.

    The scheme is matched case-insensitively, as RFC 7235 defines it, and the credentials
    are compared with `hmac.compare_digest` so the answer does not depend on how many bytes
    of a wrong token were right. An absent header, another scheme and an empty credential
    are all False.
    """
    header = environ.get("HTTP_AUTHORIZATION")
    if not header:
        return False
    scheme, _, presented = header.partition(" ")
    if scheme.strip().lower() != AUTH_SCHEME.lower():
        return False
    return hmac.compare_digest(presented.strip().encode("utf-8"), token.encode("utf-8"))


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

    A body that stops before the close delimiter, a body with no boundary at all and a
    delimiter line followed by something that is neither CRLF nor `--` are all the same
    fact about the request: the bytes do not end where the multipart message says they do.
    A part header block past `MAX_PART_HEADER_BYTES` is not this fact and does not come
    here; it frames, and it is refused as `too_large` by `_part_header_too_large`.
    """
    return _Refused(
        "400 Bad Request", "truncated_body", "body ended before the multipart close delimiter"
    )


class _BoundedReader:
    """`wsgi.input` read in fixed chunks, counted, with one chunk of look-back.

    The cap is a stop condition on the bytes that arrive and not on a header: with no
    declared length the read asks for one byte past `MAX_UPLOAD_BYTES`, and that byte is
    counted but neither kept nor written, so nothing the route retains passes the cap. With a
    declared length the read stops at that length and never asks for a byte more, because
    asking would block on a client that has sent everything it promised. A stream that ends
    before the declared length raises `short_body` here, which is where the old spool check
    saw it: before any framing decision.

    `buffer` holds the bytes that were read and not yet consumed by the scan — one read chunk
    plus the longest delimiter the scan is looking for, whatever the size of the body.
    """

    def __init__(self, stream, length):
        self._stream = stream
        self._declared = length
        self.buffer = bytearray()
        self.received = 0
        self.ended = False

    def fill(self):
        """Read one chunk into `buffer`; False at the end of the body or the declaration."""
        if self.ended:
            return False
        if self._declared is None:
            wanted = min(READ_CHUNK_BYTES, MAX_UPLOAD_BYTES + 1 - self.received)
        else:
            wanted = min(READ_CHUNK_BYTES, self._declared - self.received)
        if wanted <= 0:
            self.ended = True
            return False
        chunk = self._stream.read(wanted)
        if not chunk:
            self.ended = True
            if self._declared is not None and self.received < self._declared:
                raise _Refused(
                    "400 Bad Request",
                    "short_body",
                    f"body shorter than the declared {self._declared} bytes: "
                    f"got {self.received}",
                )
            return False
        self.received += len(chunk)
        if self.received > MAX_UPLOAD_BYTES:
            # The first byte past the cap is the fact that the body continues. It is
            # counted and refused, and the bytes in front of it are all that is kept.
            room = len(chunk) - (self.received - MAX_UPLOAD_BYTES)
            if room > 0:
                self.buffer += chunk[:room]
            self.ended = True
            raise _Refused(
                "413 Content Too Large",
                "too_large",
                f"body exceeds {MAX_UPLOAD_BYTES} bytes",
            )
        self.buffer += chunk
        return True

    def peek(self, size):
        """The next `size` bytes without consuming them; short only at the end of the body."""
        while len(self.buffer) < size and self.fill():
            pass
        return bytes(self.buffer[:size])

    def take(self, size):
        """Consume and return up to `size` bytes; short only at the end of the body."""
        data = self.peek(size)
        del self.buffer[: len(data)]
        return data

    def drain(self):
        """Read and drop what is left of the body, so a short declaration is `short_body`."""
        del self.buffer[:]
        while self.fill():
            del self.buffer[:]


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


def _stream_until(reader, needle, sink):
    """Copy `reader` into `sink` until `needle` is read, then consume it.

    Memory is one chunk plus `len(needle) - 1` bytes, whatever the file size: only the bytes
    that could still be the start of `needle` are held back. Returns False when the body ends
    first, which for this route means it stopped before the delimiter being looked for.
    """
    keep = len(needle) - 1
    while True:
        index = reader.buffer.find(needle)
        if index != -1:
            sink.write(bytes(reader.buffer[:index]))
            del reader.buffer[: index + len(needle)]
            return True
        if len(reader.buffer) > keep:
            cut = len(reader.buffer) - keep
            sink.write(bytes(reader.buffer[:cut]))
            del reader.buffer[:cut]
        if not reader.fill():
            return False


def _part_header_too_large():
    """The refusal for one part's header block past `MAX_PART_HEADER_BYTES`.

    It is the request-level 413 `too_large` and not `_truncated`: the body frames exactly
    as the message says it does, and the block the client sent is larger than this route
    will carry, which is the same fact the 20 MiB body cap reports and a different fact
    from a body that stops before its close delimiter.
    """
    return _Refused(
        "413 Content Too Large",
        "too_large",
        f"multipart part header block exceeds {MAX_PART_HEADER_BYTES} bytes",
    )


def _read_part_headers(reader):
    """Read one part's header block up to the blank line; None when the body ends first.

    The ceiling is on the bytes of this block, counted as they are taken, and not on the
    read buffer. The buffer holds one 64 KiB chunk, so a block that arrives in the same
    fill as its own terminator never met a comparison made against the whole buffer: the
    block was returned before the buffer was ever larger than the cap. Here every byte is
    added to `header` and the limit is checked before it is kept, so the block this
    function can hold never passes `MAX_PART_HEADER_BYTES`, and one that would is refused
    at the byte it passes it.
    """
    header = bytearray()
    while True:
        index = reader.buffer.find(b"\r\n\r\n")
        if index != -1:
            block = bytes(reader.buffer[:index])
            del reader.buffer[: index + 4]
            if len(header) + len(block) > MAX_PART_HEADER_BYTES:
                raise _part_header_too_large()
            header += block
            return bytes(header)
        # No blank line yet. Keep all but the last three bytes, because the terminator can
        # straddle the chunk boundary; what is kept is checked against the cap first.
        if len(reader.buffer) > 3:
            block = bytes(reader.buffer[:-3])
            del reader.buffer[:-3]
            if len(header) + len(block) > MAX_PART_HEADER_BYTES:
                raise _part_header_too_large()
            header += block
        if not reader.fill():
            return None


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


def _copy_image_part(reader, boundary, handle):
    """Scan one pass of `reader`, writing the `FIELD` part's payload into `handle`.

    Returns the number of bytes written, or None when the body has no such part. Raises
    `_Refused` when the body is not a whole multipart message: the close delimiter has to
    be present, so a prefix of an upload is refused instead of being read as a part.

    The bytes are scanned once, forward, as they arrive from `wsgi.input`, and each part's
    payload goes to its sink as it is scanned. Parts that are not the image are dropped
    without being copied, and parts after the image are scanned too, so the close delimiter
    is still required of the whole body.
    """
    delimiter = b"--" + boundary
    opener = b"\r\n" + delimiter
    if reader.peek(len(delimiter)) == delimiter:
        reader.take(len(delimiter))
    elif not _stream_until(reader, opener, _DiscardSink()):
        # A body may open with a preamble; the first delimiter has to start a line.
        raise _truncated()
    found = False
    written = 0
    while True:
        tail = reader.take(2)
        if tail == b"--":
            # The close delimiter: the message ended where the sender meant it to.
            break
        if tail != b"\r\n":
            raise _truncated()
        header = _read_part_headers(reader)
        if header is None:
            raise _truncated()
        part = _part_message(header)
        if found or not _is_image_part(part):
            if not _stream_until(reader, opener, _DiscardSink()):
                raise _truncated()
            continue
        sink = _payload_sink(part, handle)
        if not _stream_until(reader, opener, sink):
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
    """Build the WSGI app. `extractor` is the reader's own seam, passed straight through.

    The bearer token is resolved here, once, so a worker either starts with the token its
    environment gave it or does not start at all: a token read per request would let the
    route change under a running process, and a token with a default would admit everyone
    the first time the unit forgot the line.
    """

    token = _required_token()

    def app(environ, start_response):
        path = environ.get("PATH_INFO", "")
        method = environ.get("REQUEST_METHOD", "").upper()

        # The readiness probe answers before anything reads a body: it takes none, so a
        # worker answers it while an upload is in flight. GET only, and a method it does
        # not take is its own 405 rather than the extract route's.
        if path == HEALTH_ROUTE:
            if method != "GET":
                return _error(
                    start_response,
                    "405 Method Not Allowed",
                    "method_not_allowed",
                    f"{HEALTH_ROUTE} accepts GET only",
                    extra_headers=[("Allow", "GET")],
                )
            payload = _health_payload()
            # 200 only when the process can name the release it serves. `unknown` is not a
            # release a deploy can confirm, so that answer is 503: readiness here means the
            # process is the commit it says it is, not merely that it is up.
            status = "200 OK" if payload["status"] == "ok" else "503 Service Unavailable"
            return _json_response(start_response, status, payload)

        if path != ROUTE:
            return _error(start_response, "404 Not Found", "not_found", "no such route")

        if method != "POST":
            return _error(
                start_response,
                "405 Method Not Allowed",
                "method_not_allowed",
                f"{ROUTE} accepts POST only",
                extra_headers=[("Allow", "POST")],
            )

        # The gate, and it comes before anything that reads a body byte: no `Content-Type`
        # parse, no `Content-Length` parse, no temp file. A request that cannot show the
        # token costs one header lookup.
        if not _bearer_ok(environ, token):
            return _error(
                start_response,
                "401 Unauthorized",
                "unauthorized",
                "a bearer token is required",
                extra_headers=[("WWW-Authenticate", f'{AUTH_SCHEME} realm="{ROUTE}"')],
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

        boundary = _boundary_of(content_type)
        if boundary is None:
            # Without a boundary the body cannot be framed, and the answer is the framing
            # refusal. The bytes are still read under the cap first, so a body that is over
            # the cap or shorter than its declaration keeps the 413/400 the cap gives it —
            # the same answer this route gave when the body was spooled, and not a framing
            # error standing in for a size error.
            try:
                _BoundedReader(environ["wsgi.input"], length).drain()
            except _Refused as refusal:
                return _error(start_response, refusal.status, refusal.code, refusal.message)
            return _error(
                start_response,
                "400 Bad Request",
                "truncated_body",
                "body ended before the multipart close delimiter",
            )

        image_handle, image_path = tempfile.mkstemp(prefix="naijaocr-upload-", suffix=".img")
        try:
            try:
                with os.fdopen(image_handle, "wb") as image_file:
                    reader = _BoundedReader(environ["wsgi.input"], length)
                    # One pass: count the bytes, frame the parts, write the image bytes out.
                    written = _copy_image_part(reader, boundary, image_file)
                    # The scan stops at the close delimiter. What is left of a declared body
                    # is read and dropped, so a body shorter than its declaration is still
                    # `short_body` and not a 200 built on bytes that never arrived.
                    reader.drain()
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
            except ImageHeaderUnreadable as error:
                # The bytes are not a PNG or JPEG whose header this reader can parse.
                # Refused here, not passed to the extractor: an unparseable body is not a
                # sheet, and answering 200 from an extractor that ignores the file would
                # make the upload look read.
                return _error(
                    start_response,
                    "415 Unsupported Media Type",
                    error.error_key,
                    str(error),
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
        except _Refused as refusal:
            return _error(start_response, refusal.status, refusal.code, refusal.message)
        finally:
            os.unlink(image_path)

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
