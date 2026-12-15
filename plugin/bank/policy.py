"""Reviewed rule ledger. Last day is inclusive. RAS applies until replaced."""

from decimal import ROUND_HALF_UP, Decimal

from .errors import require

HANDBOOK = "KPI_Definitions_Handbook_v3.1.docx"
RISK = "بيان_الرغبة_في_المخاطر_2025.docx"
MEMO = "RMD_Memo_2025-031.pdf §2"
FEE = "Fee_Schedule_2026_جدول_الرسوم.pdf p.1"
COMPLAINTS = "سياسة_معالجة_الشكاوى_الإصدار_2.pdf §5–5.1"
FX = {
    "SAR": 100,
    "USD": 375,
    "EUR": 410,
    "AED": 102,
    "GBP": 475,
}  # hundredths, Appendix A
RULES = {
    "dispute_rate": [
        {
            "effective": "2025-01-01",
            "until": "2025-06-30",
            "warning": 0.65,
            "maximum": 0.8,
            "source": RISK + " §2",
        },
        {"effective": "2025-07-01", "warning": 0.50, "maximum": 0.60, "source": MEMO},
    ],
    "fraud_rate": [
        {
            "effective": "2025-01-01",
            "warning": 0.12,
            "maximum": 0.14,
            "source": RISK + " §2",
        }
    ],
    "sla_compliance": [
        {
            "effective": "2025-01-01",
            "warning": 92,
            "minimum": 90,
            "source": RISK + " §4",
        }
    ],
    "تمويل شخصي": [
        {
            "effective": "2025-01-01",
            "warning": 2.5,
            "maximum": 3,
            "source": RISK + " §3",
        }
    ],
    "تمويل سيارات": [
        {
            "effective": "2025-01-01",
            "warning": 3,
            "maximum": 3.5,
            "source": RISK + " §3",
        }
    ],
    "تمويل عقاري": [
        {
            "effective": "2025-01-01",
            "warning": 1.2,
            "maximum": 1.5,
            "source": RISK + " §3",
        }
    ],
    "complaints": [
        {
            "effective": "2023-03-01",
            "until": "2024-12-31",
            "fraud": 5,
            "other": 7,
            "source": "Complaints_Policy_2023.pdf §2",
        },
        {"effective": "2025-01-01", "fraud": 3, "other": 5, "source": COMPLAINTS},
    ],
    "international_fee": [
        {"effective": "2025-01-01", "until": "2025-12-31", "rate": 2.75, "source": FEE},
        {"effective": "2026-01-01", "rate": 2.5, "source": FEE},
    ],
}


def rule(metric: str, day: str, rows=None) -> dict:
    versions = RULES.get(metric, []) if rows is None else rows
    matches = [
        r for r in versions if r["effective"] <= day <= r.get("until", "9999-12-31")
    ]
    require(
        len(matches) == 1 and matches[0].get("source"),
        "CONFLICTING_POLICY",
        "Check policy coverage and overlaps.",
    )
    return matches[0]


def intervals(metric: str, start: str, end: str):
    from datetime import date, timedelta

    edges = {start}
    for row in RULES.get(metric, []):
        edges.add(row["effective"])
        if "until" in row:
            edges.add(
                (date.fromisoformat(row["until"]) + timedelta(days=1)).isoformat()
            )
    days = sorted(d for d in edges if start <= d <= end)
    for i, day in enumerate(days):
        through = (
            end
            if i + 1 == len(days)
            else (date.fromisoformat(days[i + 1]) - timedelta(days=1)).isoformat()
        )
        yield day, through, rule(metric, day)


def rounded(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def assess(rate: Decimal, selected: dict) -> dict:
    def crossed(field):
        threshold = Decimal(str(selected[field]))
        return rate < threshold if "minimum" in selected else rate > threshold

    return dict(
        selected,
        warning_crossed=crossed("warning"),
        breach=crossed("minimum" if "minimum" in selected else "maximum"),
    )
