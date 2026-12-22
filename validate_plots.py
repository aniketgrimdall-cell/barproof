"""Test the measurement pipeline on a second renderer. Requires --group validation."""

import io
import json
from pathlib import Path

from matplotlib.figure import Figure

from audit import Review, Transcript, compare, decode, detect


def test_matrix():
    cases = []
    for direction in ("horizontal", "vertical"):
        for theme in ("white", "dark"):
            for resolution in (90, 160):
                for ftype in ("png", "jpeg"):
                    for altered in (True, False):
                        expected = [18, 32, 21, 47, 40, 29]
                        drawn = expected.copy()
                        if altered:
                            drawn[4] = 56
                        names = ["A", "B", "C", "D", "E", "F"]
                        background = "white" if theme == "white" else "#253047"
                        foreground = "#17263c" if theme == "white" else "white"
                        fig = Figure(figsize=(8, 5), facecolor=background)
                        ax = fig.subplots()
                        ax.set_facecolor(background)
                        ax.set_axisbelow(True)
                        vertical = direction == "vertical"
                        ax.grid(
                            axis="y" if vertical else "x", color="#a5afbf", alpha=0.36
                        )
                        for spine in ax.spines.values():
                            spine.set_color(foreground)
                        draw = ax.bar if vertical else ax.barh
                        bars = draw(names, drawn, color="#4285e4")
                        if not vertical:
                            ax.invert_yaxis()
                        ax.bar_label(
                            bars,
                            labels=list(map(str, expected)),
                            padding=3,
                            color=foreground,
                        )
                        ax.tick_params(colors=foreground)
                        ax.set_title("Shipments per route", color=foreground)
                        (ax.set_ylim if vertical else ax.set_xlim)(0, 65)
                        image = io.BytesIO()
                        fig.savefig(image, dpi=resolution, format=ftype)
                        fig.clear()
                        transcript = Transcript.model_validate(
                            {
                                "title": "Shipments per route",
                                "unit": "",
                                "baseline": 0,
                                "layout": direction,
                                "marks": [
                                    {"name": k, "value": v}
                                    for k, v in zip(names, expected)
                                ],
                            }
                        )
                        row = {
                            "layout": direction,
                            "theme": theme,
                            "dpi": resolution,
                            "format": ftype,
                            "altered": altered,
                        }
                        try:
                            result = compare(
                                detect(decode(image.getvalue())), transcript
                            )
                            row["flags"] = [
                                i for i, r in enumerate(result["rows"]) if r["flag"]
                            ]
                            row["passed"] = row["flags"] == ([4] if altered else [])
                        except Review as e:
                            row.update(passed=False, reason=str(e))
                        cases.append(row)
    return cases


if __name__ == "__main__":
    cases = test_matrix()
    print(sum(row["passed"] for row in cases), "/", len(cases))
    for row in cases:
        if not row["passed"]:
            print(row)
    Path("docs/matplotlib.json").write_text(json.dumps(cases, indent=2))
