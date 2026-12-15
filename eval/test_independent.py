"""Cross-check business logic with the evaluation-only CSV reference and public schema."""

import csv
import json
from pathlib import Path

import pytest
from bank import run
from bank.dates import bounds

HERE = Path(__file__).resolve().parent
AUDIT = json.loads((HERE / "reference_results.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("period", [key for key in AUDIT if key.startswith("Q")])
def test_quarterly_figures(period):
    expected = AUDIT[period]
    for metric, mapping in {
        "dispute_rate": {
            "numerator": "disputes",
            "denominator": "completed_credit",
            "value": "rate",
        },
        "fraud_rate": {
            "numerator": "fraud",
            "denominator": "eligible",
            "value": "fraud_rate",
        },
        "international_fee": {"n": "international", "base_sar": "base", "value": "fee"},
        "card_spend": {"value": "spend"},
    }.items():
        actual = run("compute_kpi", {"metric": metric, "period": period})
        assert actual["ok"], actual
        for field, key in mapping.items():
            assert actual[field] == expected[key], (period, metric, field)


def test_observed_hijri_days():
    with (HERE.parent / "data/transactions.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        pairs = {
            (row["txn_date"], row["txn_date_hijri"]) for row in csv.DictReader(stream)
        }
    assert len(pairs) == 546
    assert all(bounds("H:" + h) == (d, d) for d, h in pairs)


@pytest.mark.parametrize("product", ["تمويل عقاري", "تمويل شخصي", "تمويل سيارات"])
def test_npl_weighting(product):
    audit = AUDIT[product]
    result = run(
        "compute_kpi", {"metric": "npl_ratio", "filters": {"product": product}}
    )
    assert result["ok"], result
    assert result["numerator"] == float(audit["overdue_sar"])
    assert result["denominator"] == float(audit["active_sar"])
    assert result["value"] == audit["pct"]


@pytest.mark.parametrize("dataset", ["complaints", "transactions", "financing"])
def test_identifier_access_boundary(dataset, caplog):
    canary = "PRIVATE_SENTINEL"
    description = run("describe_dataset", {"dataset": dataset})["datasets"][dataset]
    for field in description["columns"]:
        if field.endswith("_id"):
            assert (
                field not in description["filters"]
                and field not in description["values"]
            )
            for extra in ({"filters": {field: canary}}, {"group_by": field}):
                result = run(
                    "aggregate", {"dataset": dataset, "operation": "count", **extra}
                )
                assert not result["ok"]
                assert canary not in json.dumps(result)
    assert canary not in caplog.text


@pytest.mark.parametrize(
    "bad",
    [
        {"period": {}},
        {"operation": "read_rows"},
        {"filters": {"status": []}},
        {"filters": {"region": ["Tabuk", "unsupported"]}},
        {"filters": {"region": "Tabuk", "exclude_region": "تبوك"}},
        {"filters": {"amount": {"gt": float("nan")}}},
        {"filters": {"is_fraud": True}},
        {"group_by": "txn_id"},
        {"group_by": "amount"},
        {"filters": {"product": ["credit card"] * 13}},
        {"field": "customer_id", "operation": "max"},
        {"period": {"start": "2025-01-01", "end": "2025-12-31", "extra": "ignored"}},
    ],
)
def test_unsupported_arguments_fail_closed(bad):
    result = run("aggregate", {"dataset": "transactions", "operation": "count", **bad})
    assert not result["ok"]
    assert result["error"]["code"]
