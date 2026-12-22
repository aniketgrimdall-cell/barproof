"""Run locally with uv run python app.py or use the CLI."""

import argparse
import base64
import json
from hashlib import sha256
from pathlib import Path

from flask import Flask, abort, request
from pydantic import ValidationError

from audit import Review, Transcript, compare, decode, detect, png
from blind import sheet
from nebius import MODEL, key, read_chart

ROOT = Path(__file__).parent
SAMPLES = ("revenue", "visitors", "delivery", "orders")
app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=9 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost", "::1"]
)


@app.before_request
def local_only():
    if request.method == "POST" and (
        request.headers.get("X-BarProof") != "1"
        or request.headers.get("Origin") not in (None, request.host_url.rstrip("/"))
    ):
        abort(403)


@app.after_request
def secure(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/status")
def status():
    return {"ready": bool(key()), "model": MODEL}


@app.get("/benchmark")
def benchmark():
    return json.loads((ROOT / "docs/benchmark.json").read_text())


def analyze(data, mode, labels=None, *, image=None):
    im = image or decode(data)
    geometry = detect(im)
    result = {**geometry, "digest": sha256(data).hexdigest()}
    if mode == "measure":
        return result
    trace: dict
    if mode == "live":
        reading, trace = read_chart(im, geometry)
    else:
        reading = Transcript.model_validate_json(labels or "")
        trace = {"source": "Manual" if mode == "manual" else "Example labels"}
    result.update(reading=reading.model_dump(), trace=trace)
    if trace.get("agreed") is False:
        result["review"] = (
            "Full chart and isolated labels disagree. Compare the source with this second reading: "
            + ", ".join(
                "?" if v is None else str(v)
                for v in trace["blind"]["transcript"]["values"]
            )
            + "."
        )
        return result
    try:
        result.update(compare(geometry, reading))
    except Review as err:
        result["review"] = str(err)
    return result


@app.post("/audit")
def audit():
    mode = request.form.get("mode")
    sample = request.form.get("sample")
    if mode not in ("manual", "live", "example", "measure"):
        abort(400)
    labels = request.form.get("labels")
    if sample in SAMPLES:
        path = ROOT / "examples" / f"{sample}.png"
        data = path.read_bytes()
        if mode == "example":
            labels = path.with_suffix(".json").read_bytes()
    elif "chart" in request.files and mode != "example":
        data = request.files["chart"].read()
    else:
        abort(400)
    try:
        im = decode(data)
        result = analyze(data, mode, labels, image=im)
        result["sheet"] = (
            "data:image/png;base64," + base64.b64encode(png(sheet(im, result))).decode()
        )
        result["image"] = "data:image/png;base64," + base64.b64encode(png(im)).decode()
        return result
    except ValidationError:
        return {"error": "Check each label, value, unit and baseline."}, 422
    except Review as e:
        return {"error": str(e)}, 422


def main():
    parser = argparse.ArgumentParser(description="BarProof • chart inspector")
    parser.add_argument("chart", type=Path, nargs="?")
    parser.add_argument(
        "--labels", type=Path, help="JSON transcript for an offline audit"
    )
    parser.add_argument(
        "--live", action="store_true", help="Send the chart to Nebius Token Factory"
    )
    parser.add_argument("--port", type=int, default=7416)
    args = parser.parse_args()
    if args.chart is None:
        if args.live or args.labels:
            parser.error("Supply a chart path.")
        app.run(host="127.0.0.1", port=args.port)
        return
    if bool(args.labels) == args.live:
        parser.error("Specify exactly one of --labels FILE or --live.")
    try:
        result = analyze(
            args.chart.read_bytes(),
            "live" if args.live else "manual",
            args.labels.read_bytes() if args.labels else None,
        )
    except (Review, OSError) as e:
        parser.error(str(e))
    print(json.dumps(result, indent=2))
    if result.get("review"):
        raise SystemExit(2)
    if result["truncated"] or any(row["flag"] for row in result["rows"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
