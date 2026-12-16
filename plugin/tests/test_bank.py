import json
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from bank import run
from bank.data import validate
from bank.dates import bounds
from bank.entities import normalize, resolve
from bank.errors import Invalid
from bank.policy import assess, rule


def kpi(metric, **kwargs):
    out = run("compute_kpi", dict(metric=metric, **kwargs))
    assert out["ok"], out
    json.dumps(out, allow_nan=False)
    return out


@pytest.mark.parametrize(
    "query",
    [
        "Eastern Province",
        "الشرقية",
        "المنطقه الشرقيه",
        "المنطقة الشرقية",
        "بالشرقیة",
        "وَالشـرقية",
    ],
)
def test_alias(query):
    assert resolve("region", query) == "المنطقة الشرقية"


def test_safe_normalization():
    assert (
        normalize(" ٢٫٥٪  \u200f0.60% ۲۰۲۵-07-01 3.75 SAR ")
        == "2.5% 0.60% 2025-07-01 3.75 sar"
    )


@pytest.mark.parametrize(
    "period,expected",
    [
        ("2025-Q2", ("2025-04-01", "2025-06-30")),
        ("Q3 2025", ("2025-07-01", "2025-09-30")),
        ("H:1446-09", ("2025-03-01", "2025-03-29")),
        ("H:١٤٤٨-٠١-١٥", ("2026-06-30", "2026-06-30")),
    ],
)
def test_bounds(period, expected):
    assert bounds(period) == expected


@pytest.mark.parametrize(
    "period",
    [
        "H:1446-09-30",
        "2025-02-29",
        "2025-Q5",
        {"start": "2025-03-01", "end": "2025-02-01"},
    ],
)
def test_dates_invalid(period):
    with pytest.raises(Invalid):
        bounds(period)


def test_versions_and_conflicts():
    assert rule("complaints", "2024-12-31")["fraud"] == 5
    assert rule("complaints", "2025-01-01")["fraud"] == 3
    current = rule("dispute_rate", "2025-07-01")
    for rows in [[], [current, current]]:
        with pytest.raises(Invalid, match="CONFLICTING_POLICY"):
            rule("dispute_rate", "2025-07-01", rows)
    assert not assess(Decimal("0.600"), current)["breach"]
    assert assess(Decimal("0.601"), current)["breach"]


@pytest.mark.parametrize(
    "period,num,den,limit,breach",
    [
        ("2025-Q2", 35, 7622, 0.8, False),
        ("2025-Q3", 53, 7608, 0.6, True),
    ],
)
def test_disputes(period, num, den, limit, breach):
    out = kpi("dispute_rate", period=period)
    assert (out["numerator"], out["denominator"]) == (num, den)
    assert out["policy"]["maximum"] == limit
    assert out["policy"]["breach"] is breach


def test_cross_rule():
    assert len(kpi("dispute_rate", period="2025")["segments"]) == 2


def test_handbook():
    out = kpi("fraud_rate")
    assert (out["numerator"], out["denominator"]) == (139, 115848)
    out = kpi("international_fee", period="2026-Q1")
    assert (out["n"], out["base_sar"], out["value"]) == (723, 896552.14, 22413.8)
    out = kpi("resolution_days", period="2025-Q2", filters={"category": "Fees"})
    assert (out["n"], out["numerator"], out["value"]) == (299, 1214, 4.06)
    out = kpi("sla_compliance", period="2025")
    assert (out["numerator"], out["denominator"]) == (3704, 4096)
    assert not out["policy"]["breach"] and out["policy"]["warning_crossed"]
    assert kpi("sla_compliance", period="2025", as_of="2025-12-31")["n"] == 4054
    assert kpi("open_age")["n"] == 32


def test_npl_boundary(monkeypatch):
    frame = pd.DataFrame(
        {
            "status": ["قائم", "قائم", "مغلق"],
            "outstanding_sar": [10000, 30000, 40000],
            "days_past_due": [90, 91, 120],
            "product": ["تمويل شخصي"] * 3,
            "as_of_date": ["2026-06-30"] * 3,
        }
    )
    monkeypatch.setattr("bank.engine.load", lambda _: frame)
    assert kpi("npl_ratio", filters={"product": "personal finance"})["value"] == 75
    frame["outstanding_sar"] = 0
    assert (
        run("compute_kpi", {"metric": "npl_ratio"})["error"]["code"]
        == "ZERO_DENOMINATOR"
    )


def test_data_integrity():
    frame = pd.read_csv(
        Path(__file__).resolve().parents[2] / "data/complaints.csv",
        dtype=str,
        keep_default_na=False,
    )
    frame.loc[frame.status == "مغلقة", "closed_date"] = ""
    with pytest.raises(Invalid, match="MISSING_REQUIRED_DATA"):
        validate("complaints", frame)


def test_filters():
    out = run(
        "aggregate",
        {
            "dataset": "complaints",
            "operation": "count",
            "filters": {"region": ["عسير", "Tabuk"]},
            "group_by": "region",
        },
    )
    assert {g["region"]: g["value"] for g in out["groups"]} == {
        "عسير": 472,
        "تبوك": 307,
    }
    out = run(
        "aggregate",
        {
            "dataset": "complaints",
            "operation": "count",
            "filters": {"exclude_region": "تبوك"},
        },
    )
    assert out["value"] == 6140 - 307
    out = run(
        "aggregate",
        {
            "dataset": "financing",
            "operation": "count",
            "filters": {
                "days_past_due": {"gt": 90},
                "product": "personal finance",
                "status": "active",
            },
        },
    )
    assert out["value"] == 133


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"dataset": "../data"}, "INVALID_DATASET"),
        ({"group_by": "customer_id"}, "INVALID_FILTER"),
        ({"filters": {"customer_id": "C00001"}}, "INVALID_FILTER"),
        ({"filters": {"region": ["عسير", "نجران"]}}, "UNKNOWN_REGION"),
        ({"filters": {"region": "المنطقة الغربية"}}, "AMBIGUOUS_ENTITY"),
        ({"filters": {"region": []}}, "INVALID_FILTER"),
        ({"filters": {"status": {"gt": 0}}}, "INVALID_FILTER"),
        ({"period": "2024"}, "OUT_OF_COVERAGE"),
        ({"dataset": "financing", "period": "2025"}, "OUT_OF_COVERAGE"),
        ({"query": "print(1)"}, "INVALID_INPUT"),
    ],
)
def test_invalid(kwargs, code):
    result = run("aggregate", {"dataset": "complaints", "operation": "count", **kwargs})
    assert result["error"]["code"] == code, result


def test_comparison_before_rounding():
    result = run(
        "compare_periods",
        {"metric": "dispute_rate", "period": "2025-Q2", "period2": "2025-Q3"},
    )
    assert result["percentage_points"] == round(100 * (53 / 7608 - 35 / 7622), 2)
    assert result["relative_change_pct"] == round(
        100 * ((53 / 7608) / (35 / 7622) - 1), 2
    )


@pytest.mark.parametrize(
    "action,params,expected",
    [
        ("compute_kpi", {"metric": "churn_rate"}, "dispute_rate"),
        ("aggregate", {"dataset": "loans", "operation": "count"}, "financing"),
        (
            "aggregate",
            {"dataset": "transactions", "operation": "count", "group_by": "colour"},
            "region",
        ),
        (
            "aggregate",
            {"dataset": "transactions", "operation": "median", "field": "amount"},
            "average",
        ),
    ],
)
def test_unknown_names_list_valid_alternatives(action, params, expected):
    error = run(action, params)["error"]
    assert expected in error["suggestions"]
