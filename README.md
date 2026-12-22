# BarProof

**The tallest bar says May. The numbers say June.** BarProof checks the final artwork of a chart before an editor hits publish.

The chart in this example has the correct label on every bar. A transcription alone would pass it. Five columns imply a scale of six pixels per thousand dollars. May's $40k column measures 360 pixels instead of 240. That extra 120 pixels changes which month looks best.

![BarProof marks the extra third of the May column with coral stripes and shows the measured and expected heights](docs/inspector.png)

## Try it in a minute

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. Run these commands from a terminal. The lockfile targets Python 3.12 or newer.

```sh
git clone https://github.com/aniketgrimdall-cell/barproof.git
cd barproof
uv run --locked python app.py
```

Open [the local inspector](http://127.0.0.1:7416). Windows, macOS and Linux can use the same command. Tested on Windows. The app binds to loopback. No frontend build or account is required for local examples.

1. Switch **Original → Overlay → Rebuilt**. The last view draws bars from zero using the printed numbers. It is a proposal for review.
2. Choose **Isolate labels**. All six numbers are legible even when the bar lengths are hidden.
3. Try a counterexample. Under **Edit labels**, change May from 40 to 60 and recalculate. The discrepancy disappears without changing a pixel of the source. Only the underlying spreadsheet can tell you which version is right.
4. Try the library chart for a horizontal discrepancy, delivery rates for a truncated axis or shipped orders for a clean control.
5. Upload, paste or drop a PNG, JPEG or WebP. Choose local entry or a live model reading. Export a JSON audit, copy the review note or save a rebuilt PNG.

## Live vision on Nebius

**Verification status** — The HTTP contract is tested with mocked responses. A live result is pending Token Factory account activation. The bundled examples use authored JSON labels and fresh pixel measurements, never simulated model output.

Get a [Nebius Token Factory API key](https://docs.tokenfactory.nebius.com/quickstart). Place it in a file named `.env` alongside `app.py` as `NEBIUS_API_KEY=your-key`, or set that environment variable before launch. Keep the key private. The browser never receives it. Click **Read with Nemotron** and confirm. A key loaded indicator only means that a key is present.

The project uses [NVIDIA Nemotron 3.5 Super VL](https://nebius.com/models/nvidia/Nemotron-3.5-Super-VL). The exact API model ID is `nvidia/Nemotron-3.5-Super-VL`. [nebius.py](nebius.py) posts to `https://api.tokenfactory.nebius.com/v1/chat/completions` directly. No model router or alternate inference service is used.

- First request — Read chart semantics, orientation, origin, displayed unit and ordered category/value pairs.
- Second request — [blind.py](blind.py) makes a sheet of bar-end crops from local pixel measurements. A fresh request reads the numbers alone, with no chart context or first answer. If the two numeric sequences differ, the automatic verdict stops. Both readings use the same model and may share errors.
- Local check — [audit.py](audit.py) finds rectangles without using the transcript. It requires matching orientation and count, a known origin and majority support for a common scale. The verdict is computed in Python.
- Evidence — The JSON includes input SHA-256, normalized dimensions and boxes, readings, scale and residuals. Successful live reads also include model, timing, service response IDs and reported usage. A manual edit creates a new manual result. Export first to keep the earlier record.

Only live mode sends images off-device. It can use credits for up to two calls per chart. Use images you are allowed to share. The server normalizes the image to RGB and resizes to at most 2,000 pixels per side. Coordinates refer to that image. Local runs do not write uploads to the project directory.

## CLI for a publishing pipeline

```sh
uv run python app.py examples/orders.png --labels examples/orders.json
uv run python app.py examples/revenue.png --labels examples/revenue.json
uv run python app.py examples/revenue.png --live
```

The first example exits 0. The second prints the discrepancy and exits 1. The third requires a key. Codes are **0** for consistent lengths on a zero baseline, **1** for a mismatch or truncation, and **2** for incomplete evidence, invalid input or provider failure. Reports go to stdout. See [the sample transcript](examples/revenue.json) for the input format.

## How to interpret the measurement

For each bar, divide its measured pixel length by the printed value minus the baseline. Use the median of those ratios, take the bars that agree with that initial scale, then estimate the median again on those bars. Require a strict majority at both stages. A mismatch means the absolute residual exceeds 2 px plus 4% of expected length. The fixed margin absorbs edge rounding. The relative margin is a review policy, not a statistical confidence interval. Truncation is reported independently.

Use one linear series of 3–20 uniformly thick, positive, solid bars with a common edge on a plain background. Live reading expects numbers outside the tips and a printed origin. Crop tightly. Use a PNG, JPEG or WebP up to 8 MiB, 10 megapixels and 6,000 pixels per side, at least 100 pixels per side.

Unsupported layouts include stacked or grouped series, negative values, broken axes, perspective and gradients. Missing bars or decorative rectangles may confuse segmentation. A uniformly wrong scale, distorted majority, wrong baseline, rounding or a repeated transcription error may evade the check or cause a false alarm. The checker cannot prove source accuracy, intent or fraud.

## Reproduce the results

| Check | Evidence | Scope |
| --- | --- | --- |
| 160 / 160 | [Seeded chart generator](benchmark.py) · [results](docs/benchmark.json) | 80 clean, 80 with one altered bar. Exact set of flags, with known values. |
| 32 / 32 | [Matplotlib renderer](validate_plots.py) · [results](docs/matplotlib.json) | A second drawing library. Two directions, two backgrounds, two resolutions, two formats and two conditions. Known values. |
| Live OCR | [evaluate.py](evaluate.py) | Separate opt-in test with four held examples. No live accuracy claim yet. |

```sh
uv run --locked pytest -q --cov=app --cov=audit --cov=blind --cov=nebius
uv run --locked python benchmark.py
uv run --locked --group validation python validate_plots.py
uv run --locked ruff check .
uv run --locked --group validation ty check app.py audit.py blind.py nebius.py benchmark.py evaluate.py validate_plots.py
```

With a key, run `uv run python evaluate.py --live` to compare full readings, isolated values and predicted flags to the four fixtures. It makes up to eight billable requests and writes reports under ignored `artifacts/live/`. Review units and titles manually. The four charts are development examples, not a real-world evaluation. No external API calls occur in the regular test suite.

## Project

Built for the Nebius AI Builder Hackathon under Aniket Varshney's direction with substantial AI assistance from Codex in ideation, implementation, testing and documentation. All chart examples contain invented data. The editorial problem is documented in [The CPA Journal’s review of chart errors](https://www.cpajournal.com/2025/09/10/the-danger-of-bad-charts/).

[MIT](LICENSE) for project code and original examples. The included DM Sans typeface is distributed under the [SIL Open Font License](static/FONT-LICENSE.txt). Third-party packages have their own licenses.
