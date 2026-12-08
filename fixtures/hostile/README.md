# Hostile image fixtures (T377)

Three header-only fixtures, built by Rivest Anda under T377 with Pillow 13.0.0 and a real
encoder pass: every byte came out of `Pillow`'s own encoder, no header field was written by
hand. They were originally written to
`/home/rivest/work/security/naijaocr_provenance/fixtures/hostile/`; this directory is a
byte-identical copy, so the hashes in `SHA256SUMS.txt` still verify (`sha256sum -c`).

| File | Bytes | Header claims | Shape |
|---|---|---|---|
| `png_20000x20000_header.png` | 45 | 20000x20000, 400,000,000 px | signature, IHDR, IEND, no IDAT |
| `jpeg_30000x30000_header.jpg` | 104 | 30000x30000, 900,000,000 px | SOI, APP0, DQT, SOF0, EOI, no scan data |
| `png_ihdr_1x1_bomb_idat.png` | 388,332 | 1x1 | 1x1 IHDR and IEND around a 20,000x20,000 IDAT that inflates to 400,020,000 bytes |

`fixtures_meta.json` is T377's own record of how each file was made, carried over unchanged.

The first two declare a header the pixel budget in `reader.pipeline` refuses before any
decode, so `POST /extract` answers 413 `image_too_large`. The third declares `1x1` and is
therefore *inside* the budget: a guard that reads the header cannot bound a payload the
header understates, and the route admits it. That is T377's durable finding, not a fixture
defect, and `tests/test_hostile_fixtures.py` pins both behaviours so a change to either one
shows up in `make check`.

Fixtures are test inputs, not result sheets. They carry no numbers and must not be read as
one.
