# web/

The thin server that moves a request to the reader and back, and later the front end that
renders the record.

## What is here

One route, in `web/service.py`: `POST /extract`. A `multipart/form-data` body with one file
part named `image` goes in, the bytes are written to a temporary file, the path goes to
`reader.extract`, and the record comes back as the JSON response body. The body is the record
itself, so what a client receives is what `schema/record.schema.json` describes.

    python3.12 -m web.service                                  # serves on 127.0.0.1:8000
    curl -sS -X POST -F image=@fixtures/sample_sheet_stub.png \
         http://127.0.0.1:8000/extract

Responses: `200` with the record; `422` when the record the extractor produced breaks the
contract, carrying `error`, `field` naming the offending property (for a missing required
property, the name of the absent key), the failing `path` and the schema's `message`; `413`
with `error: "image_too_large"` when the image header declares more than the reader's pixel
budget, carrying `width`, `height`, `pixels`, `max_pixels` and `max_side` and refused before
any decode; `400` when the body has no `image` file part or the part is empty; `415` when the
body is not multipart; `411` when `Content-Length` is absent or not a number; `413` with
`error: "too_large"` when the declared length is below 1 or over 20 MiB, refused before the
body is read; `405` for a method other than POST; `404` for any other path.

The two 413s are different keys on purpose: `too_large` is about the request, `image_too_large`
is about the image the header describes.

The route is a plain WSGI callable built by `make_app(extractor=...)`. `extractor` is the
reader's own seam and is passed straight to `reader.extract`, which is how the 422 test injects
a record that fails the schema. It is not a configuration knob for production.

Standard library in this directory: `wsgiref` for the server, `email.parser` for multipart. No
framework, no page, no form, no JavaScript, no build toolchain. The reader it calls needs
`jsonschema` and `Pillow`; both are declared in `requirements.txt` at the repository root.

## What the 200 does not mean yet

The extractor behind the route is still `stub_extract`, which reads no pixels. A `200` says the
upload arrived intact and the record that came back satisfies the contract; it does not say
anything was read off the sheet. `reader/README.md` states the same limitation.

## What is deliberately not here yet

Any page, any upload form, any SVG or canvas overlay, the PDF evidence bundle, job queueing,
authentication, and any deployment config. This is a development server bound to loopback with
one route.

## Rules that apply when more code lands here

Every displayed number is traceable to an image and a bounding box. A sheet with an unread row
is shown as incomplete and never displays a total. No winner projection and no accusation
language anywhere in copy or UI affordances.

## Owner

Liskov.
