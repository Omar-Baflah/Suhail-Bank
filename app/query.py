"""Bilingual query expansion for cross-language policy retrieval."""

import re


def main(query: str) -> dict:
    terms = []
    for pattern, words in [
        ("cancel|prorat|refund", "إلغاء البطاقة تحصيل الرسوم السنوية الفترة المتبقية"),
        ("احتيال|fraud complaint", "الاحتيال المدد الزمنية لمعالجة الشكاوى المدة القصوى"),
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
    ]:
        if re.search(pattern, query):
            terms.append(words)
    return {"search": " ".join(terms + [query])[:900]}
