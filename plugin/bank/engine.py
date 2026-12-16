"""Allowlisted aggregation and cohort selection. All end dates are inclusive."""

import logging
from decimal import Decimal

import pandas as pd

from .data import COLUMNS, DATE, FLAGS, MONEY, NUMERIC, categories, load
from .dates import FIRST, LAST, bounds, day_only
from .entities import resolve
from .errors import require
from .metrics import METRICS, calculate
from .policy import HANDBOOK, rounded
from .schema import KPI, Aggregate, Common, Compare, Describe

logger = logging.getLogger(__name__)
OPS = ["count", "distinct_count", "sum", "average", "min", "max"]
COMPARISONS = {
    "gt": pd.Series.gt,
    "gte": pd.Series.ge,
    "lt": pd.Series.lt,
    "lte": pd.Series.le,
    "eq": pd.Series.eq,
}


def describe(request: Describe):
    tables = {}
    for name in [request.dataset] if request.dataset else COLUMNS:
        frame = load(name)
        tables[name] = {
            "columns": COLUMNS[name],
            "rows": len(frame),
            "coverage": [frame[DATE[name]].min(), frame[DATE[name]].max()],
            "filters": sorted(
                [*categories(name), "exclude_region", *(NUMERIC & set(COLUMNS[name]))]
            ),
            "values": {key: sorted(frame[key].unique()) for key in categories(name)},
            "metrics": [m for m, (table, _) in METRICS.items() if table == name],
            "limitation": {
                "transactions": "Use amount_sar for converted amounts.",
                "financing": "Snapshot only. No historical balances.",
                "complaints": "Period is opening date. Extensions unavailable.",
            }[name],
        }
    return {"datasets": tables, "operations": OPS, "comparisons": list(COMPARISONS)}


def parse_filters(name: str, filters: dict) -> dict:
    allowed = categories(name)
    clean = {}
    for field, value in filters.items():
        if field in NUMERIC and field in COLUMNS[name]:
            criteria = value if type(value) is dict else {"eq": value}
            require(1 <= len(criteria) <= 2 and criteria.keys() <= COMPARISONS.keys())
            clean[field] = {}
            for op, x in criteria.items():
                require(type(x) in (int, float) and 0 <= x <= 100_000_000)
                if field in MONEY:
                    cents = Decimal(str(x)) * 100
                    require(cents == int(cents))
                    x = int(cents)
                else:
                    require(type(x) is int and (field not in FLAGS or x in (0, 1)))
                clean[field][op] = x
        else:
            key = "region" if field == "exclude_region" else field
            require(key in allowed)
            domain = name + ".status" if field == "status" else key
            values = {
                resolve(domain, x) for x in (value if type(value) is list else [value])
            }
            require(values and values <= allowed[key])
            clean[field] = sorted(values)
    require(
        not set(clean.get("region", [])).intersection(clean.get("exclude_region", [])),
        "AMBIGUOUS_ENTITY",
        "A region cannot be both included and excluded.",
    )
    return clean


def select(name: str, req: Common, period):
    frame = load(name)
    cutoff = day_only(req.as_of) if req.as_of is not None else LAST
    first = LAST if name == "financing" else FIRST
    start, end = bounds(period) if period is not None else (first, cutoff)
    require(
        first <= start <= end <= cutoff <= LAST,
        "OUT_OF_COVERAGE",
        f"{name} covers {first} to {LAST}. Check the reporting cutoff.",
    )
    filters = parse_filters(name, req.filters)
    if name == "complaints" and cutoff < LAST:
        # Reconstruct what was known on the cutoff date before testing status.
        frame = frame.loc[frame.opened_date <= cutoff].copy()
        frame.loc[frame.closed_date > cutoff, ["status", "closed_date"]] = [
            "مفتوحة",
            "",
        ]
    if start != first or end != LAST:
        frame = frame.loc[frame[DATE[name]].between(start, end)]
    for field, values in filters.items():
        if field == "exclude_region":
            frame = frame.loc[~frame.region.isin(values)]
        elif field in NUMERIC:
            for op, v in values.items():
                frame = frame.loc[COMPARISONS[op](frame[field], v)]
        else:
            frame = frame.loc[frame[field].isin(values)]
    logger.info(
        "cohort dataset=%s dates=%s..%s cutoff=%s filters=%s n=%d",
        name,
        start,
        end,
        cutoff,
        filters,
        len(frame),
    )
    return frame, start, end, cutoff, filters


def summarize(frame: pd.DataFrame, req: Aggregate):
    field, op = req.field, req.operation
    if op == "count":
        require(field is None)
        return {"n": len(frame), "unit": "count", "value": len(frame)}
    if op == "distinct_count":
        require(field in COLUMNS[req.dataset] and field != "closed_date")
        return {"n": len(frame), "unit": "count", "value": int(frame[field].nunique())}
    require(op in OPS, "INVALID_METRIC", "Choose a supported aggregation.", OPS)
    require(
        field in NUMERIC
        and field in COLUMNS[req.dataset]
        or (field == "amount_sar" and req.dataset == "transactions")
    )
    require(len(frame), "NO_MATCHING_RECORDS", "No rows match this aggregation.")
    scale = 1
    unit = "count"
    if field == "amount_sar":
        unit, scale, field = "SAR", 10000, "sar_10000"
    elif field in MONEY:
        unit, scale = "SAR", 100
        if field == "amount":
            require(
                frame.currency.nunique() == 1,
                "INVALID_FILTER",
                "Use amount_sar or filter a single currency.",
            )
            unit = frame.currency.iloc[0]
    elif field == "days_past_due":
        unit = "days"
    series = frame[field]
    reducer = {
        "min": series.min,
        "max": series.max,
        "average": series.sum,
        "sum": series.sum,
    }[op]
    value = Decimal(int(reducer())) / scale
    if op == "average":
        value /= len(frame)
    return {"n": len(frame), "value": rounded(value), "unit": unit}


def aggregate(req: Aggregate):
    frame, start, end, cutoff, filters = select(req.dataset, req, req.period)
    sources = [req.dataset + ".csv"]
    if req.field == "amount_sar":
        sources.append(HANDBOOK + " Appendix A")
    metadata = {
        "sources": sources,
        "start": start,
        "end": end,
        "as_of": cutoff,
        "filters": filters,
    }
    if req.group_by:
        key = req.group_by
        groupable = list(categories(req.dataset)) + sorted(f for f in FLAGS if f in frame)
        require(
            key in groupable,
            "INVALID_FILTER",
            "Group by one of the listed fields.",
            groupable,
        )
        require(len(frame), "NO_MATCHING_RECORDS", "No matching groups.")
        groups = [
            {key: int(v) if key in FLAGS else v, **summarize(g, req)}
            for v, g in frame.groupby(key, observed=True)
        ]
        require(len(groups) <= 25)
        return dict(**metadata, groups=groups, n=len(frame))
    return dict(**metadata, **summarize(frame, req))


def measure(req: KPI, period):
    require(
        req.metric in METRICS,
        "INVALID_METRIC",
        "See describe_dataset for available KPIs.",
        list(METRICS),
    )
    name, section = METRICS[req.metric]
    frame, start, end, cutoff, filters = select(name, req, period)
    sources = [name + ".csv"]
    if section:
        sources.append(HANDBOOK + " " + section)
    out = calculate(req.metric, frame, start, end, cutoff, filters, sources)
    return dict(
        out,
        metric=req.metric,
        start=start,
        end=end,
        as_of=cutoff,
        filters=filters,
        sources=sources,
    )


def execute(request):
    if isinstance(request, Describe):
        return describe(request)
    if isinstance(request, Aggregate):
        return aggregate(request)
    a = measure(request, request.period)
    before = a.pop("_exact")
    if not isinstance(request, Compare):
        return a
    b = measure(request, request.period2)
    after = b.pop("_exact")
    delta = after - before
    result = {
        "first": a,
        "second": b,
        "unit": a["unit"],
        "difference": rounded(delta),
        "relative_change_pct": rounded(100 * delta / before) if before else None,
        "sources": list(dict.fromkeys(a["sources"] + b["sources"])),
    }
    if a["unit"] == "%":
        result["percentage_points"] = rounded(delta)
    if not before:
        result["note"] = "Relative change is undefined for a zero baseline."
    return result
