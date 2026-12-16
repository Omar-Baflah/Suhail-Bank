"""Independent ledger checks. No model, network or conversation fixtures."""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from bank import run

DATA = Path(__file__).resolve().parents[2] / "data"


def records(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def test_vehicle_balances_include_affected_contracts():
    active = [
        r
        for r in records("financing")
        if r["product"] == "تمويل سيارات" and r["status"] == "قائم"
    ]
    balances = [Decimal(r["outstanding_sar"]) for r in active]
    assert (
        sum(
            b > Decimal(r["principal_sar"])
            for r, b in zip(active, balances, strict=True)
        )
        == 23
    )
    expected = sum(
        b for r, b in zip(active, balances, strict=True) if int(r["days_past_due"]) > 90
    )
    result = run(
        "compute_kpi", {"metric": "npl_ratio", "filters": {"product": "تمويل سيارات"}}
    )
    assert result["n"] == len(active) == 2003
    assert Decimal(str(result["numerator"])) == expected == Decimal("2636100.33")
    assert (
        Decimal(str(result["denominator"])) == sum(balances) == Decimal("107408711.75")
    )
    assert result["value"] == 2.45
    assert result["policy"]["maximum"] == 3.5
    assert result["policy"]["warning"] == 3


@pytest.mark.parametrize("cutoff", ["2025-03-31", "2025-12-31", "2026-06-30"])
def test_reconstruct_complaint_state(cutoff):
    closed_days = []
    open_days = []
    timely = 0
    for r in records("complaints"):
        if r["opened_date"] > cutoff:
            continue
        start = date.fromisoformat(r["opened_date"])
        if r["closed_date"] and r["closed_date"] <= cutoff:
            days = (date.fromisoformat(r["closed_date"]) - start).days
            closed_days.append(days)
            timely += days <= (
                3 if r["category"] == "احتيال أو عملية غير مصرح بها" else 5
            )
        else:
            open_days.append((date.fromisoformat(cutoff) - start).days)
    for metric, values, total in [
        ("sla_compliance", closed_days, timely),
        ("resolution_days", closed_days, sum(closed_days)),
        ("open_age", open_days, sum(open_days)),
    ]:
        result = run("compute_kpi", {"metric": metric, "as_of": cutoff})
        assert (result["numerator"], result["denominator"]) == (total, len(values))


def test_quarterly_limits_must_be_checked_independently():
    rates = [
        run("compute_kpi", {"metric": "dispute_rate", "period": f"2025-Q{q}"})
        for q in (3, 4)
    ]
    assert [r["policy"]["breach"] for r in rates] == [True, False]
    # A pooled half-year comparison would hide the Q3 breach.
    assert sum(r["numerator"] for r in rates) * 10000 < 60 * sum(
        r["denominator"] for r in rates
    )
