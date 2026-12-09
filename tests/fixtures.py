"""Synthetic EC8A-shaped result sheets for the tamper suite.

The images are drawings, not real sheets. They exist so the tamper suite has
deterministic bytes with realistic variation: printed template, handwritten
figures, stamps, signatures, paper skew, and capture background. Two sheets
drawn with different seeds are different polling units of the same form.
"""

from __future__ import annotations

import io
import random

from PIL import Image, ImageDraw

PARTIES = ["APC", "PDP", "LP", "NNPP", "ADC", "SDP", "YPP", "APGA", "AAC", "PRP"]

DIGIT_SEGMENTS = {
    "0": [(0, 0), (1, 0), (1, 1), (1, 2), (0, 2), (0, 1)],
    "1": [(1, 0), (1, 1), (1, 2)],
    "2": [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2), (1, 2)],
    "3": [(0, 0), (1, 0), (1, 1), (0, 1), (1, 2), (0, 2)],
    "4": [(0, 0), (0, 1), (1, 1), (1, 0), (1, 2)],
    "5": [(1, 0), (0, 0), (0, 1), (1, 1), (1, 2), (0, 2)],
    "6": [(0, 0), (0, 1), (0, 2), (1, 2), (1, 1), (0, 1)],
    "7": [(0, 0), (1, 0), (1, 1), (1, 2)],
    "8": [(0, 0), (1, 0), (1, 1), (0, 1), (0, 2), (1, 2), (0, 0)],
    "9": [(1, 1), (0, 1), (0, 0), (1, 0), (1, 1), (1, 2), (0, 2)],
}


def _hand_digit(draw: ImageDraw.ImageDraw, x: int, y: int, ch: str, h: int, rng: random.Random, ink=(20, 20, 60)) -> int:
    """Draw one handwritten-style figure from a seven-segment skeleton with jitter."""
    w = int(h * 0.55)
    for (sx, sy) in DIGIT_SEGMENTS[ch]:
        x0 = x + sx * w + rng.randint(-2, 2)
        y0 = y + sy * (h // 2) + rng.randint(-2, 2)
        draw.line([(x0, y0), (x0 + rng.randint(-2, 2), y0 + rng.randint(-2, 2))], fill=ink, width=max(2, h // 8))
        if sx == 1 or sy in (0, 2):
            pass
    # Connect the joints so the skeleton reads as a written figure
    for (sx, sy) in DIGIT_SEGMENTS[ch]:
        x0 = x + sx * w
        y0 = y + sy * (h // 2)
        draw.ellipse([x0 - 3, y0 - 3, x0 + 3, y0 + 3], fill=ink)
    return w


def _hand_number(draw, x, y, text, h, rng, ink=(20, 20, 60)):
    cx = x
    for ch in text:
        cx += _hand_digit(draw, cx, y, ch, h, rng, ink) + max(4, h // 4)


def render_sheet(seed: int, width: int = 900, height: int = 1240) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", (width, height), (rng.randint(238, 250), rng.randint(236, 248), rng.randint(226, 240)))
    draw = ImageDraw.Draw(img)

    # Capture background: a table edge and a shadow band, as a phone photo has
    edge = rng.randint(0, 60)
    if edge:
        draw.rectangle([0, 0, width, edge], fill=(rng.randint(150, 190), rng.randint(130, 170), rng.randint(105, 140)))
    shade = rng.randint(-14, 6)
    # Soft horizontal shading bands (cheap but effective low-frequency variation)
    for band in range(3):
        top = rng.randint(0, height - 120)
        draw.rectangle([0, top, width, top + rng.randint(30, 110)],
                       fill=(max(0, 240 + shade - band * 6), max(0, 238 + shade - band * 6), max(0, 228 + shade - band * 6)))

    # Paper with its own skew and inset
    skew = rng.uniform(-0.7, 0.7)
    draw.rectangle([40, 40, width - 40, height - 40], fill=(250, 249, 244), outline=(120, 120, 120))

    # Header block, height and wording vary by polling unit
    hdr_h = rng.randint(112, 140)
    draw.rectangle([70, 70, width - 70, 70 + hdr_h], outline=(30, 30, 30), width=2)
    draw.text((90, 84), "INDEPENDENT NATIONAL ELECTORAL COMMISSION", fill=(20, 20, 20))
    draw.text((90, 106), "FORM EC8A - POLLING UNIT RESULT SHEET", fill=(20, 20, 20))
    draw.text((90, 128), f"STATE {seed % 37:02d}  LGA {seed % 21:02d}  WARD {seed % 13:02d}  PU {seed % 400:03d}",
              fill=(20, 20, 20))
    draw.text((90, 150), f"REG. AREA {seed:04d}-{(seed * 7) % 999:03d}", fill=(20, 20, 20))

    # Totals box
    tot_top = 70 + hdr_h + rng.randint(8, 26)
    draw.rectangle([70, tot_top, width - 70, tot_top + 132], outline=(30, 30, 30), width=2)
    accredited = 380 + seed % 120
    total_valid = accredited - rng.randint(0, 12)
    rejected = rng.randint(0, 9)
    total_cast = total_valid + rejected
    labels = [
        ("ACCREDITED VOTERS", accredited),
        ("TOTAL VALID VOTES", total_valid),
        ("REJECTED BALLOTS", rejected),
        ("TOTAL VOTES CAST", total_cast),
    ]
    for i, (label, value) in enumerate(labels):
        y = tot_top + 12 + i * 30
        draw.text((90, y), label, fill=(15, 15, 15))
        _hand_number(draw, 430 + rng.randint(-6, 6), y - 4, str(value), 24, rng)

    # Party table
    top = tot_top + 146
    row_h = rng.randint(54, 68)
    draw.rectangle([70, top, width - 70, top + 26], fill=(228, 225, 212), outline=(30, 30, 30))
    draw.text((90, top + 6), "PARTY", fill=(15, 15, 15))
    draw.text((330, top + 6), "VOTES IN FIGURES", fill=(15, 15, 15))
    draw.text((624, top + 6), "VOTES IN WORDS", fill=(15, 15, 15))
    remaining = total_valid
    parties = PARTIES[: rng.choice([10, 10, 10, 9])]
    for i, party in enumerate(parties):
        y = top + 26 + i * row_h
        draw.rectangle([70, y, width - 70, y + row_h], outline=(90, 90, 90))
        draw.text((90, y + row_h // 2 - 6), party, fill=(15, 15, 15))
        votes = 0 if i == len(parties) - 1 else rng.randint(0, max(1, remaining // 3))
        remaining -= votes
        _hand_number(draw, 340, y + 8, str(votes), 26, rng)
        draw.text((624, y + row_h // 2 - 6), f"{votes} ({party})", fill=(10, 10, 60))

    # Signature and stamp, placed by hand, different every sheet
    sig_y = height - rng.randint(90, 130)
    draw.line([70, sig_y, width - 70, sig_y], fill=(30, 30, 30), width=2)
    draw.text((90, sig_y + 8), "PRESIDING OFFICER SIGNATURE", fill=(60, 60, 60))
    points = [(300 + i * 6, sig_y - 18 + rng.randint(-8, 8)) for i in range(28)]
    draw.line(points, fill=(20, 20, 90), width=2)
    sx = rng.randint(width - 330, width - 200)
    sy = rng.randint(height - 300, height - 200)
    r = rng.randint(56, 84)
    ink = rng.choice([(120, 30, 30), (30, 30, 120), (30, 90, 40)])
    draw.ellipse([sx, sy, sx + 2 * r, sy + r], outline=ink, width=4)
    draw.text((sx + 24, sy + r // 2 - 6), f"INEC {seed % 97:02d}", fill=ink)

    img = img.rotate(skew, resample=Image.BICUBIC, fillcolor=(180, 172, 158))
    img.layout = {"table_top": top, "row_h": row_h, "parties": parties}

    # Ink speckle and capture noise
    px = img.load()
    for _ in range((width * height) // 700):
        x, y = rng.randrange(width), rng.randrange(height)
        r0, g0, b0 = px[x, y]
        delta = rng.randint(-10, 10)
        px[x, y] = (max(0, min(255, r0 + delta)), max(0, min(255, g0 + delta)), max(0, min(255, b0 + delta)))
    return img


def to_jpeg(img: Image.Image, quality: int = 88) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def with_exif(seed: int) -> bytes:
    """Original capture carrying camera metadata, as a phone photo would."""
    img = render_sheet(seed)
    exif = Image.Exif()
    exif[0x010F] = "Xiaomi"                      # Make
    exif[0x0110] = "M2007J20CG"                  # Model
    exif[0x0131] = "MIUI Camera 4.2"             # Software
    exif[0x0132] = "2026:11:18 14:07:33"         # DateTime
    exif[0x9003] = "2026:11:18 14:07:33"         # DateTimeOriginal
    exif[0x9004] = "2026:11:18 14:07:33"         # DateTimeDigitized
    exif[0x829A] = (1, 120)                      # ExposureTime
    exif[0x8827] = 200                           # ISO
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92, exif=exif)
    return buf.getvalue()


def variants(seed: int = 41) -> dict[str, bytes]:
    """Altered images derived from one sheet, each a separate file.

    Every entry is a distinct byte sequence derived from the same sheet, which
    is what a recompressed, rescaled, re-photographed or resubmitted copy looks
    like to the ingester.
    """
    base = render_sheet(seed)
    out: dict[str, bytes] = {}
    out["recompress_q35"] = to_jpeg(base, 35)
    out["recompress_q60"] = to_jpeg(base, 60)
    out["recompress_q75"] = to_jpeg(base, 75)
    out["rescale_0.5"] = to_jpeg(base.resize((base.width // 2, base.height // 2), Image.LANCZOS), 80)
    out["rescale_0.75"] = to_jpeg(base.resize((int(base.width * 0.75), int(base.height * 0.75)), Image.LANCZOS), 80)
    out["rescale_1.8"] = to_jpeg(base.resize((int(base.width * 1.8), int(base.height * 1.8)), Image.LANCZOS), 80)
    out["rotate_1.5deg"] = to_jpeg(base.rotate(1.5, resample=Image.BICUBIC, fillcolor=(247, 245, 238)), 85)
    out["rotate_-2deg"] = to_jpeg(base.rotate(-2.0, resample=Image.BICUBIC, fillcolor=(247, 245, 238)), 85)
    out["brightness_1.12"] = to_jpeg(base.point(lambda v: min(255, int(v * 1.12))), 82)
    out["contrast_0.88"] = to_jpeg(base.point(lambda v: max(0, min(255, int(128 + (v - 128) * 0.88)))), 82)
    out["png_container"] = to_png(base)
    out["strip_metadata"] = to_jpeg(base, 85)
    # A local edit: one figure in one row is repainted, the rest is untouched.
    spliced = base.copy()
    d = ImageDraw.Draw(spliced)
    row_h = base.layout["row_h"]
    y = base.layout["table_top"] + 26 + 3 * row_h
    d.rectangle([330, y + 2, 520, y + row_h - 2], fill=(250, 249, 244))
    d.text((340, y + 20), "999", fill=(10, 10, 60))
    out["spliced_one_row"] = to_jpeg(spliced, 88)
    return out


def distinct_sheets(seeds: list[int]) -> dict[int, bytes]:
    return {s: with_exif(s) for s in seeds}
