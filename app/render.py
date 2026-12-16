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
            "Insufficient data or invalid filters for this request.",
            "لا تتوفر بيانات كافية أو أن عوامل التصفية غير صالحة لهذا الطلب.",
        )
        if error["code"] == "OUT_OF_COVERAGE":
            message = t(
                "Data unavailable for that period. Transactions and complaints cover 2025-01-01 to 2026-06-30. Financing is a single snapshot on 2026-06-30.",
                "لا تتوفر بيانات للفترة المطلوبة. تبدأ بيانات العمليات والشكاوى في 2025-01-01 وتنتهي في 2026-06-30، والتمويل لقطة في 2026-06-30 فقط.",
            )
        suggestions = error.get("suggestions", [])
        if suggestions:
            message += (
                t(" Did you mean: ", " هل تقصد: ")
                + "، ".join(suggestions)
                + t("?", "؟")
            )
        return {"route": "unanswerable", "answer": message}
    # Only issue a risk judgment for an explicit policy question. Portfolio
    # thresholds can be misleading on a partial period or a filtered slice.
    assess = not query or bool(
        re.search(
            r"limit|threshold|appetite|warning|breach|minimum|maximum|meet|exceed|risk|target|حد|تجاوز|انذار|مخاطر|مستهدف|ادني|اقصي|^(?:and |و\s*)?q[1-4][?؟]?$",
            query,
        )
    )
    combined = bool(obj.get("segments") or (obj.get("policy") and assess))
    if obj.get("policy") and not assess:
        obj["sources"] = [
            s for s in obj["sources"] if not s.startswith(("RMD_Memo", "بيان_"))
        ]
    names = {
        "dispute_rate": ("Dispute rate", "نسبة الاعتراض"),
        "fraud_rate": ("Fraud rate", "نسبة الاحتيال"),
        "npl_ratio": ("NPL ratio", "نسبة التعثر"),
        "resolution_days": ("Average resolution time", "متوسط مدة المعالجة"),
        "open_age": ("Average age of open complaints", "متوسط عمر الشكاوى المفتوحة"),
        "sla_compliance": ("SLA compliance", "نسبة الالتزام بمستوى الخدمة"),
        "card_spend": ("Card spend", "إجمالي الإنفاق"),
        "international_fee": (
            "International fee revenue",
            "رسوم العمليات الدولية دون الضريبة",
        ),
    }
    # Raw dataset values shown in the user's language.
    values_en = {
        "المنطقة الشرقية": "Eastern Province",
        "تبوك": "Tabuk",
        "عسير": "Aseer",
        "القصيم": "Qassim",
        "مكة المكرمة": "Makkah",
        "المدينة المنورة": "Madinah",
        "الرياض": "Riyadh",
        "نقاط البيع": "POS",
        "التجارة الإلكترونية": "e-commerce",
        "صراف آلي": "ATM",
        "مغلقة": "closed",
        "مفتوحة": "open",
        "تمويل شخصي": "personal finance",
        "تمويل سيارات": "auto finance",
        "تمويل عقاري": "mortgage",
        "بطاقة ائتمانية": "credit card",
        "بطاقة مدى": "Mada",
        "قائم": "active",
        "مغلق": "closed",
        "رسوم": "fees",
        "COMPLETED": "completed",
        "DECLINED": "declined",
        "REVERSED": "reversed",
    }
    values_ar = {"COMPLETED": "مكتملة", "DECLINED": "مرفوضة", "REVERSED": "معكوسة"}

    def quantity(v, unit):
        if unit == "count":
            return f"{v:,}"
        if unit == "%":
            return f"{v:.2f}%"
        if unit == "days":
            return f"{v:.2f} " + t("days", "يوم")
        return f"{v:,.2f} ريال" if ar and unit == "SAR" else f"{unit} {v:,.2f}"

    def status(r):
        floor = "minimum" in r
        limit = quantity(r["minimum" if floor else "maximum"], "%")
        if floor:
            return (
                t(
                    f"**Breach** — below the {limit} minimum.",
                    f"**انخفضت النسبة دون الحد الأدنى {limit}.**",
                )
                if r["breach"]
                else t(
                    f"**No breach** — meets the {limit} minimum.",
                    f"**حققت النسبة الحد الأدنى {limit}.**",
                )
            )
        return (
            t(
                f"**Breach** — above the {limit} maximum.",
                f"**تجاوزت النسبة الحد الأقصى {limit}.**",
            )
            if r["breach"]
            else t(
                f"**No breach** — within the {limit} maximum.",
                f"**لم تتجاوز النسبة الحد الأقصى {limit}.**",
            )
        )

    def limits(r):
        floor = "minimum" in r
        key = "minimum" if floor else "maximum"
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
            f"{t(key.capitalize(), 'الحد الأدنى' if floor else 'الحد الأقصى')} {r[key]:.2f}% · "
            f"{t('Early warning', 'الإنذار المبكر')} {r['warning']:.2f}% ({warning}) · "
            f"{t('Effective', 'يسري من')} {r['effective']}"
        )

    def figure(r):
        metric = r.get("metric", "")
        label = names.get(metric, ("", ""))[1 if ar else 0]
        if not label:
            label = (
                t("Count", "العدد") if r["unit"] == "count" else t("Result", "النتيجة")
            )
        line = f"{label}: **{quantity(r['value'], r['unit'])}**"
        if r["unit"] == "%" and "numerator" in r:
            if metric == "npl_ratio":
                part, whole = (
                    quantity(r["numerator"], "SAR"),
                    quantity(r["denominator"], "SAR"),
                )
            else:
                part, whole = f"{r['numerator']:,}", f"{r['denominator']:,}"
            line += f" ({part} {t('of', 'من')} {whole})"
        elif metric:
            line += f" ({t('Count', 'العدد')} {r['n']:,})"
        return line

    def period(r):
        if "start" not in r:
            return ""
        if r["start"] == r["end"]:
            return t("As of ", "بتاريخ ") + r["start"]
        return t("Period: ", "الفترة: ") + r["start"] + t(" to ", " إلى ") + r["end"]

    def scope(r):
        parts = []
        for key, v in (r.get("filters") or {}).items():
            if isinstance(v, dict) and key == "days_past_due":
                signs = {"gt": ">", "gte": "≥", "lt": "<", "lte": "≤", "eq": "="}
                parts.append(
                    t("days past due ", "أيام التأخر ")
                    + " ".join(signs[k] + str(x) for k, x in v.items())
                )
            if isinstance(v, list):
                mapping = values_ar if ar else values_en
                shown = ", ".join(mapping.get(x, x) for x in v)
                if key == "exclude_region":
                    shown = t("excluding ", "باستثناء ") + shown
                parts.append(shown)
        return (t("Scope: ", "النطاق: ") + " · ".join(parts)) if parts else ""

    def details(r):
        lines = []
        if r.get("policy") and assess:
            lines.append(limits(r["policy"]))
        if r.get("metric") == "international_fee":
            lines.append(
                t("Excluding VAT. Base", "أساس الاحتساب")
                + " "
                + quantity(r["base_sar"], "SAR")
            )
        for s in r.get("segments", []):
            span = s["start"] + " – " + s["end"] + ": "
            if "rate_pct" in s:
                lines.append(
                    span + f"{s['rate_pct']:.2f}% × " + quantity(s["base_sar"], "SAR")
                )
            elif "value" in s:
                lines.append(
                    span + quantity(s["value"], "%") + " · " + limits(s["policy"])
                )
            else:
                lines.append(span + t("No records", "لا توجد سجلات"))
        if r.get("note") and r.get("metric") == "npl_ratio":
            lines.append(t(r["note"], "تطبق حدود المخاطر على كل منتج تمويلي على حدة."))
        elif r.get("note"):
            lines.append(
                t(
                    "Date-based estimate. The dataset omits extension flags.",
                    "تقدير حسب التواريخ لغياب حقل التمديد.",
                )
            )
        lines.append(period(r))
        lines.append(scope(r))
        return [line for line in lines if line]

    def single(r):
        top = []
        if r.get("policy") and assess:
            top.append(status(r["policy"]))
        top.append(figure(r))
        rest = details(r)
        return "\n\n".join(top) + (
            "\n\n" + "\n".join("- " + d for d in rest) if rest else ""
        )

    def compact(r):
        line = figure(r)
        extra = [x for x in (period(r), scope(r)) if x]
        if r.get("policy") and assess:
            extra.append(status(r["policy"]).replace("**", ""))
        return line + (" — " + " · ".join(extra) if extra else "")

    if "first" in obj:
        change = obj["relative_change_pct"]
        diff = (
            str(obj["difference"]) + t(" percentage points", " نقطة مئوية")
            if obj["unit"] == "%"
            else quantity(obj["difference"], obj["unit"])
        )
        answer = "\n".join(
            [
                "- " + compact(obj["first"]),
                "- " + compact(obj["second"]),
                "- " + t("Change: ", "التغير: ") + diff,
                "- "
                + t("Relative change: ", "التغير النسبي: ")
                + (
                    quantity(change, "%")
                    if change is not None
                    else t("undefined", "غير معرّف")
                ),
            ]
        )
    elif "groups" in obj:
        answer = "\n".join(
            "- "
            + str(next(v for k, v in g.items() if k not in {"n", "unit", "value"}))
            + " — "
            + compact(g)
            for g in obj["groups"]
        )
    elif "datasets" in obj:
        answer = "\n".join(
            f"- **{k}.csv** — {v['rows']:,} {t('rows', 'صف')}: "
            + ", ".join(v["columns"])
            for k, v in obj["datasets"].items()
        )
    else:
        answer = single(obj)
    sources = obj.get("sources", [])
    if sources:
        answer += (
            "\n\n"
            + t("**Sources:**", "**المصادر:**")
            + "".join("\n- " + s for s in sources)
        )
    return {"answer": answer, "route": "both" if combined else "tool"}
