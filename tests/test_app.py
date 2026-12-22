import io
import json
import sys
from unittest.mock import MagicMock

import httpx
import pytest
from PIL import Image

import app
import nebius
from audit import Review, decode, detect, png
from benchmark import run
from evaluate import evaluate

ROOT = app.ROOT
client = app.app.test_client()
hdr = {"X-BarProof": "1"}


def post(**kwargs):
    return client.post("/audit", headers=hdr, data=kwargs)


@pytest.mark.parametrize(
    ("sample", "flagged"),
    [("revenue", ["May"]), ("visitors", ["Central"]), ("orders", []), ("delivery", [])],
)
def test_examples(sample, flagged):
    result = post(mode="example", sample=sample).get_json()
    assert [row["name"] for row in result["rows"] if row["flag"]] == flagged
    assert result["truncated"] == (sample == "delivery")
    assert result["sheet"].startswith("data:image/png")
    if sample == "revenue":
        row = result["rows"][4]
        assert (row["px"], row["expected"], row["implied"], row["error"]) == (
            360,
            240,
            60,
            50,
        )


def test_offline():
    assert client.get("/").status_code == 200
    assert "model" in client.get("/status").json
    assert client.get("/benchmark").json["cases"] == 160
    assert run(16)["passed"] == 16
    assert (
        post(
            mode="measure",
            chart=(io.BytesIO((ROOT / "examples/orders.png").read_bytes()), "a.png"),
        ).json["layout"]
        == "vertical"
    )
    assert post(mode="manual", sample="orders", labels="{}").status_code == 422


def test_checks():
    assert client.post("/audit").status_code == 403
    assert (
        client.post(
            "/audit", headers={**hdr, "Origin": "https://example.org"}
        ).status_code
        == 403
    )
    assert post(mode="other").status_code == 400
    assert post(sample="../.env", mode="example").status_code == 400
    with pytest.raises(Review):
        decode(b"non-image")
    with pytest.raises(Review):
        decode(png(Image.new("RGB", (90, 90))))
    with pytest.raises(Review):
        detect(Image.new("RGB", (250, 250)))


@pytest.mark.parametrize("change", ["direction", "count", "baseline", "scale"])
def test_abstains(change):
    obj = json.loads((ROOT / "examples/revenue.json").read_text())
    if change == "direction":
        obj["layout"] = "horizontal"
    if change == "count":
        obj["marks"].pop()
    if change == "baseline":
        obj["baseline"] = None
    if change == "scale":
        for i, r in enumerate(obj["marks"]):
            r["value"] = 10**i
    result = post(mode="manual", sample="revenue", labels=json.dumps(obj)).json
    assert "review" in result and "rows" not in result


def response(value):
    r = MagicMock()
    r.json.return_value = {
        "id": "test",
        "choices": [
            {"message": {"content": "```json\n" + json.dumps(value) + "\n```"}}
        ],
    }
    return r


@pytest.mark.parametrize("conflict", [True, False])
def test_contract(monkeypatch, conflict):
    transcript = json.loads((ROOT / "examples/revenue.json").read_text())
    nums = [r["value"] for r in transcript["marks"]]
    if conflict:
        nums[4] = 60
    send = MagicMock(side_effect=[response(transcript), response({"values": nums})])
    monkeypatch.setenv("NEBIUS_API_KEY", "test-token")
    monkeypatch.setattr(nebius.httpx, "post", send)
    result = evaluate("revenue")
    assert ("review" in result) == conflict
    assert ("rows" in result) != conflict
    assert all(result["checks"].values()) != conflict
    assert "test-token" not in json.dumps(result)
    images = []
    for call in send.call_args_list:
        assert call.args[0] == "https://api.tokenfactory.nebius.com/v1/chat/completions"
        body = call.kwargs["json"]
        assert body["model"] == "nvidia/Nemotron-3.5-Super-VL"
        images.append(body["messages"][0]["content"][1]["image_url"]["url"])
    assert len(set(images)) == 2 and all(
        i.startswith("data:image/png;base64,") for i in images
    )


def test_api_errors(monkeypatch):
    monkeypatch.setattr(nebius, "key", lambda: "")
    assert post(mode="live", sample="orders").status_code == 422
    monkeypatch.setattr(nebius, "key", lambda: "hidden")
    for problem in [
        httpx.ReadTimeout("timeout"),
        response({"wrong": 1}),
        httpx.HTTPStatusError(
            "denied",
            request=httpx.Request("POST", nebius.ENDPOINT),
            response=httpx.Response(401),
        ),
    ]:
        monkeypatch.setattr(nebius.httpx, "post", MagicMock(side_effect=[problem]))
        result = post(mode="live", sample="orders")
        assert result.status_code == 422 and "hidden" not in result.json["error"]


@pytest.mark.parametrize(
    ("name", "code"), [("orders", 0), ("revenue", 1), ("delivery", 1)]
)
def test_cli(monkeypatch, name, code):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.py",
            str(ROOT / f"examples/{name}.png"),
            "--labels",
            str(ROOT / f"examples/{name}.json"),
        ],
    )
    if code:
        with pytest.raises(SystemExit) as e:
            app.main()
        assert e.value.code == code
    else:
        app.main()
