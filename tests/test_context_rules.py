"""Isolated transformations only. No model, evaluator, app or workflow calls."""

import json

import pytest

from app import route

BASE = {
    "action": "compute_kpi",
    "language": "en",
    "params": {
        "metric": "dispute_rate",
        "period": "2025-Q2",
        "filters": {"channel": "pos"},
    },
}


@pytest.mark.parametrize(
    ("fragment", "period", "language"),
    [("and Q3?", "2025-Q3", "en"), ("وبالربع الرابع؟", "2025-Q4", "ar")],
)
def test_quarter_patch(fragment, period, language):
    r = route.main(fragment, "{}", json.dumps(BASE))
    assert json.loads(r["payload"]) == {**BASE["params"], "period": period}
    assert r["language"] == language


def test_region_patch():
    r = route.main("What about the Eastern Province?", "{}", json.dumps(BASE))
    assert json.loads(r["payload"])["filters"] == {
        "region": ["eastern province"],
        "channel": "pos",
    }


def test_clarify_not_retrieval():
    r = route.main("ambiguous", '{"action":"clarify"}', json.dumps(BASE))
    assert r["action"] == "clarify" and json.loads(r["state"]) == BASE


def test_historical_rule_overrides_model():
    r = route.main("كم يوما لمعالجة شكوى رسوم في ٢٠٢٤؟", json.dumps(BASE))
    assert r["action"] == "rag"


def test_pending_snapshot_keeps_success():
    r = route.main("NPL ratio Q2 2025", json.dumps(BASE), json.dumps(BASE))
    assert r["action"] == "snapshot"
    state = json.loads(r["state"])
    assert state.pop("pending")["params"]["metric"] == "npl_ratio" and state == BASE
    assert route.main("and Q3", "{}", r["state"])["action"] == "snapshot"
    assert route.main("use snapshot", "{}", r["state"])["action"] == "compute_kpi"


def test_canonical_product_and_date():
    r = route.main(
        "نسبة التعثر لتمويل السيارات بتاريخ اللقطة",
        '{"action":"compute_kpi","params":{"metric":"npl_ratio","as_of":"2021-01-01","filters":{"product":"car financing"}}}',
    )
    assert json.loads(r["payload"]) == {
        "metric": "npl_ratio",
        "filters": {"product": ["auto"]},
    }


def test_pending_choice_is_not_an_answer_or_a_replacement():
    candidate = {
        **BASE,
        "pending": {
            "action": "compute_kpi",
            "language": "ar",
            "params": {
                "period": "2025-Q4",
                "metric": "npl_ratio",
                "filters": {"product": ["auto"]},
            },
        },
    }
    accepted = route.main("نعم", "{}", json.dumps(candidate))
    assert json.loads(accepted["payload"]) == {
        "metric": "npl_ratio",
        "filters": {"product": ["auto"]},
    }
    assert (
        json.loads(route.main("cancel", "{}", json.dumps(candidate))["state"]) == BASE
    )
    assert route.main("yes", "{}", json.dumps(BASE))["action"] == "clarify"


def test_no_carryover_of_model_dates_or_regions_on_new_subject():
    data = {
        "action": "aggregate",
        "params": {"dataset": "complaints", "operation": "count"},
    }
    r = route.main("Count complaints", json.dumps(data), json.dumps(BASE))
    assert json.loads(r["payload"]) == data["params"]
