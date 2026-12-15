"""Cross-check the plugin against a separate CSV and Decimal implementation."""

import csv
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest
from bank import run

ROOT = Path(__file__).resolve().parents[2]
FX = {
    k: Decimal(v)
    for k, v in zip(
        ("SAR", "USD", "EUR", "GBP", "AED"),
        ("1", "3.75", "4.10", "4.75", "1.02"),
        strict=True,
    )
}


def cents(amount):
    return float(amount.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def records(dataset):
    with (ROOT / "data" / (dataset + ".csv")).open(encoding="utf-8-sig") as handle:
        yield from csv.DictReader(handle)


@pytest.fixture(scope="module")
def quarters():
    buckets = {}
    for r in records("transactions"):
        day = r["txn_date"]
        period = day[:4] + "-Q" + str((int(day[5:7]) - 1) // 3 + 1)
        buckets.setdefault(period, []).append(r)
    return buckets


@pytest.mark.parametrize(
    "period", ["2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"]
)
def test_independent_transactions(quarters, period):
    rows = quarters[period]
    completed = [r for r in rows if r["status"] == "COMPLETED"]
    cards = [r for r in completed if r["product"] == "بطاقة ائتمانية"]
    fraud_scope = [r for r in rows if r["status"] != "DECLINED"]
    international = [r for r in cards if r["is_international"] == "1"]

    def kpi(metric):
        return run("compute_kpi", {"metric": metric, "period": period})

    def sar(items):
        return sum(Decimal(r["amount"]) * FX[r["currency"]] for r in items)

    disputes = kpi("dispute_rate")
    assert disputes["denominator"] == len(cards)
    assert disputes["numerator"] == sum(int(r["is_disputed"]) for r in cards)
    assert disputes["policy"]["maximum"] == (0.80 if period < "2025-Q3" else 0.60)
    fraud = kpi("fraud_rate")
    assert fraud["denominator"] == len(fraud_scope)
    assert fraud["numerator"] == sum(int(r["is_fraud"]) for r in fraud_scope)
    assert fraud["policy"]["breach"] == (
        fraud["numerator"] * 10000 > 14 * len(fraud_scope)
    )
    assert kpi("card_spend")["value"] == cents(sar(completed))
    fee = kpi("international_fee")
    assert fee["base_sar"] == cents(sar(international))
    assert fee["value"] == cents(
        sar(international) * Decimal(".0275" if period.startswith("2025") else ".025")
    )


@pytest.mark.parametrize(
    "product,limit", [("تمويل شخصي", 3), ("تمويل سيارات", 3.5), ("تمويل عقاري", 1.5)]
)
def test_independent_npl(product, limit):
    active = [
        r
        for r in records("financing")
        if r["status"] == "قائم" and r["product"] == product
    ]
    bad = sum(
        Decimal(r["outstanding_sar"]) for r in active if int(r["days_past_due"]) > 90
    )
    total = sum(Decimal(r["outstanding_sar"]) for r in active)
    result = run(
        "compute_kpi", {"metric": "npl_ratio", "filters": {"product": product}}
    )
    assert (result["numerator"], result["denominator"], result["value"]) == (
        float(bad),
        float(total),
        cents(100 * bad / total),
    )
    assert result["policy"]["maximum"] == limit


def test_fractional_fraud_breach():
    fraud = run("compute_kpi", {"metric": "fraud_rate", "period": "2025-Q2"})
    assert (fraud["numerator"], fraud["denominator"]) == (27, 19140)
    assert fraud["value"] == fraud["policy"]["maximum"] == 0.14
    assert fraud["policy"]["breach"] is True


@pytest.mark.parametrize(
    "metric,filters",
    [
        ("dispute_rate", {"is_disputed": 1}),
        ("dispute_rate", {"status": "REVERSED"}),
        ("fraud_rate", {"product": "credit card"}),
        ("npl_ratio", {"days_past_due": {"gt": 90}}),
        ("npl_ratio", {"outstanding_sar": {"gt": 500}}),
        ("international_fee", {"is_international": 0}),
    ],
)
def test_kpi_scope(metric, filters):
    assert (
        run("compute_kpi", {"metric": metric, "filters": filters})["error"]["code"]
        == "INVALID_FILTER"
    )


@pytest.mark.parametrize(
    "op,field,expected",
    [
        ("distinct_count", "customer_id", 37962),
        ("sum", "is_fraud", 139),
        ("min", "amount", 3.17),
        ("max", "amount", 17173.95),
    ],
)
def test_aggregate_values(op, field, expected):
    result = run(
        "aggregate",
        {
            "dataset": "transactions",
            "operation": op,
            "field": field,
            "group_by": "currency",
        }
        if field == "amount"
        else {"dataset": "transactions", "operation": op, "field": field},
    )
    if field == "amount":
        values = [v["value"] for v in result["groups"]]
        assert (min(values) if op == "min" else max(values)) == expected
    else:
        assert result["value"] == expected


def test_no_cross_currency_sum():
    assert (
        run(
            "aggregate",
            {"dataset": "transactions", "operation": "sum", "field": "amount"},
        )["error"]["code"]
        == "INVALID_FILTER"
    )


def test_zero_and_missing_are_different():
    params = {
        "dataset": "financing",
        "operation": "count",
        "filters": {"days_past_due": {"gt": 1000}},
    }
    assert run("aggregate", params)["value"] == 0
    params.update(operation="average", field="outstanding_sar")
    assert run("aggregate", params)["error"]["code"] == "NO_MATCHING_RECORDS"


def test_empty_period_must_not_mean_all_history():
    assert (
        run("compute_kpi", {"metric": "dispute_rate", "period": {}})["error"]["code"]
        == "INVALID_DATE_RANGE"
    )


def test_metadata_no_personal_records():
    out = run("describe_dataset", {})
    assert len(out["datasets"]) == 3
    assert all(
        "customer_id" not in table["values"] for table in out["datasets"].values()
    )
