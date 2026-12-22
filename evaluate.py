"""Opt-in end-to-end checks against a human-authored manifest."""

import json
import sys
from pathlib import Path

from app import ROOT, SAMPLES, analyze
from audit import Review, Transcript
from nebius import key


def evaluate(name):
    path = ROOT / "examples" / f"{name}.png"
    data = path.read_bytes()
    reference = Transcript.model_validate_json(path.with_suffix(".json").read_bytes())
    report = analyze(data, "live")
    predicted = Transcript.model_validate(report["reading"])
    names = [r.name.casefold() for r in predicted.marks]
    report["checks"] = {
        "names": names == [r.name.casefold() for r in reference.marks],
        "numbers": [r.value for r in predicted.marks]
        == [r.value for r in reference.marks],
        "baseline": predicted.baseline == reference.baseline,
        "direction": predicted.layout == reference.layout,
        "blind_agreement": report["trace"].get("agreed", False),
        "flags": [i for i, r in enumerate(report.get("rows", [])) if r["flag"]]
        == {"visitors": [2], "revenue": [4]}.get(name, []),
        "baseline_warning": report.get("truncated") == (name == "delivery"),
        "verdict": "review" not in report,
    }
    return report


def main():
    if sys.argv[1:] != ["--live"] or not key():
        raise SystemExit(
            "Requires NEBIUS_API_KEY and --live. Sends up to eight requests using credits."
        )
    out = Path("artifacts/live")
    out.mkdir(exist_ok=True, parents=True)
    passed = 0
    for name in SAMPLES:
        try:
            report = evaluate(name)
        except Review as exc:
            raise SystemExit(str(exc)) from exc
        (out / f"{name}.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        print(name, report["checks"])
        passed += int(all(report["checks"].values()))
    print(f"{passed}/{len(SAMPLES)} passed")
    return int(passed != len(SAMPLES))


if __name__ == "__main__":
    sys.exit(main())
