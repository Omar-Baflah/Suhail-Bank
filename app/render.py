"""Deterministic Dify answer node. Values and policy verdicts come from the plugin."""

import json
import re


def main(text: str, language: str, query: str = "") -> dict:
    ar = language == "ar"

    def t(a, b):
        return b if ar else a

    obj = json.loads(text)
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
        return {
            "route": "unanswerable",
            "answer": message
            + error["code"]
            + " "
            + "، ".join(error.get("suggestions", [])),
        }
    # Only issue a risk judgment for an explicit policy question. Portfolio
    # thresholds can be misleading on a partial period or a filtered slice.
    assess = not query or bool(
        re.search(
            r"limit|threshold|appetite|warning|breach|minimum|maximum|meet|exceed|risk|target|حد|تجاوز|انذار|مخاطر|مستهدف|ادني|اقصي|^q[1-4][?؟]?$",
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

    def policy(r):
        if not r:
            return ""
        floor = "minimum" in r
        key = "minimum" if floor else "maximum"
        verdict = (
            t("Breached", "تجاوز الحد المسموح")
            if r["breach"]
            else t("Meets the limit", "ضمن الحد المسموح")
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
            parts.append(policy(r["policy"]))
        for s in r.get("segments", []):
            parts.append(s["start"] + " – " + s["end"])
            if "rate_pct" in s:
                parts.append(f"{s['rate_pct']:.2f}% × SAR {s['base_sar']:,.2f}")
            elif "value" in s:
                parts.append(quantity(s["value"], "%") + " " + policy(s["policy"]))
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
