# web/

The thin server that moves a request to the reader and back, and later the front end that
renders the record.

## What is here

One route, in `web/service.py`: `POST /extract`, plus the readiness probe `GET /health`. A
`multipart/form-data` body with one file part named `image` goes in, the bytes are written to a
temporary file, the path goes to `reader.extract`, and the record comes back as the JSON
response body. The body is the record itself, so what a client receives is what
`schema/record.schema.json` describes.

`POST /extract` requires a bearer token: `Authorization: Bearer <token>`, where the token is
the value of `EC8A_EXTRACT_TOKEN` in the process's environment. There is no default. A process
whose environment does not carry that variable refuses to build the app, so a unit that forgot
the line fails to start instead of serving the route to everyone. A request without the header,
with another scheme or with a wrong token answers `401` with `error: "unauthorized"` and
`WWW-Authenticate: Bearer`, before any byte of the body is read and before a temp file is
created. `GET /health` is not gated, because the probe has to answer the supervisor deciding
whether to start the process at all.

    EC8A_EXTRACT_TOKEN=t588-local python3.12 -m web.service        # serves on 127.0.0.1:8000
    curl -sS -X POST -H "Authorization: Bearer t588-local" \
         -F image=@fixtures/sample_sheet_stub.png \
         http://127.0.0.1:8000/extract
    curl -sS http://127.0.0.1:8000/health

Responses: `200` with the record; `422` when the record the extractor produced breaks the
contract, carrying `error`, `field` naming the offending property (for a missing required
property, the name of the absent key), the failing `path` and the schema's `message`; `413`
with `error: "image_too_large"` when the image header declares more than the reader's pixel
budget, carrying `width`, `height`, `pixels`, `max_pixels` and `max_side` and refused before
any decode; `415` with `error: "image_unreadable"` when the image part's bytes carry no PNG
`IHDR` or JPEG `SOFn` header the reader can parse, so the body is refused rather than handed to
an extractor; `400` with `error: "truncated_body"` when the body ends before the multipart
close delimiter, `error: "short_body"` when it ends before the declared `Content-Length`,
`error: "no_image_part"` when there is no `image` file part and `error: "empty_image"` when
that part is empty; `415` when the body is not multipart; `411` when `Content-Length` is
absent or not a number and the server has not signalled a terminated stream; `413` with
`error: "too_large"` when a declared length is below 1 or over 20 MiB, when the bytes
that arrive pass 20 MiB, or when one part's header block passes `MAX_PART_HEADER_BYTES`
(64 KiB); `401` with `error: "unauthorized"` when the bearer token is missing or wrong; `405`
for a method a route does not take, with `Allow` naming the one it does; `404`
for a path that is neither route.

`GET /health` is the readiness probe. It answers `200` with `commit`, `max_upload_bytes`,
`max_part_header_bytes` and `status: "ok"` when it can name the release, and `503` with
`status: "unready"` and `commit: "unknown"` when it cannot, carrying both limits either way. It
reads no body, so it answers while an upload is in flight. `commit` is the sha this process is
serving: `EC8A_COMMIT_SHA` when the unit sets it, otherwise `.git/HEAD` of the checkout the
module was imported from, and `"unknown"` when neither is readable. A probe that answered `200`
over `"unknown"` would pass for a process that cannot say what it is running, so that case is
the `503`. `POST /health` is `405` with `Allow: GET`; it is not the extract route and never
reaches the reader.

The two 413s are different keys on purpose: `too_large` is about the request, `image_too_large`
is about the image the header describes. `image_unreadable` is the 415: the bytes carry no
header to compare against the budget at all.

The upload cap is applied to bytes counted as they arrive, not to the header alone. The body
is read from `wsgi.input` in 64 KiB chunks, the read stops at `MAX_UPLOAD_BYTES`, and the
first byte past it is a 413 `too_large`; that byte is counted and dropped, never kept. A
declared `Content-Length` over the cap is refused before the read as well. A server that sets
`wsgi.input_terminated` and sends no `Content-Length` is read to the same cap. A body is only
answered 200 when it carries its closing `--<boundary>--` delimiter, so a request that
declares less than it sends — which every framing that trusts a prefix produces — is a 400
and not a record built from a fragment of the upload.

What that costs: one pass and one temp file. The same read that counts the bytes scans the
multipart framing, and the bytes of the `image` part go straight into the file the reader is
given as they arrive — there is no spool, so the body is never written to disk and read
again. The process holds one read chunk plus one delimiter while that happens. One admitted
20 MiB upload peaks at 0.33 MiB of traced heap on a warm process and 5.6 MiB on the first
call, which is `reader`'s imports, and adds nothing measurable to the resident set on a real
socket; the same request peaked at 223.6 MiB of traced heap and took VmHWM from 95 MiB to
321 MiB before the body was bounded. The price is one temp file of up to 20 MiB per
in-flight upload, removed when the request ends. The reader still decodes the part that
arrives, so the pixel budget and the extractor's own cost are unchanged.

The route is a plain WSGI callable built by `make_app(extractor=...)`. `extractor` is the
reader's own seam and is passed straight to `reader.extract`, which is how the 422 test injects
a record that fails the schema. It is not a configuration knob for production.

Standard library in this directory: `wsgiref` for the server, a delimiter scan in
`web/service.py` for the multipart framing and `email.parser` for one part's headers. No
framework, no page, no form, no JavaScript, no build toolchain. The reader it calls needs
`jsonschema`, declared in `requirements.txt` at the repository root; it parses the image header
from bytes and needs no image library.

## What the 200 does not mean yet

The extractor behind the route is still `stub_extract`, which reads no pixels. A `200` says the
upload arrived intact and the record that came back satisfies the contract; it does not say
anything was read off the sheet. `reader/README.md` states the same limitation.

## Production entry point

`web/wsgi.py` binds the app as `application`, the name gunicorn loads when it is given none:
`gunicorn web.wsgi:application`. `scripts/serve_prod.sh` starts it on loopback, choosing
gunicorn, then waitress, then `wsgiref`, and printing which one ran. waitress is pinned in
`requirements-server.txt` and installed in the repo `.venv` for the T447 probe; the host's
system interpreters still do not have it, so outside that venv the wsgiref branch is the
fallback. The waitress branch has one recorded run: 20 sequential requests alternating the
valid fixture with all three hostile fixtures, with p50, p95, peak RSS and the temp-file
check in `reports/extract_load20_waitress.txt`. There is still no gunicorn or waitress
config file, no supervisor, no TLS and no proxy.

## What is deliberately not here yet

Any page, any upload form, any SVG or canvas overlay, the PDF evidence bundle, job queueing,
authentication, and any deployment config beyond the loopback script above. This is a
development server bound to loopback with one route.

## Rules that apply when more code lands here

Every displayed number is traceable to an image and a bounding box. A sheet with an unread row
is shown as incomplete and never displays a total. No winner projection and no accusation
language anywhere in copy or UI affordances.

## Owner

Liskov.
