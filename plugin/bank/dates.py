"""Inclusive boundaries. Hijri conversion is deliberately bounded to the reporting dataset."""

import calendar
import re
from datetime import date, timedelta

from .entities import normalize
from .errors import Invalid, require

FIRST, LAST = "2025-01-01", "2026-06-30"
# System.Globalization.UmAlQuraCalendar month starts, verified against txn_date_hijri.
STARTS = [
    date.fromisoformat(d)
    for d in [
        "2025-01-01",
        "2025-01-31",
        "2025-03-01",
        "2025-03-30",
        "2025-04-29",
        "2025-05-28",
        "2025-06-26",
        "2025-07-26",
        "2025-08-24",
        "2025-09-23",
        "2025-10-23",
        "2025-11-22",
        "2025-12-21",
        "2026-01-20",
        "2026-02-18",
        "2026-03-20",
        "2026-04-18",
        "2026-05-18",
        "2026-06-16",
    ]
]
DATE_ERROR = "INVALID_DATE_RANGE"
HELP = "Supply YYYY, YYYY-Qn, YYYY-MM, YYYY-MM-DD, H:YYYY-MM-DD or inclusive start/end dates."


def _parse(text: str) -> tuple[str, str]:
    require(type(text) is str and len(text) <= 32, DATE_ERROR, HELP)
    value = normalize(text)
    if m := re.fullmatch(r"h:(\d{4})-(\d{2})(?:-(\d{2}))?", value):
        year, month, day = m.groups()
        require(1 <= int(month) <= 12, DATE_ERROR, HELP)
        i = (int(year) - 1446) * 12 + int(month) - 7
        require(
            0 <= i < len(STARTS),
            "OUT_OF_COVERAGE",
            "Use a Hijri date between 1446-07-01 and 1448-01-15.",
        )
        begin = STARTS[i]
        last_month = i == len(STARTS) - 1
        end = (
            date.fromisoformat(LAST)
            if last_month
            else STARTS[i + 1] - timedelta(days=1)
        )
        if last_month:
            require(
                day and int(day) <= 15,
                "OUT_OF_COVERAGE",
                "Only the first 15 days of 1448-01 are available.",
            )
        if day:
            selected = begin + timedelta(days=int(day) - 1)
            require(begin <= selected <= end, DATE_ERROR, HELP)
            return selected.isoformat(), selected.isoformat()
        return begin.isoformat(), end.isoformat()
    if m := re.fullmatch(r"q([1-4]) (\d{4})", value):
        value = f"{m[2]}-q{m[1]}"
    if m := re.fullmatch(r"(\d{4})(?:[- ]q([1-4])|-(\d{2}))?", value):
        year, q, month = m.groups()
        first = int(month) if month else int(q) * 3 - 2 if q else 1
        last = int(month) if month else int(q) * 3 if q else 12
        return date(int(year), first, 1).isoformat(), date(
            int(year), last, calendar.monthrange(int(year), last)[1]
        ).isoformat()
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value), DATE_ERROR, HELP)
    parsed = date.fromisoformat(value).isoformat()
    return parsed, parsed


def day_only(value: str) -> str:
    a, b = bounds(value)
    require(type(value) is str and a == b, DATE_ERROR, HELP)
    return a


def bounds(value: str | dict) -> tuple[str, str]:
    try:
        if isinstance(value, dict):
            require(
                set(value) == {"start", "end"}
                and all(type(x) is str for x in value.values()),
                DATE_ERROR,
                HELP,
            )
            a, b = day_only(value["start"]), day_only(value["end"])
            require(a <= b, DATE_ERROR, HELP)
            return a, b
        return _parse(value)
    except Invalid:
        raise
    except ValueError:
        raise Invalid(DATE_ERROR, HELP) from None
