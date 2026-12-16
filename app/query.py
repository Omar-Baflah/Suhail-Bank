"""Bilingual query expansion for cross-language policy retrieval."""

import re


def main(query: str) -> dict:
    terms = []
    for pattern, words in [
        ("cancel|prorat|refund", "إلغاء البطاقة تحصيل الرسوم السنوية الفترة المتبقية"),
        (
            "احتيال|fraud complaint",
            "الاحتيال المدد الزمنية لمعالجة الشكاوى المدة القصوى",
        ),
        (
            "cardholder.*dispute|dispute.*transaction|الاعتراض علي عملي",
            "الاعتراض على العمليات اعتراض خلال تاريخ الكشف",
        ),
        ("minimum.*payment", "الحد الأدنى للسداد الشهري"),
        ("grace", "فترة السماح"),
        ("stolen|lost", "فقدان البطاقة سرقتها"),
        ("extend|تمديد|مدد|ممدد", "تمديد المدة extended deadline SLA complaints"),
        ("escalat", "التصعيد"),
        ("fraud", "الاحتيال"),
        ("complaint", "معالجة الشكاوى"),
        ("رسوم", "fees"),
        ("تعثر", "NPL"),
        ("انذار|مخاطر", "risk early warning"),
        ("dispute rate|نسبة الاعتراض", "dispute thresholds نسبة الاعتراض"),
        (
            r"سعر (?:ال)?(?:صرف|تحويل)|exchange rate|\bfx\b|conversion rate|جنيه|استرليني|دولار|يورو|درهم",
            "Appendix A Fixed reporting FX rates SAR per 1 unit Currency Rate",
        ),
        ("جنيه|استرليني|pound|sterling", "GBP"),
        ("دولار|dollar", "USD"),
        ("يورو|euro", "EUR"),
        ("درهم|dirham", "AED"),
        ("دليل المؤشرات|kpi handbook", "KPI Definitions Handbook"),
        (
            r"\bsama\b|central bank|ساما|البنك المركزي",
            "ساما الشكوى المحالة إبلاغ ساما بنتيجة الشكوى المدد الزمنية لمعالجة الشكاوى",
        ),
        (
            r"\breview\b|reconsider|appeal|reopen|after (?:the )?clos|مراجعة الشكوى|بعد (?:ال)?اغلاق",
            "طلب مراجعة الشكوى مدير وحدة الشكاوى من تاريخ الإغلاق التصعيد",
        ),
        (
            (
                r"(?:كم (?:يوما|يوم|ايام)|مهل|how many days|how long|deadline).*(?:شكو|complaint)"
                r"|(?:شكو|complaint).*(?:كم (?:يوما|يوم|ايام)|مهل|how many days|how long|deadline)"
            ),
            "المدد الزمنية لمعالجة الشكاوى المدة القصوى جميع الفئات الأخرى",
        ),
    ]:
        if re.search(pattern, query):
            terms.append(words)
    # The query arrives normalized (ا for أ/إ, final ي and ه), but the passages
    variants = []
    for word in dict.fromkeys(re.findall(r"[ء-ي]{3,}", query)):
        heads, stem, tails = [""], word, [""]
        if word.startswith("الا"):
            heads, stem = ["الأ", "الإ", "الآ"], word[3:]
        elif word.startswith("ال"):
            # Either the article or a hamza word such as إلغاء.
            heads, stem = ["ال", "إل", "أل"], word[2:]
        elif word.startswith("ا"):
            heads, stem = ["أ", "إ"], word[1:]
        if stem.endswith("ي"):
            stem, tails = stem[:-1], ["ي", "ى"]
        elif stem.endswith("ه"):
            stem, tails = stem[:-1], ["ه", "ة"]
        if heads == [""] and tails == [""]:
            continue
        variants += [h + stem + t for h in heads for t in tails if h + stem + t != word]
    return {"search": " ".join(terms + [query] + variants)[:900]}
