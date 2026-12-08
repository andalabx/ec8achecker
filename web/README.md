# web/

Web application: upload a sheet, read the rows, see the checks, download the record.

## What belongs here

The public front end, mobile-first at 390px, and the thin server that moves a request to the
reader and back. Rendered pages show the record next to the image with per-number overlays and
a one-page PDF evidence bundle.

## What is deliberately not here yet

Nothing. This directory is empty apart from this README. There is no framework choice, no
build toolchain, no route, no upload path, no form and no server. The front end stack is
decided in P1, after the contract and the reading pipeline are known to work, so the UI is not
designed against a payload that later changes.

Because there is no JavaScript toolchain in the tree, the test command for the repository is
`pytest`, not `npm test`. That changes when this directory gains code.

## Rules that apply when code lands here

Every displayed number is traceable to an image and a bounding box. A sheet with an unread row
is shown as incomplete and never displays a total. No winner projection and no accusation
language anywhere in copy or UI affordances.

## Owner

Liskov.
