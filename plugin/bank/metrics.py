"""Financial measures use integer sums, Decimal ratios and presentation-only rounding."""

from decimal import Decimal

import pandas as pd

from .errors import require
from .policy import COMPLAINTS, FEE, MEMO, RISK, assess, intervals, rounded

METRICS = {
    "dispute_rate": ("transactions", "§2.1"),
    "fraud_rate": ("transactions", "§2.2"),
    "card_spend": ("transactions", "§2.3, Appendix A"),
    "international_fee": ("transactions", "Appendix A"),
    "npl_ratio": ("financing", "§4.1"),
    "sla_compliance": ("complaints", "§3.2"),
    "resolution_days": ("complaints", "§3.1"),
    "open_age": ("complaints", None),
}
CREDIT = "بطاقة ائتمانية"


def _cohort(frame, filters, field, allowed):
    require(
        field not in filters or set(filters[field]) <= set(allowed),
        "INVALID_FILTER",
        "Filter conflicts with KPI eligibility.",
    )
    return frame.loc[frame[field].isin(allowed)]


def eligible(metric, frame, filters):
    if metric in {"dispute_rate", "international_fee"}:
        frame = _cohort(frame, filters, "product", [CREDIT])
    if metric == "international_fee":
        require(filters.get("is_international", {"eq": 1}) == {"eq": 1})
        frame = frame.loc[frame.is_international == 1]
    if metric == "npl_ratio":
        require(
            set(filters) <= {"status", "region", "exclude_region", "product"},
            "INVALID_FILTER",
            "NPL requires the entire active denominator.",
        )
        states = ["قائم"]
    elif metric == "fraud_rate":
        require(
            not set(filters).intersection({"status", "product", "is_fraud"}),
            "INVALID_FILTER",
            "Fraud rate covers all cards and both completed and reversed transactions.",
        )
        states = ["COMPLETED", "REVERSED"]
    elif METRICS[metric][0] == "transactions":
        require(metric != "dispute_rate" or "is_disputed" not in filters)
        states = ["COMPLETED"]
    else:
        states = ["مفتوحة" if metric == "open_age" else "مغلقة"]
    frame = _cohort(frame, filters, "status", states)
    require(len(frame), "NO_MATCHING_RECORDS", "No eligible records for this KPI.")
    return frame


def money_result(metric, frame, start, end, sources):
    base = Decimal(int(frame.sar_10000.sum())) / 10000
    if metric == "card_spend":
        return base, {}
    sources.append(FEE)
    fee = Decimal(0)
    parts = []
    for a, b, r in intervals(metric, start, end):
        subset = frame.loc[frame.txn_date.between(a, b)]
        amount = Decimal(int(subset.sar_10000.sum())) / 10000
        subtotal = amount * Decimal(str(r["rate"])) / 100
        fee += subtotal
        parts.append(
            {
                "start": a,
                "end": b,
                "n": len(subset),
                "rate_pct": r["rate"],
                "base_sar": rounded(amount),
                "fee_sar": rounded(subtotal),
            }
        )
    return fee, {"base_sar": rounded(base), "vat_included": False, "segments": parts}


def resolution(metric, frame, start, end, cutoff, sources):
    opened = pd.to_datetime(frame.opened_date)
    closed = (
        pd.Timestamp(cutoff)
        if metric == "open_age"
        else pd.to_datetime(frame.closed_date)
    )
    days = (closed - opened).dt.days
    if metric != "sla_compliance":
        return int(days.sum())
    sources.append(COMPLAINTS)
    compliant = 0
    for a, b, r in intervals("complaints", start, end):
        selected = frame.opened_date.between(a, b)
        limits = frame.category.eq("احتيال أو عملية غير مصرح بها").map(
            {True: r["fraud"], False: r["other"]}
        )
        timely = days.le(limits)
        if "extended" in frame:
            timely &= ~frame.extended
        compliant += int((selected & timely).sum())
    return compliant


def calculate(
    metric: str,
    frame: pd.DataFrame,
    start: str,
    end: str,
    cutoff: str,
    filters: dict,
    sources: list,
) -> dict:
    frame = eligible(metric, frame, filters)
    n = len(frame)
    if metric in {"international_fee", "card_spend"}:
        value, extras = money_result(metric, frame, start, end, sources)
        return dict(n=n, value=rounded(value), unit="SAR", _exact=value, **extras)
    denominator = n
    unit = "%"
    policy_key = metric
    extra = {}
    if metric == "npl_ratio":
        denominator = int(frame.outstanding_sar.sum())
        numerator = int(frame.loc[frame.days_past_due > 90, "outstanding_sar"].sum())
        products = filters.get("product", [])
        policy_key = products[0] if len(products) == 1 else None
        extra["balance_unit"] = "SAR"
        if not policy_key:
            extra["note"] = (
                "Blended ratio. Risk limits apply separately per financing product."
            )
    elif metric == "fraud_rate":
        numerator = int(frame.is_fraud.sum())
    elif metric == "dispute_rate":
        numerator = int(frame.is_disputed.sum())
        sources.extend([RISK + " §2", MEMO])
    else:
        numerator = resolution(metric, frame, start, end, cutoff, sources)
        if metric == "sla_compliance":
            if "extended" not in frame:
                extra["note"] = "Date-based estimate. Extension flags are unavailable."
        else:
            unit = "days"
            policy_key = None
    require(denominator, "ZERO_DENOMINATOR", "Eligible outstanding balance is zero.")
    value = Decimal(numerator) * (100 if unit == "%" else 1) / denominator
    if policy_key:
        versions = list(intervals(policy_key, start, end))
        if len(versions) == 1:
            selected = versions[0][2]
            extra["policy"] = assess(value, selected)
            if selected["source"] not in sources:
                sources.append(selected["source"])
        else:
            # Dispute windows crossing July 2025 have no single valid threshold.
            segments = []
            for a, b, r in versions:
                subset = frame.loc[frame.txn_date.between(a, b)]
                count = int(subset.is_disputed.sum())
                segment = {
                    "start": a,
                    "end": b,
                    "numerator": count,
                    "denominator": len(subset),
                }
                if len(subset):
                    rate = Decimal(count) * 100 / len(subset)
                    segment.update(value=rounded(rate), policy=assess(rate, r))
                else:
                    segment["error"] = "NO_MATCHING_RECORDS"
                segments.append(segment)
            extra["segments"] = segments
    scale = 100 if metric == "npl_ratio" else 1
    return dict(
        n=n,
        value=rounded(value),
        unit=unit,
        numerator=numerator / scale if scale > 1 else numerator,
        denominator=denominator / scale if scale > 1 else denominator,
        _exact=value,
        **extra,
    )
