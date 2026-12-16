import json

from bank import run

from app import render, route


def test_snapshot_without_date_rejects_model_time_assumptions():
    proposal = json.dumps(
        {
            "action": "compute_kpi",
            "params": {"metric": "npl_ratio", "as_of": "2021-01-01", "product": "auto"},
        }
    )
    r = route.main("Auto financing NPL ratio at the snapshot?", proposal)
    params = json.loads(r["payload"])
    assert params == {"metric": "npl_ratio", "filters": {"product": ["auto"]}}
    assert run("compute_kpi", params)["as_of"] == "2026-06-30"
    assert (
        route.main("Auto financing NPL ratio last month?", proposal)["action"]
        == "clarify"
    )
    assert (
        route.main("Auto financing NPL ratio in 2025?", proposal)["action"] == "clarify"
    )


def test_quarterly_risk_and_plain_rate_are_distinct():
    response = json.dumps(
        run("compute_kpi", {"metric": "fraud_rate", "period": "2025-Q2"})
    )
    assert render.main(response, "en", "show the fraud rate")["route"] == "tool"
    verdict = render.main(response, "en", "was the limit exceeded?")
    assert verdict["route"] == "both"
    assert verdict["answer"].startswith("**Breach**")
