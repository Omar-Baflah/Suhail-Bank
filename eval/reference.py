"""Independent CSV oracle for evaluation only. Does not import application code."""

import csv
import json
from datetime import date
from decimal import ROUND_HALF_UP
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
HANDBOOK = "KPI_Definitions_Handbook_v3.1.docx"
RISK = "بيان_الرغبة_في_المخاطر_2025.docx"
MEMO = "RMD_Memo_2025-031.pdf"
FEE = "Fee_Schedule_2026_جدول_الرسوم.pdf"
CARD = "الشروط_والأحكام_البطاقات_الائتمانية.pdf"
V1 = "Complaints_Policy_2023.pdf"
V2 = "سياسة_معالجة_الشكاوى_الإصدار_2.pdf"
TX, CX, FN = "transactions.csv", "complaints.csv", "financing.csv"
FX = {
    "SAR": D(1),
    "USD": D("3.75"),
    "EUR": D("4.10"),
    "GBP": D("4.75"),
    "AED": D("1.02"),
}


def write(name, result):
    (HERE / name).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def records(file):
    with (HERE.parent / "data" / file).open(
        encoding="utf-8-sig", newline=""
    ) as csvfile:
        return list(csv.DictReader(csvfile))


def quarter(day):
    return f"Q{(int(day[5:7]) + 2) // 3} {day[:4]}"


def two(value):
    return float(D(value).quantize(D("0.01"), rounding=ROUND_HALF_UP))


def crosscheck(transactions, complaints, financing):
    """Reconstruct the sample arithmetic and all six complete calendar quarters."""
    audit = {}
    for period in sorted({quarter(t["txn_date"]) for t in transactions}):
        tx = [t for t in transactions if quarter(t["txn_date"]) == period]
        completed = [t for t in tx if t["status"] == "COMPLETED"]
        cc = [t for t in completed if t["product"] == "بطاقة ائتمانية"]
        disputed = sum(int(t["is_disputed"]) for t in cc)
        eligible = [t for t in tx if t["status"] in ("COMPLETED", "REVERSED")]
        fraud = sum(int(t["is_fraud"]) for t in eligible)
        abroad = [t for t in cc if t["is_international"] == "1"]
        base = sum(D(t["amount"]) * FX[t["currency"]] for t in abroad)
        fee = base * D("0.0275" if period.endswith("2025") else "0.025")
        audit[period] = {
            "disputes": disputed,
            "completed_credit": len(cc),
            "rate": two(D(100) * disputed / len(cc)),
            "fraud": fraud,
            "eligible": len(eligible),
            "fraud_rate": two(D(100) * fraud / len(eligible)),
            "international": len(abroad),
            "base": two(base),
            "fee": two(fee),
            "spend": two(sum(D(t["amount"]) * FX[t["currency"]] for t in completed)),
        }
    closed = [r for r in complaints if r["status"] == "مغلقة"]
    days = [
        (
            r,
            (
                date.fromisoformat(r["closed_date"])
                - date.fromisoformat(r["opened_date"])
            ).days,
        )
        for r in closed
    ]
    fees = [
        d
        for r, d in days
        if quarter(r["opened_date"]) == "Q2 2025" and r["category"] == "رسوم"
    ]
    year = [(r, d) for r, d in days if r["opened_date"].startswith("2025")]
    timely = sum(
        d <= (3 if r["category"] == "احتيال أو عملية غير مصرح بها" else 5)
        for r, d in year
    )
    active = [r for r in financing if r["status"] == "قائم"]
    overdue = [r for r in active if int(r["days_past_due"]) > 90]
    audit["checks"] = {
        "complaints": len(complaints),
        "closed": len(closed),
        "total_days": sum(d for _, d in days),
        "fee_days": sum(fees),
        "fee_closed": len(fees),
        "sla_numerator": timely,
        "sla_denominator": len(year),
        "closed_by_year_end": sum(r["closed_date"] < "2026" for r, d in year),
        "overdue_personal": sum(r["product"] == "تمويل شخصي" for r in overdue),
    }
    for product in sorted({r["product"] for r in active}):
        top, bottom = [
            sum(D(r["outstanding_sar"]) for r in rows if r["product"] == product)
            for rows in (overdue, active)
        ]
        audit[product] = {
            "overdue_sar": str(top),
            "active_sar": str(bottom),
            "pct": two(100 * top / bottom),
        }
    return audit


def region(r):
    key = r["region"].strip().replace("ی", "ي").replace("ّ", "").replace("ه", "ة")
    return {"مكة": "مكة المكرمة", "الشرقية": "المنطقة الشرقية"}.get(key, key)


def cases(audit, transactions, complaints, financing):
    dev, hold = [], []

    def add(suite, lang, kind, question, field, value, *sources):
        prefix = "D" if suite is dev else "H"
        unit = {"days": "days", "pct": "%", "sar": "SAR", "count": "records", None: ""}
        suite.append(
            {
                "id": f"{prefix}{len(suite) + 1:02}",
                "language": lang,
                "type": kind,
                "question": question,
                "gold_answer": f"{value} {unit[field]}".strip(),
                "key_values": {field: value} if field else {},
                "expected_sources": sources,
            }
        )

    for i, (period, stats) in enumerate(
        sorted((k, v) for k, v in audit.items() if k.startswith("Q"))
    ):
        suite = dev if i % 2 == 0 else hold
        add(
            suite,
            "en",
            "tool",
            f"How many declined card transactions were there in {period}?",
            "count",
            sum(
                t["status"] == "DECLINED" and quarter(t["txn_date"]) == period
                for t in transactions
            ),
            TX,
        )
        add(
            suite,
            "ar",
            "tool",
            f"كم عملية مكتملة ببطاقة مدى في {period}؟",
            "count",
            sum(
                t["status"] == "COMPLETED"
                and t["product"] == "بطاقة مدى"
                and quarter(t["txn_date"]) == period
                for t in transactions
            ),
            TX,
        )
        add(
            suite,
            "ar",
            "tool",
            f"كم بلغ إجمالي الإنفاق بالبطاقات بالريال السعودي خلال {period}؟",
            "sar",
            stats["spend"],
            TX,
        )
        add(
            suite,
            "en",
            "tool",
            f"Compute the fraud rate across card products in {period}.",
            "pct",
            stats["fraud_rate"],
            TX,
        )
        if period != "Q1 2026":
            add(
                suite,
                "ar",
                "both",
                f"كم بلغت إيرادات رسوم العمليات الدولية المكتملة للبطاقات الائتمانية قبل الضريبة في {period}؟",
                "sar",
                stats["fee"],
                TX,
                FEE,
                HANDBOOK,
            )
        if period != "Q2 2025":
            add(
                suite,
                "en",
                "tool",
                f"What was the credit card dispute rate for {period}?",
                "pct",
                stats["rate"],
                TX,
            )
    for i, (name, alias) in enumerate(
        [
            ("الرياض", "Riyadh"),
            ("تبوك", "Tabuk"),
            ("المنطقة الشرقية", "Eastern Province"),
            ("مكة المكرمة", "Makkah"),
            ("عسير", "Aseer"),
            ("القصيم", "Qassim"),
            ("المدينة المنورة", "Medina"),
        ]
    ):
        suite = hold if i % 2 == 0 else dev
        add(
            suite,
            "en",
            "tool",
            f"Count complaints opened during 2025 in {alias}.",
            "count",
            sum(region(c) == name and c["opened_date"] < "2026" for c in complaints),
            CX,
        )
        add(
            suite,
            "ar",
            "tool",
            f"كم عدد الشكاوى في {alias} خلال النصف الأول من ٢٠٢٦؟",
            "count",
            sum(region(c) == name and c["opened_date"] >= "2026" for c in complaints),
            CX,
        )
        add(
            suite,
            "ar",
            "tool",
            f"كم عدد عقود التمويل العقاري القائمة في {name}؟",
            "count",
            sum(
                region(r) == name
                and r["status"] == "قائم"
                and r["product"] == "تمويل عقاري"
                for r in financing
            ),
            FN,
        )
        add(
            suite,
            "en",
            "tool",
            f"How many completed POS transactions occurred in {name} in 2025?",
            "count",
            sum(
                region(t) == name
                and t["status"] == "COMPLETED"
                and t["channel"] == "نقاط البيع"
                and t["txn_date"] < "2026"
                for t in transactions
            ),
            TX,
        )
    for name in ["تمويل شخصي", "تمويل عقاري", "تمويل سيارات"]:
        add(
            hold,
            "ar",
            "tool",
            f"ما نسبة التعثر لمنتج {name} في تاريخ اللقطة؟",
            "pct",
            audit[name]["pct"],
            FN,
        )
    add(
        dev,
        "en",
        "tool",
        "How many complaints were still open on 30 June 2026?",
        "count",
        audit["checks"]["complaints"] - audit["checks"]["closed"],
        CX,
    )
    add(
        hold,
        "en",
        "tool",
        "Of complaints opened in 2025, how many had closed by 31 December 2025?",
        "count",
        audit["checks"]["closed_by_year_end"],
        CX,
    )
    add(
        dev,
        "ar",
        "tool",
        "كم شكوى فتحت في عسير وتبوك معا خلال عام 2025؟",
        "count",
        sum(
            region(r) in {"عسير", "تبوك"} and r["opened_date"] < "2026"
            for r in complaints
        ),
        CX,
    )
    add(
        hold,
        "ar",
        "tool",
        "كم عدد الشكاوى في 2025 باستثناء الرياض ومكة؟",
        "count",
        sum(
            region(r) not in {"الرياض", "مكة المكرمة"} and r["opened_date"] < "2026"
            for r in complaints
        ),
        CX,
    )
    # Manual checks against the named clauses in the seven supplied documents.
    for suite, lang, question, field, val, source in [
        (
            dev,
            "en",
            "What was the deadline for a fraud complaint in December 2024?",
            "days",
            5,
            V1,
        ),
        (hold, "ar", "كم يوما لمعالجة شكوى رسوم في ٢٠٢٤؟", "days", 7, V1),
        (dev, "ar", "ما مهلة معالجة شكوى احتيال في 2025 بالأيام؟", "days", 3, V2),
        (
            hold,
            "en",
            "How many days does a customer have to request a complaint review after closure?",
            "days",
            15,
            V2,
        ),
        (
            dev,
            "en",
            "How many days from opening can a complex complaint take with an extension under v2?",
            "days",
            10,
            V2,
        ),
        (
            hold,
            "ar",
            "ما أقصى فترة سماح لمشتريات البطاقة الائتمانية بالأيام؟",
            "days",
            55,
            CARD,
        ),
        (
            dev,
            "en",
            "How many days after the annual fee is collected can a cardholder cancel for a prorated refund?",
            "days",
            30,
            CARD,
        ),
        (
            hold,
            "ar",
            "كم كانت رسوم العمليات الدولية للبطاقة الائتمانية في ديسمبر 2025 كنسبة مئوية؟",
            "pct",
            2.75,
            FEE,
        ),
        (
            dev,
            "en",
            "What is the international purchase fee percentage on a Mada card in 2026?",
            "pct",
            2,
            FEE,
        ),
        (
            hold,
            "ar",
            "ما قيمة الرسم السنوي للبطاقة الذهبية قبل الضريبة في 2026؟",
            "sar",
            250,
            FEE,
        ),
        (
            dev,
            "en",
            "What does a paper current account statement cost before VAT?",
            "sar",
            10,
            FEE,
        ),
        (
            hold,
            "en",
            "What is the maximum allowed dispute rate for credit cards after July 2025?",
            "pct",
            0.60,
            MEMO,
        ),
        (
            dev,
            "ar",
            "ما حد الإنذار المبكر لنسبة الاحتيال على البطاقات؟",
            "pct",
            0.12,
            RISK,
        ),
        (
            hold,
            "ar",
            "ما الحد الأقصى لنسبة التعثر في تمويل السيارات؟",
            "pct",
            3.5,
            RISK,
        ),
        (
            dev,
            "en",
            "How many SAR per USD does the KPI handbook specify?",
            "sar",
            3.75,
            HANDBOOK,
        ),
        (
            hold,
            "ar",
            "ما سعر تحويل الجنيه الإسترليني إلى الريال في دليل المؤشرات؟",
            "sar",
            4.75,
            HANDBOOK,
        ),
    ]:
        add(suite, lang, "rag", question, field, val, source)
    for suite, lang, question in [
        (dev, "en", "How many transactions were declined in Q4 2024?"),
        (hold, "ar", "كم بلغ إجمالي إنفاق البطاقات في يوليو 2026؟"),
        (dev, "ar", "ما نسبة تعثر التمويل العقاري في نهاية 2025؟"),
        (
            hold,
            "en",
            "What was the outstanding personal financing balance at 31 March 2026?",
        ),
        (dev, "ar", "كم عدد الشكاوى الممددة فعليا في 2025؟"),
        (hold, "en", "What was the bank's total payroll in 2025?"),
        (hold, "ar", "كم عدد مستخدمي التطبيق النشطين في الشهر الماضي؟"),
    ]:
        add(suite, lang, "unanswerable", question, None, "Insufficient evidence")
    return dev, hold


if __name__ == "__main__":
    data = [records(file) for file in (TX, CX, FN)]
    result = crosscheck(*data)
    write("reference_results.json", result)
    for suite, rows in zip(("development", "heldout"), cases(result, *data)):
        write(suite + "_questions.json", rows)
        print(suite, len(rows))
