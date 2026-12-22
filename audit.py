"""Separate what the ink shows from what the numbers say."""

import itertools
from io import BytesIO
from statistics import median
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field


class Review(ValueError):
    """An input needs a human decision."""


class Mark(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    value: float = Field(gt=0, le=1e15, ge=1e-9, allow_inf_nan=False)


class Transcript(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(max_length=160)
    unit: str = Field(max_length=40)
    baseline: float | None = Field(ge=0, le=1e15, allow_inf_nan=False)
    layout: Literal["vertical", "horizontal", "unsupported"]
    marks: list[Mark] = Field(max_length=20)


def decode(data: bytes):
    try:
        im = Image.open(BytesIO(data), formats=["PNG", "JPEG", "WEBP"])
        if (
            im.width * im.height > 10_000_000
            or min(im.size) < 100
            or max(im.size) > 6000
        ):
            raise Review(
                "Use an image at least 100 px per side, up to 10 MP and 6000 px per side."
            )
        im = ImageOps.exif_transpose(im).convert("RGBA")
        base = Image.new("RGB", im.size, "white")
        base.paste(im, mask=im.getchannel("A"))
        base.thumbnail((2000, 2000))
        return base
    except (Image.DecompressionBombError, OSError, SyntaxError) as e:
        raise Review("Choose a valid PNG, JPEG or WebP image.") from e


def png(im):
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def detect(im):
    """Find filled rectangles sharing an edge and a thickness, without any OCR."""
    a = np.asarray(im)
    h, w = a.shape[:2]
    border = np.concatenate(
        (a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, 0], a[:, -1])
    )
    bg = np.median(border, axis=0).astype(np.int16)
    contrast = np.max(np.abs(a.astype(np.int16) - bg), axis=2)
    groups = {}
    for level in (58, 105, 35):
        mask = (contrast >= level).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        stats = cv2.connectedComponentsWithStats(mask)[2]
        boxes = []
        for x, y, b, c, area in stats[1:].tolist():
            if (
                b < max(8, w * 0.012)
                or c < max(8, h * 0.012)
                or area < w * h * 0.0016
                or area < b * c * 0.89
            ):
                continue
            if b > w * 0.92 or c > h * 0.92:
                continue
            boxes.append((x, y, b, c))
        if len(boxes) > 160:
            continue
        for hor in (False, True):
            edge = lambda r, hor=hor: r[0] if hor else r[1] + r[3]
            thickness = lambda r, hor=hor: r[3] if hor else r[2]
            for anchor in boxes:
                group = sorted(
                    [
                        r
                        for r in boxes
                        if abs(edge(r) - edge(anchor))
                        <= max(3, 0.004 * (w if hor else h))
                        and abs(thickness(r) - thickness(anchor))
                        <= max(3, 0.15 * thickness(anchor))
                    ],
                    key=lambda r: r[int(hor)],
                )
                if not 3 <= len(group) <= 20:
                    continue
                if any(
                    left[int(hor)] + thickness(left) > right[int(hor)]
                    for left, right in itertools.pairwise(group)
                ):
                    continue
                score = sum(b * c for x, y, b, c in group) * (0.9 if level == 35 else 1)
                groups[(hor, tuple(group))] = score
    if not groups:
        raise Review(
            "No clear series found. Crop to 3–20 solid bars of equal width on a plain background."
        )
    hor, boxes = max(groups, key=lambda k: groups[k])
    return {
        "layout": "horizontal" if hor else "vertical",
        "boxes": boxes,
        "width": w,
        "height": h,
    }


def compare(geometry, reading: Transcript):
    marks = reading.marks
    boxes = geometry["boxes"]
    if geometry["layout"] != reading.layout or len(marks) != len(boxes):
        raise Review(
            "Bar count or orientation disagrees with the reading. Check the image and labels."
        )
    base = reading.baseline
    if base is None or any(m.value <= base for m in marks):
        raise Review(
            "Confirm a visible linear baseline below every printed value before measuring."
        )
    lengths = [r[2] if reading.layout == "horizontal" else r[3] for r in boxes]
    spans = [m.value - base for m in marks]
    ratios = [v / n for v, n in zip(lengths, spans)]
    scale = median(ratios)

    def fits(i, s):
        return abs(lengths[i] - s * spans[i]) <= 2 + 0.04 * s * spans[i]

    peers = [i for i in range(len(marks)) if fits(i, scale)]
    if len(peers) * 2 <= len(marks):
        raise Review(
            "No majority agrees on one scale. Check the baseline, printed values and bar order."
        )
    scale = median(ratios[i] for i in peers)
    rows = []
    for i, (mark, size, span) in enumerate(zip(marks, lengths, spans)):
        expected = scale * span
        rows.append(
            {
                **mark.model_dump(),
                "px": size,
                "expected": round(expected, 3),
                "implied": round(base + size / scale, 9),
                "error": round(100 * (size / expected - 1), 2),
                "flag": not fits(i, scale),
            }
        )
    if sum(not r["flag"] for r in rows) * 2 <= len(rows):
        raise Review("Unstable reference scale.")
    return {
        **geometry,
        "reading": reading.model_dump(),
        "rows": rows,
        "scale": scale,
        "truncated": base != 0,
        "tolerance": "2 px + 4% of expected length",
    }
