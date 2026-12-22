"""Deterministic synthetic regression set, with a known transcript (no OCR)."""

import json
import random
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from audit import Review, Transcript, compare, decode, detect


def trial(i):
    rng = random.Random(13041 + i)
    hor = i % 2
    clean = (i // 2) % 2 == 0
    jpeg = (i // 4) % 2
    dark = (i // 8) % 2
    n = rng.randint(4, 10)
    values = rng.sample(range(25, 90), n)
    bad = None if clean else rng.randrange(n)
    factor = rng.choice([0.45, 0.7, 0.85, 1.15, 1.35, 1.5])
    s = rng.uniform(2.2, 4)
    im = Image.new("RGB", (900, 660), "#192037" if dark else "white")
    d = ImageDraw.Draw(im)
    color = rng.choice(["#396fec", "#e15b33", "#2aada0", "#974bd9"])
    for j, v in enumerate(values):
        length = round(v * s * (factor if bad == j else 1))
        if hor:
            x = 40
            y = 40 + j * 60
            box = (x, y, x + length - 1, y + 32)
            point = (x + length + 10, y + 8)
        else:
            x = 45 + j * 85
            y = 599
            box = (x, y - length + 1, x + 48, y)
            point = (x + 10, y - length - 22)
        d.rectangle(box, color)
        d.text(point, str(v), fill="white" if dark else "black", font_size=15)
    buf = BytesIO()
    im.save(buf, "JPEG" if jpeg else "PNG", quality=84)
    reading = Transcript(
        title="test",
        unit="",
        layout="horizontal" if hor else "vertical",
        baseline=0,
        marks=[{"name": str(j), "value": v} for j, v in enumerate(values)],
    )
    target = [] if bad is None else [bad]
    try:
        report = compare(detect(decode(buf.getvalue())), reading)
        flags = [k for k, row in enumerate(report["rows"]) if row["flag"]]
        correct = flags == target
        abstained = False
    except Review:
        correct = False
        abstained = True
    return (
        ("Horizontal" if hor else "Vertical") + (" · JPEG" if jpeg else " · PNG"),
        clean,
        correct,
        abstained,
    )


def run(n=160):
    groups = {}
    failures = []
    for i in range(n):
        name, clean, correct, abstained = trial(i)
        group = groups.setdefault(
            name, {"clean": 0, "distorted": 0, "total": 0, "abstained": 0}
        )
        group["total"] += 1
        group["clean" if clean else "distorted"] += int(correct)
        group["abstained"] += int(abstained)
        if not correct:
            failures.append(i)
    return {
        "cases": n,
        "passed": n - len(failures),
        "failed_ids": failures,
        "groups": groups,
    }


if __name__ == "__main__":
    result = run()
    print(result)
    Path("docs/benchmark.json").write_text(json.dumps(result, indent=2))
