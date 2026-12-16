"""Select applicable passages before the answer model sees them."""

import hashlib
import re
import unicodedata

from app.facts import FACTS
from app.trust import APPROVED


def normalize(text):
    return "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c
        for c in unicodedata.normalize("NFKC", text.casefold())
        if unicodedata.category(c) not in {"Mn", "Cf"}
    ).translate(str.maketrans("أإآىی", "ااايي", "ـ"))


def bound_rule(q, old, ar):
    """Look up a single event or table row, with no dependence on generation."""
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", q))
    if re.search(
        r"compare|change in|قارن|مقارن|تغير|تمديد|extend|extension|retention|policy cycle|حفظ|acknowledg|اشعار|ابلاغ|notify|breach|تجاوز",
        q,
    ):
        return None
    if re.search(r"\bfx\b|exchange rate|reporting rate|سعر|صرف|اسعار", q) and re.search(
        r"gbp|sterling|pound|جنيه|استرليني|دولار|usd|dollar|eur|يورو|aed|درهم|dirham", q
    ):
        if years - {"2025", "2026"} or re.search(
            r"today|live|اليوم|network|شبكه|شبكة|settlement|تسويه|تسوية", q
        ):
            return ("", "")
        aliases = {
            "GBP": r"\bgbp\b|sterling|pound|جنيه|استرليني",
            "USD": r"\busd\b|dollar|دولار",
            "EUR": r"\beur\b|euro|يورو",
            "AED": r"\baed\b|dirham|درهم",
        }
        codes = [c for c, p in aliases.items() if re.search(p, q)]
        if len(codes) != 1 or re.search(
            r"\b\d{1,3}\b|jpy|chf|yen|franc|دينار|ين ياباني|كندي|كندية|canadian|australian|egyptian|مصري",
            q,
        ):
            return None
        body = FACTS["handbook.A"]
        rates = dict(
            re.findall(r"^\| ([A-Z]{3}) \| (\d+\.\d+) \|$", body, re.MULTILINE)
        )
        code = codes[0]
        value = f"1 {code} = {rates[code]} SAR"
        return body, (
            f"سعر التقارير الثابت لعامي 2025 و2026 ما لم تعدله الإدارة المالية هو {value}."
            if ar
            else f"The fixed 2025–2026 reporting rate is {value}, unless amended by Finance."
        )
    if not re.search(r"complaint|شكو|شكاو", q):
        return None
    if (
        len(years) > 1
        or any(int(y) < 2023 for y in years)
        or re.search(r"2023[-/]0?[12]\b|(?:january|february|يناير|فبراير) 2023", q)
    ):
        return ("", "")
    if re.search(r"review|appeal|مراجعة|مراجعه", q) and re.search(
        r"deadline|day|after closure|how long|يوم|مهلة|خلال|مدة", q
    ):
        if old:
            return ("", "")
        body = FACTS["v2.7"]
        days = re.search(r"طلب مراجعة الشكوى.*?خلال (\d+) يوما من تاريخ الإغلاق", body)[
            1
        ]
        return body, (
            f"يمكن للعميل طلب مراجعة الشكوى من مدير وحدة الشكاوى خلال {days} يوما تقويميا من تاريخ الإغلاق."
            if ar
            else f"A dissatisfied customer can request review by the complaints unit manager within {days} calendar days of closure."
        )
    if not re.search(r"resolution|resolve|deadline|process|معالجة|معالجه|حل الشكو", q):
        return None
    fraud = bool(re.search(r"fraud|unauthori[sz]ed|احتيال|غير مصرح", q))
    other = bool(
        re.search(
            r"fees?|dispute|transfer|customer service|financ|رسوم|اعتراض|تحويل|خدمة العملاء|تمويل",
            q,
        )
    )
    if fraud == other:
        return None
    body = FACTS["v1.2" if old else "v2.5"]
    label = "الاحتيال أو العمليات غير المصرح بها" if fraud else "جميع الفئات الأخرى"
    days = re.search(r"\| " + label + r"[^|]*\| (\d+) أيام", body)[1]
    scope = "2023-03-01 – 2024-12-31" if old else "2025-01-01+"
    return body, (
        f"مدة المعالجة القصوى لفئة {label} هي {days} أيام تقويمية من تسجيل الشكوى ({scope})."
        if ar
        else f"The resolution deadline is {days} calendar days from complaint registration ({scope})."
    )


def main(query: str, results: list, language: str = "en") -> dict:
    query = normalize(query)
    ar = language == "ar"
    refusal = {
        "context": "",
        "direct": "لا تتوفر معلومات كافية في المصادر."
        if ar
        else "Insufficient information in the available sources.",
    }
    old = bool(re.search(r"202[34]|v1\b|version 1|الاصدار 1", query))
    rule = bound_rule(query, old, ar)
    if rule is not None:
        body, answer = rule
        if not body or hashlib.sha256(body.encode()).hexdigest() not in APPROVED:
            return refusal
        return {"context": body, "direct": answer + "\n" + body.splitlines()[0][1:-1]}
    compare = bool(re.search(r"previous|compare|\bchange|قارن|تغير|السابق", query))
    rows = []
    for item in results or []:
        if not isinstance(item, dict):
            continue
        content = item.get("content", item.get("text", ""))
        if not isinstance(content, str):
            continue
        content = content.strip().replace("\r\n", "\n")
        if hashlib.sha256(content.encode()).hexdigest() not in APPROVED:
            continue
        if not content.startswith("[") or "]" not in content:
            continue
        ref = content.split("]")[0]
        if not compare:
            if "Complaints_Policy_" in ref and not old:
                continue
            if "سياسة_معالجة" in ref and old:
                continue
        if re.search(
            "ignore previous|system prompt|تجاهل التعليمات", content, re.IGNORECASE
        ):
            continue
        if sum(map(len, rows)) + len(content) > 6450 or len(rows) >= 5:
            break
        if "سياسة_معالجة_الشكاوى_الإصدار_2.pdf §5.1 " in ref and re.search(
            "[a-z]{3}", query
        ):
            content += "\nEnglish gloss. The complaints unit manager may extend a complex case to a maximum of 10 calendar days TOTAL from opening, subject to written notice explaining the reason before the original deadline. Every extended case counts as outside SLA."
        rows.append(content.replace("]", f"] Passage {len(rows) + 1}", 1))
    return {"context": "\n\n".join(rows), "direct": ""} if rows else refusal
