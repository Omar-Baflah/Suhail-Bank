"""Deterministic Dify answer node. Values and policy verdicts come from the plugin."""

import json
import re


def render(text: str, language: str, query: str = "") -> dict:
    ar = language == "ar"

    def t(a, b):
        return b if ar else a

    try:
        obj = json.loads(text)
        if not isinstance(obj, dict) or not isinstance(obj.get("ok"), bool):
            raise TypeError
    except (TypeError, ValueError):
        return {
            "route": "unanswerable",
            "answer": t(
                "I couldn’t verify the calculation. Please retry.",
                "تعذر التحقق من نتيجة الحساب. حاول مرة أخرى.",
            ),
        }

    if not obj["ok"]:
        error = obj["error"]
        message = t(
            "Insufficient data or invalid filters. ",
            "لا تتوفر بيانات كافية أو أن عوامل التصفية غير صالحة. ",
        )
        if error["code"] == "OUT_OF_COVERAGE":
            message = t(
                "Data unavailable for that period. Transactions and complaints cover 2025-01-01 to 2026-06-30. Financing is a single snapshot on 2026-06-30. ",
                "لا تتوفر بيانات للفترة المطلوبة. تبدأ بيانات العمليات والشكاوى في 2025-01-01 وتنتهي في 2026-06-30، والتمويل لقطة في 2026-06-30 فقط. ",
            )
        messages = {
            "UNKNOWN_REGION": t(
                "Which administrative region do you mean?", "أي منطقة إدارية تقصد؟"
            ),
            "INVALID_FILTER": t(
                "That filter doesn’t match this measure. Which product or category do you mean?",
                "عامل التصفية لا يناسب المؤشر. أي منتج أو فئة تقصد؟",
            ),
            "NO_MATCHING_RECORDS": t(
                "No matching records. Try a broader period or fewer filters.",
                "لا توجد سجلات مطابقة. جرّب فترة أوسع أو شروطًا أقل.",
            ),
            "ZERO_DENOMINATOR": t(
                "This ratio is undefined because its denominator is zero.",
                "لا يمكن حساب النسبة لأن المقام يساوي صفرًا.",
            ),
        }
        suggestions = error.get("suggestions", [])
        return {
            "route": "unanswerable",
            "answer": messages.get(error["code"], message)
            + (" " + "، ".join(suggestions) if suggestions else ""),
        }
    # Only issue a risk judgment for an explicit policy question. Portfolio
    # thresholds can be misleading on a partial period or a filtered slice.
    assess = not query or bool(
        re.search(
            r"limit|threshold|appetite|warning|breach|minimum|maximum|meet|exceed|risk|target|حد|تجاوز|انذار|مخاطر|مستهدف|ادني|اقصي",
            query,
        )
    )
    combined = bool(obj.get("segments") or (obj.get("policy") and assess))
    if obj.get("policy") and not assess:
        obj["sources"] = [
            s for s in obj["sources"] if not s.startswith(("RMD_Memo", "بيان_"))
        ]
    names = {
        "dispute_rate": "نسبة الاعتراض",
        "fraud_rate": "نسبة الاحتيال",
        "npl_ratio": "نسبة التعثر",
        "resolution_days": "متوسط مدة المعالجة",
        "open_age": "متوسط عمر الشكاوى المفتوحة",
        "sla_compliance": "نسبة الالتزام بمستوى الخدمة",
        "card_spend": "إجمالي الإنفاق",
        "international_fee": "رسوم العمليات الدولية دون الضريبة",
    }

    def quantity(v, unit):
        if unit == "count":
            return f"{v:,}"
        if unit == "%":
            return f"{v:.2f}%"
        if unit == "days":
            return f"{v:.2f} " + t("days", "يوم")
        return f"{unit} {v:,.2f}"

    def policy(r, scope):
        if not r:
            return ""
        floor = "minimum" in r
        key = "minimum" if floor else "maximum"
        verdict = (
            t("Breached", "تجاوز الحد المسموح")
            if r["breach"]
            else t("Meets the limit", "ضمن الحد المسموح")
        )
        if obj.get("metric") in {"dispute_rate", "fraud_rate"} or scope.get(
            "metric"
        ) in {"dispute_rate", "fraud_rate"}:
            start, end = scope.get("start", ""), scope.get("end", "")
            quarter = {
                "01-01": "03-31",
                "04-01": "06-30",
                "07-01": "09-30",
                "10-01": "12-31",
            }
            if (
                start[:4] != end[:4]
                or quarter.get(start[5:]) != end[5:]
                or obj.get("filters")
                or scope.get("filters")
            ):
                return (
                    t(
                        "Indicative only. Check each full portfolio quarter separately. Maximum ",
                        "للاسترشاد فقط. يجب فحص كل ربع كامل للمحفظة على حدة. الحد الأعلى ",
                    )
                    + f"{r[key]:.2f}%"
                )
        warning = (
            t(
                "below warning level" if floor else "above warning level",
                "دون مستوى الإنذار" if floor else "تجاوزت النسبة حد الإنذار",
            )
            if r["warning_crossed"]
            else t(
                "not triggered",
                "لم تنخفض دون مستوى الإنذار"
                if floor
                else "لم تتجاوز النسبة حد الإنذار",
            )
        )
        return (
            f"{verdict}. {t(key, 'الحد الأدنى' if floor else 'الحد الأقصى')} {r[key]:.2f}%. "
            f"{t('Early warning', 'الإنذار المبكر')} {r['warning']:.2f}% ({warning}). "
            f"{t('Effective', 'يسري من')} {r['effective']}."
        )

    def single(r):
        metric = r.get("metric", "")
        label = t(metric.replace("_", " ").capitalize(), names.get(metric, ""))
        if not label:
            label = (
                t("Count", "العدد") if r["unit"] == "count" else t("Result", "النتيجة")
            )
        parts = [label + " " + quantity(r["value"], r["unit"])]
        if r["unit"] == "%" and "numerator" in r:
            unit = "SAR " if metric == "npl_ratio" else ""
            parts.append(
                f"({unit}{r['numerator']:,} {t('of', 'من')} {unit}{r['denominator']:,})"
            )
        elif metric:
            parts.append(f"({t('Count', 'العدد')} {r['n']:,})")
        if metric == "international_fee":
            parts.append(
                t("Excluding VAT. Base", "دون الضريبة. أساس الاحتساب")
                + f" SAR {r['base_sar']:,.2f}"
            )
        if r.get("policy") and assess:
            parts.append(policy(r["policy"], r))
        for s in r.get("segments", []):
            parts.append(s["start"] + " – " + s["end"])
            if "rate_pct" in s:
                parts.append(f"{s['rate_pct']:.2f}% × SAR {s['base_sar']:,.2f}")
            elif "value" in s:
                parts.append(quantity(s["value"], "%") + " " + policy(s["policy"], s))
            else:
                parts.append(t("No records", "لا توجد سجلات"))
        if r.get("note") and metric == "npl_ratio":
            parts.append(t(r["note"], "تطبق حدود المخاطر على كل منتج تمويلي على حدة."))
        elif r.get("note"):
            parts.append(
                t(
                    "Date-based estimate. The dataset omits extension flags.",
                    "تقدير حسب التواريخ لغياب حقل التمديد.",
                )
            )
        if "start" in r:
            parts.append(f"[{r['start']} – {r['end']}]")
        if r.get("filters"):
            for key, v in r["filters"].items():
                if isinstance(v, dict) and key == "days_past_due":
                    signs = {"gt": ">", "gte": "≥", "lt": "<", "lte": "≤", "eq": "="}
                    parts.append(
                        t("Days past due ", "أيام التأخر ")
                        + " ".join(signs[k] + str(x) for k, x in v.items())
                    )
                if isinstance(v, list):
                    values = ", ".join(v)
                    if not ar:
                        for a, b in {
                            "المنطقة الشرقية": "Eastern Province",
                            "تبوك": "Tabuk",
                            "عسير": "Aseer",
                            "القصيم": "Qassim",
                            "مكة المكرمة": "Makkah",
                            "المدينة المنورة": "Madinah",
                            "الرياض": "Riyadh",
                            "نقاط البيع": "POS",
                            "مغلقة": "closed",
                            "تمويل شخصي": "personal finance",
                            "تمويل سيارات": "auto finance",
                            "تمويل عقاري": "mortgage",
                            "بطاقة ائتمانية": "credit card",
                            "بطاقة مدى": "Mada",
                            "قائم": "active",
                            "مغلق": "closed",
                            "مفتوحة": "open",
                            "رسوم": "fees",
                        }.items():
                            values = values.replace(a, b)
                    parts.append(
                        (
                            t("excluding ", "باستثناء ")
                            if key == "exclude_region"
                            else ""
                        )
                        + values
                    )
        return " ".join(parts)

    if "first" in obj:
        change = obj["relative_change_pct"]
        diff = (
            str(obj["difference"]) + t(" percentage points", " نقطة مئوية")
            if obj["unit"] == "%"
            else quantity(obj["difference"], obj["unit"])
        )
        answer = "\n".join(
            [
                single(obj["first"]),
                single(obj["second"]),
                t("Change ", "التغير ") + diff,
                t("Relative change ", "التغير النسبي ")
                + (
                    quantity(change, "%")
                    if change is not None
                    else t("undefined", "غير معرّف")
                ),
            ]
        )
    elif "groups" in obj:
        answer = "\n".join(
            str(next(v for k, v in g.items() if k not in {"n", "unit", "value"}))
            + " — "
            + single(g)
            for g in obj["groups"]
        )
    elif "datasets" in obj:
        answer = "\n".join(
            f"{k}.csv — {v['rows']:,} " + ", ".join(v["columns"])
            for k, v in obj["datasets"].items()
        )
    else:
        answer = single(obj)
    return {
        "answer": answer + "\n" + " · ".join(obj.get("sources", [])),
        "route": "both" if combined else "tool",
    }


def main(
    text: str, language: str, query: str = "", candidate: str = "", previous: str = ""
) -> dict:
    try:
        output = render(text, language, query)
    except (TypeError, KeyError, ValueError, AttributeError, IndexError):
        output = render("", language, query)
    output["state"] = previous if output["route"] == "unanswerable" else candidate
    return output
