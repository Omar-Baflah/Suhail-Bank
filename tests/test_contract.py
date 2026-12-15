import json
from zipfile import ZipFile

import pytest
import yaml
from bridge import dispatch

from app import ground, route
from app.build import ROOT, build
from scripts.package import OUTPUT, inputs


@pytest.mark.parametrize(
    "payload",
    [
        '{"dataset":"complaints","dataset":"transactions"}',
        '{"filters":{"region":["Tabuk"],"region":[]}}',
        "[]",
        "null",
        "x" * 5000,
    ],
)
def test_bad_request(payload):
    assert (
        dispatch("aggregate", {"payload": payload})["error"]["code"]
        == "INVALID_REQUEST"
    )


def test_no_invented_region():
    proposal = json.dumps(
        {
            "action": "aggregate",
            "params": {
                "dataset": "complaints",
                "operation": "count",
                "filters": {"region": ["Tabuk"]},
            },
        }
    )
    assert route.main("Count complaints", proposal)["action"] == "clarify"
    assert (
        route.main("Count complaints in Tabuk and Najran", proposal)["action"]
        == "clarify"
    )


def test_reject_unsupported_figure_and_citation():
    for answer, sources in [("Fee 20%", [1]), ("Fee 3%", [2])]:
        r = ground.main(
            "[terms.pdf p.1]\nFee 3%",
            json.dumps({"answer": answer, "sources": sources}),
            "en",
        )
        assert "Insufficient" in r["answer"]


def test_graph():
    doc = yaml.safe_load((ROOT / "suhail.yml").read_text("utf8"))
    assert doc == build("")
    graph = doc["workflow"]["graph"]
    ids = {n["id"] for n in graph["nodes"]}
    assert {e["target"] for e in graph["edges"]} == ids - {"100"}
    assert {e["source"] for e in graph["edges"]} <= ids


def test_distribution():
    with ZipFile(OUTPUT) as z:
        for name, path in inputs().items():
            assert z.read(name) == path.read_bytes()
        assert not any(".env" in k or "eval/" in k for k in z.namelist())
        manifest = yaml.safe_load(z.read("manifest.yaml"))
        provider = yaml.safe_load(z.read(manifest["plugins"]["tools"][0]))
        assert len(provider["tools"]) == 4
        for tool in provider["tools"]:
            assert (
                yaml.safe_load(z.read(tool))["extra"]["python"]["source"]
                in z.namelist()
            )
